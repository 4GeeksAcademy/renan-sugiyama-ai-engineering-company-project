from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from data.pipelines.rag import query


class KnowledgeQueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class KnowledgeQueryResponse(BaseModel):
    answer: str


app = FastAPI(title="Nexova Knowledge API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "http://localhost:3002", "http://127.0.0.1:3002"],
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/knowledge/query", response_model=KnowledgeQueryResponse)
def knowledge_query(request: KnowledgeQueryRequest) -> KnowledgeQueryResponse:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question must not be blank")
    try:
        answer = query(question)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Knowledge service unavailable") from exc
    return KnowledgeQueryResponse(answer=answer)
