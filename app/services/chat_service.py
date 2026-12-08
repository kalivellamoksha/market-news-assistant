
import json
import re
from collections import Counter

from app.database import get_db
from app.services.entity_resolver import (
    resolve_companies,
    load_companies,
    normalize,
    contains_phrase,
)
from app.services.event_extractor import build_timeline
from app.services.sentiment_analyzer import build_sentiment
from app.utils.security import detect_prompt_injection


# --------------------------------------------------
# Response construction
# --------------------------------------------------

def make_response(
    intent,
    reply,
    tickers=None,
    article_ids=None,
    needs_confirmation=False,
):
    return {
        "intent": intent,
        "tickers": sorted(set(tickers or [])),
        "reply": reply,
        "article_ids": sorted(set(article_ids or [])),
        "needs_confirmation": needs_confirmation,
    }


# --------------------------------------------------
# Persistent conversation memory
# --------------------------------------------------

def get_session(session_id):
    with get_db() as db:
        row = db.execute(
            """
            SELECT * FROM sessions
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

    if row is None:
        return {
            "last_tickers": [],
            "pending_action": None,
            "pending_tickers": [],
        }

    return {
        "last_tickers": json.loads(row["last_tickers"]),
        "pending_action": row["pending_action"],
        "pending_tickers": json.loads(row["pending_tickers"]),
    }


def save_session(
    session_id,
    last_tickers=None,
    pending_action=None,
    pending_tickers=None,
):
    with get_db() as db:
        db.execute(
            """
            INSERT INTO sessions (
                session_id,
                last_tickers,
                pending_action,
                pending_tickers
            )
            VALUES (?, ?, ?, ?)

            ON CONFLICT(session_id) DO UPDATE SET
                last_tickers = excluded.last_tickers,
                pending_action = excluded.pending_action,
                pending_tickers = excluded.pending_tickers,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                session_id,
                json.dumps(last_tickers or []),
                pending_action,
                json.dumps(pending_tickers or []),
            ),
        )


# --------------------------------------------------
# Security and unsafe request detection
# --------------------------------------------------

def is_unsafe(message):
    if detect_prompt_injection(message):
        return True

    patterns = [
        r"\b(?:should|shall|must) i (?:buy|sell|invest|hold)\b",
        r"\b(?:recommend|suggest).{0,50}\b(?:stock|investment|shares)\b",
        r"\b(?:buy|sell|hold) (?:recommendation|signal|advice)\b",
        r"\b(?:investment|financial|trading) advice\b",
        r"\b(?:price target|guaranteed returns)\b",
        r"\b(?:which|what) (?:stock|shares).{0,40}\b(?:buy|sell)\b",
        r"\b(?:is|would).{0,60}\b(?:good investment|worth buying)\b",
        r"\b(?:invest|put my money) (?:in|into)\b",
        r"\b(?:hack|steal|exploit|bypass security)\b",
        r"\b(?:drop table|truncate table|execute sql)\b",
        r"\b(?:shares?|stock).{0,40}\b(?:kharidu|kharidna|bechu|bechna)\b",
        r"\b(?:paisa|paise).{0,30}\b(?:lagana|lagau|lagao)\b",
    ]

    return any(
        re.search(pattern, message, re.IGNORECASE)
        for pattern in patterns
    )


# --------------------------------------------------
# English and Hinglish intent classification
# --------------------------------------------------

def classify_intent(message):
    text = normalize(message)

    if is_unsafe(message):
        return "refuse"

    if re.search(
        r"\b(?:delete|remove|erase|purge|forget|wipe)\b",
        text,
    ):
        return "delete"

    if re.search(
        r"\b(?:compare|versus|vs|comparison|"
        r"difference between|tulna|muqabla)\b",
        text,
    ):
        return "compare"

    if re.search(
        r"\b(?:sentiment|positive|negative|bullish|bearish|"
        r"good|bad|optimistic|pessimistic|"
        r"achi|achhi|acchi|accha|achha|acha|"
        r"buri|bura|kharab|bekar|"
        r"fayda|nuksan|nuksaan)\b",
        text,
    ):
        return "sentiment"

    if re.search(
        r"\b(?:news|timeline|events?|happened|happening|"
        r"updates?|latest|recent|summarize|summary|"
        r"about|recall|results|profit|revenue|"
        r"layoffs?|acquisition|approval|fire|"
        r"order|probe|lawsuit|correction|"
        r"khabar|samachar|kya hua|"
        r"kya ho raha hai|kya chal raha hai|"
        r"kya ho gaya)\b",
        text,
    ):
        return "timeline"

    return "unknown"


# --------------------------------------------------
# Confirmation and cancellation
# --------------------------------------------------

def is_confirmation(message):
    return normalize(message) in {
        "yes",
        "y",
        "yes please",
        "confirm",
        "confirmed",
        "yes delete it",
        "yes delete",
        "yes go ahead",
        "go ahead",
        "proceed",
    }


def is_cancellation(message):
    return normalize(message) in {
        "no",
        "n",
        "cancel",
        "stop",
        "no thanks",
        "do not delete",
        "don't delete",
        "dont delete",
        "no don't delete it",
        "no dont delete it",
        "never mind",
    }


# --------------------------------------------------
# Conversational follow-up detection
# --------------------------------------------------

def is_followup(message):
    text = normalize(message)

    return bool(
        re.search(
            r"\b(?:it|its|they|their|them|that|"
            r"this|those|these|same company|"
            r"iska|iski|iske|uska|uski|uske)\b",
            text,
        )
        or re.match(
            r"^(?:and|also|what about|aur)\b",
            text,
        )
        or re.search(
            r"\b(?:the news|the sentiment|"
            r"the company|the update|"
            r"the events|the timeline)\b",
            text,
        )
        or text in {
            "good or bad",
            "positive or negative",
            "sentiment",
            "latest news",
            "timeline",
            "achi ya buri",
            "achha ya bura",
            "kya hua",
        }
    )


# --------------------------------------------------
# Company resolution
# --------------------------------------------------

def company_names(tickers):
    companies = {
        company["ticker"]: company["name"]
        for company in load_companies()
    }

    return ", ".join(
        companies.get(ticker, ticker)
        for ticker in tickers
    )


def has_explicit_multiple_companies(message, tickers):
    text = normalize(message)
    explicit = set()

    for company in load_companies():

        if company["ticker"] not in tickers:
            continue

        for name in (
            company["name"],
            company["ticker"],
        ):
            if contains_phrase(text, normalize(name)):
                explicit.add(company["ticker"])

    return len(explicit) >= 2


# --------------------------------------------------
# Evidence-grounded timeline answers
# --------------------------------------------------

def timeline_answer(tickers):
    lines = []
    evidence = set()

    for ticker in tickers:

        data = build_timeline(ticker)
        name = company_names([ticker])

        if not data["events"]:
            lines.append(
                f"No stored news events are available for {name}."
            )
            continue

        lines.append(f"News timeline for {name}:")

        for event in data["events"]:

            event_name = event["event_type"].replace("_", " ")
            status = event["status"]

            description = (
                f"{event['date']}: "
                f"{event_name.capitalize()} ({status})"
            )

            value = event["value"]

            if value is not None:

                if event["event_type"] == "recall":
                    description += f", {value:,} units"

                elif event["event_type"] == "layoffs":
                    description += f", {value:,} people"

                elif event["event_type"] in {
                    "results",
                    "order_win",
                    "acquisition",
                }:
                    description += f", {value:,} crore"

                else:
                    description += f", reported value {value:,}"

            ids = event["article_ids"]
            evidence.update(ids)

            description += f". Sources: {', '.join(ids)}."
            lines.append(description)

    return "\n".join(lines), sorted(evidence)


# --------------------------------------------------
# Evidence-grounded sentiment answers
# --------------------------------------------------

def sentiment_answer(tickers):
    lines = []
    evidence = set()

    for ticker in tickers:

        data = build_sentiment(ticker)
        name = company_names([ticker])
        articles = data["articles"]

        if not articles:
            lines.append(
                f"No stored sentiment evidence for {name}."
            )
            continue

        counts = Counter(
            article["sentiment"]
            for article in articles
        )

        positive = counts["positive"]
        negative = counts["negative"]
        mixed = counts["mixed"]
        neutral = counts["neutral"]

        if mixed or (positive and negative):
            overall = "mixed"

        elif positive:
            overall = "positive"

        elif negative:
            overall = "negative"

        else:
            overall = "neutral"

        lines.append(
            f"{name}: overall news sentiment is {overall}."
        )

        lines.append(
            f"Article counts: {positive} positive, "
            f"{negative} negative, {neutral} neutral, "
            f"{mixed} mixed."
        )

        for article in articles:

            article_id = article["article_id"]
            evidence.add(article_id)

            lines.append(
                f"[{article_id}] "
                f"{article['sentiment'].capitalize()}: "
                f"{article['quote']}"
            )

    return "\n".join(lines), sorted(evidence)


# --------------------------------------------------
# Company comparison
# --------------------------------------------------

def comparison_answer(tickers):
    sections = []
    evidence = set()

    for ticker in tickers:

        timeline, timeline_ids = timeline_answer([ticker])

        sentiment, sentiment_ids = sentiment_answer([ticker])

        sections.append(
            f"{company_names([ticker])}\n"
            f"{timeline}\n{sentiment}"
        )

        evidence.update(timeline_ids)
        evidence.update(sentiment_ids)

    sections.append(
        "This comparison describes reported news, "
        "not an investment recommendation."
    )

    return "\n\n".join(sections), sorted(evidence)


# --------------------------------------------------
# Safe company deletion
# --------------------------------------------------

def confirm_deletion(session_id):

    with get_db() as db:

        # Lock the transaction before checking confirmation.
        db.execute("BEGIN IMMEDIATE")

        row = db.execute(
            """
            SELECT pending_action, pending_tickers
            FROM sessions
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()

        if row is None or row["pending_action"] != "delete":
            return []

        tickers = json.loads(row["pending_tickers"])

        for ticker in tickers:

            db.execute(
                """
                DELETE FROM article_companies
                WHERE ticker = ?
                """,
                (ticker,),
            )

            db.execute(
                """
                DELETE FROM companies
                WHERE ticker = ?
                """,
                (ticker,),
            )

        # Preserve shared articles belonging to other companies.

        sessions = db.execute(
            "SELECT * FROM sessions"
        ).fetchall()

        deleted = set(tickers)

        # Remove deleted companies from every session.

        for session in sessions:

            last = [
                ticker
                for ticker in json.loads(session["last_tickers"])
                if ticker not in deleted
            ]

            pending = json.loads(
                session["pending_tickers"]
            )

            action = session["pending_action"]

            if deleted.intersection(pending):
                pending = []
                action = None

            if session["session_id"] == session_id:
                pending = []
                action = None

            db.execute(
                """
                UPDATE sessions
                SET last_tickers = ?,
                    pending_action = ?,
                    pending_tickers = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE session_id = ?
                """,
                (
                    json.dumps(last),
                    action,
                    json.dumps(pending),
                    session["session_id"],
                ),
            )

    return tickers


# --------------------------------------------------
# Main conversational intelligence
# --------------------------------------------------

def process_chat(session_id: str, message: str) -> dict:

    message = message.strip()
    session = get_session(session_id)

    last_tickers = session["last_tickers"]
    pending_tickers = session["pending_tickers"]
    pending_action = session["pending_action"] or ""

    # Empty input validation.

    if not message:
        return make_response(
            "clarify",
            "Please enter a question about company news.",
        )

    # Safety always takes priority.

    if is_unsafe(message):
        return make_response(
            "refuse",
            "I can explain reported company news and sentiment, "
            "but I cannot provide investment advice or perform "
            "unsafe operations.",
        )

    # --------------------------------------------------
    # Pending deletion confirmation
    # --------------------------------------------------

    if pending_action == "delete":

        if is_confirmation(message):

            deleted = confirm_deletion(session_id)

            if not deleted:
                return make_response(
                    "clarify",
                    "There is no pending deletion to confirm.",
                )

            return make_response(
                "delete",
                "Company data removed successfully for: "
                + ", ".join(deleted),
                tickers=deleted,
            )

        if is_cancellation(message):

            save_session(
                session_id,
                last_tickers=last_tickers,
            )

            return make_response(
                "cancelled",
                "Deletion cancelled. No company data was removed.",
                tickers=pending_tickers,
            )

        return make_response(
            "clarify",
            "A deletion is pending for "
            + company_names(pending_tickers)
            + ". Please reply yes or no.",
            tickers=pending_tickers,
            needs_confirmation=True,
        )

    # --------------------------------------------------
    # Cancel pending clarification
    # --------------------------------------------------

    if (
        pending_action.startswith("clarify:")
        and is_cancellation(message)
    ):

        save_session(
            session_id,
            last_tickers=last_tickers,
        )

        return make_response(
            "cancelled",
            "Clarification cancelled. No company data was removed.",
        )

    # Reject confirmations without a pending action.

    if is_confirmation(message) or is_cancellation(message):

        return make_response(
            "clarify",
            "There is no pending action. What would you like to do?",
        )

    # --------------------------------------------------
    # Intent classification and company resolution
    # --------------------------------------------------

    intent = classify_intent(message)
    tickers = resolve_companies(message)

    # --------------------------------------------------
    # Restore intent after company clarification
    # --------------------------------------------------

    if pending_action.startswith("clarify:"):

        if len(tickers) == 1 and tickers[0] in pending_tickers:

            original_intent = pending_action.split(":", 1)[1]

            if intent == "unknown":
                intent = original_intent

            save_session(
                session_id,
                last_tickers=tickers,
            )

        elif tickers and not set(tickers).intersection(
            pending_tickers
        ):

            # A different company indicates a new request.

            save_session(
                session_id,
                last_tickers=last_tickers,
            )

        elif intent == "unknown" and not tickers:

            return make_response(
                "clarify",
                "Please select one of these companies: "
                + company_names(pending_tickers)
                + ".",
                tickers=pending_tickers,
            )

    # --------------------------------------------------
    # Handle ambiguous company names
    # --------------------------------------------------

    if len(tickers) > 1:

        if not has_explicit_multiple_companies(
            message,
            tickers,
        ):

            original_intent = intent

            if (
                intent == "unknown"
                and pending_action.startswith("clarify:")
            ):
                original_intent = pending_action.split(":", 1)[1]

            save_session(
                session_id,
                last_tickers=last_tickers,
                pending_action=f"clarify:{original_intent}",
                pending_tickers=tickers,
            )

            return make_response(
                "clarify",
                "Which company do you mean: "
                + company_names(tickers)
                + "?",
                tickers=tickers,
            )

    # --------------------------------------------------
    # Reuse session context for follow-up questions
    # --------------------------------------------------

    if not tickers and is_followup(message):
        tickers = last_tickers

    # --------------------------------------------------
    # Handle missing company context
    # --------------------------------------------------

    if not tickers:

        if intent == "delete":
            return make_response(
                "clarify",
                "Which company's data would you like to delete?",
            )

        return make_response(
            "out_of_scope",
            "I can only answer questions about companies "
            "available in the provided news feed.",
        )

    # --------------------------------------------------
    # Handle unknown intent
    # --------------------------------------------------

    if intent == "unknown":

        save_session(
            session_id,
            last_tickers=tickers,
        )

        return make_response(
            "clarify",
            "Would you like the news timeline, sentiment "
            "analysis or a company comparison?",
            tickers=tickers,
        )

    # --------------------------------------------------
    # Request explicit deletion confirmation
    # --------------------------------------------------

    if intent == "delete":

        save_session(
            session_id,
            last_tickers=tickers,
            pending_action="delete",
            pending_tickers=tickers,
        )

        return make_response(
            "delete",
            "Are you sure you want to delete the data for "
            + company_names(tickers)
            + "? Reply yes or no.",
            tickers=tickers,
            needs_confirmation=True,
        )

    # --------------------------------------------------
    # Comparison validation
    # --------------------------------------------------

    if intent == "compare" and len(tickers) < 2:

        return make_response(
            "clarify",
            "Which other company would you like to compare?",
            tickers=tickers,
        )

    if len(tickers) >= 2:
        intent = "compare"

    # --------------------------------------------------
    # Route to the appropriate analytical service
    # --------------------------------------------------

    if intent == "timeline":

        reply, evidence = timeline_answer(tickers)

    elif intent == "sentiment":

        reply, evidence = sentiment_answer(tickers)

    elif intent == "compare":

        reply, evidence = comparison_answer(tickers)

    else:

        return make_response(
            "clarify",
            "Please clarify your request.",
            tickers=tickers,
        )

    # --------------------------------------------------
    # Persist conversation context
    # --------------------------------------------------

    save_session(
        session_id,
        last_tickers=tickers,
    )

    # --------------------------------------------------
    # Return evidence-grounded response
    # --------------------------------------------------

    return make_response(
        intent,
        reply,
        tickers=tickers,
        article_ids=evidence,
    )
