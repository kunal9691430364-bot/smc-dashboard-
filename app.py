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
    closes: 
