"""Tests for the generic HTML cards extractor."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
import respx

from feedsmith.config import CardSelectors, FeedConfig, load_config
from feedsmith.exceptions import ConfigError, FetchError, ParseError
from feedsmith.extractors.html_cards import HtmlCardsExtractor

URL = "https://blog.test/posts"


@pytest.fixture
def cfg() -> FeedConfig:
    cards = CardSelectors(card="article", title="h3", date="time", summary="p")
    return FeedConfig(id="x", title="X", extractor="html_cards", url=URL, site_url=URL, cards=cards)


def _card(
    date: str = '<time datetime="2026-12-01">1 Dec</time>', title: str = "<h3>Hi</h3>", href: str = "/posts/hi/"
) -> str:
    return f'<article><a href="{href}">{title}</a>{date}<p>Short text</p></article>'


@pytest.mark.parametrize(
    ("feed_id", "count", "url", "published", "author", "categories"),
    [
        (
            "choreolabs",
            3,
            "https://choreolabs.com/blogs/top-five-trends-shaping-enterprise-ai-2027/",
            datetime(2026, 12, 16, tzinfo=UTC),
            "Choreo Labs Team",
            ["Corporate"],
        ),
        (
            "speakeasy",
            3,
            "https://www.speakeasy.com/blog/workload-authorization-grant-in-practice",
            datetime(2026, 12, 14, tzinfo=UTC),
            "Speakeasy Team",
            ["Product"],
        ),
        # The page repeats one post as a featured card and as a row.
        (
            "hookdeck",
            2,
            "https://hookdeck.com/blog/paddle-webhooks-subscription-lifecycle",
            datetime(2026, 11, 4, tzinfo=UTC),
            None,
            [],
        ),
        (
            "solo",
            3,
            "https://www.solo.io/blog/obo-with-enterprise-agent-substrate-kagent-agentgateway",
            datetime(2026, 12, 21, tzinfo=UTC),
            None,
            [],
        ),
    ],
)
@respx.mock
def test_bundled_selectors_match_recorded_pages(
    client, html_cards_pages, feed_id, count, url, published, author, categories
):
    cfg = load_config().get(feed_id)
    respx.get(cfg.url).mock(return_value=httpx.Response(200, text=html_cards_pages[feed_id]))
    posts = {post.url: post for post in HtmlCardsExtractor().fetch(cfg, client)}

    assert len(posts) == count
    post = posts[url]
    assert post.title
    assert post.published == published
    assert post.author == author
    assert post.categories == categories


@respx.mock
def test_maps_id_and_summary(cfg, client):
    respx.get(URL).mock(return_value=httpx.Response(200, text=_card()))
    (post,) = HtmlCardsExtractor().fetch(cfg, client)
    assert (post.id, post.url, post.summary) == ("hi", "https://blog.test/posts/hi/", "Short text")


@respx.mock
def test_keeps_escaped_angle_brackets(cfg, client):
    html = _card(title="<h3>List&lt;T&gt;\n  in   Java</h3>").replace("Short text", "&lt;T&gt;")
    respx.get(URL).mock(return_value=httpx.Response(200, text=html))
    (post,) = HtmlCardsExtractor().fetch(cfg, client)
    assert (post.title, post.summary) == ("List<T> in Java", "<T>")


@respx.mock
def test_relative_link_resolves_against_final_page_url(cfg, client):
    client.follow_redirects = True
    respx.get(URL).mock(return_value=httpx.Response(301, headers={"Location": f"{URL}/"}))
    respx.get(f"{URL}/").mock(return_value=httpx.Response(200, text=_card(href="hi/")))
    (post,) = HtmlCardsExtractor().fetch(cfg, client)
    assert post.url == "https://blog.test/posts/hi/"


@pytest.mark.parametrize(
    "html",
    [
        "<html></html>",
        _card(date=""),
        _card(date="<time>1 Dec</time>"),
        _card(title=""),
        _card(href=""),
        _card(href="  "),
        "<article><h3>Hi</h3><time datetime='2026-12-01'></time></article>",
    ],
)
@respx.mock
def test_unusable_page_raises_parse_error(cfg, client, html):
    respx.get(URL).mock(return_value=httpx.Response(200, text=html))
    with pytest.raises(ParseError):
        HtmlCardsExtractor().fetch(cfg, client)


@respx.mock
def test_http_error_raises_fetch_error(cfg, client):
    respx.get(URL).mock(return_value=httpx.Response(503))
    with pytest.raises(FetchError):
        HtmlCardsExtractor().fetch(cfg, client)


def test_missing_selectors_raise_config_error(cfg, client):
    with pytest.raises(ConfigError):
        HtmlCardsExtractor().fetch(cfg.model_copy(update={"cards": None}), client)
