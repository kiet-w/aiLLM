class LLMError(Exception):
    """Lỗi cơ sở cho tất cả lỗi liên quan đến LLM client."""
    pass

class LocalLLMConnectionError(LLMError):
    """Lỗi khi không thể kết nối đến Local LLM Server."""
    pass

class CloudLLMError(LLMError):
    """Lỗi phát sinh khi gọi API của Cloud Gemini."""
    pass
