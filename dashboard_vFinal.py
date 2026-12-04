from datetime import date

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from backtest_core import (
    BENCHMARK_TICKER,
    EM_TICKER,
    END_DATE,
    START_DATE,
    TARGET_WEIGHTS,
    WORLD_TICKER,
    equity_curve_from_returns,
    load_prices,
    load_risk_free_returns,
    money_weighted_return,
    performance_metrics,
    rebalance_dates,
    simulate_portfolio,
)


# Page and design

# Accent colour of sliders, toggles and radio buttons (Emerging Markets red).
# Set here so no separate .streamlit/config.toml file is needed.
from streamlit import config as _st_config
_st_config.set_option("theme.primaryColor", "#C8102E")

st.set_page_config(
    page_title="Emerging Markets Portfolio Lab",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        html { font-size: 18px; }

        div[data-testid="stMarkdownContainer"] p,
        div[data-testid="stMarkdownContainer"] li {
            font-size: 1.05rem;
            line-height: 1.55;
        }

        button[role="tab"] p {
            font-size: 1.08rem;
            font-weight: 600;
        }

        div[data-testid="stMetricValue"] {
            font-size: 1.85rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

WORLD = "Developed Markets"
EM = "Emerging Markets"
BENCHMARK = "Global Benchmark"
PORTFOLIO = "Your Portfolio"
DEPOSITS = "Total Paid In"

WORLD_COLOR = "#1B1B1B"
EM_COLOR = "#C8102E"
BENCHMARK_COLOR = "#FFAD66"
DEPOSIT_COLOR = "#94A3B8"

SERIES_COLORS = {
    PORTFOLIO: WORLD_COLOR,
    BENCHMARK: BENCHMARK_COLOR,
    DEPOSITS: DEPOSIT_COLOR,
}

FRED_RATE_MODE = "3-month US Treasury (FRED)"
CONSTANT_RATE_MODE = "Constant annual rate"


# Market data: same sample, sources and calculations as backtest_core.py

@st.cache_data(ttl=3600, show_spinner=False)
def historical_prices():
    return load_prices(START_DATE, END_DATE)


@st.cache_data(ttl=3600, show_spinner=False)
def historical_risk_free_returns(prices):
    return load_risk_free_returns(prices.index, START_DATE, END_DATE)


# Portfolio calculations

def annual_rebalanced_growth(prices, target_weights, fee_rate):
    """Growth of 1 USD, reset to target weights at each year-end close."""
    asset_returns = prices[target_weights.index].pct_change().iloc[1:]
    returns, _, _ = simulate_portfolio(
        asset_returns,
        target_weights,
        rebalance_annually=True,
        cost_per_traded_dollar=fee_rate,
    )
    return pd.DataFrame(
        {
            PORTFOLIO: equity_curve_from_returns(returns, prices.index[0]),
            BENCHMARK: prices[BENCHMARK_TICKER] / prices[BENCHMARK_TICKER].iloc[0],
        },
        index=prices.index,
    )


def historical_savings_plan(prices, target_weights, monthly, initial, fee_rate):
    """backtest_core.simulate_savings_plan with the same rebalancing cost as the backtest.

    Deposits are invested at the first trading close of each month (fee-free).
    At each year-end reset, both legs are sized against pre-cost value and the
    proportional cost is charged, as in simulate_portfolio.
    """
    tickers = [*target_weights.index, BENCHMARK_TICKER]
    allocation = np.r_[target_weights.to_numpy(), 1.0]
    holdings = np.zeros(len(tickers))
    asset_growth = 1 + prices[tickers].pct_change().fillna(0)
    month_starts = ~prices.index.to_period("M").duplicated()
    contributions = pd.Series(
        month_starts.astype(float) * monthly, index=prices.index,
        name="Contribution (USD)",
    )
    contributions.iloc[0] += initial
    reset_dates = set(rebalance_dates(prices.index))
    closing_balances = []

    for (day, growth), contribution in zip(asset_growth.iterrows(), contributions):
        holdings = holdings * growth.to_numpy() + contribution * allocation
        total = holdings[:-1].sum()
        if day in reset_dates and total > 0:
            turnover = np.abs(total * allocation[:-1] - holdings[:-1]).sum() / total
            total *= 1 - fee_rate * turnover
            holdings[:-1] = total * allocation[:-1]
        closing_balances.append((total, holdings[-1]))

    balances = pd.DataFrame(
        closing_balances, index=prices.index, columns=[PORTFOLIO, BENCHMARK]
    )
    balances[DEPOSITS] = contributions.cumsum()
    return balances, contributions


def projected_savings_plan(index_values, initial, monthly):
    """Invest the initial amount, then add equal deposits after each month's return."""
    returns = index_values[[PORTFOLIO, BENCHMARK]].pct_change().iloc[1:]
    balances = np.array([initial, initial], dtype=float)
    records = [(initial, initial, initial)]

    for n, monthly_returns in enumerate(returns.to_numpy(), start=1):
        balances = balances * (1 + monthly_returns) + monthly
        records.append((balances[0], balances[1], initial + n * monthly))

    return pd.DataFrame(
        records,
        index=index_values.index,
        columns=[PORTFOLIO, BENCHMARK, DEPOSITS],
    )


def projected_index(years, target_weights, world_rate, em_rate, benchmark_rate, fee_rate):
    """Generate monthly prices from the user's annual return assumptions."""
    months = pd.period_range(
        start=pd.Period(date.today(), freq="M"),
        periods=12 * years + 1,
        freq="M",
    )
    elapsed_years = np.arange(len(months)) / 12

    prices = pd.DataFrame(
        {
            WORLD_TICKER: (1 + world_rate / 100) ** elapsed_years,
            EM_TICKER: (1 + em_rate / 100) ** elapsed_years,
            BENCHMARK_TICKER: (1 + benchmark_rate / 100) ** elapsed_years,
        },
        index=months.to_timestamp(how="end").normalize(),
    )

    index_values = annual_rebalanced_growth(prices, target_weights, fee_rate)
    index_values.index = months
    return index_values


# Charts

def line_chart(data, y_title):
    plot = data.copy()
    is_projection = isinstance(plot.index, pd.PeriodIndex)
    if is_projection:
        plot.index = plot.index.to_timestamp(how="end").normalize()

    plot = plot.rename_axis("Month").reset_index().melt(
        id_vars="Month",
        var_name="Series",
        value_name="Value",
    )

    names = list(data.columns)
    chart = (
        alt.Chart(plot)
        .mark_line(strokeWidth=3.5)
        .encode(
            x=alt.X("Month:T", title=None, axis=alt.Axis(tickCount="year", format="%Y"),),
            y=alt.Y(
                "Value:Q",
                title=y_title,
                axis=alt.Axis(format="~s") if DEPOSITS in names else alt.Axis(),
            ),
            color=alt.Color(
                "Series:N",
                scale=alt.Scale(
                    domain=names,
                    range=[SERIES_COLORS[name] for name in names],
                ),
                legend=alt.Legend(title=None, orient="bottom"),
            ),
            tooltip=[
                alt.Tooltip("Month:T", title="Date", format="%b %Y" if is_projection else "%d %b %Y"),
                alt.Tooltip("Series:N", title="Investment"),
                alt.Tooltip("Value:Q", title=y_title, format=",.2f"),
            ],
        )
        .properties(height=400)
        .configure_axis(labelFontSize=15, titleFontSize=16, titlePadding=12)
        .configure_legend(labelFontSize=15, labelLimit=210, symbolSize=130)
    )

    # Daily history has about 3,000 rows per series, above Altair's default limit.
    with alt.data_transformers.enable("default", max_rows=None):
        st.altair_chart(chart, width="stretch")


def allocation_chart(world_pct, em_pct):
    allocation = pd.DataFrame({
        "Market": [WORLD, EM],
        "Weight": [world_pct, em_pct],
    })

    donut = (
        alt.Chart(allocation)
        .mark_arc(innerRadius=40, outerRadius=75)
        .encode(
            theta=alt.Theta("Weight:Q", stack=True),
            color=alt.Color(
                "Market:N",
                scale=alt.Scale(
                    domain=[WORLD, EM],
                    range=[WORLD_COLOR, EM_COLOR],
                ),
                legend=alt.Legend(
                    title=None, orient="bottom", direction="vertical"
                ),
            ),
            tooltip=[
                "Market:N",
                alt.Tooltip("Weight:Q", title="Weight (%)", format=".0f"),
            ],
        )
        .properties(height=300)
        .configure_legend(labelFontSize=16, labelLimit=220, symbolSize=140)
    )

    st.altair_chart(donut, width="stretch")


# Sidebar

st.title("Emerging Markets Portfolio Lab")

with st.sidebar:
    st.header("Portfolio settings")

    default_em_pct = round(TARGET_WEIGHTS[EM_TICKER] * 100)
    em_pct = st.slider("Emerging Markets weight (%)", 0, 100, default_em_pct)
    world_pct = 100 - em_pct
    target_weights = pd.Series(
        {WORLD_TICKER: world_pct / 100, EM_TICKER: em_pct / 100},
        dtype=float,
    )

    st.write(
        f"**{world_pct}%** Developed Markets  \n"
        f"**{em_pct}%** Emerging Markets"
    )
    st.caption("Rebalanced at the last trading close of each year.")

    fee_pct = st.slider(
        "Transaction cost per trade (%)",
        min_value=0.0,
        max_value=1.0,
        value=0.10,
        step=0.05,
        format="%.2f%%",
        help=(
            "Applied to purchases and sales during annual rebalancing. "
            "Initial investments and monthly contributions are fee-free."
        ),
    )
    fee_rate = fee_pct / 100

    st.divider()
    st.header("Risk assumptions")

    rate_mode = st.selectbox("Risk-free rate", [FRED_RATE_MODE, CONSTANT_RATE_MODE])
    annual_rf = None
    if rate_mode == CONSTANT_RATE_MODE:
        annual_rf = st.number_input(
            "Annual risk-free rate (%)",
            min_value=0.0,
            max_value=20.0,
            value=2.0,
            step=0.25,
            help="Constant USD rate used to calculate the Sharpe ratio and alpha.",
        ) / 100


overview, history_tab, risk_tab, savings_tab = st.tabs(
    ["Overview", "Backtest", "Risk & return", "Savings plan"]
)


# 1. Overview

with overview:
    st.header("The strategy")
    st.write(
        "This portfolio invests in equities across developed and emerging markets. "
        "The starting allocation is 70% developed markets and 30% emerging markets. "
        "Use the sidebar to change the allocation and compare it with a global "
        "equity benchmark."
    )

    st.subheader("What do the ETFs hold?")
    st.markdown(
        """
| Role | ETF | Markets and country examples |
|---|---|---|
| Developed Markets | **iShares MSCI World ETF** | Large and mid-sized companies in developed markets, including the United States, Japan, the United Kingdom, Canada and Germany. |
| Emerging Markets | **iShares MSCI Emerging Markets ETF** | Large and mid-sized companies in emerging markets, including Taiwan, China, India, South Korea and Brazil. |
| Global Benchmark | **iShares MSCI ACWI ETF** | Developed and emerging markets in one fund. Country weights follow free-float-adjusted market values. |
"""
    )

    st.subheader("How annual rebalancing works")
    st.write(
        f"For every **100 USD** invested initially, the portfolio allocates "
        f"**{world_pct} USD to Developed Markets** and **{em_pct} USD to "
        "Emerging Markets**. During the year, the weights move as the ETFs "
        "earn different returns. At the December close, the portfolio sells "
        "part of the overweight ETF and buys the other ETF to restore the target weights."
    )
    st.write(
        f"Your selected fee is **{fee_pct:.2f}% per trade**. It applies to the "
        "amount bought and sold during rebalancing. The benchmark holds one ETF "
        "throughout. Initial investments and monthly contributions are fee-free."
    )

    st.markdown(
        "[Developed markets fund](https://www.ishares.com/us/products/239696/) · "
        "[Emerging markets fund](https://www.ishares.com/us/products/239637/) · "
        "[Global benchmark fund](https://www.ishares.com/us/products/239600/)"
    )


# Load historical prices. The forward projection also works if the data source fails.

history = None
history_error = None

try:
    with st.spinner("Loading ETF prices…"):
        all_prices = historical_prices()
    if len(all_prices) < 3:
        raise ValueError("At least three common price dates are needed.")
except Exception as error:
    history_error = f"Historical prices are currently unavailable. {error}"
else:
    with st.sidebar:
        st.divider()
        st.header("Historical period")

        months = all_prices.index.to_period("M")
        choices = list(months.unique()[:-12].astype(str))
        start_month = st.selectbox("Starting month", choices, index=0)

    first_close = all_prices.index[months == pd.Period(start_month, freq="M")][0]
    selected_prices = all_prices.loc[first_close:]
    history = annual_rebalanced_growth(selected_prices, target_weights, fee_rate)


# 2. Backtest

with history_tab:
    st.header("Historical performance")
    left, right = st.columns([1, 3])

    with left:
        st.subheader("Target allocation")
        allocation_chart(world_pct, em_pct)

    with right:
        st.subheader("Growth of 1 USD")
        if history is None:
            st.warning(history_error)
        else:
            line_chart(history, "Value of 1 USD invested")

    if history is not None:
        st.write(
            f"One dollar invested at the close on **{history.index[0].date()}** was worth "
            f"**{history[PORTFOLIO].iloc[-1]:.2f} USD** in your portfolio and "
            f"**{history[BENCHMARK].iloc[-1]:.2f} USD** in the global benchmark "
            f"at the close on **{history.index[-1].date()}**."
        )

        st.caption(
            "Source: Yahoo Finance via yfinance. Daily adjusted closing prices "
            "include dividend and split adjustments. Fractional holdings assumed. "
            f"Portfolio values include a {fee_pct:.2f}% fee on each rebalancing "
            "purchase and sale. Investor taxes are excluded."
        )


# 3. Risk & return

with risk_tab:
    st.header("Risk & return")

    if history is None:
        st.warning(history_error)
    else:
        risk_free_returns = None
        if rate_mode == FRED_RATE_MODE:
            try:
                risk_free_returns = historical_risk_free_returns(all_prices)
            except Exception as error:
                st.warning(
                    f"FRED rate data are currently unavailable. {error} "
                    "Choose a constant annual rate in the sidebar instead."
                )
            rate_caption = "Risk-free rate: 3-month US Treasury yield (FRED DGS3MO)."
        else:
            calendar_days = history.index.to_series().diff().dt.days
            risk_free_returns = ((1 + annual_rf) ** (calendar_days / 365.25) - 1).dropna()
            rate_caption = f"Annual risk-free rate: {annual_rf:.2%}."

        if risk_free_returns is not None:
            metrics = pd.DataFrame({
                PORTFOLIO: performance_metrics(
                    history[PORTFOLIO], risk_free_returns, history[BENCHMARK]
                ),
                BENCHMARK: performance_metrics(history[BENCHMARK], risk_free_returns),
            })

            # (row in backtest_core, label shown, format)
            display_rows = [
                ("Annualized average return (arithmetic)", "Annualized average return", "{:.2%}"),
                ("Annualized volatility", "Annualized volatility", "{:.2%}"),
                ("Sharpe ratio (3-month Treasury)", "Sharpe ratio", "{:.2f}"),
                ("Alpha (annualized, vs. ACWI)", "Annualized alpha", "{:.2%}"),
                ("Beta (vs. ACWI)", "Beta", "{:.2f}"),
                ("Information ratio", "Information ratio", "{:.2f}"),
                ("Maximum drawdown", "Maximum drawdown", "{:.2%}"),
            ]

            table = [
                "| Metric | Your Portfolio | Global Benchmark |",
                "|:---|---:|---:|",
            ]

            for name, label, fmt in display_rows:
                values = [
                    fmt.format(value) if pd.notna(value) else "—"
                    for value in metrics.loc[name]
                ]
                table.append(f"| {label} | {values[0]} | {values[1]} |")

            st.markdown("\n".join(table))

            st.caption(
                f"Based on {len(history) - 1:,} daily returns ending "
                f"{history.index[-1].date()}. {rate_caption} "
                f"Rebalancing cost: {fee_pct:.2f}% per trade."
            )

        with st.expander("How to read these metrics"):
            st.markdown(
                """
- **Annualized average return** is the arithmetic average daily return multiplied by 252.
- **Annualized volatility** is the sample standard deviation of daily returns multiplied by √252.
- **Sharpe ratio** is the average daily excess return divided by its sample standard deviation, multiplied by √252.
- **Annualized alpha** is 252 times the daily intercept from a regression of portfolio excess returns on benchmark excess returns.
- **Beta** measures the portfolio’s sensitivity to benchmark excess returns.
- **Information ratio** measures average outperformance per unit of tracking error. Alpha, beta and the information ratio are not shown for the benchmark, which is the reference.
- **Maximum drawdown** is the largest decline from an earlier daily closing peak.
"""
            )


# 4. Savings plan

with savings_tab:
    st.header("Savings plan")

    mode = st.radio(
        "Choose a scenario",
        ["Historical investment", "Projection from today"],
        horizontal=True,
    )

    left, right = st.columns(2)

    initial = left.number_input(
        "Initial investment (USD)", min_value=0, value=10_000, step=500
    )
    monthly = right.number_input(
        "Monthly contribution (USD)", min_value=0, value=250, step=25
    )

    plan = None
    contributions = None

    if mode == "Historical investment":
        if history is None:
            st.warning(history_error)
        else:
            plan, contributions = historical_savings_plan(
                selected_prices, target_weights, monthly, initial, fee_rate
            )
            st.write(
                f"What if you had invested **{initial:,.0f} USD** at the close on "
                f"**{plan.index[0].date()}** and added **{monthly:,.0f} USD** at "
                f"the first trading close of each month through **{plan.index[-1].date()}**?"
            )

    else:
        left, right = st.columns(2)

        investor_age = left.slider("Investor age", 18, 80, 25)
        retirement_age = right.number_input(
            "Retirement age",
            min_value=investor_age,
            max_value=100,
            value=max(67, investor_age),
            step=1,
        )

        st.subheader("Assumed annual returns")
        a, b, c = st.columns(3)

        world_rate = a.number_input(
            "Developed Markets (%)", -50.0, 50.0, 6.0, 0.5
        )
        em_rate = b.number_input(
            "Emerging Markets (%)", -50.0, 50.0, 7.0, 0.5
        )
        benchmark_rate = c.number_input(
            "Global Benchmark (%)", -50.0, 50.0, 6.0, 0.5
        )

        years = int(retirement_age - investor_age)
        projection = projected_index(
            years, target_weights, world_rate, em_rate, benchmark_rate, fee_rate
        )
        plan = projected_savings_plan(projection, initial, monthly)

        st.caption(
            f"Illustrative {years}-year projection using the annual returns "
            "entered above. Values are nominal USD before investor taxes."
        )

    if plan is not None:
        final = plan.iloc[-1]

        a, b, c = st.columns(3)
        a.metric("Your portfolio", f"{final[PORTFOLIO]:,.0f} USD")
        b.metric("Global benchmark", f"{final[BENCHMARK]:,.0f} USD")
        c.metric("Total paid in", f"{final[DEPOSITS]:,.0f} USD")

        if contributions is not None:
            end_date = plan.index[-1]
            portfolio_mwr = money_weighted_return(contributions, end_date, final[PORTFOLIO])
            benchmark_mwr = money_weighted_return(contributions, end_date, final[BENCHMARK])
            if np.isfinite(portfolio_mwr) and np.isfinite(benchmark_mwr):
                st.caption(
                    f"Annualized money-weighted return: {portfolio_mwr:.2%} for your "
                    f"portfolio and {benchmark_mwr:.2%} for the global benchmark."
                )

        if len(plan) > 1:
            line_chart(plan, "Account value (USD)")
        else:
            st.info("At the selected retirement age, the balance equals the initial investment.")

        if mode == "Historical investment":
            st.caption(
                "Both investments receive the same deposits. Each deposit is split "
                f"{world_pct}% developed and {em_pct}% emerging, and the portfolio "
                "rebalances at the final trading close of each year. "
                f"The portfolio pays {fee_pct:.2f}% on each purchase and sale "
                "needed for the annual rebalance; deposits are fee-free."
            )
        else:
            st.caption(
                "Both investments receive the same deposits. Monthly contributions "
                "buy the portfolio at its prevailing weights. "
                f"The portfolio pays {fee_pct:.2f}% on each purchase and sale "
                "needed for the annual rebalance."
            )
