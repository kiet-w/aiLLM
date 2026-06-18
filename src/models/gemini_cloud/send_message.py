from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import GeminiCloudConnector
    from src.agent.memory import ChatHistory

def send_message(self: "GeminiCloudConnector", message: str, history: "ChatHistory | None" = None) -> str:
    if not self.client:
        return "Error: Gemini Client chưa được cấu hình đúng. Vui lòng kiểm tra lại API Key hoặc bật USE_LOCAL_LLM trong file .env."
    
    try:
        client_any: Any = self.client
        if history:
            history.add_user_message(message)
            response = client_any.models.generate_content(
                model=self.model,
                contents=history.get_gemini_messages()
            )
            response_text = response.text or ""
            history.add_model_message(response_text)
            return response_text
        else:
            response = client_any.models.generate_content(
                model=self.model,
                contents=message
            )
            return response.text or ""
    except Exception as e:
        return f"Lỗi khi gọi API Gemini: {str(e)}"
