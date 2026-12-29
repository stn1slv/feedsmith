"""Extractor for the Gravitee blog, whose listing page has no feed.

The page renders a "What's new" block on the server: one featured article plus a
short list. Every other section is filled in by JavaScript, so this block is the
only part of the HTML that carries publication dates.
"""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag

from feedsmith.config import FeedConfig
from feedsmith.exceptions import FetchError, ParseError
from feedsmith.extractors.base import clean_text
from feedsmith.logging import get_logger
from feedsmith.models import Post

logger = get_logger(__name__)

# The featured article and the list rows use different wrappers but share the
# meta line (category and <time>) and an <h3> title.
_CARD_SELECTOR = "article.ac-bloglatest-featured, li.ac-bloglatest-list-item"


class GraviteeBlogExtractor:
    """Fetch posts from the "What's new" block of the Gravitee blog."""

    def fetch(self, cfg: FeedConfig, client: httpx.Client) -> list[Post]:
        try:
            response = client.get(cfg.url)
            response.raise_for_status()
        except httpx.HTTPError as err:
            raise FetchError(f"Failed to fetch Gravitee blog page {cfg.url}") from err

        cards = BeautifulSoup(response.text, "html.parser").select(_CARD_SELECTOR)
        if not cards:
            raise ParseError(f"No blog post cards found on {cfg.url}")

        posts = [self._to_post(card, cfg.site_url) for card in cards]
        logger.info("gravitee_blog.fetched", feed=cfg.id, count=len(posts))
        return posts

    def _to_post(self, card: Tag, site_url: str) -> Post:
        try:
            link = card.select_one("a[href]")
            title = card.select_one("h3")
            date = card.select_one("time[datetime]")
            if link is None or title is None or date is None:
                raise ParseError("card has no link, title, or date")

            href = str(link["href"])
            summary = card.select_one(".ac-bloglatest-featured-description")
            category = card.select_one(".ac-bloglatest-meta-category")
            category_name = clean_text(category.get_text()) if category else None
            return Post(
                id=href.strip("/").split("/")[-1],
                title=clean_text(title.get_text()) or "(untitled)",
                url=urljoin(site_url, href),
                published=self._parse_date(str(date["datetime"])),
                summary=clean_text(summary.get_text()) if summary else None,
                categories=[category_name] if category_name else [],
            )
        except (KeyError, TypeError, ValueError) as err:
            raise ParseError("Malformed Gravitee card") from err

    @staticmethod
    def _parse_date(value: str) -> datetime:
        # ISO 8601 with a trailing "Z" (e.g. "2026-12-17T15:10:49.069Z").
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
