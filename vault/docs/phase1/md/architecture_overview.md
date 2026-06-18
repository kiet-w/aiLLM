---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Tổng quan kiến trúc phân lớp của dự án LLM"
---
## For future Claude
This note is a technical explanation of the layered architecture overview in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

Dưới đây là giải thích chi tiết về toàn bộ luồng trong thư mục `src/`:

Dự án này là một ứng dụng trò chuyện không đồng bộ (asynchronous), streaming được thiết kế để tương tác với các mô hình ngôn ngữ lớn (LLM), hỗ trợ cả API đám mây (Google Gemini) và LLM chạy cục bộ (tương thích OpenAI).

### **Tổng quan Kiến trúc và Luồng Dữ liệu:**

![[../diagram/architecture_overview.svg]]

Kiến trúc cốt lõi của ứng dụng dựa trên **Mẫu thiết kế Strategy Pattern**, được triển khai trong thư mục `src/models`.

*   **`GeminiClient`**: Đây là giao diện trung tâm (`Context`) của ứng dụng, chịu trách nhiệm điều phối các cuộc gọi LLM. Nó sẽ ủy quyền việc giao tiếp với LLM cho một trong hai "chiến lược" cụ thể:
    *   **`GeminiCloudConnector`**: Dành cho Google Gemini Cloud API.
    *   **`LocalLLMConnector`**: Dành cho bất kỳ máy chủ LLM cục bộ nào tương thích với API của OpenAI (ví dụ: Ollama).
*   **`USE_LOCAL_LLM`**: Việc lựa chọn giữa chiến lược cục bộ hay đám mây được quyết định bởi cờ `USE_LOCAL_LLM` trong file `.env`.
*   **Streaming nhất quán**: Một điểm đáng chú ý là cả hai connector (Cloud và Local) đều sử dụng thư viện `httpx` để thực hiện các yêu cầu HTTP thô và phân tích cú pháp Server-Sent Events (SSE) thủ công để streaming. Điều này cho thấy một lựa chọn thiết kế có chủ đích để kiểm soát đồng nhất quá trình streaming và phân tích phản hồi, thay vì phụ thuộc hoàn toàn vào các SDK (như `google.genai` hay `openai`).

Toàn bộ luồng ứng dụng được điều phối trong **`src/agent/executor/main_async.py`**, đóng vai trò là "Composition Root" của ứng dụng. Nó khởi tạo tất cả các thành phần chính và chứa vòng lặp trò chuyện chính, bao gồm:

1.  Nhận đầu vào từ người dùng.
2.  Gọi phương thức streaming của client (`stream_chat_async`).
3.  Client ủy quyền cuộc gọi này cho connector đang hoạt động (chiến lược đã chọn).
4.  Connector stream phản hồi trở lại qua các lớp, và kết quả được in ra console.
5.  Sau khi stream hoàn tất, ứng dụng sử dụng các tiện ích từ `src/utils` để tính toán và in ra các thống kê chi tiết về token và chi phí, dựa trên `usageMetadata` được thu thập trong quá trình stream.

### **Các Thành phần Chính và Tương tác:**

*   **`src/agent/executor/main_async.py`**:
    *   **Mục đích**: Điểm vào chính và điều phối toàn bộ ứng dụng.
    *   **Luồng**: Khởi tạo `GeminiClient` và đối tượng `ChatHistory`. Thực hiện vòng lặp trò chuyện, xử lý đầu vào người dùng, gọi LLM và xử lý đầu ra streaming.
*   **`src/models/llm_client/__init__.py`**:
    *   **Mục đích**: Định nghĩa lớp `GeminiClient`, giao diện chính của ứng dụng.
    *   **Luồng**: Triển khai Strategy pattern, giữ tham chiếu đến một `connector` cụ thể (`LocalLLMConnector` hoặc `GeminiCloudConnector`).
*   **`src/utils/config.py`**:
    *   **Mục đích**: Tập trung tất cả các cấu hình dựa trên biến môi trường.
    *   **Luồng**: Biến `USE_LOCAL_LLM` là công tắc chính quyết định chiến lược LLM mà `GeminiClient` sẽ sử dụng.
*   **`src/models/gemini_cloud/stream_chat_async.py`**:
    *   **Mục đích**: Triển khai cụ thể chiến lược streaming cho Gemini API.
    *   **Luồng**: Xử lý cấp thấp các kết nối HTTP bằng `httpx` và phân tích cú pháp SSE thủ công, bao gồm cả việc trích xuất `usageMetadata` quan trọng.
*   **`src/models/local_llm/stream_chat_async.py`**:
    *   **Mục đích**: Triển khai cụ thể chiến lược streaming cho các API tương thích OpenAI cục bộ.
    *   **Luồng**: Tương tự như triển khai Gemini, sử dụng `httpx` và xử lý dữ liệu sử dụng từ các máy chủ cục bộ.
*   **`src/agent/memory/__init__.py`**:
    *   **Mục đích**: Định nghĩa lớp `ChatHistory`, chịu trách nhiệm quản lý trạng thái hội thoại.
    *   **Luồng**: Cung cấp các phương thức để thêm tin nhắn và định dạng lịch sử để phù hợp với yêu cầu của các API LLM khác nhau (OpenAI/Local LLM và Gemini).
*   **`src/utils/cli_helper/print_turn_stats.py`**:
    *   **Mục đích**: Cung cấp phản hồi cho người dùng sau mỗi lượt trò chuyện.
    *   **Luồng**: Sử dụng `last_usage_metadata` từ client, các hàm trợ giúp (`calculate_cost`, `count_tokens_tiktoken`) và dữ liệu từ vòng lặp chính để tóm tắt chi tiết mỗi lượt trò chuyện.

### **Điểm đặc biệt:**

*   **Mã hóa bất thường và Refactor**: Ban đầu, các phương thức của lớp `ChatHistory` được định nghĩa trong các file riêng biệt rồi được gán động vào lớp trong `__init__.py`. Sau đó, các phương thức này đã được refactor tích hợp trực tiếp (inline) vào `src/agent/memory/__init__.py`. Tuy nhiên, các connector của `GeminiClient` (`GeminiCloudConnector` và `LocalLLMConnector`) vẫn giữ nguyên pattern gán động này.

### **Luồng Chính (Main Flow) - Điều phối ứng dụng Chat:**

Luồng chính của ứng dụng được điều phối bởi **`src/agent/executor/main_async.py`**, hoạt động như "Composition Root" và chứa vòng lặp trò chuyện chính.

1.  **Khởi tạo**: Khởi tạo `GeminiClient` (giao diện trung tâm) và đối tượng `ChatHistory` (quản lý lịch sử cuộc trò chuyện).
2.  **Nhận Input từ Người dùng**: Trong vòng lặp chính, ứng dụng chờ nhận tin nhắn từ người dùng (`user_msg`). Việc này được thực hiện một cách không chặn thông qua `asyncio.to_thread` để giữ cho vòng lặp sự kiện `asyncio` luôn sẵn sàng.
3.  **Gọi LLM và Streaming**:
    *   `GeminiClient` nhận `user_msg` và ủy quyền cuộc gọi tới phương thức streaming (`stream_chat_async`) của `connector` đang hoạt động (có thể là `GeminiCloudConnector` hoặc `LocalLLMConnector`).
    *   `Connector` tương ứng (Cloud hoặc Local) thực hiện yêu cầu HTTP đến API LLM và bắt đầu streaming phản hồi.
    *   Các token phản hồi được stream trở lại qua các lớp và in ra console theo thời gian thực.
4.  **Lưu Lịch sử và Thống kê**:
    *   Sau khi stream hoàn tất, tin nhắn phản hồi của mô hình được thêm vào `ChatHistory`. Đồng thời lịch sử hội thoại được lưu tự động xuống đĩa dưới dạng file JSON (`chat_history.json`) thông qua hàm `save_to_file()`.
    *   Ứng dụng tính toán và in ra các thống kê chi tiết về token và chi phí (`usageMetadata`) cho lượt trò chuyện đó, sử dụng các tiện ích từ thư mục `src/utils`.
5.  **Lặp lại**: Vòng lặp tiếp tục, chờ input mới từ người dùng.

### **Luồng Phụ (Sub-flows) - Tương tác thành phần:**

Các luồng phụ mô tả cách các thành phần cụ thể tương tác để hỗ trợ luồng chính:

1.  **Luồng Lựa chọn Chiến lược LLM**:
    *   Khi `GeminiClient` được khởi tạo (`src/models/llm_client/__init__.py`), nó đọc cấu hình `USE_LOCAL_LLM` từ `src/utils/config.py` (được nạp từ `.env`).
    *   Dựa trên giá trị của `USE_LOCAL_LLM`, `GeminiClient` sẽ khởi tạo và giữ tham chiếu đến một `connector` cụ thể: hoặc `GeminiCloudConnector` hoặc `LocalLLMConnector`.
    *   Mọi cuộc gọi LLM sau đó từ `GeminiClient` sẽ được ủy quyền cho `connector` đã chọn này.

2.  **Luồng Chuẩn bị và Định dạng Lịch sử Chat**:
    *   Khi một tin nhắn được gửi (bởi người dùng hoặc mô hình), `ChatHistory` (`src/agent/memory/__init__.py`) sẽ thêm tin nhắn đó vào danh sách lịch sử của nó.
    *   Trước khi gửi lịch sử đến API LLM, `ChatHistory` cung cấp các phương thức (`get_gemini_messages()`, `get_openai_messages()`) để định dạng lịch sử thành cấu trúc phù hợp với API đích (Google Gemini hoặc OpenAI).

3.  **Luồng Kết nối và Streaming của Connector (Cloud/Local)**:
    *   Khi `stream_chat_async` của `GeminiCloudConnector` (`src/models/gemini_cloud/stream_chat_async.py`) hoặc `LocalLLMConnector` (`src/models/local_llm/stream_chat_async.py`) được gọi, chúng sẽ:
        *   Tạo payload JSON chứa các tin nhắn đã định dạng (từ `ChatHistory`).
        *   Sử dụng `httpx.AsyncClient` để gửi yêu cầu POST HTTP đến endpoint API LLM tương ứng.
        *   Xử lý phản hồi streaming (Server-Sent Events - SSE) từng dòng, phân tích JSON và trích xuất các token văn bản và `usageMetadata` (thông tin về số lượng token).
        *   Trả về các token dưới dạng generator không đồng bộ (`yield chunk`), và lưu `usageMetadata` nội bộ.

4.  **Luồng Tính toán và Hiển thị Thống kê**:
    *   Sau khi một lượt trò chuyện hoàn tất và `stream_chat_async` trả về, `main_async.py` truy cập `last_usage_metadata` từ `GeminiClient` (được cập nhật bởi `connector`).
    *   Sử dụng các hàm trợ giúp như `count_tokens_tiktoken` và `calculate_cost` từ `src/utils/helpers` (hoặc các tiện ích tương tự) để xử lý dữ liệu `usageMetadata`.
    *   `src/utils/cli_helper/print_turn_stats.py` được sử dụng để in ra một bản tóm tắt chi tiết về số lượng token, chi phí (nếu áp dụng) và thời gian phản hồi cho lượt chat đó, cung cấp phản hồi cho người dùng.