"""The four calls of Datacircle's open API: find the best GTM APIs. The API needs no key: https://api.datacircle.dev/v1
(its spec: https://api.datacircle.dev/v1/openapi.json). More at https://datacircle.dev"""

import gzip
import http.client
import json
import socket
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlencode

import streamlit as st

BASE_URL = "https://api.datacircle.dev/v1"
VERSION = "0.1.1"
USER_AGENT = f"streamlit-datacircle/{VERSION} (+https://datacircle.dev)"
#: Seconds to wait for the API, the wait after a 429 too.
TIMEOUT = 30.0
#: Seconds st.cache_data keeps an answer.
TTL = 3600


class DatacircleError(Exception):
    """A call that failed: the API refused it (status 400, 404 or 429), failed, or didn't answer (status None)."""

    def __init__(self, message: str, status: Optional[int] = None, body: Optional[Dict[str, Any]] = None,
                 retry_after: Optional[str] = None) -> None:
        super().__init__(message)
        #: The API's own words, like "no API has the slug bright-data".
        self.message = message
        #: The API's HTTP status, None when it didn't answer.
        self.status = status
        #: The API's JSON answer, like {"error", "slugs"} for an unknown API.
        self.body = body
        #: The API's Retry-After on a 429, in seconds.
        self.retry_after = retry_after


def list_apis() -> List[Dict[str, Any]]:
    """GET /apis: every API on the sheet, in its order, with its slug, its counts and its best plan."""
    return _get("/apis")


def best_plans(slug: str, *, limit: Optional[int] = None) -> Dict[str, Any]:
    """GET /apis/{slug}/best: the API's plans, best first by score, each with its rank. limit: 1 to 50, 10 when None."""
    return _get(f"/apis/{quote(slug, safe='')}/best", {"limit": limit})


def search_plans(*, api: Optional[str] = None, query: Optional[str] = None, sort: Optional[str] = None,
                 limit: Optional[int] = None, offset: Optional[int] = None) -> Dict[str, Any]:
    """GET /plans: every plan, or an API's, or those whose provider or plan name holds every word of query.
    sort: score (the default), provider or price. limit: 1 to 50, 10 when None."""
    return _get("/plans", {"api": api, "query": query, "sort": sort, "limit": limit, "offset": offset})


def provider(slug: str, *, plans: Optional[str] = None) -> Dict[str, Any]:
    """GET /providers/{slug}: one provider on each API it sells, with its rank there. plans: all (the default),
    best (its best plan on each API alone) or none (the ranks alone): a big provider's every plan is megabytes."""
    return _get(f"/providers/{quote(slug, safe='')}", {"plans": plans})


def clear_cache() -> None:
    """Forgets every answer kept, so the next calls ask the API again."""
    _cached.clear()


def _get(path: str, params: Optional[Dict[str, Any]] = None) -> Any:
    query = urlencode([(key, str(value)) for key, value in (params or {}).items() if value is not None and value != ""])
    return _cached(BASE_URL.rstrip("/") + path + (f"?{query}" if query else ""))


@st.cache_data(ttl=TTL, max_entries=512, show_spinner=False)
def _cached(url: str) -> Any:
    # Kept for every session of the app: an error raised is never kept.
    return _call(url)


def _unpacked(raw: bytes, encoding: Optional[str]) -> bytes:
    # Some answers are over 10 MB whole: gzip is asked, and urllib leaves it to us to unpack.
    return gzip.decompress(raw) if (encoding or "").strip().lower() == "gzip" else raw


def _timed_out(error: BaseException) -> bool:
    return isinstance(getattr(error, "reason", error), (socket.timeout, TimeoutError))


def _call(url: str) -> Any:
    """The API's JSON answer when it is a 200. A 429 is waited for once, on the API's Retry-After, when the
    wait ends within TIMEOUT; else it is raised at once with its Retry-After."""
    request = urllib.request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "gzip",
                                                   "User-Agent": USER_AGENT})
    deadline = time.monotonic() + TIMEOUT
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=max(deadline - time.monotonic(), 0.1)) as answer:
                status, headers, raw = answer.status, answer.headers, answer.read()
        except urllib.error.HTTPError as error:
            status, headers = error.code, error.headers
            try:
                raw = error.read()
            except OSError:
                raw = b""
            finally:
                error.close()
        except (urllib.error.URLError, OSError, http.client.HTTPException) as error:
            if _timed_out(error):
                raise DatacircleError(f"datacircle: no answer in {TIMEOUT:g} s") from error
            raise DatacircleError(f"datacircle: {getattr(error, 'reason', None) or error}") from error
        try:
            raw = _unpacked(raw, headers.get("Content-Encoding"))
        except (OSError, EOFError) as error:
            raise DatacircleError("datacircle: an answer that won't unpack", status) from error
        if status != 429 or attempt == 1:
            break
        try:
            wait = int(headers.get("Retry-After", ""))
        except ValueError:
            wait = 60
        wait = wait if 1 <= wait <= 60 else 60
        if time.monotonic() + wait >= deadline:
            break
        time.sleep(wait)
    try:
        body = json.loads(raw)
    except ValueError:
        body = None
    if 400 <= status < 500:
        words = body.get("error") if isinstance(body, dict) else None
        raise DatacircleError(words if isinstance(words, str) and words else f"datacircle: {status}", status,
                              body if isinstance(body, dict) else None,
                              headers.get("Retry-After") if status == 429 else None)
    if status != 200 or body is None:
        raise DatacircleError(f"datacircle: {status}", status)
    return body
