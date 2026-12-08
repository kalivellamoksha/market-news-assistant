
import re

from app.services.article_mapper import get_company_articles
from app.services.entity_resolver import load_companies, normalize
from app.services.event_extractor import company_specific_text


# --------------------------------------------------
# Positive financial sentiment indicators
# --------------------------------------------------

POSITIVE_PATTERNS = [
    r"\brecord (?:net )?profit\b",
    r"\brecord (?:high|sales|quarter)\b",
    r"\bstrong (?:rural )?demand\b",
    r"\bstrong boost\b",
    r"\b(?:won|wins|secured|awarded)\b",
    r"\bregulatory approval\b",
    r"\b(?:rose|increased|grew|surged)\b",
    r"\bhealthy\b",
    r"\b(?:growth|expansion|improved)\b",
    r"\b(?:profit|sales|revenue) (?:up|rise|growth)\b",

    # Earnings and financial performance
    r"\b(?:exceeding|exceeded|exceeds) expectations\b",
    r"\b(?:beat|beats|beating) expectations\b",
    r"\b(?:above|ahead of) expectations\b",
    r"\b(?:better|stronger) than expected\b",
    r"\b(?:improving|improved|higher) (?:profit )?margins\b",
    r"\bmargin expansion\b",
    r"\b(?:returned|returns) to profitability\b",
    r"\b(?:recovery|recovered|recovering)\b",
    r"\b(?:boosting|boosted) revenue\b",
    r"\b(?:strong|robust) financial performance\b",

    # Hinglish financial expressions
    r"\b(?:munafa|munafe) (?:badha|badhe)\b",
    r"\b(?:profit|revenue|sales) (?:badha|badhi|badhe)\b",
    r"\b(?:fayda|faayda) hua\b",
]


# --------------------------------------------------
# Negative financial sentiment indicators
# --------------------------------------------------

NEGATIVE_PATTERNS = [
    r"\b(?:recall|recalls|recalled)\b",
    r"\boverheating\b",
    r"\b(?:fell|declined|dropped|slumped)\b",
    r"\b(?:probe|investigation|lawsuit)\b",
    r"\bmisleading\b",
    r"\b(?:layoffs?|lay off|laid off)\b",
    r"\b(?:fire|blaze)\b",
    r"\bproduction has stopped\b",
    r"\blost (?:a |an )?(?:major )?.{0,40}\bclient\b",
    r"\ba blow to\b",
    r"\bhigher input costs\b",
    r"\b(?:weak|weakening|sluggish) demand\b",
    r"\b(?:penalty|bankruptcy|fraud)\b",
    r"\b(?:gir gaya|gira|kamzor)\b",
    r"\b(?:profit|sales|revenue) (?:down|fall|decline)\b",

    # Earnings deterioration and financial pressure
    r"\b(?:declining|falling|shrinking|lower) (?:profit )?margins\b",
    r"\bmargin (?:pressure|compression|decline)\b",
    r"\b(?:missed|misses|missing) expectations\b",
    r"\bbelow expectations\b",
    r"\b(?:worse|weaker) than expected\b",
    r"\b(?:declining|falling|shrinking) (?:profit|revenue|sales|demand)\b",
    r"\b(?:net|financial|operating|quarterly) losses?\b",
    r"\b(?:reported|posted|recorded) (?:a )?(?:net )?loss\b",
    r"\b(?:production|operations) (?:disruption|halt)\b",
    r"\b(?:disrupted|disrupting) production\b",
    r"\b(?:compliance|regulatory) violations?\b",
    r"\b(?:battery|equipment|product) failures?\b",
    r"\b(?:cut|lowered|reduced) (?:its )?(?:forecast|guidance)\b",

    # Hinglish financial expressions
    r"\b(?:nuksan|nuksaan) hua\b",
    r"\b(?:ghata|ghate)\b",
    r"\b(?:profit|revenue|sales) (?:ghata|gira|gir gaya)\b",
]


# --------------------------------------------------
# Sentiment indicator matching
# --------------------------------------------------

def count_matches(text: str, patterns: list) -> int:
    """Count matching sentiment indicators."""

    return sum(
        1
        for pattern in patterns
        if re.search(pattern, text, re.IGNORECASE)
    )


# --------------------------------------------------
# Sentiment classification
# --------------------------------------------------

def classify_sentiment(text: str) -> str:
    """Determine sentiment from company-specific evidence."""

    text = normalize(text)

    # Acquisition denials are not automatically negative.
    if re.search(
        r"\b(?:denied|denies|baseless)\b",
        text,
    ) and re.search(
        r"\b(?:acquire|acquisition|takeover|merger)\b",
        text,
    ):
        return "neutral"

    positive = count_matches(
        text,
        POSITIVE_PATTERNS,
    )

    negative = count_matches(
        text,
        NEGATIVE_PATTERNS,
    )

    # Preserve conflicting financial signals.
    if positive and negative:
        return "mixed"

    if positive:
        return "positive"

    if negative:
        return "negative"

    return "neutral"


# --------------------------------------------------
# Exact evidence extraction
# --------------------------------------------------

def extract_evidence(
    body: str,
    relevant_text: str,
    sentiment: str,
) -> str:
    """Return an exact supporting substring from the body."""

    if relevant_text and relevant_text in body:
        return relevant_text.strip()

    sentences = re.split(
        r"(?<=[.!?])\s+",
        body,
    )

    candidates = [
        sentence.strip()
        for sentence in sentences
        if sentence.strip()
        and sentence.strip() in body
    ]

    if not candidates:
        return body.strip()

    if sentiment == "positive":
        patterns = POSITIVE_PATTERNS

    elif sentiment == "negative":
        patterns = NEGATIVE_PATTERNS

    else:
        patterns = (
            POSITIVE_PATTERNS
            + NEGATIVE_PATTERNS
        )

    return max(
        candidates,
        key=lambda sentence: count_matches(
            normalize(sentence),
            patterns,
        ),
    )


# --------------------------------------------------
# Company-specific article analysis
# --------------------------------------------------

def analyze_article(
    article: dict,
    ticker: str,
    companies: list,
) -> dict:
    """Analyze one article for one specific company."""

    relevant_text = company_specific_text(
        article,
        ticker,
        companies,
    )

    sentiment = classify_sentiment(
        relevant_text
    )

    quote = extract_evidence(
        article["body"],
        relevant_text,
        sentiment,
    )

    return {
        "article_id": article["id"],
        "sentiment": sentiment,
        "quote": quote,
    }


# --------------------------------------------------
# Sentiment API response
# --------------------------------------------------

def build_sentiment(ticker: str) -> dict:
    """Build the sentiment response required by the API."""

    ticker = ticker.upper()

    companies = load_companies()

    articles = get_company_articles(
        ticker
    )

    results = [
        analyze_article(
            article,
            ticker,
            companies,
        )
        for article in articles
    ]

    return {
        "ticker": ticker,
        "articles": results,
    }
