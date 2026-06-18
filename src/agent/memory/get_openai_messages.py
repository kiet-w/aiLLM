from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import ChatHistory

def get_openai_messages(self: "ChatHistory") -> list[dict[str, str]]:
    return self.history
