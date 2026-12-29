import requests

import parse_svg_data


def test_get_legacy_session_sets_default_user_agent():
    session = parse_svg_data.get_legacy_session()
    assert session.headers["User-Agent"] == parse_svg_data.DEFAULT_USER_AGENT
    assert "python-requests" not in session.headers["User-Agent"].lower()


def test_get_legacy_session_accepts_custom_user_agent():
    custom_ua = "custom-monitor/1.0"
    session = parse_svg_data.get_legacy_session(user_agent=custom_ua)
    assert session.headers["User-Agent"] == custom_ua


def test_get_legacy_session_sends_user_agent_header():
    session = parse_svg_data.get_legacy_session()
    captured = {}

    def fake_send(prepared_request, **kwargs):
        captured["user_agent"] = prepared_request.headers.get("User-Agent")
        response = requests.Response()
        response.status_code = 200
        response.url = prepared_request.url
        response._content = b""
        return response

    session.adapters["https://"].send = fake_send
    session.get("https://example.com/test.svg", timeout=5)
    assert captured["user_agent"] == parse_svg_data.DEFAULT_USER_AGENT
