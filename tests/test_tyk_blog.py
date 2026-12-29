"""Tests for the Tyk HTML-scraping extractor."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
import respx

from feedsmith.exceptions import FetchError, ParseError
from feedsmith.extractors.tyk_blog import TykBlogExtractor


@respx.mock
def test_fetch_maps_cards(tyk_config, tyk_html, client):
    respx.get(tyk_config.url).mock(return_value=httpx.Response(200, text=tyk_html))
    posts = TykBlogExtractor().fetch(tyk_config, client)

    first = posts[0]
    slug = "ai-studio-is-going-open-source-and-why-the-ai-control-plane-must-be-extensible"
    assert first.id == slug
    assert first.title == "AI Studio is going Open Source (and why the AI Control Plane must be extensible)"
    assert first.url == f"https://tyk.io/blog/{slug}/"
    assert first.published == datetime(2026, 3, 12, tzinfo=UTC)
    assert first.summary is None
    assert first.author is None


@respx.mock
def test_repeated_card_is_deduplicated(tyk_config, tyk_html, client):
    respx.get(tyk_config.url).mock(return_value=httpx.Response(200, text=tyk_html))
    assert tyk_html.count("<article") == 4
    posts = TykBlogExtractor().fetch(tyk_config, client)
    assert len(posts) == 3
    assert len({post.url for post in posts}) == 3


@respx.mock
def test_http_error_raises_fetch_error(tyk_config, client):
    respx.get(tyk_config.url).mock(return_value=httpx.Response(503))
    with pytest.raises(FetchError):
        TykBlogExtractor().fetch(tyk_config, client)


@respx.mock
def test_no_cards_raises_parse_error(tyk_config, client):
    respx.get(tyk_config.url).mock(return_value=httpx.Response(200, text="<html>no cards</html>"))
    with pytest.raises(ParseError, match="No blog post cards"):
        TykBlogExtractor().fetch(tyk_config, client)


@pytest.mark.parametrize("date", ["", '<span class="elementor-post-date">Soon</span>'])
@respx.mock
def test_missing_or_bad_date_raises_parse_error(tyk_config, client, date):
    title = '<h3 class="elementor-post__title"><a href="/blog/x/">X</a></h3>'
    html = f'<article class="elementor-post">{title}{date}</article>'
    respx.get(tyk_config.url).mock(return_value=httpx.Response(200, text=html))
    with pytest.raises(ParseError):
        TykBlogExtractor().fetch(tyk_config, client)


@respx.mock
def test_keeps_escaped_angle_brackets(tyk_config, client):
    html = """
    <article class="elementor-post"><h3 class="elementor-post__title"><a href="/blog/x/">List&lt;T&gt; guide</a></h3>
    <span class="elementor-post-date">December 1, 2026</span></article>
    """
    respx.get(tyk_config.url).mock(return_value=httpx.Response(200, text=html))
    (post,) = TykBlogExtractor().fetch(tyk_config, client)
    assert post.title == "List<T> guide"
