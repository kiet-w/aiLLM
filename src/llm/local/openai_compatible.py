import httpx
import json
import requests
from typing import TYPE_CHECKING, Any, cast, AsyncGenerator
from src.utils.logger import logger
from src.llm.base import BaseLLMClient

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

if TYPE_CHECKING:
    from src.core.memory import ChatHistory

class LocalLLMConnector(BaseLLMClient):
    """
    Kết nối server Local LLM cục bộ qua OpenAI Compatibility Endpoint.
    Hỗ trợ cả đồng bộ (OpenAI SDK / Requests) và bất đồng bộ (HTTPX stream).
    """
    def __init__(self, local_base: str, model: str, api_key: str = "local") -> None:
        self.local_base: str = local_base
        self._model: str = model
        self.api_key: str = api_key
        self.local_client: Any = None
        self._last_usage_metadata: dict[str, int] | None = None
        
        if OpenAI:
            try:
                self.local_client = OpenAI(
                    base_url=self.local_base,
                    api_key=self.api_key
                )
            except Exception as e:
                logger.error(f"Lỗi khi khởi tạo OpenAI Client cho Local LLM: {e}")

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

    def send_message(self, message: str, history: "ChatHistory | None" = None) -> str:
        """Gửi tin nhắn đồng bộ."""
        if history:
            messages = history.get_openai_messages()
        else:
            messages = [{"role": "user", "content": message}]

        # Ưu tiên sử dụng OpenAI SDK nếu có
        if self.local_client:
            try:
                response: Any = self.local_client.chat.completions.create(
                    model=self.model,
                    messages=cast(Any, messages)
                )
                response_text = str(response.choices[0].message.content or "")
                if history:
                    history.add_model_message(response_text)
                return response_text
            except Exception as e:
                logger.warning(f"Lỗi gọi Local LLM qua OpenAI SDK: {e}. Thử fallback...")
                
        # Fallback sang gọi HTTP Request đồng bộ trực tiếp
        try:
            url = f"{self.local_base}/chat/completions"
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
                
            data = {
                "model": self.model,
                "messages": messages
            }
            res = requests.post(url, headers=headers, json=data, timeout=60)
            res.raise_for_status()
            response_json = res.json()
            response_text = str(response_json["choices"][0]["message"]["content"] or "")
            if history:
                history.add_model_message(response_text)
            return response_text
        except Exception as e:
            logger.error(f"Lỗi gọi Local LLM qua HTTP Request: {e}")
            return f"Lỗi gọi Local LLM: {e}. Đảm bảo server đang chạy tại {self.local_base}."

    async def stream_chat_async(self, message: str, history: "ChatHistory | None" = None) -> AsyncGenerator[str, None]:
        """Streaming bất đồng bộ qua Local Server."""
        if history:
            messages = history.get_openai_messages()
        else:
            messages = [{"role": "user", "content": message}]
            
        url = f"{self.local_base}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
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
                async with client.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
                    if response.status_code != 200:
                        error_body = await response.aread()
                        yield f"Lỗi Local LLM (HTTP {response.status_code}): {error_body.decode('utf-8', errors='ignore')}"
                        return
                    
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if not line:
                            continue
                        if line.startswith("data: "):
                            data_str = line[6:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                data = json.loads(data_str)
                                choices = data.get("choices", [])
                                if choices:
                                    delta = choices[0].get("delta", {})
                                    chunk = delta.get("content", "")
                                    if chunk:
                                        response_text += chunk
                                        yield chunk
                                
                                usage = data.get("usage")
                                if usage:
                                    self.last_usage_metadata = {
                                        "prompt_tokens": usage.get("prompt_tokens", 0),
                                        "completion_tokens": usage.get("completion_tokens", 0),
                                        "total_tokens": usage.get("total_tokens", 0)
                                    }
                                    if history:
                                        history.last_usage_metadata = self.last_usage_metadata
                            except Exception as e:
                                logger.warning(f"Lỗi parse JSON dòng SSE Local LLM: {e}")
        except Exception as e:
            logger.error(f"Lỗi kết nối stream Local LLM: {e}")
            yield f"Lỗi kết nối Local LLM: {e}. Đảm bảo server đang chạy tại {self.local_base}."
            return
            
        if history and response_text:
            history.add_model_message(response_text)
