# %% [markdown]
# 70/30 MSCI World / Emerging Markets backtest
#
# Annual rebalancing of URTH and EEM at the last trading close of each year.
# ACWI is the market benchmark. The main table uses USD adjusted daily closes
# and reports performance before investor trading costs. Separate scenarios
# model year-end trading costs and a monthly savings plan.
#
# The notebook also includes the regional and holdings exhibits.

# %%
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from backtest_core import (
    BENCHMARK_TICKER,
    COST_PER_TRADED_DOLLAR,
    EM_TICKER,
    STRATEGY_TICKERS,
    TARGET_WEIGHTS,
    TRADING_DAYS_PER_YEAR,
    WORLD_TICKER,
    equity_curve_from_returns,
    load_prices,
    load_risk_free_returns,
    market_model_metrics,
    money_weighted_return,
    performance_metrics,
    rebalance_dates,
    simulate_portfolio,
    simulate_savings_plan,
)

plt.rcParams["figure.figsize"] = (10, 6)
plt.rcParams["axes.grid"] = True

# %%
prices = load_prices(report_coverage=True)

daily_risk_free_returns = load_risk_free_returns(prices.index)

ROLLING_WINDOW = TRADING_DAYS_PER_YEAR

# %%
asset_returns = prices[STRATEGY_TICKERS].pct_change().dropna()
strategy_returns, strategy_weights, strategy_turnover = simulate_portfolio(
    asset_returns,
    TARGET_WEIGHTS,
    rebalance_annually=True,
)
buy_and_hold_returns, buy_and_hold_weights, _ = simulate_portfolio(
    asset_returns,
    TARGET_WEIGHTS,
    rebalance_annually=False,
)

strategy_value = equity_curve_from_returns(strategy_returns, prices.index[0]).rename(
    "70/30 Annual Rebalance"
)
buy_and_hold_value = equity_curve_from_returns(
    buy_and_hold_returns,
    prices.index[0],
).rename("70/30 Buy-and-Hold")
benchmark_returns = prices[BENCHMARK_TICKER].pct_change().dropna()
benchmark_value = equity_curve_from_returns(
    benchmark_returns,
    prices.index[0],
).rename("MSCI ACWI (ACWI)")

equity_curves = pd.concat(
    [strategy_value, buy_and_hold_value, benchmark_value],
    axis="columns",
    sort=False,
)

# Include target weights at inception in the displayed weight histories.
initial_weights_row = pd.DataFrame(
    [TARGET_WEIGHTS],
    index=pd.DatetimeIndex([prices.index[0]]),
)
strategy_weights = pd.concat([initial_weights_row, strategy_weights])
buy_and_hold_weights = pd.concat([initial_weights_row, buy_and_hold_weights])

# %%
metrics = pd.DataFrame(
    {
        "70/30 Annual Rebalance": performance_metrics(strategy_value, daily_risk_free_returns, benchmark_value),
        "70/30 Buy-and-Hold": performance_metrics(buy_and_hold_value, daily_risk_free_returns, benchmark_value),
        "MSCI ACWI (ACWI)": performance_metrics(benchmark_value, daily_risk_free_returns),
    }
)

percentage_metrics = [
    "Cumulative return",
    "CAGR",
    "Annualized average return (arithmetic)",
    "Annualized volatility",
    "Maximum drawdown",
    "Annualized active return",
    "Tracking error",
    "Alpha (annualized, vs. ACWI)",
]
formatted_metrics = metrics.astype(object)
for metric in percentage_metrics:
    if metric in metrics.index:
        formatted_metrics.loc[metric] = metrics.loc[metric].map(
            lambda value: f"{value:.2%}" if pd.notna(value) else "N/A"
        )
for metric in [
    "Sharpe ratio (3-month Treasury)",
    "Sharpe ratio (0% risk-free sensitivity)",
    "Information ratio",
    "Beta (vs. ACWI)",
]:
    if metric in metrics.index:
        formatted_metrics.loc[metric] = metrics.loc[metric].map(
            lambda value: f"{value:.2f}" if pd.notna(value) else "N/A"
        )

print("Performance metrics before investor trading costs (FRED Treasury yield used for primary Sharpe):")
print(formatted_metrics.to_string())

# %%
# The fitted line shows daily alpha in percent at x=0 and beta as its slope.
annualized_alpha, beta, strategy_excess_returns, benchmark_excess_returns = (
    market_model_metrics(
        strategy_returns,
        benchmark_returns,
        daily_risk_free_returns,
    )
)
fig, ax = plt.subplots()
ax.scatter(
    benchmark_excess_returns * 100,
    strategy_excess_returns * 100,
    alpha=0.25,
    s=12,
    label="70/30 Annual Rebalance",
)
x_line = np.linspace(
    benchmark_excess_returns.min(),
    benchmark_excess_returns.max(),
    100,
)
ax.plot(
    x_line * 100,
    (annualized_alpha / TRADING_DAYS_PER_YEAR + beta * x_line) * 100,
    color="tab:red",
    linewidth=2,
    label=f"OLS fit: alpha {annualized_alpha:.2%}/year; beta {beta:.2f}",
)
ax.set_title("Daily Excess Returns: 70/30 Annual Rebalance vs. MSCI ACWI")
ax.set_xlabel("MSCI ACWI excess return per trading day (%)")
ax.set_ylabel("70/30 portfolio excess return per trading day (%)")
ax.legend()
fig.text(
    0.5,
    0.01,
    (
        "Sources: Yahoo Finance adjusted ETF prices and FRED DGS3MO; "
        f"{strategy_excess_returns.index.min().date()} to "
        f"{strategy_excess_returns.index.max().date()}. "
        "Alpha = daily OLS intercept x 252; beta is not annualized."
    ),
    ha="center",
    fontsize=9,
)
fig.tight_layout(rect=(0, 0.06, 1, 1))
plt.show()

# %%
# Cumulative growth of $1 in each ETF and the broad-market benchmark.
growth_of_one = prices.div(prices.iloc[0])
growth_of_one.rename(
    columns={
        WORLD_TICKER: "MSCI World (URTH)",
        EM_TICKER: "Emerging Markets (EEM)",
        BENCHMARK_TICKER: "MSCI ACWI (ACWI)",
    }
).plot()
plt.title("Growth of $1: ETFs and Global Benchmark")
plt.ylabel("Value of $1")
plt.xlabel("Date")
plt.tight_layout()
plt.show()

# %%
equity_curves.plot()
plt.title("70/30 Strategy vs. MSCI ACWI")
plt.ylabel("Growth of $1")
plt.xlabel("Date")
plt.tight_layout()
plt.show()

# %%
drawdowns = equity_curves.div(equity_curves.cummax()) - 1
drawdowns.plot()
plt.title("Drawdowns: Portfolios vs. MSCI ACWI")
plt.ylabel("Drawdown")
plt.xlabel("Date")
plt.tight_layout()
plt.show()

# %%
comparison_returns = pd.concat(
    {
        "70/30 Annual Rebalance": strategy_returns,
        "70/30 Buy-and-Hold": buy_and_hold_returns,
        "MSCI ACWI (ACWI)": benchmark_returns,
    },
    axis="columns",
    sort=False,
).dropna()
rolling_volatility = (
    comparison_returns.rolling(ROLLING_WINDOW).std() * np.sqrt(TRADING_DAYS_PER_YEAR)
)
rolling_volatility.plot()
plt.title("Rolling 12-Month Annualized Volatility")
plt.ylabel("Annualized volatility")
plt.xlabel("Date")
plt.tight_layout()
plt.show()

# %%
asset_and_benchmark_returns = pd.concat(
    [asset_returns, benchmark_returns.rename(BENCHMARK_TICKER)],
    axis="columns",
    sort=False,
).rename(
    columns={
        WORLD_TICKER: "MSCI World (URTH)",
        EM_TICKER: "Emerging Markets (EEM)",
        BENCHMARK_TICKER: "MSCI ACWI (ACWI)",
    }
)
correlations = asset_and_benchmark_returns.corr()

fig, ax = plt.subplots()
image = ax.imshow(correlations, cmap="coolwarm", vmin=-1, vmax=1)
ax.set_xticks(
    range(len(correlations.columns)),
    labels=correlations.columns,
    rotation=35,
    ha="right",
)
ax.set_yticks(range(len(correlations.index)), labels=correlations.index)
for row in range(len(correlations.index)):
    for column in range(len(correlations.columns)):
        ax.text(
            column,
            row,
            f"{correlations.iloc[row, column]:.2f}",
            ha="center",
            va="center",
        )
fig.colorbar(image, ax=ax, label="Correlation")
ax.set_title("Daily Return Correlations")
fig.tight_layout()
plt.show()

# %%
rolling_correlations = pd.DataFrame(
    {
        "URTH vs. ACWI": asset_returns[WORLD_TICKER].rolling(ROLLING_WINDOW).corr(
            benchmark_returns
        ),
        "EEM vs. ACWI": asset_returns[EM_TICKER].rolling(ROLLING_WINDOW).corr(
            benchmark_returns
        ),
    }
)
rolling_correlations.plot()
plt.title("Rolling 12-Month Correlation with MSCI ACWI")
plt.ylabel("Correlation")
plt.xlabel("Date")
plt.ylim(-1, 1)
plt.tight_layout()
plt.show()

# %%
strategy_weights.rename(
    columns={
        WORLD_TICKER: "MSCI World (URTH)",
        EM_TICKER: "Emerging Markets (EEM)",
    }
).plot()
plt.title("Portfolio Weights Over Time (Annual Rebalancing)")
plt.ylabel("Weight")
plt.xlabel("Date")
plt.tight_layout()
plt.show()

# %%
# Calendar-year returns make annual performance comparisons easy to report.
calendar_year_returns = comparison_returns.groupby(comparison_returns.index.year).apply(
    lambda year_returns: (1 + year_returns).prod() - 1
)
last_data_year = prices.index[-1].year
if prices.index[-1].month < 12:
    calendar_year_returns.index = [
        f"{year}*" if year == last_data_year else str(year)
        for year in calendar_year_returns.index
    ]
else:
    calendar_year_returns.index = calendar_year_returns.index.astype(str)
calendar_year_returns.index.name = "Year"
print("Calendar-year returns:")
print(calendar_year_returns.to_string(float_format=lambda value: f"{value:.2%}"))
if prices.index[-1].month < 12:
    print(f"* Partial year through {prices.index[-1].date()}.")
active_yearly = (
    calendar_year_returns[strategy_value.name] - calendar_year_returns[benchmark_value.name]
) * 100
ax = active_yearly.plot.bar(
    color=np.where(active_yearly.ge(0), "#1D5673", "#B24945"),
    figsize=(10, 4),
)
ax.axhline(0, color="#545454", linewidth=1)
ax.set(
    title="Calendar-year return of the 70/30 strategy minus ACWI",
    ylabel="Difference (percentage points)", xlabel="",
)
ax.tick_params(axis="x", rotation=0)
if prices.index[-1].month < 12:
    ax.figure.text(0.01, 0.01, f"* Partial year through {prices.index[-1].date()}.", fontsize=9)
ax.figure.tight_layout(rect=(0, 0.05, 1, 1))
plt.show()

# %%
fig, ax = plt.subplots(figsize=(6, 4))
_, _, percentages = ax.pie(
    TARGET_WEIGHTS,
    labels=["Developed markets (URTH)", "Emerging markets (EEM)"],
    autopct="%.0f%%", pctdistance=0.79, startangle=90, colors=["#1D5673", "#B56A2B"],
    wedgeprops={"width": 0.42, "edgecolor": "white"},
)
for label in percentages:
    label.set_color("white")
    label.set_fontweight("bold")
ax.set_title("Target allocation")
fig.tight_layout()
plt.show()

# %%
# Rebalance cost sensitivity. Turnover counts purchases and sales.
net_returns, _, _ = simulate_portfolio(
    asset_returns, TARGET_WEIGHTS, True, cost_per_traded_dollar=COST_PER_TRADED_DOLLAR
)
net_value = equity_curve_from_returns(net_returns, prices.index[0]).rename(
    "After rebalance trading costs"
)
turnover = strategy_turnover.loc[rebalance_dates(asset_returns.index)]
turnover_table = pd.DataFrame(
    {
        "One-way turnover (%)": turnover * 50,
        "Buy + sell (% of pre-cost NAV)": turnover * 100,
        "Trading cost (bp of NAV)": turnover * COST_PER_TRADED_DOLLAR * 10_000,
    }
)
print("Year-end trading and costs (initial purchase and final sale excluded)")
print(turnover_table.round(3).to_string())
print(f"Average buy + sell per reset: {turnover.mean():.2%}.")
cost_comparison = pd.concat(
    [
        strategy_value.rename("Before rebalance trading costs"),
        net_value,
    ],
    axis=1,
)
for name, curve in cost_comparison.items():
    cagr = performance_metrics(curve, daily_risk_free_returns)["CAGR"]
    print(f"{name}: ending value {curve.iloc[-1]:.5f}, CAGR {cagr:.4%}.")

fig, (growth_axis, drag_axis) = plt.subplots(
    2, 1, sharex=True, gridspec_kw={"height_ratios": [2, 1]}
)
cost_comparison.plot(ax=growth_axis, style=["-", "--"])
growth_axis.set(title="70/30 growth before and after rebalance trading costs", ylabel="Growth of $1")
(1 - net_value / strategy_value).mul(10_000).plot(ax=drag_axis, color="#B56A2B")
drag_axis.set(ylabel="Cumulative cost drag (bp)", xlabel="Date")
fig.tight_layout()
plt.show()

# %%
# Compare equal cash budgets before and after purchase and rebalancing fees.
savings_balances, savings_contributions = simulate_savings_plan(prices, TARGET_WEIGHTS)
net_savings_balances, _ = simulate_savings_plan(
    prices, TARGET_WEIGHTS, cost_per_traded_dollar=COST_PER_TRADED_DOLLAR
)
savings_scenarios = {
    "Before trading costs": savings_balances,
    "After trading costs": net_savings_balances,
}
savings_summary = pd.DataFrame([
    {
        "Scenario": scenario,
        "Investment": investment,
        "Amount paid in (USD)": savings_contributions.sum(),
        "Ending balance (USD)": balance,
        "Annualized money-weighted return": money_weighted_return(
            savings_contributions, prices.index[-1], balance
        ),
    }
    for scenario, balances in savings_scenarios.items()
    for investment, balance in balances[["Portfolio", "ACWI"]].iloc[-1].items()
])
print(f"{savings_contributions.gt(0).sum()} deposits at the first trading close of each month.")
print(f"After-cost scenario applies {COST_PER_TRADED_DOLLAR:.2%} per dollar traded.")
print(savings_summary.to_string(index=False, formatters={
    "Amount paid in (USD)": "{:,.2f}".format,
    "Ending balance (USD)": "{:,.2f}".format,
    "Annualized money-weighted return": "{:.2%}".format,
}))
fig, (balance_axis, drag_axis) = plt.subplots(
    2, 1, sharex=True, gridspec_kw={"height_ratios": [2, 1]}
)
net_savings_balances.plot(ax=balance_axis)
balance_axis.set(title="Monthly $100 savings plan after trading costs", ylabel="Account value (USD)")
cost_drag = (savings_balances - net_savings_balances)[["Portfolio", "ACWI"]]
cost_drag.plot(ax=drag_axis)
drag_axis.set(ylabel="Reduction in value (USD)", xlabel="Date")
fig.tight_layout()
plt.show()

# %%
# Each underwater stretch counts once, from its preceding high to recovery.
strategy_drawdown = strategy_value.div(strategy_value.cummax()) - 1
peaks = strategy_value.index.to_series().where(strategy_drawdown.eq(0)).ffill()
deep_drawdowns = []
for peak_date, episode in strategy_drawdown[strategy_drawdown.lt(0)].groupby(peaks):
    if episode.min() >= -0.20:
        continue
    next_position = strategy_value.index.get_loc(episode.index[-1]) + 1
    recovery = (
        strategy_value.index[next_position].date()
        if next_position < len(strategy_value) else "Unrecovered"
    )
    deep_drawdowns.append(
        {"Peak": peak_date.date(), "Trough": episode.idxmin().date(),
         "Drawdown": f"{episode.min():.2%}", "Recovery": recovery}
    )
print("Distinct drawdown episodes deeper than 20%")
print(pd.DataFrame(deep_drawdowns).to_string(index=False))

# %%
# Compound each daily series within the same calendar month before subtracting cash.
monthly_returns = (1 + pd.DataFrame({
    "Portfolio": strategy_returns,
    "ACWI": benchmark_returns,
    "Risk-free": daily_risk_free_returns,
})).resample(pd.offsets.MonthEnd()).prod() - 1
monthly_portfolio_excess = monthly_returns["Portfolio"] - monthly_returns["Risk-free"]
monthly_benchmark_excess = monthly_returns["ACWI"] - monthly_returns["Risk-free"]
window = 60
portfolio_window = monthly_portfolio_excess.rolling(window)
benchmark_window = monthly_benchmark_excess.rolling(window)
benchmark_variance = benchmark_window.var()
rolling_beta = portfolio_window.cov(monthly_benchmark_excess) / benchmark_variance.where(benchmark_variance.gt(0))
rolling_alpha = (portfolio_window.mean() - rolling_beta * benchmark_window.mean()) * 12

print(f"60-month rolling beta: min {rolling_beta.min():.2f}, max {rolling_beta.max():.2f}, "
      f"latest {rolling_beta.dropna().iloc[-1]:.2f}.")
fig, (beta_axis, alpha_axis) = plt.subplots(2, 1, sharex=True)
rolling_beta.dropna().plot(ax=beta_axis, color="#1D5673")
beta_axis.axhline(1, color="#666666", linestyle="--")
beta_axis.set(title="Rolling beta and alpha against ACWI (60 monthly observations)", ylabel="Beta")
(rolling_alpha.dropna() * 100).plot(ax=alpha_axis, color="#438176")
alpha_axis.axhline(0, color="#666666", linestyle="--")
alpha_axis.set(ylabel="Alpha (% p.a.)", xlabel="Month end")
fig.tight_layout()
plt.show()
