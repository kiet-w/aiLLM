---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1, streaming]
ai-first: true
description: "Chi tiết luồng dữ liệu cho stream_chat (Async Streaming) dựa trên mã nguồn"
---
## For future Claude
This note details the asynchronous stream chat dataflow, documenting both the Gemini Cloud API path and the offline Local LLM (Ollama/vLLM) strategy path.

# 2. Chi tiết luồng dữ liệu cho stream_chat (Async Streaming)

Sơ đồ chi tiết cho từng nhánh kết nối:

## 2.1. Nhánh Cloud Gemini (`use_local = False`)

![[../diagram/dataflow_gemini_cloud.svg]]

👉 **[[../diagram/dataflow_gemini_cloud.excalidraw|Mở bảng vẽ Excalidraw để chỉnh sửa]]**

---

### A. Chi tiết Luồng dữ liệu mạng (HTTPS SSE)
1. **User input**: Người dùng nhập tin nhắn (ví dụ: "Gravity").
2. **History tracking**:
   * Hàm `stream_chat()` từ [src/llm/client.py](file:///home/baudui/Downloads/llm/src/llm/client.py) gọi `client.stream_chat_async("Gravity", history)`.
   * Ghi nhận tin nhắn của người dùng vào lịch sử bằng `history.add_user_message("Gravity")`.
3. **Format payload**:
   * Phương thức `stream_chat_async()` inline trong [src/llm/cloud/gemini.py](file:///home/baudui/Downloads/llm/src/llm/cloud/gemini.py) gọi `history.get_gemini_messages()` để lấy lịch sử đã được định dạng lại theo cấu trúc JSON của Gemini API:
     ```json
     {
       "role": "user" | "model",
       "parts": [{"text": "Nội dung tin nhắn"}]
     }
     ```
4. **HTTPS Connection**:
   * Thiết lập URL kết nối: `https://generativelanguage.googleapis.com/v1beta/models/{self.model}:streamGenerateContent?alt=sse&key={self.api_key}`
   * Sử dụng thư viện `httpx` bất đồng bộ để gọi POST:
     ```python
     async with httpx.AsyncClient() as client:
         async with client.stream("POST", url, headers=headers, json=payload, timeout=60.0) as response:
     ```
5. **Streaming Chunk Processing**:
   * Đọc các dòng phản hồi trả về từ API dạng SSE qua `response.aiter_lines()`.
   * Với các dòng bắt đầu bằng `data: `, phân tích cú pháp JSON để trích xuất văn bản chunk: `candidates[0]["content"]["parts"][0]["text"]`.
   * `yield` chunk văn bản này về cho giao diện in ra tức thời.
6. **Usage Metadata Extraction**:
   * Ở các chunk cuối cùng, trích xuất trường `usageMetadata` (chứa `promptTokenCount`, `candidatesTokenCount`, `totalTokenCount`).
   * Lưu thông số này vào `connector.last_usage_metadata` và đồng bộ sang `history.last_usage_metadata` (thuộc [src/core/memory.py](file:///home/baudui/Downloads/llm/src/core/memory.py)).
7. **Save response**: Gọi `history.add_model_message(full_response)` để ghi nhận câu trả lời hoàn chỉnh của mô hình vào bộ nhớ RAM. Sau đó, tại vòng lặp CLI chính ([src/cli/main_loop.py](file:///home/baudui/Downloads/llm/src/cli/main_loop.py)), chương trình gọi `history.save_to_file("chat_history.json")` để đồng bộ lịch sử hội thoại xuống đĩa dưới dạng tệp JSON.

---

## 2.2. Nhánh Local LLM (`use_local = True`)

![[../diagram/dataflow_local_llm.svg]]

👉 **[[../diagram/dataflow_local_llm.excalidraw|Mở bảng vẽ Excalidraw để chỉnh sửa]]**

---

### B. Chi tiết Luồng dữ liệu mạng (HTTP REST - Ollama/vLLM)
1. **User input & History**: Tương tự như Cloud Gemini, hệ thống ghi nhận tin nhắn của người dùng vào `ChatHistory` ([src/core/memory.py](file:///home/baudui/Downloads/llm/src/core/memory.py)).
2. **Format payload**:
   * Phương thức `stream_chat_async()` inline trong [src/llm/local/openai_compatible.py](file:///home/baudui/Downloads/llm/src/llm/local/openai_compatible.py) gọi `history.get_openai_messages()` để nhận định dạng chuẩn OpenAI chat format:
     ```json
     [
       {"role": "user" | "assistant", "content": "nội dung"}
     ]
     ```
3. **REST Connection**:
   * Đường dẫn API: `{self.local_base}/chat/completions` (Ví dụ: `http://localhost:11434/v1/chat/completions`).
   * Payload yêu cầu gửi kèm các cờ đặc trưng của OpenAI API:
     ```json
     {
       "model": "llama3.2:3b",
       "messages": messages,
       "stream": true,
       "stream_options": {"include_usage": true}
     }
     ```
4. **Streaming Chunk Processing**:
   * Lắng nghe socket kết nối và đọc từng dòng phản hồi.
   * Phân tích cú pháp JSON để trích xuất token tại: `choices[0]["delta"]["content"]` và `yield` về để hiển thị lên console.
5. **Usage Extraction**:
   * Đọc trường `usage` ở chunk cuối cùng để lấy thông tin token tiêu thụ thực tế của Local LLM (Ollama).
   * Lưu thông số vào `history.last_usage_metadata`.
6. **Save response**: Ghi nhận tin nhắn phản hồi hoàn chỉnh của mô hình vào `ChatHistory` thông qua `add_model_message()`, và lưu bền vững lịch sử này xuống đĩa (`chat_history.json`) tại vòng lặp điều phối chính ([src/cli/main_loop.py](file:///home/baudui/Downloads/llm/src/cli/main_loop.py)).

---

## 2.3. Mẫu thiết kế & Kỹ thuật
* **Strategy Pattern (Mẫu chiến lược)**: Lớp `LLMClient` (trong [src/llm/client.py](file:///home/baudui/Downloads/llm/src/llm/client.py)) hoạt động như một bộ điều khiển chiến lược. Lớp này chứa một con trỏ `self.connector` thuộc kiểu `LocalLLMConnector` hoặc `GeminiCloudConnector`. Cả hai connector này đều cài đặt phương thức `stream_chat_async(message, history)` inline trong class nhưng giao tiếp với các giao thức mạng khác nhau hoàn toàn.
* **Async Generators (Bộ sinh bất đồng bộ)**: Sử dụng cú pháp `async def` kết hợp với `yield` cho phép dữ liệu truyền tải theo dạng ống dẫn (pipeline), in ra màn hình console ngay lập tức khi nhận được các byte dữ liệu đầu tiên từ socket kết nối mà không cần chờ toàn bộ câu trả lời hoàn thành.
