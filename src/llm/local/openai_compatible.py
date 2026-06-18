import httpx
import json
import requests
from typing import Any, AsyncGenerator, TYPE_CHECKING, cast

from src.llm.base import BaseLLMClient
from src.llm.exceptions import LocalLLMConnectionError
from src.utils.logger import logger

if TYPE_CHECKING:
    from src.core.memory import ChatHistory

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None


class LocalLLMConnector(BaseLLMClient):
    """
    Kết nối với Local LLM qua OpenAI Compatible API (Ollama, LM Studio, vLLM...).
    """

    def __init__(self, local_base: str, model: str, api_key: str = "local") -> None:
        self.local_base = local_base.rstrip("/")
        self._model = model
        self.api_key = api_key
        self.local_client: Any = self._create_client()
        self._last_usage_metadata: dict[str, int] | None = None

    @property
    def use_local(self) -> bool:
        return True

    @property
    def model(self) -> str:
        return self._model

    @property
    def last_usage_metadata(self) -> dict[str, int] | None:
        return self._last_usage_metadata

    @last_usage_metadata.setter
    def last_usage_metadata(self, value: dict[str, int] | None) -> None:
        self._last_usage_metadata = value

    def _create_client(self) -> Any:
        if not OpenAI:
            return None
        try:
            return OpenAI(base_url=self.local_base, api_key=self.api_key)
        except Exception as e:
            logger.warning(f"Không tạo được OpenAI client: {e}")
            return None

    def send_message(self, message: str, history: "ChatHistory | None" = None) -> str:
        """Gửi tin nhắn đồng bộ."""
        if history:
            messages = history.get_openai_messages()
        else:
            messages = [{"role": "user", "content": message}]

        # Ưu tiên OpenAI SDK
        if self.local_client:
            try:
                response = self.local_client.chat.completions.create(
                    model=self.model,
                    messages=cast(Any, messages)
                )
                text = response.choices[0].message.content or ""
                if history:
                    history.add_model_message(text)
                return text
            except Exception as e:
                logger.warning(f"OpenAI SDK lỗi, fallback sang requests: {e}")

        # Fallback requests
        try:
            url = f"{self.local_base}/chat/completions"
            headers = {"Content-Type": "application/json"}
            if self.api_key and self.api_key != "local":
                headers["Authorization"] = f"Bearer {self.api_key}"

            resp = requests.post(url, headers=headers, json={"model": self.model, "messages": messages}, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"] or ""
            if history:
                history.add_model_message(text)
            return text
        except Exception as e:
            raise LocalLLMConnectionError(f"Lỗi Local LLM: {e}") from e

    async def stream_chat_async(self, message: str, history: "ChatHistory | None" = None) -> AsyncGenerator[str, None]:
        """Streaming async."""
        if history:
            messages = history.get_openai_messages()
        else:
            messages = [{"role": "user", "content": message}]

        url = f"{self.local_base}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key and self.api_key != "local":
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "stream_options": {"include_usage": True}
        }

        response_text = ""
        try:
            async with httpx.AsyncClient() as client:
                async with client.stream("POST", url, headers=headers, json=payload, timeout=120.0) as resp:
                    if resp.status_code != 200:
                        error = await resp.aread()
                        yield f"Lỗi Local LLM ({resp.status_code}): {error.decode(errors='ignore')}"
                        return

                    async for line in resp.aiter_lines():
                        line = line.strip()
                        if not line or not line.startswith("data: "):
                            continue
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            break

                        try:
                            data = json.loads(data_str)
                            # Content chunk
                            if choices := data.get("choices"):
                                if chunk := choices[0].get("delta", {}).get("content", ""):
                                    response_text += chunk
                                    yield chunk

                            # Usage
                            if usage := data.get("usage"):
                                self.last_usage_metadata = {
                                    "prompt_tokens": usage.get("prompt_tokens", 0),
                                    "completion_tokens": usage.get("completion_tokens", 0),
                                    "total_tokens": usage.get("total_tokens", 0)
                                }
                                if history:
                                    history.last_usage_metadata = self.last_usage_metadata
                        except Exception as e:
                            logger.warning(f"Parse SSE error: {e}")
        except Exception as e:
            logger.error(f"Stream Local LLM error: {e}")
            yield f"Lỗi kết nối Local LLM: {e}"
            return

        if history and response_text:
            history.add_model_message(response_text)
