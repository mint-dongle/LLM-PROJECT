import os
import json
import logging

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    Response,
    stream_with_context,
    jsonify
)
from dotenv import load_dotenv
from markupsafe import Markup,escape
from app.components.retriever import (
    retrieve_local_documents,
    need_web_search,
    set_custom_prompt
)
from app.components.llm import load_llm
from app.components.web_search import search_web
from app.components.history import (
    create_table,
    create_conversation,
    conversation_exists,
    save_message,
    get_messages,
    get_conversation,
    get_conversation_history,
    delete_chat
)

load_dotenv()
app = Flask(__name__)

app.secret_key = (
    os.getenv("FLASK_SECRET_KEY")
)