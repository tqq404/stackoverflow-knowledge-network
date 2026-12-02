"""A small client for the Stack Exchange API v2.3.

It pulls every question with at least one answer in a tag and date range, with the answers
embedded, so one request returns up to 100 questions and all their answers.

The API's rules it follows:
- `backoff`: when a response carries it, wait that many seconds before the next request.
- Deep paging: the date range is split into windows so no request goes past page 25.
- Quota: 300 requests a day without a key, 10,000 with one. The remaining quota is logged.
"""

from __future__ import annotations

import gzip
import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator

import requests

log = logging.getLogger(__name__)

API_ROOT = "https://api.stackexchange.com/2.3"
SITE = "stackoverflow"
PAGE_SIZE = 100
MAX_PAGE = 25

# Fields we ask for. `base=none` drops everything else, which keeps responses small.
FILTER_FIELDS = [
    ".backoff", ".has_more", ".items", ".quota_max", ".quota_remaining", ".error_id",
    ".error_message", ".error_name", ".total",
    "question.question_id", "question.title", "question.body", "question.tags",
    "question.creation_date", "question.score", "question.answer_count",
    "question.view_count", "question.accepted_answer_id", "question.is_answered",
    "question.owner", "question.answers", "question.link",
    "answer.answer_id", "answer.question_id", "answer.owner", "answer.score",
    "answer.is_accepted", "answer.creation_date",
    "shallow_user.user_id", "shallow_user.display_name", "shallow_user.reputation",
    "shallow_user.user_type",
]


class StackExchangeError(RuntimeError):
    pass


TEMPORARY_ERRORS = {500, 502, 503}


class _Temporary(Exception):
    def __init__(self, message: str, backoff: float = 0.0):
        super().__init__(message)
        self.backoff = backoff


class StackExchangeClient:
    def __init__(self, api_key: str = "", session: requests.Session | None = None,
                 sleep=time.sleep):
        self.api_key = api_key
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", "stackoverflow-knowledge-network/1.0")
        self._sleep = sleep
        self._wait_until = 0.0
        self.quota_remaining: int | None = None
        self.requests_made = 0

    def get(self, path: str, retries: int = 3, **params) -> dict:
        """One API request. Honours `backoff`, retries temporary failures, raises on the rest.

        Temporary: a connection error or timeout, an HTTP 5xx or 429 reply, and the API errors
        internal_error (500), throttle_violation (502, unless the daily quota is used up) and
        temporarily_unavailable (503). Anything else (a 4xx, a bad parameter) raises at once.
        Each retry waits the API's `backoff` if it sent one, else 5, 10, 20... seconds.
        """
        params.setdefault("site", SITE)
        if self.api_key:
            params["key"] = self.api_key
        for attempt in range(retries + 1):
            delay = self._wait_until - time.monotonic()
            if delay > 0:
                self._sleep(delay)
            try:
                return self._get_once(path, params)
            except _Temporary as exc:
                if attempt == retries:
                    raise StackExchangeError(f"gave up after {retries + 1} tries: {exc}") from exc
                wait = exc.backoff or 5 * 2 ** attempt
                log.warning("%s; retrying in %ss", exc, wait)
                self._wait_until = time.monotonic() + wait
        raise AssertionError("unreachable")

    def _get_once(self, path: str, params: dict) -> dict:
        try:
            response = self.session.get(f"{API_ROOT}{path}", params=params, timeout=60)
        except requests.RequestException as exc:
            raise _Temporary(f"request failed: {exc}") from exc
        self.requests_made += 1
        status = response.status_code
        temporary_status = status >= 500 or status == 429
        try:
            payload = response.json()
        except ValueError as exc:
            if temporary_status:
                raise _Temporary(f"HTTP {status}: not JSON") from exc
            raise StackExchangeError(f"HTTP {status}: not JSON") from exc
        backoff = float(payload.get("backoff", 0) or 0)
        self.quota_remaining = payload.get("quota_remaining", self.quota_remaining)
        if "error_id" in payload:
            message = (f"{payload.get('error_name')} ({payload['error_id']}): "
                       f"{payload.get('error_message')}")
            # A throttle with no quota left can't succeed by waiting a few seconds.
            if payload["error_id"] in TEMPORARY_ERRORS and self.quota_remaining != 0:
                raise _Temporary(message, backoff)
            raise StackExchangeError(message)
        if temporary_status:
            raise _Temporary(f"HTTP {status}", backoff)
        if status >= 400:
            raise StackExchangeError(f"HTTP {status}")
        # Be polite between requests even without a backoff: well under 30 requests a second.
        self._wait_until = time.monotonic() + max(backoff, 0.1)
        return payload

    def create_filter(self) -> str:
        payload = self.get("/filters/create", include=";".join(FILTER_FIELDS),
                           base="none", unsafe="false", site=None)
        return payload["items"][0]["filter"]

    def answered_questions(self, tag: str, start: datetime, end: datetime,
                           filter_id: str) -> Iterator[dict]:
        """Every question in `tag` created from `start` up to and including `end`, with 1+ answers."""
        params = dict(tagged=tag, answers=1, sort="creation", order="asc",
                      pagesize=PAGE_SIZE, filter=filter_id,
                      fromdate=int(start.timestamp()), todate=int(end.timestamp()))
        page = 1
        while True:
            if page > MAX_PAGE:
                raise StackExchangeError(
                    f"window {start:%Y-%m-%d}..{end:%Y-%m-%d} needs more than {MAX_PAGE} pages; "
                    "use smaller windows")
            payload = self.get("/search/advanced", page=page, **params)
            yield from payload.get("items", [])
            if not payload.get("has_more"):
                return
            page += 1


def month_windows(start: datetime, end: datetime, months: int) -> list[tuple[datetime, datetime]]:
    """Split [start, end-of-end-day] into windows of `months` calendar months (UTC)."""
    windows = []
    last = end.replace(hour=23, minute=59, second=59)
    cursor = start
    while cursor <= last:
        year, month = divmod(cursor.month - 1 + months, 12)
        nxt = cursor.replace(year=cursor.year + year, month=month + 1, day=1,
                             hour=0, minute=0, second=0)
        windows.append((cursor, min(nxt - timedelta(seconds=1), last)))
        cursor = nxt
    return windows


def fetch_to_jsonl(client: StackExchangeClient, tag: str, start: datetime, end: datetime,
                   out_path: Path, window_months: int = 3) -> int:
    """Download every answered question into a JSON-lines file. Returns the question count.

    Writes to a temporary file and renames it at the end, so a failed run never leaves a
    half-written file that looks complete.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.name + ".partial")
    filter_id = client.create_filter()
    seen: set[int] = set()
    opener = gzip.open if out_path.suffix == ".gz" else open
    with opener(tmp, "wt", encoding="utf-8") as fh:
        for w_start, w_end in month_windows(start, end, window_months):
            before = len(seen)
            for question in client.answered_questions(tag, w_start, w_end, filter_id):
                qid = question["question_id"]
                if qid in seen:  # windows don't overlap, but be safe
                    continue
                seen.add(qid)
                fh.write(json.dumps(question, ensure_ascii=False) + "\n")
            log.info("%s..%s: %d questions (quota left %s)", f"{w_start:%Y-%m-%d}",
                     f"{w_end:%Y-%m-%d}", len(seen) - before, client.quota_remaining)
    tmp.replace(out_path)
    return len(seen)


