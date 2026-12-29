"""Extractor for the Gravitee blog, whose listing page has no feed.

The listing page renders a "What's new" block on the server with the 5 newest
posts; JavaScript fills in every other section. Five posts can cover only a few
days, so a second request reads the newest article, whose "More articles" block
lists 12 recent posts. Neither block is complete, so the two are merged.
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
_MORE_SELECTOR = "li.ac-featured-blog"


class GraviteeBlogExtractor:
    """Fetch posts from the Gravitee blog listing and its newest article page."""

    def fetch(self, cfg: FeedConfig, client: httpx.Client) -> list[Post]:
        try:
            response = client.get(cfg.url)
            response.raise_for_status()
        except httpx.HTTPError as err:
            raise FetchError(f"Failed to fetch Gravitee blog page {cfg.url}") from err

        cards = BeautifulSoup(response.text, "html.parser").select(_CARD_SELECTOR)
        if not cards:
            raise ParseError(f"No blog post cards found on {cfg.url}")

        listed = [self._to_post(card, cfg.site_url) for card in cards]
        newest = max(listed, key=lambda post: post.published)
        # The two blocks can date a post differently. The listing wins because it
        # also carries the category and summary.
        posts = {post.url: post for post in self._fetch_more(newest.url, cfg, client)}
        posts.update({post.url: post for post in listed})
        logger.info("gravitee_blog.fetched", feed=cfg.id, count=len(posts))
        return list(posts.values())

    def _fetch_more(self, article_url: str, cfg: FeedConfig, client: httpx.Client) -> list[Post]:
        """Return the usable posts listed on an article page.

        The listing alone is still a valid feed, so a failed request, a missing
        block, or a malformed card is only logged.
        """
        try:
            response = client.get(article_url)
            response.raise_for_status()
        except httpx.HTTPError as err:
            logger.warning("gravitee_blog.more_failed", feed=cfg.id, url=article_url, error=str(err))
            return []

        cards = BeautifulSoup(response.text, "html.parser").select(_MORE_SELECTOR)
        if not cards:
            logger.warning("gravitee_blog.more_missing", feed=cfg.id, url=article_url)

        posts = []
        for card in cards:
            try:
                posts.append(self._to_post(card, cfg.site_url))
            except ParseError as err:
                logger.warning("gravitee_blog.more_card_skipped", feed=cfg.id, url=article_url, error=str(err))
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
