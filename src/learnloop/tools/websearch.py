"""Web search for the Planner's resource lane (author ask, 2026-08-02)."""
from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

logger = logging.getLogger(__name__)

_TAVILY_URL = "https://api.tavily.com/search"

_RESOURCE_MARKERS = (
    "resource", "resources", "link", "links", "url", "article", "articles",
    "tutorial", "tutorials", "documentation", "docs for", "reference for",
    "reading", "read up", "video", "videos", "course", "courses", "example project",
    "where can i learn", "where do i learn", "where to learn", "where can i find",
    "point me to", "send me some", "any good", "recommend",
)

_STOP_PREFIX = re.compile(
    r"^(?:can you|could you|please|hey|hi|i need|i want|we need|we want|give me|"
    r"send me|show me|find me|point me to|do you have|are there|is there|any|some|"
    r"more|good|useful|helpful|relevant)\s+",
    re.IGNORECASE)


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str = ""

    def to_dict(self) -> dict:
        return {"title": self.title, "url": self.url, "snippet": self.snippet}


def wants_resources(message: str) -> bool:
    """True when the learner explicitly asked for external material."""
    msg = (message or "").lower()
    return any(k in msg for k in _RESOURCE_MARKERS)


def build_query(message: str, *, project_title: str = "", language: str = "") -> str:
    """Turn a learner message into a search query, deterministically."""
    q = (message or "").strip()
    prev = None
    while q != prev:
        prev = q
        q = _STOP_PREFIX.sub("", q).strip()
    q = re.sub(r"\s{2,}", " ", q.strip(" ?.!,")).strip()
    if len(q) < 8 and project_title:
        q = project_title
    elif project_title and len(q) < 40:
        q = f"{q} {project_title}".strip()
    if language and language.lower() != "python" and language.lower() not in q.lower():
        q = f"{q} {language}"
    elif language and language.lower() == "python" and "python" not in q.lower():
        q = f"{q} python"
    return q[:380]


def search(query: str, *, api_key: str, max_results: int = 5,
           timeout: float = 8.0) -> list[SearchResult]:
    """Run one Tavily search. Returns ``[]`` on ANY failure, never raises."""
    query = (query or "").strip()
    if not query or not api_key:
        if not api_key:
            logger.info("web search skipped: no LEARNLOOP_TAVILY_API_KEY set")
        return []
    body = json.dumps({
        "query": query,
        "max_results": max(1, min(int(max_results or 5), 10)),
        "search_depth": "basic",
        "include_answer": False,
        "include_raw_content": False,
        "api_key": api_key,
    }).encode("utf-8")
    req = urllib.request.Request(
        _TAVILY_URL, data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {api_key}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if not 200 <= resp.status < 300:
                logger.warning("tavily returned status %s", resp.status)
                return []
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError) as exc:
        logger.warning("web search failed (%s): %s", type(exc).__name__, exc)
        return []

    out: list[SearchResult] = []
    for row in (data.get("results") or []):
        if not isinstance(row, dict):
            continue
        url = str(row.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        snippet = re.sub(r"\s+", " ", str(row.get("content") or "")).strip()[:400]
        out.append(SearchResult(title=str(row.get("title") or url)[:200],
                                url=url[:500], snippet=snippet))
    return out


def results_block(results: list[SearchResult], query: str = "") -> str:
    """Render results for the Planner's context."""
    if not results:
        return ""
    lines = [f"[WEB SEARCH RESULTS for {query!r}, retrieved just now]"]
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r.title}\n   {r.url}" + (f"\n   {r.snippet}" if r.snippet else ""))
    lines.append(
        "Use THESE results to answer. Give the learner the real URLs, written out in "
        "full so they can be clicked, and one line each on why that one is worth their "
        "time and what it covers. Do NOT add links from memory: if none of the above "
        "fits, say so rather than inventing one. Do not claim to have read past what "
        "is quoted here.\n[END WEB SEARCH RESULTS]")
    return "\n".join(lines)
