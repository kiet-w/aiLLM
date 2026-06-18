import sys
import asyncio
from src.utils.config import LOCAL_MODEL
from src.models.llm_client import stream_chat
from src.agent.memory import ChatHistory
from src.utils.cli_helper import print_banner, print_turn_stats
from .initialize_client import initialize_client

async def main_async() -> None:
    """
    Hàm entry point của ứng dụng chạy bất đồng bộ (Asynchronous Main Loop).
    Được gọi từ asyncio.run(main_async()) tại main.py.
    
    LUỒNG HOẠT ĐỘNG:
    1. Khởi tạo CLI Banner và các tài nguyên (client, history).
    2. Vòng lặp vô hạn (Chat Loop) chờ nhận diện input và streaming kết quả từ LLM.
    3. Thực hiện đo lường hiệu năng, token, chi phí và ghi lịch sử trò chuyện.
    """
    print_banner()
    
    # =========================================================================
    # 1. KHỞI TẠO CLIENT & LỊCH SỬ TRÒ CHUYỆN (COMPOSITION ROOT)
    # =========================================================================
    # initialize_client() đóng vai trò như một Composition Root để khởi tạo
    # các thành phần phụ thuộc của hệ thống (Connectors, API Keys, Base URL).
    client = await initialize_client()
    
    # Khởi tạo vùng nhớ in-memory ChatHistory dùng để quản lý ngữ cảnh hội thoại.
    history = ChatHistory()
    
    # Nạp lịch sử chat cũ từ file JSON (I/O đồng bộ, thực hiện nhanh lúc khởi chạy)
    history.load_from_file("chat_history.json")
    if history.history:
        print(f"📖 Đã nạp lại {len(history.history)} tin nhắn từ lịch sử trò chuyện cũ.")
    
    print("\n💬 Hãy nhập tin nhắn. Nhập 'exit' hoặc 'quit' để thoát chương trình.")
    print("-" * 60)
    
    # =========================================================================
    # 2. VÒNG LẶP CHAT CHÍNH (MAIN EVENT LOOP CYCLE)
    # =========================================================================
    while True:
        try:
            # -----------------------------------------------------------------
            # 2.1. ĐỌC DỮ LIỆU TỪ BÀN PHÍM (BLOCKING I/O TO THREAD POOL)
            # -----------------------------------------------------------------
            # Hàm input() là blocking I/O đồng bộ, nếu gọi trực tiếp trên Main Thread
            # sẽ làm đóng băng (freeze) Event Loop, không thể xử lý bất kỳ tác vụ nào khác.
            # Do đó, ta sử dụng asyncio.to_thread() để:
            #   - Đẩy hàm input() vào hàng đợi của ThreadPoolExecutor (Side Thread).
            #   - Worker Thread trong Thread Pool sẽ thực hiện lệnh input() và bị block chờ stdin.
            #   - Main Thread (Event Loop) tạm dừng (suspend) coroutine này và rảnh rỗi 100% 
            #     để xử lý tác vụ khác (nếu có) hoặc ngủ tiết kiệm tài nguyên hệ điều hành.
            #   - Khi người dùng nhấn Enter, Side Thread nhận chuỗi và báo cho Event Loop 
            #     để đánh thức coroutine này tiếp tục chạy.
            user_msg = (await asyncio.to_thread(input, "\n👤 Bạn: ")).strip()
            if not user_msg:
                continue
                
            # Xử lý sự kiện thoát chương trình chủ động
            if user_msg.lower() in ['exit', 'quit']:
                print("\n👋 Tạm biệt và hẹn gặp lại!")
                break  # Thoát vòng lặp while, đi tới quy trình shutdown
            
            # Thông báo trạng thái dựa trên cấu hình client sử dụng Local hay Cloud
            print(f"🤖 {'Local LLM (' + LOCAL_MODEL + ') đang xử lý...' if client.use_local else 'Gemini đang suy nghĩ...'}")
            print("🤖 Trả lời: ", end="", flush=True)
            
            # -----------------------------------------------------------------
            # 2.2. TIẾN HÀNH STREAM KẾT QUẢ BẤT ĐỒNG BỘ (SSE STREAM CONSUMPTION)
            # -----------------------------------------------------------------
            # stream_chat() trả về một asynchronous generator. Lệnh `async for` thực chất 
            # là việc gọi await liên tục trên generator.__anext__() để lấy từng chunk token.
            # Trong lúc chờ đợi byte mạng mới của mỗi chunk truyền từ socket về, coroutine 
            # này sẽ bị treo (suspend), nhường CPU để Event Loop ngủ ở mức OS (epoll/kqueue)
            # giúp tối ưu hóa tài nguyên CPU hệ thống gần như bằng 0.
            response_text = ""
            async for chunk in stream_chat(user_msg, history, client):
                print(chunk, end="", flush=True)
                response_text += chunk
            print() 
            
            # -----------------------------------------------------------------
            # 3. ĐO LƯỜNG HIỆU NĂNG & LƯU TRỮ (POST-TURN STATS & STORAGE)
            # -----------------------------------------------------------------
            # print_turn_stats: Sử dụng tiktoken để tính toán tokens thực tế, đối soát với 
            # usageMetadata nhận từ API và tính toán chi phí (cost) cho lượt chat.
            print_turn_stats(user_msg, response_text, history, client)
            
            # Ghi file lịch sử trò chuyện (I/O đồng bộ, được gọi sau khi hoàn thành lượt chat)
            history.save_to_file("chat_history.json")
            
        except KeyboardInterrupt:
            # Xử lý sự kiện tắt đột ngột bằng tổ hợp phím Ctrl+C
            # OS sẽ gửi tín hiệu SIGINT, Python chuyển thành ngoại lệ KeyboardInterrupt.
            # Ngoại lệ này được bắt và dọn dẹp sạch tài nguyên trước khi thoát tiến trình.
            print("\n\n👋 Tạm biệt!")
            sys.exit(0)
        except Exception as e:
            # Bắt toàn bộ các ngoại lệ khác (như lỗi kết nối API, lỗi ghi file) để tránh
            # việc chương trình bị sập đột ngột, đảm bảo vòng lặp chat tiếp tục hoạt động.
            print(f"\n❌ Đã xảy ra lỗi: {e}")
