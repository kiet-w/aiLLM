import requests
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from . import LocalLLMConnector
    from src.agent.memory import ChatHistory

def send_message(self: "LocalLLMConnector", message: str, history: "ChatHistory | None" = None) -> str:
    # Chuẩn bị lịch sử tin nhắn
    if history:
        history.add_user_message(message)
        messages = history.get_openai_messages()
    else:
        messages = [{"role": "user", "content": message}]

    # Sử dụng OpenAI SDK nếu đã cài đặt
    if self.local_client:
        try:
            response: Any = self.local_client.chat.completions.create(
                model=self.model,
                messages=cast(Any, messages)
            )
            response_text = str(response.choices[0].message.content or "")
            if history:
                history.add_model_message(response_text)
            return response_text
        except Exception as e:
            return f"Lỗi gọi Local LLM (qua OpenAI SDK): {e}"
    else:
        # Fallback sang gọi HTTP request thuần (không cần cài thư viện openai)
        try:
            url = f"{self.local_base}/chat/completions"
            headers = {"Content-Type": "application/json"}
            data = {
                "model": self.model,
                "messages": messages
            }
            res = requests.post(url, headers=headers, json=data, timeout=60)
            res.raise_for_status()
            response_json = res.json()
            response_text = str(response_json["choices"][0]["message"]["content"] or "")
            if history:
                history.add_model_message(response_text)
            return response_text
        except Exception as e:
            return f"Lỗi gọi Local LLM (qua HTTP Request): {e}. Hãy đảm bảo server Local LLM của bạn đang chạy ở {self.local_base}."
