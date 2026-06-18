import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import GeminiClient
    from src.agent.memory import ChatHistory

async def stream_chat_async(self: "GeminiClient", message: str, history: "ChatHistory | None" = None):
    """
    Asynchronous generator stream response từng token từ API bằng httpx + asyncio.
    """
    if history:
        history.add_user_message(message)
        
    if self.use_local:
        async for chunk in self.connector.stream_chat_async(message, history):
            yield chunk
    else:
        if not self.api_key or self.api_key == "your_api_key_here":
            # Mock Mode streaming khi không cấu hình API Key
            mock_reply = f"[MOCK] Gemini đã nhận được: '{message}'. Hãy cấu hình API Key hoặc bật USE_LOCAL_LLM trong file .env."
            for word in mock_reply.split():
                yield word + " "
                await asyncio.sleep(0.05)
            if history:
                history.add_model_message(mock_reply)
        else:
            async for chunk in self.connector.stream_chat_async(message, history):
                yield chunk
