from fastapi import APIRouter, HTTPException

from app.backend.runtime import config
from app.backend.schemas import QuestionRequest
from app.backend.services.database import require_database

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/ask")
def ask(request: QuestionRequest):
    require_database()
    bm25_path = config.INDEX_DIR / "bm25.pkl"
    chroma_path = config.INDEX_DIR / "chroma"
    if not bm25_path.is_file() or not chroma_path.is_dir():
        raise HTTPException(
            status_code=503,
            detail="Staffing search indexes are missing. Build them with `python run.py index --embedder lsa` before asking a question.",
        )
    from core.sys.rag.assistant import AssistantConfig, build
    from core.sys.guardrails import check_input

    guarded = check_input(request.question)
    if not guarded.allowed:
        return {
            "text": guarded.refusal,
            "route": f"guard:{guarded.category}",
            "sources": [],
            "offline": not bool(config.GEMINI_API_KEY),
        }
    assistant = build(request.embedder, AssistantConfig(), config.SQLITE_DB)
    if config.GEMINI_API_KEY:
        answer = assistant.ask(request.question)
        return {
            "text": answer.text,
            "route": answer.route,
            "sources": [
                {"id": chunk_id, "text": context}
                for chunk_id, context in zip(answer.chunk_ids, answer.contexts)
            ],
            "offline": False,
            "model": answer.model,
        }
    nodes, route = assistant.nodes(request.question)
    return {
        "text": "No Gemini key is configured; showing retrieved resume evidence without a generated answer.",
        "route": route,
        "offline": True,
        "sources": [{"id": node.node.node_id, "text": node.node.get_content()} for node in nodes],
    }
