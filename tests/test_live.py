"""The live API, called as a user's app calls it: each function, each element, and each block of the README as written.
Run with DATACIRCLE_LIVE=1."""

import os
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import streamlit_datacircle as dc

pytestmark = pytest.mark.skipif(os.environ.get("DATACIRCLE_LIVE") != "1", reason="DATACIRCLE_LIVE=1 calls the live API")
README = Path(os.environ.get("DATACIRCLE_README", Path(__file__).parent.parent / "README.md")).read_text()
BLOCKS = re.findall(r"```python\n(.*?)```", README, re.S)


@pytest.fixture(autouse=True)
def fresh():
    dc.clear_cache()


def test_the_four_calls():
    apis = dc.list_apis()
    assert len(apis) > 100 and {"email-finder", "linkedin-profile"} <= {item["slug"] for item in apis}
    best = dc.best_plans("email-finder", limit=3)
    assert best["api"] == "Employee email" and [plan["rank"] for plan in best["plans"]] == [1, 2, 3]
    assert all(plan["page"].startswith("https://datacircle.dev/") for plan in best["plans"])
    found = dc.search_plans(api="email-finder", sort="price", limit=5)
    prices = [plan["perThousand"] for plan in found["plans"]]
    assert found["total"] > 5 and len(prices) == 5 and prices == sorted(prices)
    one = dc.provider("bright-data", plans="best")
    assert one["provider"] == "Bright Data" and all(len(item["plans"]) == 1 for item in one["apis"])
    with pytest.raises(dc.DatacircleError) as raised:
        dc.best_plans("bright-data")
    assert (raised.value.status, raised.value.message) == (404, "no API has the slug bright-data")
    assert "email-finder" in raised.value.body["slugs"]
    with pytest.raises(dc.DatacircleError) as raised:
        dc.search_plans(limit=99)
    assert (raised.value.status, raised.value.message) == (400, "limit must be 1 or more and 50 or less")


def test_the_elements():
    at = AppTest.from_string("import streamlit_datacircle as dc\n"
                             'dc.best_plans_table("email-finder", limit=3)\n'
                             'dc.plan_search(api="email-finder", limit=3)\n'
                             'dc.provider_ranks("bright-data")\n'
                             'dc.best_plans_table("bright-data")\n', default_timeout=120).run()
    assert not at.exception
    best, search, ranks = at.dataframe
    assert best.value["Rank"].tolist() == [1, 2, 3] and best.value["Page"].str.startswith("https://datacircle.dev/").all()
    assert len(search.value) == 3 and set(search.value["API"]) == {"Employee email"}
    assert len(ranks.value) > 10 and "Employee profile" in ranks.value["API"].tolist()
    assert at.error[0].value == "no API has the slug bright-data"
    assert at.caption[0].value.startswith("Employee email: the 3 best of ")
    assert all("[Datacircle](https://datacircle.dev)" in caption.value for caption in at.caption)
    at.text_input[0].input("getprospect").run()
    at.selectbox[1].set_value("Price per 1,000, lowest first").run()
    found = at.dataframe[1].value
    prices = [float(p.strip("$").replace(",", "")) for p in found["$ per 1,000"] if p]
    assert len(found) and set(found["Provider"]) == {"GetProspect"} and prices == sorted(prices)


def test_the_readmes_blocks():
    """Each block of the README, run as the app it is."""
    assert len(BLOCKS) == 5
    best, search, ranks, own, errors = (AppTest.from_string(block, default_timeout=120).run() for block in BLOCKS)
    for at in (best, search, ranks, own, errors):
        assert not at.exception, at.exception
    assert best.title[0].value == "Email finder APIs" and len(best.dataframe[0].value) == 5
    assert search.selectbox[0].value == "Employee email" and len(search.dataframe[0].value) == 10
    assert ranks.dataframe[0].value["API"].tolist()
    assert [line.value.split(".")[0] for line in own.text] == ["1", "2", "3"] and own.caption[0].value == (
        "Scores and prices from [Datacircle](https://datacircle.dev).")
    assert re.fullmatch(r"1\. .+, .+: \$[\d,.]+ per 1,000", own.text[0].value)
    assert errors.text[0].value == "404 no API has the slug bright-data"
