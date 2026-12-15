"""Local-only Ollama client. No hosted model provider or API key is used."""
import os
import httpx


class LocalModelError(RuntimeError):
    pass


class OllamaClient:
    provider = "ollama-local"
    def __init__(self):
        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        self.model = os.getenv("ORCA_MODEL", "qwen2.5:3b")
        self.timeout = float(os.getenv("ORCA_MODEL_TIMEOUT", "180"))

    async def generate(self, messages: list[dict], *, temperature: float = 0.84, max_tokens: int | None = None) -> str:
        configured_limit = int(os.getenv("ORCA_MAX_RESPONSE_TOKENS", "256"))
        token_limit = max_tokens if max_tokens is not None else configured_limit
        token_limit = max(48, min(int(token_limit), configured_limit))
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": min(temperature, 0.84),
                "num_predict": token_limit,
                "repeat_penalty": 1.12,
                "top_p": 0.92,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
            content = data.get("message", {}).get("content", "").strip()
            if not content:
                raise LocalModelError("The local model returned an empty response.")
            return content
        except httpx.ConnectError as exc:
            raise LocalModelError(
                "Cannot reach Ollama. Start Ollama and pull the configured model "
                f"({self.model})."
            ) from exc
        except httpx.TimeoutException as exc:
            raise LocalModelError(
                "The local model timed out. Try a smaller model or increase ORCA_MODEL_TIMEOUT."
            ) from exc
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:400]
            raise LocalModelError(f"Ollama returned HTTP {exc.response.status_code}: {detail}") from exc

    async def health(self) -> dict:
        try:
            async with httpx.AsyncClient(timeout=4) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                models = response.json().get("models", [])
            available = [item.get("name", "") for item in models]
            return {
                "available": True,
                "provider": "ollama-local",
                "model": self.model,
                "model_installed": any(name == self.model or name.startswith(self.model + ":") for name in available),
                "installed_models": available,
            }
        except Exception as exc:
            return {
                "available": False,
                "provider": "ollama-local",
                "model": self.model,
                "model_installed": False,
                "error": type(exc).__name__,
            }


    async def embed(self, text: str) -> list[float]:
        """Create a local vector with Ollama's embedding endpoint."""
        embedding_model = os.getenv("ORCA_EMBED_MODEL", "nomic-embed-text")
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/api/embed",
                    json={"model": embedding_model, "input": text[:4000]},
                )
                response.raise_for_status()
                data = response.json()
            vectors = data.get("embeddings") or []
            if not vectors or not isinstance(vectors[0], list):
                raise LocalModelError("Ollama returned no embedding vector.")
            return [float(value) for value in vectors[0]]
        except httpx.ConnectError as exc:
            raise LocalModelError("Cannot reach Ollama for local embeddings.") from exc
        except httpx.TimeoutException as exc:
            raise LocalModelError("Local embedding request timed out.") from exc
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:300]
            raise LocalModelError(
                f"Ollama embedding model '{embedding_model}' is unavailable: {detail}"
            ) from exc
