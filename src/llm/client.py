import os
import asyncio
from typing import Any, AsyncGenerator
from src.llm.base import BaseLLMClient
from src.llm.cloud.gemini import GeminiCloudConnector
from src.llm.local.openai_compatible import LocalLLMConnector
from src.utils.logger import logger

class GeminiClient(BaseLLMClient):
    """
    Bộ điều phối chính (Orchestrator) liên kết giữa ứng dụng CLI và các LLM Connectors.
    Tự động định cấu hình và khởi tạo mô hình phù hợp dựa trên thiết lập môi trường.
    """
    def __init__(self, api_key: str | None = None, model: str | None = None, use_local: bool | None = None, local_base: str | None = None) -> None:
        self._use_local = use_local if use_local is not None else (os.getenv("USE_LOCAL_LLM", "true").lower() == "true")
        self.local_base = local_base or os.getenv("LOCAL_API_BASE") or "http://localhost:11434/v1"
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.connector: LocalLLMConnector | GeminiCloudConnector
        
        if self._use_local:
            self._model = model or os.getenv("LOCAL_MODEL") or "llama3.2:3b"
            self.connector = LocalLLMConnector(
                local_base=self.local_base,
                model=self._model,
                api_key=os.getenv("LOCAL_API_KEY") or "local"
            )
            logger.info("Initializing GeminiClient: Local Mode enabled.")
        else:
            self._model = model or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
            self.connector = GeminiCloudConnector(
                api_key=self.api_key,
                model=self._model
            )
            logger.info("Initializing GeminiClient: Cloud Mode enabled.")

    @property
    def use_local(self) -> bool:
        return self._use_local

    @property
    def model(self) -> str:
        return self._model

    @property
    def client(self) -> Any:
        """Trả về instance của Google GenAI Client nếu dùng Cloud."""
        if not self._use_local and isinstance(self.connector, GeminiCloudConnector):
            return self.connector.client
        return None

    @property
    def local_client(self) -> Any:
        """Trả về instance của OpenAI Client nếu dùng Local LLM."""
        if self._use_local and isinstance(self.connector, LocalLLMConnector):
            return self.connector.local_client
        return None

    @property
    def last_usage_metadata(self) -> dict[str, int] | None:
        """Lấy usage metadata từ connector."""
        return self.connector.last_usage_metadata

    @last_usage_metadata.setter
    def last_usage_metadata(self, value: dict[str, int] | None) -> None:
        """Gán usage metadata vào connector."""
        self.connector.last_usage_metadata = value

    def send_message(self, message: str, history: Any = None) -> str:
        """Gửi tin nhắn đồng bộ."""
        if history:
            history.add_user_message(message)
        return self.connector.send_message(message, history)

    async def stream_chat_async(self, message: str, history: Any = None) -> AsyncGenerator[str, None]:
        """Streaming phản hồi bất đồng bộ (SSE)."""
        if history:
            history.add_user_message(message)
            
        if self._use_local:
            async for chunk in self.connector.stream_chat_async(message, history):
                yield chunk
        else:
            # Xử lý Mock Mode khi không có API Key trong Cloud Mode
            if not self.api_key or self.api_key == "your_api_key_here":
                mock_reply = f"[MOCK] Gemini nhận được: '{message}'. Cấu hình API Key hoặc USE_LOCAL_LLM trong .env."
                for word in mock_reply.split():
                    yield word + " "
                    await asyncio.sleep(0.05)
                if history:
                    history.add_model_message(mock_reply)
            else:
                async for chunk in self.connector.stream_chat_async(message, history):
                    yield chunk

async def stream_chat(message: str, history: Any = None, client: BaseLLMClient | None = None):
    """
    Hàm async stream_chat độc lập gọi qua httpx + asyncio.
    Nếu không truyền client, tự khởi tạo từ .env.
    """
    if client is None:
        from src.utils.config import GEMINI_API_KEY, GEMINI_MODEL, USE_LOCAL_LLM, LOCAL_API_BASE, LOCAL_MODEL
        client = GeminiClient(
            api_key=GEMINI_API_KEY,
            model=LOCAL_MODEL if USE_LOCAL_LLM else GEMINI_MODEL,
            use_local=USE_LOCAL_LLM,
            local_base=LOCAL_API_BASE
        )
    async for chunk in client.stream_chat_async(message, history):
        yield chunk
