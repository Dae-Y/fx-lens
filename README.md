# FX Lens

How many won would I get for A$1,000 today compared with six months ago? I built FX Lens to see the difference and work out how much came from each currency.

[Open the live dashboard](https://dae-y.github.io/fx-lens/) · [Download the daily rates](https://dae-y.github.io/fx-lens/data/public/rates.json)

Choose Korean or English and select **6M** to compare the first and last observations. You can also enter your own rate. If A$1 falls from ₩930 to ₩870, A$1,000 buys ₩60,000 less. Reference rates exclude bank margins and fees. Your amounts stay in your browser.

The bars show how much each currency added to or took away from the value of A$1 in won. Both currencies can strengthen together, so I measure each against the US dollar. The calculation can’t tell us why the market moved.

## Rates and weekly releases

FX Lens calculates cross-rates from Bank Negara Malaysia’s noon middle quotes for AUD, KRW and USD, published on [data.gov.my](https://data.gov.my/data-catalogue/exchangerates_daily_1200) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It checks for new observations at 5.15 pm on weekdays, Perth time. If a publication is late, the dashboard keeps the last available date.

At 7.15 am on Mondays, the dashboard looks back at the previous Monday to Sunday. It compares the last available rate on or before each Friday and links to up to three [official releases](docs/WEEKLY_SOURCES.md). Changing the chart range leaves that week in place.

Python templates describe each currency’s move and summarise verified RBA cash rate decisions and ABS labour figures in both languages. Bank of Korea announcements link directly to the source. The links still work if the summaries are unavailable.

## Try it locally

From the project root with Python 3.11 or later, run the offline demo with synthetic rates.

```bash
python3 -m scripts.build --demo
python3 -m scripts.build --demo --check
python3 -m http.server 8003 --bind 127.0.0.1 --directory dist
```

Open [the demo](http://127.0.0.1:8003/). The [setup guide](FX-LENS-SETUP.md) covers tests, calculations and [weekly previews](FX-LENS-SETUP.md#preview-weekly-releases).

[Local economic figures](docs/EVIDENCE.md) · [Bilingual weekly summaries](docs/WEEKLY_SUMMARY.md) · [Deployment and recovery](docs/FIRST_DEPLOYMENT.md) · [Development notes](docs/PROGRESS.md) · [MIT code licence](LICENSE)
