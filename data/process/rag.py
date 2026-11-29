from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

load_dotenv(".env.local")

COLLECTION_NAME = "nexova_knowledge"
CORPUS_DIR = Path("docs/company-knowledge-base")
SOURCE_FILES = {
    "nexova-service-lines.en.md": "service-lines",
    "nexova-pricing-model.en.md": "pricing-model",
    "nexova-hiring-process-sla.en.md": "hiring-process-sla",
    "nexova-objection-handling.en.md": "objection-handling",
}


def normalize_text(text: str) -> str:
    return "\n".join(line.strip() for line in text.strip().splitlines()).strip()


def chunk_document(path: Path, source_document: str) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    chunks: list[dict] = []

    if source_document == "service-lines":
        sections = {
            "Executive and mid-management headhunting": "Executive and mid-management headhunting: search and selection of managerial and director-level profiles. Includes direct search, competency-based evaluation, and reference verification. Average delivery time: 6 to 8 weeks from briefing to final shortlist.",
            "Customer support team outsourcing": "Customer support team outsourcing: Nexova hires, trains, and manages support agents who work exclusively for the client, under the client's brand. Includes quality supervision and monthly SLA reporting. Minimum contractable team size: 5 agents.",
            "Corporate training": "Corporate training in soft skills and leadership: 4, 8, or 12-week programs, delivered in-person, virtually, or hybrid. Includes an initial diagnostic, live sessions, and a completion certificate.",
            "Contracting independence": "Each service line is contracted independently; a client can hire one, two, or all three.",
        }
    elif source_document == "pricing-model":
        sections = {
            "Executive headhunting": "Executive headhunting: Standard fee: 22% of the hired role's gross annual salary. Billed in three installments: 30% when the search begins, 30% when the final shortlist is presented, 40% upon hire. Free replacement guarantee if the candidate leaves the role within 6 months for causes attributable to the selection process.",
            "Customer support outsourcing": "Customer support outsourcing: Monthly fee per agent: between 1,800 and 2,400 USD, depending on required specialization level and support language. Minimum contract: 6 months. Early cancellation carries a penalty equivalent to one month's fee. The client does not pay recruitment or agent turnover costs; those are included in the monthly fee.",
            "Corporate training": "Corporate training: 4-week program: starting at 3,500 USD for groups of up to 15 people. 8-week program: starting at 6,200 USD for groups of up to 15 people. 12-week program: starting at 8,900 USD for groups of up to 15 people. Groups larger than 15 people require a custom quote; there is no published fixed rate for large groups.",
        }
    elif source_document == "hiring-process-sla":
        sections = {
            "Executive profile": "Executive profile (C-level, VP): 8 weeks average, shortlist of 3 candidates. These times are averages based on previous successful searches, not a strict contractual guarantee, unless the contract explicitly specifies otherwise.",
            "Managerial profile": "Managerial profile (director, manager): 6 weeks average, shortlist of 3 to 4 candidates. These times are averages based on previous successful searches, not a strict contractual guarantee, unless the contract explicitly specifies otherwise.",
            "Specialized technical profile": "Specialized technical profile: 5 weeks average, shortlist of 3 candidates. These times are averages based on previous successful searches, not a strict contractual guarantee, unless the contract explicitly specifies otherwise.",
            "Executive escalation": "If, 4 weeks into an executive search, no qualified candidate has been presented, the assigned consultant must escalate the case to Javier Almeida (Operations Manager) and proactively notify the client with an action plan.",
            "Restrictive geography": "Nexova does not guarantee delivery times for searches with highly restrictive geographic requirements, for example, a single candidate available in one specific city.",
        }
    else:
        sections = {
            "22% fee objection": 'Objection: "22% seems expensive compared to other firms." Suggested response: explain that the fee includes the 6-month replacement guarantee and reference verification process, which reduces the risk of a bad hire. A discount below 22% must never be offered without Marcos Ibáñez\'s approval.',
            "Payment timing objection": 'Objection: "Can I pay everything at the end, once the candidate starts working?" Response: the three-installment payment schedule (30/30/40) is standard and non-negotiable for new clients. Only clients with more than 2 years of commercial relationship can request an alternative schedule, and it must be approved by Finance.',
            "Unsatisfactory shortlist": 'Objection: "What happens if I am not satisfied with the shortlist presented?" Response: Nexova offers one additional round of search at no cost if none of the candidates in the initial shortlist is acceptable, provided the client has given specific feedback on why candidates did not fit.',
            "Competitor-client objection": 'Objection: "Do you work with companies in my same sector that are direct competitors?" Response: Nexova does not take on searches for two companies in direct conflict of interest in the same selection process simultaneously, but may have worked with competitors in the past. This must be communicated with transparency, never concealed.',
        }

    for chunk_index, (section, body) in enumerate(sections.items()):
        chunks.append({
            "company": "nexova",
            "source_document": source_document,
            "section": section,
            "language": "en",
            "chunk_index": chunk_index,
            "text": normalize_text(body),
        })

    if not chunks:
        raise ValueError(f"No semantic chunks generated for {text[:80]!r}")
    return chunks


def embed(text: str) -> list[float]:
    if not text or not text.strip():
        raise ValueError("Embedding text must not be empty")

    import os

    model = os.getenv("EMBEDDING_MODEL")
    api_key = os.getenv("EMBEDDING_API_KEY")
    base_url = os.getenv("EMBEDDING_BASE_URL")
    if not all((model, api_key, base_url)):
        raise RuntimeError("EMBEDDING_MODEL, EMBEDDING_API_KEY, and EMBEDDING_BASE_URL must be configured")

    client = OpenAI(api_key=api_key, base_url=base_url)
    response = client.embeddings.create(model=model, input=normalize_text(text))
    vector = response.data[0].embedding
    if not isinstance(vector, list) or not vector or not all(isinstance(value, (int, float)) for value in vector):
        raise RuntimeError("Embedding provider returned an invalid vector")
    return [float(value) for value in vector]


def get_qdrant_client() -> QdrantClient:
    import os

    url = os.getenv("QDRANT_URL", "http://localhost:6333")
    api_key = os.getenv("QDRANT_API_KEY")
    return QdrantClient(url=url, api_key=api_key)


def deterministic_point_id(chunk: dict) -> str:
    identity = f"{chunk['source_document']}:{chunk['chunk_index']}:{chunk['section']}:{chunk['text']}"
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    return str(uuid.UUID(digest[:32]))


def setup() -> dict:
    chunks: list[dict] = []
    for filename, source_document in SOURCE_FILES.items():
        path = CORPUS_DIR / filename
        if not path.is_file():
            raise FileNotFoundError(f"Missing knowledge source: {path}")
        chunks.extend(chunk_document(path, source_document))

    if len(chunks) < 12:
        raise RuntimeError("The Nexova corpus must produce at least 12 chunks")

    vectors = [embed(chunk["text"]) for chunk in chunks]
    dimension = len(vectors[0])
    if any(len(vector) != dimension for vector in vectors):
        raise RuntimeError("Embedding dimensions are inconsistent across chunks")

    client = get_qdrant_client()
    client.delete_collection(collection_name=COLLECTION_NAME)
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=dimension, distance=Distance.COSINE),
    )

    points = [
        PointStruct(id=deterministic_point_id(chunk), vector=vector, payload=chunk)
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    client.upsert(collection_name=COLLECTION_NAME, points=points)

    collection = client.get_collection(COLLECTION_NAME)
    point_count = getattr(collection, "points_count", len(points))
    return {"collection": COLLECTION_NAME, "chunks": len(chunks), "dimension": dimension, "points": point_count}
