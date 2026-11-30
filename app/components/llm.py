from langchain_groq import ChatGroq
from app.common.logger import get_logger
from app.common.custom_exception import CustomException
from app.config.config import GROQ_API_KEY

logger = get_logger(__name__)
def load_llm(model_name : str = "", groq_api_key : str = GROQ_API_KEY):
    try:
        logger.info("Loading LLM from Groq...")

        llm = ChatGroq(
            groq_api_key = groq_api_key,
            model_name = model_name,
            temperature=0.7,
            max_tokens=500,
            )
        logger.info("LLM Loaded successfully from Groq..")
        return llm
    except Exception as e:
        error_message = CustomException("Failed to load LLM model.",e)
        logger.error(str(error_message))
        return None