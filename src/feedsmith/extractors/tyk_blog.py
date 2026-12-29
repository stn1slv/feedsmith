"""Extractor for the Tyk blog, a static export of a WordPress/Elementor site.

The page still advertises ``/feed/``, but that URL returns 404, and the WordPress
REST API returns 403. The Elementor post cards in the HTML carry a title, link,
and date, but no excerpt or author.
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


class TykBlogExtractor:
    """Fetch posts from the Tyk blog's rendered Elementor cards."""

    def fetch(self, cfg: FeedConfig, client: httpx.Client) -> list[Post]:
        try:
            response = client.get(cfg.url)
            response.raise_for_status()
        except httpx.HTTPError as err:
            raise FetchError(f"Failed to fetch Tyk blog page {cfg.url}") from err

        cards = BeautifulSoup(response.text, "html.parser").select("article.elementor-post")
        if not cards:
            raise ParseError(f"No blog post cards found on {cfg.url}")

        # The page has one card grid per topic, so a post can appear more than once.
        posts = {post.url: post for post in (self._to_post(card, cfg.site_url) for card in cards)}
        logger.info("tyk_blog.fetched", feed=cfg.id, count=len(posts))
        return list(posts.values())

    def _to_post(self, card: Tag, site_url: str) -> Post:
        try:
            link = card.select_one(".elementor-post__title a[href]")
            date = card.select_one(".elementor-post-date")
            if link is None or date is None:
                raise ParseError("card has no title link or date")

            href = str(link["href"])
            return Post(
                id=href.strip("/").split("/")[-1],
                title=clean_text(link.get_text()) or "(untitled)",
                url=urljoin(site_url, href),
                published=self._parse_date(date.get_text(strip=True)),
            )
        except (KeyError, TypeError, ValueError) as err:
            raise ParseError("Malformed Tyk card") from err

    @staticmethod
    def _parse_date(value: str) -> datetime:
        # Dates are listed as "December 9, 2026" with no time or offset; stamp UTC.
        return datetime.strptime(value, "%B %d, %Y").replace(tzinfo=UTC)
