---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Giải thích cơ chế quản lý lịch sử hội thoại ChatHistory trong bộ nhớ"
---
## For future Claude
This note is a technical explanation of the ChatHistory memory management in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# Tài Liệu Giải Thích Chi Tiết: `chat/history.py` (Memory Component)

Tài liệu này phân tích chi tiết cấu trúc, vai trò và mổ xẻ chi tiết từng dòng code bên trong các phương thức của lớp `ChatHistory` trong file [history.py](file:///home/baudui/Downloads/llm/chat/history.py).

---

## 1. Tổng Quan Kiến Trúc & Vai Trò

Lớp `ChatHistory` hoạt động như một **In-Memory Store (Kho dữ liệu tạm thời trên RAM)**. Nó lưu trữ toàn bộ các tin nhắn trao đổi trong phiên làm việc hiện tại dưới một cấu trúc chuẩn hóa chung, sau đó đóng vai trò là một **Adapter (Bộ chuyển đổi)** chuyển đổi linh hoạt sang định dạng yêu cầu của từng thư viện SDK (Gemini hoặc OpenAI/Local LLM).

---

## 2. Dependencies

- **Dependencies**: Không có (`None`). Lớp này được xây dựng hoàn toàn bằng kiểu dữ liệu có sẵn của Python (`list` và `dict`), không cần cài thêm bất kỳ thư viện bên ngoài nào, giúp tối ưu hóa RAM tối đa.

---

## 3. Mổ Xẻ Chi Tiết Từng Phương Thức (Line-by-Line Methods Analysis)

### 3.1. Phương thức khởi tạo `__init__`
```python
def __init__(self):
```
#### Chi tiết dòng xử lý bên trong:
```python
self.history = []
```
* **Giải thích**: Khởi tạo thuộc tính `self.history` là một list rỗng. Định dạng thiết kế chuẩn hóa của mỗi phần tử tin nhắn trong list này là một Dictionary gồm 2 khóa:
  * `"role"`: Vai trò của thực thể phát tin nhắn (`"user"` đại diện cho người dùng, `"assistant"` đại diện cho mô hình LLM).
  * `"content"`: Nội dung tin nhắn dạng chuỗi ký tự (`str`).

---

### 3.2. Phương thức ghi nhận tin user `add_user_message`
```python
def add_user_message(self, message: str):
```
#### Chi tiết dòng xử lý bên trong:
```python
self.history.append({"role": "user", "content": message})
```
* **Giải thích**: 
  * Tham số đầu vào `message` chứa chuỗi câu hỏi người dùng nhập từ bàn phím.
  * Sử dụng phương thức `.append()` của Python List để thêm một dictionary tin nhắn mới vào cuối danh sách lịch sử.
  * Đặt giá trị `"role"` cố định là `"user"` để báo hiệu đây là dữ liệu đầu vào của người dùng.

---

### 3.3. Phương thức ghi nhận tin AI `add_model_message`
```python
def add_model_message(self, message: str):
```
#### Chi tiết dòng xử lý bên trong:
```python
self.history.append({"role": "assistant", "content": message})
```
* **Giải thích**: 
  * Tham số đầu vào `message` chứa chuỗi văn bản phản hồi vừa nhận về từ API của mô hình AI.
  * Thêm phần tử mới vào danh sách lịch sử với khóa `"role"` được đặt cố định là `"assistant"` (vai trò trợ lý ảo theo chuẩn OpenAI Chat Completion API).

---

### 3.4. Phương thức chuyển đổi định dạng Gemini `get_gemini_messages`
```python
def get_gemini_messages(self) -> list:
```
#### Chi tiết các dòng xử lý bên trong:

1. **Khởi tạo danh sách kết quả rỗng**:
   ```python
   gemini_msgs = []
   ```

2. **Duyệt qua lịch sử tin nhắn và ánh xạ cấu trúc**:
   ```python
   for msg in self.history:
       role = "user" if msg["role"] == "user" else "model"
       gemini_msgs.append({"role": role, "parts": [msg["content"]]})
   ```
   * **Giải thích**: 
     * Sử dụng vòng lặp `for` để quét qua từng tin nhắn trong bộ nhớ chung `self.history`.
     * **Ánh xạ vai trò (Role mapping)**: Google Gemini SDK yêu cầu vai trò của AI phản hồi phải là `"model"`, trong khi định dạng lưu trữ chung của ta đang là `"assistant"`. Phép gán điều kiện rút gọn `role = "user" if msg["role"] == "user" else "model"` sẽ đổi `"assistant"` thành `"model"`, và giữ nguyên `"user"`.
     * **Ánh xạ nội dung (Content mapping)**: SDK của Gemini yêu cầu nội dung tin nhắn không phải là chuỗi đơn lẻ mà phải nằm trong một mảng `parts` (để hỗ trợ tin nhắn đa phương tiện gồm hình ảnh, tài liệu,...). Do đó ta bọc nội dung vào mảng: `"parts": [msg["content"]]`.
     * Append tin nhắn đã định dạng mới vào danh sách kết quả `gemini_msgs`.

3. **Trả về kết quả**:
   ```python
   return gemini_msgs
   ```
   * **Giải thích**: Trả về danh sách đã chuyển đổi để truyền trực tiếp vào tham số `contents` của phương thức `generate_content` của SDK Gemini.

---

### 3.5. Phương thức lấy định dạng OpenAI `get_openai_messages`
```python
def get_openai_messages(self) -> list:
```
#### Chi tiết dòng xử lý bên trong:
```python
return self.history
```
* **Giải thích**: Trả về trực tiếp danh sách `self.history` mà không cần xử lý hay lặp qua để chuyển đổi. Lý do là định dạng lưu trữ nội bộ của lớp này (`{"role": "user" | "assistant", "content": str}`) được thiết kế trùng khớp hoàn toàn với cấu trúc mảng `messages` yêu cầu bởi OpenAI Chat Completion API và các API tương thích của Ollama / LM Studio.

---

### 3.6. Phương thức giải phóng bộ nhớ `clear`
```python
def clear(self):
```
#### Chi tiết dòng xử lý bên trong:
```python
self.history = []
```
* **Giải thích**: Gán lại thuộc tính `self.history` thành một mảng rỗng. Thao tác này giúp giải phóng bộ nhớ RAM chứa các chuỗi tin nhắn cũ và chuẩn bị trạng thái sạch để bắt đầu một phiên chat hoặc chủ đề hội thoại mới.
