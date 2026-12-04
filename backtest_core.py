"""Price-based calculations shared by the Python backtest and Streamlit app."""

import warnings

import numpy as np
import pandas as pd
import yfinance as yf


START_DATE = "2015-01-01"
END_DATE = "2026-11-01"  # Exclusive for Yahoo Finance.
WORLD_TICKER = "URTH"
EM_TICKER = "EEM"
BENCHMARK_TICKER = "ACWI"
FRED_RISK_FREE_SERIES = "DGS3MO"
TRADING_DAYS_PER_YEAR = 252
COST_PER_TRADED_DOLLAR = 0.001  # 10 basis points
STRATEGY_TICKERS = [WORLD_TICKER, EM_TICKER]
ALL_TICKERS = STRATEGY_TICKERS + [BENCHMARK_TICKER]
TARGET_WEIGHTS = pd.Series({WORLD_TICKER: 0.70, EM_TICKER: 0.30}, dtype=float)


def load_prices(start=START_DATE, end=END_DATE, *, report_coverage=False) -> pd.DataFrame:
    """Download common adjusted closes and report any loss of observations."""
    raw = yf.download(
        ALL_TICKERS, start=start, end=end, interval="1d", auto_adjust=True,
        progress=False, threads=False,
    )
    if raw.empty:
        raise RuntimeError("Yahoo Finance returned no prices for the requested sample.")

    close_level = next(
        (
            level for level in range(raw.columns.nlevels)
            if "Close" in raw.columns.get_level_values(level)
        ),
        None,
    )
    if close_level is None or not isinstance(raw.columns, pd.MultiIndex):
        raise KeyError("Expected adjusted Close data for all three ETFs.")

    closes = raw.xs("Close", axis=1, level=close_level).reindex(columns=ALL_TICKERS)
    closes = closes.sort_index()
    closes.index = closes.index.tz_localize(None)
    if not closes.index.is_unique:
        raise ValueError("Yahoo Finance returned duplicate price dates.")

    closes = closes.where(np.isfinite(closes) & closes.gt(0))
    missing = closes.isna().sum()
    if report_coverage:
        print(f"Requested: {start} through {end} (exclusive).")
        print(f"Downloaded {len(closes):,} rows and {len(closes.columns)} ETF columns.")
        for ticker, series in closes.items():
            first, last = series.first_valid_index(), series.last_valid_index()
            available = f"{first.date()} to {last.date()}" if first is not None else "no valid dates"
            print(f"{ticker}: {available}, {missing[ticker]:,} missing or invalid prices.")

    prices = closes.dropna(how="any")
    removed = len(closes) - len(prices)
    if len(prices) < 2:
        raise RuntimeError("At least two common price dates are required for URTH, EEM, and ACWI.")
    if removed:
        warnings.warn(
            f"Price alignment excluded {removed:,} downloaded dates. "
            f"The common sample runs from {prices.index[0].date()} to {prices.index[-1].date()}.",
            stacklevel=2,
        )
    if report_coverage:
        print(f"Excluded {removed:,} dates with missing or invalid ETF prices.")
        print(f"Using {prices.index[0].date()} to {prices.index[-1].date()} "
              f"({len(prices):,} common trading days, {len(prices) - 1:,} daily returns).")
        print(prices.head())
    return prices


def load_risk_free_returns(prices_index, start=START_DATE, end=END_DATE) -> pd.Series:
    """Convert the latest available yield at each interval start into a return."""
    fred_url = (
        "https://fred.stlouisfed.org/graph/fredgraph.csv"
        f"?id={FRED_RISK_FREE_SERIES}&cosd={start}&coed={end}"
    )
    data = pd.read_csv(fred_url, index_col=0, parse_dates=True)
    if FRED_RISK_FREE_SERIES not in data:
        raise KeyError(f"FRED did not return {FRED_RISK_FREE_SERIES}.")

    yields = pd.to_numeric(data[FRED_RISK_FREE_SERIES], errors="coerce").dropna().sort_index()
    aligned_yields = yields.reindex(prices_index, method="ffill")
    if aligned_yields.isna().any():
        raise RuntimeError("FRED risk-free rate data does not cover the backtest start date.")

    calendar_days = prices_index.to_series().diff().dt.days
    daily = (1 + aligned_yields.shift(1) / 100) ** (calendar_days / 365.25) - 1
    return daily.iloc[1:].rename("3-month Treasury risk-free return")


def rebalance_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Find year-end closes followed by an observed return in the next year."""
    return index[:-1][index[:-1].year != index[1:].year]


def simulate_portfolio(
    asset_returns: pd.DataFrame,
    target_weights: pd.Series,
    rebalance_annually: bool,
    *,
    cost_per_traded_dollar: float = 0.0,
) -> tuple[pd.Series, pd.DataFrame, pd.Series]:
    """Return portfolio returns, closing weights, and buy-plus-sell turnover."""
    weights = target_weights.astype(float)
    returns = []
    closing_weights = []
    traded = []
    reset_dates = set(rebalance_dates(asset_returns.index)) if rebalance_annually else set()

    for date, daily_returns in asset_returns[target_weights.index].iterrows():
        end_values = weights * (1 + daily_returns)
        growth = float(end_values.sum())
        weights = end_values / growth
        turnover = 0.0
        if date in reset_dates:
            # Size both legs against pre-cost NAV, then charge the proportional cost.
            turnover = float((target_weights - weights).abs().sum())
            growth *= 1 - cost_per_traded_dollar * turnover
            weights = target_weights.astype(float)

        returns.append(growth - 1)
        closing_weights.append(weights)
        traded.append(turnover)

    return (
        pd.Series(returns, index=asset_returns.index, name="Portfolio return"),
        pd.DataFrame(closing_weights, index=asset_returns.index, columns=target_weights.index),
        pd.Series(traded, index=asset_returns.index, name="Two-sided turnover"),
    )


def equity_curve_from_returns(returns: pd.Series, initial_date: pd.Timestamp) -> pd.Series:
    """Create a growth-of-one series with an initial value on the first price date."""
    growth = (1 + returns).cumprod()
    initial_value = pd.Series([1.0], index=pd.DatetimeIndex([initial_date]))
    return pd.concat([initial_value, growth]).rename(returns.name)


def market_model_metrics(
    portfolio_returns: pd.Series,
    benchmark_returns: pd.Series,
    risk_free_returns: pd.Series,
) -> tuple[float, float, pd.Series, pd.Series]:
    """Return annualized OLS alpha, beta, and aligned daily excess returns."""
    aligned = pd.concat(
        {
            "portfolio": portfolio_returns,
            "benchmark": benchmark_returns,
            "risk_free": risk_free_returns,
        },
        axis=1,
    ).dropna()
    if len(aligned) < 2:
        raise ValueError("At least two aligned return observations are needed for alpha and beta.")

    portfolio_excess = aligned["portfolio"] - aligned["risk_free"]
    benchmark_excess = aligned["benchmark"] - aligned["risk_free"]
    variance = benchmark_excess.var()
    if not np.isfinite(variance) or variance <= 0:
        raise ValueError("Benchmark excess returns need positive variance to calculate beta.")

    beta = float(portfolio_excess.cov(benchmark_excess) / variance)
    alpha = float(portfolio_excess.mean() - beta * benchmark_excess.mean())
    return alpha * TRADING_DAYS_PER_YEAR, beta, portfolio_excess, benchmark_excess


def performance_metrics(
    equity_curve: pd.Series,
    risk_free_returns: pd.Series,
    benchmark: pd.Series | None = None,
) -> pd.Series:
    returns = equity_curve.pct_change().dropna()
    years = (equity_curve.index[-1] - equity_curve.index[0]).days / 365.25
    if years <= 0:
        raise ValueError("The backtest needs prices covering more than one calendar day.")

    annualization = np.sqrt(TRADING_DAYS_PER_YEAR)
    daily_volatility = returns.std()
    excess_returns = (returns - risk_free_returns.reindex(returns.index)).dropna()
    excess_volatility = excess_returns.std()
    total_growth = equity_curve.iloc[-1] / equity_curve.iloc[0]

    metrics = {
        "Cumulative return": total_growth - 1,
        "CAGR": total_growth ** (1 / years) - 1,
        "Annualized average return (arithmetic)": returns.mean() * TRADING_DAYS_PER_YEAR,
        "Annualized volatility": daily_volatility * annualization,
        "Sharpe ratio (3-month Treasury)": (
            excess_returns.mean() / excess_volatility * annualization
            if excess_volatility > 0 else np.nan
        ),
        "Sharpe ratio (0% risk-free sensitivity)": (
            returns.mean() / daily_volatility * annualization
            if daily_volatility > 0 else np.nan
        ),
        "Maximum drawdown": (equity_curve / equity_curve.cummax() - 1).min(),
    }

    if benchmark is not None:
        benchmark_returns = benchmark.pct_change().dropna()
        active_returns = (returns - benchmark_returns).dropna()
        active_volatility = active_returns.std()
        metrics["Annualized active return"] = active_returns.mean() * TRADING_DAYS_PER_YEAR
        metrics["Tracking error"] = active_volatility * annualization
        metrics["Information ratio"] = (
            active_returns.mean() / active_volatility * annualization
            if active_volatility > 0 else np.nan
        )
        alpha, beta, _, _ = market_model_metrics(returns, benchmark_returns, risk_free_returns)
        metrics["Alpha (annualized, vs. ACWI)"] = alpha
        metrics["Beta (vs. ACWI)"] = beta

    return pd.Series(metrics)


def simulate_savings_plan(
    prices: pd.DataFrame,
    target_weights: pd.Series,
    monthly_contribution: float = 100.0,
    initial_investment: float = 0.0,
    *,
    cost_per_traded_dollar: float = 0.0,
) -> tuple[pd.DataFrame, pd.Series]:
    """Invest each cash budget after purchase fees and charge year-end turnover."""
    tickers = [*target_weights.index, BENCHMARK_TICKER]
    allocation = np.r_[target_weights.to_numpy(), 1.0]
    holdings = np.zeros(len(tickers))
    asset_growth = 1 + prices[tickers].pct_change().fillna(0)
    month_starts = ~prices.index.to_period("M").duplicated()
    contributions = pd.Series(
        month_starts.astype(float) * monthly_contribution, index=prices.index,
        name="Contribution (USD)",
    )
    contributions.iloc[0] += initial_investment
    investable_contributions = contributions / (1 + cost_per_traded_dollar)
    reset_dates = set(rebalance_dates(prices.index))
    closing_balances = []

    for (date, growth), contribution in zip(asset_growth.iterrows(), investable_contributions):
        holdings = holdings * growth.to_numpy() + contribution * allocation
        total = holdings[:-1].sum()
        if date in reset_dates:
            # Size both legs against pre-cost NAV, as in the lump-sum backtest.
            traded_value = np.abs(total * allocation[:-1] - holdings[:-1]).sum()
            total -= cost_per_traded_dollar * traded_value
            holdings[:-1] = total * allocation[:-1]
        closing_balances.append((total, holdings[-1]))

    balances = pd.DataFrame(closing_balances, index=prices.index, columns=["Portfolio", "ACWI"])
    balances["Total paid in"] = contributions.cumsum()
    return balances, contributions


def money_weighted_return(
    contributions: pd.Series, end_date: pd.Timestamp, end_value: float
) -> float:
    """Solve the annualized money-weighted return for dated deposits."""
    deposits = contributions[contributions.gt(0)]
    years = (end_date - deposits.index).days.to_numpy() / 365.25
    if not len(deposits) or not np.any(years > 0) or end_value <= deposits[years == 0].sum():
        return np.nan

    def future_value(rate: float) -> float:
        return float(np.dot(deposits, (1 + rate) ** years))

    low, high = -1.0, 1.0
    while future_value(high) < end_value:
        high = 2 * high + 1
    for _ in range(60):
        middle = (low + high) / 2
        if future_value(middle) < end_value:
            low = middle
        else:
            high = middle
    return (low + high) / 2
