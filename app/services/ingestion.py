
import json
import logging

from pydantic import ValidationError

from app.config import FEED_URL
from app.database import get_db, init_db
from app.schemas import Article, Company
from app.services.feed_client import FeedClient

logger = logging.getLogger(__name__)


def ingest_news(feed_url: str = FEED_URL) -> dict:
    """Fetch, validate and persist company news."""

    init_db()

    # Fetch everything before modifying the database.
    with FeedClient(feed_url) as client:
        raw_companies = client.fetch_companies()
        raw_articles = client.fetch_articles()

    companies = []
    valid_articles = {}
    rejected = set()

    # Validate the company registry.
    for raw_company in raw_companies:
        try:
            company = Company.model_validate(raw_company)
            companies.append(company)

        except ValidationError:
            logger.warning("Invalid company record skipped")

    # Validate articles and retain the highest version.
    for raw_article in raw_articles:

        try:
            article = Article.model_validate(raw_article)

        except ValidationError:

            if isinstance(raw_article, dict):
                article_id = raw_article.get("id")

                if isinstance(article_id, str) and article_id.strip():
                    rejected.add(article_id)

            logger.warning("Invalid article record rejected")
            continue

        existing = valid_articles.get(article.id)

        if existing is None or article.version > existing.version:
            valid_articles[article.id] = article

    # Save all valid records in a single transaction.
    with get_db() as db:

        for company in companies:

            db.execute(
                """
                INSERT INTO companies (
                    ticker, name, aliases
                )
                VALUES (?, ?, ?)

                ON CONFLICT(ticker) DO UPDATE SET
                    name = excluded.name,
                    aliases = excluded.aliases
                """,
                (
                    company.ticker,
                    company.name,
                    json.dumps(
                        company.aliases,
                        ensure_ascii=False
                    ),
                ),
            )

        for article in valid_articles.values():

            result = db.execute(
                """
                INSERT INTO articles (
                    id,
                    version,
                    status,
                    headline,
                    body,
                    source,
                    published_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(id) DO UPDATE SET
                    version = excluded.version,
                    status = excluded.status,
                    headline = excluded.headline,
                    body = excluded.body,
                    source = excluded.source,
                    published_at = excluded.published_at

                WHERE excluded.version > articles.version
                """,
                (
                    article.id,
                    article.version,
                    article.status,
                    article.headline,
                    article.body,
                    article.source,
                    article.published_at,
                ),
            )

            # Remove stale company associations when
            # an article changes or is withdrawn.
            if result.rowcount > 0:
                db.execute(
                    """
                    DELETE FROM article_companies
                    WHERE article_id = ?
                    """,
                    (article.id,),
                )

        stored = db.execute(
            """
            SELECT COUNT(*)
            FROM articles
            WHERE status = 'published'
            """
        ).fetchone()[0]

    logger.info(
        "Ingestion complete: %s published articles, "
        "%s rejected article IDs",
        stored,
        len(rejected),
    )

    return {
        "stored": stored,
        "rejected": sorted(rejected),
    }
