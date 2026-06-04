import httpx


async def call_ai(
    base_url: str,
    api_key: str,
    model: str,
    prompt: str,
    timeout: float = 180.0,
    max_tokens: int | None = 16384,
) -> str:
    """调用 OpenAI 兼容 API，返回生成文本。"""
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }
    if max_tokens:
        payload["max_tokens"] = max_tokens

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
    except httpx.ReadTimeout as exc:
        raise RuntimeError(f"AI 接口响应超时（超过 {timeout:g} 秒），请稍后重试或减少报告范围") from exc
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text
        try:
            body = exc.response.json()
            detail = body.get("error", body.get("message", body.get("detail", detail)))
        except Exception:
            pass
        raise RuntimeError(f"AI 接口返回错误 {exc.response.status_code}: {detail}") from exc
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("AI 接口返回格式不符合 OpenAI 兼容协议，未找到 choices[0].message.content") from exc


async def test_connection(base_url: str, api_key: str, model: str) -> tuple[bool, str]:
    """测试 AI API 连接。"""
    try:
        result = await call_ai(base_url, api_key, model, "你好，请回复'连接成功'。", timeout=30.0, max_tokens=128)
        return True, f"连接成功: {result[:50]}"
    except Exception as e:
        return False, str(e)
