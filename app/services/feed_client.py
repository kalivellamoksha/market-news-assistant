
import logging
import time

import httpx

from app.config import (
    FEED_URL,
    FEED_API_KEY,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
    RETRY_BASE_DELAY,
    MAX_RETRY_DELAY,
)

logger = logging.getLogger(__name__)


class FeedError(Exception):
    """Raised when the news feed cannot be read reliably."""


class FeedClient:

    def __init__(self, base_url: str = FEED_URL):

        self.base_url = base_url.rstrip("/")

        # Restrict requests to the configured trusted feed.
        if self.base_url != FEED_URL.rstrip("/"):
            raise FeedError("Feed URL is not allowed")

        self.client = httpx.Client(
            base_url=self.base_url,
            headers={"X-Api-Key": FEED_API_KEY},
            timeout=REQUEST_TIMEOUT,
            follow_redirects=False,
            trust_env=False,
        )

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.client.close()

    def _request(self, path, params=None):

        last_error = None

        for attempt in range(MAX_RETRIES + 1):

            delay = min(
                RETRY_BASE_DELAY * (2 ** attempt),
                MAX_RETRY_DELAY,
            )

            try:
                response = self.client.get(
                    path,
                    params=params,
                )

                if response.status_code == 429:

                    try:
                        retry_after = float(
                            response.headers.get(
                                "Retry-After", "1"
                            )
                        )

                        delay = min(
                            max(delay, retry_after),
                            MAX_RETRY_DELAY,
                        )

                    except ValueError:
                        pass

                    last_error = FeedError(
                        "Feed rate limit reached"
                    )

                elif response.status_code >= 500:

                    last_error = FeedError(
                        f"Feed server error: "
                        f"{response.status_code}"
                    )

                elif response.status_code != 200:

                    raise FeedError(
                        f"Unexpected feed response: "
                        f"{response.status_code}"
                    )

                else:
                    try:
                        data = response.json()

                        if not isinstance(data, dict):
                            raise ValueError(
                                "Expected a JSON object"
                            )

                        return data

                    except ValueError as exc:
                        last_error = exc

            except httpx.RequestError as exc:
                last_error = exc

            if attempt == MAX_RETRIES:
                break

            logger.warning(
                "Feed request failed: %s. "
                "Retry %s/%s in %.1f seconds.",
                last_error,
                attempt + 1,
                MAX_RETRIES,
                delay,
            )

            time.sleep(delay)

        raise FeedError(
            f"Feed request failed after "
            f"{MAX_RETRIES + 1} attempts: {last_error}"
        )

    def fetch_companies(self):

        data = self._request("/v1/companies")

        companies = data.get("companies")

        if not isinstance(companies, list):
            raise FeedError(
                "Invalid company registry response"
            )

        return companies

    def fetch_articles(self):

        articles = []
        cursor = None
        visited_cursors = set()

        while True:

            if cursor in visited_cursors:
                raise FeedError(
                    "Pagination cursor loop detected"
                )

            visited_cursors.add(cursor)

            params = (
                {"cursor": cursor}
                if cursor is not None
                else None
            )

            data = self._request(
                "/v1/news",
                params=params,
            )

            page_articles = data.get("articles")

            if not isinstance(page_articles, list):
                raise FeedError(
                    "Invalid articles response"
                )

            articles.extend(page_articles)

            logger.info(
                "Fetched %s records; total: %s",
                len(page_articles),
                len(articles),
            )

            if "next_cursor" not in data:
                raise FeedError(
                    "Missing pagination cursor"
                )

            cursor = data["next_cursor"]

            if cursor is None:
                break

            if not isinstance(cursor, str):
                raise FeedError(
                    "Invalid pagination cursor"
                )

        return articles
