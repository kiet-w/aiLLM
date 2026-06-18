from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import ChatHistory

def get_gemini_messages(self: "ChatHistory") -> list[dict[str, Any]]:
    gemini_msgs: list[dict[str, Any]] = []
    for msg in self.history:
        role = "user" if msg["role"] == "user" else "model"
        gemini_msgs.append({
            "role": role,
            "parts": [msg["content"]]
        })
    return gemini_msgs
