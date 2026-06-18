import os
import logging

def setup_logger() -> logging.Logger:
    """
    Cài đặt hệ thống Logger trung tâm cho toàn bộ dự án.
    Ghi cả log ra file (logs/app.log) và hiển thị ra Console.
    """
    log_dir = "logs"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
        
    logger = logging.getLogger("LLM_Client")
    logger.setLevel(logging.INFO)
    
    # Tránh nhân bản handlers khi gọi thiết lập nhiều lần
    if logger.handlers:
        return logger
        
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] [%(filename)s:%(lineno)d]: %(message)s", "%Y-%m-%d %H:%M:%S")
    
    # 1. File Handler: Lưu log chi tiết cho việc debug
    file_handler = logging.FileHandler(os.path.join(log_dir, "app.log"), encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # 2. Console Handler: Hiển thị log trực tiếp lên màn hình
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(console_handler)
    
    return logger

# Export instance duy nhất
logger = setup_logger()
