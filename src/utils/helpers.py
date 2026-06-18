import asyncio
import tiktoken
from src.utils.logger import logger

async def ainput(prompt: str) -> str:
    """
    Asynchronous input helper bọc quanh blocking synchronous input().
    Chạy hàm input() trên Side Thread của ThreadPoolExecutor để giữ Event Loop phi chặn.
    """
    try:
        return (await asyncio.to_thread(input, prompt)).strip()
    except Exception as e:
        logger.error(f"Lỗi khi đọc dữ liệu từ bàn phím: {e}")
        return ""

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
    except Exception as e:
        logger.warning(f"Lỗi khi dùng tiktoken để đếm token, fallback sang đếm từ: {e}")
        return len(text.split())

def calculate_cost(input_tokens: int, output_tokens: int, use_local: bool) -> float:
    """
    Tính toán cost ước tính (USD) cho lượt chat hiện tại.
    Gemini 2.5 Flash pricing:
    - Input: $0.30 / 1,000,000 tokens
    - Output: $2.50 / 1,000,000 tokens
    Local LLM: $0.0
    """
    if use_local:
        return 0.0
    input_rate = 0.30 / 1_000_000
    output_rate = 2.50 / 1_000_000
    return (input_tokens * input_rate) + (output_tokens * output_rate)
