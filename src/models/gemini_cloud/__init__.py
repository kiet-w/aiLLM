from google import genai
from .send_message import send_message
from .stream_chat_async import stream_chat_async

class GeminiCloudConnector:
    def __init__(self, api_key: str | None, model: str) -> None:
        self.api_key: str | None = api_key
        self.model: str = model
        self.client: genai.Client | None = None
        self.last_usage_metadata: dict[str, int] | None = None
        
        key = self.api_key
        if key and key != "your_api_key_here":
            try:
                self.client = genai.Client(api_key=key)
            except Exception as e:
                print(f"[ERROR] Lỗi khởi tạo Gemini Client: {e}")

    send_message = send_message
    stream_chat_async = stream_chat_async
