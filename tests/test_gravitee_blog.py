"""Tests for the Gravitee HTML-scraping extractor."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
import respx

from feedsmith.exceptions import FetchError, ParseError
from feedsmith.extractors.gravitee_blog import GraviteeBlogExtractor


@respx.mock
def test_fetch_maps_featured_article(gravitee_config, gravitee_html, client):
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text=gravitee_html))
    posts = GraviteeBlogExtractor().fetch(gravitee_config, client)

    assert len(posts) == 5
    first = posts[0]
    assert first.id == "gravitee-4-14-make-every-agent-accountable"
    assert first.title == "Gravitee 4.14: Make Every Agent Accountable"
    assert first.url == "https://www.gravitee.io/blog/gravitee-4-14-make-every-agent-accountable"
    assert first.published == datetime(2026, 12, 17, 15, 10, 49, 69000, tzinfo=UTC)
    assert first.summary is not None
    assert first.summary.startswith("Gravitee 4.14 answers four questions")
    assert first.categories == ["Platform Release"]
    assert first.author is None


@respx.mock
def test_fetch_maps_list_row(gravitee_config, gravitee_html, client):
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text=gravitee_html))
    row = GraviteeBlogExtractor().fetch(gravitee_config, client)[1]

    assert row.title == "REST API Management: The Developer's Guide for 2026"
    assert row.url == "https://www.gravitee.io/blog/rest-api-management"
    assert row.published == datetime(2026, 12, 16, tzinfo=UTC)
    assert row.categories == ["API Management"]
    assert row.summary is None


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
