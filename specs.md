# 70/30 MSCI World / Emerging Markets Strategy

## Purpose

This specs document describes the investment rationale, data, portfolio rules,
backtest methodology, results, and limitations of the 70% MSCI World / 30%
MSCI Emerging Markets strategy. It is intended to support a clear and
reproducible presentation of the analysis.

## Strategy rationale

We chose a fixed 70% allocation to developed-market equities through URTH
(iShares MSCI World ETF) and 30% to emerging-market equities through EEM
(iShares MSCI Emerging Markets ETF). The objective is to reduce US
concentration relative to the broad global benchmark while keeping most of
the portfolio invested in developed markets. Annual rebalancing restores
the intended regional weights.

**The benchmark.** The iShares MSCI ACWI ETF covers both developed and
emerging markets. On November 25, 2026, its holdings included 88.9% developed
market equities and 10.7% emerging market equities as shares of total fund
NAV. The rest was about 0.3% before rounding. MSCI World, tracked by URTH,
covers developed markets and has a 0% emerging-market allocation. Our 30%
target is about 19 percentage points above the observed ACWI weight.

**The economic context.** Across the fixed 47-country roster, emerging
markets accounted for 38.8% of 2025 GDP in current US dollars and 57.2% of
GDP at purchasing power parity (PPP). The PPP measure adjusts for differences
in price levels across countries. Both measures describe economic production
and help explain why we wanted meaningful emerging-market exposure. The 30%
weight is a deliberate allocation choice, and the GDP analysis provides
context for that choice.

**The market-cap cross-check.** The World Bank and World Federation of
Exchanges report the market capitalization of listed domestic companies.
For 2025, we sum the reported values for the countries in each group and
divide the emerging-market subtotal by the combined total. Approximately
USD 39.4 trillion divided by USD 136.6 trillion gives 28.9%. Coverage is
23 of 24 emerging markets and 11 of 23 developed markets. Taiwan, France,
and the United Kingdom are among the missing observations. The percentage
describes only the covered countries, whereas ACWI uses the free
float-adjusted capitalization of eligible securities. We use this figure
as a secondary comparison. Its proximity to 30% does not establish an
appropriate allocation.

**What changes in the portfolio.** At the November 25, 2026 snapshot, US
equities account for 50.9% of the 70/30 portfolio, 64.8% of ACWI, and 72.7%
of URTH. Taiwan has an 8.1% weight in the portfolio versus 2.9% in ACWI.
Information technology remains a large exposure across all three
(30.4%, 28.5%, and 27.4%, respectively). The main difference is geographic.
Similar moves are consistent with the strategy and benchmark both holding
broad equity exposure. The snapshot illustrates the target allocation after
the backtest sample.

## Target investors and investment horizon

The strategy is designed for students and young working adults who want to
build wealth through regular contributions to the equity portion of a
diversified portfolio. It suits investors who can cover near-term spending
from other assets, have the capacity and willingness to absorb substantial
equity losses, and deliberately want more emerging-market exposure than a
broad market-weighted portfolio such as ACWI. URTH spreads the majority
allocation across developed markets, and EEM holds equities across emerging
markets. Annual rebalancing maintains the intended regional allocation over
time.

The intended investment horizon is at least 10 years. This is a planning
assumption based on the strategy's all-equity exposure and the investor's
ability to stay invested through prolonged downturns. Losses remain possible
even over that horizon. The rebalanced portfolio fell 33.50% from peak to
trough and had a beta of 1.01 against ACWI in the sample, indicating broad
equity-market sensitivity. Its historical CAGR of 9.84% also trailed ACWI's
10.74%, so investors who choose the emerging-market tilt need to be willing
to tolerate periods of benchmark underperformance.

Emerging-market holdings bring additional political, regulatory, liquidity,
and currency risks. The reported results are nominal and measured in USD.
Investors with spending needs in another currency also face exchange-rate
effects on realized purchasing power. EEA retail investors may face access
restrictions where a required Key Information Document is unavailable.
UCITS ETFs tracking the same regional indexes offer an implementation
alternative for those investors, with their own costs and realized returns.
[Interactive Brokers KID guidance](https://www.interactivebrokers.com/support/faq/content/730706561)

## Portfolio and benchmark rules

- **World allocation:** 70% URTH.
- **Emerging-markets allocation:** 30% EEM.
- **Rebalancing:** The primary strategy is reset to 70/30 at the final trading
  close of each completed calendar year. A 70/30 buy-and-hold portfolio is
  included to show the effect of allowing the weights to drift.
- **Benchmark:** ACWI is used as a broad, global, market-cap-weighted equity
  benchmark. A separate benchmark made from the same 70/30 ETFs and rebalanced
  on the same schedule would reproduce the strategy rather than provide an
  independent comparison.
- **Currency:** ETF prices, returns, and the benchmark comparison are in USD.

## Data and methodology

The backtest downloads adjusted daily closing prices from Yahoo Finance for
URTH, EEM, and ACWI. Adjusted prices are used as a proxy for total returns.
The date range is January 2015 through October 2026; the latest price in the
validated run is October 30, 2026. The 2026 calendar-year return is therefore
partial.

Daily simple returns are calculated from the adjusted prices. Portfolio
returns use the weights in place at the start of each daily interval. At each
scheduled year-end close, the day's return is recorded first. The portfolio
then resets to its 70/30 target for the following trading session. The reset
uses the calendar, the fixed target and weights observed at that close.
The simulation assumes execution at closing prices.

The primary Sharpe ratio uses the date-matched 3-month US Treasury yield,
FRED series DGS3MO. The annualized yield from the previous trading date is
converted into an approximate risk-free return over each price interval using
elapsed calendar days. The Sharpe ratio is the mean daily portfolio excess
return divided by its sample standard deviation, multiplied by the square
root of 252. A zero risk-free-rate Sharpe ratio is also reported as a
sensitivity check. DGS3MO provides a constant-maturity yield proxy.

The analysis reports cumulative return, CAGR, annualized arithmetic average
return, annualized volatility, Sharpe ratio, maximum drawdown, annualized
active return, tracking error, information ratio, alpha, and beta. The
arithmetic average return is the mean daily return multiplied by 252 and is
reported separately from geometric CAGR.

Alpha and beta are estimated from aligned daily excess returns using an OLS
market model against ACWI: portfolio excess return is regressed on ACWI excess
return, with both excess returns measured over the date-matched FRED DGS3MO
rate. Alpha is the daily intercept multiplied by 252; beta is the regression
slope and is not annualized. Alpha and beta are not shown for ACWI itself,
which is the reference portfolio. These estimates are sample-dependent and
are not forecasts.

Tracking error is the sample standard deviation of daily active returns
relative to ACWI, annualized using the square root of 252. The information
ratio divides the annualized arithmetic active return by tracking error.

The rolling market model compounds daily portfolio, ACWI and risk-free
returns into calendar-month returns and estimates the relationship between
portfolio and ACWI excess returns over trailing 60-month windows. Rolling
alpha is the monthly intercept multiplied by 12. Rolling beta is the slope.
The full-sample daily regression and the rolling monthly regressions use
different return frequencies and sample windows.

Visualizations include cumulative growth, drawdown, rolling volatility,
correlation, portfolio weights, calendar-year returns, and full-sample and
rolling market-model estimates for the rebalanced strategy.

## Sample verification

The backtest checks the download for the requested tickers, reports valid
date ranges and missing price counts for each ETF, and counts the dates
removed by the common-sample filter. It keeps only dates with an adjusted closing price for
all three ETFs so that the portfolio and benchmark use the same daily
intervals. In the verified Yahoo Finance download, URTH, EEM, and ACWI each
had valid prices on all 2,975 returned trading dates. The filter removed zero
dates, leaving 2,975 common trading days from January 2, 2015, through
October 30, 2026. These prices yielded 2,974 daily return observations.

## Historical results

The headline results for January 2, 2015, through October 30, 2026 include
the effect of fund expenses in ETF prices and exclude investor trading costs
and taxes.

- The annually rebalanced 70/30 portfolio had a CAGR of **9.84%**, annualized
  volatility of **17.38%**, maximum drawdown of **−33.50%**, and
  3-month-Treasury Sharpe ratio of **0.51**.
- The 70/30 buy-and-hold portfolio had a CAGR of **9.98%**, annualized
  volatility of **17.28%**, maximum drawdown of **−33.49%**, and
  3-month-Treasury Sharpe ratio of **0.51**.
- ACWI had a CAGR of **10.74%**, annualized volatility of **16.87%**, maximum
  drawdown of **−33.53%**, and 3-month-Treasury Sharpe ratio of **0.56**.

The annualized arithmetic average returns were **10.92%** for the rebalanced
70/30 portfolio, **11.03%** for buy-and-hold, and **11.65%** for ACWI. The
market-model estimates against ACWI were an annualized alpha of **−0.86%** and
beta of **1.01** for the rebalanced portfolio, and an annualized alpha of
**−0.73%** and beta of **1.01** for buy-and-hold. Alpha is the annualized daily
regression intercept; beta is not annualized. ACWI is the reference and is
therefore not assigned alpha or beta against itself.

The arithmetic average returns are higher than the corresponding CAGRs because
the arithmetic measure annualizes the average daily return without accounting
for compounding and volatility drag. The rebalanced portfolio's beta of 1.01
indicates approximately one-for-one historical sensitivity to ACWI's daily
excess returns. Its negative alpha of −0.86% per year indicates that its
average excess return fell short of what its estimated market exposure alone
would imply. Buy-and-hold shows a similar beta and a negative alpha of
−0.73% per year.

The rebalanced strategy's active return was −0.73% per year, with tracking
error of 3.15% and an information ratio of −0.23. The negative ratio reflects
the shortfall relative to ACWI per unit of variation in active returns. The
strategy beat ACWI in two of the eleven reported calendar-year periods
through 2025 (2017 and 2025) and in January–October 2026. Four distinct
peak-to-recovery drawdown episodes exceeded 20%, with troughs in 2016, 2018, 2020 and 2022. The 2020
drawdown of 33.50% recovered in August that year. The 27.47% drawdown that
bottomed in October 2022 took until March 2024 to recover. Rolling 60-month
beta ranged from about 0.96 to 1.04.

The 70/30 strategy had a lower CAGR and Sharpe ratio than ACWI and a negative
estimated alpha. A formal performance attribution would be required to
quantify the contribution of the regional allocation or other sources of
the shortfall.

## Monthly contributions

The savings illustration invests USD 100 at the first trading close of each
month, with each contribution split 70/30 between URTH and EEM. Existing
holdings stay invested and the full portfolio resets to the target weights at
year-end. The benchmark invests the same cash flows in ACWI on the same
dates. The illustration uses adjusted daily prices and values both portfolios
at the last trading close in the sample.

From January 2015 to October 2026, 142 deposits totalled USD 14,200. The
70/30 portfolio ended at approximately USD 29,216 and ACWI at USD 30,768,
before investor trading costs and taxes. The annualized money-weighted returns
(XIRR), which use the actual cash-flow dates, were 11.58% and 12.38%,
respectively. The lump-sum CAGR measures growth of a single initial
investment. The contribution schedule gives each deposit a different time in
the market. Contributions also leave accumulated savings exposed to losses.

The after-cost savings scenario keeps each monthly cash outflow at USD 100.
A 10-basis-point fee per dollar traded leaves about USD 99.90 to invest in
either account. The strategy also pays the same rate on the combined value
of purchases and sales when resetting to 70/30 at year-end. The traded value
uses the pre-cost account balance. The benchmark holds ACWI and pays the fee
on its monthly purchases. The after-cost ending balances were
**USD 29,179.66 for 70/30** and **USD 30,737.47 for ACWI**, with annualized
money-weighted returns of **11.56%** and **12.37%**, respectively.
Money-weighted returns use the full USD 100 deposits. Both ending balances
are marked to market before taxes and any final sale.

## Implementation and costs

At each annual reset, the calculation measures traded value as the sum of
the absolute changes in the two sleeve weights. Both the purchase and the
sale count as traded value. Average traded value per reset was 4.02% of the
portfolio, and the maximum was 9.50% at the 2021 reset. A 4.75% shift between
the sleeves at that reset produced the two trades.

A separate scenario charges 10 basis points per dollar traded at each
annual reset. Under this assumption, CAGR falls from 9.836% to 9.832%.
The lump-sum scenario covers year-end resets. The savings scenario above
also charges fees on new purchases. Both scenarios value the final holdings
before an exit trade, taxes and currency-conversion charges. Actual costs
depend on the investor's broker and may matter more for small individual
orders.

As of November 30, 2026, URTH and EEM report annual expense ratios of 0.24%
and 0.72%, giving a target-weighted ratio of 0.384%. ACWI's November 30
summary prospectus reports 0.30%. Historical ETF prices already reflect
ongoing fund expenses. The published ratios describe a point-in-time cost
comparison. [iShares URTH](https://www.ishares.com/us/products/239696/ishares-msci-world-etf-urth),
[iShares EEM](https://www.ishares.com/us/products/239637/ishares-msci-emerging-markets-etf-eem),
[ACWI SEC summary prospectus](https://www.sec.gov/Archives/edgar/data/1100663/000119312526481991/d337856d497k.htm)

The iShares Core MSCI World UCITS ETF (IE00B4L5Y983; 0.20%) and iShares MSCI
EM UCITS ETF (IE00B4L5YC18; 0.18%) have an illustrative target-weighted
expense ratio of 0.194%. The backtest uses the US-listed funds throughout.
[iShares World UCITS](https://www.ishares.com/uk/individual/en/products/251882/fund),
[iShares EM UCITS](https://www.ishares.com/uk/individual/en/products/251858/fund)

## Regional and sector exhibits

The notebook's regional-context analysis retrieves IMF DataMapper GDP series
(NGDPD and PPPGDP) and the World Bank WDI market-cap series
(CM.MKT.LCAP.CD) through public APIs. It uses a fixed 47-country roster
(23 MSCI World and 24 MSCI Emerging Markets countries) taken from the iShares
holdings snapshot dated November 25, 2026; those groups are held constant over
the 2015–2025 GDP trend. The API-based notebook analysis does not read local
CSV, Excel, or Python source files.

The notebook retrieves the November 25, 2026 holdings from the iShares API,
verifies the date for URTH, EEM, and ACWI and sums equity positions by country
of risk and sector. It compares the 70/30 target portfolio with ACWI and URTH
using percentages of total NAV. The comparison puts these allocations
alongside the IMF GDP and World Bank/WFE market capitalization shares. The
holdings cover a single date after the backtest period.

The IMF GDP comparison and the World Bank/WFE market-cap comparison are
calculated separately across the country groups; the 70/30 portfolio weights
are not applied to those GDP or market-cap totals. Recent IMF WEO observations
may include estimates. World Bank/WFE listed-company capitalization is not
equivalent to MSCI free-float-adjusted investable capitalization.

## Limitations

- Historical results do not predict future performance.
- The headline performance table excludes investor trading costs, taxes and
  cash flows. Separate scenarios illustrate rebalancing costs and monthly
  contributions.
- The fixed rule uses no future prices in the simulation. The GDP
  comparison, country roster and ETF selection are retrospective context
  for the backtest. The evidence cannot establish that the 30% target would
  have been chosen at inception.
- Historical ETF prices reflect actual holdings and changes over time.
  Selecting ETF vehicles that remain available today can introduce
  survivorship and selection effects.
- The 2026 result covers only the period through October 30.
- The current country and sector holdings snapshots should not be interpreted
  as historical exposures.
- The World Bank/WFE market-cap comparison has material country-coverage gaps.
- The 70/30 allocation is a fixed, GDP-informed choice, not a uniquely derived
  or optimized weight.

## Project files and reproduction

- [`world_em_backtest.ipynb`](./world_em_backtest.ipynb) contains the
  calculations, performance charts, regional comparisons, and dated holdings
  exposures.
- [`world_em_backtest.py`](./world_em_backtest.py) contains the main
  backtest entry point as a Python script.
- [`backtest_core.py`](./backtest_core.py) provides shared calculations for
  the script and application. The notebook runs independently in Colab.
- [`dashboard.py`](./dashboard.py) provides an interactive comparison using
  the same daily sample and FRED proxy by default.
- [`requirements.txt`](./requirements.txt) lists the dependencies for the
  Python backtest and Streamlit app.

Run the notebook from top to bottom in Google Colab or Jupyter. Its setup cell
installs `yfinance`. The notebook retrieves price, Treasury, GDP, market-cap,
and iShares holdings data online. To run the standalone backtest script
locally, install the requirements:

```bash
python -m pip install -r requirements.txt
python world_em_backtest.py
```

All notebook API downloads require an internet connection.
