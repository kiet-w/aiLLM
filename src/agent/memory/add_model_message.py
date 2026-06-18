from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import ChatHistory

def add_model_message(self: "ChatHistory", message: str) -> None:
    self.history.append({"role": "assistant", "content": message})
