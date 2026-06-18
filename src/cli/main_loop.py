import sys
import asyncio
from src.utils.config import LOCAL_MODEL
from src.llm import stream_chat, initialize_client
from src.core.memory import ChatHistory
from src.cli.terminal import print_banner, print_turn_stats
from src.utils.helpers import ainput
from src.utils.logger import logger

async def main_async() -> None:
    """
    Vòng lặp tương tác dòng lệnh (Interactive Main Loop) bất đồng bộ.
    Đóng vai trò điều phối luồng trò chuyện giữa User và các mô hình LLM.
    """
    print_banner()
    
    # 1. Khởi tạo Client & History thông qua Composition Root
    client = await initialize_client()
    history = ChatHistory()
    history.load_from_file("chat_history.json")
    if history.history:
        logger.info(f"📖 Đã nạp lại {len(history.history)} tin nhắn từ lịch sử trò chuyện cũ.")
    
    print("\n💬 Hãy nhập tin nhắn. Nhập 'exit' hoặc 'quit' để thoát chương trình.")
    print("-" * 60)
    
    # 2. Vòng lặp Chat vô hạn
    while True:
        try:
            # Sử dụng helper ainput phi chặn (đảm bảo Event Loop rảnh rỗi chờ I/O)
            user_msg = await ainput("\n👤 Bạn: ")
            if not user_msg:
                continue
                
            if user_msg.lower() in ['exit', 'quit']:
                print("\n👋 Tạm biệt và hẹn gặp lại!")
                break
            
            # Thông báo trạng thái xử lý
            status_msg = f"Local LLM ({LOCAL_MODEL}) đang xử lý..." if client.use_local else "Gemini đang suy nghĩ..."
            print(f"🤖 {status_msg}")
            print("🤖 Trả lời: ", end="", flush=True)
            
            # 3. Stream phản hồi bất đồng bộ
            response_text = ""
            async for chunk in stream_chat(user_msg, history, client):
                print(chunk, end="", flush=True)
                response_text += chunk
            print() 
            
            # 4. In thông số lượt chat và ghi lịch sử hội thoại
            print_turn_stats(user_msg, response_text, history, client)
            history.save_to_file("chat_history.json")
            
        except KeyboardInterrupt:
            print("\n\n👋 Tạm biệt!")
            sys.exit(0)
        except Exception as e:
            logger.error(f"Đã xảy ra lỗi hệ thống trong vòng lặp chính: {e}")
