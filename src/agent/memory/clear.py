from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import ChatHistory

def clear(self: "ChatHistory") -> None:
    self.history = []
