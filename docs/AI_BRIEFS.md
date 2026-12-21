# Weekly summaries in Korean and English

Phase 6B proposal. Keep the dashboard, source links and both public JSON formats unchanged.

**Local scope for Phase 6C.** Use deterministic templates for every real edition. Only a separate, explicit owner trial may send a fixed synthetic example. Never send real figures, release text or links. The proposed scheduled exchange below remains disabled.

## What readers would see

**7–13 December 2026** · [BNM noon rates](https://data.gov.my/data-catalogue/exchangerates_daily_1200), 4–11 December · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

| | Change per A$1 | [RBA decision](https://www.rba.gov.au/media-releases/2026/mr-26-33.html) · Source: RBA 2026 |
| --- | --- | --- |
| 한국어 | −5.22원 (호주 달러 −15.49원, 원화 +10.27원) | 12월 8일 호주중앙은행은 기준금리 목표치를 4.85%로 동결했다. |
| English | −₩5.22 (AUD −₩15.49, KRW +₩10.27) | On 8 December, the RBA held its cash rate target at 4.85%. |

[Python](../scripts/analysis.py) calculates the move and contributions separately using the edition’s two unrounded observations. The evidence gives no reason to attribute the move to the decision. Keep both Bank of Korea links for [national income, 9 December](https://www.bok.or.kr/portal/bbs/B0000501/view.do?nttId=11067596&menuNo=201264) and the [balance of payments, 8 December](https://www.bok.or.kr/portal/bbs/B0000501/view.do?nttId=11067545&menuNo=201264).

**Use a template here.** A single hold needs no model. For more varied releases, a model could select and combine related indicators in a short sentence. Use it only if both versions can be verified and improve on the template.

**Empty case.** If every release is link-only or arrived after the cut-off, return `{"items":[]}` locally. Keep the period and dated links. Make zero requests.

## Which facts qualify

1. Require a completed Monday–Sunday in Perth, `complete` coverage and two distinct BNM observations on or before the two Fridays. Use the latest for each. Exclude releases after the final observation at Malaysian noon. A holiday can move that cut-off to Thursday or earlier.
2. [Recheck each fact](EVIDENCE.md) against the edition and the issue available at cut-off. Match IDs, publisher, publication time, period, location, value, unit and revision. Exclude later corrections and ambiguous or unsupported figures.
3. Record permission for reuse and external processing separately. Keep unapproved material out of requests.

| Source | Permitted scope and open questions |
| --- | --- |
| [RBA §§3–5](https://www.rba.gov.au/copyright/) | Credit `Source: RBA [year]` without implying endorsement. Treat the target as §5 financial data. Exclude the §4 overnight rate and third-party material. Confirm external processing for the intended use before sending figures. |
| [ABS](https://www.abs.gov.au/website-privacy-copyright-and-disclaimer#copyright-and-creative-commons) | Use eligible ABS aggregates under CC BY 4.0. Credit the ABS, dated issue, table, period, access date and licence. Identify translations or changes. Exclude microdata, branding and third-party content. |
| [Bank of Korea](https://www.bok.or.kr/portal/main/contents.do?menuNo=200228) | Use deep links and our own labels. Both records have empty facts and no reference period. Require a permitted dataset with the release vintage or prior approval for other use. Send neither record. |

## Proposed exchange

Synthetic input for a revised figure. Python maps opaque IDs to sources and facts locally. Send only typed fields with controlled labels. Instruct the model to ignore instructions inside the delimited JSON. Exclude titles, prose, links, paths, digests, credentials, settings, personal amounts and FX calculations.

```json
{
  "week_start": "2026-12-14", "week_end": "2026-12-20",
  "sources": [{
    "id": "s7", "publisher": "ABS", "published_at": "2026-12-17T13:30:00+08:00",
    "reference_period": "2026-10",
    "facts": [{
      "id": "f4", "indicator": "employment_monthly_change", "value": "-4900",
      "unit": "people", "adjustment": "seasonally_adjusted", "revision": "revised"
    }]
  }]
}
```

Use this [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) format in `text.format`. Zero to three reported events are allowed.

```json
{
  "type": "json_schema", "name": "weekly_events", "strict": true,
  "schema": {
    "type": "object", "additionalProperties": false, "required": ["items"],
    "properties": {
      "items": {
        "type": "array", "minItems": 0, "maxItems": 3,
        "items": {
          "type": "object", "additionalProperties": false,
          "required": ["currency", "kind", "source_ids", "fact_ids", "summary_ko", "summary_en"],
          "properties": {
            "currency": {"type": "string", "enum": ["AUD", "KRW", "USD"]},
            "kind": {"type": "string", "enum": ["reported_fact"]},
            "source_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "fact_ids": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "summary_ko": {"type": "string"},
            "summary_en": {"type": "string"}
          }
        }
      }
    }
  }
}
```

One possible response to the synthetic input follows.

```json
{"items":[{
  "currency":"AUD", "kind":"reported_fact", "source_ids":["s7"], "fact_ids":["f4"],
  "summary_ko":"수정치에 따르면 2026년 10월 호주의 계절조정 취업자 수는 전월보다 4,900명 줄었다.",
  "summary_en":"Revised figures show Australia’s seasonally adjusted employment fell by 4,900 people from September to October 2026."
}]}
```

- Reject duplicate keys, extra fields, repeated events and unknown or repeated IDs. Each fact must belong to a cited source for the same event and currency.
- Match one sentence per language to approved patterns for identical facts. Check numbers, signs, units, periods, adjustments, revisions and policy direction. Reject added claims, causality, forecasts, advice, links, markup and secrets.
- If either meaning is uncertain, use approved wording or links. Resolve dates, credits and URLs locally. Label any future machine summaries and render with `textContent` and validated anchors.

## Cost and retention

After owner approval, use one foreground [Responses](https://developers.openai.com/api/docs/quickstart) request for both languages with the official Python SDK and [`gpt-6-luna`](https://developers.openai.com/api/docs/models/gpt-6-luna). Fix the endpoint to `https://api.openai.com/v1/responses`. Set `reasoning.effort = none`, `store = false`, no tools, a 20-second timeout, `max_retries = 0` and `max_output_tokens = 1600`. Trim whole events to fit 12,000 input tokens including instructions and schema. Recheck SDK support, model access and pricing first. Never switch models automatically.

At [standard prices](https://developers.openai.com/api/docs/pricing) on 20 December 2026, output costs US$0.50 per million tokens. Estimates assume both token limits, in US dollars before tax.

| Input billing | Per million input tokens | One request | 52 requests |
| --- | ---: | ---: | ---: |
| Uncached | $0.10 | $0.0020 | $0.1040 |
| All input billed as [default cache writes](https://developers.openai.com/api/docs/guides/prompt-caching) | $0.125 | $0.0023 | $0.1196 |

Budget without credits. [Pro eligibility](https://developers.openai.com/api/docs/guides/chatgpt-api-credits) requires an active paid subscription at least seven days old, ownership of both the subscription and API organisation, and matching email addresses. Only the owner checks eligibility or changes billing.

Even with storage off, [abuse monitoring logs](https://developers.openai.com/api/docs/guides/your-data) can retain content for up to 30 days by default, subject to exceptions. Encrypted prompt cache state can persist for up to 24 hours.

## Reuse and failure handling

Hash canonical JSON of the week, ordered eligible source and fact IDs, validated content and vintage, extractor and permissions versions, both dated observations at full precision, prompt and schema versions, and model. Check file digests separately. Later rates, check times and access dates alone leave this key unchanged. Revalidate and reuse matching editions, including empty results.

For the owner trial, reserve a single fixed slot in SQLite under `~/.local/state/fx-lens/`. Start with `BEGIN IMMEDIATE` and commit the pending reservation before sending. Release the write lock before the request. A new fingerprint, failure or interrupted run cannot reopen the slot. Store only minimal status. This protects one persistent installation.

For any future scheduled weeks, disable local calls. A separate Actions writer without inference access must reserve one run ID and attempt in durable storage. An existing reservation or storage failure blocks the call. After a crash or lost response, keep the week blocked pending owner review, even if inputs change. Save only validated results and safe status. Log only status and token counts.

Disabled generation, missing credentials, refusal, incomplete or invalid output, timeouts and HTTP 401, 403 or 429 leave the links intact. Never retry automatically or relabel an old edition. Daily rates and link publication proceed independently.

## Authentication boundaries

Only an explicit owner-run local test may call `scripts.fx_local.read_config()` for `~/.config/fx-lens/.env` (directory 700, file 600). Pass the key directly to the SDK. Tests, builds and page loads never read it.

For [GitHub federation](https://developers.openai.com/api/docs/guides/workload-identity-federation/github-actions), isolate `weekly-brief` in the main-only `fx-brief` environment. Require the exact repository, ref, schedule event, `15 23 * * 0` (Monday 07:15 Perth) and `vars.FX_WEEKLY_AI_ENABLED == 'true'`. Enforce all provider and service account checks together.

| Claim | Exact value |
| --- | --- |
| `iss` | `https://token.actions.githubusercontent.com` |
| `aud` | `https://api.openai.com/v1` |
| `repository` | `Dae-Y/fx-lens` |
| `repository_id` | `1502209193` (confirmed on 20 December, recheck before enabling) |
| `ref` | `refs/heads/main` |
| `workflow_ref` | `Dae-Y/fx-lens/.github/workflows/refresh.yml@refs/heads/main` |
| `environment` | `fx-brief` |
| `event_name` | `schedule` |

Grant only `contents: read` and `id-token: write`. Pin actions and dependencies. Set `persist-credentials: false`. Use [the agreed non-secret variables](../AGENTS.md#authentication) and exchange OIDC for a short-lived token in memory. Keep both tokens out of files, logs, outputs and caches. Never put a permanent key in GitHub, including Secrets.

Keep collection, writing, Pages and PRs outside this identity. Revalidate inputs before inference and outputs before persistence. If federation or durable reservations are unavailable, publish links alone.
