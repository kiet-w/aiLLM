import json
import os
from typing import Any

class ChatHistory:
    """
    Quản lý bộ nhớ hội thoại (In-memory Chat History) của ứng dụng.
    Đảm nhận việc lưu trữ, chuyển đổi định dạng và đồng bộ hóa lịch sử trò chuyện.
    """
    def __init__(self) -> None:
        # Danh sách phẳng lưu lịch sử hội thoại dưới dạng mảng các dict chuẩn OpenAI format:
        # [{"role": "user"|"assistant", "content": "..."}]
        self.history: list[dict[str, str]] = []
        
        # Lưu thông số lượng token thực tế từ API lượt chat gần nhất để đối soát hiệu năng
        self.last_usage_metadata: dict[str, int] | None = None

    def add_user_message(self, message: str) -> None:
        """Thêm tin nhắn của người dùng vào lịch sử."""
        self.history.append({"role": "user", "content": message})

    def add_model_message(self, message: str) -> None:
        """Thêm phản hồi của mô hình vào lịch sử."""
        self.history.append({"role": "assistant", "content": message})

    def get_openai_messages(self) -> list[dict[str, str]]:
        """
        Trả về lịch sử theo định dạng chuẩn OpenAI (phù hợp với các Local Connector: Ollama, vLLM).
        Cấu trúc: [{"role": "user"|"assistant", "content": "..."}]
        """
        return list(self.history)

    def get_gemini_messages(self) -> list[dict[str, Any]]:
        """
        Chuyển đổi và trả về lịch sử hội thoại theo định dạng chuẩn của Google Gemini API.
        
        Định dạng gốc của Gemini Cloud:
        - "role": Chỉ nhận "user" hoặc "model" (thay vì "assistant").
        - "parts": Danh sách chứa đối tượng con với key "text" hoặc "inline_data".
        
        Cấu trúc đầu ra: [{"role": "user"|"model", "parts": [{"text": "content_text"}]}]
        """
        gemini_msgs: list[dict[str, Any]] = []
        for msg in self.history:
            role = "user" if msg["role"] == "user" else "model"
            gemini_msgs.append({
                "role": role,
                "parts": [{"text": msg["content"]}]
            })
        return gemini_msgs

    def clear(self) -> None:
        """Xóa toàn bộ lịch sử trong bộ nhớ RAM."""
        self.history = []
        self.last_usage_metadata = None

    def save_to_file(self, file_path: str) -> None:
        """
        Ghi toàn bộ lịch sử hội thoại từ RAM xuống ổ cứng (File Persistency).
        Sử dụng định dạng JSON mã hóa UTF-8 để đảm bảo hiển thị đúng Tiếng Việt.
        """
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)

    def load_from_file(self, file_path: str) -> None:
        """
        Nạp dữ liệu lịch sử hội thoại từ file lưu trữ dưới ổ cứng vào bộ nhớ RAM.
        Nếu file chưa tồn tại (chạy lần đầu), hệ thống sẽ bỏ qua và tạo mới.
        """
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                self.history = json.load(f)
