import sys
import httpx
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import LocalLLMConnector
    from src.agent.memory import ChatHistory

async def stream_chat_async(self: "LocalLLMConnector", message: str, history: "ChatHistory | None" = None):
    if history:
        messages = history.get_openai_messages()
    else:
        messages = [{"role": "user", "content": message}]
        
    url = f"{self.local_base}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if self.api_key:
        headers["Authorization"] = f"Bearer {self.api_key}"
        
    payload = {
        "model": self.model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True}
    }
    
    response_text = ""
    try:
        async with httpx.AsyncClient() as client:
            async with client.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
                if response.status_code != 200:
                    error_body = await response.aread()
                    yield f"Lỗi khi gọi Local LLM (HTTP {response.status_code}): {error_body.decode('utf-8', errors='ignore')}"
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
                            choices = data.get("choices", [])
                            if choices:
                                delta = choices[0].get("delta", {})
                                chunk = delta.get("content", "")
                                if chunk:
                                    response_text += chunk
                                    yield chunk
                            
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
        
    if history and response_text:
        history.add_model_message(response_text)
