from datetime import datetime, timedelta, timezone

import pytest
import requests

from knowledge_network.services.stackexchange import (StackExchangeClient, StackExchangeError,
                                                      month_windows)

UTC = timezone.utc


def test_month_windows_cover_the_range_without_gaps():
    start = datetime(2018, 1, 1, tzinfo=UTC)
    end = datetime(2026, 10, 31, tzinfo=UTC)
    windows = month_windows(start, end, 3)
    assert windows[0][0] == start
    assert windows[-1][1] == datetime(2026, 10, 31, 23, 59, 59, tzinfo=UTC)
    for (_, a_end), (b_start, _) in zip(windows, windows[1:]):
        assert b_start - a_end == timedelta(seconds=1)
    assert len(windows) == 36   # 8 years of quarters, then Jan-Mar, Apr-Jun, Jul-Sep, Oct 2026


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(self.status_code)


class FakeSession:
    """Each page is a payload, an exception to raise, or (status, payload)."""

    def __init__(self, pages):
        self.pages, self.calls, self.headers = list(pages), [], {}

    def get(self, url, params, timeout):
        self.calls.append(dict(params))
        page = self.pages.pop(0)
        if isinstance(page, requests.RequestException):
            raise page
        if isinstance(page, tuple):
            return FakeResponse(page[1], status=page[0])
        return FakeResponse(page)


def client_for(pages, sleeps=None):
    sleeps = [] if sleeps is None else sleeps
    return StackExchangeClient(session=FakeSession(pages), sleep=sleeps.append)


def test_paging_and_backoff():
    sleeps = []
    client = client_for([
        {"items": [{"question_id": 1}], "has_more": True, "backoff": 2, "quota_remaining": 9},
        {"items": [{"question_id": 2}], "has_more": False, "quota_remaining": 8},
    ], sleeps)
    start = datetime(2020, 1, 1, tzinfo=UTC)
    items = list(client.answered_questions("data-structures", start, start, "f"))
    assert [i["question_id"] for i in items] == [1, 2]
    calls = client.session.calls
    assert [c["page"] for c in calls] == [1, 2]
    assert calls[0]["answers"] == 1 and calls[0]["site"] == "stackoverflow"
    assert sleeps and sleeps[0] > 1.5           # waited for the backoff
    assert client.quota_remaining == 8 and client.requests_made == 2


def test_permanent_api_errors_raise():
    client = client_for([{"error_id": 400, "error_name": "bad_parameter",
                          "error_message": "no such tag"}])
    with pytest.raises(StackExchangeError, match="bad_parameter"):
        client.get("/search/advanced")


def test_temporary_errors_are_retried():
    sleeps = []
    client = client_for([
        {"error_id": 502, "error_name": "throttle_violation", "error_message": "slow down",
         "backoff": 7},
        (503, ValueError("not json")),
        requests.ConnectionError("reset"),
        (503, {"items": []}),
        {"items": [], "has_more": False},
    ], sleeps)
    assert client.get("/search/advanced", retries=4) == {"items": [], "has_more": False}
    assert len(client.session.calls) == 5
    assert sleeps[0] > 6                         # used the error's backoff


@pytest.mark.parametrize("page", [(404, ValueError("html page")), (400, {"items": []})])
def test_client_errors_are_not_retried(page):
    client = client_for([page])
    with pytest.raises(StackExchangeError, match="HTTP 4"):
        client.get("/search/advanced")
    assert len(client.session.calls) == 1


def test_throttle_with_no_quota_left_is_not_retried():
    client = client_for([{"error_id": 502, "error_name": "throttle_violation",
                          "error_message": "quota", "quota_remaining": 0}])
    with pytest.raises(StackExchangeError, match="throttle_violation"):
        client.get("/search/advanced")
    assert len(client.session.calls) == 1


def test_create_filter_sends_no_site():
    client = client_for([{"items": [{"filter": "abc"}]}])
    assert client.create_filter() == "abc"
    assert "site" not in {k for k, v in client.session.calls[0].items() if v is not None}


def test_gives_up_after_retries():
    client = client_for([requests.Timeout("t")] * 3)
    with pytest.raises(StackExchangeError, match="gave up after 3 tries"):
        client.get("/search/advanced", retries=2)
