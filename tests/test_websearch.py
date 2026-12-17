"""The Planner's web search tool."""
from __future__ import annotations

import io
import json

import pytest

from learnloop.tools import websearch


class _FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.mark.parametrize("msg", [
    "I need more resources", "can you send me some links",
    "any good tutorials on dictionaries?", "where can i learn about recursion",
    "point me to the documentation", "recommend a course",
])
def test_resource_requests_are_detected(msg):
    assert websearch.wants_resources(msg)


@pytest.mark.parametrize("msg", [
    "my code is broken", "what is a for loop?", "i'm stuck on line 4",
    "can you explain closures", "", "are we right?",
])
def test_ordinary_messages_do_not_trigger_a_search(msg):
    """This spends real API quota, so the trigger stays narrow on purpose."""
    assert not websearch.wants_resources(msg)


def test_request_wrapper_is_stripped_from_the_query():
    q = websearch.build_query("can you please send me some tutorials on recursion")
    assert q.lower().startswith("tutorials on recursion")
    assert "can you" not in q.lower()


def test_bare_request_falls_back_to_the_project():
    q = websearch.build_query("any good links?", project_title="Weather dashboard")
    assert "Weather dashboard" in q


def test_language_is_added_when_missing():
    assert "java" in websearch.build_query("resources on inheritance", language="java").lower()
    assert websearch.build_query("python resources", language="python").lower().count("python") == 1


def test_query_is_length_capped():
    assert len(websearch.build_query("links " + "x" * 900)) <= 380


def test_no_api_key_returns_nothing_and_makes_no_request(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("no HTTP call may be made without a key")
    monkeypatch.setattr(websearch.urllib.request, "urlopen", _boom)
    assert websearch.search("anything", api_key="") == []


def test_empty_query_makes_no_request(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("no HTTP call may be made for an empty query")
    monkeypatch.setattr(websearch.urllib.request, "urlopen", _boom)
    assert websearch.search("   ", api_key="k") == []


def test_network_failure_is_swallowed(monkeypatch):
    def _fail(*a, **k):
        raise websearch.urllib.error.URLError("no route to host")
    monkeypatch.setattr(websearch.urllib.request, "urlopen", _fail)
    assert websearch.search("python", api_key="k") == []


def test_malformed_json_is_swallowed(monkeypatch):
    monkeypatch.setattr(websearch.urllib.request, "urlopen",
                        lambda *a, **k: _FakeResponse(b"<html>not json</html>"))
    assert websearch.search("python", api_key="k") == []


def test_results_are_parsed_and_non_http_urls_dropped(monkeypatch):
    payload = json.dumps({"results": [
        {"title": "Real Python", "url": "https://realpython.com/x", "content": "a  guide\nhere"},
        {"title": "bad", "url": "javascript:alert(1)", "content": "nope"},
        {"title": "no url"},
    ]}).encode()
    monkeypatch.setattr(websearch.urllib.request, "urlopen",
                        lambda *a, **k: _FakeResponse(payload))
    out = websearch.search("python", api_key="k")
    assert [r.url for r in out] == ["https://realpython.com/x"]
    assert out[0].snippet == "a guide here"


def test_max_results_is_clamped_into_the_request(monkeypatch):
    seen = {}

    def _capture(req, *a, **k):
        seen.update(json.loads(req.data.decode()))
        return _FakeResponse(b'{"results": []}')
    monkeypatch.setattr(websearch.urllib.request, "urlopen", _capture)
    websearch.search("python", api_key="k", max_results=99)
    assert seen["max_results"] == 10


def test_no_results_renders_nothing():
    assert websearch.results_block([]) == ""


def test_block_carries_the_real_urls_and_forbids_invented_ones():
    block = websearch.results_block(
        [websearch.SearchResult("Real Python", "https://realpython.com/x", "a guide")],
        "python lists")
    assert "https://realpython.com/x" in block
    assert "Do NOT add links from memory" in block
