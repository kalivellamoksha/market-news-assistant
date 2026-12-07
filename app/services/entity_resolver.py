
import json
import re
import unicodedata

from rapidfuzz import fuzz

from app.database import get_db


def normalize(text: str) -> str:
    """Normalize text for consistent matching."""

    text = unicodedata.normalize("NFKC", text)
    text = text.casefold()
    text = re.sub(r"[^\w\s]", " ", text)

    return " ".join(text.split())


def load_companies():
    """Load companies dynamically from the database."""

    with get_db() as db:
        rows = db.execute(
            "SELECT ticker, name, aliases FROM companies"
        ).fetchall()

    return [
        {
            "ticker": row["ticker"],
            "name": row["name"],
            "aliases": json.loads(row["aliases"]),
        }
        for row in rows
    ]


def contains_phrase(text: str, phrase: str) -> bool:

    if not phrase:
        return False

    return bool(
        re.search(
            r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
            text,
        )
    )


def resolve_companies(
    text: str,
    allow_fuzzy: bool = True,
) -> list[str]:
    """Resolve company names, tickers and aliases."""

    query = normalize(text)
    companies = load_companies()

    exact_matches = set()
    alias_matches = set()

    # Prefer full company names and ticker symbols.
    for company in companies:

        ticker = normalize(company["ticker"])
        name = normalize(company["name"])

        if (
            contains_phrase(query, ticker)
            or contains_phrase(query, name)
        ):
            exact_matches.add(company["ticker"])

    # Remove explicit names before checking aliases.
    remaining = query

    for company in companies:
        if company["ticker"] in exact_matches:
            for value in (
                company["name"],
                company["ticker"],
            ):
                phrase = normalize(value)

                if phrase:
                    remaining = re.sub(
                        r"(?<!\w)"
                        + re.escape(phrase)
                        + r"(?!\w)",
                        " ",
                        remaining,
                    )

    for company in companies:

        for alias in company["aliases"]:

            if contains_phrase(
                remaining, normalize(alias)
            ):
                alias_matches.add(company["ticker"])

    matches = exact_matches | alias_matches

    if matches:
        return sorted(matches)

    if not allow_fuzzy:
        return []

    # Fuzzy matching for spelling mistakes.
    scores = {}

    words = query.split()

    for company in companies:

        candidates = [
            company["name"],
            *company["aliases"],
        ]

        best_score = 0

        for candidate in candidates:

            candidate = normalize(candidate)

            if len(candidate) < 5:
                continue

            size = len(candidate.split())

            for i in range(len(words) - size + 1):

                phrase = " ".join(
                    words[i:i + size]
                )

                score = fuzz.ratio(
                    phrase, candidate
                )

                best_score = max(
                    best_score, score
                )

        scores[company["ticker"]] = best_score

    if not scores:
        return []

    highest = max(scores.values())

    if highest < 85:
        return []

    return sorted(
        ticker
        for ticker, score in scores.items()
        if score >= 85 and highest - score <= 3
    )
