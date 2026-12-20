"""Service layer: orchestrates config, extractors, and feed building.

This module contains the core logic and is independent of the CLI. It raises
``FeedsmithError`` subclasses; the CLI boundary translates them to exit codes.
"""

from __future__ import annotations

import httpx

from feedsmith.config import AppConfig, FeedConfig
from feedsmith.exceptions import FeedsmithError, FetchError, ParseError
from feedsmith.extractors.registry import get_extractor
from feedsmith.feed import build_atom
from feedsmith.logging import get_logger
from feedsmith.models import FeedMeta, Post

logger = get_logger(__name__)


def _feed_meta(cfg: FeedConfig) -> FeedMeta:
    return FeedMeta(id=cfg.id, title=cfg.title, site_url=cfg.site_url)


def generate_feed(cfg: FeedConfig, client: httpx.Client) -> str:
    """Produce the Atom feed XML for a single configured blog.

    Posts are sorted newest-first and truncated to ``cfg.max_items``.
    """
    extractor = get_extractor(cfg.extractor)
    posts = extractor.fetch(cfg, client)
    posts = _ordered(posts)[: cfg.max_items]
    logger.info("feed.generated", feed=cfg.id, entries=len(posts))
    return build_atom(_feed_meta(cfg), posts)


def generate_all(config: AppConfig, client: httpx.Client) -> dict[str, str]:
    """Generate feeds for every enabled blog.

    Returns a mapping of feed id to Atom XML. Feeds with ``enabled: false`` are
    skipped. If any feed fails to generate, logs a warning and skips it so other
    sources still proceed. Raises ``FeedsmithError`` when feeds are enabled but
    every one of them failed, so a scheduled run does not report success without
    producing anything.
    """
    enabled = [feed_id for feed_id in config.ids() if config.feeds[feed_id].enabled]
    feeds: dict[str, str] = {}
    for feed_id in enabled:
        cfg = config.feeds[feed_id]
        try:
            feeds[feed_id] = generate_feed(cfg, client)
        except (FetchError, ParseError) as err:
            logger.warning(
                "feed.skipped",
                feed=feed_id,
                extractor=cfg.extractor,
                error=str(err),
            )
            continue
    if enabled and not feeds:
        raise FeedsmithError(f"all {len(enabled)} enabled feeds failed to generate")
    return feeds


def _ordered(posts: list[Post]) -> list[Post]:
    return sorted(posts, key=lambda p: p.published, reverse=True)
