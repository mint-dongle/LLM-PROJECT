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
    or os.urandom(32)
)

logger = logging.getLogger(__name__)

create_table()

@app.template_filter("br_tag")
def br_tag(value):
    return Markup(
        escape(value or "").replace("\n","<br>\n")
    )

def send_sse(event,data):
    return(
        f"event: {event}\n"
        f"data: {json.dumps(data,ensure_ascii=False)}\n\n"
    )

def build_local_context(documents):
    if not documents:
        return "No relevant local documents were found."
    chunks = []

    for index,doc in enumerate(documents,start=1):
        content = getattr(doc,"page_content","").strip()\

        if not content:
            continue

        metadata = getattr(
            doc,"metadata",{}
        ) or {}
        source = metadata.get(
            "source",
            "Local medical document"
        )

        chunks.append(
            f"[Local Document {index}]\n"
            f"Source: {source}\n"
            f"Content: {content}"
        )
    return "\n\n".join(chunks)

def build_web_content(sources):
    if not sources:
        return "No web search result available"
    chunks = []
    for index,source in enumerate(sources,start=1):
        chunks.append(
            f"[{index}]\n"
            f"Title: {source.get('title','web source')}\n"
            f"URL: {source.get('url','')}\n"
            f"Snippet: {source.get('snippet','')}"
        )

    return "\n\n".join(chunks)

#llm response into normal str
def extract_answer(response):
    content = getattr(
        response,"content",response
    )
    if isinstance(content,str):
        return content
    #some time content list or text
    if isinstance(content,list):
        parts = []

        for item in content:
            if isinstance(item,dict):
                parts.append(item.get("text",""))
            elif isinstance(item,str):
                parts.append(item)
        return "".join(parts)
    return str(content)

# create conversation
def get_or_create_conversation(conversation_id, question):
    if conversation_id:
        try:
            conversation_id = int(conversation_id)
            if conversation_exists(conversation_id):
                session["activate_conversation"] = conversation_id
                return conversation_id, False
        except (ValueError,TypeError):
            pass

        conversation_id =  create_conversation(
            question[:50]
        )
        session["active_conversation"] = conversation_id
        return conversation_id, True

#previous conversation history
def get_previous_history(conversation_id):
    return get_conversation_history(
        conversation_id,
        limit=10
    )