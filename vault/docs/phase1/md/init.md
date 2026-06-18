---
date: 2026-06-17
type: index
tags: [index, init, phase1]
ai-first: true
description: "Khởi đầu Tài liệu Phase 1 (Phase 1 Init) - Danh mục liên kết tất cả sơ đồ và tài liệu"
---
## For future Claude
This note is the directory-level init file for Phase 1 documentation. It links divided markdown note files and their corresponding diagrams for downstream navigation.

# Cổng thông tin Tài liệu Phase 1 (Init)

Chào mừng bạn đến với tài liệu kỹ thuật Phase 1 của dự án LLM. Dưới đây là danh mục liên kết tất cả tài liệu chi tiết và sơ đồ tương ứng:

## 📝 Tài liệu thiết kế chi tiết (Markdown Notes)
- [[00_overview|0. Sơ đồ Tổng quan Hệ thống]] — Bản đồ toàn cảnh liên kết tất cả các Panel điều phối trong hệ thống.
- [[01_app_bootstrapping|1. Luồng Khởi chạy Ứng dụng]] — Quá trình khởi chạy Terminal và khởi tạo CLI Loop (Non-blocking).
- [[02_async_streaming_chat|2. Luồng Dữ liệu Stream Chat]] — Nhánh xử lý bất đồng bộ qua Gemini Cloud API và Local Ollama.
- [[03_token_counting|3. Phương thức Đếm Token]] — Giải thuật đếm token bằng thư viện tiktoken và cơ chế dự phòng.
- [[04_cost_calculation|4. Phương thức Tính Chi phí]] — Cách tính giá tiền cho lượt chat dựa trên đơn giá API Gemini.

## 🎨 Sơ đồ Thiết kế & Ghi chú Excalidraw (Diagrams)
Dưới đây là liên kết tới các sơ đồ dạng ảnh SVG gốc và bản ghi chú Excalidraw đi kèm để vẽ ghi chú:

| Sơ đồ SVG (Mở xem) | Bảng vẽ Excalidraw (Ghi chú) | Mô tả |
| :--- | :--- | :--- |
| [[../diagram/system_complete_overview.svg|system_complete_overview.svg]] | [[../diagram/system_complete_overview.excalidraw|Ghi chú Sơ đồ Tổng quan]] | Tổng quan toàn bộ I/O |
| [[../diagram/app_bootstrapping.svg|app_bootstrapping.svg]] | [[../diagram/app_bootstrapping.excalidraw|Ghi chú Sơ đồ Khởi chạy]] | Bootstrapping & CLI loop |
| [[../diagram/dataflow_gemini_cloud.svg|dataflow_gemini_cloud.svg]] | [[../diagram/dataflow_gemini_cloud.excalidraw|Ghi chú Sơ đồ Cloud API]] | Nhánh Cloud Gemini |
| [[../diagram/dataflow_local_llm.svg|dataflow_local_llm.svg]] | [[../diagram/dataflow_local_llm.excalidraw|Ghi chú Sơ đồ Local LLM]] | Nhánh Local Ollama |
| [[../diagram/helpers_dataflow.svg|helpers_dataflow.svg]] | [[../diagram/helpers_dataflow.excalidraw|Ghi chú Sơ đồ Helpers]] | Đếm token & Cost |
| [[../diagram/side_thread_flow.svg|side_thread_flow.svg]] | [[../diagram/side_thread_flow.excalidraw|Ghi chú Sơ đồ Threading]] | Phân tách Side Thread |
