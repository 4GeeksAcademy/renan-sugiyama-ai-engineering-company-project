from types import SimpleNamespace
from unittest.mock import patch

from data.pipelines import rag


def test_retrieve_excludes_scores_below_threshold():
    points = [
        SimpleNamespace(score=0.91, payload={"source_document": "pricing-model", "text": "22% fee"}),
        SimpleNamespace(score=0.44, payload={"source_document": "pricing-model", "text": "filtered"}),
    ]
    response = SimpleNamespace(points=points)
    client = SimpleNamespace(query_points=lambda **kwargs: response)

    with patch.object(rag, "embed", return_value=[0.1, 0.2]), patch.object(rag, "get_qdrant_client", return_value=client):
        result = rag.retrieve("What is the headhunting fee?", k=5, min_score=0.45)

    assert result == [{"source_document": "pricing-model", "text": "22% fee"}]


def test_retrieve_can_return_fewer_than_k():
    points = [
        SimpleNamespace(score=0.88, payload={"source_document": "service-lines", "text": "Training"}),
    ]
    response = SimpleNamespace(points=points)
    client = SimpleNamespace(query_points=lambda **kwargs: response)

    with patch.object(rag, "embed", return_value=[0.1]), patch.object(rag, "get_qdrant_client", return_value=client):
        result = rag.retrieve("How much is training?", k=5, min_score=0.45)

    assert len(result) == 1


def test_retrieve_returns_payloads_not_sdk_objects():
    points = [SimpleNamespace(score=0.8, payload={"source_document": "hiring-process-sla", "text": "8 weeks"})]
    client = SimpleNamespace(query_points=lambda **kwargs: SimpleNamespace(points=points))

    with patch.object(rag, "embed", return_value=[0.1]), patch.object(rag, "get_qdrant_client", return_value=client):
        result = rag.retrieve("How long is executive search?", k=5, min_score=0.45)

    assert isinstance(result[0], dict)
    assert "score" not in result[0]


def test_query_returns_generation_output_not_raw_chunks():
    chunk = {"source_document": "pricing-model", "section": "Corporate training", "text": "8-week program starts at 6,200 USD"}

    with patch.object(rag, "retrieve", return_value=[chunk]), patch.object(rag, "generate_answer", return_value="The 8-week program starts at 6,200 USD.") as generate:
        answer = rag.query("How much is the 8-week training program?")

    assert answer == "The 8-week program starts at 6,200 USD."
    assert answer != chunk["text"]
    generate.assert_called_once_with("How much is the 8-week training program?", [chunk])


def test_query_passes_empty_context_to_generation():
    with patch.object(rag, "retrieve", return_value=[]), patch.object(rag, "generate_answer", return_value="The knowledge base does not contain enough relevant information.") as generate:
        answer = rag.query("What is Nexova's policy for imaginary discounts?")

    assert "knowledge base" in answer
    generate.assert_called_once_with("What is Nexova's policy for imaginary discounts?", [])
