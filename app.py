import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
from datetime import datetime, timedelta, timezone

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="OrderBlock Pro",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

def get_secret(key, default=""):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default

# --- SESSION STATE ---
if "journal" not in st.session_state:
    st.session_state.journal = []
if "paper_positions" not in st.session_state:
    st.session_state.paper_positions = []
if "paper_cash_pnl" not in st.session_state:
    st.session_state.paper_cash_pnl = 0.0

# --- CLEAN DARK NEON MOBILE CSS ---
st.markdown("""
<style>
    #MainMenu, footer, .stDeployButton, [data-testid="stToolbar"], [data-testid="stDecoration"] {
        display: none !important;
        visibility: hidden !important;
    }
    header[data-testid="stHeader"] {
        background: transparent !important;
        height: 2.2rem !important;
    }
    .stApp {
        background: radial-gradient(circle at top right, #11182c 0%, #090c12 45%, #070a0f 100%);
        color: #e6edf3;
    }
    .block-container {
        padding-top: 0.45rem !important;
        padding-bottom: 1.2rem !important;
        padding-left: 0.55rem !important;
        padding-right: 0.55rem !important;
        max-width: 100% !important;
    }
    section[data-testid="stSidebar"] {
        background-color: #0b0f18;
        border-right: 1px solid #1e293b;
    }

    /* Glowing Pill Tabs */
    div[data-baseweb="tab-list"] {
        gap: 6px;
        background: rgba(15, 21, 35, 0.75);
        border: 1px solid rgba(148, 163, 184, 0.15);
        border-radius: 999px;
        padding: 4px;
        overflow-x: auto;
        scrollbar-width: none;
    }
    div[data-baseweb="tab-list"]::-webkit-scrollbar { display: none; }
    button[data-baseweb="tab"] {
        background: transparent !important;
        border-radius: 999px !important;
        padding: 5px 12px !important;
        color: #94a3b8 !important;
        font-size: 12px !important;
        font-weight: 600 !important;
        border: 1px solid transparent !important;
        white-space: nowrap !important;
        min-height: 30px !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(90deg, rgba(16, 185, 129, 0.18), rgba(139, 92, 246, 0.25)) !important;
        color: #ffffff !important;
        border: 1px solid rgba(139, 92, 246, 0.75) !important;
        box-shadow: 0 0 12px rgba(139, 92, 246, 0.35) !important;
    }
    div[data-baseweb="tab-highlight"] { display: none !important; }

    /* 4-TF Mini Strip */
    .tf-strip {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 5px;
        margin: 4px 0 6px 0;
    }
    .tf-pill {
        background: rgba(15, 23, 42, 0.75);
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 8px;
        padding: 4px 6px;
        text-align: center;
        font-size: 10.5px;
    }

    /* Quick-Pulse & Macro Strips */
    .pulse-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 6px;
        margin: 6px 0 8px 0;
    }
    .pulse-card {
        background: rgba(17, 24, 39, 0.68);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(52, 211, 153, 0.28);
        border-radius: 10px;
        padding: 6px 8px;
    }
    .pulse-card-red { border-color: rgba(248, 113, 113, 0.32); }
    .pulse-lbl { font-size: 10px; color: #94a3b8; font-weight: 700; }
    .pulse-val { font-size: 13px; font-weight: 800; color: #f8fafc; margin-top: 1px; }
    .pulse-chg-g { font-size: 10.5px; color: #34d399; font-weight: 700; }
    .pulse-chg-r { font-size: 10.5px; color: #f87171; font-weight: 700; }

    /* Cards & Banners */
    .ai-box {
        background: linear-gradient(90deg, rgba(17, 24, 39, 0.9) 0%, rgba(30, 24, 62, 0.88) 100%);
        border: 1px solid rgba(139, 92, 246, 0.65);
        border-radius: 12px; padding: 9px 12px; margin: 6px 0;
    }
    .target-hero {
        background: linear-gradient(135deg, rgba(16, 40, 34, 0.9) 0%, rgba(28, 22, 56, 0.9) 100%);
        border: 1px solid rgba(52, 211, 153, 0.6);
        border-radius: 12px; padding: 11px 13px; margin: 6px 0 8px 0;
    }
    .gate-pass {
        background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.45);
        border-radius: 9px; padding: 7px 11px; margin-bottom: 8px; font-size: 12px;
    }
    .gate-block {
        background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.45);
        border-radius: 9px; padding: 7px 11px; margin-bottom: 8px; font-size: 12px;
    }
    .shield-warn {
        background: linear-gradient(90deg, rgba(180, 83, 9, 0.25) 0%, rgba(217, 119, 6, 0.14) 100%);
        border: 1px solid rgba(251, 191, 36, 0.6);
        border-radius: 11px; padding: 9px 12px; margin: 6px 0 8px 0;
    }
    .shield-safe {
        background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.4);
        border-radius: 11px; padding: 8px 12px; margin: 6px 0 8px 0;
    }
    .ob-card-neutral {
        background: rgba(17, 22, 34, 0.8);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 12px; padding: 10px 12px; margin-bottom: 8px;
    }
    .pill-wrap { display: flex; flex-wrap: wrap; gap: 6px; margin: 6px 0; }
    .chk-pill-ok {
        background: rgba(16, 185, 129, 0.16); color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.45);
        border-radius: 8px; padding: 4px 8px; font-size: 11px; font-weight: 700;
    }
    .chk-pill-no {
        background: rgba(30, 41, 59, 0.65); color: #94a3b8;
        border: 1px solid rgba(148, 163, 184, 0.22);
        border-radius: 8px; padding: 4px 8px; font-size: 11px; font-weight: 600;
    }
    .stButton > button {
        border-radius: 10px !important;
        font-weight: 700 !important;
        font-size: 12.5px !important;
        border: 1px solid rgba(148, 163, 184, 0.25) !important;
        background: linear-gradient(180deg, #161f33 0%, #101624 100%) !important;
        color: #f8fafc !important;
        padding: 0.35rem 0.65rem !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #10b981 0%, #059669 100%) !important;
        border: 1px solid #34d399 !important;
        color: #ffffff !important;
    }
    .badge-bull {
        background: rgba(16, 185, 129, 0.2); color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.5);
        padding: 2px 8px; border-radius: 5px; font-size: 10.5px; font-weight: 700;
    }
    .badge-bear {
        background: rgba(239, 68, 68, 0.2); color: #f87171;
        border: 1px solid rgba(239, 68, 68, 0.5);
        padding: 2px 8px; border-radius: 5px; font-size: 10.5px; font-weight: 700;
    }
    .journal-row {
        background: rgba(17, 22, 34, 0.8); border: 1px solid #1e293b; border-radius: 9px;
        padding: 8px 12px; margin-bottom: 6px;
        display: flex; justify-content: space-between; align-items: center;
    }
    .matrix-row {
        display: flex; justify-content: space-between; padding: 4px 0;
        border-bottom: 1px solid rgba(148, 163, 184, 0.1); font-size: 12.5px;
    }
    .muted { color: #8b949e; font-size: 11.5px; }
    .green-txt { color: #34d399; font-weight: 700; }
    .red-txt { color: #f87171; font-weight: 700; }
    .amber-txt { color: #fbbf24; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

INDIAN_WATCHLIST = [
    "^NSEI", "^NSEBANK", "^BSESN",
    "RELIANCE.NS", "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS",
    "INFY.NS", "TCS.NS", "BHARTIARTL.NS", "ITC.NS",
    "LT.NS", "AXISBANK.NS", "KOTAKBANK.NS", "TATAMOTORS.NS",
    "M&M.NS", "SUNPHARMA.NS", "BAJFINANCE.NS"
]
CRYPTO_WATCHLIST = ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD", "ADA-USD"]

SYMBOL_MAP = {
    "Nifty 50 (^NSEI)": "^NSEI",
    "Sensex (^BSESN)": "^BSESN",
    "Bank Nifty (^NSEBANK)": "^NSEBANK",
    "Bitcoin 24/7 (BTC-USD)": "BTC-USD",
    "Ethereum 24/7 (ETH-USD)": "ETH-USD",
    "Solana 24/7 (SOL-USD)": "SOL-USD",
    "Reliance (RELIANCE.NS)": "RELIANCE.NS",
    "HDFC Bank (HDFCBANK.NS)": "HDFCBANK.NS"
}

def get_currency(symbol):
    return "$" if symbol.endswith("-USD") else "₹"

def map_to_tv_symbol(sym):
    mapping = {
        "^BSESN": "BSE:SENSEX", "^NSEI": "BSE:SENSEX", "^NSEBANK": "BSE:HDFCBANK",
        "BTC-USD": "BINANCE:BTCUSDT", "ETH-USD": "BINANCE:ETHUSDT", "SOL-USD": "BINANCE:SOLUSDT"
    }
    if sym in mapping: return mapping[sym]
    if sym.endswith(".NS") or sym.endswith(".BO"): return f"BSE:{sym.split('.')[0]}"
    if sym.endswith("-USD"): return f"BINANCE:{sym.replace('-USD', 'USDT')}"
    return sym

def map_to_tv_interval(tf):
    return {"5m": "5", "15m": "15", "30m": "30", "1h": "60", "1d": "D"}.get(tf, "15")

def send_telegram_alert(bot_token, chat_id, message):
    if not bot_token or not chat_id:
        return False, "Bot Token ya Chat ID missing hai."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        res = requests.post(url, json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}, timeout=10)
        return (True, "Alert sent!") if res.status_code == 200 else (False, f"Error {res.status_code}")
    except Exception as e:
        return False, str(e)

def sync_journal_cloud(webhook_url, payload):
    if not webhook_url:
        return False, "Webhook URL empty"
    try:
        r = requests.post(webhook_url, json=payload, timeout=8)
        return (r.status_code in [200, 201]), f"HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)

@st.cache_data(ttl=60)
def fetch_strip_quotes(items):
    out = []
    for label, sym in items:
        try:
            d = yf.download(sym, period="5d", interval="1d", progress=False)
            if isinstance(d.columns, pd.MultiIndex):
                d.columns = d.columns.get_level_values(0)
            if len(d) >= 2:
                last_c, prev_c = float(d['Close'].iloc[-1]), float(d['Close'].iloc[-2])
                chg = ((last_c - prev_c) / prev_c) * 100 if prev_c else 0.0
                out.append((label, last_c, chg))
            elif len(d) == 1:
                out.append((label, float(d['Close'].iloc[-1]), 0.0))
            else:
                out.append((label, 0.0, 0.0))
        except Exception:
            out.append((label, 0.0, 0.0))
    return out

def get_event_expiry_shield():
    ist_now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    wd, hr, mn = ist_now.weekday(), ist_now.hour, ist_now.minute
    if wd == 3:
        return True, "⚠️ HIGH VOLATILITY: NIFTY WEEKLY EXPIRY TODAY", "Gamma spikes possible • Position size chhota rakhein"
    if wd == 1:
        return True, "⚠️ VOLATILITY ALERT: SENSEX / FINNIFTY EXPIRY", "Intraday stop-hunting high reh sakti hai • Strict SL follow karein"
    if wd in [5, 6]:
        return False, "🧪 WEEKEND MODE (NSE CLOSED)", "Crypto 24/7 live chal raha hai"
    if (hr == 9 and mn <= 30) or (hr == 14 and mn >= 45):
        return True, "⚡ OPENING / CLOSING VOLATILITY WINDOW", "Candle close confirm hone ke baad hi entry lein"
    return False, "🛡️ EVENT SHIELD: NORMAL VOLATILITY", "Koi major expiry trap nahi • Standard SMC rules follow karein"

@st.cache_data(ttl=45)
def get_market_data(symbol, period, interval):
    try:
        df = yf.download(symbol, period=period, interval=interval, progress=False)
        if df is None or df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df.reset_index(inplace=True)
        time_col = 'Datetime' if 'Datetime' in df.columns else 'Date'
        df.rename(columns={time_col: 'Time'}, inplace=True)

        df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()
        delta = df['Close'].diff()
        gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        rs = gain / loss.replace(0, pd.NA)
        df['RSI'] = (100 - (100 / (1 + rs))).fillna(50.0)

        # ADX Trend Strength (14)
        high, low, close = df['High'], df['Low'], df['Close']
        tr = pd.concat([(high - low), (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
        plus_dm = high.diff().clip(lower=0)
        minus_dm = (-low.diff()).clip(lower=0)
        atr14 = tr.rolling(14).mean().replace(0, np.nan)
        plus_di = 100 * (plus_dm.rolling(14).mean() / atr14)
        minus_di = 100 * (minus_dm.rolling(14).mean() / atr14)
        dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)).fillna(0)
        df['ADX'] = dx.rolling(14).mean().fillna(20.0)

        if 'Volume' not in df.columns:
            df['Volume'] = 0
        df['Vol_MA20'] = df['Volume'].rolling(20).mean().fillna(0)

        candle_range = (high - low).replace(0, np.nan)
        buy_ratio = (((close - low) - (high - close)) / candle_range).fillna(0.0)
        df['Vol_Delta'] = buy_ratio * (df['Volume'] if df['Volume'].sum() > 0 else 1000.0)
        df['CVD'] = df['Vol_Delta'].cumsum()
        return df
    except Exception:
        return None

@st.cache_data(ttl=120)
def get_4tf_strip(symbol):
    specs = [("5m", "5d", "5m"), ("15m", "5d", "15m"), ("1H", "1mo", "1h"), ("1D", "6mo", "1d")]
    out = []
    for lbl, pd_v, int_v in specs:
        d = get_market_data(symbol, pd_v, int_v)
        if d is not None and len(d) > 5:
            is_bull = float(d['Close'].iloc[-1]) > float(d['EMA50'].iloc[-1])
            out.append((lbl, "BULL ▲" if is_bull else "BEAR ▼", is_bull))
        else:
            out.append((lbl, "—", None))
    return out

@st.cache_data(ttl=180)
def get_mtf_trends(symbol):
    trends = {}
    for label, pd_val, int_val in [("1H Trend", "1mo", "1h"), ("1D Trend", "6mo", "1d")]:
        t_df = get_market_data(symbol, pd_val, int_val)
        if t_df is not None and len(t_df) > 10:
            trends[label] = "BULLISH 🟢" if float(t_df['Close'].iloc[-1]) > float(t_df['EMA50'].iloc[-1]) else "BEARISH 🔴"
        else:
            trends[label] = "N/A"
    return trends

@st.cache_data(ttl=120)
def get_india_vix():
    try:
        d = yf.download("^INDIAVIX", period="5d", interval="1d", progress=False)
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        return round(float(d['Close'].iloc[-1]), 2) if not d.empty else None
    except Exception:
        return None

def detect_smt_divergence(symbol, period, interval):
    if symbol.endswith("-USD"):
        pair_sym, pair_lbl = ("ETH-USD", "BTC vs ETH") if symbol == "BTC-USD" else ("BTC-USD", "ETH vs BTC")
    else:
        pair_sym, pair_lbl = ("^NSEBANK", "Nifty vs BankNifty") if symbol != "^NSEBANK" else ("^NSEI", "BankNifty vs Nifty")
    df_a = get_market_data(symbol, period, interval)
    df_b = get_market_data(pair_sym, period, interval)
    if df_a is None or df_b is None or len(df_a) < 15 or len(df_b) < 15:
        return None
    a_ret = ((float(df_a['Close'].iloc[-1]) - float(df_a['Close'].iloc[-8])) / float(df_a['Close'].iloc[-8])) * 100
    b_ret = ((float(df_b['Close'].iloc[-1]) - float(df_b['Close'].iloc[-8])) / float(df_b['Close'].iloc[-8])) * 100
    diff = round(a_ret - b_ret, 2)
    if abs(diff) >= 0.65:
        side = "BULLISH SMT 🧲" if diff > 0 else "BEARISH SMT 🧲"
        return {"pair": pair_lbl, "side": side, "diff": diff, "a_ret": round(a_ret, 2), "b_ret": round(b_ret, 2)}
    return None

# --- SMC + QUANT ENGINE ---
def detect_fvg(df, max_fvgs=5):
    fvgs = []
    for i in range(2, len(df)):
        if df['Low'].iloc[i] > df['High'].iloc[i-2]:
            fvgs.append({'Type': 'Bullish FVG', 'Time': df['Time'].iloc[i-1], 'Top': round(float(df['Low'].iloc[i]), 2), 'Bottom': round(float(df['High'].iloc[i-2]), 2)})
        elif df['High'].iloc[i] < df['Low'].iloc[i-2]:
            fvgs.append({'Type': 'Bearish FVG', 'Time': df['Time'].iloc[i-1], 'Top': round(float(df['Low'].iloc[i-2]), 2), 'Bottom': round(float(df['High'].iloc[i]), 2)})
    return fvgs[-max_fvgs:]

def detect_order_blocks(df, max_obs=4):
    obs = []
    for i in range(2, len(df) - 1):
        curr, nxt = df.iloc[i], df.iloc[i+1]
        if curr['Close'] < curr['Open'] and nxt['Close'] > nxt['Open']:
            if nxt['Close'] > curr['High'] and (nxt['Close'] - nxt['Open']) > 1.5 * (curr['Open'] - curr['Close']):
                obs.append({'Type': 'Bullish OB', 'Time': curr['Time'], 'High': round(float(curr['High']), 2), 'Low': round(float(curr['Low']), 2)})
        elif curr['Close'] > curr['Open'] and nxt['Close'] < nxt['Open']:
            if nxt['Close'] < curr['Low'] and (nxt['Open'] - nxt['Close']) > 1.5 * (curr['Close'] - curr['Open']):
                obs.append({'Type': 'Bearish OB', 'Time': curr['Time'], 'High': round(float(curr['High']), 2), 'Low': round(float(curr['Low']), 2)})
    return obs[-max_obs:]

def detect_structure(df, swing_len=3, max_events=6):
    events = []
    if len(df) < swing_len * 2 + 5:
        return events
    highs, lows, closes, times = df['High'].values, df['Low'].values, df['Close'].values, df['Time'].values
    last_sh = last_sh_time = last_sl = last_sl_time = structure_trend = None
    sh_broken = sl_broken = False
    for i in range(swing_len, len(df) - swing_len):
        if highs[i] == max(highs[i - swing_len: i + swing_len + 1]):
            last_sh, last_sh_time, sh_broken = float(highs[i]), times[i], False
        if lows[i] == min(lows[i - swing_len: i + swing_len + 1]):
            last_sl, last_sl_time, sl_broken = float(lows[i]), times[i], False
        check_idx = i + swing_len
        c_close, c_time = float(closes[check_idx]), times[check_idx]
        if last_sh is not None and not sh_broken and c_close > last_sh:
            label = "CHoCH" if structure_trend == "bearish" else "BOS"
            events.append({"Label": label, "Dir": "up", "Start_Time": last_sh_time, "Break_Time": c_time, "Level": round(last_sh, 2), "Color": "#00FFAA" if label == "CHoCH" else "#00BFFF"})
            structure_trend, sh_broken = "bullish", True
        elif last_sl is not None and not sl_broken and c_close < last_sl:
            label = "CHoCH" if structure_trend == "bullish" else "BOS"
            events.append({"Label": label, "Dir": "down", "Start_Time": last_sl_time, "Break_Time": c_time, "Level": round(last_sl, 2), "Color": "#FF3366" if label == "CHoCH" else "#FF8C00"})
            structure_trend, sl_broken = "bearish", True
    return events[-max_events:]

def detect_liquidity_sweeps(df, lookback=10, max_sweeps=5):
    sweeps = []
    if len(df) <= lookback + 2:
        return sweeps
    for i in range(lookback, len(df)):
        prev_low = float(df['Low'].iloc[i - lookback:i].min())
        prev_high = float(df['High'].iloc[i - lookback:i].max())
        c_low, c_high, c_close = float(df['Low'].iloc[i]), float(df['High'].iloc[i]), float(df['Close'].iloc[i])
        if c_low < prev_low and c_close > prev_low:
            sweeps.append({"Type": "SSL Sweep", "Dir": "up", "Time": df['Time'].iloc[i], "Price": round(c_low, 2)})
        elif c_high > prev_high and c_close < prev_high:
            sweeps.append({"Type": "BSL Sweep", "Dir": "down", "Time": df['Time'].iloc[i], "Price": round(c_high, 2)})
    return sweeps[-max_sweeps:]

def detect_cvd_absorption(df, lookback=20):
    if df is None or len(df) < lookback + 5:
        return None
    sub = df.tail(lookback).reset_index(drop=True)
    mid = lookback // 2
    first_h, second_h = sub.iloc[:mid], sub.iloc[mid:]
    if float(second_h['Low'].min()) < float(first_h['Low'].min()) and float(second_h['CVD'].min()) > float(first_h['CVD'].min()):
        idx = int(second_h['Low'].idxmin())
        return {"Type": "BUY ABSORPTION ⚡", "Dir": "bull", "Time": sub['Time'].iloc[idx], "Price": round(float(second_h['Low'].min()), 2), "Desc": "Price ne naya Low banaya par CVD upar hai — institutions niche maal utha rahe hain!"}
    if float(second_h['High'].max()) > float(first_h['High'].max()) and float(second_h['CVD'].max()) < float(first_h['CVD'].max()):
        idx = int(second_h['High'].idxmax())
        return {"Type": "SELL ABSORPTION ⚡", "Dir": "bear", "Time": sub['Time'].iloc[idx], "Price": round(float(second_h['High'].max()), 2), "Desc": "Price ne naya High banaya par CVD gir raha hai — upar distribution chal raha hai!"}
    return None

def calculate_volume_profile(plot_df, bins=22):
    p_min, p_max = float(plot_df['Low'].min()), float(plot_df['High'].max())
    if p_max <= p_min:
        return None, None, None
    edges = pd.interval_range(start=p_min, end=p_max, periods=bins)
    typical = (plot_df['High'] + plot_df['Low'] + plot_df['Close']) / 3
    weights = plot_df['Volume'] if plot_df['Volume'].sum() > 0 else pd.Series([1.0] * len(plot_df), index=plot_df.index)
    bin_centers, bin_vals = [], []
    for iv in edges:
        m = (typical >= iv.left) & (typical <= iv.right)
        bin_centers.append(round((iv.left + iv.right) / 2, 2))
        bin_vals.append(float(weights[m].sum()))
    poc_idx = bin_vals.index(max(bin_vals)) if bin_vals else 0
    return bin_centers, bin_vals, bin_centers[poc_idx]

def get_premium_discount(df, lookback=50):
    sub = df.tail(lookback)
    sh, sl = round(float(sub['High'].max()), 2), round(float(sub['Low'].min()), 2)
    eq = round((sh + sl) / 2, 2)
    zone = "DISCOUNT (Buy Zone) 🟢" if float(df['Close'].iloc[-1]) <= eq else "PREMIUM (Sell Zone) 🔴"
    return sh, sl, eq, zone

def compute_liquidity_pools(df, lookback=45):
    sub = df.tail(lookback)
    bsl, ssl = round(float(sub['High'].max()), 2), round(float(sub['Low'].min()), 2)
    curr, r5 = float(df['Close'].iloc[-1]), df.tail(5)
    return bsl, ssl, bool((r5['High'].max() >= bsl * 0.999) and (curr < bsl)), bool((r5['Low'].min() <= ssl * 1.001) and (curr > ssl))

def compute_sniper_targets(df, plan, obs, fvgs, bsl_lvl, ssl_lvl, poc_lvl):
    cur_p = float(df['Close'].iloc[-1])
    is_bull = True if (plan and "BUY" in plan['direction']) or (not plan and cur_p >= float(df['EMA50'].iloc[-1])) else False
    entry = float(plan['entry']) if plan else round(cur_p, 2)
    sl = float(plan['sl']) if plan else round(cur_p * (0.992 if is_bull else 1.008), 2)
    risk_pts = max(abs(entry - sl), cur_p * 0.002)

    sub = df.tail(50)
    sw_h, sw_l = float(sub['High'].max()), float(sub['Low'].min())
    sw_rng = max(sw_h - sw_l, cur_p * 0.005)

    opp_obs = [o for o in obs if ("Bearish" if is_bull else "Bullish") in o['Type']]
    ob_mt = round((opp_obs[-1]['High'] + opp_obs[-1]['Low']) / 2, 2) if opp_obs else (round(entry + risk_pts * 2.0, 2) if is_bull else round(entry - risk_pts * 2.0, 2))

    opp_fvgs = [f for f in fvgs if ("Bearish" if is_bull else "Bullish") in f['Type']]
    fvg_ce = round((opp_fvgs[-1]['Top'] + opp_fvgs[-1]['Bottom']) / 2, 2) if opp_fvgs else (round(entry + risk_pts * 1.85, 2) if is_bull else round(entry - risk_pts * 1.85, 2))

    fib_ext = round(sw_h + 0.272 * sw_rng, 2) if is_bull else round(sw_l - 0.272 * sw_rng, 2)
    vp_hvn = round(float(poc_lvl), 2) if (poc_lvl and ((is_bull and poc_lvl > entry) or (not is_bull and poc_lvl < entry))) else (round(entry + risk_pts * 2.2, 2) if is_bull else round(entry - risk_pts * 2.2, 2))

    liq_tgt = bsl_lvl if is_bull else ssl_lvl
    if (is_bull and liq_tgt <= entry) or (not is_bull and liq_tgt >= entry):
        liq_tgt = round(entry + risk_pts * 2.5, 2) if is_bull else round(entry - risk_pts * 2.5, 2)

    raw_targets = [
        ("Order Block Mean Threshold (50% MT)", ob_mt),
        ("FVG Consequent Encroachment (50% CE)", fvg_ce),
        ("Fibonacci Extension (-0.272 OTE)", fib_ext),
        ("Volume Profile HVN / POC", vp_hvn),
        ("Session Liquidity Pool (BSL/SSL)", liq_tgt)
    ]
    valid_vals = [v for _, v in raw_targets if (v > entry if is_bull else v < entry)]
    if not valid_vals:
        valid_vals = [round(entry + risk_pts * 2.0, 2) if is_bull else round(entry - risk_pts * 2.0, 2)]

    pinpoint = round(float(np.median(valid_vals)), 2)
    t1 = pinpoint
    t2 = round(max(valid_vals) if is_bull else min(valid_vals), 2)
    if abs(t2 - t1) < risk_pts * 0.3:
        t2 = round(t1 + risk_pts * 0.8, 2) if is_bull else round(t1 - risk_pts * 0.8, 2)
    t3 = round(fib_ext if (fib_ext > t2 if is_bull else fib_ext < t2) else (t2 + risk_pts * 0.8 if is_bull else t2 - risk_pts * 0.8), 2)

    near_cnt = sum(1 for v in valid_vals if abs(v - pinpoint) <= max(risk_pts * 1.2, cur_p * 0.008))
    conf_pct = min(96, 55 + near_cnt * 8)
    dist_pts = round(abs(pinpoint - entry), 2)
    rr_val = round(dist_pts / risk_pts, 2) if risk_pts > 0 else 2.0

    return {
        "is_bull": is_bull, "entry": entry, "sl": sl,
        "pinpoint": pinpoint, "t1": t1, "t2": t2, "t3": t3,
        "conf_pct": conf_pct, "near_cnt": near_cnt,
        "dist_pts": dist_pts, "rr": rr_val, "matrix": raw_targets
    }

def compute_ai_setup_rating(plan, mtf, fvgs, struct_events, sweeps, pd_zone, smt=None):
    if not plan:
        return 25, "AVOID ❌", "#f87171", ["OB & 50 EMA not aligned"]
    score, reasons = 30, ["OB+EMA (+30)"]
    is_buy = "BUY" in plan['direction']
    if (is_buy and "DISCOUNT" in pd_zone) or (not is_buy and "PREMIUM" in pd_zone): score += 15; reasons.append("Zone (+15)")
    if (is_buy and "BULLISH" in mtf.get("1H Trend", "")) or (not is_buy and "BEARISH" in mtf.get("1H Trend", "")): score += 15; reasons.append("1H (+15)")
    if (is_buy and "BULLISH" in mtf.get("1D Trend", "")) or (not is_buy and "BEARISH" in mtf.get("1D Trend", "")): score += 15; reasons.append("1D (+15)")
    if fvgs and ((is_buy and "Bullish" in fvgs[-1]['Type']) or (not is_buy and "Bearish" in fvgs[-1]['Type'])): score += 10; reasons.append("FVG (+10)")
    if struct_events and ((is_buy and struct_events[-1]['Dir'] == "up") or (not is_buy and struct_events[-1]['Dir'] == "down")): score += 10; reasons.append(f"{struct_events[-1]['Label']} (+10)")
    if sweeps and ((is_buy and sweeps[-1]['Dir'] == "up") or (not is_buy and sweeps[-1]['Dir'] == "down")): score += 5; reasons.append("Sweep (+5)")
    if smt and ((is_buy and "BULLISH" in smt["side"]) or (not is_buy and "BEARISH" in smt["side"])):
        score = min(score + 8, 100); reasons.append("SMT (+8)")
    score = min(score, 100)
    if score >= 80: return score, "A+ SNIPER 🔥", "#34d399", reasons
    if score >= 60: return score, "B GRADE 👍", "#60a5fa", reasons
    if score >= 45: return score, "C (RISKY) ⚠️", "#fbbf24", reasons
    return score, "AVOID ❌", "#f87171", reasons

def evaluate_risk_gate(plan, capital, max_daily_loss_pct, rr1, curr_sym, sniper_mode=False, ai_score=0, adx_val=25.0, vix_val=None, chop_filter=True):
    if not plan:
        return False, ["No active SMC setup (WAIT)"]
    issues = []
    max_daily_amt = capital * (max_daily_loss_pct / 100)
    today_loss = abs(min(0.0, st.session_state.paper_cash_pnl))
    if chop_filter and adx_val < 18:
        issues.append(f"Choppy Market (ADX {adx_val:.1f} < 18)")
    if chop_filter and vix_val is not None and vix_val > 22:
        issues.append(f"High VIX ({vix_val}) spike risk")
    if sniper_mode and ai_score < 75: issues.append(f"Sniper Mode: Score {ai_score}% < 75%")
    if today_loss >= max_daily_amt: issues.append(f"Daily loss limit ({curr_sym}{max_daily_amt:,.0f}) hit")
    if rr1 < 1.5: issues.append(f"R:R (1:{rr1}) < 1.5")
    if plan['qty'] <= 0: issues.append("Qty 0")
    if plan['risk_amt'] > max(0.0, max_daily_amt - today_loss): issues.append("Risk > remaining budget")
    return (False, issues) if issues else (True, [f"ADX {adx_val:.0f} OK", f"R:R 1:{rr1}", f"Qty {plan['qty']}"])

def generate_trade_plan(df, obs, capital, risk_pct, rr1, rr2, use_conf_filter=False):
    last_price, last_ema = float(df['Close'].iloc[-1]), float(df['EMA50'].iloc[-1])
    last_rsi = round(float(df['RSI'].iloc[-1]), 1)
    last_vol, vol_ma = float(df['Volume'].iloc[-1]), float(df['Vol_MA20'].iloc[-1])
    trend = "BULLISH 🟢" if last_price > last_ema else "BEARISH 🔴"

    if not obs:
        return None, last_price, trend, last_rsi, "Koi strong Order Block detect nahi hua."

    latest_ob = obs[-1]
    if latest_ob['Type'] == 'Bullish OB' and last_price > last_ema:
        if use_conf_filter and not ((50 <= last_rsi <= 75) and (True if vol_ma == 0 else last_vol >= vol_ma * 0.9)):
            return None, last_price, trend, last_rsi, f"Filter Wait: RSI ({last_rsi}) ya Volume pending."
        entry, sl = latest_ob['High'], round(latest_ob['Low'] * 0.999, 2)
        risk_per_unit = entry - sl
        t1, t2 = round(entry + (risk_per_unit * rr1), 2), round(entry + (risk_per_unit * rr2), 2)
        direction = "BUY / LONG 🟢"
    elif latest_ob['Type'] == 'Bearish OB' and last_price < last_ema:
        if use_conf_filter and not ((25 <= last_rsi <= 50) and (True if vol_ma == 0 else last_vol >= vol_ma * 0.9)):
            return None, last_price, trend, last_rsi, f"Filter Wait: RSI ({last_rsi}) ya Volume pending."
        entry, sl = latest_ob['Low'], round(latest_ob['High'] * 1.001, 2)
        risk_per_unit = sl - entry
        t1, t2 = round(entry - (risk_per_unit * rr1), 2), round(entry - (risk_per_unit * rr2), 2)
        direction = "SELL / SHORT 🔴"
    else:
        return None, last_price, trend, last_rsi, f"Wait: Latest OB ({latest_ob['Type']}) aur 50 EMA ({trend}) align nahi hain."

    risk_amount = capital * (risk_pct / 100)
    qty = int(risk_amount / risk_per_unit) if risk_per_unit > 0 else 0
    return {
        'direction': direction, 'ob_type': latest_ob['Type'],
        'entry': round(entry, 2), 'sl': sl, 't1': t1, 't2': t2,
        'risk_pts': round(risk_per_unit, 2), 'risk_amt': round(risk_amount, 2), 'qty': qty
    }, last_price, trend, last_rsi, None

def build_hinglish_ai_explainer(plan, mtf, pd_zone, sweeps, absorption, macro_data, smt, ai_score, ai_grade):
    lines = []
    dxy_chg = macro_data[0][2] if macro_data else 0.0
    if smt:
        lines.append(f"• **{smt['side']} ({smt['pair']}):** Spread `{smt['diff']:+.2f}%` — cross-market divergence active hai.")
    elif absorption:
        lines.append(f"• **{absorption['Type']}:** {absorption['Desc']}")
    elif sweeps:
        lines.append(f"• **Liquidity:** Recent **{sweeps[-1]['Type']}** (`{sweeps[-1]['Price']}`) detect hua hai.")
    else:
        lines.append(f"• **Structure:** Price **{pd_zone}** mein hai (1H: {mtf.get('1H Trend')}, 1D: {mtf.get('1D Trend')}).")

    if dxy_chg < -0.1:
        lines.append(f"• **Macro Edge:** DXY weak hai (`{dxy_chg:+.2f}%`), Nifty/Crypto ke liye bullish support.")
    elif dxy_chg > 0.1:
        lines.append(f"• **Macro Caution:** DXY strong hai (`{dxy_chg:+.2f}%`), breakouts par confirmation lein.")
    else:
        lines.append(f"• **Macro Neutral:** DXY flat (`{dxy_chg:+.2f}%`) hai — SMC price action follow karein.")

    if plan and ai_score >= 75:
        lines.append(f"• **Verdict ({ai_grade} - {ai_score}%):** Strong **{plan['direction']}** setup ready hai. Candle close par plan follow karein.")
    elif plan:
        lines.append(f"• **Verdict ({ai_grade} - {ai_score}%):** Setup ban raha hai ({plan['direction']}), half qty ya strict SL rakhein.")
    else:
        lines.append("• **Verdict (WAIT ⏳):** OB aur 50 EMA align nahi hain — zabardasti entry mat lo.")
    return lines

# --- SIDEBAR CONTROLS ---
st.sidebar.title("⚙️ OrderBlock Settings")
c_tf, c_pd = st.sidebar.columns(2)
with c_tf:
    interval = st.selectbox("Timeframe", ["5m", "15m", "30m", "1h", "1d"], index=1)
with c_pd:
    period_opts = ["1d", "5d", "1mo"] if interval in ["5m", "15m", "30m"] else ["1mo", "3mo", "6mo", "1y"]
    period = st.selectbox("Period", period_opts, index=1 if len(period_opts) > 1 else 0)

chart_height = st.sidebar.slider("📏 Chart Height (px)", 320, 700, 390, 20)
chart_candles = st.sidebar.slider("Zoom (Candles)", 30, 120, 55, 5)
auto_be_global = st.sidebar.toggle("🔄 Auto-Breakeven SL (1:1 R:R)", value=True)
chop_filter = st.sidebar.toggle("🌪️ VIX + ADX Chop Filter", value=True)
sniper_mode = st.sidebar.toggle("🎯 Sniper A+ Gate (75%+)", value=True)
use_conf_filter = st.sidebar.checkbox("⚡ RSI + Volume Filter", value=False)

st.sidebar.markdown("---")
capital = st.sidebar.number_input("Trading Capital", min_value=5000, value=100000, step=5000)
risk_pct = st.sidebar.slider("Risk per Trade (%)", 0.5, 5.0, 1.0, 0.5)
max_daily_loss_pct = st.sidebar.slider("Max Daily Loss (%)", 1.0, 10.0, 3.0, 0.5)
rr1 = st.sidebar.number_input("Target 1 (R:R)", min_value=1.0, value=2.0, step=0.5)
rr2 = st.sidebar.number_input("Target 2 (R:R)", min_value=1.5, value=3.0, step=0.5)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 Telegram & Cloud Sync")
tg_token = st.sidebar.text_input("Bot Token", value=get_secret("TG_TOKEN"), type="password")
tg_chat_id = st.sidebar.text_input("Chat ID", value=get_secret("TG_CHAT_ID"))
cloud_webhook = st.sidebar.text_input("☁️ Google Sheets Webhook", value=get_secret("GSHEET_WEBHOOK"), type="password")
only_ob_fvg = st.sidebar.checkbox("Sirf High-Prob (OB + FVG)", value=True)

if st.sidebar.button("🔔 Test Telegram", use_container_width=True):
    ok, msg = send_telegram_alert(tg_token, tg_chat_id, "✅ *OrderBlock Pro Connected!*")
    st.sidebar.success("Sent!") if ok else st.sidebar.error(msg)
if st.sidebar.button("🔄 Refresh Data", use_container_width=True):
    st.cache_data.clear()

# --- TOP HEADER ---
virtual_equity = capital + st.session_state.paper_cash_pnl
st.markdown(f"""
<div style="display:flex; justify-content:space-between; align-items:center; padding-bottom:4px;">
    <div style="display:flex; align-items:center; gap:8px;">
        <span style="font-size:19px; font-weight:800; background:linear-gradient(90deg,#34d399,#818cf8); -webkit-background-clip:text; -webkit-text-fill-color:transparent;">⚡ OrderBlock Pro</span>
        <span style="background:linear-gradient(90deg,#6366f1,#8b5cf6); color:white; padding:2px 8px; border-radius:999px; font-size:10px; font-weight:700;">● LIVE</span>
    </div>
    <div style="background:rgba(17,24,39,0.85); border:1px solid #1e293b; padding:3px 10px; border-radius:999px; font-size:11.5px;">
        Kunal • <b style="color:#34d399;">₹{virtual_equity:,.0f}</b>
    </div>
</div>
""", unsafe_allow_html=True)

# --- TOP QUICK-PULSE STRIP ---
pulse_data = fetch_strip_quotes([("NIFTY 50", "^NSEI"), ("SENSEX", "^BSESN"), ("BTC/USD", "BTC-USD")])
pulse_html = '<div class="pulse-grid">'
for p_lbl, p_val, p_chg in pulse_data:
    is_pos = p_chg >= 0
    pulse_html += f"""
    <div class="{'pulse-card' if is_pos else 'pulse-card pulse-card-red'}">
        <div class="pulse-lbl">{p_lbl}</div>
        <div class="pulse-val">{f'{p_val:,.2f}' if p_val > 0 else '—'}</div>
        <div class="{'pulse-chg-g' if is_pos else 'pulse-chg-r'}">{p_chg:+.2f}% {'▲' if is_pos else '▼'}</div>
    </div>"""
st.markdown(pulse_html + '</div>', unsafe_allow_html=True)

# --- GLOBAL SYMBOL SELECTOR ---
sc1, sc2 = st.columns([3, 2])
with sc1:
    market_choice = st.selectbox("Symbol", list(SYMBOL_MAP.keys()) + ["Custom Symbol"], label_visibility="collapsed")
with sc2:
    if market_choice == "Custom Symbol":
        symbol = st.text_input("Custom", value="RELIANCE.NS", label_visibility="collapsed").strip().upper()
    else:
        symbol = SYMBOL_MAP[market_choice]
        st.markdown(f"<div style='text-align:right; padding-top:7px;' class='muted'>Active: <b>{symbol}</b> ({interval})</div>", unsafe_allow_html=True)

curr_sym = get_currency(symbol)

# --- LOAD DATA ONCE FOR ALL 5 TABS ---
df = get_market_data(symbol, period, interval)
plan, fvgs, obs, struct_events, sweeps = None, [], [], [], []
mtf = {"1H Trend": "N/A", "1D Trend": "N/A"}
pd_high = pd_low = pd_eq = last_price = bsl_lvl = ssl_lvl = 0.0
adx_val = 20.0
vix_val = None if symbol.endswith("-USD") else get_india_vix()
pd_zone, trend, last_rsi = "N/A", "N/A", 50.0
ai_score, ai_grade, ai_color, ai_reasons = 0, "WAIT", "#94a3b8", []
bsl_swept = ssl_swept = False
poc_lvl = sniper_tgt = absorption = smt_div = None

if df is not None and len(df) > 10:
    adx_val = float(df['ADX'].iloc[-1])
    fvgs = detect_fvg(df)
    obs = detect_order_blocks(df)
    struct_events = detect_structure(df)
    sweeps = detect_liquidity_sweeps(df)
    pd_high, pd_low, pd_eq, pd_zone = get_premium_discount(df)
    plan, last_price, trend, last_rsi, _ = generate_trade_plan(df, obs, capital, risk_pct, rr1, rr2, use_conf_filter)
    mtf = get_mtf_trends(symbol)
    smt_div = detect_smt_divergence(symbol, period, interval)
    ai_score, ai_grade, ai_color, ai_reasons = compute_ai_setup_rating(plan, mtf, fvgs, struct_events, sweeps, pd_zone, smt=smt_div)
    bsl_lvl, ssl_lvl, bsl_swept, ssl_swept = compute_liquidity_pools(df)
    _, _, poc_lvl = calculate_volume_profile(df.tail(55))
    sniper_tgt = compute_sniper_targets(df, plan, obs, fvgs, bsl_lvl, ssl_lvl, poc_lvl)
    absorption = detect_cvd_absorption(df)

# --- 5 CLEAN MAIN TABS ---
tab_chart, tab_sniper, tab_quant, tab_scan, tab_journal = st.tabs([
    "📊 SMC Chart",
    "🎯 Sniper Targets",
    "🧠 Quant & AI",
    "🔍 Scanner",
    "📓 Journal"
])

# ==========================================
# TAB 1: 📊 SMC CHART + 4-TF STRIP + 1-CLICK EXECUTION
# ==========================================
with tab_chart:
    if df is not None and len(df) > 10:
        tf_strip = get_4tf_strip(symbol)
        tf_html = '<div class="tf-strip">' + "".join([
            f'<div class="tf-pill"><span class="muted">{t_lbl}</span> <span class="{"green-txt" if ok is True else ("red-txt" if ok is False else "muted")}">{t_val}</span></div>'
            for t_lbl, t_val, ok in tf_strip
        ]) + '</div>'
        st.markdown(tf_html, unsafe_allow_html=True)

        regime_lbl = "TRENDING 🔥" if adx_val >= 25 else ("NORMAL ⚡" if adx_val >= 18 else "CHOPPY 🛑")
        vix_txt = f" • VIX {vix_val}" if vix_val is not None else ""
        st.markdown(f"""
        <div class="ai-box">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div><b>🤖 AI SMC ({symbol}):</b> <span style="color:{ai_color}; font-weight:800;">{ai_grade}</span></div>
                <div style="font-size:16px; font-weight:800; color:{ai_color};">{ai_score}%</div>
            </div>
            <div class="muted" style="margin-top:2px;">{regime_lbl} (ADX {adx_val:.0f}){vix_txt} • {' • '.join(ai_reasons)}</div>
        </div>""", unsafe_allow_html=True)

        gate_ok, gate_notes = evaluate_risk_gate(plan, capital, max_daily_loss_pct, rr1, curr_sym, sniper_mode=sniper_mode, ai_score=ai_score, adx_val=adx_val, vix_val=vix_val, chop_filter=chop_filter)
        st.markdown(f"""
        <div class="{'gate-pass' if gate_ok else 'gate-block'}">
            <b>{'🚦 SNIPER GATE: PASS 🟢' if gate_ok else '🚦 SNIPER GATE: BLOCK 🔴'}</b>
            <span class="muted"> • {' | '.join(gate_notes)}</span>
        </div>""", unsafe_allow_html=True)

        cv1, cv2 = st.columns([2, 2])
        with cv1:
            chart_view = st.radio("View", ["📊 SMC Pro", "📺 TradingView"], horizontal=True, label_visibility="collapsed")
        with cv2:
            if plan and st.button("📲 Send Setup to Telegram", use_container_width=True):
                msg = f"🚨 *{symbol}* ({interval}) | {ai_grade} ({ai_score}%)\n{plan['direction']}\nEntry: {curr_sym}{plan['entry']} | SL: {curr_sym}{plan['sl']}\nT1: {curr_sym}{plan['t1']} | T2: {curr_sym}{plan['t2']}"
                ok, res = send_telegram_alert(tg_token, tg_chat_id, msg)
                st.toast("Sent!" if ok else res)

        if chart_view == "📺 TradingView":
            tv_sym, tv_tf = map_to_tv_symbol(symbol), map_to_tv_interval(interval)
            tv_html = f"""<!DOCTYPE html><html><head><style>html,body{{margin:0;padding:0;background:#090c12;overflow:hidden;}}</style></head>
            <body><div class="tradingview-widget-container" style="height:{chart_height}px;width:100%;">
            <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" async>
            {{"width":"100%","height":{chart_height},"symbol":"{tv_sym}","interval":"{tv_tf}","timezone":"Asia/Kolkata","theme":"dark","style":"1","locale":"en","backgroundColor":"#090c12","gridColor":"rgba(31,41,55,0.35)","allow_symbol_change":true,"hide_side_toolbar":true,"calendar":false}}
            </script></div></body></html>"""
            components.html(tv_html, height=chart_height)
        else:
            with st.expander("🎛️ Chart Layers", expanded=False):
                l1, l2, l3, l4 = st.columns(4)
                show_ob = l1.checkbox("OB", value=True)
                show_fvg = l2.checkbox("FVG", value=True)
                show_bos = l3.checkbox("BOS/CHoCH", value=True)
                show_liq = l4.checkbox("💧Liquidity", value=True)
                l5, l6, l7 = st.columns(3)
                show_pd = l5.checkbox("Prem/Disc", value=True)
                show_vp = l6.checkbox("Vol Profile", value=True)
                show_ema = l7.checkbox("50 EMA", value=True)

            time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
            df['Time_Str'] = pd.to_datetime(df['Time']).dt.strftime(time_fmt)
            time_to_str = dict(zip(df['Time'], df['Time_Str']))
            plot_df = df.tail(chart_candles).copy()
            valid_times = set(plot_df['Time_Str'])
            first_t, last_t = plot_df['Time_Str'].iloc[0], plot_df['Time_Str'].iloc[-1]

            fig = go.Figure(data=[go.Candlestick(
                x=plot_df['Time_Str'], open=plot_df['Open'], high=plot_df['High'],
                low=plot_df['Low'], close=plot_df['Close'],
                increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
            )])
            if show_ema:
                fig.add_trace(go.Scatter(x=plot_df['Time_Str'], y=plot_df['EMA50'], line=dict(color='orange', width=1.4)))

            vp_max = 1
            if show_vp:
                centers, vals, poc = calculate_volume_profile(plot_df)
                if centers and max(vals) > 0:
                    vp_max = max(vals)
                    fig.add_trace(go.Bar(x=vals, y=centers, orientation='h', xaxis='x2', marker=dict(color='rgba(99, 102, 241, 0.2)'), showlegend=False))
                    fig.add_hline(y=poc, line_dash="dot", line_color="#eab308", annotation_text=f"POC {poc}", annotation_position="top left", annotation_font_size=9)

            if show_pd:
                fig.add_shape(type="rect", x0=first_t, y0=pd_eq, x1=last_t, y1=pd_high, fillcolor="rgba(239, 68, 68, 0.04)", line_width=0)
                fig.add_shape(type="rect", x0=first_t, y0=pd_low, x1=last_t, y1=pd_eq, fillcolor="rgba(16, 185, 129, 0.04)", line_width=0)
                fig.add_hline(y=pd_eq, line_dash="dash", line_color="#64748b", annotation_text=f"EQ {pd_eq}", annotation_position="bottom left", annotation_font_size=9)

            if show_fvg:
                for fvg in fvgs:
                    x0 = time_to_str.get(fvg['Time'], first_t)
                    if x0 not in valid_times: x0 = first_t
                    fig.add_shape(type="rect", x0=x0, y0=fvg['Bottom'], x1=last_t, y1=fvg['Top'], fillcolor="rgba(0,255,100,0.13)" if "Bullish" in fvg['Type'] else "rgba(255,50,50,0.13)", line_width=0)

            if show_ob:
                for ob in obs:
                    x0 = time_to_str.get(ob['Time'], first_t)
                    if x0 not in valid_times: x0 = first_t
                    fig.add_shape(type="rect", x0=x0, y0=ob['Low'], x1=last_t, y1=ob['High'], fillcolor="rgba(0,150,255,0.2)" if "Bullish" in ob['Type'] else "rgba(255,120,0,0.2)", line=dict(color="deepskyblue" if "Bullish" in ob['Type'] else "orangered", width=1.1))

            if show_bos:
                for ev in struct_events:
                    b_t = time_to_str.get(ev['Break_Time'])
                    if b_t not in valid_times: continue
                    s_t = time_to_str.get(ev['Start_Time'], first_t)
                    if s_t not in valid_times: s_t = first_t
                    fig.add_shape(type="line", x0=s_t, y0=ev['Level'], x1=b_t, y1=ev['Level'], line=dict(color=ev['Color'], width=1.1, dash="dot"))
                    fig.add_annotation(x=b_t, y=ev['Level'], text=ev['Label'], showarrow=False, yshift=8 if ev['Dir'] == "up" else -8, font=dict(color=ev['Color'], size=9))

            if show_liq:
                for sw in sweeps:
                    sw_t = time_to_str.get(sw['Time'])
                    if sw_t in valid_times:
                        fig.add_annotation(x=sw_t, y=sw['Price'], text="💧SSL" if sw['Dir'] == "up" else "💧BSL", showarrow=False, yshift=-11 if sw['Dir'] == "up" else 11, font=dict(color="#38bdf8" if sw['Dir'] == "up" else "#fb7185", size=9))

            if plan:
                fig.add_hline(y=plan['entry'], line_dash="dash", line_color="#00BFFF", annotation_text=f"ENTRY {plan['entry']}", annotation_position="top right", annotation_font_size=9)
                fig.add_hline(y=plan['sl'], line_dash="dash", line_color="#FF4B4B", annotation_text=f"SL {plan['sl']}", annotation_position="bottom right", annotation_font_size=9)
                fig.add_hline(y=plan['t1'], line_dash="dot", line_color="#00FF7F", annotation_text=f"T1 {plan['t1']}", annotation_position="top right", annotation_font_size=9)

            fig.update_layout(
                template="plotly_dark", paper_bgcolor="#090c12", plot_bgcolor="#0e131d",
                xaxis_type="category", xaxis=dict(nticks=5, showgrid=False),
                xaxis2=dict(overlaying='x', side='top', showgrid=False, visible=False, range=[0, vp_max * 4.5]),
                yaxis=dict(side="right", gridcolor="#1f2937"), xaxis_rangeslider_visible=False,
                height=chart_height, margin=dict(l=4, r=4, t=12, b=10), showlegend=False
            )
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

        p1, p2, p3 = st.columns([1, 1.5, 1.5])
        default_qty = plan['qty'] if (plan and plan['qty'] > 0) else 25
        p_qty = p1.number_input("Qty", min_value=1, value=int(default_qty), step=1, label_visibility="collapsed")
        if p2.button(f"🟢 BUY / LONG @ {curr_sym}{last_price:,.1f}", type="primary", use_container_width=True):
            sl_v = plan['sl'] if plan else round(last_price * 0.992, 2)
            st.session_state.paper_positions.append({"id": f"{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Long", "Entry": round(last_price, 2), "SL": sl_v, "Orig_SL": sl_v, "BE": False, "Qty": int(p_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"BUY Placed: {symbol} x {p_qty}")
            st.rerun()
        if p3.button(f"🔴 SELL / SHORT @ {curr_sym}{last_price:,.1f}", use_container_width=True):
            sl_v = plan['sl'] if plan else round(last_price * 1.008, 2)
            st.session_state.paper_positions.append({"id": f"{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Short", "Entry": round(last_price, 2), "SL": sl_v, "Orig_SL": sl_v, "BE": False, "Qty": int(p_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"SELL Placed: {symbol} x {p_qty}")
            st.rerun()

        if st.session_state.paper_positions:
            st.markdown("##### 🎮 Open Paper Positions")
            for idx_p, pos in enumerate(list(st.session_state.paper_positions)):
                if pos["Symbol"] == symbol:
                    curr_p = last_price
                else:
                    pos_df = get_market_data(pos["Symbol"], "1d", "15m")
                    curr_p = float(pos_df['Close'].iloc[-1]) if (pos_df is not None and not pos_df.empty) else pos["Entry"]
                run_pnl = (curr_p - pos["Entry"]) * pos["Qty"] if pos["Direction"] == "Long" else (pos["Entry"] - curr_p) * pos["Qty"]

                orig_sl = pos.get("Orig_SL", pos["Entry"] * (0.992 if pos["Direction"] == "Long" else 1.008))
                r_dist = max(abs(pos["Entry"] - orig_sl), pos["Entry"] * 0.002)
                if auto_be_global and not pos.get("BE", False):
                    if (pos["Direction"] == "Long" and curr_p >= pos["Entry"] + r_dist) or (pos["Direction"] == "Short" and curr_p <= pos["Entry"] - r_dist):
                        st.session_state.paper_positions[idx_p]["SL"] = pos["Entry"]
                        st.session_state.paper_positions[idx_p]["BE"] = True

                be_tag = ' <span class="badge-bull">🔒 BE</span>' if st.session_state.paper_positions[idx_p].get("BE") else ""
                pcs = get_currency(pos["Symbol"])
                pc1, pc2 = st.columns([4, 1])
                with pc1:
                    b = '<span class="badge-bull">Long</span>' if pos["Direction"] == "Long" else '<span class="badge-bear">Short</span>'
                    st.markdown(f'<div class="journal-row"><div><b>{pos["Symbol"]}</b> {b}{be_tag} <span class="muted">• {pos["Qty"]} @ {pcs}{pos["Entry"]}</span></div><div class="{"green-txt" if run_pnl>=0 else "red-txt"}">{pcs}{run_pnl:+,.1f}</div></div>', unsafe_allow_html=True)
                with pc2:
                    if st.button("❌ Close", key=f"close_{pos['id']}_{idx_p}", use_container_width=True):
                        rec = {"Date": datetime.now().strftime("%d %b %H:%M"), "Symbol": pos["Symbol"], "Direction": pos["Direction"], "Qty": pos["Qty"], "Entry": pos["Entry"], "Exit": round(curr_p, 2), "Fees": 0.0, "P&L": round(run_pnl, 2)}
                        st.session_state.journal.append(rec)
                        sync_journal_cloud(cloud_webhook, rec)
                        st.session_state.paper_cash_pnl += round(run_pnl, 2)
                        st.session_state.paper_positions.pop(idx_p)
                        st.toast("Closed & Saved!")
                        st.rerun()
    else:
        st.warning("Data load nahi hua. Koi aur symbol ya timeframe try karein.")

# ==========================================
# TAB 2: 🎯 SNIPER TARGETS (EXACT PINPOINT ENGINE)
# ==========================================
with tab_sniper:
    if df is not None and sniper_tgt is not None:
        st_dir = "LONG 🟢" if sniper_tgt["is_bull"] else "SHORT 🔴"
        st.markdown(f"""
        <div class="target-hero">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div style="font-size:15px; font-weight:800;">🎯 EXACT SNIPER TARGET: <span class="green-txt">{curr_sym}{sniper_tgt['pinpoint']:,.2f}</span></div>
                <span class="badge-bull">{st_dir}</span>
            </div>
            <div class="muted" style="margin-top:3px;">
                Confluence: <b style="color:#34d399;">{sniper_tgt['conf_pct']}%</b> ({sniper_tgt['near_cnt']}/5 Overlap) • +{sniper_tgt['dist_pts']} pts • R:R <b>1:{sniper_tgt['rr']}</b>
            </div>
            <div style="display:flex; gap:14px; margin-top:7px; font-size:12px; flex-wrap:wrap;">
                <div><b>T1:</b> <span class="green-txt">{curr_sym}{sniper_tgt['t1']:,.2f}</span></div>
                <div><b>T2:</b> <span style="color:#60a5fa; font-weight:700;">{curr_sym}{sniper_tgt['t2']:,.2f}</span></div>
                <div><b>T3:</b> <span class="amber-txt">{curr_sym}{sniper_tgt['t3']:,.2f}</span></div>
            </div>
        </div>""", unsafe_allow_html=True)

        t_df = df.tail(45).copy()
        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        t_df['Time_Str'] = pd.to_datetime(t_df['Time']).dt.strftime(time_fmt)
        tf_first, tf_last = t_df['Time_Str'].iloc[0], t_df['Time_Str'].iloc[-1]

        t_fig = go.Figure(data=[go.Candlestick(x=t_df['Time_Str'], open=t_df['Open'], high=t_df['High'], low=t_df['Low'], close=t_df['Close'], increasing_line_color='#26a69a', decreasing_line_color='#ef5350')])
        band = max(abs(sniper_tgt['pinpoint'] - sniper_tgt['entry']) * 0.08, last_price * 0.0015)
        t_fig.add_shape(type="rect", x0=tf_first, x1=tf_last, y0=sniper_tgt['pinpoint'] - band, y1=sniper_tgt['pinpoint'] + band, fillcolor="rgba(250, 204, 21, 0.2)", line=dict(color="#eab308", width=1.2))
        t_fig.add_hline(y=sniper_tgt['pinpoint'], line_color="#34d399", line_width=1.8, annotation_text=f"🎯 TARGET {sniper_tgt['pinpoint']}", annotation_position="top right", annotation_font_size=10)
        t_fig.add_hline(y=sniper_tgt['entry'], line_dash="dash", line_color="#60a5fa", annotation_text=f"ENTRY {sniper_tgt['entry']}", annotation_position="top left", annotation_font_size=9)
        t_fig.add_hline(y=sniper_tgt['sl'], line_dash="dot", line_color="#f87171", annotation_text=f"SL {sniper_tgt['sl']}", annotation_position="bottom right", annotation_font_size=9)
        t_fig.update_layout(template="plotly_dark", height=min(chart_height, 330), paper_bgcolor="#090c12", plot_bgcolor="#0e131d", xaxis_type="category", xaxis=dict(nticks=5, showgrid=False), yaxis=dict(side="right", gridcolor="#1f2937"), xaxis_rangeslider_visible=False, margin=dict(l=4, r=4, t=12, b=10), showlegend=False)
        st.plotly_chart(t_fig, use_container_width=True, config={"displayModeBar": False})

        cvd_now = float(df['Vol_Delta'].tail(15).sum())
        is_b = sniper_tgt["is_bull"]
        pills = [
            ("HTF", ("BULLISH" in mtf.get("1H Trend", "") and "BULLISH" in mtf.get("1D Trend", "")) if is_b else ("BEARISH" in mtf.get("1H Trend", "") and "BEARISH" in mtf.get("1D Trend", ""))),
            ("SWEEP", (ssl_swept or any(s['Dir'] == "up" for s in sweeps[-2:])) if is_b else (bsl_swept or any(s['Dir'] == "down" for s in sweeps[-2:]))),
            ("ZONE", ("DISCOUNT" in pd_zone) if is_b else ("PREMIUM" in pd_zone)),
            ("OB", bool(obs)),
            ("CVD", (cvd_now > 0) if is_b else (cvd_now < 0)),
            ("SMT", bool(smt_div and ((is_b and "BULLISH" in smt_div["side"]) or (not is_b and "BEARISH" in smt_div["side"]))))
        ]
        st.markdown('<div class="pill-wrap">' + "".join([f'<span class="{"chk-pill-ok" if ok else "chk-pill-no"}">{"✓" if ok else "○"} {lbl}</span>' for lbl, ok in pills]) + '</div>', unsafe_allow_html=True)

        with st.expander("📐 5-Level Target Matrix", expanded=True):
            m_html = "".join([f'<div class="matrix-row"><span class="muted">✓ {name}</span><b>{curr_sym}{val:,.2f}</b></div>' for name, val in sniper_tgt["matrix"]])
            st.markdown(f'<div class="ob-card-neutral">{m_html}</div>', unsafe_allow_html=True)

        st1, st2 = st.columns(2)
        s_qty = plan['qty'] if (plan and plan['qty'] > 0) else 25
        if st1.button(f"🟢 EXECUTE ({st_dir})", type="primary", use_container_width=True, key="exec_tgt"):
            st.session_state.paper_positions.append({"id": f"TGT_{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Long" if is_b else "Short", "Entry": round(last_price, 2), "SL": sniper_tgt['sl'], "Orig_SL": sniper_tgt['sl'], "BE": False, "Qty": int(s_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"Sniper Order Placed: {symbol}")
            st.rerun()
        if st2.button("🔔 TELEGRAM ALERT", use_container_width=True, key="tg_tgt"):
            msg = f"🎯 *SNIPER TARGET — {symbol}*\n{st_dir} | Entry {curr_sym}{sniper_tgt['entry']} | SL {curr_sym}{sniper_tgt['sl']}\nT1: {curr_sym}{sniper_tgt['t1']} ({sniper_tgt['conf_pct']}%)\nT2: {curr_sym}{sniper_tgt['t2']} | T3: {curr_sym}{sniper_tgt['t3']}"
            ok, res = send_telegram_alert(tg_token, tg_chat_id, msg)
            st.toast("Sent!" if ok else res)

# ==========================================
# TAB 3: 🧠 QUANT & AI (MACRO + SMT + EXPIRY SHIELD + CVD + EXPLAINER)
# ==========================================
with tab_quant:
    macro_data = fetch_strip_quotes([("DXY (USD)", "DX-Y.NYB"), ("NASDAQ", "^IXIC"), ("GOLD", "GC=F")])
    m_html = '<div class="pulse-grid">'
    for ml, mv, mc in macro_data:
        is_p = mc >= 0
        m_html += f"""
        <div class="{'pulse-card' if is_p else 'pulse-card pulse-card-red'}">
            <div class="pulse-lbl">🌍 {ml}</div>
            <div class="pulse-val">{f'{mv:,.2f}' if mv > 0 else '—'}</div>
            <div class="{'pulse-chg-g' if is_p else 'pulse-chg-r'}">{mc:+.2f}% {'▲' if is_p else '▼'}</div>
        </div>"""
    st.markdown(m_html + '</div>', unsafe_allow_html=True)

    is_warn, sh_title, sh_sub = get_event_expiry_shield()
    st.markdown(f"""
    <div class="{'shield-warn' if is_warn else 'shield-safe'}">
        <div style="font-weight:800; font-size:13px; color:{'#fbbf24' if is_warn else '#34d399'};">{sh_title}</div>
        <div class="muted" style="margin-top:2px;">{sh_sub}</div>
    </div>""", unsafe_allow_html=True)

    if smt_div:
        st.markdown(f"""
        <div class="ob-card-neutral" style="border-color:rgba(139,92,246,0.55);">
            <b>🧲 SMT Divergence: {smt_div['side']}</b> <span class="muted">({smt_div['pair']})</span>
            <div class="muted">Spread: <b>{smt_div['diff']:+.2f}%</b> • Active {smt_div['a_ret']:+.2f}% vs Pair {smt_div['b_ret']:+.2f}%</div>
        </div>""", unsafe_allow_html=True)

    if df is not None and len(df) > 20:
        q_df = df.tail(45).copy()
        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        q_df['Time_Str'] = pd.to_datetime(q_df['Time']).dt.strftime(time_fmt)
        t_map = dict(zip(q_df['Time'], q_df['Time_Str']))

        q_fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_heights=[0.7, 0.3])
        q_fig.add_trace(go.Candlestick(x=q_df['Time_Str'], open=q_df['Open'], high=q_df['High'], low=q_df['Low'], close=q_df['Close'], increasing_line_color='#26a69a', decreasing_line_color='#ef5350'), row=1, col=1)

        cvd_clr = '#34d399' if float(q_df['CVD'].iloc[-1]) >= float(q_df['CVD'].iloc[0]) else '#f87171'
        q_fig.add_trace(go.Scatter(
            x=q_df['Time_Str'], y=q_df['CVD'], mode='lines',
            line=dict(color=cvd_clr, width=2), fill='tozeroy',
            fillcolor='rgba(52,211,153,0.12)' if cvd_clr == '#34d399' else 'rgba(248,113,113,0.12)'
        ), row=2, col=1)

        if absorption and absorption['Time'] in t_map:
            q_fig.add_annotation(
                x=t_map[absorption['Time']], y=absorption['Price'], text=f"⚡ {absorption['Type']}",
                showarrow=True, arrowhead=2,
                arrowcolor='#34d399' if absorption['Dir'] == 'bull' else '#f87171',
                bgcolor='#0f172a', bordercolor='#34d399' if absorption['Dir'] == 'bull' else '#f87171',
                font=dict(color='#34d399' if absorption['Dir'] == 'bull' else '#f87171', size=10),
                row=1, col=1
            )

        q_fig.update_layout(template="plotly_dark", height=min(chart_height, 360), paper_bgcolor="#090c12", plot_bgcolor="#0e131d", xaxis_rangeslider_visible=False, showlegend=False, margin=dict(l=4, r=4, t=12, b=10))
        q_fig.update_xaxes(type="category", nticks=5, showgrid=False)
        q_fig.update_yaxes(side="right", gridcolor="#1f2937")
        st.plotly_chart(q_fig, use_container_width=True, config={"displayModeBar": False})

        ai_lines = build_hinglish_ai_explainer(plan, mtf, pd_zone, sweeps, absorption, macro_data, smt_div, ai_score, ai_grade)
        st.markdown(f"""
        <div class="ai-box">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                <span style="font-weight:800; font-size:13.5px;">🧠 AI SETUP EXPLAINER (Hinglish)</span>
                <span style="color:{ai_color}; font-weight:800; font-size:12.5px;">{ai_score}% ({ai_grade})</span>
            </div>
            <div style="font-size:12.5px; line-height:1.6;">{'<br>'.join(ai_lines)}</div>
        </div>""", unsafe_allow_html=True)

        if st.button("📲 Share AI Report to Telegram", use_container_width=True):
            clean_txt = "\n".join([ln.replace("**", "*") for ln in ai_lines])
            ok, res = send_telegram_alert(tg_token, tg_chat_id, f"🧠 *OrderBlock Pro AI Report — {symbol}*\n{clean_txt}")
            st.toast("Sent!" if ok else res)

# ==========================================
# TAB 4: 🔍 MULTI-MARKET SCANNER + 24/7 BOT YAML
# ==========================================
with tab_scan:
    scan_market = st.radio("Watchlist:", ["🇮🇳 NSE/BSE", "🪙 24/7 Crypto", "🌍 All"], horizontal=True)
    base_list = INDIAN_WATCHLIST if "NSE" in scan_market else (CRYPTO_WATCHLIST if "Crypto" in scan_market else INDIAN_WATCHLIST + CRYPTO_WATCHLIST)
    signal_filter = st.selectbox("Filter", ["All Active Setups", "BUY / LONG Only", "SELL / SHORT Only", "Show All"])
    auto_send_tg = st.checkbox("📲 Auto-send Telegram Alerts", value=False)

    if st.button("🚀 Run SMC Scan", type="primary", use_container_width=True):
        results, prog = [], st.progress(0)
        for idx, sym in enumerate(base_list):
            s_df = get_market_data(sym, period, interval)
            c_sym = get_currency(sym)
            if s_df is not None and len(s_df) > 10:
                s_fvgs, s_obs = detect_fvg(s_df), detect_order_blocks(s_df)
                s_plan, s_price, _, s_rsi, _ = generate_trade_plan(s_df, s_obs, capital, risk_pct, rr1, rr2, use_conf_filter)
                has_fvg = bool(s_plan and s_fvgs and (("BUY" in s_plan['direction'] and "Bullish" in s_fvgs[-1]['Type']) or ("SELL" in s_plan['direction'] and "Bearish" in s_fvgs[-1]['Type'])))
                if auto_send_tg and s_plan and (has_fvg if only_ob_fvg else True):
                    send_telegram_alert(tg_token, tg_chat_id, f"🚨 *{sym}* ({interval})\n{s_plan['direction']} | Entry {c_sym}{s_plan['entry']} | SL {c_sym}{s_plan['sl']} | T1 {c_sym}{s_plan['t1']}")
                results.append({"Symbol": sym, "Price": f"{c_sym}{round(s_price, 2)}", "RSI": s_rsi, "Signal": s_plan['direction'] if s_plan else "WAIT ⏳", "OB+FVG": "YES 🔥" if has_fvg else "No", "Entry": s_plan['entry'] if s_plan else None, "SL": s_plan['sl'] if s_plan else None, "T1": s_plan['t1'] if s_plan else None})
            prog.progress((idx + 1) / len(base_list))
        prog.empty()
        if results:
            res_df = pd.DataFrame(results)
            if signal_filter == "All Active Setups": res_df = res_df[res_df["Signal"] != "WAIT ⏳"]
            elif "BUY" in signal_filter: res_df = res_df[res_df["Signal"].str.contains("BUY")]
            elif "SELL" in signal_filter: res_df = res_df[res_df["Signal"].str.contains("SELL")]
            st.dataframe(res_df, use_container_width=True, hide_index=True)

    with st.expander("🤖 24/7 Auto-Scanner (GitHub Actions Setup)"):
        st.code("""name: OrderBlock 24/7 Scanner
on:
  schedule:
    - cron: '*/15 * * * *'
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - run: pip install yfinance pandas requests
      - env:
          TG_TOKEN: ${{ secrets.TG_TOKEN }}
          TG_CHAT_ID: ${{ secrets.TG_CHAT_ID }}
        run: python -c "print('Add scanner_bot.py here')" """, language="yaml")

# ==========================================
# TAB 5: 📓 TRADING JOURNAL + CLOUD SYNC
# ==========================================
with tab_journal:
    with st.expander("➕ Manual Trade / CSV Restore", expanded=len(st.session_state.journal) == 0):
        uploaded_csv = st.file_uploader("Upload CSV", type=["csv"])
        if uploaded_csv is not None:
            st.session_state.journal = pd.read_csv(uploaded_csv).to_dict("records")
            st.success("Loaded!")
        with st.form("pro_journal_form", clear_on_submit=True):
            j1, j2, j3 = st.columns(3)
            with j1:
                j_sym = st.text_input("Symbol", value=symbol)
                j_dir = st.selectbox("Dir", ["Long", "Short"])
            with j2:
                j_entry = st.number_input("Entry", min_value=0.0, value=0.0, step=1.0)
                j_exit = st.number_input("Exit", min_value=0.0, value=0.0, step=1.0)
            with j3:
                j_qty = st.number_input("Qty", min_value=1, value=1, step=1)
                j_fees = st.number_input("Fees", min_value=0.0, value=0.0, step=5.0)
            if st.form_submit_button("✅ Save Trade", use_container_width=True):
                gross = (j_exit - j_entry) * j_qty if j_dir == "Long" else (j_entry - j_exit) * j_qty
                rec = {"Date": datetime.now().strftime("%d %b %H:%M"), "Symbol": j_sym.upper(), "Direction": j_dir, "Qty": j_qty, "Entry": round(j_entry, 2), "Exit": round(j_exit, 2), "Fees": round(j_fees, 2), "P&L": round(gross - j_fees, 2)}
                st.session_state.journal.append(rec)
                sync_journal_cloud(cloud_webhook, rec)
                st.rerun()

    if st.session_state.journal:
        j_df = pd.DataFrame(st.session_state.journal)
        j_df["P&L"] = pd.to_numeric(j_df["P&L"], errors="coerce").fillna(0.0)
        net_pnl = round(j_df["P&L"].sum(), 2)
        wr = round((len(j_df[j_df["P&L"] > 0]) / len(j_df)) * 100, 1)
        st.markdown(f'<div class="ob-card-neutral"><div class="muted">Net P&L ({len(j_df)} trades • {wr}% WR)</div><div style="font-size:24px;" class="{"green-txt" if net_pnl>=0 else "red-txt"}">{curr_sym}{net_pnl:+,.2f}</div></div>', unsafe_allow_html=True)
        for row in reversed(st.session_state.journal):
            badge = '<span class="badge-bull">Long</span>' if row.get("Direction") == "Long" else '<span class="badge-bear">Short</span>'
            pnl_v = float(row.get("P&L", 0))
            st.markdown(f'<div class="journal-row"><div><b>{row.get("Symbol")}</b> {badge}<div class="muted">{row.get("Date")} • Qty {row.get("Qty")}</div></div><div class="{"green-txt" if pnl_v>=0 else "red-txt"}">{curr_sym}{pnl_v:+,.1f}</div></div>', unsafe_allow_html=True)
        c_dl, c_clr = st.columns(2)
        c_dl.download_button("⬇️ Download CSV", j_df.to_csv(index=False).encode("utf-8"), file_name=f"journal_{datetime.now().strftime('%Y%m%d')}.csv", mime="text/csv", use_container_width=True)
        if c_clr.button("🗑️ Clear Journal", use_container_width=True):
            st.session_state.journal = []
            st.rerun()
    else:
        st.info("Abhi journal khali hai. SMC Chart ya Sniper Targets se 1-Click Paper Trade place karo!")
