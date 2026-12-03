"""Streamlit elements that show Datacircle's answers: an API's best plans, a plan search and a provider's ranks, each
with a line crediting https://datacircle.dev"""

from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

from .client import DatacircleError, best_plans, list_apis, provider, search_plans

CREDIT = "Scores and prices from [Datacircle](https://datacircle.dev)."
EVERY_API = "Every API"
SORTS = {"score": "Score, best first", "provider": "Provider, A to Z", "price": "Price per 1,000, lowest first"}
_PLAN_COLUMNS = ["Rank", "Provider", "Plan", "Score", "$ per 1,000", "Page"]


def dollars(value: Any) -> Optional[str]:
    """A price per 1,000 in dollars: $7.98, $1,250.00, two digits kept below $0.10 as $0.017, None for none."""
    if value is None or value == "":
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    if 0 < number < Decimal("0.1"):
        small = f"{number:.{1 - number.adjusted()}f}"
        if Decimal(small) < Decimal("0.1"):  # 0.09996 is $0.10, not $0.100
            return f"${small}"
    return f"${number:,.2f}"


def credit() -> None:
    """A line linking https://datacircle.dev: our data is under CC BY 4.0, and the credit goes beside it."""
    st.caption(CREDIT)


def _column_config() -> Dict[str, Any]:
    return {"Rank": st.column_config.NumberColumn("Rank", format="%d"),
            "Score": st.column_config.NumberColumn("Score", help="Out of 100"),
            "Page": st.column_config.LinkColumn("Page", display_text="Plan page")}


def _table(rows: List[Dict[str, Any]], columns: List[str]) -> None:
    frame = pd.DataFrame(rows, columns=columns)
    frame["Rank"] = frame["Rank"].astype("Int64")
    st.dataframe(frame, hide_index=True, column_config=_column_config())


def _plan_row(plan: Dict[str, Any]) -> Dict[str, Any]:
    return {"API": plan.get("api"), "Rank": plan.get("rank"), "Provider": plan.get("provider"), "Plan": plan.get("plan"),
            "Score": plan.get("score"), "$ per 1,000": dollars(plan.get("perThousand")), "Page": plan.get("page")}


def best_plans_table(slug: str, *, limit: int = 10) -> Optional[Dict[str, Any]]:
    """A table of an API's best plans, best first by score: each plan's rank, provider, plan, score out of 100, price
    per 1,000 and page on datacircle.dev. Gives the API's answer, or None after showing the API's error."""
    try:
        answer = best_plans(slug, limit=limit)
    except DatacircleError as error:
        st.error(error.message)
        return None
    _table([_plan_row(plan) for plan in answer["plans"]], _PLAN_COLUMNS)
    every = f" · [Every plan]({answer['sheetPage']})" if answer.get("sheetPage") else ""
    st.caption(f"{answer['api']}: the {len(answer['plans'])} best of {answer['total']:,} plans by score out of 100"
               f"{every} · {CREDIT}")
    return answer


def plan_search(*, api: Optional[str] = None, limit: int = 10, key: str = "datacircle_plan_search") -> Optional[Dict[str, Any]]:
    """A plan search: an API to pick (api, a slug or a name, picked first), a provider or plan name to type and an order,
    then a table of the plans found. key: a prefix for its widgets' keys, for two searches on one page. Gives the
    API's answer, or None after showing the API's error."""
    try:
        apis = list_apis()
    except DatacircleError as error:
        st.error(error.message)
        return None
    # The inputs hold the names they show, each API's unique on the sheet.
    slugs = {item["api"]: item["slug"] for item in apis}
    names = [EVERY_API] + list(slugs)
    wanted = (api or "").strip().lower()
    first = next((i for i, name in enumerate(names[1:], 1) if wanted in (slugs[name], name.lower())), 0)
    left, middle, right = st.columns(3)
    with left:
        chosen = st.selectbox("API", names, index=first, key=f"{key}_api")
    with middle:
        query = st.text_input("Provider or plan name", key=f"{key}_query")
    with right:
        order = st.selectbox("Sort by", list(SORTS.values()), key=f"{key}_sort")
    sort = next(sort for sort, label in SORTS.items() if label == order)
    try:
        answer = search_plans(api=slugs.get(chosen), query=query.strip() or None, sort=sort, limit=limit)
    except DatacircleError as error:
        st.error(error.message)
        return None
    _table([_plan_row(plan) for plan in answer["plans"]], ["API"] + _PLAN_COLUMNS)
    st.caption(f"{len(answer['plans'])} of {answer['total']:,} plans found · {CREDIT}")
    return answer


def provider_ranks(slug: str) -> Optional[Dict[str, Any]]:
    """A table of the APIs a provider sells: on each, the provider's rank among its providers, how many plans it has
    there, and its best plan with its score, price per 1,000 and page. Gives the API's answer, or None after showing
    the API's error."""
    try:
        answer = provider(slug, plans="best")
    except DatacircleError as error:
        st.error(error.message)
        return None
    rows = []
    for item in answer["apis"]:
        best = (item.get("plans") or [{}])[0]
        rows.append({"API": item.get("api"), "Rank": item.get("rank"), "Plans": item.get("planCount"),
                     "Best plan": best.get("plan"), "Score": best.get("score"),
                     "$ per 1,000": dollars(best.get("perThousand")), "Page": best.get("page") or item.get("sheetPage")})
    _table(rows, ["API", "Rank", "Plans", "Best plan", "Score", "$ per 1,000", "Page"])
    name = f"[{answer['provider']}]({answer['website']})" if answer.get("website") else answer["provider"]
    st.caption(f"{name} on {len(rows)} APIs, ranked on each among its providers by its best plan · {CREDIT}")
    return answer
