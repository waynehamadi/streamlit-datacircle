# streamlit-datacircle

Find the best GTM APIs. We benchmark all the GTM APIs and we put the results on our website. GTM means go-to-market. GTM APIs are the APIs sales and marketing teams use.

Our website: https://datacircle.dev

With this package, a Streamlit app calls the public Datacircle API at https://api.datacircle.dev/v1. You need no key and no account.

| Function | What the function gives | Call |
| --- | --- | --- |
| `list_apis()` | Every GTM API on Datacircle, with the API's slug, number of plans, number of providers and best plan | `GET /apis` |
| `best_plans(slug, limit=)` | One API's plans, best score out of 100 first. Each plan comes with a rank and a price per 1,000 calls | `GET /apis/{slug}/best` |
| `search_plans(api=, query=, sort=, limit=, offset=)` | Plans that match a provider or plan name, on all APIs or on one API. You can sort them by score, provider or price | `GET /plans` |
| `provider(slug, plans=)` | The APIs a provider sells, and the provider's rank on each API | `GET /providers/{slug}` |

The package has three elements too: a table of an API's best plans, a plan search and a provider's ranks. The package keeps each answer for an hour with `st.cache_data`, for every session of your app. The package works on Streamlit 1.30 or later, with Python 3.9 or later.

## Install

```bash
pip install streamlit-datacircle
```

## Show an API's best plans

```python
import streamlit as st
import streamlit_datacircle as dc

st.title("Email finder APIs")
dc.best_plans_table("email-finder", limit=5)
```

The table shows the five best plans to find a person's work email. Each row has a rank, a provider, a plan, a score out of 100, a price per 1,000 emails and a link to the plan's page on datacircle.dev. Under the table, a line links to the API's every plan and to Datacircle.

The slug is the API's name in the address of its page on datacircle.dev: `email-finder` for https://datacircle.dev/email-finder-api-pricing. `dc.list_apis()` gives every slug.

## Search the plans

```python
import streamlit_datacircle as dc

dc.plan_search(api="email-finder")
```

The search shows three inputs: the API, a provider or plan name, and the order. Pick the order by score, by provider or by price per 1,000. The table shows the first 10 plans found. Leave out `api` to search every API. To put two searches on one page, give each a `key`.

## Show a provider's ranks

```python
import streamlit_datacircle as dc

dc.provider_ranks("bright-data")
```

The table lists each API the provider sells. On each API, the table gives the provider's rank among the API's providers, the provider's number of plans and the provider's best plan.

Each element returns the API's answer. After a failed call, each element shows the API's message, like "no API has the slug bright-data", and returns `None`.

## Make your own elements

```python
import streamlit as st
import streamlit_datacircle as dc

best = dc.best_plans("email-finder", limit=3)
for plan in best["plans"]:
    st.text(f"{plan['rank']}. {plan['provider']}, {plan['plan']}: {dc.dollars(plan['perThousand'])} per 1,000")
dc.credit()
```

`dc.dollars()` writes a price per 1,000 as on datacircle.dev: $7.98, or $0.017 below $0.10. `dc.credit()` adds a line with a link to https://datacircle.dev: "Scores and prices from Datacircle." Our data is under CC BY 4.0. Keep a link to datacircle.dev near our data in your app. The three elements show the line by themselves.

## Errors

A function whose call fails raises a `DatacircleError`.

```python
import streamlit as st
import streamlit_datacircle as dc

try:
    dc.best_plans("bright-data")
except dc.DatacircleError as error:
    st.text(f"{error.status} {error.message}")
```

`error.status` is the API's HTTP status: 400 for a parameter out of range, 404 for an unknown slug, 429 for more than 60 calls in a minute from your server. `error.status` is `None` when the API can't be reached or doesn't answer within 30 seconds. `error.message` is the API's message. `error.body` is the API's answer. On an unknown API slug, `error.body` holds the list of every API slug. After a 429, the package waits once for the API's wait time and tries again, when the wait ends within the 30 seconds. Else `error.retry_after` holds the API's wait in seconds.

## Cache

The package keeps each answer for an hour. A failed call is never kept. Call `dc.clear_cache()` to ask the API again.

## Ask for less

`provider(slug)` gives every plan of the provider on each API. For a big provider, the answer is many megabytes. Pass `plans="best"` to get the provider's best plan on each API. Pass `plans="none"` to get the ranks alone. `provider_ranks()` asks for `plans="best"`.

## Links

- Datacircle: https://datacircle.dev
- The API's spec: https://api.datacircle.dev/v1/openapi.json
- The meaning of each key in a plan: https://datacircle.dev/fields

## License

MIT
