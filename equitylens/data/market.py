"""Validate and align Yahoo observations without combining different listings."""

from dataclasses import dataclass, field
from datetime import datetime
from math import isfinite
from zoneinfo import ZoneInfo

import pandas as pd

from equitylens.data.directory import SYMBOL, YAHOO_CODES

IST = ZoneInfo("Asia/Kolkata")
FIELDS = ["Open", "High", "Low", "Close", "Volume"]


def number(value, *, positive=False):
    if isinstance(value, bool):
        return None
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return value if isfinite(value) and (not positive or value > 0) else None


def instant(epoch):
    try:
        value = number(epoch, positive=True)
        return datetime.fromtimestamp(value, IST) if value else None
    except (OSError, ValueError, OverflowError):
        return None


def matches(symbol, metadata, *, history=False):
    if not SYMBOL.fullmatch(symbol) or not metadata:
        return False
    key, kind = ("exchangeName", "instrumentType") if history else ("exchange", "quoteType")
    return (
        metadata.get("symbol") == symbol
        and metadata.get(key) == YAHOO_CODES[symbol[-2:]]
        and metadata.get(kind) == "EQUITY"
        and metadata.get("currency") == "INR"
    )


def clean_bars(raw, now):
    """Index every candle in IST. Drop bad closes and suppress malformed ranges."""
    if raw is None or raw.empty or not isinstance(raw.index, pd.DatetimeIndex):
        return pd.DataFrame()
    fields = FIELDS + [k for k in ("Stock Splits", "Adj Close", "Dividends") if k in raw]
    bars = raw.reindex(columns=fields).apply(pd.to_numeric, errors="coerce").copy()
    bars.index = bars.index.tz_convert(IST) if bars.index.tz else bars.index.tz_localize(IST)
    bars = bars.loc[bars.index <= now].sort_index()
    bars = bars[~bars.index.duplicated(keep="last")].replace([float("inf"), -float("inf")], float("nan"))
    bars = bars[bars.Close > 0].copy()
    bars.loc[bars.Volume < 0, "Volume"] = float("nan")
    if "Adj Close" in bars:
        bars.loc[bars["Adj Close"] <= 0, "Adj Close"] = float("nan")
    invalid = ((bars.Low <= 0) | (bars.High <= 0) | (bars.Open <= 0) | (bars.Low > bars.Open)
               | (bars.Low > bars.Close) | (bars.High < bars.Open) | (bars.High < bars.Close))
    bars.loc[invalid, ["Open", "High", "Low"]] = float("nan")
    return bars


@dataclass
class Snapshot:
    symbol: str
    fetched: datetime
    info: dict = field(default_factory=dict)
    daily: pd.DataFrame = field(default_factory=pd.DataFrame)
    intraday: pd.DataFrame = field(default_factory=pd.DataFrame)
    warnings: tuple[str, ...] = ()

    def quote(self):
        stamp = instant(self.info.get("regularMarketTime"))
        price = number(self.info.get("regularMarketPrice"), positive=True)
        daily = self.daily
        last = daily.index[-1] if not daily.empty else None
        use_info = bool(price and stamp and stamp <= self.fetched and (last is None or stamp.date() >= last.date()))
        if not use_info and last is None:
            return {}
        date = stamp if use_info else last
        same_day = last is not None and date.date() == last.date()
        values = {"time": date, "timed": use_info, "price": price if use_info else daily.Close.iloc[-1]}
        for key, column in [("regularMarketOpen", "Open"), ("regularMarketDayHigh", "High"),
                            ("regularMarketDayLow", "Low"), ("regularMarketVolume", "Volume")]:
            value = number(self.info.get(key), positive=column != "Volume") if use_info else None
            if value is None and same_day:
                value = number(daily[column].iloc[-1])
            values[column] = value if value is not None and value >= 0 else None
        if ((values["Low"] and values["Low"] > min(values["price"], values["Open"] or values["price"]))
                or (values["High"] and values["High"] < max(values["price"], values["Open"] or values["price"]))):
            values["High"] = values["Low"] = None
        previous = number(self.info.get("regularMarketPreviousClose"), positive=True) if use_info else None
        if not previous and last is not None:
            prior = daily[daily.index.date < date.date()]
            if not prior.empty and (date.date() - prior.index[-1].date()).days <= 7:
                previous = prior.Close.iloc[-1]
        values["previous"] = previous
        if previous:
            values["change"] = values["price"] - previous
            values["percent"] = values["change"] / previous * 100
        return values


OFFSETS = {"1W": {"weeks": 1}, "1M": {"months": 1}, "3M": {"months": 3},
           "6M": {"months": 6}, "1Y": {"years": 1}, "3Y": {"years": 3}, "5Y": {"years": 5}}


def ranges(data: Snapshot):
    """Select calendar lookbacks anchored at the last daily observation."""
    result = {}
    bars = data.daily
    if not data.intraday.empty:
        last_day = data.intraday.index[-1].date()
        day = data.intraday[data.intraday.index.date == last_day]
        latest = data.quote().get("time")
        if len(day) > 1 and (not latest or last_day == latest.date()):
            result["1D"] = day
    if len(bars) >= 2:
        for label, offset in OFFSETS.items():
            start = bars.index[-1] - pd.DateOffset(**offset)
            pos = bars.index.searchsorted(start, side="right") - 1
            if pos >= 0 and start - bars.index[pos] <= pd.Timedelta(days=7):
                result[label] = bars.iloc[pos:]
        result["Max"] = bars
    return result


def price_return(frame):
    """Percentage price return between the first and last displayed closes."""
    if len(frame) < 2:
        return None
    return 100 * (frame.Close.iloc[-1] / frame.Close.iloc[0] - 1)
