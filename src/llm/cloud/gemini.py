import httpx
import json
from typing import TYPE_CHECKING, Any, AsyncGenerator
from src.utils.logger import logger
from src.llm.base import BaseLLMClient

try:
    from google import genai
except ImportError:
    genai = None

if TYPE_CHECKING:
    from src.core.memory import ChatHistory
    from google.genai import Client as GenAIClient

class GeminiCloudConnector(BaseLLMClient):
    """
    Kết nối API Google Gemini Cloud chính thức.
    Hỗ trợ cả gửi tin nhắn đồng bộ và streaming bất đồng bộ.
    """
    def __init__(self, api_key: str | None, model: str) -> None:
        self.api_key: str | None = api_key
        self._model: str = model
        self.client: "GenAIClient | None" = None
        self._last_usage_metadata: dict[str, int] | None = None
        
        key = self.api_key
        if genai and key and key != "your_api_key_here":
            try:
                self.client = genai.Client(api_key=key)
            except Exception as e:
                logger.error(f"Lỗi khi khởi tạo Google GenAI Client: {e}")

    @property
    def use_local(self) -> bool:
        return False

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
        """Gửi tin nhắn đồng bộ (blocking network call)."""
        if not self.client:
            return "Lỗi: Gemini Cloud Client chưa được khởi tạo đúng hoặc thiếu API Key."
        
        try:
            client_any: Any = self.client
            if history:
                response = client_any.models.generate_content(
                    model=self.model,
                    contents=history.get_gemini_messages()
                )
                response_text = response.text or ""
                history.add_model_message(response_text)
                return response_text
            else:
                response = client_any.models.generate_content(
                    model=self.model,
                    contents=message
                )
                return response.text or ""
        except Exception as e:
            logger.error(f"Lỗi khi gọi API đồng bộ của Gemini Cloud: {e}")
            return f"Lỗi gọi Gemini Cloud API: {str(e)}"

    async def stream_chat_async(self, message: str, history: "ChatHistory | None" = None) -> AsyncGenerator[str, None]:
        """Streaming bất đồng bộ qua giao thức HTTP Server-Sent Events (SSE)."""
        if not self.api_key:
            yield "Lỗi: Chưa cấu hình GEMINI_API_KEY."
            return

        if history:
            contents = history.get_gemini_messages()
        else:
            contents = [{"role": "user", "parts": [{"text": message}]}]
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:streamGenerateContent?alt=sse&key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {"contents": contents}
        
        response_text = ""
        try:
            async with httpx.AsyncClient() as client:
                async with client.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
                    if response.status_code != 200:
                        error_body = await response.aread()
                        yield f"Lỗi API Gemini Cloud (HTTP {response.status_code}): {error_body.decode('utf-8', errors='ignore')}"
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
                                candidates = data.get("candidates", [])
                                if candidates:
                                    content = candidates[0].get("content", {})
                                    parts = content.get("parts", [])
                                    if parts:
                                        chunk = parts[0].get("text", "")
                                        if chunk:
                                            response_text += chunk
                                            yield chunk
                                            
                                usage = data.get("usageMetadata")
                                if usage:
                                    self.last_usage_metadata = {
                                        "prompt_tokens": usage.get("promptTokenCount", 0),
                                        "completion_tokens": usage.get("candidatesTokenCount", 0),
                                        "total_tokens": usage.get("totalTokenCount", 0)
                                    }
                                    if history:
                                        history.last_usage_metadata = self.last_usage_metadata
                            except Exception as e:
                                logger.warning(f"Lỗi parse JSON dòng SSE: {e}")
        except Exception as e:
            logger.error(f"Lỗi kết nối stream Gemini Cloud: {e}")
            yield f"Lỗi kết nối hoặc xử lý stream: {e}"
            return
            
        if history and response_text:
            history.add_model_message(response_text)
