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

The package has three ready-made Streamlit elements too. The elements show a table of an API's best plans, a plan search and a provider's ranks. The package caches each API answer for an hour with `st.cache_data`. All sessions of your app share the cache. The package works on Streamlit 1.30 or later, with Python 3.9 or later.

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

The table shows the five best plans to find a person's work email. Each row has a rank, a provider, a plan, a score out of 100 and a price per 1,000 emails. The last column links to the plan's page on datacircle.dev. Under the table, a line links to all plans for this API and to Datacircle.

The slug is the API name in the datacircle.dev page address: `email-finder` for https://datacircle.dev/email-finder-api-pricing. `dc.list_apis()` gives every slug.

## Add a plan search

```python
import streamlit_datacircle as dc

dc.plan_search(api="email-finder")
```

The search shows three inputs: the API, a provider or plan name, and the order. Sort the plans by score, by provider or by price per 1,000. Below the inputs, a table lists the first 10 matching plans. Leave out `api` to search every API. Give each search a different `key` to put two searches on one page.

## Show a provider's ranks

```python
import streamlit_datacircle as dc

dc.provider_ranks("bright-data")
```

The table lists the provider's APIs. For each API, the table gives the provider's rank among the API's providers. Two more columns show the provider's number of plans and best plan.

`best_plans_table()`, `plan_search()` and `provider_ranks()` return the Datacircle API's answer. After a failed call, `best_plans_table()`, `plan_search()` and `provider_ranks()` show the Datacircle API's error message, like "no API has the slug bright-data". After the error message, `best_plans_table()`, `plan_search()` and `provider_ranks()` return `None`.

## Make your own elements

```python
import streamlit as st
import streamlit_datacircle as dc

best = dc.best_plans("email-finder", limit=3)
for plan in best["plans"]:
    st.text(f"{plan['rank']}. {plan['provider']}, {plan['plan']}: {dc.dollars(plan['perThousand'])} per 1,000")
dc.credit()
```

`dc.dollars()` writes a price per 1,000 in the datacircle.dev style, as in `$7.98`. Prices below `$0.10` keep two significant digits, as in `$0.017`. `dc.credit()` adds a line with a link to https://datacircle.dev: "Scores and prices from Datacircle." Our data is under CC BY 4.0. Keep a link to datacircle.dev near our data in your app. The three ready-made elements in streamlit_datacircle add the credit line on their own.

## Errors

A failed call raises a `DatacircleError`.

```python
import streamlit as st
import streamlit_datacircle as dc

try:
    dc.best_plans("bright-data")
except dc.DatacircleError as error:
    st.text(f"{error.status} {error.message}")
```

`error.status` is the API's HTTP status. The API answers 400 for a parameter out of range and 404 for an unknown slug. The API answers 429 for more than 60 calls in a minute from your server. `error.status` is `None` when your server can't reach the API or gets no answer within 30 seconds. `error.message` is the API's message. `error.body` is the API's answer. On an unknown API slug, `error.body` holds the list of every API slug.

After a 429, the package waits for the API's wait time and tries once more. The package retries only for a wait of 30 seconds or less. On a 429, `error.retry_after` holds the API's wait in seconds.

## Cache

The package keeps each answer for an hour. The package keeps no failed call. Call `dc.clear_cache()` to ask the API again.

## Ask for less

`provider(slug)` gives every plan of the provider on each API. For a big provider, the answer is many megabytes. Pass `plans="best"` to get the provider's best plan on each API. Pass `plans="none"` to get the ranks alone. `provider_ranks()` asks for `plans="best"`.

## Links

- Datacircle: https://datacircle.dev
- The API's spec: https://api.datacircle.dev/v1/openapi.json
- The meaning of each key in a plan: https://datacircle.dev/fields

## License

MIT
