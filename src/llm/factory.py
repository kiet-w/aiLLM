from src.llm.base import BaseLLMClient
from src.llm.cloud.gemini import GeminiCloudConnector
from src.llm.local.openai_compatible import LocalLLMConnector
from src.utils.config import (
    GEMINI_API_KEY, GEMINI_MODEL,
    USE_LOCAL_LLM, LOCAL_API_BASE, LOCAL_MODEL
)
from src.utils.logger import logger

def create_llm_client() -> BaseLLMClient:
    """Factory Pattern - Tạo client theo config"""
    
    if USE_LOCAL_LLM:
        logger.info(f"🔧 Khởi tạo Local LLM: {LOCAL_MODEL} @ {LOCAL_API_BASE}")
        return LocalLLMConnector(
            local_base=LOCAL_API_BASE,
            model=LOCAL_MODEL
        )
    
    logger.info(f"☁️  Khởi tạo Gemini Cloud: {GEMINI_MODEL}")
    return GeminiCloudConnector(
        api_key=GEMINI_API_KEY,
        model=GEMINI_MODEL
    )
