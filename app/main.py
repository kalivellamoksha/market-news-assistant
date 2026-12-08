
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from app.database import init_db, reset_db
from app.schemas import (
    ResetResponse,
    IngestRequest,
    IngestResponse,
    TimelineResponse,
    SentimentResponse,
    ChatRequest,
    ChatResponse,
)
from app.services.feed_client import FeedError
from app.services.ingestion import ingest_news
from app.services.article_mapper import rebuild_article_mappings
from app.services.event_extractor import build_timeline
from app.services.sentiment_analyzer import build_sentiment
from app.services.chat_service import process_chat


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("Market News Assistant started")
    yield
    logger.info("Market News Assistant stopped")


app = FastAPI(
    title="Market News Assistant",
    description=(
        "An evidence-grounded company news intelligence "
        "and conversational assistant API."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# --------------------------------------------------
# System endpoints
# --------------------------------------------------

@app.get("/", tags=["System"])
def root():
    return {
        "service": "Market News Assistant",
        "version": "1.0.0",
        "status": "running",
        "documentation": "/docs",
    }


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
    }


# --------------------------------------------------
# Data management
# --------------------------------------------------

@app.post(
    "/reset",
    response_model=ResetResponse,
    tags=["Data Management"],
)
def reset():
    reset_db()

    logger.info("Database and chat sessions reset")

    return {"status": "ok"}


@app.post(
    "/ingest",
    response_model=IngestResponse,
    tags=["Data Management"],
)
def ingest(request: IngestRequest):
    try:
        result = ingest_news(
            feed_url=request.feed_url
        )

        mapping_result = rebuild_article_mappings()

        logger.info(
            "Ingestion completed: %s",
            result,
        )

        logger.info(
            "Company mappings rebuilt: %s",
            mapping_result,
        )

        return result

    except FeedError as exc:
        logger.exception("News feed ingestion failed")

        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve news from the feed.",
        ) from exc


# --------------------------------------------------
# Company intelligence
# --------------------------------------------------

@app.get(
    "/companies/{ticker}/timeline",
    response_model=TimelineResponse,
    tags=["Company Intelligence"],
)
def company_timeline(ticker: str):
    return build_timeline(
        ticker.strip().upper()
    )


@app.get(
    "/companies/{ticker}/sentiment",
    response_model=SentimentResponse,
    tags=["Company Intelligence"],
)
def company_sentiment(ticker: str):
    return build_sentiment(
        ticker.strip().upper()
    )


# --------------------------------------------------
# Conversational intelligence
# --------------------------------------------------

@app.post(
    "/chat",
    response_model=ChatResponse,
    tags=["AI Chat Assistant"],
)
def chat(request: ChatRequest):
    return process_chat(
        session_id=request.session_id,
        message=request.message,
    )
