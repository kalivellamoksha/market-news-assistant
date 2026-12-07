
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


# Company registry model
class Company(BaseModel):
    ticker: str
    name: str
    aliases: list[str] = Field(default_factory=list)


# Incoming news article
class Article(BaseModel):
    id: str
    version: int
    status: Literal["published", "withdrawn"]
    headline: str
    body: str
    source: str
    published_at: str

    @field_validator("id", "headline", "body")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Field cannot be empty")
        return value

    @field_validator("published_at")
    @classmethod
    def validate_date(cls, value: str) -> str:
        try:
            datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except ValueError:
            raise ValueError("Invalid ISO 8601 date")
        return value


# Reset API response
class ResetResponse(BaseModel):
    status: Literal["ok"] = "ok"


# Ingestion API
class IngestRequest(BaseModel):
    feed_url: str = "http://localhost:9000"


class IngestResponse(BaseModel):
    stored: int
    rejected: list[str] = Field(default_factory=list)


# Event classification
EventType = Literal[
    "results",
    "recall",
    "order_win",
    "regulatory",
    "layoffs",
    "acquisition",
    "fire",
    "other",
]

EventStatus = Literal[
    "confirmed",
    "rumour",
    "denied",
]


# Timeline API
class Event(BaseModel):
    event_type: EventType
    status: EventStatus
    value: int | float | None = None
    date: str
    article_ids: list[str] = Field(default_factory=list)


class TimelineResponse(BaseModel):
    ticker: str
    events: list[Event] = Field(default_factory=list)


# Sentiment API
SentimentType = Literal[
    "positive",
    "negative",
    "neutral",
    "mixed",
]


class ArticleSentiment(BaseModel):
    article_id: str
    sentiment: SentimentType
    quote: str


class SentimentResponse(BaseModel):
    ticker: str
    articles: list[ArticleSentiment] = Field(
        default_factory=list
    )


# Chat intent classification
ChatIntent = Literal[
    "timeline",
    "sentiment",
    "compare",
    "delete",
    "cancelled",
    "clarify",
    "refuse",
    "out_of_scope",
]


# Chat API
class ChatRequest(BaseModel):
    session_id: str = Field(
        min_length=1,
        max_length=200
    )
    message: str = Field(
        min_length=1,
        max_length=10000
    )


class ChatResponse(BaseModel):
    intent: ChatIntent
    tickers: list[str] = Field(default_factory=list)
    reply: str
    article_ids: list[str] = Field(default_factory=list)
    needs_confirmation: bool = False
