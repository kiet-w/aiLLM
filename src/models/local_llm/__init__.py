from typing import Any
from .send_message import send_message
from .stream_chat_async import stream_chat_async

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

class LocalLLMConnector:
    def __init__(self, local_base: str, model: str, api_key: str = "local") -> None:
        self.local_base: str = local_base
        self.model: str = model
        self.api_key: str = api_key
        self.local_client: Any = None
        self.last_usage_metadata: dict[str, int] | None = None
        
        if OpenAI:
            try:
                self.local_client = OpenAI(
                    base_url=self.local_base,
                    api_key=self.api_key
                )
            except Exception as e:
                print(f"[ERROR] Lỗi khởi tạo OpenAI Client cho Local LLM: {e}")

    send_message = send_message
    stream_chat_async = stream_chat_async
