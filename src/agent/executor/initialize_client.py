import asyncio
from src.utils.config import GEMINI_API_KEY, GEMINI_MODEL, USE_LOCAL_LLM, LOCAL_API_BASE, LOCAL_MODEL
from src.models.llm_client import GeminiClient

async def initialize_client() -> GeminiClient:
    """
    Khởi tạo và cấu hình instance GeminiClient dựa trên các biến môi trường.
    Đây là một phần của mô hình Composition Root Pattern: tập trung toàn bộ
    logic khởi tạo và cấu trúc các dependencies tại một nơi duy nhất.
    
    Hàm này hỗ trợ 3 chế độ hoạt động:
    1. Chế độ Local LLM: Sử dụng API base cục bộ (Ollama, vLLM, LM Studio, v.v.)
    2. Chế độ Cloud Gemini: Sử dụng trực tiếp API chính thức của Google Gemini Cloud.
    3. Chế độ Mock Mode: Dự phòng khi không có API key hay Local Server nào hoạt động.
    """
    if USE_LOCAL_LLM:
        # Chế độ Local LLM: Kết nối với API Server cục bộ qua OpenAI compatibility endpoint
        print(f"📡 Chế độ: LOCAL LLM\n   - API Base: {LOCAL_API_BASE}\n   - Model: {LOCAL_MODEL}")
        return GeminiClient(model=LOCAL_MODEL, use_local=True, local_base=LOCAL_API_BASE)
        
    print(f"📡 Chế độ: CLOUD GEMINI")
    if GEMINI_API_KEY:
        # Chế độ Cloud Gemini: Tải tự động API Key từ file cấu hình .env
        print(f"✅ Đã nạp thành công API Key từ file .env. Model: {GEMINI_MODEL}")
        return GeminiClient(api_key=GEMINI_API_KEY, model=GEMINI_MODEL)
        
    # =========================================================================
    # TRƯỜNG HỢP DỰ PHÒNG: THIẾU API KEY TRONG FILE CẤU HÌNH .ENV
    # =========================================================================
    print("⚠️  CẢNH BÁO: Chưa cấu hình GEMINI_API_KEY trong file .env!")
    
    # Do hàm input() là một blocking synchronous function (chờ người dùng gõ phím),
    # nếu gọi trực tiếp nó sẽ chặn đứng (freeze) Event Loop chính.
    # Ta phải sử dụng asyncio.to_thread() để chạy input() an toàn trên một Side Thread.
    user_key = (await asyncio.to_thread(input, "👉 Nhập API Key của bạn (hoặc nhấn Enter để dùng Mock Mode): ")).strip()
    
    if user_key:
        print(f"✅ Đã nhận API Key thủ công. Model: {GEMINI_MODEL}")
        return GeminiClient(api_key=user_key, model=GEMINI_MODEL)
        
    # Nếu người dùng bỏ qua không nhập API Key -> Chuyển sang chế độ giả lập Mock Mode
    print("💡 Đang chạy ở MOCK MODE (chỉ trả lời giả lập).")
    return GeminiClient(api_key=None, model=GEMINI_MODEL)
