---
date: 2026-06-18
type: explanation
tags: [documentation, explanation, phase1, threading]
ai-first: true
description: "Giải thích cơ chế chạy non-blocking input trên Side Thread bằng ainput() helper (bọc asyncio.to_thread()) dựa trên mã nguồn"
---
## For future Claude
This note is a technical explanation of the side-thread non-blocking input execution in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# Tài liệu Kỹ thuật: Cơ chế Side Thread & Non-blocking Input Loop

Tài liệu này giải thích chi tiết cơ chế **Side Thread** (Luồng phụ/Thread Pool) được sử dụng để xử lý việc đọc dữ liệu từ người dùng thông qua giao diện dòng lệnh (CLI) mà không gây tắc nghẽn (blocking) vòng lặp sự kiện bất đồng bộ chính (`asyncio event loop`) của ứng dụng.

---

## 1. Vấn đề của luồng đơn (Single-threaded) trong Asyncio

Trong Python, thư viện `asyncio` hoạt động dựa trên cơ chế đơn luồng điều phối sự kiện (**Event Loop**). Điều này có nghĩa là mọi tác vụ bất đồng bộ (`coroutine`) đều chạy luân phiên trên cùng một luồng (thread) chính của hệ điều hành.

Khi ứng dụng cần tương tác với người dùng qua terminal, hàm tiêu chuẩn được sử dụng là:
```python
user_input = input("You: ")
```

### Hậu quả của việc gọi `input()` trực tiếp:
Hàm `input()` là một hàm **blocking (đồng bộ và gây nghẽn)**. Khi được thực thi, nó sẽ tạm dừng (block) toàn bộ luồng đang chạy để đợi hệ điều hành báo hiệu người dùng đã nhấn phím Enter. 
Nếu gọi trực tiếp trong Event Loop:
- Toàn bộ Event Loop của ứng dụng bị đóng băng hoàn toàn.
- Không có tác vụ nền (background tasks), bộ định thời (timers), hay luồng dữ liệu streaming nào từ LLM có thể tiếp tục chạy hay cập nhật.

---

## 2. Giải pháp: Helper `ainput()` bọc `asyncio.to_thread()`

Để giải quyết vấn đề nghẽn luồng trên, dự án sử dụng helper `ainput()` (định nghĩa tại `src/utils/helpers.py`), bên trong bọc `asyncio.to_thread()` (được giới thiệu từ Python 3.9+). Phương thức này cho phép chạy một hàm đồng bộ/blocking trên một luồng khác biệt hoàn toàn (được gọi là **Side Thread** hoặc **Worker Thread** nằm trong **Thread Pool** mặc định của hệ thống).

### Định nghĩa helper `ainput()`:
```python
# src/utils/helpers.py (Dòng 5-14)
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
```

### Cú pháp sử dụng trong Dự án:
```python
user_msg = await ainput("\n👤 Bạn: ")
```

### Giải cấu trúc lệnh (bên trong `ainput`):
1. **`asyncio.to_thread(func, *args, **kwargs)`**:
   - `func = input`: Truyền tham chiếu đến hàm blocking `input` (chú ý không có dấu ngoặc tròn `()`, vì ta chỉ truyền tham chiếu chứ không gọi trực tiếp).
   - `*args = prompt`: Chuỗi prompt sẽ được chuyển tiếp làm đối số đầu vào cho hàm `input()`.
   - Dưới phần xử lý ngầm, `asyncio` tự động nạp hàm này vào bộ thực thi mặc định của hệ thống là `concurrent.futures.ThreadPoolExecutor` (một Thread Pool quản lý nhóm các Side Threads).
2. **`await ...`**: Yêu cầu Event Loop tạm dừng coroutine hiện tại và nhường quyền kiểm soát cho các coroutine khác. Event Loop sẽ tiếp tục chạy bình thường trên luồng chính trong khi hàm `input()` đang "đóng băng" chờ đợi người dùng trên luồng phụ (**Side Thread**). Khi người dùng nhấn Enter, Side Thread hoàn thành nhiệm vụ, đẩy kết quả về Event Loop, và coroutine được tiếp tục (`resume`).
3. **`.strip()`**: Được gọi bên trong `ainput()` để tự động loại bỏ khoảng trắng thừa ở đầu/cuối chuỗi trước khi trả về.

---

## 3. Sơ đồ Hoạt động của Side Thread

Dưới đây là sơ đồ luồng dữ liệu và trạng thái hoạt động giữa Luồng chính (Event Loop) và Luồng phụ (Side Thread):

![[../diagram/side_thread_flow.svg]]

👉 **[[../diagram/side_thread_flow.excalidraw|Mở bảng vẽ Excalidraw để chỉnh sửa]]**

```
 Luồng chính (Event Loop Thread)                  Luồng phụ (Side Thread Pool)
─────────────────────────────────                  ────────────────────────────
 [Khởi chạy main_async()]
         │
         ▼
 [Gọi ainput() → asyncio.to_thread(input, ...)] ──(Ủy quyền)──► [Bắt đầu chạy input()]
         │                                                   │
         ▼ (Trạng thái: AWAIT)                               ▼ (Trạng thái: BLOCKING)
 (Nhường luồng chính cho tác vụ khác)               (Đóng băng chờ phím từ bàn phím)
         │                                                   │
         │                                           [Người dùng nhập & nhấn Enter]
         │                                                   │
  (Nhận tín hiệu hoàn tất) ◄────────(Trả về kết quả)─────────┘
         │
         ▼
 [Nhận chuỗi đầu vào (user_msg)]
         │
         ▼
 [Tiến hành stream_chat từ LLM]
```

---

## 4. Các Vị trí áp dụng trong Codebase

Cơ chế này được áp dụng tại 2 vị trí quan trọng thông qua helper `ainput()` (từ [src/utils/helpers.py](file:///home/baudui/Downloads/llm/src/utils/helpers.py)):

### Vị trí 1: Vòng lặp Chat chính
Trong tệp [main_loop.py](file:///home/baudui/Downloads/llm/src/cli/main_loop.py) (Dòng 30):
```python
user_msg = await ainput("\n👤 Bạn: ")
```
*   **Mục đích**: Nhận tin nhắn từ người dùng một cách bất đồng bộ để vòng lặp CLI có thể tiếp tục chờ đợi mà không làm treo các kết nối HTTP SSE stream hoặc các tiến trình thu thập chỉ số nền.

### Vị trí 2: Nhập API Key dự phòng
Trong tệp [initialize.py](file:///home/baudui/Downloads/llm/src/llm/initialize.py) (Dòng 9):
```python
user_key = await ainput("👉 Nhập API Key của bạn (hoặc nhấn Enter để dùng Mock Mode): ")
```
*   **Mục đích**: Tạm dừng quá trình khởi tạo client để hỏi API Key của người dùng trực tiếp trên Terminal trong trường hợp tệp cấu hình `.env` chưa có khóa API, đảm bảo chương trình không bị lỗi luồng lúc khởi động.

---

## 5. Lợi ích và Ý nghĩa của Thiết kế
1. **Đóng gói logic phi chặn vào helper**: Helper `ainput()` tập trung logic `asyncio.to_thread` + `.strip()` + xử lý lỗi vào một nơi duy nhất, tránh lặp lại mã ở nhiều vị trí và dễ dàng bảo trì.
2. **Ngắn gọn và dễ hiểu hơn**: Loại bỏ các dòng code phụ trợ dài dòng để lấy Event Loop (`loop = asyncio.get_running_loop()`) và gọi qua executor (`loop.run_in_executor(None, ...)`).
3. **Giữ ứng dụng phản hồi mượt mà**: Việc chạy `input` ở luồng phụ giúp luồng chính luôn sẵn sàng xử lý các sự kiện mạng (I/O) hoặc các tiến trình đếm token song song.
4. **Tương thích CLI hoàn hảo**: Giữ nguyên cơ chế tương tác dạng console truyền thống của Python nhưng vẫn tích hợp hoàn hảo vào kiến trúc bất đồng bộ phức tạp phía sau.
5. **Mẫu thiết kế Thread Pool**: Không cần tự khởi tạo và quản lý thread thủ công (tránh được rủi ro rò rỉ bộ nhớ/thread leak), mà tận dụng triệt để cơ chế tối ưu của `ThreadPoolExecutor` có sẵn trong Python.
