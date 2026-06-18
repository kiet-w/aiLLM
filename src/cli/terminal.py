from typing import TYPE_CHECKING, Any
from src.utils.helpers import count_tokens_tiktoken, calculate_cost

if TYPE_CHECKING:
    from src.llm import BaseLLMClient
    from src.core.memory import ChatHistory

def print_banner() -> None:
    """In banner giới thiệu chương trình lên terminal."""
    print("=" * 60)
    print("   🚀 CHƯƠNG TRÌNH TRÒ CHUYỆN VỚI TRỢ LÝ ẢO LLM (STREAM & ASYNC) 🚀   ")
    print("=" * 60)

def print_turn_stats(user_msg: str, response_text: str, history: "ChatHistory | None", client: "BaseLLMClient") -> None:
    """Tính toán và hiển thị thông số lượng tokens và chi phí ước tính của lượt chat."""
    # 1. Tính Input Tokens (Tính cả ngữ cảnh lịch sử trước đó nếu có)
    input_tokens = 0
    if history and len(history.history) > 1:
        for msg in history.history[:-1]:
            is_user = msg["role"] == "user"
            input_tokens += count_tokens_tiktoken(msg["content"], is_local=client.use_local, is_input=is_user)
    else:
        input_tokens = count_tokens_tiktoken(user_msg, is_local=client.use_local, is_input=True)
        
    # 2. Tính Output Tokens & Cost
    output_tokens = count_tokens_tiktoken(response_text, is_local=client.use_local, is_input=False)
    total_tokens = input_tokens + output_tokens
    cost = calculate_cost(input_tokens, output_tokens, client.use_local)
    
    # 3. Lấy thông số thực tế từ API để đối soát hiệu năng
    api_usage: Any = getattr(client, "last_usage_metadata", None)
    
    # 4. In kết quả lên màn hình
    print("-" * 60)
    print(f"📊 Turn Stats (Tiktoken): Input: {input_tokens} | Output: {output_tokens} | Total: {total_tokens}")
    if api_usage:
        print(f"   API Usage Metadata  : Input: {api_usage.get('prompt_tokens')} | Output: {api_usage.get('completion_tokens')} | Total: {api_usage.get('total_tokens')}")
    
    if client.use_local:
        print("   Cost ước tính       : $0.00 (Chế độ Local LLM)")
    else:
        print(f"   Cost ước tính       : ${cost:.6f}")
    print("-" * 60)
