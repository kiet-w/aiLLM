from src.utils.config import GEMINI_API_KEY, GEMINI_MODEL, USE_LOCAL_LLM, LOCAL_API_BASE, LOCAL_MODEL
from src.llm.client import GeminiClient
from src.utils.helpers import ainput
from src.utils.logger import logger

async def prompt_backup_key() -> str:
    """Yêu cầu nhập API Key thủ công từ bàn phím khi cấu hình thiếu."""
    logger.warning("CẢNH BÁO: Chưa cấu hình GEMINI_API_KEY trong file .env!")
    user_key = await ainput("👉 Nhập API Key của bạn (hoặc nhấn Enter để dùng Mock Mode): ")
    return user_key.strip()

async def initialize_client() -> GeminiClient:
    """
    Khởi tạo và cấu hình instance GeminiClient dựa trên các biến cấu hình.
    Đây là Composition Root Pattern tập trung logic lắp ráp dependencies.
    """
    if USE_LOCAL_LLM:
        logger.info(f"Khởi động chế độ Local LLM: base={LOCAL_API_BASE}, model={LOCAL_MODEL}")
        return GeminiClient(model=LOCAL_MODEL, use_local=True, local_base=LOCAL_API_BASE)
        
    if GEMINI_API_KEY and GEMINI_API_KEY != "your_api_key_here":
        logger.info(f"Khởi động chế độ Cloud Gemini: model={GEMINI_MODEL}")
        return GeminiClient(api_key=GEMINI_API_KEY, model=GEMINI_MODEL)
        
    # Gọi hàm helper nhập key khẩn cấp phi chặn
    user_key = await prompt_backup_key()
    if user_key:
        logger.info(f"Chạy chế độ Cloud Gemini với API Key nhập thủ công.")
        return GeminiClient(api_key=user_key, model=GEMINI_MODEL)
        
    logger.info("Không nhận được API Key. Khởi động Mock Mode.")
    return GeminiClient(api_key=None, model=GEMINI_MODEL)
