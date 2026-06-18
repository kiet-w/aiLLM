# ⚙️ Đọc file .env, cấu hình hệ thống
import os


# Cấu hình Local LLM
USE_LOCAL_LLM = os.getenv("USE_LOCAL_LLM", "true").lower() == "true"
LOCAL_API_BASE = os.getenv("LOCAL_API_BASE", "http://localhost:11434/v1")
LOCAL_MODEL = os.getenv("LOCAL_MODEL", "llama3.2:3b")

# Cấu hình Gemini Cloud
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
