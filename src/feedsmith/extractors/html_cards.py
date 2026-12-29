"""Generic extractor for blogs whose listing page renders posts as HTML cards.

Everything site-specific lives in the feed's ``cards`` block in ``feeds.yaml`` as
CSS selectors, so adding a similar blog needs no code. Prefer an extractor for
structured data where a source offers it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag

from feedsmith.config import CardSelectors, FeedConfig
from feedsmith.exceptions import ConfigError, FetchError, ParseError
from feedsmith.logging import get_logger
from feedsmith.models import Post

logger = get_logger(__name__)


class HtmlCardsExtractor:
    """Fetch posts from HTML cards described by CSS selectors in the config."""

    def fetch(self, cfg: FeedConfig, client: httpx.Client) -> list[Post]:
        if cfg.cards is None:
            raise ConfigError(f"Feed '{cfg.id}' uses html_cards but has no 'cards' selectors")

        try:
            response = client.get(cfg.url)
            response.raise_for_status()
        except httpx.HTTPError as err:
            raise FetchError(f"Failed to fetch blog page {cfg.url}") from err

        cards = BeautifulSoup(response.text, "html.parser").select(cfg.cards.card)
        if not cards:
            raise ParseError(f"No blog post cards found on {cfg.url}")

        # Listing pages often repeat a post, for example as featured and in the list.
        posts: dict[str, Post] = {}
        for card in cards:
            # The final URL after redirects is the base for relative links.
            post = self._to_post(card, cfg.cards, str(response.url))
            posts.setdefault(post.url, post)
        logger.info("html_cards.fetched", feed=cfg.id, count=len(posts))
        return list(posts.values())

    def _to_post(self, card: Tag, selectors: CardSelectors, page_url: str) -> Post:
        # The card itself can be the link.
        link = card if card.name == "a" else card.select_one(selectors.link)
        href = link.get("href") if link else None
        title = _text(card, selectors.title)
        date = card.select_one(selectors.date)
        if not isinstance(href, str) or not href.strip() or title is None or date is None:
            raise ParseError(f"Card without a link, title, or date on {page_url}")

        category = _text(card, selectors.category)
        try:
            published = _parse_date(date, selectors.date_format)
        except ValueError as err:
            raise ParseError(f"Card with an invalid date on {page_url}: {href}") from err
        return Post(
            id=href.strip("/").split("/")[-1],
            title=title,
            url=urljoin(page_url, href),
            published=published,
            summary=_text(card, selectors.summary),
            author=_text(card, selectors.author),
            categories=[category] if category else [],
        )


def _text(card: Tag, selector: str | None) -> str | None:
    """Return the element's text with whitespace collapsed, or None if there is none.

    ``clean_text()`` does not fit here: the text is already decoded, and it would
    strip literal text such as ``<T>`` as if it were a tag.
    """
    element = card.select_one(selector) if selector else None
    return (" ".join(element.get_text().split()) or None) if element else None


def _parse_date(element: Tag, date_format: str | None) -> datetime:
    """Parse the visible text with ``date_format``, or the ISO ``datetime`` attribute."""
    if date_format:
        parsed = datetime.strptime(element.get_text(strip=True), date_format)  # noqa: DTZ007 (stamped below)
    else:
        parsed = datetime.fromisoformat(str(element.get("datetime", "")))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
