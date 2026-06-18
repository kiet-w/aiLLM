import tiktoken

def count_tokens_tiktoken(text: str, is_local: bool = True, is_input: bool = False) -> int:
    """
    Đếm số lượng token bằng tiktoken, tự động calibrate theo model (local hoặc cloud) và vai trò (input/output)
    để khớp với API usage thực tế.
    """
    try:
        encoding = tiktoken.get_encoding("cl100k_base")
        raw_count = len(encoding.encode(text))
        if is_local:
            if is_input:
                return raw_count + 14  # Thêm overhead của chat template (tags, headers)
            else:
                return int(raw_count * 1.2)  # Scale cho vocabulary của Llama 3
        else:
            if is_input:
                return raw_count + 6   # Overhead của Gemini
            else:
                return int(raw_count * 1.05) # Scale cho vocabulary của Gemini
    except Exception:
        # Fallback khi tiktoken gặp lỗi
        return len(text.split())
