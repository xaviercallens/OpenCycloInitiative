"""
Who may read the telemetry API from a browser.

The shipped configuration was allow_origins=["*"] with allow_credentials=True.
That looks like the harmless misconfiguration browsers reject, and it is not:
Starlette does not emit that pair, it REFLECTS the requesting origin alongside
allow-credentials: true, and browsers accept that. The effect is "any origin,
with credentials" -- exactly what the specification forbids spelling as "*".

These tests pin the configuration rather than the emitted headers, so they
need no HTTP client in CI. The reflection behaviour itself was measured
separately against this Starlette version; the measurement is recorded in
telemetry_api.WHY_NOT_STAR.
"""

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import telemetry_api as api                                  # noqa: E402

needs_fastapi = pytest.mark.skipif(
    not api.FASTAPI_AVAILABLE,
    reason="FastAPI is not installed, so telemetry_api builds no app")


def cors_kwargs():
    for mw in api.app.user_middleware:
        if mw.cls.__name__ == "CORSMiddleware":
            return dict(mw.kwargs)
    raise AssertionError("CORSMiddleware is not installed on the app")


# ──────────────────────────────────────────────
# The configuration
# ──────────────────────────────────────────────

@needs_fastapi
def test_credentials_are_not_allowed():
    """The single setting that stops Starlette reflecting the origin."""
    assert cors_kwargs()["allow_credentials"] is False


@needs_fastapi
def test_origins_are_an_explicit_list_not_a_wildcard():
    origins = cors_kwargs()["allow_origins"]
    assert "*" not in origins
    assert origins, "an empty allowlist would silently block the HUD too"


@needs_fastapi
def test_the_wildcard_and_credentials_pair_is_gone():
    """Together they were the defect; neither half may return alone either."""
    kwargs = cors_kwargs()
    assert not ("*" in kwargs["allow_origins"] and kwargs["allow_credentials"])


@needs_fastapi
def test_only_get_is_allowed():
    """Every route on this app is a GET; there is nothing to POST."""
    assert cors_kwargs()["allow_methods"] == ["GET"]


def test_the_null_origin_is_not_allowed():
    """A page opened from disk sends Origin: null -- and so does every
    sandboxed iframe, so allowing it would re-open this to any site that can
    embed one."""
    assert "null" not in api.ALLOWED_ORIGINS
    assert None not in api.ALLOWED_ORIGINS


def test_the_default_allowlist_is_local_only():
    for origin in api.ALLOWED_ORIGINS:
        assert origin.startswith("http://localhost") or \
            origin.startswith("http://127.0.0.1"), origin


def test_the_allowlist_is_overridable_for_a_real_deployment(monkeypatch):
    monkeypatch.setenv("OPENCYCLO_ALLOWED_ORIGINS",
                       "https://hud.example, https://ops.example ")
    reloaded = importlib.reload(api)
    try:
        assert reloaded.ALLOWED_ORIGINS == ["https://hud.example",
                                            "https://ops.example"]
    finally:
        monkeypatch.delenv("OPENCYCLO_ALLOWED_ORIGINS")
        importlib.reload(api)


def test_an_empty_override_does_not_produce_a_blank_origin(monkeypatch):
    """',,' must not become [''], which would be a meaningless allowlist."""
    monkeypatch.setenv("OPENCYCLO_ALLOWED_ORIGINS", " , ,")
    reloaded = importlib.reload(api)
    try:
        assert reloaded.ALLOWED_ORIGINS == []
    finally:
        monkeypatch.delenv("OPENCYCLO_ALLOWED_ORIGINS")
        importlib.reload(api)


# ──────────────────────────────────────────────
# The WebSocket, which CORS does not cover
# ──────────────────────────────────────────────

@needs_fastapi
def test_the_websocket_checks_origin_itself():
    """CORSMiddleware does nothing for a WebSocket route, so without this any
    page could open the stream and keep it open."""
    source = (Path(__file__).resolve().parent.parent / "telemetry_api.py"
              ).read_text()
    assert "websocket_origin_is_allowed" in source
    assert "ws.close(code=1008)" in source
    # The check must come BEFORE the handshake is accepted.
    close_at = source.index("ws.close(code=1008)")
    accept_at = source.index("await ws.accept()")
    assert close_at < accept_at


@needs_fastapi
def test_a_disallowed_browser_origin_is_refused():
    helper = _origin_helper()
    assert helper("https://evil.example") is False
    assert helper("http://localhost:9999") is False


@needs_fastapi
def test_an_allowed_origin_is_accepted():
    helper = _origin_helper()
    for origin in api.ALLOWED_ORIGINS:
        assert helper(origin) is True


@needs_fastapi
def test_a_client_with_no_origin_is_allowed():
    """Non-browser clients send none -- the Cyclo-Earth reality sync, a
    script, websocat. They are not the threat this addresses, which is a
    browser acting for another site."""
    assert _origin_helper()(None) is True


def _origin_helper():
    """The origin check. Defined under `if FASTAPI_AVAILABLE:` at module
    scope, so it is a module global rather than a closure variable."""
    assert hasattr(api, "websocket_origin_is_allowed"), \
        "the WebSocket origin check is missing"
    return api.websocket_origin_is_allowed


# ──────────────────────────────────────────────
# What this does NOT do
# ──────────────────────────────────────────────

def test_the_limits_are_written_down_rather_than_implied():
    """CORS is browser-side. The port is still open and unauthenticated, and
    saying so is part of the fix: a reader who thinks this hardened the API
    would be worse off than before."""
    note = api.WHY_NOT_STAR
    assert "enforced by the BROWSER" in note
    assert "not access control" in note
    assert "0.0.0.0:8420" in note
    assert "no authentication" in note
    assert "WebSockets are not subject to CORS" in note
