
from .add_user_message import add_user_message
from .add_model_message import add_model_message
from .get_openai_messages import get_openai_messages
from .get_gemini_messages import get_gemini_messages
from .clear import clear

class ChatHistory:
    def __init__(self) -> None:
        self.history: list[dict[str, str]] = []
        self.last_usage_metadata: dict[str, int] | None = None

    add_user_message = add_user_message
    add_model_message = add_model_message
    get_openai_messages = get_openai_messages
    get_gemini_messages = get_gemini_messages
    clear = clear
