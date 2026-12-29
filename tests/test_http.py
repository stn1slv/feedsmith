"""Tests for the shared HTTP client factory."""

from __future__ import annotations

import httpx
import pytest

from feedsmith import http


@pytest.mark.parametrize(
    ("proxies", "has_own_transport"),
    [
        ({}, True),
        ({"no": "localhost"}, True),
        ({"https": "http://proxy.test:3128"}, False),
        ({"all": "http://proxy.test:3128"}, False),
    ],
)
def test_transport_is_left_to_httpx_behind_a_proxy(monkeypatch, proxies, has_own_transport):
    # httpx reads the proxy environment only when it gets no transport.
    passed = {}
    monkeypatch.setattr(http, "getproxies", lambda: proxies)
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: passed.update(kwargs))
    http.build_client()
    assert (passed["transport"] is not None) is has_own_transport
