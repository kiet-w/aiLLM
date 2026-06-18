import sys
import httpx
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import LocalLLMConnector
    from src.agent.memory import ChatHistory

async def stream_chat_async(self: "LocalLLMConnector", message: str, history: "ChatHistory | None" = None):
    """
    Kết nối bất đồng bộ và sinh kết quả dạng stream (SSE) từ Local LLM Server (Ollama, LM Studio, vLLM).
    Sử dụng endpoint OpenAI Compatibility Endpoint (/v1/chat/completions).
    """
    # -------------------------------------------------------------------------
    # 1. ĐỊNH DẠNG NGỮ CẢNH DƯỚI DẠNG OPENAI FORMAT
    # -------------------------------------------------------------------------
    # Các Local Server tuân thủ OpenAI spec yêu cầu mảng tin nhắn với cấu trúc
    # {"role": "user"|"assistant", "content": "..."}.
    if history:
        messages = history.get_openai_messages()
    else:
        messages = [{"role": "user", "content": message}]
        
    url = f"{self.local_base}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if self.api_key:
        headers["Authorization"] = f"Bearer {self.api_key}"
        
    # Chuẩn bị payload yêu cầu stream và tự động đính kèm thống kê token
    payload = {
        "model": self.model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True} # Yêu cầu server trả về usage ở chunk cuối
    }
    
    response_text = ""
    try:
        # ---------------------------------------------------------------------
        # 2. KHỞI TẠO HTTPX ASYNC CLIENT (NON-BLOCKING CONNECTION TO LOCAL SERVER)
        # ---------------------------------------------------------------------
        # Tạo kết nối TCP cục bộ phi chặn. Vì chạy trên localhost nên độ trễ TCP 
        # cực thấp (5-50ms) và không tốn chi phí TLS handshake.
        async with httpx.AsyncClient() as client:
            async with client.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
                if response.status_code != 200:
                    error_body = await response.aread()
                    yield f"Lỗi khi gọi Local LLM (HTTP {response.status_code}): {error_body.decode('utf-8', errors='ignore')}"
                    return
                
                # -----------------------------------------------------------------
                # 3. ĐỌC DÒNG SSE DỮ LIỆU TỪ MẠNG (LOCAL SERVER SSE PIPELINE)
                # -----------------------------------------------------------------
                # Phân tách luồng dữ liệu byte thành từng dòng dựa trên ký tự xuống dòng (\n)
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith("data: "):
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            choices = data.get("choices", [])
                            if choices:
                                delta = choices[0].get("delta", {})
                                chunk = delta.get("content", "")
                                if chunk:
                                    response_text += chunk
                                    yield chunk
                            
                            # -----------------------------------------------------
                            # 4. THU THẬP THÔNG SỐ TOKEN (LOCAL TOKENS AUDITING)
                            # -----------------------------------------------------
                            # Lấy metadata token từ server Local (nếu có hỗ trợ qua include_usage)
                            usage = data.get("usage")
                            if usage:
                                self.last_usage_metadata = {
                                    "prompt_tokens": usage.get("prompt_tokens", 0),
                                    "completion_tokens": usage.get("completion_tokens", 0),
                                    "total_tokens": usage.get("total_tokens", 0)
                                }
                                if history:
                                    history.last_usage_metadata = self.last_usage_metadata
                        except Exception as e:
                            print(f"Warning: Failed to parse SSE line JSON: {e}", file=sys.stderr)
    except Exception as e:
        yield f"Lỗi kết nối đến Local LLM: {e}. Hãy đảm bảo server Local LLM của bạn đang chạy ở {self.local_base}."
        return
        
    # Cập nhật phản hồi hoàn chỉnh của Local LLM vào lịch sử chat
    if history and response_text:
        history.add_model_message(response_text)
