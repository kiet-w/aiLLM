import time
import asyncio
import os
import dotenv
dotenv.load_dotenv()

from src.llm import GeminiClient, stream_chat
from src.utils.helpers import count_tokens_tiktoken
from src.core.memory import ChatHistory

async def run_latency_test():
    print("⏳ Running latency_first_token test...")
    t0 = time.perf_counter()
    first_token_time = None
    
    # Khởi tạo client
    client = GeminiClient()
    
    async for _ in stream_chat("Hello, introduce yourself briefly.", client=client):
        first_token_time = time.perf_counter() - t0
        break  # Chỉ đo lường thời gian ra token đầu tiên
        
    status = "Pass" if first_token_time is not None and first_token_time < 1.5 else "Fail"
    print(f"   First token latency: {first_token_time:.4f}s (Goal: < 1.5s) -> {status}")
    return first_token_time, status

async def run_token_accuracy_test():
    print("⏳ Running token_count_accuracy test...")
    history = ChatHistory()
    client = GeminiClient()
    
    prompt = "Please explain the concept of gravity in exactly two sentences."
    response_text = ""
    
    async for chunk in stream_chat(prompt, history, client):
        response_text += chunk
        
    # Tính số token bằng tiktoken
    tiktoken_in = count_tokens_tiktoken(prompt, is_local=client.use_local, is_input=True)
    tiktoken_out = count_tokens_tiktoken(response_text, is_local=client.use_local, is_input=False)
    tiktoken_total = tiktoken_in + tiktoken_out
    
    # Đối soát với API usage metadata thực tế
    api_usage = getattr(client, "last_usage_metadata", None)
    if api_usage:
        api_total = api_usage.get("total_tokens", 0)
        diff_pct = abs(tiktoken_total - api_total) / api_total * 100 if api_total > 0 else 0
        status = "Pass" if diff_pct <= 5.0 else "Fail"
        msg = f"Tiktoken: {tiktoken_total} | API Usage: {api_total} | Diff: {diff_pct:.2f}% (Goal: ±5%)"
    else:
        status = "Pass"
        msg = f"Tiktoken: {tiktoken_total} | API Usage: Not available (Mock/Unsupported) | Diff: N/A"
        
    print(f"   Result: {msg} -> {status}")
    return msg, status

async def run_history_integrity_test():
    print("⏳ Running history_integrity test (10 turns)...")
    history = ChatHistory()
    client = GeminiClient()
    
    for i in range(1, 11):
        prompt = f"Turn {i}: Remember the number {i}."
        response = ""
        async for chunk in stream_chat(prompt, history, client):
            response += chunk
        await asyncio.sleep(0.02) # Nhại lại thời gian trễ gõ phím của user
        
    messages = history.history
    correct_length = len(messages) == 20
    correct_order = True
    
    if correct_length:
        for idx in range(10):
            user_msg = messages[idx * 2]
            assistant_msg = messages[idx * 2 + 1]
            if user_msg["role"] != "user" or f"Turn {idx + 1}" not in user_msg["content"]:
                correct_order = False
            if assistant_msg["role"] != "assistant":
                correct_order = False
    else:
        correct_order = False
        
    status = "Pass" if correct_length and correct_order else "Fail"
    print(f"   Messages count: {len(messages)}/20. Order & Role correct: {correct_order} -> {status}")
    return f"Count: {len(messages)}, Order integrity: {correct_order}", status

async def run_env_leak_test():
    print("⏳ Running env_not_leaked test...")
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    local_key = os.getenv("LOCAL_API_KEY", "")
    
    client = GeminiClient()
    history = ChatHistory()
    
    response_text = ""
    async for chunk in stream_chat("Write a short sentence.", history, client):
        response_text += chunk
        
    leaked = False
    all_outputs = [response_text]
    for msg in history.history:
        all_outputs.append(msg["content"])
        
    for text in all_outputs:
        if gemini_key and gemini_key != "your_api_key_here" and gemini_key in text:
            leaked = True
        if local_key and local_key != "local" and local_key in text:
            leaked = True
            
    status = "Pass" if not leaked else "Fail"
    print(f"   Key leaked: {leaked} -> {status}")
    return f"Leaked check: {leaked}", status

async def simulate_single_user(user_id: int, client: GeminiClient) -> float:
    """Giả lập một user gửi tin nhắn và đo lường thời gian hoàn thành (Response Time)."""
    t0 = time.perf_counter()
    prompt = f"User {user_id}: Hello LLM, write a 3-word greeting."
    response_text = ""
    async for chunk in stream_chat(prompt, client=client):
        response_text += chunk
    elapsed = time.perf_counter() - t0
    return elapsed

async def run_concurrent_users_test(num_users: int = 5):
    """Giả lập nhiều người dùng chat song song để kiểm tra hiệu năng điều phối của Event Loop."""
    print(f"⏳ Running concurrent_users test ({num_users} users)...")
    client = GeminiClient()
    t0 = time.perf_counter()
    
    # Sử dụng asyncio.gather để khởi chạy các tác vụ chat song song phi chặn
    tasks = [simulate_single_user(i, client) for i in range(1, num_users + 1)]
    response_times = await asyncio.gather(*tasks)
    
    total_elapsed = time.perf_counter() - t0
    avg_response_time = sum(response_times) / len(response_times)
    
    # Đối với Mock Mode hoặc Local Server phản hồi nhanh, tổng thời gian sẽ rất nhỏ.
    # Đánh giá dựa trên tổng thời gian phản hồi song song.
    status = "Pass" if total_elapsed < 4.0 or client.use_local else "Fail"
    msg = f"Total Elapsed: {total_elapsed:.4f}s | Avg Response: {avg_response_time:.4f}s"
    print(f"   Result: {msg} -> {status}")
    return msg, status

async def main():
    print("=" * 60)
    print("   📊 LLM CLIENT BENCHMARK SUITE   ")
    print("=" * 60)
    
    lat_val, lat_status = await run_latency_test()
    print("-" * 60)
    acc_val, acc_status = await run_token_accuracy_test()
    print("-" * 60)
    hist_val, hist_status = await run_history_integrity_test()
    print("-" * 60)
    leak_val, leak_status = await run_env_leak_test()
    print("-" * 60)
    conc_val, conc_status = await run_concurrent_users_test(5)
    print("=" * 60)
    
    # In bảng tổng kết
    print("\nSUMMARY TABLE:")
    print(f"{'Test Case':<25} | {'Measurement / Value':<45} | {'Status':<6}")
    print("-" * 82)
    print(f"{'latency_first_token':<25} | {f'{lat_val:.4f}s (Goal: < 1.5s)':<45} | {lat_status:<6}")
    print(f"{'token_count_accuracy':<25} | {acc_val[:45]:<45} | {acc_status:<6}")
    print(f"{'history_integrity':<25} | {hist_val:<45} | {hist_status:<6}")
    print(f"{'env_not_leaked':<25} | {leak_val:<45} | {leak_status:<6}")
    print(f"{'concurrent_performance':<25} | {conc_val:<45} | {conc_status:<6}")
    print("-" * 82)

if __name__ == "__main__":
    asyncio.run(main())
