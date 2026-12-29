"""Shared pytest fixtures."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from feedsmith.config import FeedConfig
from feedsmith.models import FeedMeta, Post

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _configure_logging():
    """Bind structlog to the current (per-test) captured stderr."""
    from feedsmith.logging import configure_logging

    configure_logging()


@pytest.fixture
def boomi_json() -> str:
    return (FIXTURES / "boomi_posts.json").read_text(encoding="utf-8")


@pytest.fixture
def kong_html() -> str:
    return (FIXTURES / "kong_blog.html").read_text(encoding="utf-8")


@pytest.fixture
def bump_html() -> str:
    return (FIXTURES / "bump_blog.html").read_text(encoding="utf-8")


@pytest.fixture
def gravitee_html() -> str:
    return (FIXTURES / "gravitee_blog.html").read_text(encoding="utf-8")


@pytest.fixture
def gravitee_article_html() -> str:
    return (FIXTURES / "gravitee_article.html").read_text(encoding="utf-8")


@pytest.fixture
def html_cards_pages() -> dict[str, str]:
    """Recorded listing pages of the bundled html_cards feeds, by feed id."""
    ids = ("choreolabs", "speakeasy", "hookdeck", "solo")
    return {i: (FIXTURES / f"{i}_blog.html").read_text(encoding="utf-8") for i in ids}


@pytest.fixture
def tyk_html() -> str:
    return (FIXTURES / "tyk_blog.html").read_text(encoding="utf-8")


@pytest.fixture
def treblle_json() -> str:
    return (FIXTURES / "treblle_blog.json").read_text(encoding="utf-8")


@pytest.fixture
def google_books_json() -> str:
    return (FIXTURES / "google_books.json").read_text(encoding="utf-8")


@pytest.fixture
def oreilly_books_json() -> str:
    return (FIXTURES / "oreilly_books.json").read_text(encoding="utf-8")


@pytest.fixture
def boomi_config() -> FeedConfig:
    return FeedConfig(
        id="boomi",
        title="Boomi Blog",
        extractor="wordpress_api",
        url="https://boomi.com/wp-json/wp/v2/blog",
        site_url="https://boomi.com/blog/",
        max_items=20,
    )


@pytest.fixture
def kong_config() -> FeedConfig:
    return FeedConfig(
        id="kong",
        title="Kong Blog",
        extractor="nextjs_blog",
        url="https://konghq.com/blog/page/1",
        site_url="https://konghq.com/blog/",
        max_items=20,
    )


@pytest.fixture
def bump_config() -> FeedConfig:
    return FeedConfig(
        id="bump",
        title="Bump.sh Blog",
        extractor="bump_blog",
        url="https://bump.sh/blog/",
        site_url="https://bump.sh/blog/",
        max_items=20,
    )


@pytest.fixture
def gravitee_config() -> FeedConfig:
    return FeedConfig(
        id="gravitee",
        title="Gravitee Blog",
        extractor="gravitee_blog",
        url="https://www.gravitee.io/blog",
        site_url="https://www.gravitee.io/blog",
        max_items=20,
    )


@pytest.fixture
def tyk_config() -> FeedConfig:
    return FeedConfig(
        id="tyk",
        title="Tyk Blog",
        extractor="tyk_blog",
        url="https://tyk.io/blog/",
        site_url="https://tyk.io/blog/",
        max_items=20,
    )


@pytest.fixture
def treblle_config() -> FeedConfig:
    return FeedConfig(
        id="treblle",
        title="Treblle Blog",
        extractor="sanity_blog",
        url="https://y0t5b9p5.apicdn.sanity.io/v2021-10-21/data/query/production",
        site_url="https://treblle.com/blog/",
        max_items=20,
    )


@pytest.fixture
def books_config() -> FeedConfig:
    return FeedConfig(
        id="books-mulesoft",
        title="Books: MuleSoft (Computers & Technology)",
        extractor="google_books",
        url="https://www.googleapis.com/books/v1/volumes",
        site_url="https://books.google.com/books?q=MuleSoft+subject:Computers",
        query="MuleSoft",
        max_items=20,
    )


@pytest.fixture
def oreilly_config() -> FeedConfig:
    return FeedConfig(
        id="oreilly",
        title="O'Reilly Media Books",
        extractor="oreilly_books",
        url="https://www.oreilly.com/api/v2/search/",
        site_url="https://www.oreilly.com/products/new-upcoming.html",
        max_items=20,
    )


@pytest.fixture
def client() -> httpx.Client:
    return httpx.Client()


@pytest.fixture
def sample_posts() -> list[Post]:
    return [
        Post(
            id="2",
            title="Second & newest post",
            url="https://example.com/blog/second",
            published=datetime(2026, 2, 1, 9, 0, tzinfo=UTC),
            summary="Summary two.",
            author="Ada Lovelace",
            categories=["news"],
        ),
        Post(
            id="1",
            title="First post",
            url="https://example.com/blog/first",
            published=datetime(2026, 1, 1, 8, 0, tzinfo=UTC),
            summary=None,
        ),
    ]


@pytest.fixture
def sample_meta() -> FeedMeta:
    return FeedMeta(id="example", title="Example Blog", site_url="https://example.com/blog/")
