"""Public AWS page and server-owned sign-in errors in the static export."""
import pytest

pytest.importorskip("boto3")
pytest.importorskip("mangum")
from backend.wintershield.cloud import ROOT, welcome


def test_public_sign_in_and_guide():
    page = welcome()
    assert page.status_code == 200
    text = page.body.decode()
    for element in ('href="/auth/login"', 'href="/request"', 'id="guide"', 'class="motion-switch"'):
        assert element in text
    for file in ("winter-lake.webp", "places.webp"):
        assert (ROOT / "frontend/out" / file).is_file()
    assert 'name="ws-actor"' not in text


def test_public_login_error_is_escaped_and_announced():
    response = welcome("Cannot sign in <test> & retry", 401)
    assert response.status_code == 401
    assert b'<div class="gate-error" role="alert">Cannot sign in &lt;test&gt; &amp; retry</div>' in response.body
    assert b"<test>" not in response.body
