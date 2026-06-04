import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ai.client import call_ai


class _FakeResponse:
    status_code = 200
    text = '{"choices":[{"message":{"content":"ok"}}]}'

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": "ok"}}]}


class _FakeClient:
    last_timeout = None
    last_payload = None

    def __init__(self, timeout):
        self.__class__.last_timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, json, headers):
        self.__class__.last_payload = json
        return _FakeResponse()


class _TimeoutClient(_FakeClient):
    async def post(self, url, json, headers):
        request = httpx.Request("POST", url)
        raise httpx.ReadTimeout("timed out", request=request)


class AIClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_call_ai_sends_max_tokens_and_timeout(self):
        with patch("ai.client.httpx.AsyncClient", _FakeClient):
            content = await call_ai("https://example.com/v1", "key", "model", "prompt", timeout=123)

        self.assertEqual(content, "ok")
        self.assertEqual(_FakeClient.last_timeout, 123)
        self.assertEqual(_FakeClient.last_payload["max_tokens"], 16384)

    async def test_call_ai_turns_timeout_into_readable_error(self):
        with patch("ai.client.httpx.AsyncClient", _TimeoutClient):
            with self.assertRaises(RuntimeError) as ctx:
                await call_ai("https://example.com/v1", "key", "model", "prompt", timeout=60)

        self.assertIn("AI 接口响应超时", str(ctx.exception))
        self.assertIn("60", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
