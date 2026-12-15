import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app.local_llm import OllamaClient


class _FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"message": {"content": "Hello, love."}}


class OllamaTokenBudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_generate_uses_adaptive_max_tokens(self):
        client = OllamaClient()
        post = AsyncMock(return_value=_FakeResponse())
        try:
            with patch.object(httpx.AsyncClient, "post", new=post):
                result = await client.generate(
                    [{"role": "user", "content": "Hey"}],
                    max_tokens=64,
                )
            self.assertEqual(result, "Hello, love.")
            payload = post.await_args.kwargs["json"]
            self.assertEqual(payload["options"]["num_predict"], 64)
        finally:
            await client._client.aclose()

    async def test_generate_has_default_when_no_budget_is_passed(self):
        client = OllamaClient()
        post = AsyncMock(return_value=_FakeResponse())
        try:
            with patch.object(httpx.AsyncClient, "post", new=post):
                await client.generate([{"role": "user", "content": "Hey"}])
            payload = post.await_args.kwargs["json"]
            self.assertEqual(payload["options"]["num_predict"], 160)
        finally:
            await client._client.aclose()


if __name__ == "__main__":
    unittest.main()
