---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1, cost]
ai-first: true
description: "Chi tiết luồng dữ liệu cho phương thức tính cost (calculate_cost) dựa trên mã nguồn"
---
## For future Claude
This note documents the cost calculation logic, outlining free local execution costs versus Gemini 2.5 Flash API pricing model.

# 4. Chi tiết luồng dữ liệu cho phương thức tính cost (calculate_cost)

Sơ đồ chi tiết thuật toán tính chi phí nằm trong:

![[../diagram/helpers_dataflow.svg]]

👉 **[[../diagram/helpers_dataflow.excalidraw|Mở bảng vẽ Excalidraw để chỉnh sửa]]**

---

## 1. Vai trò Kiến trúc (Architectural Role)
Hàm tiện ích `calculate_cost()` được định nghĩa inline trong [src/utils/helpers.py](file:///home/baudui/Downloads/llm/src/utils/helpers.py), là một thành phần dịch vụ thuần túy (Pure Function) trong lớp **Utilities Layer**. Nó độc lập hoàn toàn với các kết nối mạng hay trạng thái hệ thống, chịu trách nhiệm chuyển đổi số lượng token sang giá trị chi phí tài chính (USD).

---

## 2. Giải thích Mã nguồn & Logic Tính toán

Chữ ký hàm:
```python
def calculate_cost(input_tokens: int, output_tokens: int, use_local: bool) -> float:
```

### Quy trình xử lý:
1. **Kiểm tra loại mô hình**:
   * Nếu `use_local` là `True` (người dùng đang cấu hình sử dụng Local LLM qua Ollama/vLLM): Hàm trả về ngay lập tức giá trị `0.0`. Chạy mô hình cục bộ hoàn toàn miễn phí về mặt API usage.
2. **Tính toán chi phí Cloud API (Gemini 2.5 Flash)**:
   * Nếu sử dụng Cloud Gemini API, hàm áp dụng đơn giá chính thức của dòng mô hình **Gemini 2.5 Flash** tại thời điểm cấu hình:
     * **Đơn giá Input**: `$0.30` trên 1,000,000 tokens (tương đương `0.30 / 1,000,000` USD/token).
     * **Đơn giá Output**: `$2.50` trên 1,000,000 tokens (tương đương `2.50 / 1,000,000` USD/token).
   * **Công thức toán học**:
     $$\text{Total Cost} = (\text{input\_tokens} \times \text{input\_rate}) + (\text{output\_tokens} \times \text{output\_rate})$$
3. **Trả về**: Kết quả chi phí ước tính dưới dạng số thực `float` biểu diễn bằng đơn vị USD.

---

## 3. Ứng dụng trong CLI Stats
Sau mỗi lượt trò chuyện thành công, hàm `print_turn_stats()` trong [src/cli/terminal.py](file:///home/baudui/Downloads/llm/src/cli/terminal.py) sẽ lấy thông số token thực tế trả về từ API (hoặc đếm thủ công nếu chạy Local/Mock) và gọi hàm `calculate_cost()` từ [src/utils/helpers.py](file:///home/baudui/Downloads/llm/src/utils/helpers.py) để in ra dòng thông tin định dạng đẹp mắt trên Terminal:
```
💵 Chi phí turn này: $0.000125 USD (hoặc $0.00 nếu chạy Local)
```
