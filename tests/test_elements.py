import json
import math

from streamlit.testing.v1 import AppTest

CREDIT = "Scores and prices from [Datacircle](https://datacircle.dev)."


def app(body):
    return AppTest.from_string("import streamlit_datacircle as dc\n" + body, default_timeout=60).run()


def columns(dataframe):
    """The column config Streamlit sends the browser: each column's kind and its options."""
    return json.loads(dataframe.proto.columns)


def test_best_plans_table(stand_in):
    at = app('answer = dc.best_plans_table("email-finder", limit=2)\nimport streamlit as st\nst.text(answer["total"])')
    assert not at.exception and not at.error
    frame = at.dataframe[0].value
    assert list(frame.columns) == ["Rank", "Provider", "Plan", "Score", "$ per 1,000", "Page"]
    assert frame.iloc[0].tolist() == [1, "GetProspect", "Growth 50k", 84, "$7.98",
                                      "https://datacircle.dev/find-email-apis/getprospect/growth"]
    unranked = frame.iloc[1]
    assert unranked["Rank"] is not None and str(unranked["Rank"]) == "<NA>" and math.isnan(unranked["Score"])
    assert unranked["$ per 1,000"] == "$0.017"
    config = columns(at.dataframe[0])
    assert config["Page"]["type_config"] == {"type": "link", "display_text": "Plan page"}
    assert at.caption[0].value == ("Employee email: the 2 best of 5,503 plans by score out of 100 · "
                                   "[Every plan](https://datacircle.dev/email-finder-api-pricing) · " + CREDIT)
    assert at.text[0].value == "5503"
    assert [r["query"] for r in stand_in.calls("/apis/email-finder/best")] == [{"limit": ["2"]}]


def test_best_plans_table_shows_the_apis_error(stand_in):
    at = app('answer = dc.best_plans_table("bright-data")\nimport streamlit as st\nst.text(repr(answer))')
    assert not at.exception and not at.dataframe
    assert at.error[0].value == "no API has the slug bright-data"
    assert at.text[0].value == "None"


def test_plan_search_asks_what_its_inputs_say(stand_in):
    at = app('answer = dc.plan_search(api="Employee email", limit=5)')
    assert not at.exception and not at.error
    api, sort = at.selectbox
    assert (api.label, api.value, api.options) == ("API", "Employee email", ["Every API", "Employee email", "Employee profile"])
    assert (sort.label, sort.value, sort.options) == ("Sort by", "Score, best first", ["Score, best first", "Provider, A to Z",
                                                                                       "Price per 1,000, lowest first"])
    assert at.text_input[0].label == "Provider or plan name"
    assert list(at.dataframe[0].value.columns) == ["API", "Rank", "Provider", "Plan", "Score", "$ per 1,000", "Page"]
    assert at.dataframe[0].value.iloc[0]["Provider"] == "GetProspect"
    assert at.caption[0].value == "1 of 326 plans found · " + CREDIT
    at.text_input[0].input("  get prospect ").run()
    at.selectbox[1].set_value("Price per 1,000, lowest first").run()
    at.selectbox[0].set_value("Every API").run()
    assert [r["query"] for r in stand_in.calls("/plans")] == [
        {"api": ["email-finder"], "sort": ["score"], "limit": ["5"]},
        {"api": ["email-finder"], "query": ["get prospect"], "sort": ["score"], "limit": ["5"]},
        {"api": ["email-finder"], "query": ["get prospect"], "sort": ["price"], "limit": ["5"]},
        {"query": ["get prospect"], "sort": ["price"], "limit": ["5"]}]
    assert len(stand_in.calls("/apis")) == 1


def test_two_plan_searches_on_one_page(stand_in):
    at = app('dc.plan_search()\ndc.plan_search(api="linkedin-profile", key="second")')
    assert not at.exception
    assert [box.value for box in at.selectbox] == ["Every API", "Score, best first", "Employee profile", "Score, best first"]
    at.text_input[1].input("bright").run()
    assert stand_in.calls("/plans")[-1]["query"] == {"api": ["linkedin-profile"], "query": ["bright"], "sort": ["score"],
                                                     "limit": ["10"]}


def test_plan_search_shows_the_apis_error(stand_in):
    stand_in.next["/v1/apis"] = [(429, {"error": "more than 60 calls in a minute"}, {"Retry-After": "120"})]
    at = app('answer = dc.plan_search()\nimport streamlit as st\nst.text(repr(answer))')
    assert not at.exception and not at.selectbox
    assert at.error[0].value == "more than 60 calls in a minute"
    assert at.text[0].value == "None"


def test_provider_ranks(stand_in):
    at = app('answer = dc.provider_ranks("bright-data")\nimport streamlit as st\nst.text(answer["provider"])')
    assert not at.exception and not at.error
    frame = at.dataframe[0].value
    assert list(frame.columns) == ["API", "Rank", "Plans", "Best plan", "Score", "$ per 1,000", "Page"]
    assert frame.iloc[0].tolist() == ["Employee profile", 88, 4, "Pay as you go", 41.2, "$1.50",
                                      "https://datacircle.dev/linkedin-profile-apis/bright-data/pay-as-you-go"]
    assert frame.iloc[1]["Page"] == "https://datacircle.dev/website-contacts-api-pricing"
    assert at.caption[0].value == ("[Bright Data](https://brightdata.com) on 2 APIs, ranked on each among its providers "
                                   "by its best plan · " + CREDIT)
    assert at.text[0].value == "Bright Data"
    assert [r["query"] for r in stand_in.calls("/providers/bright-data")] == [{"plans": ["best"]}]


def test_provider_ranks_shows_the_apis_error(stand_in):
    at = app('dc.provider_ranks("nobody")')
    assert not at.exception and not at.dataframe
    assert at.error[0].value == "no provider has this slug"


def test_credit(stand_in):
    at = app("dc.credit()")
    assert at.caption[0].value == CREDIT
    assert not stand_in.requests
