import json
import os
from typing import Any

class ChatHistory:
    def __init__(self) -> None:
        self.history: list[dict[str, str]] = []
        self.last_usage_metadata: dict[str, int] | None = None

    def add_user_message(self, message: str) -> None:
        self.history.append({"role": "user", "content": message})

    def add_model_message(self, message: str) -> None:
        self.history.append({"role": "assistant", "content": message})

    def get_openai_messages(self) -> list[dict[str, str]]:
        return list(self.history)

    def get_gemini_messages(self) -> list[dict[str, Any]]:
        gemini_msgs: list[dict[str, Any]] = []
        for msg in self.history:
            role = "user" if msg["role"] == "user" else "model"
            gemini_msgs.append({
                "role": role,
                "parts": [msg["content"]]
            })
        return gemini_msgs

    def clear(self) -> None:
        self.history = []

    def save_to_file(self, file_path: str) -> None:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)

    def load_from_file(self, file_path: str) -> None:
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                self.history = json.load(f)

