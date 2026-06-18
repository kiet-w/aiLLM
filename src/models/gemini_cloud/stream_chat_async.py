import sys
import httpx
import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import GeminiCloudConnector
    from src.agent.memory import ChatHistory

async def stream_chat_async(self: "GeminiCloudConnector", message: str, history: "ChatHistory | None" = None):
    if not self.api_key:
        yield "Lỗi: Chưa cấu hình GEMINI_API_KEY."
        return

    # Format contents
    if history:
        contents: list[dict[str, Any]] = []
        for msg in history.history:
            role = "user" if msg["role"] == "user" else "model"
            contents.append({
                "role": role,
                "parts": [{"text": msg["content"]}]
            })
    else:
        contents = [{"role": "user", "parts": [{"text": message}]}]
        
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:streamGenerateContent?alt=sse&key={self.api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {"contents": contents}
    
    response_text = ""
    try:
        async with httpx.AsyncClient() as client:
            async with client.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
                if response.status_code != 200:
                    error_body = await response.aread()
                    yield f"Lỗi khi gọi API Gemini (HTTP {response.status_code}): {error_body.decode('utf-8', errors='ignore')}"
                    return
                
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
                            candidates = data.get("candidates", [])
                            if candidates:
                                content = candidates[0].get("content", {})
                                parts = content.get("parts", [])
                                if parts:
                                    chunk = parts[0].get("text", "")
                                    if chunk:
                                        response_text += chunk
                                        yield chunk
                                        
                            # Trích xuất và lưu usage metadata để đo lường token chính xác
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
        
    if history and response_text:
        history.add_model_message(response_text)
