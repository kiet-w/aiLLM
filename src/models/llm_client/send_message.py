from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import GeminiClient
    from src.agent.memory import ChatHistory

def send_message(self: "GeminiClient", message: str, history: "ChatHistory | None" = None) -> str:
    """
    Gửi tin nhắn đến Gemini API hoặc Local LLM thông qua Connector tương ứng.
    """
    if history:
        history.add_user_message(message)
    return self.connector.send_message(message, history)
