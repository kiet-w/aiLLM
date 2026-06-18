import os
from typing import Any
from dotenv import load_dotenv

from ..gemini_cloud import GeminiCloudConnector
from ..local_llm import LocalLLMConnector
from .client_prop import client_prop
from .local_client_prop import local_client_prop
from .last_usage_metadata_prop import get_last_usage_metadata, set_last_usage_metadata
from .send_message import send_message
from .stream_chat_async import stream_chat_async
from .stream_chat import stream_chat

__all__ = ["GeminiClient", "stream_chat"]

class GeminiClient:
    def __init__(self, api_key: str | None = None, model: str | None = None, use_local: bool | None = None, local_base: str | None = None) -> None:
        load_dotenv()
        
        self.use_local = use_local if use_local is not None else (os.getenv("USE_LOCAL_LLM", "true").lower() == "true")
        self.local_base = local_base or os.getenv("LOCAL_API_BASE") or "http://localhost:11434/v1"
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.connector: LocalLLMConnector | GeminiCloudConnector
        
        if self.use_local:
            self.model = model or os.getenv("LOCAL_MODEL") or "llama3.2:3b"
            self.connector = LocalLLMConnector(
                local_base=self.local_base,
                model=self.model,
                api_key=os.getenv("LOCAL_API_KEY") or "local"
            )
        else:
            self.model = model or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
            self.connector = GeminiCloudConnector(
                api_key=self.api_key,
                model=self.model
            )

    @property
    def client(self) -> Any:
        return client_prop(self)

    @property
    def local_client(self) -> Any:
        return local_client_prop(self)

    @property
    def last_usage_metadata(self) -> dict[str, int] | None:
        return get_last_usage_metadata(self)

    @last_usage_metadata.setter
    def last_usage_metadata(self, value: dict[str, int] | None) -> None:
        set_last_usage_metadata(self, value)

    send_message = send_message
    stream_chat_async = stream_chat_async
