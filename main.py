# 🚦 ENTRY POINT (Nơi bạn bấm RUN để khởi động app)
import sys
import asyncio
from dotenv import load_dotenv
load_dotenv()

from src.cli.main_loop import main_async

def main():
    try:
        asyncio.run(main_async())
    except KeyboardInterrupt:
        print("\n\n👋 Tạm biệt!")
        sys.exit(0)

if __name__ == "__main__":
    main()
