from abc import ABC, abstractmethod
from typing import AsyncGenerator, TYPE_CHECKING

if TYPE_CHECKING:
    from src.core.memory import ChatHistory

class BaseLLMClient(ABC):
    """Base class chung cho tất cả LLM Client (Cloud & Local)"""

    @property
    @abstractmethod
    def use_local(self) -> bool:
        """Kiểm tra xem client đang chạy ở Local hay Cloud."""
        pass

    @property
    @abstractmethod
    def model(self) -> str:
        """Tên mô hình LLM đang sử dụng."""
        pass

    @property
    @abstractmethod
    def last_usage_metadata(self) -> dict[str, int] | None:
        """Lấy token usage metadata từ lượt gọi gần nhất."""
        pass

    @last_usage_metadata.setter
    @abstractmethod
    def last_usage_metadata(self, value: dict[str, int] | None) -> None:
        """Gán token usage metadata."""
        pass

    @abstractmethod
    def send_message(self, message: str, history: "ChatHistory | None" = None) -> str:
        """Gửi tin nhắn đồng bộ."""
        pass

    @abstractmethod
    def stream_chat_async(self, message: str, history: "ChatHistory | None" = None) -> AsyncGenerator[str, None]:
        """Streaming phản hồi bất đồng bộ (SSE)."""
        pass
