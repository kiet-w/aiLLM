---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1, token]
ai-first: true
description: "Chi tiết luồng dữ liệu cho phương thức đếm token (count_tokens_tiktoken) dựa trên mã nguồn"
---
## For future Claude
This note explains the logic behind local token counting, specifying how it leverages tiktoken's cl100k_base encoder and scales token metrics for Ollama vs Gemini models.

# 3. Chi tiết luồng dữ liệu cho phương thức đếm token (count_tokens_tiktoken)

Sơ đồ chi tiết logic đếm token:

![[../diagram/helpers_dataflow.svg]]

👉 **[[../diagram/helpers_dataflow.excalidraw|Mở bảng vẽ Excalidraw để chỉnh sửa]]**

---

## 1. Vai trò Kiến trúc (Architectural Role)
Hàm tiện ích `count_tokens_tiktoken()` được định nghĩa inline trong [src/utils/helpers.py](file:///home/baudui/Downloads/llm/src/utils/helpers.py), thuộc lớp **Utilities Layer**. Nó cung cấp khả năng đếm token ngoại tuyến (offline) thời gian thực cho hệ thống để ước tính chi phí trước khi gọi API, hoặc làm giải thuật đo lường dự phòng khi API không trả về thống kê token.

---

## 2. Giải thích Chi tiết Thuật toán & Mã nguồn
Hàm được định nghĩa với chữ ký:
```python
def count_tokens_tiktoken(text: str, is_local: bool = True, is_input: bool = False) -> int:
```

### Bước 1: Trích xuất Token cơ sở (Base Tiktoken Encoding)
* Sử dụng thư viện `tiktoken` (được tối ưu hóa bằng Rust rất nhanh).
* Nạp bộ mã hóa mặc định: `encoding = tiktoken.get_encoding("cl100k_base")`.
* Mã hóa chuỗi văn bản đầu vào để lấy danh sách ID token: `raw_count = len(encoding.encode(text))`.

### Bước 2: Calibrate (Hiệu chỉnh) theo từng Model
Vì bộ mã hóa `cl100k_base` được tối ưu hóa cho GPT-4, từ vựng của nó sẽ khác biệt so với các dòng mô hình của Google (Gemini) hoặc Meta (Llama). Do đó, hàm thực hiện hiệu chỉnh bù trừ:
1. **Nếu chạy mô hình cục bộ (`is_local = True` - Llama 3)**:
   * **Nếu là đầu vào (`is_input = True`)**: Cộng thêm `14` token overhead để bù cho các thẻ cấu trúc chat template của Llama 3 (ví dụ: `<|start_header_id|>`, `<|end_header_id|>`, `<|eot_id|>`).
   * **Nếu là đầu ra (`is_input = False`)**: Nhân tỉ lệ **`1.2`** (tức là số lượng token thực tế của Llama 3 thường nhiều hơn ~20% so với bộ mã hóa cl100k_base do từ vựng nhỏ hơn).
2. **Nếu chạy mô hình Cloud (`is_local = False` - Gemini)**:
   * **Nếu là đầu vào (`is_input = True`)**: Cộng thêm `6` token overhead của chat template Gemini.
   * **Nếu là đầu ra (`is_input = False`)**: Nhân tỉ lệ **`1.05`** (tăng thêm ~5% so với bộ mã hóa cơ sở).

### Bước 3: Cơ chế Dự phòng (Fallback Mechanism)
* Toàn bộ khối xử lý trên được đặt trong khối `try...except`.
* Nếu thư viện `tiktoken` gặp lỗi trong quá trình chạy, hệ thống sẽ tự động chuyển sang chế độ dự phòng an toàn:
  ```python
  return len(text.split())
  ```
  Ước lượng thô số lượng token dựa trên số lượng từ (cách nhau bởi khoảng trắng) để đảm bảo ứng dụng không bao giờ bị crash.
