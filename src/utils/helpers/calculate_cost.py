def calculate_cost(input_tokens: int, output_tokens: int, use_local: bool) -> float:
    """
    Tính toán cost ước tính (USD) cho turn hiện tại.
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
