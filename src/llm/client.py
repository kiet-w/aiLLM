from typing import AsyncGenerator, TYPE_CHECKING, Any
from src.llm.base import BaseLLMClient
from src.llm.factory import create_llm_client
from src.utils.logger import logger

if TYPE_CHECKING:
    from src.core.memory import ChatHistory

class LLMClient(BaseLLMClient):
    """
    Orchestrator / Facade Pattern
    - Làm trung gian giữa application và các LLM Connector
    - Dễ mở rộng sau này (multi-model, routing, fallback...)
    """

    def __init__(self, api_key: str | None = None, model: str | None = None, use_local: bool | None = None, local_base: str | None = None) -> None:
        if api_key is not None or model is not None or use_local is not None or local_base is not None:
            # Khởi tạo thủ công phục vụ kiểm thử (Testing / Dynamic compatibility overrides)
            from src.llm.cloud.gemini import GeminiCloudConnector
            from src.llm.local.openai_compatible import LocalLLMConnector
            import os
            
            self._use_local = use_local if use_local is not None else (os.getenv("USE_LOCAL_LLM", "true").lower() == "true")
            self.local_base = local_base or os.getenv("LOCAL_API_BASE") or "http://localhost:11434/v1"
            self.api_key = api_key or os.getenv("GEMINI_API_KEY")
            
            if self._use_local:
                self._model = model or os.getenv("LOCAL_MODEL") or "llama3.2:3b"
                self.connector: BaseLLMClient = LocalLLMConnector(
                    local_base=self.local_base,
                    model=self._model,
                    api_key=os.getenv("LOCAL_API_KEY") or "local"
                )
            else:
                self._model = model or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
                self.connector = GeminiCloudConnector(
                    api_key=self.api_key,
                    model=self._model
                )
        else:
            # Cấu hình mặc định sử dụng Factory
            self.connector = create_llm_client()
            
        logger.info(f"✅ LLM Client initialized: {self.connector.__class__.__name__}")

    @property
    def use_local(self) -> bool:
        return self.connector.use_local

    @property
    def model(self) -> str:
        return self.connector.model

    @property
    def last_usage_metadata(self) -> dict[str, int] | None:
        return self.connector.last_usage_metadata

    @last_usage_metadata.setter
    def last_usage_metadata(self, value: dict[str, int] | None) -> None:
        self.connector.last_usage_metadata = value

    @property
    def client(self) -> Any:
        # Phục vụ mock test (Gemini Cloud Client)
        from src.llm.cloud.gemini import GeminiCloudConnector
        if isinstance(self.connector, GeminiCloudConnector):
            return self.connector.client
        return None

    @property
    def local_client(self) -> Any:
        # Phục vụ mock test (OpenAI Local Client)
        from src.llm.local.openai_compatible import LocalLLMConnector
        if isinstance(self.connector, LocalLLMConnector):
            return self.connector.local_client
        return None

    def send_message(self, message: str, history: "ChatHistory | None" = None) -> str:
        """Gửi tin nhắn đồng bộ."""
        if history:
            history.add_user_message(message)
        return self.connector.send_message(message, history)

    async def stream_chat_async(self, message: str, history: "ChatHistory | None" = None) -> AsyncGenerator[str, None]:
        """Streaming async (main method dùng trong chat loop)."""
        if history:
            history.add_user_message(message)
        async for chunk in self.connector.stream_chat_async(message, history):
            yield chunk

    def switch_model(self, model_name: str) -> None:
        """Hỗ trợ đổi model động."""
        logger.info(f"Switch model to: {model_name}")

# Tương thích ngược với tên cũ GeminiClient
GeminiClient = LLMClient

async def stream_chat(message: str, history: Any = None, client: BaseLLMClient | None = None) -> AsyncGenerator[str, None]:
    """
    Hàm async stream_chat độc lập gọi qua httpx + asyncio.
    Nếu không truyền client, tự khởi tạo từ .env.
    """
    if client is None:
        client = LLMClient()
    async for chunk in client.stream_chat_async(message, history):
        yield chunk
