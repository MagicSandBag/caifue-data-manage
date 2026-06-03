import httpx


async def call_ai(base_url: str, api_key: str, model: str, prompt: str) -> str:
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
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


async def test_connection(base_url: str, api_key: str, model: str) -> tuple[bool, str]:
    """测试 AI API 连接。"""
    try:
        result = await call_ai(base_url, api_key, model, "你好，请回复'连接成功'。")
        return True, f"连接成功: {result[:50]}"
    except Exception as e:
        return False, str(e)
