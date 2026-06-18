from abc import ABC, abstractmethod
from typing import AsyncGenerator, TYPE_CHECKING

if TYPE_CHECKING:
    from src.core.memory import ChatHistory

class BaseLLMClient(ABC):
    """Base class chung cho tất cả LLM Client (Cloud & Local)"""

    use_local: bool
    model: str
    last_usage_metadata: dict[str, int] | None = None

    @abstractmethod
    def send_message(self, message: str, history: "ChatHistory | None" = None) -> str:
        """Gửi tin nhắn đồng bộ."""
        pass

    @abstractmethod
    def stream_chat_async(self, message: str, history: "ChatHistory | None" = None) -> AsyncGenerator[str, None]:
        """Streaming phản hồi bất đồng bộ (SSE)."""
        pass
