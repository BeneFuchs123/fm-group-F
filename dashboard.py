from datetime import date

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf


# Page and design

st.set_page_config(
    page_title="Emerging Markets Portfolio Lab",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        html {
            font-size: 18px;
        }

        div[data-testid="stMarkdownContainer"] p,
        div[data-testid="stMarkdownContainer"] li {
            font-size: 1.05rem;
            line-height: 1.55;
        }

        div[data-testid="stWidgetLabel"] p,
        div[data-testid="stCaptionContainer"] p {
            font-size: 0.95rem;
        }

        button[role="tab"] p {
            font-size: 1.08rem;
            font-weight: 600;
        }

        div[data-testid="stMetricValue"] {
            font-size: 1.85rem;
        }

        div[data-testid="stMarkdownContainer"] table {
            font-size: 1rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

WORLD_COLOR = "#22D3EE"
EM_COLOR = "#B388FF"
BENCHMARK_COLOR = "#FFAD66"
DEPOSIT_COLOR = "#94A3B8"

WORLD = "Developed Markets"
EM = "Emerging Markets"
BENCHMARK = "Global Benchmark"
PORTFOLIO = "Your Portfolio"
DEPOSITS = "Total Paid In"

ETF_NAMES = {
    "URTH": WORLD,
    "EEM": EM,
    "ACWI": BENCHMARK,
}

SERIES_COLORS = {
    PORTFOLIO: WORLD_COLOR,
    BENCHMARK: BENCHMARK_COLOR,
    DEPOSITS: DEPOSIT_COLOR,
}


# Market data

@st.cache_data(ttl=3600, show_spinner=False)
def load_monthly_prices(cutoff):
    tickers = list(ETF_NAMES)

    raw = yf.download(
        tickers,
        start="2012-01-01",
        end=cutoff,
        interval="1d",
        auto_adjust=True,
        progress=False,
        threads=False,
    )

    if raw.empty or "Close" not in raw.columns:
        raise ValueError("Yahoo Finance returned no adjusted closing prices.")

    prices = raw["Close"].reindex(columns=tickers).sort_index()
    prices = prices.dropna(how="all")

    if prices.empty:
        raise ValueError("No ETF price history is available.")

    # Use the same final trading date for all three ETFs each month.
    monthly = prices.groupby(prices.index.to_period("M")).tail(1).copy()
    monthly.index = monthly.index.to_period("M")

    common_months = monthly.dropna().index
    if common_months.empty:
        raise ValueError("The three ETFs have no common price history.")

    first_month = common_months[0]
    last_month = pd.Period(cutoff, freq="M") - 1
    expected = pd.period_range(first_month, last_month, freq="M")
    monthly = monthly.reindex(expected)

    if monthly.isna().any().any() or (monthly <= 0).any().any():
        raise ValueError("The common month-end price history is incomplete.")

    if len(monthly) < 13:
        raise ValueError("At least 13 monthly prices are needed for the backtest.")

    return monthly.rename(columns=ETF_NAMES)


# Portfolio calculations

def backtest(prices, world_weight):
    """Start at 1, allow weights to drift, rebalance after December returns."""
    target = np.array([world_weight, 1 - world_weight], dtype=float)
    holdings = target.copy()
    portfolio_values = [1.0]

    asset_returns = prices[[WORLD, EM]].pct_change().iloc[1:]

    for month, monthly_returns in asset_returns.iterrows():
        holdings *= 1 + monthly_returns.to_numpy()
        total = holdings.sum()
        portfolio_values.append(total)

        if month.month == 12:
            holdings = total * target

    return pd.DataFrame(
        {
            PORTFOLIO: portfolio_values,
            BENCHMARK: prices[BENCHMARK] / prices[BENCHMARK].iloc[0],
        },
        index=prices.index,
    )


def risk_metrics(values, benchmark_values, annual_rf):
    returns = values.pct_change().dropna()
    market = benchmark_values.pct_change().dropna()
    monthly_rf = (1 + annual_rf) ** (1 / 12) - 1

    excess = returns - monthly_rf
    market_excess = market - monthly_rf
    active = returns - market

    volatility = returns.std() * np.sqrt(12)
    tracking_error = active.std() * np.sqrt(12)
    market_variance = market_excess.var()

    beta = (
        excess.cov(market_excess) / market_variance
        if market_variance > 0 else np.nan
    )
    alpha = 12 * (excess.mean() - beta * market_excess.mean())

    return {
        "Annualized average return": 12 * returns.mean(),
        "Annualized volatility": volatility,
        "Sharpe ratio": (
            12 * excess.mean() / volatility if volatility > 0 else np.nan
        ),
        "Annualized alpha": alpha,
        "Beta": beta,
        "Information ratio": (
            12 * active.mean() / tracking_error
            if tracking_error > 0 else np.nan
        ),
        "Maximum drawdown": (values / values.cummax() - 1).min(),
    }


def savings_plan(index_values, initial, monthly):
    """Apply returns first and add each contribution at month-end."""
    returns = index_values[[PORTFOLIO, BENCHMARK]].pct_change().iloc[1:]
    balances = np.array([initial, initial], dtype=float)
    records = [(initial, initial, initial)]

    for n, period_returns in enumerate(returns.to_numpy(), start=1):
        balances = balances * (1 + period_returns) + monthly
        records.append((balances[0], balances[1], initial + n * monthly))

    return pd.DataFrame(
        records,
        index=index_values.index,
        columns=[PORTFOLIO, BENCHMARK, DEPOSITS],
    )


def projected_index(years, world_weight, world_rate, em_rate, benchmark_rate):
    """Generate a monthly scenario using effective annual return assumptions."""
    months = pd.period_range(
        start=pd.Period(date.today(), freq="M"),
        periods=years * 12 + 1,
        freq="M",
    )
    elapsed_years = np.arange(len(months)) / 12

    prices = pd.DataFrame(
        {
            WORLD: (1 + world_rate / 100) ** elapsed_years,
            EM: (1 + em_rate / 100) ** elapsed_years,
            BENCHMARK: (1 + benchmark_rate / 100) ** elapsed_years,
        },
        index=months,
    )
    return backtest(prices, world_weight)


# Charts

def line_chart(data, y_title):
    plot = data.copy()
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
            x=alt.X("Month:T", title=None),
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
                legend=alt.Legend(orient="bottom", title=None),
            ),
            tooltip=[
                alt.Tooltip("Month:T", format="%b %Y"),
                alt.Tooltip("Series:N", title="Investment"),
                alt.Tooltip("Value:Q", title=y_title, format=",.2f"),
            ],
        )
        .properties(height=400)
        .configure_axis(labelFontSize=15, titleFontSize=16, titlePadding=12)
        .configure_legend(labelFontSize=15, labelLimit=210, symbolSize=130)
    )
    st.altair_chart(chart, use_container_width=True)


def allocation_chart(world_pct, em_pct):
    allocation = pd.DataFrame(
        {"Market": [WORLD, EM], "Weight": [world_pct, em_pct]}
    )

    donut = (
        alt.Chart(allocation)
        .mark_arc(innerRadius=65)
        .encode(
            theta=alt.Theta("Weight:Q", stack=True),
            color=alt.Color(
                "Market:N",
                scale=alt.Scale(
                    domain=[WORLD, EM],
                    range=[WORLD_COLOR, EM_COLOR],
                ),
                legend=alt.Legend(
                    title=None,
                    orient="bottom",
                    direction="vertical",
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
    st.altair_chart(donut, use_container_width=True)


# Sidebar and navigation

st.title("Emerging Markets Portfolio Lab")

with st.sidebar:
    st.header("Portfolio settings")
    em_pct = st.slider("Emerging Markets weight (%)", 0, 100, 30)
    world_pct = 100 - em_pct
    world_weight = world_pct / 100

    st.write(
        f"**{world_pct}%** Developed Markets  \n"
        f"**{em_pct}%** Emerging Markets"
    )
    st.caption("Rebalanced each December.")

    st.divider()
    st.header("Risk assumptions")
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
        "This equity portfolio combines two exchange-traded funds (ETFs). "
        "One invests in developed markets and the other invests in emerging "
        "markets. The starting strategy allocates 70% to developed markets "
        "and 30% to emerging markets. Use the sidebar to explore a different mix."
    )

    st.subheader("What do the ETFs hold?")
    st.markdown(
        """
| Role | ETF | Markets and country examples |
|---|---|---|
| Developed Markets | **iShares MSCI World ETF** | Large and mid-sized companies in developed markets, including the United States, Japan, the United Kingdom, Canada and Germany. |
| Emerging Markets | **iShares MSCI Emerging Markets ETF** | Large and mid-sized companies in emerging markets, including Taiwan, China, India, South Korea and Brazil. |
| Global Benchmark | **iShares MSCI ACWI ETF** | Developed and emerging markets in one fund. Its index weights companies by free-float-adjusted market value, so the emerging markets share changes over time. |
"""
    )

    st.subheader("How annual rebalancing works")
    st.write(
        f"For every **100 USD** invested, the portfolio allocates "
        f"**{world_pct} USD to Developed Markets** and "
        f"**{em_pct} USD to Emerging Markets**. "
        "During the year, the weights change as the two ETFs earn different returns. "
        f"At the end of December, the portfolio rebalances to "
        f"**{world_pct}% Developed Markets** and **{em_pct}% Emerging Markets**."
    )

    st.caption(
        "Country names are examples of index coverage. "
        "Portfolio and benchmark values throughout the dashboard are shown in USD."
    )
    st.markdown(
        "[Developed markets fund](https://www.ishares.com/us/products/239696/) · "
        "[Emerging markets fund](https://www.ishares.com/us/products/239637/) · "
        "[Global benchmark fund](https://www.ishares.com/us/products/239600/)"
    )


# Load historical prices once. The projection also works without market data.

history = None
history_error = None
cutoff = date.today().replace(day=1).isoformat()

try:
    with st.spinner("Loading ETF prices…"):
        all_prices = load_monthly_prices(cutoff)
except Exception as error:
    history_error = f"Historical prices are currently unavailable. {error}"
else:
    with st.sidebar:
        st.divider()
        st.header("Historical period")
        choices = list(all_prices.index[:-12].astype(str))
        start = st.selectbox("Starting month", choices, index=0)

    history = backtest(all_prices.loc[start:], world_weight)


# 2. Backtest

with history_tab:
    st.header("Historical performance")
    left, right = st.columns([2, 3])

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
            f"One dollar invested at the end of **{history.index[0]}** was worth "
            f"**{history[PORTFOLIO].iloc[-1]:.2f} USD** in your portfolio and "
            f"**{history[BENCHMARK].iloc[-1]:.2f} USD** in the global benchmark "
            f"at the end of **{history.index[-1]}**."
        )
        st.caption(
            "Source: Yahoo Finance via yfinance. Monthly adjusted closing prices "
            "include dividend and split adjustments. The calculation assumes "
            "fractional holdings and excludes trading costs and investor taxes."
        )


# 3. Risk & return

with risk_tab:
    st.header("Risk & return")

    if history is None:
        st.warning(history_error)
    else:
        metrics = pd.DataFrame(
            {
                PORTFOLIO: risk_metrics(
                    history[PORTFOLIO], history[BENCHMARK], annual_rf
                ),
                BENCHMARK: risk_metrics(
                    history[BENCHMARK], history[BENCHMARK], annual_rf
                ),
            }
        )

        percentages = {
            "Annualized average return",
            "Annualized volatility",
            "Annualized alpha",
            "Maximum drawdown",
        }

        table = [
            "| Metric | Your Portfolio | Global Benchmark |",
            "|:---|---:|---:|",
        ]
        for metric, row in metrics.iterrows():
            fmt = "{:.2%}" if metric in percentages else "{:.2f}"
            values = [
                fmt.format(value) if pd.notna(value) else "—"
                for value in row
            ]
            table.append(f"| {metric} | {values[0]} | {values[1]} |")

        st.markdown("\n".join(table))
        st.caption(
            f"Based on {len(history) - 1} monthly returns, ending "
            f"{history.index[-1]}. Assumed annual risk-free rate: {annual_rf:.2%}."
        )

        with st.expander("How to read these metrics"):
            st.markdown(
                """
- **Annualized average return** is the average monthly return multiplied by 12.
- **Annualized volatility** measures how widely monthly returns fluctuated. It equals the sample standard deviation of monthly returns multiplied by √12.
- **Sharpe ratio** measures excess return per unit of total volatility.
- **Annualized alpha** is 12 times the monthly intercept from a regression of portfolio excess returns on benchmark excess returns. Positive alpha indicates historical outperformance after adjusting for beta.
- **Beta** measures the portfolio’s sensitivity to the global benchmark. A beta above 1 indicates greater sensitivity.
- **Information ratio** measures average outperformance relative to the benchmark per unit of tracking error. The benchmark’s own ratio is undefined because its tracking error against itself is zero.
- **Maximum drawdown** is the largest percentage fall from a prior month-end peak. Declines within a month can be larger.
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

    plan_index = None

    if mode == "Historical investment":
        if history is None:
            st.warning(history_error)
        else:
            plan_index = history
            st.write(
                f"What if you had invested **{initial:,.0f} USD** at the end of "
                f"**{history.index[0]}** and added **{monthly:,.0f} USD** at "
                f"each subsequent month-end through **{history.index[-1]}**?"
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

        years = retirement_age - investor_age
        plan_index = projected_index(
            years, world_weight, world_rate, em_rate, benchmark_rate
        )
        st.caption(
            f"Illustrative {years}-year projection using the annual returns "
            "entered above. Contributions are invested monthly. "
            "Values are nominal USD before investor taxes and trading costs."
        )

    if plan_index is not None:
        plan = savings_plan(plan_index, initial, monthly)
        final = plan.iloc[-1]

        a, b, c = st.columns(3)
        a.metric("Your portfolio", f"{final[PORTFOLIO]:,.0f} USD")
        b.metric("Global benchmark", f"{final[BENCHMARK]:,.0f} USD")
        c.metric("Total paid in", f"{final[DEPOSITS]:,.0f} USD")

        if len(plan) > 1:
            line_chart(plan, "Account value (USD)")
        else:
            st.info(
                "At the selected retirement age, the balance "
                "equals the initial investment."
            )

        st.caption(
            "Both investments receive the same deposits. Each deposit buys "
            "the portfolio at its prevailing weights. The annual rebalance "
            "restores the target allocation in December."
        )