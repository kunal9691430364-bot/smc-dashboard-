#!/usr/bin/env python3
"""
Indian AI Trading Engine (NSE / Nifty 50 + F&O + Multi-Broker + Auto CSV)
=========================================================================
Unified Python trading engine combining:
  1. Technical Analysis & Swing Rules (EMA 20/50, RSI 14, MACD 12/26/9, ATR 14,
     VWAP, 20-day Volume Surge, Candlestick Confirmation, Trend Pullback Swing)
  2. Chart Scanner & Entry Timer (Swing Pullback, Oversold Bounce, Intraday ORB)
  3. F&O Option-Chain Analyzer (NIFTY, BANKNIFTY, FINNIFTY, SENSEX — PCR,
     Max Call OI Resistance, Max Put OI Support, ATM Strike & Lot-Size Sizer)
  4. Exit Planner & Position Sizer (INR Capital, 1% Risk Cap, 1:2 / 1:3 R:R)
  5. Time Machine Simulator (10,000-run Monte Carlo win-rate & Expected Value)
  6. Pre-Trade Risk Guard (Daily Loss Limit, Max Open Trades, Position Cap, IST Hours)
  7. Automatic Broker Instrument-Master CSV/JSON Lookup & Daily Cache
     (DhanHQ v2 CSV, Upstox v2 NSE.json.gz, Angel One OpenAPIScripMaster.json)
  8. Multi-Broker Execution Layer (DhanHQ v2, Upstox v2, Angel One SmartAPI)
     with double-lock Paper Trading default (LIVE_TRADING=false)
  9. Price Alerts, Paper Trade Journal & Optional Telegram Notifications

Zero external dependencies (Python 3.8+ standard library only).
Works directly on smartphone via Google Colab — no pip install required.

DISCLAIMER:
  This script is for educational, research, and paper-trading analysis only.
  It is NOT financial or investment advice. Markets (especially F&O) involve
  substantial risk of capital loss. Always verify lot sizes, broker tokens,
  and live prices before risking real money.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import http.cookiejar
import io
import json
import math
import os
import random
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple

# =============================================================================
# 1. CONFIGURATION & CONSTANTS (INDIAN MARKET — NSE / IST / INR)
# =============================================================================

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

DEFAULT_CONFIG: Dict[str, float | int | bool] = {
    "capital_inr": 20000.0,         # Total trading capital in ₹ (change as needed)
    "risk_per_trade_pct": 1.0,      # Max risk per trade (% of capital)
    "max_position_pct": 25.0,       # Max capital allocated to a single stock (%)
    "cash_buffer_pct": 10.0,        # Minimum cash reserve kept uninvested (%)
    "min_rr_ratio": 1.5,            # Minimum acceptable Risk:Reward ratio
    "target1_rr": 2.0,              # Primary target multiple (1:2 R:R)
    "target2_rr": 3.0,              # Extended target multiple (1:3 R:R)
    "max_daily_loss_pct": 3.0,      # Daily loss circuit breaker (% of capital)
    "max_open_positions": 4,        # Max simultaneous open positions
    "atr_stop_multiplier": 1.5,     # ATR multiplier for volatility-based stop-loss
    "monte_carlo_runs": 10000,      # Time Machine simulation runs
    "paper_trading": True,          # SAFETY GUARD: Always paper-trade by default
}

# Configurable F&O Index Lot Sizes (auto-overridden by broker master when available)
FNO_LOT_SIZES: Dict[str, int] = {
    "NIFTY": 75,
    "BANKNIFTY": 30,
    "FINNIFTY": 65,
    "SENSEX": 20,
}

# Official Public Broker Instrument Master URLs
BROKER_MASTER_URLS: Dict[str, str] = {
    "dhan": "https://images.dhan.co/api-data/api-scrip-master.csv",
    "upstox": "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz",
    "angel": "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json",
}

CACHE_DIR = ".instrument_cache"
JOURNAL_PATH = "trade_journal.json"

# Nifty 50 Watchlist (from your AI Swing Trader watchlist — verify periodically against NSE)
NIFTY_50: List[Tuple[str, str]] = [
    ("ADANIENT", "Adani Enterprises"), ("ADANIPORTS", "Adani Ports"),
    ("APOLLOHOSP", "Apollo Hospitals"), ("ASIANPAINT", "Asian Paints"),
    ("AXISBANK", "Axis Bank"), ("BAJAJ-AUTO", "Bajaj Auto"),
    ("BAJFINANCE", "Bajaj Finance"), ("BAJAJFINSV", "Bajaj Finserv"),
    ("BEL", "Bharat Electronics"), ("BHARTIARTL", "Bharti Airtel"),
    ("CIPLA", "Cipla"), ("COALINDIA", "Coal India"),
    ("DRREDDY", "Dr Reddy's"), ("EICHERMOT", "Eicher Motors"),
    ("ETERNAL", "Eternal"), ("GRASIM", "Grasim Industries"),
    ("HCLTECH", "HCL Technologies"), ("HDFCBANK", "HDFC Bank"),
    ("HDFCLIFE", "HDFC Life"), ("HEROMOTOCO", "Hero MotoCorp"),
    ("HINDALCO", "Hindalco"), ("HINDUNILVR", "Hindustan Unilever"),
    ("ICICIBANK", "ICICI Bank"), ("INDUSINDBK", "IndusInd Bank"),
    ("INFY", "Infosys"), ("ITC", "ITC"),
    ("JIOFIN", "Jio Financial"), ("JSWSTEEL", "JSW Steel"),
    ("KOTAKBANK", "Kotak Mahindra Bank"), ("LT", "Larsen & Toubro"),
    ("M&M", "Mahindra & Mahindra"), ("MARUTI", "Maruti Suzuki"),
    ("NESTLEIND", "Nestle India"), ("NTPC", "NTPC"),
    ("ONGC", "ONGC"), ("POWERGRID", "Power Grid"),
    ("RELIANCE", "Reliance Industries"), ("SBILIFE", "SBI Life"),
    ("SBIN", "State Bank of India"), ("SHRIRAMFIN", "Shriram Finance"),
    ("SUNPHARMA", "Sun Pharma"), ("TATACONSUM", "Tata Consumer"),
    ("TMPV", "Tata Motors Passenger Vehicles"), ("TATASTEEL", "Tata Steel"),
    ("TCS", "TCS"), ("TECHM", "Tech Mahindra"),
    ("TITAN", "Titan"), ("TRENT", "Trent"),
    ("ULTRACEMCO", "UltraTech Cement"), ("WIPRO", "Wipro"),
]


# =============================================================================
# 2. DATA MODELS
# =============================================================================

@dataclass
class Candle:
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float

    @property
    def dt_ist(self) -> dt.datetime:
        return dt.datetime.fromtimestamp(self.timestamp, tz=IST)


@dataclass
class SignalSetup:
    symbol: str
    company: str
    mode: str                   # "SWING" or "INTRADAY"
    setup_name: str             # "TREND_PULLBACK_SWING", "OVERSOLD_BOUNCE", "ORB_VWAP_BREAKOUT"
    score: int                  # 0 to 100
    entry: float
    stop_loss: float
    target_1: float
    target_2: float
    rr_ratio: float
    ema20: float
    ema50: float
    rsi14: float
    macd_hist: float
    atr14: float
    rvol: float
    candle_pattern: str
    reasons: List[str] = field(default_factory=list)


@dataclass
class SimulationResult:
    runs: int
    win_prob_pct: float
    loss_prob_pct: float
    timeout_prob_pct: float
    expected_r: float
    expected_pnl_inr: float
    median_bars_to_resolve: float
    verdict: str


@dataclass
class PositionPlan:
    symbol: str
    qty: int
    entry: float
    stop_loss: float
    target_1: float
    target_2: float
    capital_required_inr: float
    max_risk_inr: float
    potential_reward_t1_inr: float
    rr_ratio: float
    risk_approved: bool
    risk_notes: List[str] = field(default_factory=list)


@dataclass
class OptionChainSummary:
    index: str
    spot_price: float
    expiry: str
    atm_strike: int
    total_call_oi: int
    total_put_oi: int
    pcr: float
    market_bias: str
    max_call_oi_strike: int
    max_call_oi: int
    max_put_oi_strike: int
    max_put_oi: int
    atm_ce_ltp: float
    atm_pe_ltp: float
    atm_ce_iv: float
    atm_pe_iv: float
    lot_size: int
    suggested_option: str
    suggested_ltp: float
    suggested_lots: int
    estimated_premium_inr: float
    stop_loss_premium: float
    target_premium: float
    notes: List[str] = field(default_factory=list)


@dataclass
class ResolvedInstrument:
    broker: str
    symbol: str
    token: str
    exchange_segment: str
    lot_size: int = 1
    source: str = "live_master"


# =============================================================================
# 3. AUTOMATIC BROKER INSTRUMENT-MASTER CSV/JSON RESOLVER (DAILY CACHED)
# =============================================================================

class InstrumentMasterResolver:
    """
    Downloads and caches today's official broker Instrument Master CSV/JSON once
    per IST day and maps NSE equity symbols & F&O contracts to exact broker tokens:
      - Dhan      -> securityId        (from api-scrip-master.csv)
      - Upstox    -> instrument_key    (from NSE.json.gz)
      - Angel One -> symboltoken       (from OpenAPIScripMaster.json)
    """

    DEMO_TOKENS: Dict[str, Dict[str, str]] = {
        "dhan": {"ADANIENT": "25", "APOLLOHOSP": "157", "RELIANCE": "2885", "TCS": "11536", "HDFCBANK": "1333", "INFY": "1594"},
        "upstox": {
            "ADANIENT": "NSE_EQ|INE423A01024",
            "APOLLOHOSP": "NSE_EQ|INE437A01024",
            "RELIANCE": "NSE_EQ|INE002A01018",
            "TCS": "NSE_EQ|INE467B01029",
            "HDFCBANK": "NSE_EQ|INE040A01034",
            "INFY": "NSE_EQ|INE009A01021",
        },
        "angel": {"ADANIENT": "25", "APOLLOHOSP": "157", "RELIANCE": "2885", "TCS": "11536", "HDFCBANK": "1333", "INFY": "1594"},
    }

    def __init__(self, broker: str, demo: bool = False, refresh: bool = False):
        self.broker = broker.strip().lower()
        self.demo = demo
        self.refresh = refresh
        self._equity_map: Dict[str, ResolvedInstrument] = {}
        self._loaded = False

    def _cache_path(self) -> str:
        os.makedirs(CACHE_DIR, exist_ok=True)
        today = now_ist().strftime("%Y-%m-%d")
        ext = "csv" if self.broker == "dhan" else "json"
        return os.path.join(CACHE_DIR, f"{self.broker}_master_{today}.{ext}")

    def _download_or_read_cache(self) -> str:
        path = self._cache_path()
        if os.path.exists(path) and not self.refresh and os.path.getsize(path) > 100:
            return path

        url = BROKER_MASTER_URLS[self.broker]
        print(f"  [Auto-CSV] Downloading {self.broker.upper()} instrument master...")
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()

        if url.endswith(".gz") or resp.info().get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)

        with open(path, "wb") as f:
            f.write(raw)
        print(f"  [Auto-CSV] Cached locally -> {path}")
        return path

    def load(self) -> None:
        if self._loaded or self.broker == "paper":
            self._loaded = True
            return

        if self.demo:
            demo_map = self.DEMO_TOKENS.get(self.broker, {})
            for sym, tok in demo_map.items():
                self._equity_map[sym] = ResolvedInstrument(
                    broker=self.broker.upper(),
                    symbol=sym,
                    token=tok,
                    exchange_segment="NSE_EQ",
                    lot_size=1,
                    source="demo_cache",
                )
            self._loaded = True
            return

        try:
            path = self._download_or_read_cache()
            if self.broker == "dhan":
                self._parse_dhan_csv(path)
            elif self.broker == "upstox":
                self._parse_upstox_json(path)
            elif self.broker == "angel":
                self._parse_angel_json(path)
        except Exception as exc:
            print(f"  [Auto-CSV Warning] Could not load {self.broker.upper()} master: {exc}")
        finally:
            self._loaded = True

    def _parse_dhan_csv(self, path: str) -> None:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.DictReader(f)
            for row in reader:
                exch = (row.get("SEM_EXM_EXCH_ID") or "").strip().upper()
                inst = (row.get("SEM_INSTRUMENT_NAME") or "").strip().upper()
                seg = (row.get("SEM_SEGMENT") or "").strip().upper()
                sym = (row.get("SEM_TRADING_SYMBOL") or "").strip().upper()
                sec_id = (row.get("SEM_SMST_SECURITY_ID") or "").strip()
                if exch == "NSE" and (inst == "EQUITY" or seg == "E") and sym and sec_id:
                    clean_sym = sym.replace("-EQ", "")
                    self._equity_map[clean_sym] = ResolvedInstrument(
                        broker="DHAN",
                        symbol=clean_sym,
                        token=sec_id,
                        exchange_segment="NSE_EQ",
                        lot_size=int(float(row.get("SEM_LOT_UNITS") or 1)),
                        source="dhan_csv",
                    )

    def _parse_upstox_json(self, path: str) -> None:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            items = json.load(f)
        for row in items:
            if (row.get("segment") or "").upper() == "NSE_EQ" and (row.get("instrument_type") or "").upper() == "EQ":
                sym = (row.get("trading_symbol") or "").strip().upper()
                key = (row.get("instrument_key") or "").strip()
                if sym and key:
                    self._equity_map[sym] = ResolvedInstrument(
                        broker="UPSTOX",
                        symbol=sym,
                        token=key,
                        exchange_segment="NSE_EQ",
                        lot_size=int(row.get("lot_size") or 1),
                        source="upstox_json",
                    )

    def _parse_angel_json(self, path: str) -> None:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            items = json.load(f)
        for row in items:
            if (row.get("exch_seg") or "").upper() == "NSE":
                sym_raw = (row.get("symbol") or "").strip().upper()
                if sym_raw.endswith("-EQ"):
                    clean_sym = sym_raw[:-3]
                    tok = str(row.get("token") or "").strip()
                    if clean_sym and tok:
                        self._equity_map[clean_sym] = ResolvedInstrument(
                            broker="ANGEL",
                            symbol=clean_sym,
                            token=tok,
                            exchange_segment="NSE",
                            lot_size=int(row.get("lotsize") or 1),
                            source="angel_json",
                        )

    def resolve_equity(self, symbol: str) -> Optional[ResolvedInstrument]:
        if not self._loaded:
            self.load()
        return self._equity_map.get(symbol.strip().upper().replace(".NS", ""))


# =============================================================================
# 4. IST MARKET HOURS & YAHOO FINANCE DATA FETCHER (ZERO DEPENDENCIES)
# =============================================================================

def now_ist() -> dt.datetime:
    return dt.datetime.now(tz=IST)


def is_nse_market_open(check_dt: Optional[dt.datetime] = None) -> Tuple[bool, str]:
    t = check_dt or now_ist()
    if t.weekday() >= 5:
        return False, f"Weekend ({t.strftime('%A')}) — NSE Closed"
    hm = t.hour * 60 + t.minute
    if 9 * 60 + 15 <= hm <= 15 * 60 + 30:
        return True, f"NSE Live Session ({t.strftime('%H:%M IST')})"
    if hm < 9 * 60 + 15:
        return False, f"Pre-Market ({t.strftime('%H:%M IST')}) — Opens at 09:15 IST"
    return False, f"Post-Market ({t.strftime('%H:%M IST')}) — Closed at 15:30 IST"


def to_nse_yahoo_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if s.startswith("^") or s.endswith(".NS") or s.endswith(".BO"):
        return s
    return f"{s}.NS"


def fetch_yahoo_candles(
    symbol: str,
    interval: str = "1d",
    range_str: str = "6mo",
    timeout: int = 12,
) -> List[Candle]:
    yf_sym = urllib.parse.quote(to_nse_yahoo_symbol(symbol))
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{yf_sym}"
        f"?interval={interval}&range={range_str}&includePrePost=false"
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    results = (data.get("chart") or {}).get("result") or []
    if not results:
        raise ValueError(f"No chart data returned for {symbol}")

    r0 = results[0]
    timestamps = r0.get("timestamp") or []
    quote = ((r0.get("indicators") or {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    vols = quote.get("volume") or []

    candles: List[Candle] = []
    for ts, o, h, l, c, v in zip(timestamps, opens, highs, lows, closes, vols):
        if None in (o, h, l, c) or o <= 0 or c <= 0:
            continue
        candles.append(
            Candle(
                timestamp=int(ts),
                open=float(o),
                high=float(h),
                low=float(l),
                close=float(c),
                volume=float(v or 0.0),
            )
        )
    return candles


def generate_synthetic_candles(
    base_price: float = 1450.0,
    count: int = 120,
    interval_sec: int = 86400,
    seed: int = 42,
    pullback_ending: bool = True,
) -> List[Candle]:
    rng = random.Random(seed)
    start_ts = int(time.time()) - count * interval_sec
    price = base_price
    candles: List[Candle] = []

    for i in range(count):
        if pullback_ending and i < count - 6:
            drift = 0.0028
        elif pullback_ending and count - 6 <= i < count - 1:
            drift = -0.0045
        elif pullback_ending and i == count - 1:
            drift = 0.0140
        else:
            drift = 0.0008

        ret = drift + rng.gauss(0, 0.011)
        o = price
        c = max(10.0, o * (1.0 + ret))
        spread = abs(c - o) + o * rng.uniform(0.003, 0.012)
        h = max(o, c) + spread * rng.uniform(0.15, 0.45)
        l = min(o, c) - spread * rng.uniform(0.15, 0.45)
        vol = rng.uniform(1_200_000, 2_200_000)
        if pullback_ending and i == count - 1:
            vol *= 1.85
        candles.append(
            Candle(
                timestamp=start_ts + i * interval_sec,
                open=round(o, 2),
                high=round(h, 2),
                low=round(l, 2),
                close=round(c, 2),
                volume=round(vol, 0),
            )
        )
        price = c
    return candles


# =============================================================================
# 5. TECHNICAL INDICATORS ENGINE (EMA, RSI, MACD, ATR, VWAP, CANDLESTICKS)
# =============================================================================

def calc_ema(values: List[float], period: int) -> List[float]:
    if not values:
        return []
    k = 2.0 / (period + 1.0)
    ema = [values[0]]
    for v in values[1:]:
        ema.append(v * k + ema[-1] * (1.0 - k))
    return ema


def calc_rsi(closes: List[float], period: int = 14) -> List[float]:
    if len(closes) < period + 1:
        return [50.0] * len(closes)
    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(d, 0.0) for d in deltas]
    losses = [max(-d, 0.0) for d in deltas]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    rsi = [50.0] * period

    def _to_rsi(g: float, l: float) -> float:
        if l == 0:
            return 100.0 if g > 0 else 50.0
        rs = g / l
        return 100.0 - (100.0 / (1.0 + rs))

    rsi.append(_to_rsi(avg_gain, avg_loss))
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        rsi.append(_to_rsi(avg_gain, avg_loss))
    return rsi


def calc_macd(
    closes: List[float], fast: int = 12, slow: int = 26, signal: int = 9
) -> Tuple[List[float], List[float], List[float]]:
    ema_fast = calc_ema(closes, fast)
    ema_slow = calc_ema(closes, slow)
    macd_line = [f - s for f, s in zip(ema_fast, ema_slow)]
    signal_line = calc_ema(macd_line, signal)
    hist = [m - s for m, s in zip(macd_line, signal_line)]
    return macd_line, signal_line, hist


def calc_atr(candles: List[Candle], period: int = 14) -> List[float]:
    if not candles:
        return []
    trs = [candles[0].high - candles[0].low]
    for i in range(1, len(candles)):
        prev_c = candles[i - 1].close
        c = candles[i]
        tr = max(c.high - c.low, abs(c.high - prev_c), abs(c.low - prev_c))
        trs.append(tr)
    if len(trs) < period:
        return trs
    atr = [sum(trs[:period]) / period] * period
    for tr in trs[period:]:
        atr.append((atr[-1] * (period - 1) + tr) / period)
    return atr


def calc_vwap(candles: List[Candle]) -> List[float]:
    cum_pv = 0.0
    cum_v = 0.0
    out: List[float] = []
    for c in candles:
        typical = (c.high + c.low + c.close) / 3.0
        v = max(c.volume, 1.0)
        cum_pv += typical * v
        cum_v += v
        out.append(cum_pv / cum_v)
    return out


def detect_bullish_candle(candles: List[Candle]) -> str:
    if len(candles) < 2:
        return "None"
    prev, curr = candles[-2], candles[-1]
    body = curr.close - curr.open
    full_range = max(curr.high - curr.low, 1e-6)
    lower_wick = min(curr.open, curr.close) - curr.low
    upper_wick = curr.high - max(curr.open, curr.close)

    if (
        prev.close < prev.open
        and curr.close > curr.open
        and curr.open <= prev.close
        and curr.close >= prev.open
    ):
        return "Bullish Engulfing"
    if lower_wick >= 2.0 * abs(body) and upper_wick <= 0.35 * full_range and curr.close >= curr.open:
        return "Bullish Hammer"
    if body > 0 and (body / full_range) >= 0.65:
        return "Strong Bullish Candle"
    return "Neutral"


# =============================================================================
# 6. STRATEGY SCANNERS (SWING PULLBACK + INTRADAY ORB/VWAP)
# =============================================================================

def analyze_swing_setup(
    symbol: str, company: str, candles: List[Candle], cfg: Dict
) -> Optional[SignalSetup]:
    if len(candles) < 55:
        return None

    closes = [c.close for c in candles]
    vols = [c.volume for c in candles]

    ema20 = calc_ema(closes, 20)
    ema50 = calc_ema(closes, 50)
    rsi = calc_rsi(closes, 14)
    _, _, macd_hist = calc_macd(closes, 12, 26, 9)
    atr = calc_atr(candles, 14)

    curr = candles[-1]
    e20, e50 = ema20[-1], ema50[-1]
    r_now, r_prev = rsi[-1], rsi[-2]
    mh_now, mh_prev = macd_hist[-1], macd_hist[-2]
    atr_now = max(atr[-1], curr.close * 0.008)

    avg_vol20 = sum(vols[-21:-1]) / 20.0 if len(vols) >= 21 else max(sum(vols) / len(vols), 1.0)
    rvol = curr.volume / avg_vol20 if avg_vol20 > 0 else 1.0
    pattern = detect_bullish_candle(candles)

    dist_ema20_pct = ((curr.close - e20) / e20) * 100.0
    recent_swing_low = min(c.low for c in candles[-7:])

    score = 0
    reasons: List[str] = []
    setup_name = ""

    if e20 > e50 and curr.close > e50:
        score += 25
        reasons.append(f"Uptrend intact (EMA20 ₹{e20:.1f} > EMA50 ₹{e50:.1f})")
        if -2.5 <= dist_ema20_pct <= 3.5:
            score += 25
            reasons.append(f"Pullback near EMA20 ({dist_ema20_pct:+.1f}%)")
            setup_name = "TREND_PULLBACK_SWING"
        elif 3.5 < dist_ema20_pct <= 6.0:
            score += 10
            reasons.append(f"Momentum continuation (+{dist_ema20_pct:.1f}% above EMA20)")
            setup_name = "TREND_CONTINUATION"

        if 40.0 <= r_now <= 68.0 and r_now >= r_prev:
            score += 15
            reasons.append(f"RSI(14) healthy & rising ({r_prev:.1f} -> {r_now:.1f})")
        if mh_now > mh_prev:
            score += 15
            reasons.append("MACD momentum turning bullish")
        if rvol >= 1.2:
            score += 10
            reasons.append(f"Volume confirmation ({rvol:.2f}x 20D avg)")
        if pattern != "Neutral":
            score += 10
            reasons.append(f"Price action: {pattern}")

    elif r_now <= 38.0 and r_now > r_prev and curr.close > curr.open:
        setup_name = "OVERSOLD_BOUNCE"
        score = 55
        reasons.append(f"Oversold RSI bounce ({r_prev:.1f} -> {r_now:.1f})")
        if rvol >= 1.25:
            score += 15
            reasons.append(f"Strong reversal volume ({rvol:.2f}x avg)")
        if pattern != "Neutral":
            score += 15
            reasons.append(f"Price action: {pattern}")

    if not setup_name or score < 60:
        return None

    entry = round(curr.close, 2)
    atr_stop = entry - (cfg["atr_stop_multiplier"] * atr_now)
    raw_stop = min(atr_stop, recent_swing_low * 0.995)
    if (entry - raw_stop) / entry > 0.08:
        raw_stop = entry - (cfg["atr_stop_multiplier"] * atr_now)
    stop_loss = round(max(0.05, raw_stop), 2)
    risk_per_share = max(entry - stop_loss, 0.05)

    target_1 = round(entry + risk_per_share * cfg["target1_rr"], 2)
    target_2 = round(entry + risk_per_share * cfg["target2_rr"], 2)
    rr_ratio = round((target_1 - entry) / risk_per_share, 2)

    return SignalSetup(
        symbol=symbol,
        company=company,
        mode="SWING",
        setup_name=setup_name,
        score=min(score, 100),
        entry=entry,
        stop_loss=stop_loss,
        target_1=target_1,
        target_2=target_2,
        rr_ratio=rr_ratio,
        ema20=round(e20, 2),
        ema50=round(e50, 2),
        rsi14=round(r_now, 1),
        macd_hist=round(mh_now, 3),
        atr14=round(atr_now, 2),
        rvol=round(rvol, 2),
        candle_pattern=pattern,
        reasons=reasons,
    )


def analyze_intraday_orb(
    symbol: str, company: str, candles: List[Candle], cfg: Dict
) -> Optional[SignalSetup]:
    if len(candles) < 20:
        return None

    latest_date = candles[-1].dt_ist.date()
    day_bars = [c for c in candles if c.dt_ist.date() == latest_date]
    if len(day_bars) < 4:
        day_bars = candles[-20:]

    or_bars = day_bars[:3]
    or_high = max(c.high for c in or_bars)
    or_low = min(c.low for c in or_bars)

    closes = [c.close for c in candles]
    ema20 = calc_ema(closes, 20)
    ema50 = calc_ema(closes, 50)
    rsi = calc_rsi(closes, 14)
    _, _, macd_hist = calc_macd(closes, 12, 26, 9)
    atr = calc_atr(candles, 14)
    vwap = calc_vwap(day_bars)

    curr = day_bars[-1]
    curr_vwap = vwap[-1]
    avg_vol = sum(c.volume for c in day_bars[:-1]) / max(len(day_bars) - 1, 1)
    rvol = curr.volume / avg_vol if avg_vol > 0 else 1.0
    pattern = detect_bullish_candle(day_bars)

    score = 0
    reasons: List[str] = []

    if curr.close > or_high:
        score += 35
        reasons.append(f"Broke 15m Opening Range High (₹{or_high:.2f})")
    if curr.close > curr_vwap:
        score += 25
        reasons.append(f"Trading above VWAP (₹{curr_vwap:.2f})")
    if 52.0 <= rsi[-1] <= 75.0:
        score += 15
        reasons.append(f"Intraday momentum RSI {rsi[-1]:.1f}")
    if rvol >= 1.3:
        score += 15
        reasons.append(f"Volume surge ({rvol:.2f}x intraday avg)")
    if pattern != "Neutral":
        score += 10
        reasons.append(f"Candle: {pattern}")

    if score < 60:
        return None

    entry = round(curr.close, 2)
    stop_loss = round(max(or_low, curr_vwap - atr[-1]), 2)
    if stop_loss >= entry:
        stop_loss = round(entry - max(atr[-1], entry * 0.005), 2)
    risk = max(entry - stop_loss, 0.05)
    target_1 = round(entry + risk * cfg["target1_rr"], 2)
    target_2 = round(entry + risk * cfg["target2_rr"], 2)
    rr_ratio = round((target_1 - entry) / risk, 2)

    return SignalSetup(
        symbol=symbol,
        company=company,
        mode="INTRADAY",
        setup_name="ORB_VWAP_BREAKOUT",
        score=min(score, 100),
        entry=entry,
        stop_loss=stop_loss,
        target_1=target_1,
        target_2=target_2,
        rr_ratio=rr_ratio,
        ema20=round(ema20[-1], 2),
        ema50=round(ema50[-1], 2),
        rsi14=round(rsi[-1], 1),
        macd_hist=round(macd_hist[-1], 3),
        atr14=round(atr[-1], 2),
        rvol=round(rvol, 2),
        candle_pattern=pattern,
        reasons=reasons,
    )


# =============================================================================
# 7. F&O OPTION-CHAIN ANALYZER (PCR, MAX CALL/PUT OI, LOT-SIZE SIZER)
# =============================================================================

def fetch_nse_option_chain(index: str = "NIFTY", timeout: int = 12) -> Dict:
    idx = index.strip().upper()
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip",
        "Referer": "https://www.nseindia.com/option-chain",
    }

    def _get(url: str) -> bytes:
        req = urllib.request.Request(url, headers=headers)
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read()
            if resp.info().get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return raw

    _get("https://www.nseindia.com/option-chain")
    time.sleep(0.4)
    raw_json = _get(f"https://www.nseindia.com/api/option-chain-indices?symbol={urllib.parse.quote(idx)}")
    return json.loads(raw_json.decode("utf-8"))


def generate_demo_option_chain(index: str = "NIFTY") -> Dict:
    idx = index.strip().upper()
    spot_map = {"NIFTY": 24420.0, "BANKNIFTY": 52180.0, "FINNIFTY": 24110.0, "SENSEX": 80250.0}
    step_map = {"NIFTY": 50, "BANKNIFTY": 100, "FINNIFTY": 50, "SENSEX": 100}
    spot = spot_map.get(idx, 24420.0)
    step = step_map.get(idx, 50)
    atm = int(round(spot / step) * step)
    expiry = (now_ist() + dt.timedelta(days=4)).strftime("%d-%b-%Y")

    rows = []
    rng = random.Random(77)
    for k in range(-8, 9):
        strike = atm + k * step
        dist = abs(strike - spot)
        ce_oi = int((180000 - dist * 120) * rng.uniform(0.8, 1.35))
        pe_oi = int((215000 - dist * 110) * rng.uniform(0.8, 1.35))
        if k == 4:
            ce_oi = 420000
        if k == -4:
            pe_oi = 490000
        ce_ltp = max(4.0, round(max(spot - strike, 0.0) + max(145.0 - dist * 0.25, 8.0), 2))
        pe_ltp = max(4.0, round(max(strike - spot, 0.0) + max(140.0 - dist * 0.25, 8.0), 2))
        rows.append(
            {
                "strikePrice": strike,
                "expiryDate": expiry,
                "CE": {"openInterest": max(5000, ce_oi), "lastPrice": ce_ltp, "impliedVolatility": round(13.5 + abs(k) * 0.35, 2)},
                "PE": {"openInterest": max(5000, pe_oi), "lastPrice": pe_ltp, "impliedVolatility": round(14.1 + abs(k) * 0.4, 2)},
            }
        )
    return {"records": {"underlyingValue": spot, "expiryDates": [expiry], "data": rows}}


def analyze_fno_option_chain(
    index: str, cfg: Dict, demo: bool = False
) -> OptionChainSummary:
    idx = index.strip().upper()
    payload = generate_demo_option_chain(idx) if demo else fetch_nse_option_chain(idx)

    records = payload.get("records") or {}
    spot = float(records.get("underlyingValue") or 0.0)
    expiries = records.get("expiryDates") or []
    nearest_expiry = expiries[0] if expiries else "N/A"
    raw_data = records.get("data") or []

    chain = [row for row in raw_data if row.get("expiryDate") == nearest_expiry] or raw_data
    if not chain:
        raise ValueError(f"Empty option chain for {idx}")

    total_ce_oi = total_pe_oi = 0
    max_ce_oi, max_ce_strike = -1, 0
    max_pe_oi, max_pe_strike = -1, 0

    atm_row = min(chain, key=lambda r: abs(float(r.get("strikePrice", 0)) - spot))
    atm_strike = int(atm_row.get("strikePrice", 0))

    for row in chain:
        strike = int(row.get("strikePrice", 0))
        ce = row.get("CE") or {}
        pe = row.get("PE") or {}
        ce_oi = int(ce.get("openInterest") or 0)
        pe_oi = int(pe.get("openInterest") or 0)
        total_ce_oi += ce_oi
        total_pe_oi += pe_oi
        if ce_oi > max_ce_oi:
            max_ce_oi, max_ce_strike = ce_oi, strike
        if pe_oi > max_pe_oi:
            max_pe_oi, max_pe_strike = pe_oi, strike

    pcr = round(total_pe_oi / max(total_ce_oi, 1), 2)
    if pcr >= 1.50:
        bias = "BULLISH (OVERBOUGHT — WATCH FOR REVERSAL)"
    elif pcr >= 1.15:
        bias = "BULLISH (PUT WRITERS SUPPORTING)"
    elif pcr <= 0.70:
        bias = "BEARISH (OVERSOLD — WATCH FOR BOUNCE)"
    elif pcr <= 0.85:
        bias = "BEARISH (CALL WRITERS DOMINATING)"
    else:
        bias = "NEUTRAL / RANGE-BOUND"

    atm_ce = atm_row.get("CE") or {}
    atm_pe = atm_row.get("PE") or {}
    ce_ltp = float(atm_ce.get("lastPrice") or 0.0)
    pe_ltp = float(atm_pe.get("lastPrice") or 0.0)
    ce_iv = float(atm_ce.get("impliedVolatility") or 0.0)
    pe_iv = float(atm_pe.get("impliedVolatility") or 0.0)

    lot_size = FNO_LOT_SIZES.get(idx, 50)
    opt_type = "CE" if pcr >= 1.0 else "PE"
    opt_ltp = ce_ltp if opt_type == "CE" else pe_ltp
    suggested_opt = f"{idx} {nearest_expiry} {atm_strike} {opt_type}"

    sl_prem = round(opt_ltp * 0.75, 2)
    tgt_prem = round(opt_ltp * 1.50, 2)
    cost_per_lot = opt_ltp * lot_size
    risk_per_lot = (opt_ltp - sl_prem) * lot_size

    capital = float(cfg["capital_inr"])
    max_risk_inr = capital * (float(cfg["risk_per_trade_pct"]) / 100.0)
    investable = capital * (1.0 - float(cfg["cash_buffer_pct"]) / 100.0)

    lots_by_cap = int(math.floor(investable / max(cost_per_lot, 1.0)))
    lots_by_risk = int(math.floor(max_risk_inr / max(risk_per_lot, 1.0)))
    suggested_lots = max(0, min(lots_by_cap, lots_by_risk))

    notes: List[str] = []
    if lots_by_cap == 0:
        notes.append(f"1 Lot cost (₹{cost_per_lot:,.0f}) exceeds investable capital (₹{investable:,.0f}).")
    elif lots_by_risk == 0:
        notes.append(
            f"1 Lot risk at 25% SL (₹{risk_per_lot:,.0f}) exceeds {cfg['risk_per_trade_pct']}% risk budget "
            f"(₹{max_risk_inr:,.0f}) — reduce risk or paper-trade only."
        )
    else:
        notes.append(f"Safe lot sizing PASSED: {suggested_lots} lot(s) ({suggested_lots * lot_size} qty).")
    notes.append(f"Key Support (Max Put OI): {max_pe_strike} | Key Resistance (Max Call OI): {max_ce_strike}")

    return OptionChainSummary(
        index=idx,
        spot_price=round(spot, 2),
        expiry=nearest_expiry,
        atm_strike=atm_strike,
        total_call_oi=total_ce_oi,
        total_put_oi=total_pe_oi,
        pcr=pcr,
        market_bias=bias,
        max_call_oi_strike=max_ce_strike,
        max_call_oi=max_ce_oi,
        max_put_oi_strike=max_pe_strike,
        max_put_oi=max_pe_oi,
        atm_ce_ltp=round(ce_ltp, 2),
        atm_pe_ltp=round(pe_ltp, 2),
        atm_ce_iv=round(ce_iv, 2),
        atm_pe_iv=round(pe_iv, 2),
        lot_size=lot_size,
        suggested_option=suggested_opt,
        suggested_ltp=round(opt_ltp, 2),
        suggested_lots=suggested_lots,
        estimated_premium_inr=round(suggested_lots * cost_per_lot, 2),
        stop_loss_premium=sl_prem,
        target_premium=tgt_prem,
        notes=notes,
    )


def print_fno_report(summary: OptionChainSummary) -> str:
    lines = [
        "=" * 66,
        f"  F&O OPTION CHAIN: {summary.index}  |  Expiry: {summary.expiry}",
        "=" * 66,
        f"  Spot Price       : ₹{summary.spot_price:,.2f}      ATM Strike : {summary.atm_strike}",
        f"  PCR (Put/Call)   : {summary.pcr:.2f}           Bias       : {summary.market_bias}",
        f"  Max Call OI (Res): {summary.max_call_oi_strike} ({summary.max_call_oi:,} OI)",
        f"  Max Put OI (Sup) : {summary.max_put_oi_strike} ({summary.max_put_oi:,} OI)",
        f"  ATM CE / PE LTP  : ₹{summary.atm_ce_ltp:.2f} (IV {summary.atm_ce_iv}%) / ₹{summary.atm_pe_ltp:.2f} (IV {summary.atm_pe_iv}%)",
        "-" * 66,
        f"  SUGGESTED CONTRACT : {summary.suggested_option} (Lot Size: {summary.lot_size})",
        f"  Entry LTP: ₹{summary.suggested_ltp:.2f} | SL (-25%): ₹{summary.stop_loss_premium:.2f} | Target (+50%): ₹{summary.target_premium:.2f}",
        f"  Safe Lots: {summary.suggested_lots} lot(s) | Capital Required: ₹{summary.estimated_premium_inr:,.2f}",
        "-" * 66,
        "  NOTES:",
    ]
    for n in summary.notes:
        lines.append(f"    • {n}")
    lines.append("=" * 66)
    report = "\n".join(lines)
    print(report)
    return report


# =============================================================================
# 8. TIME MACHINE — 10,000-RUN MONTE CARLO OUTCOME SIMULATOR
# =============================================================================

def run_time_machine(
    candles: List[Candle],
    entry: float,
    stop_loss: float,
    target: float,
    runs: int = 10000,
    horizon_bars: int = 15,
    risk_inr: float = 200.0,
    seed: int = 108,
) -> SimulationResult:
    if len(candles) < 15 or entry <= stop_loss or target <= entry:
        return SimulationResult(0, 0.0, 0.0, 100.0, 0.0, 0.0, 0.0, "INSUFFICIENT_DATA")

    pool: List[Tuple[float, float, float]] = []
    for i in range(1, len(candles)):
        prev_c = candles[i - 1].close
        c = candles[i]
        if prev_c <= 0:
            continue
        pool.append(((c.high - prev_c) / prev_c, (c.low - prev_c) / prev_c, (c.close - prev_c) / prev_c))

    rng = random.Random(seed)
    wins = losses = timeouts = 0
    resolve_bars: List[int] = []
    r_outcomes: List[float] = []
    risk_per_share = entry - stop_loss
    rr = (target - entry) / risk_per_share
    pool_len = len(pool)

    for _ in range(runs):
        price = entry
        resolved = False
        for step in range(1, horizon_bars + 1):
            r_h, r_l, r_c = pool[rng.randrange(pool_len)]
            if price * (1.0 + r_l) <= stop_loss:
                losses += 1
                r_outcomes.append(-1.0)
                resolve_bars.append(step)
                resolved = True
                break
            if price * (1.0 + r_h) >= target:
                wins += 1
                r_outcomes.append(rr)
                resolve_bars.append(step)
                resolved = True
                break
            price = max(0.05, price * (1.0 + r_c))

        if not resolved:
            timeouts += 1
            r_outcomes.append((price - entry) / risk_per_share)
            resolve_bars.append(horizon_bars)

    win_p = (wins / runs) * 100.0
    loss_p = (losses / runs) * 100.0
    timeout_p = (timeouts / runs) * 100.0
    exp_r = sum(r_outcomes) / runs
    exp_pnl = exp_r * risk_inr
    med_bars = statistics.median(resolve_bars) if resolve_bars else float(horizon_bars)

    if exp_r >= 0.25 and win_p >= 45.0:
        verdict = "STRONG EDGE"
    elif exp_r > 0.0:
        verdict = "MODERATE EDGE"
    else:
        verdict = "AVOID (NEGATIVE EV)"

    return SimulationResult(
        runs=runs,
        win_prob_pct=round(win_p, 1),
        loss_prob_pct=round(loss_p, 1),
        timeout_prob_pct=round(timeout_p, 1),
        expected_r=round(exp_r, 3),
        expected_pnl_inr=round(exp_pnl, 2),
        median_bars_to_resolve=round(med_bars, 1),
        verdict=verdict,
    )


# =============================================================================
# 9. POSITION SIZER & PRE-TRADE RISK GUARD
# =============================================================================

def size_and_validate_trade(
    setup: SignalSetup,
    cfg: Dict,
    sim: Optional[SimulationResult] = None,
    open_positions_count: int = 0,
    daily_loss_so_far_inr: float = 0.0,
) -> PositionPlan:
    capital = float(cfg["capital_inr"])
    max_risk_inr = capital * (float(cfg["risk_per_trade_pct"]) / 100.0)
    investable_cap = capital * (1.0 - float(cfg["cash_buffer_pct"]) / 100.0)
    max_single_stock_cap = capital * (float(cfg["max_position_pct"]) / 100.0)
    max_daily_loss_inr = capital * (float(cfg["max_daily_loss_pct"]) / 100.0)

    risk_per_share = max(setup.entry - setup.stop_loss, 0.05)
    qty_by_risk = int(math.floor(max_risk_inr / risk_per_share))
    qty_by_cap = int(math.floor(min(investable_cap, max_single_stock_cap) / setup.entry))
    qty = max(0, min(qty_by_risk, qty_by_cap))

    notes: List[str] = []
    approved = True

    if qty == 0:
        approved = False
        notes.append(
            f"Qty = 0: Risk budget (₹{max_risk_inr:.0f}) or position cap "
            f"(₹{max_single_stock_cap:.0f}) too small for ₹{setup.entry:.2f} stock."
        )
    if setup.rr_ratio < float(cfg["min_rr_ratio"]):
        approved = False
        notes.append(f"R:R {setup.rr_ratio:.2f} is below minimum {cfg['min_rr_ratio']}.")
    if open_positions_count >= int(cfg["max_open_positions"]):
        approved = False
        notes.append(f"Max open positions ({cfg['max_open_positions']}) reached.")
    if daily_loss_so_far_inr >= max_daily_loss_inr:
        approved = False
        notes.append(f"Daily loss limit (₹{max_daily_loss_inr:.0f}) hit — trading paused.")
    if sim is not None and sim.expected_r <= 0:
        approved = False
        notes.append(f"Time Machine rejected: Negative Expected Value ({sim.expected_r:+.2f}R).")
    if approved:
        notes.append("All pre-trade risk checks PASSED.")

    return PositionPlan(
        symbol=setup.symbol,
        qty=qty,
        entry=setup.entry,
        stop_loss=setup.stop_loss,
        target_1=setup.target_1,
        target_2=setup.target_2,
        capital_required_inr=round(qty * setup.entry, 2),
        max_risk_inr=round(qty * risk_per_share, 2),
        potential_reward_t1_inr=round(qty * (setup.target_1 - setup.entry), 2),
        rr_ratio=setup.rr_ratio,
        risk_approved=approved,
        risk_notes=notes,
    )


# =============================================================================
# 10. MULTI-BROKER ADAPTER (DHANHQ v2, UPSTOX v2, ANGEL ONE SMARTAPI)
# =============================================================================

class MultiBrokerExecutor:
    """
    Unified Indian Broker Order Adapter with Automatic CSV/JSON Token Lookup
    and Double-Lock Paper-Trading Safety.
    """

    def __init__(
        self,
        broker: str = "paper",
        live_flag: bool = False,
        resolver: Optional[InstrumentMasterResolver] = None,
    ):
        self.broker = broker.strip().lower()
        self.resolver = resolver
        env_live = os.environ.get("LIVE_TRADING", "false").strip().lower() == "true"
        self.live_enabled = bool(live_flag and env_live and self.broker != "paper")

    def _build_payload(
        self,
        symbol: str,
        qty: int,
        price: float,
        side: str = "BUY",
        product: str = "CNC",
        security_id: str = "",
    ) -> Tuple[str, Dict[str, str], Dict]:
        resolved_token = security_id
        if not resolved_token and self.resolver is not None:
            match = self.resolver.resolve_equity(symbol)
            if match:
                resolved_token = match.token

        if self.broker == "dhan":
            url = "https://api.dhan.co/v2/orders"
            headers = {
                "Content-Type": "application/json",
                "access-token": os.environ.get("DHAN_ACCESS_TOKEN", ""),
            }
            payload = {
                "dhanClientId": os.environ.get("DHAN_CLIENT_ID", ""),
                "transactionType": side.upper(),
                "exchangeSegment": "NSE_EQ",
                "productType": "CNC" if product == "CNC" else "INTRADAY",
                "orderType": "LIMIT",
                "validity": "DAY",
                "securityId": resolved_token or f"<UNRESOLVED_DHAN_ID:{symbol}>",
                "quantity": qty,
                "price": price,
            }
            return url, headers, payload

        if self.broker == "upstox":
            url = "https://api.upstox.com/v2/order/place"
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {os.environ.get('UPSTOX_ACCESS_TOKEN', '')}",
            }
            payload = {
                "quantity": qty,
                "product": "D" if product == "CNC" else "I",
                "validity": "DAY",
                "price": price,
                "tag": "indian_ai_engine",
                "instrument_token": resolved_token or f"<UNRESOLVED_UPSTOX_KEY:{symbol}>",
                "order_type": "LIMIT",
                "transaction_type": side.upper(),
                "disclosed_quantity": 0,
                "trigger_price": 0,
                "is_amo": False,
            }
            return url, headers, payload

        if self.broker == "angel":
            url = "https://apiconnect.angelone.in/rest/secure/angelbroking/order/v1/placeOrder"
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-UserType": "USER",
                "X-SourceID": "WEB",
                "X-PrivateKey": os.environ.get("ANGEL_API_KEY", ""),
                "Authorization": f"Bearer {os.environ.get('ANGEL_JWT_TOKEN', '')}",
            }
            payload = {
                "variety": "NORMAL",
                "tradingsymbol": f"{symbol}-EQ",
                "symboltoken": resolved_token or f"<UNRESOLVED_ANGEL_TOKEN:{symbol}>",
                "transactiontype": side.upper(),
                "exchange": "NSE",
                "ordertype": "LIMIT",
                "producttype": "DELIVERY" if product == "CNC" else "INTRADAY",
                "duration": "DAY",
                "price": str(price),
                "quantity": str(qty),
            }
            return url, headers, payload

        return "paper://local-simulator", {}, {
            "broker": "PAPER",
            "symbol": symbol,
            "side": side.upper(),
            "qty": qty,
            "price": price,
            "product": product,
        }

    def execute_order(
        self,
        symbol: str,
        qty: int,
        price: float,
        side: str = "BUY",
        product: str = "CNC",
        security_id: str = "",
    ) -> Dict:
        url, headers, payload = self._build_payload(symbol, qty, price, side, product, security_id)
        token_val = (
            payload.get("securityId")
            or payload.get("instrument_token")
            or payload.get("symboltoken")
            or "PAPER"
        )

        if not self.live_enabled:
            return {
                "status": "PAPER_SIMULATED",
                "broker": self.broker.upper(),
                "resolved_token": token_val,
                "endpoint": url,
                "payload": payload,
                "note": "No live order sent (set LIVE_TRADING=true and pass --live to enable).",
            }

        if any(str(v).startswith("<UNRESOLVED_") for v in payload.values()):
            return {
                "status": "BLOCKED_UNRESOLVED_TOKEN",
                "broker": self.broker.upper(),
                "resolved_token": token_val,
                "note": "Auto-CSV could not resolve broker token for this symbol.",
            }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                body = resp.read().decode("utf-8", errors="ignore")
                return {
                    "status": "LIVE_SUBMITTED",
                    "broker": self.broker.upper(),
                    "resolved_token": token_val,
                    "http_status": resp.status,
                    "response": body,
                }
        except urllib.error.HTTPError as e:
            return {
                "status": "BROKER_HTTP_ERROR",
                "broker": self.broker.upper(),
                "http_status": e.code,
                "error": e.read().decode("utf-8", errors="ignore"),
            }
        except Exception as e:
            return {"status": "BROKER_ERROR", "broker": self.broker.upper(), "error": str(e)}


# =============================================================================
# 11. TELEGRAM ALERTS & PAPER TRADE JOURNAL
# =============================================================================

def send_telegram_alert(message: str) -> bool:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = urllib.parse.urlencode(
        {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
    ).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception:
        return False


def log_paper_trade(
    setup: SignalSetup, plan: PositionPlan, sim: SimulationResult, broker_res: Dict
) -> None:
    records: List[Dict] = []
    if os.path.exists(JOURNAL_PATH):
        try:
            with open(JOURNAL_PATH, "r", encoding="utf-8") as f:
                records = json.load(f)
        except Exception:
            records = []

    records.append(
        {
            "timestamp_ist": now_ist().strftime("%Y-%m-%d %H:%M:%S IST"),
            "setup": asdict(setup),
            "plan": asdict(plan),
            "time_machine": asdict(sim),
            "broker_execution": broker_res,
        }
    )
    with open(JOURNAL_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


# =============================================================================
# 12. REPORTING & CLI WORKFLOW
# =============================================================================

def print_trade_report(
    setup: SignalSetup, plan: PositionPlan, sim: SimulationResult, broker_res: Optional[Dict] = None
) -> str:
    status_badge = "APPROVED" if plan.risk_approved else "BLOCKED BY RISK GUARD"
    lines = [
        "=" * 66,
        f"  {setup.symbol} ({setup.company})  |  {setup.mode}: {setup.setup_name}",
        f"  Score: {setup.score}/100  |  Status: {status_badge}",
        "=" * 66,
        f"  Entry      : ₹{setup.entry:,.2f}      EMA20/50 : ₹{setup.ema20:,.2f} / ₹{setup.ema50:,.2f}",
        f"  Stop-Loss  : ₹{setup.stop_loss:,.2f}      RSI(14)  : {setup.rsi14:.1f}  |  RVOL: {setup.rvol:.2f}x",
        f"  Target 1   : ₹{setup.target_1:,.2f}      ATR(14)  : ₹{setup.atr14:.2f} |  Pattern: {setup.candle_pattern}",
        f"  Target 2   : ₹{setup.target_2:,.2f}      R:R (T1) : 1:{setup.rr_ratio:.2f}",
        "-" * 66,
        f"  POSITION SIZING : Qty = {plan.qty} shares | Capital = ₹{plan.capital_required_inr:,.2f}",
        f"  RISK / REWARD   : Max Loss = ₹{plan.max_risk_inr:,.2f} | Target 1 Profit = ₹{plan.potential_reward_t1_inr:,.2f}",
        "-" * 66,
        f"  TIME MACHINE ({sim.runs:,} Monte Carlo Runs):",
        f"    Win Prob: {sim.win_prob_pct:.1f}% | Loss Prob: {sim.loss_prob_pct:.1f}% | Timeout: {sim.timeout_prob_pct:.1f}%",
        f"    Expected Value: {sim.expected_r:+.3f}R (₹{sim.expected_pnl_inr:+,.2f}) | Median Bars: {sim.median_bars_to_resolve}",
        f"    Verdict: {sim.verdict}",
        "-" * 66,
        "  REASONS:",
    ]
    for r in setup.reasons:
        lines.append(f"    • {r}")
    lines.append("  RISK GUARD:")
    for n in plan.risk_notes:
        lines.append(f"    • {n}")
    if broker_res:
        lines.append(
            f"  BROKER ({broker_res.get('broker', 'PAPER')}): {broker_res.get('status')} "
            f"| Token: {broker_res.get('resolved_token', 'N/A')}"
        )
    lines.append("=" * 66)
    report = "\n".join(lines)
    print(report)
    return report


def run_scan(
    mode: str,
    symbols: List[Tuple[str, str]],
    cfg: Dict,
    executor: MultiBrokerExecutor,
    demo: bool = False,
    notify_telegram: bool = False,
    save_journal: bool = False,
) -> List[Tuple[SignalSetup, PositionPlan, SimulationResult]]:
    _, market_msg = is_nse_market_open()
    print(f"\n[Indian AI Trading Engine] Mode: {mode.upper()} | Broker: {executor.broker.upper()} | {market_msg}")
    print(
        f"Capital: ₹{cfg['capital_inr']:,.0f} | Risk/Trade: {cfg['risk_per_trade_pct']}% "
        f"| Live Execution: {executor.live_enabled}\n"
    )

    if executor.resolver is not None:
        executor.resolver.load()

    found: List[Tuple[SignalSetup, PositionPlan, SimulationResult]] = []
    interval = "1d" if mode == "swing" else "5m"
    range_str = "6mo" if mode == "swing" else "5d"
    horizon = 15 if mode == "swing" else 20
    product = "CNC" if mode == "swing" else "INTRADAY"

    for idx, (sym, comp) in enumerate(symbols):
        try:
            if demo:
                candles = generate_synthetic_candles(
                    base_price=800.0 + idx * 175.0,
                    count=120,
                    interval_sec=86400 if mode == "swing" else 300,
                    seed=100 + idx,
                    pullback_ending=(idx % 2 == 0),
                )
            else:
                candles = fetch_yahoo_candles(sym, interval=interval, range_str=range_str)
                time.sleep(0.15)

            setup = (
                analyze_swing_setup(sym, comp, candles, cfg)
                if mode == "swing"
                else analyze_intraday_orb(sym, comp, candles, cfg)
            )
            if not setup:
                continue

            max_risk_inr = cfg["capital_inr"] * (cfg["risk_per_trade_pct"] / 100.0)
            sim = run_time_machine(
                candles=candles,
                entry=setup.entry,
                stop_loss=setup.stop_loss,
                target=setup.target_1,
                runs=int(cfg["monte_carlo_runs"]),
                horizon_bars=horizon,
                risk_inr=max_risk_inr,
            )
            plan = size_and_validate_trade(setup, cfg, sim=sim)
            found.append((setup, plan, sim))
        except Exception as exc:
            print(f"  [Skip] {sym}: {exc}")

    found.sort(key=lambda x: (x[1].risk_approved, x[0].score, x[2].expected_r), reverse=True)

    if not found:
        print("Koi high-probability setup abhi trigger nahi hua.")
        return []

    print(f"\nTotal Setups Found: {len(found)}\n")
    for setup, plan, sim in found[:10]:
        broker_res = None
        if plan.risk_approved and plan.qty > 0:
            broker_res = executor.execute_order(
                symbol=setup.symbol,
                qty=plan.qty,
                price=setup.entry,
                side="BUY",
                product=product,
            )
        print_trade_report(setup, plan, sim, broker_res=broker_res)
        if save_journal and plan.risk_approved:
            log_paper_trade(setup, plan, sim, broker_res or {})
        if notify_telegram and plan.risk_approved:
            msg = (
                f"<b>{setup.symbol} ({setup.setup_name})</b>\n"
                f"Entry: ₹{setup.entry:.2f} | SL: ₹{setup.stop_loss:.2f} | T1: ₹{setup.target_1:.2f}\n"
                f"Qty: {plan.qty} | Win Prob: {sim.win_prob_pct:.1f}% | EV: {sim.expected_r:+.2f}R"
            )
            send_telegram_alert(msg)
    return found


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Indian AI Trading Engine (NSE / Nifty 50 + F&O + Multi-Broker + Auto CSV)"
    )
    p.add_argument("--mode", choices=["swing", "intraday", "fno"], default="swing", help="Trading mode")
    p.add_argument("--symbol", type=str, default="", help="Single NSE symbol to analyze (e.g. RELIANCE, TCS)")
    p.add_argument("--index", choices=["NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"], default="NIFTY", help="F&O index")
    p.add_argument("--broker", choices=["paper", "dhan", "upstox", "angel"], default="paper", help="Broker adapter")
    p.add_argument("--refresh-master", action="store_true", help="Force re-download today's broker CSV/JSON master")
    p.add_argument("--live", action="store_true", help="Enable live broker API (also requires LIVE_TRADING=true env)")
    p.add_argument("--capital", type=float, default=DEFAULT_CONFIG["capital_inr"], help="Capital in INR (₹)")
    p.add_argument("--risk", type=float, default=DEFAULT_CONFIG["risk_per_trade_pct"], help="Risk % per trade")
    p.add_argument("--limit", type=int, default=15, help="Max Nifty 50 stocks to scan (default: 15, max: 50)")
    p.add_argument("--demo", action="store_true", help="Run offline demo with synthetic NSE/F&O data")
    p.add_argument("--telegram", action="store_true", help="Send approved setups to Telegram (needs env vars)")
    p.add_argument("--journal", action="store_true", help="Log approved setups to trade_journal.json")
    return p


def main() -> None:
    parser = build_arg_parser()
    args, _ = parser.parse_known_args()

    cfg = dict(DEFAULT_CONFIG)
    cfg["capital_inr"] = max(500.0, args.capital)
    cfg["risk_per_trade_pct"] = max(0.25, min(5.0, args.risk))

    if args.mode == "fno":
        _, market_msg = is_nse_market_open()
        print(f"\n[Indian AI Trading Engine] Mode: F&O OPTION CHAIN | {market_msg}")
        summary = analyze_fno_option_chain(args.index, cfg, demo=args.demo)
        print_fno_report(summary)
        if args.telegram:
            msg = (
                f"<b>{summary.index} F&O ({summary.expiry})</b>\n"
                f"Spot: ₹{summary.spot_price:,.2f} | PCR: {summary.pcr:.2f} ({summary.market_bias})\n"
                f"Res: {summary.max_call_oi_strike} | Sup: {summary.max_put_oi_strike}\n"
                f"Idea: {summary.suggested_option} @ ₹{summary.suggested_ltp:.2f} ({summary.suggested_lots} lot)"
            )
            send_telegram_alert(msg)
        return

    resolver = InstrumentMasterResolver(
        broker=args.broker, demo=args.demo, refresh=args.refresh_master
    )
    executor = MultiBrokerExecutor(broker=args.broker, live_flag=args.live, resolver=resolver)

    if args.symbol:
        sym = args.symbol.strip().upper().replace(".NS", "")
        comp = dict(NIFTY_50).get(sym, sym)
        symbols = [(sym, comp)]
    else:
        symbols = NIFTY_50[: max(1, min(args.limit, len(NIFTY_50)))]

    run_scan(
        mode=args.mode,
        symbols=symbols,
        cfg=cfg,
        executor=executor,
        demo=args.demo,
        notify_telegram=args.telegram,
        save_journal=args.journal,
    )


if __name__ == "__main__":
    main()
