"""Tests for the Typer CLI boundary."""

from __future__ import annotations

import re
from pathlib import Path

import httpx
import respx
from typer.testing import CliRunner

from feedsmith.cli import app
from feedsmith.config import load_config

runner = CliRunner()


def test_version_flag():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert re.match(r"feedsmith \d+\.\d+\.\d+", result.stdout.strip())


def test_list_command():
    result = runner.invoke(app, ["list"])
    assert result.exit_code == 0
    assert "\t" not in result.stdout
    assert "boomi" in result.stdout
    assert "kong" in result.stdout
    lines = result.stdout.strip().splitlines()
    assert len(lines) > 0
    # Check that lines contain padded spacing between id, title, and extractor
    assert re.search(r"boomi\s+Boomi Blog\s+\(wordpress_api\)", result.stdout)
    assert re.search(r"oreilly\s+O'Reilly Media Books\s+\(oreilly_books, disabled\)", result.stdout)


def test_list_command_empty_config(tmp_path: Path):
    empty_cfg = tmp_path / "empty.yaml"
    empty_cfg.write_text("feeds: {}\n", encoding="utf-8")
    result = runner.invoke(app, ["list", "--config", str(empty_cfg)])
    assert result.exit_code == 0
    assert result.stdout.strip() == ""


@respx.mock
def test_generate_to_stdout(boomi_config, boomi_json):
    respx.get(boomi_config.url).mock(return_value=httpx.Response(200, text=boomi_json))
    result = runner.invoke(app, ["generate", "boomi"])
    assert result.exit_code == 0
    assert "<feed" in result.stdout


@respx.mock
def test_generate_to_file(boomi_config, boomi_json, tmp_path: Path):
    respx.get(boomi_config.url).mock(return_value=httpx.Response(200, text=boomi_json))
    out = tmp_path / "boomi.xml"
    result = runner.invoke(app, ["generate", "boomi", "-o", str(out)])
    assert result.exit_code == 0
    assert out.read_text(encoding="utf-8").startswith("<?xml")


def test_unknown_feed_exits_nonzero():
    result = runner.invoke(app, ["generate", "does-not-exist"])
    assert result.exit_code == 1


@respx.mock
def test_generate_disabled_feed_by_id(oreilly_config, oreilly_books_json):
    respx.get(oreilly_config.url).mock(return_value=httpx.Response(200, text=oreilly_books_json))
    result = runner.invoke(app, ["generate", "oreilly"])
    assert result.exit_code == 0
    assert "<feed" in result.stdout


@respx.mock
def test_generate_all(
    boomi_config,
    kong_config,
    bump_config,
    gravitee_config,
    tyk_config,
    treblle_config,
    books_config,
    boomi_json,
    kong_html,
    bump_html,
    gravitee_html,
    gravitee_article_html,
    tyk_html,
    treblle_json,
    google_books_json,
    html_cards_pages,
    tmp_path: Path,
):
    respx.get(boomi_config.url).mock(return_value=httpx.Response(200, text=boomi_json))
    respx.get(kong_config.url).mock(return_value=httpx.Response(200, text=kong_html))
    respx.get(bump_config.url).mock(return_value=httpx.Response(200, text=bump_html))
    respx.get(gravitee_config.url).mock(return_value=httpx.Response(200, text=gravitee_html))
    respx.get(url__startswith=f"{gravitee_config.url}/").mock(
        return_value=httpx.Response(200, text=gravitee_article_html)
    )
    # Celigo uses the same extractor and response shape as Boomi.
    respx.get("https://www.celigo.com/wp-json/wp/v2/blogs").mock(return_value=httpx.Response(200, text=boomi_json))
    respx.get(tyk_config.url).mock(return_value=httpx.Response(200, text=tyk_html))
    for feed_id, page in html_cards_pages.items():
        respx.get(load_config().get(feed_id).url).mock(return_value=httpx.Response(200, text=page))
    respx.get(treblle_config.url).mock(return_value=httpx.Response(200, text=treblle_json))
    # All books-* feeds share the Google Books URL; one mock covers them.
    respx.get(books_config.url).mock(return_value=httpx.Response(200, text=google_books_json))
    out_dir = tmp_path / "out"
    result = runner.invoke(app, ["generate-all", "-o", str(out_dir)])
    assert result.exit_code == 0
    assert (out_dir / "boomi.xml").exists()
    assert (out_dir / "kong.xml").exists()
    assert (out_dir / "bump.xml").exists()
    assert (out_dir / "celigo.xml").exists()
    assert (out_dir / "gravitee.xml").exists()
    assert (out_dir / "tyk.xml").exists()
    assert (out_dir / "treblle.xml").exists()
    for feed_id in html_cards_pages:
        assert (out_dir / f"{feed_id}.xml").exists()
    # oreilly is disabled in the bundled config; respx would fail on an unmocked fetch.
    assert not (out_dir / "oreilly.xml").exists()
    assert (out_dir / "books-mulesoft.xml").exists()


@respx.mock
def test_generate_all_exits_nonzero_when_every_feed_fails(tmp_path: Path):
    cfg = tmp_path / "feeds.yaml"
    cfg.write_text(
        "feeds:\n"
        "  boomi:\n"
        '    title: "Boomi Blog"\n'
        "    extractor: wordpress_api\n"
        '    url: "https://boomi.com/wp-json/wp/v2/blog"\n'
        '    site_url: "https://boomi.com/blog/"\n',
        encoding="utf-8",
    )
    respx.get("https://boomi.com/wp-json/wp/v2/blog").mock(return_value=httpx.Response(404))
    out_dir = tmp_path / "out"
    result = runner.invoke(app, ["generate-all", "-o", str(out_dir), "--config", str(cfg)])
    assert result.exit_code == 1
    assert not list(out_dir.glob("*.xml"))
