"""Causal daily indicators. No network, presentation or trading orders."""

import numpy as np
import pandas as pd


def smooth(series, n, *, wilder=False):
    """Seed each uninterrupted run with its first n-value arithmetic mean."""
    valid = series.notna()
    count = valid.groupby((~valid).cumsum()).cumsum()
    seeded = series.where(count > n, series.rolling(n).mean().where(count == n))
    alpha = 1 / n if wilder else 2 / (n + 1)
    if not valid.any():
        return series.astype(float)
    if valid.all() or valid.loc[valid.idxmax():].all():
        return seeded.ewm(alpha=alpha, adjust=False).mean()
    return seeded.groupby((~valid).cumsum()).transform(lambda s: s.ewm(alpha=alpha, adjust=False).mean())


def relative_strength(close, n=14):
    diff = close.diff()
    gain = smooth(diff.clip(lower=0), n, wilder=True)
    loss = smooth((-diff).clip(lower=0), n, wilder=True)
    return (100 * gain / (gain + loss)).mask((gain + loss) == 0, 50)


def directional(high, low, close, n=14):
    high_move, low_move = high.diff(), -low.diff()
    valid = high_move.notna() & low_move.notna() & close.shift().notna()
    up = high_move.where((high_move > low_move) & (high_move > 0), 0).where(valid)
    down = low_move.where((low_move > high_move) & (low_move > 0), 0).where(valid)
    tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
                   axis=1).max(axis=1, skipna=False).where(valid)
    atr = smooth(tr, n, wilder=True)
    pos, neg = [100 * smooth(dm, n, wilder=True) / atr.where(atr > 0) for dm in (up, down)]
    dx = 100 * (pos - neg).abs() / (pos + neg).replace(0, np.nan)
    return atr, smooth(dx, n, wilder=True), pos, neg


def levels(df):
    """Confirm a unique five-bar pivot on bar five. Never backdate the observation."""
    for col, side, event in [("High", "Resistance", "Breakout"), ("Low", "Support", "Breakdown")]:
        values = df[col] if col == "High" else -df[col]
        center = values.shift(2)
        peak = pd.concat([values.shift(i) for i in (0, 1, 3, 4)], axis=1).max(axis=1, skipna=False)
        df["Swing " + col] = df[col].shift(2).where(center > peak)
        pivot = df["Swing " + col].ffill(limit=59)
        price = df.Close if col == "High" else -df.Close
        boundary = pivot if col == "High" else -pivot
        crossed = (price > boundary.shift()) & (price.shift() <= boundary.shift())
        df[event] = pivot.shift().where(crossed)
        df[side] = pivot.where(price <= boundary)
        df[side + " distance %"] = 100 * (df.Close / df[side] - 1)


def indicators(bars):
    if bars.empty:
        return pd.DataFrame()
    df = bars.sort_index().copy()
    c, h, low, v = df.Close, df.High, df.Low, df.Volume
    adj = df.get("Adj Close", pd.Series(np.nan, index=c.index))
    for period in (20, 50, 100, 200):
        df[f"SMA {period}"] = c.rolling(period).mean()
    for period in (12, 26):
        df[f"EMA {period}"] = smooth(c, period)
    gap = df["SMA 50"] - df["SMA 200"]
    valid_gap = gap.shift().notna() & gap.notna()
    df["Golden cross"] = ((gap > 0) & (gap.shift() <= 0)).astype("boolean").where(valid_gap)
    df["Death cross"] = ((gap < 0) & (gap.shift() >= 0)).astype("boolean").where(valid_gap)
    df["ATR"], df["ADX"], df["+DI"], df["-DI"] = directional(h, low, c)
    df["RSI"] = relative_strength(c)
    df["MACD"] = df["EMA 12"] - df["EMA 26"]
    df["Signal"] = smooth(df.MACD, 9)
    df["Histogram"] = df.MACD - df.Signal
    floor = low.rolling(14).min()
    df["%K"] = 100 * (c - floor) / (h.rolling(14).max() - floor).replace(0, np.nan)
    df["%D"] = df["%K"].rolling(3).mean()
    df["ROC %"] = 100 * (adj / adj.shift(12) - 1)
    dev = 2 * c.rolling(20).std(ddof=0)
    df["Upper band"], df["Lower band"] = df["SMA 20"] + dev, df["SMA 20"] - dev
    df["Volatility %"] = np.log(adj).diff().rolling(20).std() * np.sqrt(252) * 100
    df["Drawdown %"] = (100 * (adj / adj.cummax() - 1)).where(adj.notna().cumsum() >= 2)
    df["Maximum drawdown %"] = df["Drawdown %"].expanding(2).min().where(adj.notna())
    for col, prices, method in [("high", h, "max"), ("low", low, "min")]:
        window = prices.rolling("364D", min_periods=200)
        full = window.count() == c.rolling("364D").count()
        level = getattr(window, method)().where(full & (c.index >= c.index[0] + pd.Timedelta(days=364)))
        df["52W " + col] = level
        df["From " + col + " %"] = (c / level - 1) * 100
    df["Average volume"] = v.shift().rolling(20).mean()
    df["Relative volume"] = v / df["Average volume"].replace(0, np.nan)
    df["Volume trend %"] = (v.rolling(5).mean() / v.shift(5).rolling(5).mean().replace(0, np.nan) - 1) * 100
    df["Volume change %"] = v.pct_change(fill_method=None) * 100
    df["Price change %"] = c.pct_change(fill_method=None) * 100
    signed = np.sign(c.diff()) * v
    signed.iloc[0] = 0
    df["OBV"] = signed.cumsum(skipna=False)
    df["Close location"] = ((c - low) / (h - low).replace(0, np.nan)).clip(0, 1)
    weighted = (2 * df["Close location"] - 1) * v
    df["Pressure"] = weighted.rolling(20).sum() / v.rolling(20).sum().replace(0, np.nan)
    df["Value proxy"] = c * v
    levels(df)
    return df.replace([np.inf, -np.inf], np.nan)


def intraday_vwap(bars):
    if bars.empty:
        return pd.Series(dtype=float)
    session = bars[bars.index.date == bars.index[-1].date()]
    idx = session.index
    if (idx[0].strftime("%H:%M") != "09:15" or idx[-1].strftime("%H:%M") > "15:25"
            or not (idx.to_series().diff().dropna() == pd.Timedelta(minutes=5)).all()
            or session[["High", "Low", "Close", "Volume"]].isna().any().any()):
        return pd.Series(dtype=float)
    value = (session.High + session.Low + session.Close) * session.Volume / 3
    return value.cumsum() / session.Volume.cumsum().replace(0, np.nan)


def compare(stock, index):
    if stock.empty or index.empty or "Adj Close" not in stock or "Adj Close" not in index:
        return pd.DataFrame()
    prices = pd.concat([stock["Adj Close"], index["Adj Close"]], axis=1, join="inner")
    prices.columns = ["Stock", "Nifty 50"]
    returns = prices.pct_change(fill_method=None)
    var = returns["Nifty 50"].rolling(252).var()
    prices["Beta"] = returns.Stock.rolling(252).cov(returns["Nifty 50"]) / var.where(var > 1e-14)
    return prices


def market_observations(last):
    """Return structured observations only when the associated inputs exist."""
    result = {}
    if pd.notna(last["SMA 200"]):
        result["distance_200_pct"] = 100 * (last.Close / last["SMA 200"] - 1)
    if pd.notna(last.RSI):
        result["momentum"] = "elevated" if last.RSI >= 70 else "subdued" if last.RSI <= 30 else "mid-range"
    if pd.notna(last["Relative volume"]):
        result["volume_spike"] = last["Relative volume"] >= 2
    value = last.Pressure
    if pd.notna(value):
        result["pressure"] = "Buying" if value > .2 else "Selling" if value < -.2 else "Neutral"
    return result


def signals(last):
    rows = []

    def add(label, key, period, inputs, score, rule):
        valid = all(pd.notna(last[k]) for k in inputs)
        vote = round(float(score()), 10) if valid else 0
        status = ("Bullish" if vote > 0 else "Bearish" if vote < 0 else "Neutral") if valid else "Insufficient data"
        rows.append((label, last[key], status, period, rule))

    for key in ("SMA 20", "SMA 50", "SMA 100", "SMA 200", "EMA 12", "EMA 26"):
        add(key, key, key.split()[1], ["Close", key], lambda: last.Close - last[key],
            "Close above / below average. Equal is neutral.")
    add("RSI", "RSI", "14", ["RSI"], lambda: 1 if last.RSI > 55 else -1 if last.RSI < 45 else 0,
        "Above 55 bullish, below 45 bearish. Momentum only.")
    add("MACD", "MACD", "12/26/9", ["Histogram"], lambda: last.Histogram, "MACD above / below signal.")
    add("Stochastic", "%K", "14/3", ["%K", "%D"], lambda: last["%K"] - last["%D"], "%K above / below %D.")
    add("ROC", "ROC %", "12", ["ROC %"], lambda: last["ROC %"], "Positive / negative adjusted return.")
    add("ADX", "ADX", "14", ["ADX", "+DI", "-DI"],
        lambda: last["+DI"] - last["-DI"] if last.ADX >= 25 else 0,
        "Below 25 neutral. Otherwise direction follows the larger DI.")
    add("Trend", "SMA 200", "50/200", ["SMA 50", "SMA 200", "Close"],
        lambda: 1 if last.Close > last["SMA 50"] > last["SMA 200"] else
        -1 if last.Close < last["SMA 50"] < last["SMA 200"] else 0,
        "Close > SMA 50 > SMA 200 bullish. Reverse bearish. Mixed neutral.")
    return rows
