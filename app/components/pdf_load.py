# pdf load and text chunks convert

import os
from langchain_community.document_loaders import PyPDFLoader, DirectoryLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from app.config.config import DATA_PATH, CHUNK_SIZE, CHUNK_OVERLAP
from app.common.logger import get_logger
from app.common.custom_exception import CustomException

logger = get_logger(__name__)

#pdf load
def load_pdf_files():
    try:
        if not os.path.exists(DATA_PATH):
            raise CustomException("Datapath Doesn't exist")
        logger.info(f"Loading files from {DATA_PATH} path.")

        loader = DirectoryLoader(
            DATA_PATH,
            glob="*.pdf",
            loader_cls=PyPDFLoader
        )
        documents = loader.load() #main pdf store
        if not documents:
            logger.info("No pdf was found.")
        else:
            logger.info(f"Succesfully fetched {len(documents)} of docs.")
        return documents
    except Exception as e:
        error_message = CustomException("Failed to load PDF",e)
        logger.error(str(error_message))
        return []

#text chunks
def create_text_chunks(documents):
    try:
        if not documents:
            raise CustomException("No documents were found.")
        logger.info(f"Splitting {len(documents)} len of docs... into chunks.")
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size = CHUNK_SIZE,
            chunk_overlap = CHUNK_OVERLAP
        )
        text_chunks = text_splitter.split_documents(documents) #main chunks
        logger.info(f"Generated {len(text_chunks)} len of text chunks.")
        return text_chunks
    except Exception as e:
        error_message = CustomException("Failed to generate text chunks.",e)
        logger.error(str(error_message))
        return []
