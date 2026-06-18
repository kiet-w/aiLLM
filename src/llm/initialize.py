from src.llm.base import BaseLLMClient
from src.llm.cloud.gemini import GeminiCloudConnector
from src.llm.local.openai_compatible import LocalLLMConnector
from src.utils.config import (
    GEMINI_API_KEY, GEMINI_MODEL,
    USE_LOCAL_LLM, LOCAL_API_BASE, LOCAL_MODEL
)
from src.utils.helpers import ainput
from src.utils.logger import logger

async def prompt_backup_key() -> str:
    """Yêu cầu nhập API Key thủ công từ bàn phím khi cấu hình thiếu."""
    logger.warning("CẢNH BÁO: Chưa cấu hình GEMINI_API_KEY trong file .env!")
    user_key = await ainput("👉 Nhập API Key của bạn (hoặc nhấn Enter để dùng Mock Mode): ")
    return user_key.strip()

async def initialize_client() -> BaseLLMClient:
    """Khởi tạo client dựa trên config và hỗ trợ prompt khi thiếu key"""
    try:
        if USE_LOCAL_LLM:
            logger.info(f"🔧 Khởi tạo Local LLM: {LOCAL_MODEL} @ {LOCAL_API_BASE}")
            client = LocalLLMConnector(
                local_base=LOCAL_API_BASE,
                model=LOCAL_MODEL
            )
        else:
            api_key = GEMINI_API_KEY
            if not api_key or api_key == "your_api_key_here":
                api_key = await prompt_backup_key()
            
            logger.info(f"☁️  Khởi tạo Gemini Cloud: {GEMINI_MODEL}")
            client = GeminiCloudConnector(
                api_key=api_key or None,
                model=GEMINI_MODEL
            )
        logger.info("✅ LLM Client đã khởi tạo thành công!")
        return client
    except Exception as e:
        logger.error(f"Lỗi khởi tạo LLM Client: {e}")
        raise
