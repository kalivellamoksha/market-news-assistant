
import json
import re
from html.parser import HTMLParser

from app.database import get_db
from app.services.entity_resolver import (
    normalize,
    contains_phrase,
)
from app.utils.security import sanitize_news_content


class HTMLTextParser(HTMLParser):
    """Extract readable text while preserving table boundaries."""

    BLOCK_TAGS = {
        "p", "br", "div", "li",
        "table", "tr", "td", "th",
        "section", "h1", "h2", "h3",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.BLOCK_TAGS:
            self.parts.append(" ")


def clean_html(text: str) -> str:
    """Remove HTML tags and decode entities."""

    parser = HTMLTextParser()
    parser.feed(text)
    parser.close()

    return "".join(parser.parts).strip()


def identify_article_companies(
    headline: str,
    body: str,
    companies: list,
) -> list[str]:
    """Identify companies using explicit names and contextual aliases."""

    text = normalize(
        sanitize_news_content(
            clean_html(headline) + " " + clean_html(body)
        )
    )

    matches = set()
    alias_owners = {}

    for company in companies:

        for alias in company["aliases"]:
            key = normalize(alias)

            alias_owners.setdefault(
                key, set()
            ).add(company["ticker"])

        for value in (
            company["ticker"],
            company["name"],
        ):
            if contains_phrase(text, normalize(value)):
                matches.add(company["ticker"])

    # Aliases alone require supporting business context.
    business_context = re.search(
        r"\b(?:company|firm|profit|revenue|shares|"
        r"recall|deal|order|acquisition|regulator|"
        r"employees|layoffs|quarter|results|"
        r"correction|approval|client|plant|"
        r"business|sales|crore|investment|"
        r"contract|earnings|subsidiary|"
        r"manufacturer|management)\b",
        text,
    )

    if business_context:
        for alias, owners in alias_owners.items():

            if len(owners) == 1:
                if contains_phrase(text, alias):
                    matches.update(owners)

    return sorted(matches)


def rebuild_article_mappings() -> dict:
    """Rebuild company associations transactionally."""

    with get_db() as db:

        companies = [
            {
                "ticker": row["ticker"],
                "name": row["name"],
                "aliases": json.loads(row["aliases"]),
            }
            for row in db.execute(
                "SELECT * FROM companies"
            ).fetchall()
        ]

        articles = db.execute(
            """
            SELECT id, headline, body
            FROM articles
            WHERE status = 'published'
            """
        ).fetchall()

        db.execute("DELETE FROM article_companies")

        mapped = 0
        unmapped = []
        associations = 0

        for article in articles:

            tickers = identify_article_companies(
                article["headline"],
                article["body"],
                companies,
            )

            if not tickers:
                unmapped.append(article["id"])
                continue

            mapped += 1

            for ticker in tickers:

                db.execute(
                    """
                    INSERT OR IGNORE INTO article_companies
                    (article_id, ticker)
                    VALUES (?, ?)
                    """,
                    (article["id"], ticker),
                )

                associations += 1

        return {
            "mapped_articles": mapped,
            "associations": associations,
            "unmapped_articles": sorted(unmapped),
        }


def get_company_articles(ticker: str) -> list[dict]:
    """Retrieve active and sanitized company articles."""

    with get_db() as db:

        rows = db.execute(
            """
            SELECT a.*
            FROM articles AS a

            JOIN article_companies AS ac
                ON a.id = ac.article_id

            WHERE ac.ticker = ?
                AND a.status = 'published'

            ORDER BY a.published_at, a.id
            """,
            (ticker.upper(),),
        ).fetchall()

    articles = []

    for row in rows:

        article = dict(row)

        article["headline"] = sanitize_news_content(
            clean_html(article["headline"])
        )

        article["body"] = sanitize_news_content(
            clean_html(article["body"])
        )

        articles.append(article)

    return articles
