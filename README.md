# FX Lens

How many won would I get for A$1,000 today compared with six months ago? I built FX Lens to see the difference and work out how much came from each currency.

[Open the live dashboard](https://dae-y.github.io/fx-lens/) · [Download the daily rates](https://dae-y.github.io/fx-lens/data/public/rates.json)

Choose English or Korean, then select **6M** on the chart. The amount comparison uses the first and last observations in that range. You can also enter your own rate. If the rate falls from ₩930 to ₩870 per Australian dollar, A$1,000 buys ₩60,000 less. These are reference rates before bank margins and fees.

I use the US dollar as a common reference because the Australian dollar and the won can both strengthen at the same time. The two bars show how much each movement added to or subtracted from the value of A$1 in won. The maths alone can’t tell you why the market moved.

Below the amount comparison, [weekly economic releases](docs/WEEKLY_SOURCES.md) show up to three official announcements. Changing the chart range leaves the week alone. Scheduled collection is off by default.

## Where the rates come from

I started with the Reserve Bank of Australia’s rates, but it wasn’t clear whether I could republish them. I chose Bank Negara Malaysia because it publishes years of AUD, KRW and USD quotes in one free CSV. The [data.gov.my catalogue](https://data.gov.my/data-catalogue/exchangerates_daily_1200) lists the series under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

FX Lens calculates the cross-rates from BNM’s noon middle quotes. It skips days without observations. The Python pipeline builds a static site, so the chart and calculator run in your browser and your amounts stay there.

## Try it locally

From the project root with Python 3.11 or later, run the offline demo with synthetic rates.

```bash
python3 -m scripts.build --demo
python3 -m scripts.build --demo --check
python3 -m http.server 8003 --bind 127.0.0.1 --directory dist
```

Open [the demo](http://127.0.0.1:8003/). The [setup guide](FX-LENS-SETUP.md) covers tests, calculations and a separate [preview with real links](FX-LENS-SETUP.md#preview-weekly-releases).

[Local economic figures](docs/EVIDENCE.md) · [Bilingual weekly summaries](docs/WEEKLY_SUMMARY.md) · [Deployment and recovery](docs/FIRST_DEPLOYMENT.md) · [Development notes](docs/PROGRESS.md) · [MIT code licence](LICENSE)
