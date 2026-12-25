import httpx


class ProviderError(Exception):
    def __init__(self, status: int, body: dict):
        super().__init__(f"provider returned {status}")
        self.status, self.body = status, body


class HttpProvider:
    def __init__(self, base_url: str):
        self.client = httpx.AsyncClient(base_url=base_url.rstrip("/") + "/", timeout=60)

    async def complete(self, body: dict, authorization: str | None) -> dict:
        headers = {"authorization": authorization} if authorization else {}
        try:
            response = await self.client.post("chat/completions", json=body, headers=headers)
            payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            message = f"Provider failed: {type(error).__name__}"
            raise ProviderError(502, {"error": {"message": message}}) from error
        if response.is_error:
            raise ProviderError(response.status_code, payload)
        return payload


class DemoProvider:
    """Needs no key: repeats what it was sent, so you can see what the model would have seen."""

    async def complete(self, body: dict, authorization: str | None) -> dict:
        heard = body["messages"][-1].get("content")
        return {
            "id": "demo",
            "object": "chat.completion",
            "created": 0,
            "model": body["model"],
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": f"You said: {heard}"},
                    "finish_reason": "stop",
                }
            ],
        }
