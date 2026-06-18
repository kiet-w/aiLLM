---
date: 2026-06-18
type: explanation
tags: [documentation, explanation, phase1, asyncio, event-loop, threading]
ai-first: true
description: "Giải thích chi tiết cơ chế Event Loop, Coroutine, Thread Pool và Side Thread trong dự án LLM"
---
## For future Claude
This note is a deep technical explanation of the asyncio Event Loop, Coroutine lifecycle, Thread Pool mechanics, and blocking code handling in this LLM project. It maps every `await` point in the codebase to what the coroutine is waiting for, what runs in the meantime, and how OS-level resources (RAM, CPU, threads) are consumed.

# Giải thích chi tiết: Event Loop, Coroutine, Thread Pool & Side Thread

Tài liệu này mổ xẻ chi tiết cơ chế hoạt động bên trong của hệ thống bất đồng bộ (asynchronous) trong dự án LLM, dựa trên mã nguồn thực tế. Mục tiêu là giúp bạn hiểu rõ:

- Event Loop là gì và nó quản lý mọi thứ như thế nào
- Coroutine đang đợi cái gì tại mỗi điểm `await`
- Trong lúc đợi, cái gì đang chạy và chiếm tài nguyên
- Blocking code được xử lý ra sao
- Thread Pool và Side Thread hoạt động như thế nào

---

## Mục lục

1. [Tổng quan: Tại sao cần bất đồng bộ?](#1-tổng-quan-tại-sao-cần-bất-đồng-bộ)
2. [Event Loop — Trái tim của ứng dụng](#2-event-loop--trái-tim-của-ứng-dụng)
3. [Coroutine — Vòng đời và cơ chế hoạt động](#3-coroutine--vòng-đời-và-cơ-chế-hoạt-động)
4. [Bản đồ toàn bộ điểm `await` trong project](#4-bản-đồ-toàn-bộ-điểm-await-trong-project)
5. [Tài nguyên hệ thống: CPU, RAM, Thread](#5-tài-nguyên-hệ-thống-cpu-ram-thread)
6. [Blocking Code — Vấn đề và giải pháp](#6-blocking-code--vấn-đề-và-giải-pháp)
7. [Thread Pool & Side Thread — Cơ chế chi tiết](#7-thread-pool--side-thread--cơ-chế-chi-tiết)
8. [Luồng thực thi hoàn chỉnh của một lượt chat](#8-luồng-thực-thi-hoàn-chỉnh-của-một-lượt-chat)
9. [Khi Event Loop kết thúc](#9-khi-event-loop-kết-thúc)

---

## 1. Tổng quan: Tại sao cần bất đồng bộ?

Ứng dụng LLM này có 2 loại tác vụ chờ đợi rất lâu (**I/O-bound**):

| Tác vụ | Thời gian chờ | Loại I/O |
|:---|:---|:---|
| Đọc input từ bàn phím người dùng | Vô hạn (đến khi gõ Enter) | Blocking I/O (stdin) |
| Gọi API LLM và nhận stream token | 1–60 giây | Network I/O (HTTPS/HTTP) |

Nếu viết chương trình **đồng bộ (synchronous)** truyền thống, CPU sẽ bị "đóng băng" hoàn toàn trong lúc chờ — không thể làm gì khác. Với **bất đồng bộ (asynchronous)**, CPU được giải phóng trong lúc chờ I/O để có thể xử lý các tác vụ khác.

---

## 2. Event Loop — Trái tim của ứng dụng

### 2.1. Event Loop là gì?

**Event Loop** là một vòng lặp vô hạn chạy trên **Main Thread (Luồng chính)** của tiến trình Python. Nó liên tục thực hiện 3 bước:

```
┌──────────────────────────────────────────────────┐
│               VÒNG LẶP SỰ KIỆN                   │
│                                                    │
│  ① Kiểm tra hàng đợi sẵn sàng (Ready Queue)      │
│     → Có coroutine nào sẵn sàng chạy không?       │
│                                                    │
│  ② Chạy coroutine sẵn sàng cho đến khi nó gặp    │
│     lệnh `await` (tạm dừng) hoặc kết thúc        │
│                                                    │
│  ③ Hỏi hệ điều hành (OS) về trạng thái I/O       │
│     → Socket mạng nào có dữ liệu mới?             │
│     → Timer nào đã hết hạn?                        │
│     → Future nào từ Thread Pool đã hoàn thành?     │
│     → Đánh thức các coroutine tương ứng            │
│                                                    │
│  ↻ Lặp lại từ bước ①                               │
└──────────────────────────────────────────────────┘

![[../diagram/event_loop_threading/event-loop-cycle.svg]]
```

### 2.2. Điểm khởi chạy Event Loop trong project

Tại [main.py](file:///home/baudui/Downloads/llm/main.py) (Dòng 11):

```python
asyncio.run(main_async())
```

Lệnh `asyncio.run()` thực hiện 3 việc theo thứ tự:
1. **Tạo Event Loop mới** trên Main Thread hiện tại
2. **Đăng ký** coroutine `main_async()` làm tác vụ gốc (root task)
3. **Chạy Event Loop** cho đến khi `main_async()` kết thúc

> **Lưu ý quan trọng**: Toàn bộ chương trình chỉ có **MỘT Event Loop duy nhất** chạy trên **MỘT Main Thread duy nhất**. Mọi coroutine đều chia sẻ cùng luồng CPU này.

---

## 3. Coroutine — Vòng đời và cơ chế hoạt động

### 3.1. Coroutine là gì?

Coroutine là một hàm đặc biệt được khai báo bằng từ khóa `async def`. Khác với hàm thông thường, coroutine có khả năng **tạm dừng giữa chừng** (tại các lệnh `await`) và **tiếp tục chạy sau** khi sự kiện nó đang đợi hoàn thành.

```python
# Hàm thông thường — chạy liên tục từ đầu đến cuối, không thể dừng giữa chừng
def normal_function():
    result = do_something()  # CPU bị khóa cho đến khi xong
    return result

# Coroutine — có thể tạm dừng và nhường CPU
async def coroutine_function():
    result = await do_something_async()  # Tạm dừng, nhường CPU
    return result
```

### 3.2. Vòng đời của một Coroutine

```
 CREATED ──► RUNNING ──► SUSPENDED ──► RUNNING ──► COMPLETED
    │            │            │            │            │
    │  Event     │  Gặp      │  Sự kiện  │  Hoàn      │
    │  Loop      │  lệnh     │  I/O      │  thành     │
    │  lấy từ    │  await    │  xảy ra   │  hàm       │
    │  hàng đợi  │  → nhường │  → Event  │  → trả     │
    │  để chạy   │    CPU    │    Loop   │    kết     │
    │            │           │    đánh   │    quả     │
    │            │           │    thức   │            │
```

**Các trạng thái chi tiết:**

| Trạng thái | Mô tả | Chiếm CPU? | Chiếm RAM? |
|:---|:---|:---|:---|
| **CREATED** | Coroutine được tạo nhưng chưa chạy | ❌ Không | ✅ Có (đối tượng coroutine ~200-500 bytes) |
| **RUNNING** | Đang thực thi mã trên Main Thread | ✅ Có (100%) | ✅ Có (stack frame + biến cục bộ) |
| **SUSPENDED** | Đang đợi I/O tại lệnh `await` | ❌ Không | ✅ Có (stack frame vẫn giữ trên heap) |
| **COMPLETED** | Đã kết thúc, trả về kết quả | ❌ Không | ❌ Không (GC thu hồi) |

---

![[../diagram/event_loop_threading/coroutine-lifecycle.svg]]
## 4. Bản đồ toàn bộ điểm `await` trong project

Dưới đây là **tất cả các điểm** mà coroutine tạm dừng (`await`) trong project, cùng với phân tích chi tiết coroutine đang đợi cái gì, và cái gì có thể chạy trong lúc đó.

![[../diagram/event_loop_threading/await-points-map.svg]]
### 4.1. `await ainput(...)` — Đợi người dùng gõ bàn phím

**Vị trí trong code:**
- [main_loop.py:L30](file:///home/baudui/Downloads/llm/src/cli/main_loop.py#L30): Vòng lặp chat chính
- [initialize.py:L9](file:///home/baudui/Downloads/llm/src/llm/initialize.py#L9): Nhập API Key dự phòng

```python
# Caller gọi:
user_msg = await ainput("\n👤 Bạn: ")

# Bên trong ainput() (src/utils/helpers.py:L11):
return (await asyncio.to_thread(input, prompt)).strip()
```

| Thuộc tính | Chi tiết |
|:---|:---|
| **Đang đợi gì?** | Helper `ainput()` bọc `asyncio.to_thread(input, ...)` — hàm `input()` chạy trên Side Thread hoàn thành (người dùng nhấn Enter) |
| **Thời gian đợi** | Vô hạn — phụ thuộc hoàn toàn vào người dùng |
| **Ai đang chiếm CPU?** | **Main Thread**: Rảnh 100%, Event Loop có thể chạy tác vụ khác nếu có. **Side Thread**: Cũng rảnh 100% vì đang bị OS block chờ stdin |
| **Ai đang chiếm RAM?** | Coroutine `main_async`: ~1-2 KB (stack frame giữ biến `client`, `history`, `response_text`). Side Thread: ~8 MB (mặc định stack size Linux cho 1 OS thread) |
| **Cái gì chạy trong lúc đợi?** | Trong project hiện tại: **không có gì** chạy song song vì không có tác vụ nền nào khác được đăng ký. Event Loop đang ở trạng thái "ngủ" (`polling`) chờ sự kiện |

---

### 4.2. `await initialize_client()` — Đợi khởi tạo client

**Vị trí trong code:**
- [main_loop.py:L17](file:///home/baudui/Downloads/llm/src/cli/main_loop.py#L17)

```python
client = await initialize_client()
```

| Thuộc tính | Chi tiết |
|:---|:---|
| **Đang đợi gì?** | Trường hợp 1 (có API Key trong `.env`): Hoàn thành ngay lập tức, không đợi gì cả. Trường hợp 2 (thiếu API Key): Đợi `await ainput(...)` bên trong `prompt_backup_key()` — tức đợi người dùng nhập key thủ công |
| **Thời gian đợi** | 0 ms (nếu có key) hoặc vô hạn (nếu phải hỏi user) |
| **Cái gì chạy trong lúc đợi?** | Nếu cần hỏi user: giống mục 4.1 ở trên |

---

### 4.3. `async for chunk in stream_chat(...)` — Đợi từng token từ API

**Vị trí trong code:**
- [main_loop.py:L45](file:///home/baudui/Downloads/llm/src/cli/main_loop.py#L45)

```python
async for chunk in stream_chat(user_msg, history, client):
    print(chunk, end="", flush=True)
    response_text += chunk
```

Đây là điểm phức tạp nhất — `async for` thực chất là một vòng lặp gọi `await` liên tục trên async generator. Mỗi lần lặp, nó gọi `await generator.__anext__()` để lấy chunk tiếp theo.

**Bên trong async generator** (tại connector), có nhiều điểm `await` con:

---

#### 4.3.1. `async with httpx.AsyncClient() as client:` — Mở kết nối TCP/TLS

**Vị trí trong code:**
- [cloud/gemini.py:L75](file:///home/baudui/Downloads/llm/src/llm/cloud/gemini.py#L75)
- [local/openai_compatible.py:L101](file:///home/baudui/Downloads/llm/src/llm/local/openai_compatible.py#L101)

```python
async with httpx.AsyncClient() as client:
    async with client.stream("POST", url, ...) as response:
```

| Thuộc tính | Chi tiết |
|:---|:---|
| **Đang đợi gì?** | Bắt tay TCP 3-way handshake (SYN → SYN-ACK → ACK) + TLS handshake (đối với HTTPS Cloud Gemini). Sau đó gửi HTTP POST request và đợi header phản hồi đầu tiên (HTTP 200 OK) |
| **Thời gian đợi** | Cloud Gemini: 100-500ms (DNS + TCP + TLS + Server processing). Local LLM: 5-50ms (localhost, không cần TLS) |
| **Ai đang chiếm CPU?** | **Main Thread**: Rảnh 100%. Event Loop đang đợi sự kiện từ socket. **OS Kernel**: Xử lý giao thức TCP/TLS ở mức kernel, tiêu tốn CPU kernel rất nhỏ |
| **Ai đang chiếm RAM?** | Socket buffer của OS: ~128 KB mỗi socket (cấu hình mặc định). httpx AsyncClient: ~50-100 KB (connection pool, headers, TLS context). Coroutine stack: ~2-5 KB |

---

#### 4.3.2. `async for line in response.aiter_lines():` — Đợi từng dòng SSE

**Vị trí trong code:**
- [cloud/gemini.py:L82](file:///home/baudui/Downloads/llm/src/llm/cloud/gemini.py#L82)
- [local/openai_compatible.py:L108](file:///home/baudui/Downloads/llm/src/llm/local/openai_compatible.py#L108)

```python
async for line in response.aiter_lines():
    # Xử lý từng dòng SSE data
```

| Thuộc tính | Chi tiết |
|:---|:---|
| **Đang đợi gì?** | Dữ liệu byte mới từ socket mạng (Server-Sent Events stream). Mỗi dòng SSE chứa một JSON chunk với 1-vài token văn bản |
| **Thời gian đợi** | Chunk đầu tiên: 500ms-5s (server đang xử lý prompt). Chunk tiếp theo: 10-100ms mỗi chunk (tốc độ sinh token của model) |
| **Ai đang chiếm CPU?** | **Main Thread**: Rảnh 100% khi đang đợi dữ liệu. Bận một khoảng **rất ngắn** (<1ms) khi nhận chunk: parse JSON → extract text → yield → print ra console. Sau đó lại rảnh đợi chunk tiếp |
| **Ai đang chiếm RAM?** | TCP Receive Buffer (OS): ~64-128 KB — bộ đệm chứa byte thô từ mạng trước khi Python đọc. Biến `response_text` (Python): Tăng dần khi nối thêm từng chunk — kích thước cuối cùng bằng tổng độ dài câu trả lời (vài KB đến vài chục KB) |
| **Cái gì chạy trong lúc đợi?** | Trong project hiện tại: **không có gì chạy song song** trên Event Loop. Nhưng nếu có thêm tác vụ nền (ví dụ: hiển thị spinner, đếm thời gian, pre-fetch model), Event Loop sẽ xử lý chúng trong khoảng "rảnh" giữa các chunk |

**Cơ chế chi tiết khi nhận được chunk:**

```
 ①  OS phát hiện socket có byte mới
     │
 ②  OS gửi tín hiệu (epoll_wait trả về) cho Event Loop
     │
 ③  Event Loop đánh thức coroutine bị treo tại `aiter_lines()`
     │
 ④  httpx đọc byte từ buffer, tìm ký tự xuống dòng (\n)
     │
 ⑤  Trả về một dòng string cho coroutine
     │
 ⑥  Code Python parse JSON, extract text, gọi `yield chunk`
     │
 ⑦  Yield trả chunk về cho `async for` trong main_loop.py
     │
 ⑧  main_loop.py gọi `print(chunk, end="", flush=True)`
     │
 ⑨  Coroutine quay lại đợi dòng SSE tiếp theo → Bước ①
```

---

![[../diagram/event_loop_threading/sse-chunk-reception.svg]]
#### 4.3.3. `await asyncio.sleep(0.05)` — Mock Mode delay

**Vị trí trong code:**
- [client.py:L79](file:///home/baudui/Downloads/llm/src/llm/client.py#L79)

```python
for word in mock_reply.split():
    yield word + " "
    await asyncio.sleep(0.05)
```

| Thuộc tính | Chi tiết |
|:---|:---|
| **Đang đợi gì?** | Một bộ đếm thời gian (timer) 50 mili-giây do Event Loop quản lý |
| **Thời gian đợi** | Chính xác 50ms |
| **Cái gì chạy trong lúc đợi?** | Event Loop có thể xử lý bất kỳ tác vụ nào khác sẵn sàng. Nếu không có gì, Event Loop ngủ (sleep) ở mức OS để tiết kiệm CPU |

---

#### 4.3.4. `await response.aread()` — Đọc body lỗi HTTP

**Vị trí trong code:**
- [cloud/gemini.py:L78](file:///home/baudui/Downloads/llm/src/llm/cloud/gemini.py#L78)
- [local/openai_compatible.py:L104](file:///home/baudui/Downloads/llm/src/llm/local/openai_compatible.py#L104)

```python
if response.status_code != 200:
    error_body = await response.aread()
```

| Thuộc tính | Chi tiết |
|:---|:---|
| **Đang đợi gì?** | Đọc toàn bộ body phản hồi lỗi từ socket mạng |
| **Khi nào xảy ra?** | Chỉ khi API trả về mã lỗi HTTP (ví dụ: 401 Unauthorized, 429 Rate Limited) |

---

## 5. Tài nguyên hệ thống: CPU, RAM, Thread

### 5.1. Bảng tổng hợp tài nguyên theo trạng thái

| Trạng thái ứng dụng | CPU Main Thread | CPU Side Thread | RAM Python | RAM OS |
|:---|:---|:---|:---|:---|
| **Đợi input bàn phím** | 0% (ngủ) | 0% (blocked bởi OS) | ~5 KB (coroutine stack) | ~8 MB (thread stack) + ~128 KB (stdin buffer) |
| **Gửi HTTP request** | <1% (rất nhanh) | N/A | ~50 KB (httpx client) | ~128 KB (socket buffer) |
| **Đợi token chunk** | 0% (ngủ) | N/A | ~5 KB (coroutine stack) | ~128 KB (socket buffer) |
| **Xử lý token chunk** | ~5% (rất nhanh) | N/A | ~10 KB (JSON parse + string concat) | Không đáng kể |
| **In token ra console** | <1% | N/A | Không đáng kể | ~4 KB (stdout buffer) |
| **Lưu history JSON** | ~2% (rất nhanh) | N/A | Tùy kích thước history | ~4 KB (file buffer) |

![[../diagram/event_loop_threading/resource-consumption.svg]]
### 5.2. Tại sao tiêu tốn CPU gần bằng 0?

Khi coroutine bị treo ở `await`, Event Loop sử dụng cơ chế **epoll** (Linux) hoặc **kqueue** (macOS) của hệ điều hành. Đây là cơ chế **thông báo sự kiện (event notification)** — Event Loop nói với OS: "Hãy đánh thức tôi khi socket này có dữ liệu hoặc timer này hết hạn". Sau đó, luồng Main Thread thực sự **ngủ ở mức hệ điều hành**, tiêu tốn 0% CPU.

Đây là khác biệt quan trọng so với **busy-waiting** (vòng lặp kiểm tra liên tục) vốn sẽ đốt 100% CPU:

```python
# ❌ BUSY WAITING — Đốt 100% CPU
while not data_available():
    pass  # CPU quay cuồng kiểm tra liên tục

# ✅ EVENT-DRIVEN — Tiêu tốn 0% CPU
await response.aiter_lines()  # OS đánh thức khi có dữ liệu
```

---

## 6. Blocking Code — Vấn đề và giải pháp

### 6.1. Vấn đề: Tại sao blocking code nguy hiểm?

Hàm `input()` của Python là hàm **blocking** — khi gọi, nó khóa cứng toàn bộ luồng hiện tại cho đến khi người dùng nhấn Enter. Nếu gọi trực tiếp trong coroutine trên Main Thread:

```python
# ❌ NGUY HIỂM — Gọi blocking code trực tiếp trong async
async def main_async():
    user_msg = input("Bạn: ")  # Main Thread bị ĐÓNG BĂNG hoàn toàn!
    # Event Loop không thể:
    #   - Nhận dữ liệu từ socket mạng
    #   - Xử lý timer hoặc callback
    #   - Chạy bất kỳ coroutine nào khác
```

Hậu quả nếu có luồng stream mạng đang chạy song song:
- Dữ liệu token từ API tích tụ trong socket buffer
- Nếu buffer đầy, OS sẽ thông báo cho server ngừng gửi (TCP flow control)
- Giao diện CLI bị treo cứng không phản hồi

### 6.2. Giải pháp: Helper `ainput()` bọc `asyncio.to_thread()`

Project sử dụng helper `ainput()` (từ `src/utils/helpers.py`) để đóng gói và cách ly mã blocking sang một luồng phụ riêng biệt:

```python
# ✅ AN TOÀN — Blocking code chạy trên Side Thread, đóng gói trong helper
user_msg = await ainput("\n👤 Bạn: ")

# Bên trong ainput() (src/utils/helpers.py):
async def ainput(prompt: str) -> str:
    return (await asyncio.to_thread(input, prompt)).strip()
```

**Cơ chế hoạt động chi tiết:**

```
  BƯỚC 1: Coroutine gọi ainput(prompt)
    │      → ainput() gọi asyncio.to_thread(input, prompt)
    │
  BƯỚC 2: asyncio tạo một Future object
    │      Future = "hộp chứa kết quả tương lai"
    │      Trạng thái ban đầu: PENDING (chưa có kết quả)
    │
  BƯỚC 3: asyncio đẩy hàm input() vào hàng đợi của ThreadPoolExecutor
    │      ThreadPoolExecutor lấy một Worker Thread rảnh rỗi
    │      Worker Thread bắt đầu thực thi: input(prompt)
    │
  BƯỚC 4: Coroutine gặp lệnh `await future`
    │      → Tạm dừng (suspend)
    │      → Nhường quyền điều khiển CPU cho Event Loop
    │
  BƯỚC 5: Event Loop tự do xử lý các tác vụ khác
    │      (Trong project này: không có tác vụ nào khác)
    │      Event Loop vào trạng thái "ngủ" (idle polling)
    │
  BƯỚC 6: Người dùng gõ chữ và nhấn Enter
    │      → input() trả về chuỗi text
    │      → Worker Thread đánh dấu Future: DONE + gán kết quả
    │      → Worker Thread gọi event_loop.call_soon_threadsafe(callback)
    │
  BƯỚC 7: Event Loop nhận callback trong lượt quét tiếp theo
    │      → Đánh thức coroutine đang đợi Future
    │
  BƯỚC 8: Coroutine tiếp tục chạy
           → ainput() gọi .strip() để xóa khoảng trắng
           → Trả về kết quả cho caller
           → Gán vào biến user_msg
```

---

![[../diagram/event_loop_threading/blocking-vs-nonblocking.svg]]
## 7. Thread Pool & Side Thread — Cơ chế chi tiết

### 7.1. ThreadPoolExecutor là gì?

`ThreadPoolExecutor` là một bộ quản lý nhóm luồng (thread pool) có sẵn trong thư viện chuẩn Python (`concurrent.futures`). Nó duy trì một nhóm các **Worker Thread** (Side Thread) sẵn sàng nhận việc.

```
┌─────────────────────────────────────────────────────────┐
│                  ThreadPoolExecutor                      │
│                                                          │
│  Hàng đợi công việc (Work Queue):                       │
│  ┌────────┐  ┌────────┐  ┌────────┐                    │
│  │ Job #1 │  │ Job #2 │  │ Job #3 │  ← (FIFO queue)    │
│  └────────┘  └────────┘  └────────┘                    │
│                                                          │
│  Worker Threads:                                         │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐    │
│  │ Thread #1    │ │ Thread #2    │ │ Thread #3    │    │
│  │ [Đang chạy   │ │ [Rảnh rỗi]  │ │ [Rảnh rỗi]  │    │
│  │  input()]    │ │              │ │              │    │
│  └──────────────┘ └──────────────┘ └──────────────┘    │
│                                                          │
│  Số lượng thread tối đa: min(32, os.cpu_count() + 4)   │
│  Ví dụ trên CPU 8 cores: max 12 threads                │
└─────────────────────────────────────────────────────────┘
```

### 7.2. Trong project này, Thread Pool được sử dụng khi nào?

| Vị trí | Hàm blocking | Lý do cần Side Thread |
|:---|:---|:---|
| [main_loop.py:L30](file:///home/baudui/Downloads/llm/src/cli/main_loop.py#L30) | `ainput(...)` → `input("\n👤 Bạn: ")` | Đọc bàn phím là blocking I/O vô hạn |
| [initialize.py:L9](file:///home/baudui/Downloads/llm/src/llm/initialize.py#L9) | `ainput(...)` → `input("👉 Nhập API Key...")` | Đọc bàn phím là blocking I/O vô hạn |

> **Lưu ý quan trọng**: Các cuộc gọi mạng HTTP (`httpx.AsyncClient`) **KHÔNG** sử dụng Thread Pool. Chúng sử dụng non-blocking socket I/O được quản lý trực tiếp bởi Event Loop thông qua `epoll`/`kqueue` của OS. Đây là lý do httpx hiệu quả hơn nhiều so với `requests` (thư viện blocking).

### 7.3. Sơ đồ tương tác Main Thread ↔ Side Thread

```
 MAIN THREAD (Event Loop)              SIDE THREAD (Worker)
════════════════════════              ══════════════════════

 ┌─────────────────────┐
 │ main_async() chạy   │
 │ print_banner()      │
 │ initialize_client() │
 │ load history        │
 └────────┬────────────┘
          │
          ▼
 ┌─────────────────────┐
 │ await ainput(        │──(Giao việc)─────► ┌───────────────────┐
 │   "\n👤 Bạn: ")     │                    │ Thực thi input()  │
 │                     │                    │ OS block thread   │
 │ Coroutine: SUSPENDED│                    │ chờ bàn phím...   │
 │ Event Loop: IDLE    │                    │                   │
 │ (Ngủ, CPU = 0%)     │                    │ User gõ "Hello"   │
 │                     │◄──(Trả kết quả)────│ input() → "Hello" │
 │ Coroutine: RESUMED  │                    └───────────────────┘
 │ user_msg = "Hello"  │
 └────────┬────────────┘
          │
          ▼
 ┌─────────────────────┐
 │ stream_chat(...)    │
 │ Mở kết nối HTTP     │──(Network I/O)───► API Server
 │ Đợi token chunk     │◄──(SSE Stream)────  (Gemini/Ollama)
 │ print(chunk)        │
 │ Đợi chunk tiếp...   │
 │ ...lặp lại...       │
 └────────┬────────────┘
          │
          ▼
 ┌─────────────────────┐
 │ print_turn_stats()  │  ← Hàm đồng bộ, chạy rất nhanh
 │ save_to_file()      │  ← Hàm đồng bộ, ghi file JSON
 └────────┬────────────┘
          │
          ▼
 ┌─────────────────────┐
 │ await ainput(        │──(Giao việc)─────► Side Thread
 │   "\n👤 Bạn: ")     │                    chờ lượt chat tiếp
 │ ...lặp lại...       │
 └─────────────────────┘
```

![[../diagram/event_loop_threading/thread-pool-architecture.svg]]
### 7.4. Tại sao `input()` cần Side Thread nhưng `httpx` thì không?

| Đặc điểm | `input()` | `httpx.AsyncClient` |
|:---|:---|:---|
| **Loại I/O** | Blocking synchronous I/O (stdin) | Non-blocking asynchronous I/O (socket) |
| **API** | Đồng bộ — hàm chỉ trả về khi có dữ liệu | Bất đồng bộ — hàm trả về `coroutine` ngay lập tức |
| **Tương thích asyncio?** | ❌ Không — sẽ khóa Event Loop | ✅ Có — tích hợp với Event Loop qua `epoll`/`kqueue` |
| **Giải pháp** | Chạy trên Side Thread (qua `ainput()`) | Chạy trực tiếp trên Main Thread |

**Giải thích sâu**: `httpx` sử dụng **non-blocking socket** — khi tạo kết nối mạng, socket được cấu hình ở chế độ `O_NONBLOCK`. Nghĩa là khi gọi `recv()` (đọc dữ liệu), nếu chưa có dữ liệu, hàm trả về ngay lập tức với mã lỗi `EAGAIN` thay vì chặn luồng. Event Loop sau đó đăng ký socket này với `epoll` để nhận thông báo khi dữ liệu tới.

Ngược lại, `input()` sử dụng **blocking read** trên file descriptor `stdin` — không có cách nào biến nó thành non-blocking một cách an toàn trong Python, nên buộc phải cách ly sang Side Thread (thông qua helper `ainput()`).

---

## 8. Luồng thực thi hoàn chỉnh của một lượt chat

Dưới đây là mô tả chi tiết **theo trục thời gian** của một lượt chat hoàn chỉnh, với chú thích rõ tại mỗi thời điểm CPU đang làm gì:

```
THỜI GIAN    MAIN THREAD                      SIDE THREAD         OS / NETWORK
─────────    ───────────                      ───────────         ────────────
t=0.000s     ┌ ainput() → to_thread(input) ►  input() bắt đầu
             │ Coroutine TREO                 Hiển thị prompt
             │ Event Loop: IDLE               "👤 Bạn: "
             │ CPU: 0%                        Thread BLOCKED
             │                                chờ stdin
             │                                CPU: 0%
             │
t=3.500s     │                                User gõ "Hello"
             │                                và nhấn Enter
             │                                input() → "Hello"
             │ Coroutine THỨC DẬY ◄────────   Thread trả kết quả
             │ user_msg = "Hello"              Thread rảnh rỗi
             │
t=3.501s     │ Kiểm tra exit/quit → Không
             │ In "🤖 Gemini đang suy nghĩ..."
             │ In "🤖 Trả lời: "
             │
t=3.502s     │ stream_chat() bắt đầu
             │ history.add_user_message()
             │
t=3.503s     │ httpx.AsyncClient() khởi tạo                      DNS lookup
             │ client.stream("POST", url)                         bắt đầu
             │ Coroutine TREO
             │ Event Loop chờ socket
             │
t=3.510s     │                                                    DNS → IP
             │                                                    TCP SYN →
t=3.520s     │                                                    ← SYN-ACK
             │                                                    TCP ACK →
t=3.530s     │                                                    TLS handshake
             │                                                    ↔ (2 round-trips)
t=3.580s     │                                                    HTTP POST →
             │                                                    (gửi payload JSON)
             │
t=4.100s     │                                                    ← HTTP 200 OK
             │ Coroutine THỨC DẬY                                 (headers nhận xong)
             │ response.status_code == 200
             │ Bắt đầu aiter_lines()
             │ Coroutine TREO chờ chunk đầu
             │
t=4.500s     │                                                    ← data: {"text":"Xin"}
             │ Coroutine THỨC DẬY
             │ Parse JSON → chunk = "Xin"
             │ yield "Xin" → print("Xin")
             │ Coroutine TREO chờ chunk tiếp
             │ CPU: <1ms xử lý, rồi 0%
             │
t=4.550s     │                                                    ← data: {"text":" chào"}
             │ Coroutine THỨC DẬY
             │ chunk = " chào" → print(" chào")
             │ Coroutine TREO
             │
t=4.600s     │                                                    ← data: {"text":"!"}
             │ chunk = "!" → print("!")
             │
t=4.650s     │                                                    ← data: {usageMetadata}
             │ Lưu last_usage_metadata
             │
t=4.700s     │                                                    ← data: [DONE]
             │ Stream kết thúc
             │ history.add_model_message()
             │ Generator hoàn tất
             │
t=4.701s     │ print_turn_stats()              (ĐỒNG BỘ — chạy trên Main Thread)
             │ count_tokens_tiktoken()
             │ calculate_cost()
             │ In bảng thống kê
             │
t=4.705s     │ history.save_to_file()          (ĐỒNG BỘ — ghi file JSON)
             │ Mở file → json.dump → đóng file
             │
t=4.710s     │ Quay lại đầu while True
             └ ainput() → to_thread(input) ►   input() cho lượt tiếp

![[../diagram/event_loop_threading/chat-turn-timeline.svg]]
```

> **Quan sát quan trọng**: Trong suốt khoảng t=3.503s đến t=4.700s (~1.2 giây), Main Thread chỉ thực sự "làm việc" (chiếm CPU) khoảng ~5-10ms tổng cộng (parse JSON, print text). Phần còn lại ~1190ms, CPU hoàn toàn rảnh rỗi đang ngủ chờ dữ liệu mạng.

---

## 9. Khi Event Loop kết thúc

Khi người dùng gõ `exit` hoặc `quit`, hoặc nhấn `Ctrl+C`:

### 9.1. Kết thúc bình thường (exit/quit)

```python
# main_loop.py
if user_msg.lower() in ['exit', 'quit']:
    print("\n👋 Tạm biệt và hẹn gặp lại!")
    break  # Thoát vòng while True
```

Sau khi `break`, hàm `main_async()` kết thúc → `asyncio.run()` thực hiện dọn dẹp:

1. **Thu gom Tasks**: Tìm và hủy (`cancel()`) tất cả các Tasks đang chạy ngầm (nếu có)
2. **Đóng ThreadPoolExecutor**: Gửi tín hiệu dừng đến tất cả Worker Threads. Đợi các thread đang bận hoàn thành (nếu có thread đang chạy `input()`, nó sẽ phải chờ thread đó kết thúc — trong trường hợp này thread đã rảnh vì user vừa gõ "exit")
3. **Đóng Event Loop**: Giải phóng toàn bộ tài nguyên: selector (epoll), hàng đợi sự kiện, callbacks đã đăng ký
4. **Trả quyền điều khiển**: Về hàm `main()` trong [main.py](file:///home/baudui/Downloads/llm/main.py), chương trình thoát bình thường

### 9.2. Kết thúc đột ngột (Ctrl+C)

```python
# main.py
def main():
    try:
        asyncio.run(main_async())
    except KeyboardInterrupt:
        print("\n\n👋 Tạm biệt!")
        sys.exit(0)
```

Khi nhấn `Ctrl+C`:
1. OS gửi tín hiệu `SIGINT` đến tiến trình Python
2. Python ném ngoại lệ `KeyboardInterrupt`
3. Nếu đang ở trong `await ainput(...)`: Side Thread bị gián đoạn, `KeyboardInterrupt` được ném trong coroutine
4. Exception lan truyền lên đến `asyncio.run()` → rồi lên `main()`
5. Khối `except KeyboardInterrupt` trong [main_loop.py:L54](file:///home/baudui/Downloads/llm/src/cli/main_loop.py#L54) hoặc [main.py:L12](file:///home/baudui/Downloads/llm/main.py#L12) bắt exception và thoát sạch

![[../diagram/event_loop_threading/event-loop-shutdown.svg]]
---

## Tổng kết

| Khái niệm | Vai trò trong project | File chính |
|:---|:---|:---|
| **Event Loop** | Bộ điều phối trung tâm, quản lý mọi coroutine và sự kiện I/O | [main.py:L11](file:///home/baudui/Downloads/llm/main.py#L11) |
| **Coroutine** | Đơn vị công việc bất đồng bộ, có thể tạm dừng/tiếp tục | [main_loop.py](file:///home/baudui/Downloads/llm/src/cli/main_loop.py), [client.py](file:///home/baudui/Downloads/llm/src/llm/client.py) |
| **`await`** | Điểm tạm dừng — coroutine nhường CPU cho Event Loop | 6 vị trí trong codebase (xem mục 4) |
| **ThreadPoolExecutor** | Nhóm Worker Threads xử lý hàm blocking | Quản lý bởi `asyncio` (mặc định) |
| **Side Thread** | Luồng phụ chạy hàm `input()` blocking qua `ainput()` | [main_loop.py:L30](file:///home/baudui/Downloads/llm/src/cli/main_loop.py#L30) |
| **`ainput()` (bọc `asyncio.to_thread()`)** | Cầu nối giữa mã blocking và Event Loop | [helpers.py:L5](file:///home/baudui/Downloads/llm/src/utils/helpers.py#L5), gọi từ [main_loop.py:L30](file:///home/baudui/Downloads/llm/src/cli/main_loop.py#L30), [initialize.py:L9](file:///home/baudui/Downloads/llm/src/llm/initialize.py#L9) |
| **`httpx.AsyncClient`** | Kết nối mạng non-blocking, tích hợp Event Loop | [cloud/gemini.py:L75](file:///home/baudui/Downloads/llm/src/llm/cloud/gemini.py#L75) |
| **SSE Stream** | Giao thức nhận token realtime từ API | [cloud/gemini.py:L82](file:///home/baudui/Downloads/llm/src/llm/cloud/gemini.py#L82) |
