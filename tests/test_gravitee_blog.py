"""Tests for the Gravitee HTML-scraping extractor."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
import respx

from feedsmith.exceptions import FetchError, ParseError
from feedsmith.extractors.gravitee_blog import GraviteeBlogExtractor

NEWEST_URL = "https://www.gravitee.io/blog/gravitee-4-14-make-every-agent-accountable"


@pytest.fixture
def mock_pages(gravitee_config, gravitee_html, gravitee_article_html):
    """Mock the listing page and the newest article page."""
    with respx.mock:
        respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text=gravitee_html))
        yield respx.get(NEWEST_URL).mock(return_value=httpx.Response(200, text=gravitee_article_html))


def _by_id(posts):
    return {post.id: post for post in posts}


def test_fetch_maps_featured_article(gravitee_config, mock_pages, client):
    posts = GraviteeBlogExtractor().fetch(gravitee_config, client)
    first = _by_id(posts)["gravitee-4-14-make-every-agent-accountable"]
    assert first.title == "Gravitee 4.14: Make Every Agent Accountable"
    assert first.url == "https://www.gravitee.io/blog/gravitee-4-14-make-every-agent-accountable"
    assert first.published == datetime(2026, 12, 17, 15, 10, 49, 69000, tzinfo=UTC)
    assert first.summary is not None
    assert first.summary.startswith("Gravitee 4.14 answers four questions")
    assert first.categories == ["Platform Release"]
    assert first.author is None


def test_fetch_maps_list_row(gravitee_config, mock_pages, client):
    row = _by_id(GraviteeBlogExtractor().fetch(gravitee_config, client))["rest-api-management"]

    assert row.title == "REST API Management: The Developer's Guide for 2026"
    assert row.url == "https://www.gravitee.io/blog/rest-api-management"
    assert row.published == datetime(2026, 12, 16, tzinfo=UTC)
    assert row.categories == ["API Management"]
    assert row.summary is None


def test_fetch_adds_older_posts_from_newest_article(gravitee_config, mock_pages, client):
    posts = _by_id(GraviteeBlogExtractor().fetch(gravitee_config, client))

    assert mock_pages.call_count == 1
    assert len(posts) == 14
    older = posts["post-quantum-readiness-starts-at-the-gateway"]
    assert older.url == "https://www.gravitee.io/blog/post-quantum-readiness-starts-at-the-gateway"
    assert older.title.startswith("Post-Quantum Readiness Starts at the Gateway")
    assert older.published.date().isoformat() == "2026-12-10"
    assert older.categories == []


def test_listing_wins_over_article_block(gravitee_config, mock_pages, gravitee_article_html, client):
    # The article page dates this post 9 December; the listing says 15 December.
    assert "ai-agent-kill-switch" in gravitee_article_html
    post = _by_id(GraviteeBlogExtractor().fetch(gravitee_config, client))["ai-agent-kill-switch"]
    assert post.published == datetime(2026, 12, 15, tzinfo=UTC)
    assert post.categories == ["AI Agent Management"]


@pytest.mark.parametrize("response", [httpx.Response(503), httpx.Response(200, text="<html></html>")])
@respx.mock
def test_unusable_article_page_keeps_listed_posts(gravitee_config, gravitee_html, client, response):
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text=gravitee_html))
    respx.get(NEWEST_URL).mock(return_value=response)
    assert len(GraviteeBlogExtractor().fetch(gravitee_config, client)) == 5


@respx.mock
def test_http_error_raises_fetch_error(gravitee_config, client):
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(503))
    with pytest.raises(FetchError):
        GraviteeBlogExtractor().fetch(gravitee_config, client)


@respx.mock
def test_no_cards_raises_parse_error(gravitee_config, client):
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text="<html>no cards</html>"))
    with pytest.raises(ParseError, match="No blog post cards"):
        GraviteeBlogExtractor().fetch(gravitee_config, client)


@pytest.mark.parametrize("date", ["", '<time datetime="soon">Soon</time>'])
@respx.mock
def test_missing_or_bad_date_raises_parse_error(gravitee_config, client, date):
    html = f'<li class="ac-bloglatest-list-item"><a href="/blog/x">{date}<h3>X</h3></a></li>'
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text=html))
    with pytest.raises(ParseError):
        GraviteeBlogExtractor().fetch(gravitee_config, client)


@pytest.mark.parametrize("bad", ["", '<time datetime="soon">Soon</time>'])
@respx.mock
def test_malformed_article_card_is_skipped(gravitee_config, gravitee_html, client, bad):
    def card(slug: str, date: str) -> str:
        return f'<li class="ac-featured-blog">{date}<h3><a href="/blog/{slug}">{slug}</a></h3></li>'

    html = card("broken", bad) + card("ok", '<time datetime="2026-12-01T00:00:00Z"></time>')
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text=gravitee_html))
    respx.get(NEWEST_URL).mock(return_value=httpx.Response(200, text=html))
    ids = {post.id for post in GraviteeBlogExtractor().fetch(gravitee_config, client)}
    assert len(ids) == 6
    assert "ok" in ids
    assert "broken" not in ids


@respx.mock
def test_keeps_escaped_angle_brackets(gravitee_config, client):
    html = """
    <article class="ac-bloglatest-featured"><h3><a href="/blog/x">List&lt;T&gt; guide</a></h3>
    <time datetime="2026-12-01T00:00:00Z"></time><span class="ac-bloglatest-meta-category">&lt;T&gt;</span>
    <p class="ac-bloglatest-featured-description">Use &lt;T&gt;</p></article>
    """
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text=html))
    respx.get("https://www.gravitee.io/blog/x").mock(return_value=httpx.Response(404))
    (post,) = GraviteeBlogExtractor().fetch(gravitee_config, client)
    assert (post.title, post.summary, post.categories) == ("List<T> guide", "Use <T>", ["<T>"])
