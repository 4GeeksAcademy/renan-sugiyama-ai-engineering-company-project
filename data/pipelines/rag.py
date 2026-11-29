from __future__ import annotations

import os

from dotenv import load_dotenv
from openai import OpenAI

from data.process.rag import COLLECTION_NAME, embed, get_qdrant_client

load_dotenv(".env.local")

DEFAULT_MIN_SCORE = 0.45
DEFAULT_K = 5


def retrieve(query: str, *, k: int = 5, min_score: float) -> list[dict]:
    if not query or not query.strip():
        raise ValueError("Query must not be empty")
    if k < 1:
        raise ValueError("k must be at least 1")
    if not 0 <= min_score <= 1:
        raise ValueError("min_score must be between 0 and 1")

    vector = embed(query)
    client = get_qdrant_client()
    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        limit=k,
        with_payload=True,
    )

    payloads: list[dict] = []
    for hit in response.points:
        score = getattr(hit, "score", None)
        if score is not None and score >= min_score:
            payload = getattr(hit, "payload", None)
            if isinstance(payload, dict):
                payloads.append(payload)
    return payloads


def generate_answer(question: str, context: list[dict]) -> str:
    model = os.getenv("GENERATION_MODEL")
    api_key = os.getenv("GENERATION_API_KEY")
    base_url = os.getenv("GENERATION_BASE_URL")
    if not all((model, api_key, base_url)):
        raise RuntimeError("GENERATION_MODEL, GENERATION_API_KEY, and GENERATION_BASE_URL must be configured")

    if not context:
        context_block = "No relevant retrieved context is available."
    else:
        context_block = "\n\n".join(
            f"Source: {item.get('source_document', 'unknown')} | Section: {item.get('section', 'unknown')}\n"
            f"{item.get('text', '')}"
            for item in context
        )

    system_prompt = (
        "You are a confident Nexova salesperson answering an SDR or account manager. "
        "Answer in clear, prospect-facing language and be closing-oriented without exaggeration. "
        "Use only the retrieved context. Do not invent percentages, USD prices, delivery guarantees, "
        "discount authority, or competitor policy. Delivery times are averages rather than guarantees, "
        "except the 6-month replacement guarantee in the known policy is contractual. "
        "A discount below the 22% headhunting fee requires Marcos Ibáñez's approval and must not be offered. "
        "An alternative payment schedule requires Finance approval and applies only to clients with more than "
        "2 years of commercial relationship. Competitor-client transparency must be maintained; never conceal it. "
        "If the context is insufficient, state explicitly that Nexova's knowledge base does not contain enough relevant information "
        "and do not provide an invented company fact."
    )
    user_prompt = f"Question: {question}\n\nRetrieved context:\n{context_block}"

    client = OpenAI(api_key=api_key, base_url=base_url)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )
    answer = response.choices[0].message.content
    if not answer or not answer.strip():
        raise RuntimeError("Generation model returned an empty answer")
    return answer.strip()


def query(question: str) -> str:
    context = retrieve(question, k=DEFAULT_K, min_score=DEFAULT_MIN_SCORE)
    return generate_answer(question, context)
