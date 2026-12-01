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
    delete_chat,
    clear_history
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

def build_web_context(sources):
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

#prepare the llm prompt
def prepare_answer(question,chat_history):
    documents = retrieve_local_documents(question)

    local_context = build_local_context(documents)
    
    sources = []
    if need_web_search(question,documents):
        sources = search_web(
            question,max_results=5
        )
    web_context = build_web_context(sources)

    llm = load_llm()
    if llm is None:
        raise RuntimeError("Groq LLM unavailable.")

    prompt = set_custom_prompt().format(
        local_context = local_context,
        web_context = web_context,
        chat_history = (chat_history or "No previous conversation."),
        question = question
    )
    return llm,prompt,sources 

#generate a complete answer
def generate_answer(question,chat_history):
    llm,prompt,sources = prepare_answer(
        question,chat_history
    )

    response = llm.invoke(prompt)

    answer = extract_answer(response).strip()
    if not answer:
        raise RuntimeError("Empty answer returned by Groq LLM.")

    return answer, sources

# main page route (chatbot page)

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        question = request.form.get("prompt", "").strip()
        if not question:
            return redirect(url_for("index"))

        if len(question) > 5000:
            return "Your question is too long.", 400

        conversation_id, is_new = get_or_create_conversation(
            request.form.get("conversation_id"), question
        )

        try:
            chat_history = get_conversation_history(conversation_id)

            save_message(conversation_id, "user", question)

            answer, sources = generate_answer(question, chat_history)
            save_message(conversation_id, "assistant", answer)

        except Exception:
            logger.exception("Normal chat failed.")
            answer = ("Sorry, something went wrong. "
                      "Please try again.")
            save_message(conversation_id, "assistant", answer)

        return redirect(url_for("index", conversation_id=conversation_id))

    # Handle GET requests.
    conversation_id = request.args.get("conversation_id", type=int)
    if not conversation_id:
        conversation_id = session.get("active_conversation")

    messages = []

    if conversation_id and conversation_exists(conversation_id):
        session["active_conversation"] = conversation_id
        messages = get_messages(conversation_id)
    else:
        conversation_id = None
        session.pop("active_conversation", None)

    conversations = get_conversation()
    return render_template(
        "index.html",
        messages=messages,
        conversations=conversations,
        conversation_id=conversation_id,
        active_id=conversation_id
    )

#streaming chat api
#recieved a ques in json format
#and stream the answer back to the browser

@app.route('/chat', methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}

    question = data.get("prompt","")

    if not isinstance(question,str):
        return jsonify({"error": "invalide question."}),400
    question = question.strip()
    if not question:
        return jsonify({"error": "Please enter a question."}),400
    if len(question) > 500:
        return jsonify({"error": "Your question is too long."}),400
    conversation_id, is_new = get_or_create_conversation(
        data.get("Conversation_id"),question
    )
    try:
        chat_history = get_previous_history(conversation_id)

        save_message(conversation_id, "user", question)

        answer, sources = generate_answer(question, chat_history)
        save_message(conversation_id, "assistant", answer)
    except Exception:
        logger.exception("Could not save user message.")
        return jsonify({"error": "Could not save your message."}),500

    @stream_with_context
    def generate():
        try:
            yield send_sse("status", {
                "stage": "search",
                "message": "Searching medical documents..."
            })
            documents = retrieve_local_documents(question)
            local_context = build_local_context(documents)
            sources = []
            if need_web_search(question,documents):
                yield send_sse("status", {
                    "stage": "web",
                    "message": "Searching DuckDuckGo..."
                })
                sources = search_web(question, max_results=5)
            else:
                yield send_sse("status", {
                    "stage": "local",
                    "message": "Searching medical documents..."
                })

            web_context = build_web_context(sources)

            yield send_sse("status", {
                "stage": "thinking",
                "message": "Analyzing medical info..."
            })

            llm = load_llm()
            if llm is None:
                raise RuntimeError("Groq LLM unavailable.")
            #final prompt
            prompt = set_custom_prompt().format(
                local_context = local_context,
                web_context = web_context,
                chat_history = (chat_history or "No previous conversation"),
                question = question
            )
            yield send_sse("status", {
                "stage": "generating",
                "message": "Genrating your answer..."
            })

            answer_part = [] #stores all answers chunks

            for chunk in llm.stream(prompt):
                piece = extract_answer(chunk)
                if piece:
                    answer_part.append(piece)
                    # sends token to the browser
                    yield send_sse("token",{"token":piece})
                #complete answer
                answer = "".join(answer).strip()
                if not answer:
                    raise RuntimeError("Groq returned an empty answer.")
                save_message(conversation_id,"assistant",answer)

                #send complete event
                yield send_sse("done",{
                    "answer":answer,
                    "conversation_id":conversation_id,
                    "sources":sources,
                    "is_new":is_new,
                    "title":question[:50]
                })
        except Exception:
            logger.exception("See Chat Failed.")
            yield send_sse("error",{
                "message":(
                    "Unable to generate an answer."
                    "Please try again."
                )
            })

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control":"no-cache",
            "X-Accel-Buffering":"no",
            "Connection":"keep-alive"
        }
    )

@app.route("/new")
def new_chat():
    session.pop("active_conversation",None)
    return redirect(url_for("index"))


@app.route("/delete/<int:chat_id>")
def delete(chat_id):
    delete_chat(chat_id)
    if session.get("active_conversation") == chat_id:
        session.pop(
            "active_conversation",None
        )
    return redirect(url_for("index"))

@app.route("/clear")
def clear():
    clear_history()
    session.pop("active_conversation",None)
    return redirect(url_for("index"))