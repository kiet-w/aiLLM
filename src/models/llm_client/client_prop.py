from typing import TYPE_CHECKING, Any
from ..gemini_cloud import GeminiCloudConnector

if TYPE_CHECKING:
    from . import GeminiClient

def client_prop(self: "GeminiClient") -> Any:
    """Trả về instance của Google GenAI Client nếu dùng Cloud."""
    if not self.use_local and isinstance(self.connector, GeminiCloudConnector):
        return self.connector.client
    return None
