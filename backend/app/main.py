from __future__ import annotations

import uuid
from typing import List
from flask import Flask, jsonify, render_template, request, session, redirect
from flask_cors import CORS

from .config import settings
import oci

from .oci_auth import get_oci_config_and_signer

from .db import (
    add_chat_message,
    add_chunks,
    add_source as db_add_source,
    create_twin as db_create_twin,
    delete_twin as db_delete_twin,
    get_twin as db_get_twin,
    init_db,
    list_chunks_by_twin,
    search_chunks,
    list_sources as db_list_sources,
    list_twins as db_list_twins,
)
from .embeddings.factory import build_embedding
from .ingest.registry import build_registry
from .llm.factory import build_llm
from .prompts import get_prompt_pack
from .rag import search
from .store import Chunk
from .utils.documents import extract_text_from_bytes
from .utils.text import chunk_text

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = settings.app_name + "-secret"
CORS(
    app,
    resources={r"/api/*": {"origins": "*"}},
    methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.route("/api/<path:_path>", methods=["OPTIONS"])
def options_handler(_path: str):
    return ("", 204)

registry = build_registry()
llm = build_llm()
embedder = build_embedding()
init_db()


def build_mgmt_client() -> oci.generative_ai.GenerativeAiClient:
    config, signer = get_oci_config_and_signer(
        config_file=settings.oci_config_file,
        profile=settings.oci_profile,
    )
    kwargs = {
        "retry_strategy": oci.retry.DEFAULT_RETRY_STRATEGY,
    }
    if settings.oci_genai_mgmt_endpoint:
        kwargs["service_endpoint"] = settings.oci_genai_mgmt_endpoint
    if signer:
        kwargs["signer"] = signer
    return oci.generative_ai.GenerativeAiClient(config, **kwargs)


def _ensure_session():
    if "anon_id" not in session:
        session["anon_id"] = str(uuid.uuid4())


@app.before_request
def ensure_session():
    if request.path.startswith("/static"):
        return None
    _ensure_session()
    return None


def _is_admin() -> bool:
    return bool(session.get("is_admin"))


def _owner_id() -> str | None:
    return None if _is_admin() else session.get("anon_id")




@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "provider": settings.llm_provider,
        "embedding_provider": settings.embedding_provider,
    }


@app.get("/api/ingest/modules")
def list_modules():
    return jsonify(sorted(registry.keys()))


@app.get("/api/models")
def list_models():
    if not settings.oci_compartment_id:
        return jsonify({"error": "OCI_COMPARTMENT_ID is required"}), 400

    capability = request.args.get("capability")
    vendor = request.args.get("vendor")
    lifecycle_state = request.args.get("lifecycle_state")
    limit = request.args.get("limit")

    client = build_mgmt_client()
    kwargs = {}
    if vendor:
        kwargs["vendor"] = vendor
    if lifecycle_state:
        kwargs["lifecycle_state"] = lifecycle_state
    if capability:
        kwargs["capability"] = [c.strip() for c in capability.split(",") if c.strip()]
    if limit:
        kwargs["limit"] = int(limit)

    try:
        resp = client.list_models(compartment_id=settings.oci_compartment_id, **kwargs)
    except oci.exceptions.ServiceError as exc:  # pragma: no cover - runtime only
        return (
            jsonify(
                {
                    "error": f"OCI list_models failed: status={exc.status}, code={exc.code}, message={exc.message}",
                }
            ),
            502,
        )

    items = getattr(resp.data, "items", None) or []
    def _to_json(obj):
        try:
            return oci.util.to_dict(obj)
        except Exception:
            if hasattr(obj, "to_dict"):
                return obj.to_dict()
            return {k: v for k, v in obj.__dict__.items() if not k.startswith("_")}
    simplified = []
    for m in items:
        d = _to_json(m)
        simplified.append(
            {
                "id": d.get("id"),
                "displayName": d.get("display_name") or d.get("displayName"),
                "vendor": d.get("vendor"),
                "version": d.get("version"),
                "capabilities": d.get("capabilities"),
                "lifecycleState": d.get("lifecycle_state") or d.get("lifecycleState"),
                "type": d.get("type"),
            }
        )
    return jsonify({"items": simplified})


@app.get("/")
def studio_page():
    if not session.get("auth_choice"):
        return render_template("login.html", active_nav="", show_guest=True)
    return render_template("studio.html", active_nav="studio")


@app.get("/chat")
def chat_page():
    if not session.get("auth_choice"):
        return render_template("login.html", active_nav="", show_guest=True)
    return render_template("chat.html", active_nav="chat")


@app.get("/login")
def login_page():
    return render_template("login.html", active_nav="", show_guest=True)


@app.post("/login")
def login():
    user = (request.form.get("username") or "").strip()
    pwd = (request.form.get("password") or "").strip()
    if user == settings.admin_user and pwd == settings.admin_pass and user:
        session["is_admin"] = True
        session["auth_choice"] = "admin"
        return redirect("/")
    return render_template("login.html", active_nav="", error="Invalid credentials"), 401


@app.get("/guest")
def guest():
    session["auth_choice"] = "guest"
    return redirect("/")


@app.get("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.get("/api/debug/context")
def debug_context():
    twin_id = request.args.get("twinId")
    query = request.args.get("q", "")
    top_k = int(request.args.get("topK", 8))
    twin = db_get_twin(twin_id, owner_id=_owner_id())
    if not twin:
        return jsonify({"error": "invalid twin"}), 400

    if settings.db_backend.lower() == "adb":
        qvec = embedder.embed_query(query)
        ranked = search_chunks(twin_id, qvec, top_k)
    else:
        all_chunks = list_chunks_by_twin(twin_id)
        ranked = search(all_chunks, query, embedder=embedder, top_k=top_k)
    return jsonify({
        "query": query,
        "topK": top_k,
        "results": [
            {
                "chunkId": c.id,
                "sourceId": c.source_id,
                "score": score,
                "text": c.text[:1200],
            }
            for c, score in ranked
        ],
    })


@app.get("/api/twins")
def list_twins():
    return jsonify(db_list_twins(owner_id=_owner_id()))


@app.post("/api/twins")
def create_twin():
    data = request.get_json(force=True)
    twin = db_create_twin(
        name=data.get("name", "Untitled"),
        description=data.get("description"),
        twin_type=data.get("twinType"),
        owner_id=_owner_id(),
    )
    return jsonify(twin), 201


@app.get("/api/twins/<twin_id>")
def get_twin(twin_id: str):
    twin = db_get_twin(twin_id, owner_id=_owner_id())
    if not twin:
        return jsonify({"error": "not found"}), 404
    return jsonify(twin)


@app.delete("/api/twins/<twin_id>")
def delete_twin(twin_id: str):
    twin = db_get_twin(twin_id, owner_id=_owner_id())
    if not twin:
        return jsonify({"error": "not found"}), 404
    db_delete_twin(twin_id)
    return ("", 204)


@app.get("/api/sources")
def list_sources():
    twin_id = request.args.get("twinId")
    twin = db_get_twin(twin_id, owner_id=_owner_id())
    if not twin:
        return jsonify({"error": "invalid twin"}), 404
    sources = db_list_sources(twin_id=twin_id)
    return jsonify(sources)


@app.post("/api/sources")
def add_source():
    data = request.get_json(force=True)
    twin_id = data.get("twinId")
    twin = db_get_twin(twin_id, owner_id=_owner_id())
    if not twin:
        return jsonify({"error": "invalid twin"}), 400

    source_type = data.get("type")
    if source_type not in registry:
        return jsonify({"error": "invalid source type"}), 400

    text = data.get("text", "")
    url = data.get("url")
    if not text.strip() and not (source_type == "url" and url):
        return jsonify({"error": "text required"}), 400

    module = registry[source_type]
    try:
        result = module.process(text=text, title=data.get("title"), url=url)
    except Exception as exc:
        return jsonify({"error": f"Ingestion failed: {exc}"}), 400

    source = db_add_source(
        twin_id=twin_id,
        source_type=source_type,
        title=result.title,
        url=data.get("url"),
        text=result.text,
    )

    try:
        chunks: List[Chunk] = []
        for piece in chunk_text(result.text):
            chunk_id = str(uuid.uuid4())
            chunks.append(Chunk(
                id=chunk_id,
                twin_id=twin_id,
                source_id=source["id"],
                text=piece,
                embedding=embedder.embed_document(piece),
            ))
        add_chunks(chunks)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify({"source": source})


@app.post("/api/sources/upload")
def upload_source():
    twin_id = request.form.get("twinId")
    twin = db_get_twin(twin_id, owner_id=_owner_id())
    if not twin:
        return jsonify({"error": "invalid twin"}), 400

    source_type = request.form.get("type", "doc")
    if source_type not in registry:
        return jsonify({"error": "invalid source type"}), 400

    upload = request.files.get("file")
    if not upload or not upload.filename:
        return jsonify({"error": "file required"}), 400

    try:
        data = upload.read()
        text = extract_text_from_bytes(upload.filename, data)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    title = request.form.get("title") or upload.filename
    module = registry[source_type]
    result = module.process(text=text, title=title)

    source = db_add_source(
        twin_id=twin_id,
        source_type=source_type,
        title=result.title,
        url=None,
        text=result.text,
    )

    try:
        chunks: List[Chunk] = []
        for piece in chunk_text(result.text):
            chunk_id = str(uuid.uuid4())
            chunks.append(Chunk(
                id=chunk_id,
                twin_id=twin_id,
                source_id=source["id"],
                text=piece,
                embedding=embedder.embed_document(piece),
            ))
        add_chunks(chunks)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify({"source": source})


@app.post("/api/chat")
def chat():
    data = request.get_json(force=True)
    twin_id = data.get("twinId")
    message = data.get("message", "")
    top_k = int(data.get("topK", 5))
    mode = data.get("mode", "grounded")
    max_tokens = data.get("maxTokens")
    history = data.get("history", [])

    twin = db_get_twin(twin_id, owner_id=_owner_id())
    if not twin:
        return jsonify({"error": "invalid twin"}), 400

    try:
        if settings.db_backend.lower() == "adb":
            qvec = embedder.embed_query(message)
            ranked = search_chunks(twin_id, qvec, top_k)
        else:
            all_chunks = list_chunks_by_twin(twin_id)
            ranked = search(all_chunks, message, embedder=embedder, top_k=top_k)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502

    context = "\n\n".join([c.text for c, _ in ranked])
    prompts = get_prompt_pack(
        mode,
        name=twin.get("name", "the twin"),
        twin_type=twin.get("twin_type", "person"),
    )
    history_text = ""
    if isinstance(history, list) and history:
        trimmed = history[-10:]
        lines = []
        for item in trimmed:
            role = (item.get("role") or "user").upper()
            content = (item.get("text") or "")[:800]
            if content:
                lines.append(f"{role}: {content}")
        if lines:
            history_text = "Conversation so far:\n" + "\n".join(lines) + "\n\n"

    prompt = (
        f"Mode: {prompts.style_note}\n\n"
        "Instructions: Use the context to answer. If the answer is present, answer directly. "
        "Include a short supporting quote or phrase from the context, but do not say 'the context says' or similar. "
        "Just answer and add the quote naturally.\n\n"
        f"{history_text}Context:\n{context}\n\nQuestion:\n{message}"
    )

    try:
        if isinstance(max_tokens, int) and max_tokens > 0 and hasattr(llm, "max_tokens"):
            old = llm.max_tokens
            llm.max_tokens = max_tokens
            response = llm.generate(system=prompts.system, messages=[prompt])
            llm.max_tokens = old
        else:
            response = llm.generate(system=prompts.system, messages=[prompt])
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502

    add_chat_message(twin_id, "user", message)
    add_chat_message(twin_id, "twin", response.text)

    return jsonify({
        "response": response.text,
        "sources": [c.source_id for c, _ in ranked],
    })


@app.post("/api/chat_multi")
def chat_multi():
    data = request.get_json(force=True)
    twin_ids = data.get("twinIds") or []
    message = data.get("message", "")
    top_k = int(data.get("topK", 5))
    mode = data.get("mode", "grounded")
    max_tokens = data.get("maxTokens")
    history = data.get("history", [])

    if not isinstance(twin_ids, list) or not twin_ids:
        return jsonify({"error": "twinIds required"}), 400

    responses = []
    for twin_id in twin_ids:
        twin = db_get_twin(twin_id, owner_id=_owner_id())
        if not twin:
            responses.append({"twinId": twin_id, "name": "Unknown", "response": "Twin not found."})
            continue

        try:
            if settings.db_backend.lower() == "adb":
                qvec = embedder.embed_query(message)
                ranked = search_chunks(twin_id, qvec, top_k)
            else:
                all_chunks = list_chunks_by_twin(twin_id)
                ranked = search(all_chunks, message, embedder=embedder, top_k=top_k)
        except RuntimeError as exc:
            responses.append({"twinId": twin_id, "name": twin.get("name", "Twin"), "response": str(exc)})
            continue

        context = "\n\n".join([c.text for c, _ in ranked])
        prompts = get_prompt_pack(
            mode,
            name=twin.get("name", "the twin"),
            twin_type=twin.get("twin_type", "person"),
        )

        history_text = ""
        if isinstance(history, list) and history:
            trimmed = history[-10:]
            lines = []
            for item in trimmed:
                role = (item.get("role") or "user").upper()
                content = (item.get("text") or "")[:800]
                if content:
                    lines.append(f"{role}: {content}")
            if lines:
                history_text = "Conversation so far:\n" + "\n".join(lines) + "\n\n"

        prompt = (
            f"Mode: {prompts.style_note}\n\n"
            "Instructions: Use the context to answer. If the answer is present, answer directly. "
            "Include a short supporting quote or phrase from the context, but do not say 'the context says' or similar. "
            "Just answer and add the quote naturally.\n\n"
            f"{history_text}Context:\n{context}\n\nQuestion:\n{message}"
        )

        try:
            if isinstance(max_tokens, int) and max_tokens > 0 and hasattr(llm, "max_tokens"):
                old = llm.max_tokens
                llm.max_tokens = max_tokens
                response = llm.generate(system=prompts.system, messages=[prompt])
                llm.max_tokens = old
            else:
                response = llm.generate(system=prompts.system, messages=[prompt])
        except RuntimeError as exc:
            responses.append({"twinId": twin_id, "name": twin.get("name", "Twin"), "response": str(exc)})
            continue

        add_chat_message(twin_id, "user", message)
        add_chat_message(twin_id, "twin", response.text)
        responses.append({"twinId": twin_id, "name": twin.get("name", "Twin"), "response": response.text})

    return jsonify({"responses": responses})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
def _ensure_session():
    if "anon_id" not in session:
        session["anon_id"] = str(uuid.uuid4())


@app.before_request
def ensure_session():
    if request.path.startswith("/static"):
        return None
    _ensure_session()
    return None


def _is_admin() -> bool:
    return bool(session.get("is_admin"))


def _owner_id() -> str | None:
    return None if _is_admin() else session.get("anon_id")
