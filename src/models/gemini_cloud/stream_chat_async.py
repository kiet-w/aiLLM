import sys
import httpx
import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import GeminiCloudConnector
    from src.agent.memory import ChatHistory

async def stream_chat_async(self: "GeminiCloudConnector", message: str, history: "ChatHistory | None" = None):
    """
    Kết nối bất đồng bộ và sinh kết quả dạng stream (SSE - Server-Sent Events) từ API Google Gemini.
    Sử dụng non-blocking HTTP request thông qua thư viện httpx.
    """
    if not self.api_key:
        yield "Lỗi: Chưa cấu hình GEMINI_API_KEY."
        return

    # -------------------------------------------------------------------------
    # 1. PHÂN TÍCH & ĐỊNH DẠNG NGỮ CẢNH HỘI THOẠI (CHAT HISTORY FORMATTING)
    # -------------------------------------------------------------------------
    # API Google Gemini sử dụng định dạng "contents" có cấu trúc đặc thù:
    # Mảng các đối tượng chứa "role" (chỉ nhận "user" hoặc "model") và "parts" (mảng "text").
    if history:
        contents: list[dict[str, Any]] = []
        for msg in history.history:
            role = "user" if msg["role"] == "user" else "model"
            contents.append({
                "role": role,
                "parts": [{"text": msg["content"]}]
            })
    else:
        # Nếu chưa có lịch sử, khởi tạo tin nhắn đầu tiên của người dùng
        contents = [{"role": "user", "parts": [{"text": message}]}]
        
    # Endpoint SSE (?alt=sse) nhận stream token thời gian thực từ Google
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:streamGenerateContent?alt=sse&key={self.api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {"contents": contents}
    
    response_text = ""
    try:
        # ---------------------------------------------------------------------
        # 2. KHỞI TẠO HTTPX ASYNC CLIENT (NON-BLOCKING NETWORK CLIENT)
        # ---------------------------------------------------------------------
        # Sử dụng AsyncClient để tạo connection pool phi chặn.
        # Khi thực hiện bắt tay TCP/TLS handshake hoặc gửi payload, luồng Main Thread
        # sẽ không bị đứng im chờ phản hồi mà nhường quyền cho các tác vụ khác.
        async with httpx.AsyncClient() as client:
            # client.stream("POST", ...) bắt đầu gửi request và trả về header phản hồi đầu tiên (HTTP 200 OK)
            async with client.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
                if response.status_code != 200:
                    # Đọc body lỗi một cách bất đồng bộ để tránh block
                    error_body = await response.aread()
                    yield f"Lỗi khi gọi API Gemini (HTTP {response.status_code}): {error_body.decode('utf-8', errors='ignore')}"
                    return
                
                # -----------------------------------------------------------------
                # 3. ĐỌC DÒNG SSE DỮ LIỆU TỪ MẠNG (SSE PARSING PIPELINE)
                # -----------------------------------------------------------------
                # response.aiter_lines() sinh ra các dòng text mới khi nhận byte mạng từ socket.
                # Mỗi khi không có byte mạng mới, Event Loop treo coroutine này, đưa socket 
                # vào epoll/kqueue ở mức Kernel để chờ sự kiện. Khi có dữ liệu mới,
                # kernel báo hiệu, Event Loop đánh thức coroutine để xử lý.
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Cấu trúc của giao thức Server-Sent Events bắt đầu bằng "data: "
                    if line.startswith("data: "):
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            break  # Kết thúc luồng stream
                        try:
                            data = json.loads(data_str)
                            candidates = data.get("candidates", [])
                            if candidates:
                                content = candidates[0].get("content", {})
                                parts = content.get("parts", [])
                                if parts:
                                    chunk = parts[0].get("text", "")
                                    if chunk:
                                        response_text += chunk
                                        yield chunk # Trả token về cho CLI in ra ngay lập tức
                                        
                            # -----------------------------------------------------
                            # 4. TRÍCH XUẤT THÔNG SỐ ĐO LƯỜNG TOKEN (TOKEN AUDITING)
                            # -----------------------------------------------------
                            # Gemini API cung cấp thông số usageMetadata ở các chunk cuối cùng.
                            # Lưu trữ thông tin này để đối soát số lượng tokens thực tế và tính cost.
                            usage = data.get("usageMetadata")
                            if usage:
                                self.last_usage_metadata = {
                                    "prompt_tokens": usage.get("promptTokenCount", 0),
                                    "completion_tokens": usage.get("candidatesTokenCount", 0),
                                    "total_tokens": usage.get("totalTokenCount", 0)
                                }
                                if history:
                                    history.last_usage_metadata = self.last_usage_metadata
                        except Exception as e:
                            print(f"Warning: Failed to parse SSE line JSON: {e}", file=sys.stderr)
    except Exception as e:
        yield f"Lỗi kết nối hoặc xử lý stream: {e}"
        return
        
    # Cập nhật kết quả hoàn chỉnh của trợ lý ảo vào lịch sử hội thoại sau khi stream xong
    if history and response_text:
        history.add_model_message(response_text)
