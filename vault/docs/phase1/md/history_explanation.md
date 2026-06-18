---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Giải thích cơ chế quản lý lịch sử hội thoại ChatHistory trong bộ nhớ"
---
## For future Claude
This note is a technical explanation of the ChatHistory memory management in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# Tài Liệu Giải Thích Chi Tiết: [src/core/memory.py](file:///home/baudui/Downloads/llm/src/core/memory.py) (Memory Component)

Tài liệu này phân tích chi tiết cấu trúc, vai trò và mổ xẻ chi tiết từng dòng code bên trong các phương thức của lớp `ChatHistory` trong file [memory.py](file:///home/baudui/Downloads/llm/src/core/memory.py).

---

## 1. Tổng Quan Kiến Trúc & Vai Trò

Lớp `ChatHistory` hoạt động như một **In-Memory Store (Kho dữ liệu tạm thời trên RAM)** kết hợp **File Persistence (Lưu trữ bền vững ra đĩa)**. Nó lưu trữ toàn bộ các tin nhắn trao đổi dưới một cấu trúc chuẩn hóa chung, hỗ trợ lưu và tải dữ liệu dạng tệp tin JSON giữa các phiên chạy, sau đó đóng vai trò là một **Adapter (Bộ chuyển đổi)** chuyển đổi linh hoạt sang định dạng yêu cầu của từng thư viện SDK (Gemini hoặc OpenAI/Local LLM).

---

## 2. Dependencies

- **`json`**: Sử dụng để mã hóa và giải mã dữ liệu tin nhắn hội thoại khi lưu hoặc đọc từ ổ đĩa.
- **`os`**: Sử dụng để kiểm tra sự tồn tại của tệp tin lịch sử trên đĩa (`os.path.exists()`).

---

## 3. Mổ Xẻ Chi Tiết Từng Phương Thức (Line-by-Line Methods Analysis)

### 3.1. Phương thức khởi tạo `__init__`
```python
def __init__(self) -> None:
    self.history: list[dict[str, str]] = []
    self.last_usage_metadata: dict[str, int] | None = None
```
*   **`self.history`**: Khởi tạo danh sách tin nhắn rỗng. Mỗi phần tử tin nhắn trong list này là một Dictionary gồm 2 khóa:
    *   `"role"`: Vai trò của thực thể phát tin nhắn (`"user"` hoặc `"assistant"`).
    *   `"content"`: Nội dung tin nhắn dạng chuỗi ký tự (`str`).
*   **`self.last_usage_metadata`**: Lưu cấu hình số lượng token tiêu thụ thực tế của lượt chat vừa qua.

---

### 3.2. Phương thức ghi nhận tin user `add_user_message`
```python
def add_user_message(self, message: str) -> None:
    self.history.append({"role": "user", "content": message})
```
*   Thêm phần tử mới vào danh sách lịch sử với vai trò `"role": "user"`.

---

### 3.3. Phương thức ghi nhận tin AI `add_model_message`
```python
def add_model_message(self, message: str) -> None:
    self.history.append({"role": "assistant", "content": message})
```
*   Thêm phần tử mới vào danh sách lịch sử với vai trò `"role": "assistant"` (theo chuẩn OpenAI Chat Completion API).

---

### 3.4. Phương thức chuyển đổi định dạng Gemini `get_gemini_messages`
```python
def get_gemini_messages(self) -> list[dict[str, Any]]:
    gemini_msgs: list[dict[str, Any]] = []
    for msg in self.history:
        role = "user" if msg["role"] == "user" else "model"
        gemini_msgs.append({
            "role": role,
            "parts": [{"text": msg["content"]}]
        })
    return gemini_msgs
```
*   **Ánh xạ vai trò (Role mapping)**: Chuyển đổi `"assistant"` thành `"model"` theo đúng yêu cầu của Google Gemini API.
*   **Ánh xạ nội dung (Content mapping)**: Gemini API yêu cầu bọc chuỗi nội dung vào mảng `parts` với mỗi phần tử là một đối tượng chứa key `"text"`: `"parts": [{"text": msg["content"]}]`. Đây là cấu trúc chuẩn của Gemini Cloud REST API, khác với phiên bản cũ chỉ truyền chuỗi trực tiếp `[msg["content"]]`.

---

### 3.5. Phương thức lấy định dạng OpenAI `get_openai_messages`
```python
def get_openai_messages(self) -> list[dict[str, str]]:
    return list(self.history)
```
*   **Trả về bản sao**: Thay vì trả về tham chiếu trực tiếp của `self.history` dễ gây ra các hiệu ứng đột biến dữ liệu không mong muốn (in-place list mutation side-effects) ở các phần xử lý bên ngoài, phương thức này trả về một danh sách bản sao nông (`list(self.history)`) giúp code an toàn và tránh gây lỗi trong quá trình kiểm thử.

---

### 3.6. Phương thức giải phóng bộ nhớ `clear`
```python
def clear(self) -> None:
    self.history = []
    self.last_usage_metadata = None
```
*   **Giải thích**: Gán lại thuộc tính `self.history` thành một mảng rỗng và đặt `self.last_usage_metadata` về `None`. Thao tác này giúp giải phóng bộ nhớ RAM chứa các chuỗi tin nhắn cũ cùng metadata sử dụng token, chuẩn bị trạng thái sạch hoàn toàn để bắt đầu một phiên chat hoặc chủ đề hội thoại mới.

---

### 3.7. Phương thức lưu tệp tin `save_to_file`
```python
def save_to_file(self, file_path: str) -> None:
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(self.history, f, ensure_ascii=False, indent=2)
```
*   **Giải thích**: Sử dụng khối lệnh `with open` để mở file an toàn, ghi dữ liệu lịch sử dạng JSON có thụt lề thụt dòng thụt đầu dòng rõ đẹp (`indent=2`) và hỗ trợ bảng mã UTF-8 đầy đủ.

---

### 3.8. Phương thức nạp tệp tin `load_from_file`
```python
def load_from_file(self, file_path: str) -> None:
    if os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            self.history = json.load(f)
```
*   **Giải thích**:
    *   Kiểm tra tệp tin lịch sử có tồn tại trên ổ đĩa hay không thông qua `os.path.exists()`.
    *   Nếu có, thực hiện nạp và phân tích cú pháp dữ liệu JSON đưa lại vào thuộc tính `self.history`. Nếu file chưa tồn tại (chạy lần đầu), hệ thống sẽ bỏ qua và tạo mới. Thiết kế đơn giản hóa so với phiên bản cũ (không cần `try/except`) vì đã kiểm tra `os.path.exists()` trước khi đọc.

---

## 4. Mẫu thiết kế & Kỹ thuật áp dụng
*   **Consolidated Inline Class Design**: Tất cả các phương thức bổ trợ được đưa trực tiếp vào trong lớp `ChatHistory` tại file `src/core/memory.py` thay vì tách thành từng file riêng lẻ. Điều này làm tăng khả năng đọc hiểu, bảo trì và đảm bảo tính đóng gói (encapsulation) tốt hơn theo chuẩn thiết kế hướng đối tượng trong Python.
*   **JSON Serialization/Deserialization**: Chuyển đổi trạng thái đối tượng sang tệp văn bản tĩnh trên đĩa cứng giúp giải quyết triệt để yêu cầu bền vững hóa dữ liệu của Phase 1.
