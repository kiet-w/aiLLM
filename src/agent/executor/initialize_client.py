import asyncio
from src.utils.config import GEMINI_API_KEY, GEMINI_MODEL, USE_LOCAL_LLM, LOCAL_API_BASE, LOCAL_MODEL
from src.models.llm_client import GeminiClient

async def initialize_client() -> GeminiClient:
    if USE_LOCAL_LLM:
        print(f"📡 Chế độ: LOCAL LLM\n   - API Base: {LOCAL_API_BASE}\n   - Model: {LOCAL_MODEL}")
        return GeminiClient(model=LOCAL_MODEL, use_local=True, local_base=LOCAL_API_BASE)
        
    print(f"📡 Chế độ: CLOUD GEMINI")
    if GEMINI_API_KEY:
        print(f"✅ Đã nạp thành công API Key từ file .env. Model: {GEMINI_MODEL}")
        return GeminiClient(api_key=GEMINI_API_KEY, model=GEMINI_MODEL)
        
    # Trường hợp khẩn cấp không có Key trong .env
    print("⚠️  CẢNH BÁO: Chưa cấu hình GEMINI_API_KEY trong file .env!")
    user_key = (await asyncio.to_thread(input, "👉 Nhập API Key của bạn (hoặc nhấn Enter để dùng Mock Mode): ")).strip()
    
    if user_key:
        print(f"✅ Đã nhận API Key thủ công. Model: {GEMINI_MODEL}")
        return GeminiClient(api_key=user_key, model=GEMINI_MODEL)
        
    print("💡 Đang chạy ở MOCK MODE (chỉ trả lời giả lập).")
    return GeminiClient(api_key=None, model=GEMINI_MODEL)
