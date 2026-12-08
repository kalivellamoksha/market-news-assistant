import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services.event_extractor import (
    classify_event,
    extract_status,
    extract_value,
)

from app.services.sentiment_analyzer import (
    classify_sentiment,
)


OUTPUT_DIR = Path(__file__).resolve().parent


ARTICLE_CASES = [
    {
        "id": "eval001",
        "body": "Aster Motors announced a recall of 8000 scooters after battery failures. Shares fell sharply.",
        "event_type": "recall",
        "status": "confirmed",
        "value": 8000,
        "sentiment": "negative",
    },
    {
        "id": "eval002",
        "body": "BluePeak Energy secured a new order worth Rs 250 crore, boosting revenue prospects.",
        "event_type": "order_win",
        "status": "confirmed",
        "value": 250,
        "sentiment": "positive",
    },
    {
        "id": "eval003",
        "body": "Nova Technologies announced layoffs affecting 350 employees amid declining demand.",
        "event_type": "layoffs",
        "status": "confirmed",
        "value": 350,
        "sentiment": "negative",
    },
    {
        "id": "eval004",
        "body": "Reports suggest that Orion Systems may acquire a smaller technology company. The acquisition remains unconfirmed.",
        "event_type": "acquisition",
        "status": "rumour",
        "value": None,
        "sentiment": "neutral",
    },
    {
        "id": "eval005",
        "body": "Orion Systems denied reports of a planned acquisition and stated that no agreement exists.",
        "event_type": "acquisition",
        "status": "denied",
        "value": None,
        "sentiment": "neutral",
    },
    {
        "id": "eval006",
        "body": "Silverline Foods reported quarterly profit of Rs 180 crore, exceeding expectations.",
        "event_type": "results",
        "status": "confirmed",
        "value": 180,
        "sentiment": "positive",
    },
    {
        "id": "eval007",
        "body": "A fire broke out at the Crystal Manufacturing factory, disrupting production.",
        "event_type": "fire",
        "status": "confirmed",
        "value": None,
        "sentiment": "negative",
    },
    {
        "id": "eval008",
        "body": "The regulator launched an investigation into Summit Finance over compliance violations.",
        "event_type": "regulatory",
        "status": "confirmed",
        "value": None,
        "sentiment": "negative",
    },
    {
        "id": "eval009",
        "body": "Evergreen Industries reported strong revenue growth but warned of declining profit margins.",
        "event_type": "results",
        "status": "confirmed",
        "value": None,
        "sentiment": "mixed",
    },
    {
        "id": "eval010",
        "body": "Correction: Aster Motors confirmed that its scooter recall covers 14000 units, not 8000 units.",
        "event_type": "recall",
        "status": "confirmed",
        "value": 14000,
        "sentiment": "negative",
    },
    {
        "id": "eval011",
        "body": "Silverline Foods ka profit gira aur company ko nuksaan hua.",
        "event_type": "results",
        "status": "confirmed",
        "value": None,
        "sentiment": "negative",
    },
    {
        "id": "eval012",
        "body": "Oceanic Services announced that its annual shareholder meeting will take place next month.",
        "event_type": "other",
        "status": "confirmed",
        "value": None,
        "sentiment": "neutral",
    },
]


def evaluate_articles():

    results = []

    print("\nMARKET NEWS ASSISTANT")
    print("ARTICLE EVALUATION")
    print("=" * 65)

    for case in ARTICLE_CASES:

        start = time.perf_counter()

        expected = {
            "event_type": case["event_type"],
            "status": case["status"],
            "value": case["value"],
            "sentiment": case["sentiment"],
        }

        try:

            body = case["body"]

            event_type = classify_event(body)

            actual = {
                "event_type": event_type,
                "status": extract_status(body),
                "value": extract_value(body, event_type),
                "sentiment": classify_sentiment(body),
            }

            checks = {
                field: actual[field] == expected[field]
                for field in expected
            }

            passed = all(checks.values())

            result = {
                "id": case["id"],
                "body": body,
                "expected": expected,
                "actual": actual,
                "checks": checks,
                "passed": passed,
            }

        except Exception as exc:

            result = {
                "id": case["id"],
                "body": case["body"],
                "expected": expected,
                "passed": False,
                "error": str(exc),
            }

        result["latency_ms"] = round(
            (time.perf_counter() - start) * 1000,
            3,
        )

        results.append(result)

        status = "PASS" if result["passed"] else "FAIL"

        print(f"\n[{status}] {case['id']}")
        print("Article:", case["body"])

        if not result["passed"]:
            print("Expected:", expected)
            print("Actual:", result.get("actual"))
            print("Checks:", result.get("checks"))

            if "error" in result:
                print("Error:", result["error"])

    total = len(results)
    passed = sum(r["passed"] for r in results)
    failed = total - passed

    field_accuracy = {}

    for field in (
        "event_type",
        "status",
        "value",
        "sentiment",
    ):

        correct = sum(
            r.get("checks", {}).get(field, False)
            for r in results
        )

        field_accuracy[field] = {
            "correct": correct,
            "total": total,
            "accuracy_percent": round(
                correct / total * 100,
                2,
            ),
        }

    summary = {
        "total_cases": total,
        "passed": passed,
        "failed": failed,
        "accuracy_percent": round(
            passed / total * 100,
            2,
        ),
        "average_latency_ms": round(
            sum(r["latency_ms"] for r in results) / total,
            3,
        ),
        "field_accuracy": field_accuracy,
        "failed_cases": [
            r["id"]
            for r in results
            if not r["passed"]
        ],
        "results": results,
    }

    output_file = OUTPUT_DIR / "article_evaluation_results.json"

    output_file.write_text(
        json.dumps(
            summary,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print("\n" + "=" * 65)
    print("ARTICLE EVALUATION SUMMARY")
    print("=" * 65)

    print("Total cases:", total)
    print("Passed:", passed)
    print("Failed:", failed)
    print("Accuracy:", summary["accuracy_percent"], "%")
    print("Average latency:", summary["average_latency_ms"], "ms")

    print("\nFIELD-LEVEL ACCURACY")

    for field, metrics in field_accuracy.items():
        print(
            field,
            ":",
            metrics["accuracy_percent"],
            "%",
        )

    print("\nResults saved to:", output_file)


if __name__ == "__main__":
    evaluate_articles()