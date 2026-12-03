import socket
import time

import pytest
from streamlit.testing.v1 import AppTest

import streamlit_datacircle as dc
from streamlit_datacircle import client

from conftest import APIS, BEST, FOUND, PROVIDER


def test_the_four_calls_ask_their_paths_and_parameters(stand_in):
    assert dc.list_apis() == APIS
    assert dc.best_plans("email-finder", limit=2) == BEST
    assert dc.search_plans(api="email-finder", query="get prospect", sort="price", limit=5, offset=10) == FOUND
    assert dc.provider("bright-data", plans="best") == PROVIDER
    asked = [(r["path"], r["query"]) for r in stand_in.requests]
    assert asked == [("/v1/apis", {}), ("/v1/apis/email-finder/best", {"limit": ["2"]}),
                     ("/v1/plans", {"api": ["email-finder"], "query": ["get prospect"], "sort": ["price"],
                                    "limit": ["5"], "offset": ["10"]}),
                     ("/v1/providers/bright-data", {"plans": ["best"]})]
    for request in stand_in.requests:
        assert request["headers"]["Accept-Encoding"] == "gzip"
        assert request["headers"]["User-Agent"] == f"streamlit-datacircle/{dc.__version__} (+https://datacircle.dev)"


def test_a_parameter_left_out_or_empty_is_not_sent(stand_in):
    dc.best_plans("email-finder")
    dc.search_plans(api="", query=None)
    assert [r["query"] for r in stand_in.requests] == [{}, {}]


def test_a_slug_is_quoted_in_its_path(stand_in):
    with pytest.raises(dc.DatacircleError):
        dc.best_plans("a/b c")
    assert stand_in.requests[0]["path"] == "/v1/apis/a%2Fb%20c/best"


def test_an_answer_is_kept_across_runs_and_asked_again_after_clear_cache(stand_in):
    at = AppTest.from_string('import streamlit_datacircle as dc\n'
                             'dc.best_plans("email-finder", limit=2)\n'
                             'dc.best_plans("email-finder", limit=2)\n', default_timeout=60).run()
    at.run()
    assert not at.exception and len(stand_in.calls("/apis/email-finder/best")) == 1
    AppTest.from_string('import streamlit_datacircle as dc\ndc.best_plans("email-finder", limit=3)\n').run()
    assert len(stand_in.calls("/apis/email-finder/best")) == 2
    AppTest.from_string('import streamlit_datacircle as dc\ndc.clear_cache()\ndc.best_plans("email-finder", limit=2)\n').run()
    assert len(stand_in.calls("/apis/email-finder/best")) == 3


def test_the_apis_404_is_raised_in_its_words_and_never_kept(stand_in):
    for _ in range(2):
        with pytest.raises(dc.DatacircleError) as raised:
            dc.best_plans("bright-data")
        assert (raised.value.status, raised.value.message) == (404, "no API has the slug bright-data")
        assert str(raised.value) == "no API has the slug bright-data"
        assert raised.value.body["slugs"] == ["email-finder", "linkedin-profile"]
        assert raised.value.retry_after is None
    assert len(stand_in.calls("/apis/bright-data/best")) == 2


def test_the_apis_400_is_raised_in_its_words(stand_in):
    stand_in.next["/v1/plans"] = [(400, {"error": "limit must be 1 or more and 50 or less"}, {})]
    with pytest.raises(dc.DatacircleError) as raised:
        dc.search_plans(limit=99)
    assert (raised.value.status, raised.value.message) == (400, "limit must be 1 or more and 50 or less")


def test_a_429_is_waited_for_once_on_its_retry_after(stand_in):
    stand_in.next["/v1/apis"] = [(429, {"error": "more than 60 calls in a minute"}, {"Retry-After": "1"})]
    started = time.monotonic()
    assert dc.list_apis() == APIS
    assert time.monotonic() - started >= 1
    assert len(stand_in.calls("/apis")) == 2


def test_a_second_429_is_raised_with_its_retry_after(stand_in):
    stand_in.next["/v1/apis"] = [(429, {"error": "more than 60 calls in a minute"}, {"Retry-After": "1"})] * 2
    with pytest.raises(dc.DatacircleError) as raised:
        dc.list_apis()
    assert (raised.value.status, raised.value.message, raised.value.retry_after) == (429, "more than 60 calls in a minute", "1")


def test_a_429_whose_wait_ends_past_the_timeout_is_raised_at_once(stand_in, monkeypatch):
    monkeypatch.setattr(client, "TIMEOUT", 5.0)
    stand_in.next["/v1/apis"] = [(429, {"error": "more than 60 calls in a minute"}, {"Retry-After": "30"})]
    started = time.monotonic()
    with pytest.raises(dc.DatacircleError) as raised:
        dc.list_apis()
    assert time.monotonic() - started < 3
    assert (raised.value.status, raised.value.retry_after) == (429, "30")
    assert len(stand_in.calls("/apis")) == 1


def test_a_failure_of_the_api_gives_its_status(stand_in):
    stand_in.next["/v1/apis"] = [(502, b"<html>Bad gateway</html>", {"Content-Type": "text/html"})]
    with pytest.raises(dc.DatacircleError) as raised:
        dc.list_apis()
    assert (raised.value.status, raised.value.message, raised.value.body) == (502, "datacircle: 502", None)


def test_an_api_that_cant_be_reached_gives_no_status(monkeypatch):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    monkeypatch.setattr(client, "BASE_URL", f"http://127.0.0.1:{port}/v1")
    with pytest.raises(dc.DatacircleError) as raised:
        dc.list_apis()
    assert raised.value.status is None and raised.value.message.startswith("datacircle: ")


def test_an_api_that_doesnt_answer_in_time_gives_no_status(monkeypatch):
    silent = socket.socket()
    silent.bind(("127.0.0.1", 0))
    silent.listen()
    monkeypatch.setattr(client, "BASE_URL", f"http://127.0.0.1:{silent.getsockname()[1]}/v1")
    monkeypatch.setattr(client, "TIMEOUT", 1.0)
    try:
        with pytest.raises(dc.DatacircleError) as raised:
            dc.list_apis()
    finally:
        silent.close()
    assert (raised.value.status, raised.value.message) == (None, "datacircle: no answer in 1 s")


@pytest.mark.parametrize("value, written", [(7.98, "$7.98"), (1250, "$1,250.00"), (0.0172, "$0.017"), (0.15, "$0.15"),
                                            (0.09996, "$0.10"), (0.0999, "$0.10"), (0.0994, "$0.099"), (0.000123, "$0.00012"),
                                            (0, "$0.00"), (None, None), ("", None), ("n/a", None)])
def test_dollars(value, written):
    assert dc.dollars(value) == written
