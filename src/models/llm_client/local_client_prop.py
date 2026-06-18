from typing import TYPE_CHECKING, Any
from ..local_llm import LocalLLMConnector

if TYPE_CHECKING:
    from . import GeminiClient

def local_client_prop(self: "GeminiClient") -> Any:
    """Trả về instance của OpenAI Client nếu dùng Local LLM."""
    if self.use_local and isinstance(self.connector, LocalLLMConnector):
        return self.connector.local_client
    return None
