from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.pipelines.rag import DEFAULT_K, DEFAULT_MIN_SCORE, retrieve


def main() -> int:
    path = Path("data/eval/test-queries.json")
    test_queries = json.loads(path.read_text(encoding="utf-8"))
    found = 0

    for item in test_queries:
        results = retrieve(item["question"], k=3, min_score=DEFAULT_MIN_SCORE)
        hit = any(
            result.get("source_document") == item["source_document"]
            and result.get("section") == item["section"]
            for result in results[:3]
        )
        found += int(hit)

    recall = found / len(test_queries) if test_queries else 0.0
    print(json.dumps({
        "questions": len(test_queries),
        "correct_in_top_3": found,
        "recall_at_3": round(recall, 4),
        "threshold": DEFAULT_MIN_SCORE,
        "k": 3,
        "default_k": DEFAULT_K,
    }, indent=2))
    return 0 if recall >= 0.80 else 1


if __name__ == "__main__":
    raise SystemExit(main())
