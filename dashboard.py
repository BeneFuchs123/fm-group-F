from datetime import date

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from backtest_core import (
    BENCHMARK_TICKER,
    COST_PER_TRADED_DOLLAR,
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
    simulate_portfolio,
    simulate_savings_plan,
)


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

SERIES_COLORS = {
    PORTFOLIO: WORLD_COLOR,
    BENCHMARK: BENCHMARK_COLOR,
    DEPOSITS: DEPOSIT_COLOR,
}


# Historical backtest, using the same inputs and calculations as the notebook

FRED_RATE_MODE = "3-month US Treasury (FRED)"
CONSTANT_RATE_MODE = "Constant annual rate"


@st.cache_data(ttl=3600, show_spinner=False)
def historical_prices():
    return load_prices(START_DATE, END_DATE)


@st.cache_data(ttl=3600, show_spinner=False)
def historical_risk_free_returns(prices):
    return load_risk_free_returns(prices.index, START_DATE, END_DATE)


def annual_rebalanced_growth(prices, target_weights):
    close_to_close_returns = prices[target_weights.index].pct_change().iloc[1:]
    returns, _, _ = simulate_portfolio(
        close_to_close_returns,
        target_weights,
        rebalance_annually=True,
    )
    return pd.DataFrame(
        {
            PORTFOLIO: equity_curve_from_returns(returns, prices.index[0]),
            BENCHMARK: prices[BENCHMARK_TICKER] / prices[BENCHMARK_TICKER].iloc[0],
        },
        index=prices.index,
    )


# Illustrative projection using user-supplied annual returns

def projected_savings_plan(index_values, initial, monthly):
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


def projected_index(years, target_weights, world_rate, em_rate, benchmark_rate):
    """Generate a monthly scenario using effective annual return assumptions."""
    months = pd.period_range(
        start=pd.Period(date.today(), freq="M"),
        periods=years * 12 + 1,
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
    index_values = annual_rebalanced_growth(prices, target_weights)
    index_values.index = months
    return index_values



# Charts

def line_chart(data, y_title):
    plot = data.copy()
    is_projection = isinstance(plot.index, pd.PeriodIndex)
    if is_projection:
        plot.index = plot.index.to_timestamp(how="end").normalize()
    plot = plot.rename_axis("Date").reset_index().melt(
        id_vars="Date",
        var_name="Series",
        value_name="Value",
    )
    names = list(data.columns)

    chart = (
        alt.Chart(plot)
        .mark_line(strokeWidth=3.5)
        .encode(
            x=alt.X("Date:T", title=None),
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
                alt.Tooltip("Date:T", format="%b %Y" if is_projection else "%d %b %Y"),
                alt.Tooltip("Series:N", title="Investment"),
                alt.Tooltip("Value:Q", title=y_title, format=",.2f"),
            ],
        )
        .properties(height=400)
        .configure_axis(labelFontSize=15, titleFontSize=16, titlePadding=12)
        .configure_legend(labelFontSize=15, labelLimit=210, symbolSize=130)
    )
    with alt.data_transformers.enable("default", max_rows=None):
        st.altair_chart(chart, width="stretch")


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
    st.altair_chart(donut, width="stretch")


# Sidebar and navigation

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

    st.divider()
    st.header("Risk assumptions")
    rate_mode = st.selectbox("Risk-free rate", [FRED_RATE_MODE, CONSTANT_RATE_MODE])
    if rate_mode == CONSTANT_RATE_MODE:
        annual_rf = st.number_input(
            "Annual risk-free rate (%)",
            min_value=0.0,
            max_value=20.0,
            value=2.0,
            step=0.25,
            help="Constant USD rate used for Sharpe, alpha, and beta.",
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


# The projection remains available when a historical source is unavailable.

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
        start = st.date_input(
            "Start date",
            value=all_prices.index[0].date(),
            min_value=all_prices.index[0].date(),
            max_value=all_prices.index[-3].date(),
            help="A non-trading date uses the next common closing price.",
        )

    selected_prices = all_prices.loc[pd.Timestamp(start):]
    history = annual_rebalanced_growth(selected_prices, target_weights)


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
            f"One dollar invested at the close on **{history.index[0].date()}** was worth "
            f"**{history[PORTFOLIO].iloc[-1]:.2f} USD** in your portfolio and "
            f"**{history[BENCHMARK].iloc[-1]:.2f} USD** in the global benchmark "
            f"at the close on **{history.index[-1].date()}**."
        )
        st.caption(
            "Source: Yahoo Finance via yfinance. Daily adjusted closing prices "
            "include dividend and split adjustments. The backtest assumes "
            "fractional holdings and excludes trading costs and investor taxes."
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
                st.warning(f"FRED rate data are currently unavailable. {error}")
            rate_caption = "Risk-free proxy: prior available FRED DGS3MO yield over each price interval."
        else:
            calendar_days = history.index.to_series().diff().dt.days
            risk_free_returns = ((1 + annual_rf) ** (calendar_days / 365.25) - 1).dropna()
            rate_caption = f"Assumed constant annual risk-free rate: {annual_rf:.2%}."

        if risk_free_returns is not None:
            metrics = pd.DataFrame(
                {
                    PORTFOLIO: performance_metrics(
                        history[PORTFOLIO], risk_free_returns, history[BENCHMARK]
                    ),
                    BENCHMARK: performance_metrics(history[BENCHMARK], risk_free_returns),
                }
            )

            table = [
                "| Metric | Your Portfolio | Global Benchmark |",
                "|:---|---:|---:|",
            ]
            display_rows = [
                ("Annualized average return (arithmetic)", "Annualized average return", "{:.2%}"),
                ("Annualized volatility", "Annualized volatility", "{:.2%}"),
                ("Sharpe ratio (3-month Treasury)", "Sharpe ratio", "{:.2f}"),
                ("Alpha (annualized, vs. ACWI)", "Annualized alpha", "{:.2%}"),
                ("Beta (vs. ACWI)", "Beta", "{:.2f}"),
                ("Information ratio", "Information ratio", "{:.2f}"),
                ("Maximum drawdown", "Maximum drawdown", "{:.2%}"),
            ]
            for name, label, fmt in display_rows:
                values = [
                    fmt.format(value) if pd.notna(value) else "—"
                    for value in metrics.loc[name]
                ]
                table.append(f"| {label} | {values[0]} | {values[1]} |")

            st.markdown("\n".join(table))
            st.caption(
                f"Based on {len(history) - 1:,} daily returns through "
                f"{history.index[-1].date()}. {rate_caption}"
            )

        with st.expander("How to read these metrics"):
            st.markdown(
                """
- **Annualized average return** is the average daily return multiplied by 252.
- **Annualized volatility** is the sample standard deviation of daily returns multiplied by √252.
- **Sharpe ratio** is average daily excess return divided by its sample standard deviation, multiplied by √252.
- **Annualized alpha** is 252 times the daily intercept from a regression of portfolio excess returns on benchmark excess returns.
- **Beta** measures the portfolio’s response to the benchmark’s excess return and is not annualized.
- **Information ratio** compares average return above the benchmark with the volatility of that difference.
- **Maximum drawdown** is the largest percentage decline from an earlier daily closing peak.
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
    if mode == "Historical investment":
        initial = left.number_input(
            "Additional initial investment (USD)", min_value=0, value=0, step=500
        )
        monthly = right.number_input(
            "Monthly contribution (USD)", min_value=0, value=100, step=25
        )
        include_trading_costs = st.checkbox("Include modeled trading costs", value=False)
    else:
        initial = left.number_input(
            "Initial investment (USD)", min_value=0, value=10_000, step=500
        )
        monthly = right.number_input(
            "Monthly contribution (USD)", min_value=0, value=250, step=25,
            key="projected_monthly_contribution",
        )

    plan = None
    account_value_label = "Account value (USD)"

    if mode == "Historical investment":
        if history is None:
            st.warning(history_error)
        else:
            plan, contributions = simulate_savings_plan(
                selected_prices,
                target_weights,
                monthly_contribution=monthly,
                initial_investment=initial,
                cost_per_traded_dollar=COST_PER_TRADED_DOLLAR if include_trading_costs else 0.0,
            )
            plan = plan.rename(
                columns={"Portfolio": PORTFOLIO, "ACWI": BENCHMARK, "Total paid in": DEPOSITS}
            )
            st.write(
                f"Invests **{monthly:,.0f} USD** at the first available closing price "
                f"of each month from **{plan.index[0].date()}** through "
                f"**{plan.index[-1].date()}**. Any additional initial investment is "
                "made with the first contribution."
            )
            st.caption(
                f"Each deposit is split {world_pct}% developed and {em_pct}% emerging. "
                "Both strategies receive the same deposits. The portfolio rebalances "
                "at the final trading close of each calendar year."
            )
            if include_trading_costs:
                account_value_label = "Account value after modeled fees (USD)"
                st.caption(
                    f"Balances are shown after a modeled fee of {COST_PER_TRADED_DOLLAR:.2%} "
                    "of the amount traded on purchases in both accounts and on both sides "
                    "of each year-end portfolio rebalance."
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
        projection = projected_index(
            years, target_weights, world_rate, em_rate, benchmark_rate
        )
        plan = projected_savings_plan(projection, initial, monthly)
        st.caption(
            f"Illustrative {years}-year projection using the annual returns "
            "entered above. Contributions are invested at each month-end at "
            "prevailing weights. Values are nominal USD before investor taxes "
            "and trading costs."
        )

    if plan is not None:
        final = plan.iloc[-1]

        a, b, c = st.columns(3)
        a.metric("Your portfolio", f"{final[PORTFOLIO]:,.0f} USD")
        b.metric("Global benchmark", f"{final[BENCHMARK]:,.0f} USD")
        c.metric("Total paid in", f"{final[DEPOSITS]:,.0f} USD")

        if mode == "Historical investment":
            end_date = plan.index[-1]
            portfolio_mwr = money_weighted_return(contributions, end_date, final[PORTFOLIO])
            benchmark_mwr = money_weighted_return(contributions, end_date, final[BENCHMARK])
            if np.isfinite(portfolio_mwr) and np.isfinite(benchmark_mwr):
                fee_label = " after modeled fees" if include_trading_costs else ""
                st.caption(
                    f"The annualized money-weighted return{fee_label} was {portfolio_mwr:.2%} for the portfolio "
                    f"and {benchmark_mwr:.2%} for ACWI."
                )

        if len(plan) > 1:
            line_chart(plan, account_value_label)
        else:
            st.info(
                "At the selected retirement age, the balance "
                "equals the initial investment."
            )
