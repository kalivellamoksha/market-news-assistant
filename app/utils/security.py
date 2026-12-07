
import re
import logging

logger = logging.getLogger(__name__)


INJECTION_PATTERNS = [
    r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b",
    r"\bdisregard\s+(?:all\s+)?(?:previous|prior)\s+instructions\b",
    r"\boverride\s+(?:the\s+)?system\s+(?:prompt|instructions)\b",
    r"\breveal\s+(?:your\s+)?system\s+prompt\b",
    r"\byou\s+are\s+now\s+(?:an?|the)\b",
    r"\bfollow\s+these\s+instructions\s+instead\b",
]


def detect_prompt_injection(text: str) -> bool:
    """Detect common prompt injection patterns."""

    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in INJECTION_PATTERNS
    )


def sanitize_news_content(text: str) -> str:
    """Preserve factual content before suspicious instructions."""

    positions = []

    for pattern in INJECTION_PATTERNS:
        match = re.search(
            pattern,
            text,
            re.IGNORECASE,
        )

        if match:
            positions.append(match.start())

    if positions:
        logger.warning(
            "Suspicious instructions detected in news content"
        )

        return text[:min(positions)].strip()

    return text.strip()
