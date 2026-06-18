import asyncio
from typing import AsyncGenerator, TYPE_CHECKING, Any
from google import genai
from src.llm.base import BaseLLMClient
from src.utils.logger import logger

if TYPE_CHECKING:
    from src.core.memory import ChatHistory

class GeminiCloudConnector(BaseLLMClient):
    """
    Kết nối API Google Gemini Cloud chính thức qua google-genai SDK.
    """
    def __init__(self, api_key: str | None, model: str = "gemini-2.5-flash") -> None:
        self.api_key = api_key
        self._model = model
        self.client: genai.Client | None = None
        self._last_usage_metadata: dict[str, int] | None = None

        if self.api_key and self.api_key != "your_api_key_here":
            try:
                self.client = genai.Client(api_key=self.api_key)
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
        """Gửi tin nhắn đồng bộ (không streaming)."""
        if not self.client:
            return "Lỗi: Gemini Cloud Client chưa được khởi tạo đúng hoặc thiếu API Key."

        try:
            if history:
                contents = history.get_gemini_messages()
            else:
                contents = [{"role": "user", "parts": [{"text": message}]}]

            client_any: Any = self.client
            response: Any = client_any.models.generate_content(
                model=self.model,
                contents=contents
            )
            text = response.text or ""
            self._update_usage(response)

            if history:
                history.add_model_message(text)
            return text
        except Exception as e:
            logger.error(f"Lỗi khi gọi API đồng bộ của Gemini Cloud: {e}")
            return f"Lỗi gọi Gemini Cloud API: {str(e)}"

    async def stream_chat_async(self, message: str, history: "ChatHistory | None" = None) -> AsyncGenerator[str, None]:
        """Streaming response từ Gemini."""
        if not self.api_key or self.api_key == "your_api_key_here":
            # Xử lý Mock Mode khi không có API Key trong Cloud Mode
            mock_reply = f"[MOCK] Gemini nhận được: '{message}'. Cấu hình API Key hoặc USE_LOCAL_LLM trong .env."
            for word in mock_reply.split():
                yield word + " "
                await asyncio.sleep(0.05)
            if history:
                history.add_model_message(mock_reply)
            return

        if not self.client:
            yield "Lỗi: Gemini Cloud Client chưa được khởi tạo đúng."
            return

        try:
            if history:
                contents = history.get_gemini_messages()
            else:
                contents = [{"role": "user", "parts": [{"text": message}]}]

            response_text = ""
            client_any: Any = self.client
            
            # Await the coroutine to get the async iterator
            async_stream = await client_any.aio.models.generate_content_stream(
                model=self.model,
                contents=contents
            )
            
            async for chunk in async_stream:
                chunk_any: Any = chunk
                text_chunk = chunk_any.text or ""
                if text_chunk:
                    response_text += text_chunk
                    yield text_chunk

                # Cập nhật usage metadata từ chunk cuối
                if hasattr(chunk_any, 'usage_metadata') and chunk_any.usage_metadata:
                    self._update_usage(chunk_any)
                    if history:
                        history.last_usage_metadata = self.last_usage_metadata

            if history and response_text:
                history.add_model_message(response_text)
        except Exception as e:
            logger.error(f"Gemini streaming error: {e}")
            yield f"Lỗi Gemini Cloud: {e}"

    def _update_usage(self, response: Any) -> None:
        """Cập nhật usage metadata (nếu Gemini hỗ trợ)."""
        try:
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                self.last_usage_metadata = {
                    "prompt_tokens": response.usage_metadata.prompt_token_count or 0,
                    "completion_tokens": response.usage_metadata.response_token_count or 0,
                    "total_tokens": response.usage_metadata.total_token_count or 0,
                }
        except Exception as e:
            logger.warning(f"Lỗi cập nhật usage metadata: {e}")
