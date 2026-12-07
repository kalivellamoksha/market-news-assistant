
import re
from datetime import datetime

from rapidfuzz import fuzz

from app.services.article_mapper import get_company_articles
from app.services.entity_resolver import (
    load_companies,
    normalize,
    contains_phrase,
)


EVENT_PATTERNS = {
    "recall": (
        r"\b(?:recall|recalls|recalled|recalling)\b"
    ),
    "acquisition": (
        r"\b(?:acquisition|acquire|acquired|"
        r"takeover|buyout|merger|may buy)\b"
    ),
    "layoffs": (
        r"\b(?:layoffs?|lay off|laid off|"
        r"job cuts|workforce reduction)\b"
    ),
    "fire": (
        r"\b(?:fire|blaze|caught fire)\b"
    ),
    "regulatory": (
        r"\b(?:regulatory|regulator|probe|"
        r"investigation|lawsuit|approval|"
        r"penalty|fine|litigation)\b"
    ),
    "order_win": (
        r"\b(?:order|orders|supply deal|"
        r"contract|deal value)\b"
    ),
    "results": (
        r"\b(?:profit|revenue|quarterly|"
        r"quarter|earnings|financial results|"
        r"sales)\b"
    ),
}


def classify_event(text: str) -> str:
    """Classify a business event."""

    text = normalize(text)

    for event_type, pattern in EVENT_PATTERNS.items():
        if re.search(pattern, text):
            return event_type

    return "other"


def extract_status(text: str) -> str:
    """Determine whether an event is confirmed or speculative."""

    text = normalize(text)

    if re.search(
        r"\b(?:denied|denies|baseless|"
        r"false report|dismissed rumours)\b",
        text,
    ):
        return "denied"

    if re.search(
        r"\b(?:may buy|may acquire|in talks|"
        r"rumour|rumor|reportedly|"
        r"people familiar|considering)\b",
        text,
    ):
        return "rumour"

    return "confirmed"


def parse_number(value: str):
    """Convert formatted numbers into numeric values."""

    number = float(value.replace(",", ""))

    if number.is_integer():
        return int(number)

    return number


def extract_value(text: str, event_type: str):
    """Extract the main event-specific numerical figure."""

    number = r"(\d[\d,]*(?:\.\d+)?)"

    patterns = {
        "recall": [
            number + r"\s*(?:units|scooters|vehicles|cars|products)\b",
        ],
        "layoffs": [
            number + r"\s*(?:employees|workers|people|jobs)\b",
        ],
        "results": [
            r"(?:net profit|profit|revenue)\s+(?:of\s+)?" +
            number + r"\s*crore",
            number + r"\s*crore",
            r"revenue\s*\(\s*crore\s*\)\s*"
            r"Q[1-4]\s*" + number,
        ],
        "order_win": [
            number + r"\s*crore",
        ],
        "acquisition": [
            number + r"\s*crore",
        ],
        "regulatory": [
            number + r"\s*crore",
        ],
    }

    for pattern in patterns.get(event_type, []):
        match = re.search(
            pattern,
            text,
            re.IGNORECASE,
        )

        if match:
            return parse_number(match.group(1))

    return None


def company_specific_text(
    article: dict,
    ticker: str,
    companies: list,
) -> str:
    """Extract relevant text from multi-company articles."""

    body = article["body"]

    company = next(
        (
            c for c in companies
            if c["ticker"] == ticker
        ),
        None,
    )

    if company is None:
        return body

    sentences = re.split(
        r"(?<=[.!?])\s+|;\s+",
        body,
    )

    relevant = []
    current_tickers = set()

    for sentence in sentences:

        normalized = normalize(sentence)
        mentioned = set()

        for item in companies:

            for name in (
                item["name"],
                item["ticker"],
            ):
                if contains_phrase(
                    normalized,
                    normalize(name),
                ):
                    mentioned.add(item["ticker"])

        if mentioned:
            current_tickers = mentioned

        if ticker in current_tickers:
            relevant.append(sentence)

    return " ".join(relevant) if relevant else body


def is_correction(text: str) -> bool:
    """Detect updated or corrected event information."""

    return bool(
        re.search(
            r"\b(?:correction|corrected|revised|"
            r"updated|as reported earlier|"
            r"after added scope)\b",
            text,
            re.IGNORECASE,
        )
    )


def extract_event(
    article: dict,
    ticker: str,
    companies: list,
) -> dict:
    """Convert a news article into a structured event."""

    text = company_specific_text(
        article,
        ticker,
        companies,
    )

    event_type = classify_event(text)

    return {
        "event_type": event_type,
        "status": extract_status(text),
        "value": extract_value(text, event_type),
        "date": datetime.fromisoformat(
            article["published_at"].replace("Z", "+00:00")
        ).date().isoformat(),
        "article_ids": [article["id"]],
        "_text": text,
        "_correction": is_correction(
            article["headline"] + " " + text
        ),
    }


def canonical_text(text: str) -> str:
    """Normalize syndicated article text."""

    text = re.sub(
        r"\bsyndicated\b",
        "",
        text,
        flags=re.IGNORECASE,
    )

    return normalize(text)


def same_event(existing: dict, incoming: dict) -> bool:
    """Determine whether two reports describe one event."""

    if existing["event_type"] != incoming["event_type"]:
        return False

    first = canonical_text(existing["_text"])
    second = canonical_text(incoming["_text"])

    if first == second:
        return True

    similarity = fuzz.token_set_ratio(first, second)

    if similarity >= 90:
        return True

    days = abs(
        (
            datetime.fromisoformat(incoming["date"])
            - datetime.fromisoformat(existing["date"])
        ).days
    )

    if days > 14:
        return False

    if incoming["_correction"] and similarity >= 30:
        return True

    if (
        existing["status"] == "rumour"
        and incoming["status"] in {"denied", "confirmed"}
        and similarity >= 45
    ):
        return True

    return similarity >= 78


def merge_event(existing: dict, incoming: dict):
    """Merge reports while preserving evidence."""

    existing["article_ids"] = sorted(
        set(
            existing["article_ids"]
            + incoming["article_ids"]
        )
    )

    if incoming["value"] is not None:

        if (
            incoming["_correction"]
            or existing["value"] is None
        ):
            existing["value"] = incoming["value"]

    if incoming["status"] == "denied":
        existing["status"] = "denied"

    elif (
        incoming["status"] == "confirmed"
        and existing["status"] == "rumour"
    ):
        existing["status"] = "confirmed"

    existing["date"] = min(
        existing["date"],
        incoming["date"],
    )


def build_timeline(ticker: str) -> dict:
    """Build a deduplicated company event timeline."""

    ticker = ticker.upper()

    companies = load_companies()
    articles = get_company_articles(ticker)

    events = []

    for article in articles:

        incoming = extract_event(
            article,
            ticker,
            companies,
        )

        candidates = [
            existing
            for existing in events
            if same_event(existing, incoming)
        ]

        if candidates:

            best = max(
                candidates,
                key=lambda event: fuzz.token_set_ratio(
                    canonical_text(event["_text"]),
                    canonical_text(incoming["_text"]),
                ),
            )

            merge_event(best, incoming)

        else:
            events.append(incoming)

    result = []

    for event in events:

        result.append({
            "event_type": event["event_type"],
            "status": event["status"],
            "value": event["value"],
            "date": event["date"],
            "article_ids": event["article_ids"],
        })

    result.sort(
        key=lambda event: (
            event["date"],
            event["event_type"],
        )
    )

    return {
        "ticker": ticker,
        "events": result,
    }
