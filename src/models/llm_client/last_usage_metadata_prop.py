from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import GeminiClient

def get_last_usage_metadata(self: "GeminiClient") -> dict[str, int] | None:
    return self.connector.last_usage_metadata

def set_last_usage_metadata(self: "GeminiClient", value: dict[str, int] | None) -> None:
    self.connector.last_usage_metadata = value
