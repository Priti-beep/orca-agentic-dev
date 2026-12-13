"""OpenAI-compatible hosted inference via OpenRouter free-model routing."""
import os
import httpx

from app.local_llm import LocalModelError


class OpenRouterClient:
    provider = "openrouter-free"
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        self.model = os.getenv("ORCA_MODEL", "openrouter/free")
        self.base_url = "https://openrouter.ai/api/v1"

    def _headers(self):
        if not self.api_key:
            raise LocalModelError(
                "Cloud AI is not configured yet. Add OPENROUTER_API_KEY in the backend service environment."
            )
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("ORCA_PUBLIC_URL", "https://orca-companion-ui.onrender.com"),
            "X-Title": "ORCA Nandu",
        }

    async def generate(self, messages: list[dict], *, temperature: float = 0.7) -> str:
        try:
            async with httpx.AsyncClient(timeout=90) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._headers(),
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": temperature,
                    },
                )
                response.raise_for_status()
                data = response.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            if isinstance(content, list):
                content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
            content = str(content).strip()
            if not content:
                raise LocalModelError("The hosted model returned an empty response.")
            return content
        except LocalModelError:
            raise
        except httpx.TimeoutException as exc:
            raise LocalModelError("The free hosted model timed out. Please retry.") from exc
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:500]
            if exc.response.status_code == 429:
                raise LocalModelError("The free-model request limit was reached. Please try again later.") from exc
            raise LocalModelError(f"OpenRouter returned HTTP {exc.response.status_code}: {detail}") from exc
        except httpx.HTTPError as exc:
            raise LocalModelError(f"Could not reach the hosted model: {type(exc).__name__}") from exc

    async def health(self) -> dict:
        return {
            "available": bool(self.api_key),
            "provider": "openrouter-free",
            "model": self.model,
            "model_installed": bool(self.api_key),
            "error": None if self.api_key else "OPENROUTER_API_KEY is not configured",
        }

    async def embed(self, text: str) -> list[float]:
        raise LocalModelError("Hosted free mode uses keyword memory retrieval; local embeddings are disabled.")
