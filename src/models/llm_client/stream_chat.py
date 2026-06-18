from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from src.agent.memory import ChatHistory
    from . import GeminiClient

async def stream_chat(message: str, history: "ChatHistory | None" = None, client: "GeminiClient | None" = None):
    """
    Hàm async stream_chat độc lập gọi qua httpx + asyncio như spec yêu cầu.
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
