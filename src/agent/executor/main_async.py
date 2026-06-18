import sys
import asyncio
from src.utils.config import LOCAL_MODEL
from src.models.llm_client import stream_chat
from src.agent.memory import ChatHistory
from src.utils.cli_helper import print_banner, print_turn_stats
from .initialize_client import initialize_client

async def main_async() -> None:
    print_banner()
    
    # 1. Khởi tạo client trực tiếp tại loop.py làm Composition Root
    client = await initialize_client()
    history = ChatHistory()
    history.load_from_file("chat_history.json")
    if history.history:
        print(f"📖 Đã nạp lại {len(history.history)} tin nhắn từ lịch sử trò chuyện cũ.")
    
    print("\n💬 Hãy nhập tin nhắn. Nhập 'exit' hoặc 'quit' để thoát chương trình.")
    print("-" * 60)
    
    # 2. Vòng lặp chat chính
    while True:
        try:
            user_msg = (await asyncio.to_thread(input, "\n👤 Bạn: ")).strip()
            if not user_msg:
                continue
                
            if user_msg.lower() in ['exit', 'quit']:
                print("\n👋 Tạm biệt và hẹn gặp lại!")
                break
            
            # Thông báo trạng thái suy nghĩ
            print(f"🤖 {'Local LLM (' + LOCAL_MODEL + ') đang xử lý...' if client.use_local else 'Gemini đang suy nghĩ...'}")
            print("🤖 Trả lời: ", end="", flush=True)
            
            # Tiến hành Stream kết quả
            response_text = ""
            async for chunk in stream_chat(user_msg, history, client):
                print(chunk, end="", flush=True)
                response_text += chunk
            print() 
            
            # 3. In thống kê lượt chat thông qua cli_helper trong thư mục utils/
            print_turn_stats(user_msg, response_text, history, client)
            history.save_to_file("chat_history.json")
            
        except KeyboardInterrupt:
            print("\n\n👋 Tạm biệt!")
            sys.exit(0)
        except Exception as e:
            print(f"\n❌ Đã xảy ra lỗi: {e}")
