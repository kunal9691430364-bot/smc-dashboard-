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
    page_title="OrderBlock Pro Terminal",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- SAFE SECRETS HELPER ---
def get_secret(key, default=""):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default

# --- SESSION STATE INIT ---
if "journal" not in st.session_state:
    st.session_state.journal = []
if "paper_positions" not in st.session_state:
    st.session_state.paper_positions = []
if "paper_cash_pnl" not in st.session_state:
    st.session_state.paper_cash_pnl = 0.0
if "replay_idx" not in st.session_state:
    st.session_state.replay_idx = 35
if "replay_symbol" not in st.session_state:
    st.session_state.replay_symbol = ""
if "replay_trade" not in st.session_state:
    st.session_state.replay_trade = None
if "replay_log" not in st.session_state:
    st.session_state.replay_log = []

# --- NATIVE APP + GLASSMORPHISM NEON CSS ---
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

    /* Glowing Pill-Style Tabs */
    div[data-baseweb="tab-list"] {
        gap: 6px;
        background: rgba(15, 21, 35, 0.72);
        border: 1px solid rgba(148, 163, 184, 0.14);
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

    /* Quick-Pulse & Macro Strips */
    .pulse-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 6px;
        margin: 6px 0 8px 0;
    }
    .pulse-card {
        background: rgba(17, 24, 39, 0.65);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(52, 211, 153, 0.28);
        border-radius: 10px;
        padding: 6px 8px;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.25);
    }
    .pulse-card-red { border-color: rgba(248, 113, 113, 0.32); }
    .pulse-lbl { font-size: 10px; color: #94a3b8; font-weight: 700; letter-spacing: 0.3px; }
    .pulse-val { font-size: 13px; font-weight: 800; color: #f8fafc; margin-top: 1px; }
    .pulse-chg-g { font-size: 10.5px; color: #34d399; font-weight: 700; }
    .pulse-chg-r { font-size: 10.5px; color: #f87171; font-weight: 700; }

    /* Shield Banner */
    .shield-warn {
        background: linear-gradient(90deg, rgba(180, 83, 9, 0.25) 0%, rgba(217, 119, 6, 0.14) 100%);
        border: 1px solid rgba(251, 191, 36, 0.6);
        border-radius: 11px; padding: 9px 12px; margin: 6px 0 8px 0;
        box-shadow: 0 0 14px rgba(251, 191, 36, 0.12);
    }
    .shield-safe {
        background: rgba(16, 185, 129, 0.1);
        border: 1px solid rgba(16, 185, 129, 0.4);
        border-radius: 11px; padding: 8px 12px; margin: 6px 0 8px 0;
    }

    /* Glassmorphism Cards */
    .ob-card-bull {
        background: linear-gradient(145deg, rgba(11, 28, 22, 0.85) 0%, rgba(13, 19, 28, 0.85) 100%);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(16, 185, 129, 0.45);
        border-radius: 12px; padding: 10px 12px; margin-bottom: 8px;
        box-shadow: 0 0 16px rgba(16, 185, 129, 0.1);
    }
    .ob-card-bear {
        background: linear-gradient(145deg, rgba(30, 14, 20, 0.85) 0%, rgba(13, 19, 28, 0.85) 100%);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(239, 68, 68, 0.45);
        border-radius: 12px; padding: 10px 12px; margin-bottom: 8px;
        box-shadow: 0 0 16px rgba(239, 68, 68, 0.1);
    }
    .ob-card-neutral {
        background: rgba(17, 22, 34, 0.78);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 12px; padding: 10px 12px; margin-bottom: 8px;
    }
    .metric-card {
        background: linear-gradient(145deg, rgba(16, 22, 36, 0.85) 0%, rgba(12, 16, 24, 0.9) 100%);
        border: 1px solid #1e293b; border-radius: 10px;
        padding: 9px 11px; margin-bottom: 8px;
    }
    .ai-box {
        background: linear-gradient(90deg, rgba(17, 24, 39, 0.9) 0%, rgba(30, 24, 62, 0.88) 100%);
        border: 1px solid rgba(139, 92, 246, 0.65);
        border-radius: 12px; padding: 9px 12px; margin: 6px 0;
        box-shadow: 0 0 16px rgba(139, 92, 246, 0.18);
    }
    .target-hero {
        background: linear-gradient(135deg, rgba(16, 40, 34, 0.9) 0%, rgba(28, 22, 56, 0.9) 100%);
        border: 1px solid rgba(52, 211, 153, 0.6);
        border-radius: 12px; padding: 11px 13px; margin: 6px 0 8px 0;
        box-shadow: 0 0 18px rgba(52, 211, 153, 0.14);
    }
    .gate-pass {
        background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.45);
        border-radius: 9px; padding: 7px 11px; margin-bottom: 8px; font-size: 12.5px;
    }
    .gate-block {
        background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.45);
        border-radius: 9px; padding: 7px 11px; margin-bottom: 8px; font-size: 12.5px;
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
    .stButton > button:hover {
        border-color: rgba(139, 92, 246, 0.7) !important;
        box-shadow: 0 0 12px rgba(139, 92, 246, 0.3) !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #10b981 0%, #059669 100%) !important;
        border: 1px solid #34d399 !important;
        color: #ffffff !important;
        box-shadow: 0 0 14px rgba(16, 185, 129, 0.32) !important;
    }
    .news-card {
        background: rgba(17, 22, 34, 0.8); border: 1px solid #1e293b;
        border-left: 3px solid #818cf8;
        border-radius: 10px; padding: 11px 13px; margin-bottom: 8px;
    }
    .news-card a { color: #e6edf3; text-decoration: none; font-weight: 700; font-size: 14px; }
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

NSE_SECTORS = {
    "NIFTY BANK": "^NSEBANK",
    "NIFTY IT": "^CNXIT",
    "NIFTY AUTO": "^CNXAUTO",
    "NIFTY PHARMA": "^CNXPHARMA",
    "NIFTY METAL": "^CNXMETAL",
    "NIFTY FMCG": "^CNXFMCG"
}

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
        "BTC-USD": "BINANCE:BTCUSDT", "ETH-USD": "BINANCE:ETHUSDT", "SOL-USD": "BINANCE:SOLUSDT",
        "BNB-USD": "BINANCE:BNBUSDT", "XRP-USD": "BINANCE:XRPUSDT", "ADA-USD": "BINANCE:ADAUSDT"
    }
    if sym in mapping: return mapping[sym]
    if sym.endswith(".NS") or sym.endswith(".BO"): return f"BSE:{sym.split('.')[0]}"
    if sym.endswith("-USD"): return f"BINANCE:{sym.replace('-USD', 'USDT')}"
    return sym

def map_to_tv_interval(tf):
    return {"5m": "5", "15m": "15", "30m": "30", "1h": "60", "1d": "D"}.get(tf, "15")

def fmt_compact(val):
    av = abs(val)
    sign = "+" if val > 0 else ("-" if val < 0 else "")
    if av >= 1_000_000: return f"{sign}{av/1_000_000:.2f}M"
    if av >= 1_000: return f"{sign}{av/1_000:.1f}K"
    return f"{sign}{av:.1f}"

def send_telegram_alert(bot_token, chat_id, message):
    if not bot_token or not chat_id:
        return False, "Bot Token ya Chat ID missing hai."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        res = requests.post(url, json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}, timeout=10)
        return (True, "Alert sent!") if res.status_code == 200 else (False, f"Error {res.status_code}")
    except Exception as e:
        return False, str(e)

# --- QUICK-PULSE & GLOBAL MACRO RADAR ---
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
    wd = ist_now.weekday()  # 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri
    hr, mn = ist_now.hour, ist_now.minute
    if wd == 3:
        return True, "⚠️ HIGH VOLATILITY: NIFTY WEEKLY EXPIRY TODAY", "Gamma spikes & institutional unwinding possible • Size kam rakhein"
    if wd == 1:
        return True, "⚠️ VOLATILITY ALERT: SENSEX / FINNIFTY EXPIRY", "Intraday stop-hunting high reh sakti hai • Strict SL follow karein"
    if wd == 2 and (hr == 14 or hr >= 18):
        return True, "⚠️ MACRO WATCH: MID-WEEK US SESSION / FED RISK", "US session open par sharp moves aa sakte hain"
    if wd == 4 and hr >= 17:
        return True, "⚠️ FRIDAY US MACRO / WEEKEND POSITIONING", "Crypto & Global indices mein sharp volatility possible"
    if wd in [5, 6]:
        return False, "🧪 WEEKEND PRACTICE MODE ACTIVE", "NSE market band hai — Crypto 24/7 live hai & Bar Replay se practice karein"
    if (hr == 9 and mn <= 30) or (hr == 14 and mn >= 45):
        return True, "⚡ OPENING / CLOSING VOLATILITY WINDOW", "Institutional order flow heavy hai — candle close ka wait karein"
    return False, "🛡️ EVENT SHIELD: NORMAL VOLATILITY", "Koi major weekly expiry trap nahi • Standard SMC rules follow karein"

# 1. Data Fetching + Indicators + CVD Order Flow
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
        df['EMA20'] = df['Close'].ewm(span=20, adjust=False).mean()

        delta = df['Close'].diff()
        gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        rs = gain / loss.replace(0, pd.NA)
        df['RSI'] = (100 - (100 / (1 + rs))).fillna(50.0)

        if 'Volume' in df.columns:
            df['Vol_MA20'] = df['Volume'].rolling(20).mean().fillna(0)
        else:
            df['Volume'] = 0
            df['Vol_MA20'] = 0

        candle_range = (df['High'] - df['Low']).replace(0, np.nan)
        buy_ratio = ((df['Close'] - df['Low']) - (df['High'] - df['Close'])) / candle_range
        buy_ratio = buy_ratio.fillna(0.0)
        df['Vol_Delta'] = buy_ratio * (df['Volume'] if df['Volume'].sum() > 0 else 1000.0)
        df['CVD'] = df['Vol_Delta'].cumsum()
        return df
    except Exception:
        return None

@st.cache_data(ttl=300)
def get_stock_news(symbol):
    try:
        raw_news = yf.Ticker(symbol).news or []
        parsed = []
        for item in raw_news[:10]:
            content = item.get("content", item)
            title = content.get("title") or item.get("title")
            link = (content.get("canonicalUrl") or {}).get("url") or (content.get("clickThroughUrl") or {}).get("url") or item.get("link") or "#"
            publisher = (content.get("provider") or {}).get("displayName") or item.get("publisher") or "Market News"
            pub_date = (content.get("pubDate") or "")[:16].replace("T", " ")
            if title:
                parsed.append({"title": title, "publisher": publisher, "link": link, "date": pub_date})
        return parsed
    except Exception:
        return []

@st.cache_data(ttl=60)
def get_sector_flow_data():
    flow_series, summary = {}, []
    for name, sym in NSE_SECTORS.items():
        sdf = get_market_data(sym, "5d", "15m")
        if sdf is not None and len(sdf) > 5:
            base = float(sdf['Close'].iloc[0])
            pct_series = ((sdf['Close'] - base) / base) * 100
            last_pct = round(float(pct_series.iloc[-1]), 2)
            flow_series[name] = (sdf['Time'].tail(40), pct_series.tail(40))
            summary.append({"Sector": name, "Symbol": sym, "Change (%)": last_pct, "Price": round(float(sdf['Close'].iloc[-1]), 2)})
    summary.sort(key=lambda x: x["Change (%)"], reverse=True)
    return flow_series, summary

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

# 2. FULL SMC + QUANT ABSORPTION ENGINE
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
                obs.append({'Type': 'Bullish OB', 'Time': curr['Time'], 'High': round(float(curr['High']), 2), 'Low': round(float(curr['Low']), 2), 'Idx': i})
        elif curr['Close'] > curr['Open'] and nxt['Close'] < nxt['Open']:
            if nxt['Close'] < curr['Low'] and (nxt['Open'] - nxt['Close']) > 1.5 * (curr['Close'] - curr['Open']):
                obs.append({'Type': 'Bearish OB', 'Time': curr['Time'], 'High': round(float(curr['High']), 2), 'Low': round(float(curr['Low']), 2), 'Idx': i})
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
    first_half, second_half = sub.iloc[:mid], sub.iloc[mid:]

    p_low1, p_low2 = float(first_half['Low'].min()), float(second_half['Low'].min())
    c_low1, c_low2 = float(first_half['CVD'].min()), float(second_half['CVD'].min())

    p_high1, p_high2 = float(first_half['High'].max()), float(second_half['High'].max())
    c_high1, c_high2 = float(first_half['CVD'].max()), float(second_half['CVD'].max())

    if p_low2 < p_low1 and c_low2 > c_low1:
        idx = int(second_half['Low'].idxmin())
        return {"Type": "BUY ABSORPTION ⚡", "Dir": "bull", "Time": sub['Time'].iloc[idx], "Price": round(p_low2, 2), "Desc": "Price ne naya Low banaya par CVD upar hai — institutions niche maal utha rahe hain!"}
    if p_high2 > p_high1 and c_high2 < c_high1:
        idx = int(second_half['High'].idxmax())
        return {"Type": "SELL ABSORPTION ⚡", "Dir": "bear", "Time": sub['Time'].iloc[idx], "Price": round(p_high2, 2), "Desc": "Price ne naya High banaya par CVD gir raha hai — upar smart money distribution chal raha hai!"}
    return None

def build_hinglish_ai_explainer(symbol, plan, mtf, pd_zone, sweeps, absorption, macro_data, ai_score, ai_grade):
    lines = []
    dxy_chg = macro_data[0][2] if macro_data else 0.0
    if absorption:
        lines.append(f"• **{absorption['Type']}:** {absorption['Desc']}")
    elif sweeps:
        last_sw = sweeps[-1]
        lines.append(f"• **Liquidity:** Recent **{last_sw['Type']}** (`{last_sw['Price']}`) detect hua hai, reversal/continuation active hai.")
    else:
        lines.append(f"• **Market Structure:** Abhi price **{pd_zone}** mein trade kar raha hai (1H: {mtf.get('1H Trend')}, 1D: {mtf.get('1D Trend')}).")

    if dxy_chg < -0.1:
        lines.append(f"• **Macro Edge:** DXY weak hai (`{dxy_chg:+.2f}%`), jo Nifty aur Crypto ke liye bullish tail-wind deta hai.")
    elif dxy_chg > 0.1:
        lines.append(f"• **Macro Caution:** DXY strong hai (`{dxy_chg:+.2f}%`), isliye upside breakouts par extra confirmation zaroori hai.")
    else:
        lines.append(f"• **Macro Neutral:** Global DXY flat (`{dxy_chg:+.2f}%`) hai — pure local SMC price action par focus karein.")

    if plan and ai_score >= 75:
        lines.append(f"• **Verdict ({ai_grade} - {ai_score}%):** High-probability **{plan['direction']}** setup ready hai. Candle close confirm hote hi plan follow karein.")
    elif plan:
        lines.append(f"• **Verdict ({ai_grade} - {ai_score}%):** Setup ban raha hai ({plan['direction']}), par half quantity ya strict SL ke saath trade karein.")
    else:
        lines.append(f"• **Verdict (WAIT ⏳):** Abhi OB aur 50 EMA align nahi hain — zabardasti entry mat lo, agle liquidity sweep ka wait karo.")
    return lines

def detect_nse_orb(df, symbol, interval):
    if symbol.endswith("-USD") or interval not in ["5m", "15m", "30m"]:
        return None
    try:
        ts = pd.to_datetime(df['Time'])
        ts_ist = ts.dt.tz_convert("Asia/Kolkata") if ts.dt.tz is not None else ts
        latest_date = ts_ist.dt.date.iloc[-1]
        mask = (ts_ist.dt.date == latest_date) & ((ts_ist.dt.hour == 9) & (ts_ist.dt.minute >= 15) & (ts_ist.dt.minute < 45))
        orb_df = df[mask]
        if orb_df.empty:
            return None
        return {"High": round(float(orb_df['High'].max()), 2), "Low": round(float(orb_df['Low'].min()), 2), "Start_Time": orb_df['Time'].iloc[0]}
    except Exception:
        return None

def calculate_volume_profile(plot_df, bins=22):
    p_min, p_max = float(plot_df['Low'].min()), float(plot_df['High'].max())
    if p_max <= p_min:
        return None, None, None
    edges = pd.interval_range(start=p_min, end=p_max, periods=bins)
    typical = (plot_df['High'] + plot_df['Low'] + plot_df['Close']) / 3
    use_vol = plot_df['Volume'].sum() > 0
    weights = plot_df['Volume'] if use_vol else pd.Series([1.0] * len(plot_df), index=plot_df.index)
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
    curr = float(df['Close'].iloc[-1])
    zone = "DISCOUNT (Buy Zone) 🟢" if curr <= eq else "PREMIUM (Sell Zone) 🔴"
    return sh, sl, eq, zone

def compute_liquidity_pools(df, lookback=45):
    sub = df.tail(lookback)
    bsl_level = round(float(sub['High'].max()), 2)
    ssl_level = round(float(sub['Low'].min()), 2)
    curr = float(df['Close'].iloc[-1])
    recent_5 = df.tail(5)
    bsl_swept = bool((recent_5['High'].max() >= bsl_level * 0.999) and (curr < bsl_level))
    ssl_swept = bool((recent_5['Low'].min() <= ssl_level * 1.001) and (curr > ssl_level))
    return bsl_level, ssl_level, bsl_swept, ssl_swept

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

def compute_ai_setup_rating(plan, mtf, fvgs, struct_events, sweeps, last_rsi, pd_zone):
    if not plan:
        return 25, "AVOID ❌", "#f87171", ["OB & 50 EMA not aligned"]
    score = 30
    reasons = ["OB+EMA (+30)"]
    is_buy = "BUY" in plan['direction']

    if (is_buy and "DISCOUNT" in pd_zone) or (not is_buy and "PREMIUM" in pd_zone):
        score += 15; reasons.append("Zone (+15)")
    if (is_buy and "BULLISH" in mtf.get("1H Trend", "")) or (not is_buy and "BEARISH" in mtf.get("1H Trend", "")):
        score += 15; reasons.append("1H (+15)")
    if (is_buy and "BULLISH" in mtf.get("1D Trend", "")) or (not is_buy and "BEARISH" in mtf.get("1D Trend", "")):
        score += 15; reasons.append("1D (+15)")
    if fvgs and ((is_buy and "Bullish" in fvgs[-1]['Type']) or (not is_buy and "Bearish" in fvgs[-1]['Type'])):
        score += 10; reasons.append("FVG (+10)")
    if struct_events and ((is_buy and struct_events[-1]['Dir'] == "up") or (not is_buy and struct_events[-1]['Dir'] == "down")):
        score += 10; reasons.append(f"{struct_events[-1]['Label']} (+10)")
    if sweeps and ((is_buy and sweeps[-1]['Dir'] == "up") or (not is_buy and sweeps[-1]['Dir'] == "down")):
        score += 5; reasons.append("Sweep (+5)")

    score = min(score, 100)
    if score >= 80: return score, "A+ SNIPER 🔥", "#34d399", reasons
    elif score >= 60: return score, "B GRADE 👍", "#60a5fa", reasons
    elif score >= 45: return score, "C (RISKY) ⚠️", "#fbbf24", reasons
    return score, "AVOID ❌", "#f87171", reasons

def evaluate_risk_gate(plan, capital, max_daily_loss_pct, rr1, curr_sym, sniper_mode=False, ai_score=0):
    if not plan:
        return False, ["No active SMC setup (WAIT)"]
    issues = []
    max_daily_amt = capital * (max_daily_loss_pct / 100)
    today_loss = abs(min(0.0, st.session_state.paper_cash_pnl))
    if sniper_mode and ai_score < 75: issues.append(f"Sniper Mode: Score {ai_score}% < 75%")
    if today_loss >= max_daily_amt: issues.append(f"Daily loss limit ({curr_sym}{max_daily_amt:,.0f}) hit")
    if rr1 < 1.5: issues.append(f"R:R (1:{rr1}) < 1.5")
    if plan['qty'] <= 0: issues.append("Qty 0")
    if plan['risk_amt'] > max(0.0, max_daily_amt - today_loss): issues.append("Risk > remaining budget")
    if issues: return False, issues
    return True, [f"Risk {curr_sym}{plan['risk_amt']:,.0f} OK", f"R:R 1:{rr1}", f"Qty {plan['qty']}"]

def run_time_machine(df, entry, sl, target, is_long=True, n_sims=10000, horizon_bars=25):
    returns = df['Close'].pct_change().dropna().values
    if len(returns) < 10 or entry <= 0:
        return None
    rng = np.random.default_rng(42)
    sampled = rng.choice(returns, size=(n_sims, horizon_bars), replace=True)
    paths = entry * np.cumprod(1.0 + sampled, axis=1)

    hit_t = (paths >= target) if is_long else (paths <= target)
    hit_s = (paths <= sl) if is_long else (paths >= sl)

    first_t = np.where(hit_t.any(axis=1), np.argmax(hit_t, axis=1), horizon_bars + 1)
    first_s = np.where(hit_s.any(axis=1), np.argmax(hit_s, axis=1), horizon_bars + 1)

    target_first = int(np.sum(first_t < first_s))
    stop_first = int(np.sum(first_s < first_t))
    still_open = n_sims - target_first - stop_first

    t_pct, s_pct, o_pct = round((target_first / n_sims) * 100, 1), round((stop_first / n_sims) * 100, 1), round((still_open / n_sims) * 100, 1)
    verdict = "FAVORABLE EDGE 🟢" if t_pct >= s_pct + 8 else ("POOR ODDS 🔴" if s_pct >= t_pct + 8 else "COIN FLIP 🟡")
    return {
        "target_pct": t_pct, "stop_pct": s_pct, "open_pct": o_pct,
        "verdict": verdict, "sample_paths": paths[:25],
        "p85": np.percentile(paths, 85, axis=0), "p50": np.percentile(paths, 50, axis=0), "p15": np.percentile(paths, 15, axis=0)
    }

def generate_trade_plan(df, obs, capital, risk_pct, rr1, rr2, use_conf_filter=False):
    last_price = float(df['Close'].iloc[-1])
    last_ema = float(df['EMA50'].iloc[-1])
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
        'ob_low': latest_ob['Low'], 'ob_high': latest_ob['High'],
        'entry': round(entry, 2), 'sl': sl, 't1': t1, 't2': t2,
        'risk_pts': round(risk_per_unit, 2), 'risk_amt': round(risk_amount, 2), 'qty': qty
    }, last_price, trend, last_rsi, None

def run_smc_backtest(df, rr_target, capital, risk_pct):
    trades, obs = [], detect_order_blocks(df, max_obs=100)
    risk_amt = capital * (risk_pct / 100)
    for ob in obs:
        idx = ob['Idx']
        if idx + 2 >= len(df): continue
        c_close, c_ema = float(df['Close'].iloc[idx + 1]), float(df['EMA50'].iloc[idx + 1])
        if ob['Type'] == 'Bullish OB' and c_close > c_ema:
            direction, entry, sl = "BUY 🟢", ob['High'], round(ob['Low'] * 0.999, 2)
            risk_pts = entry - sl
            if risk_pts <= 0: continue
            target = round(entry + risk_pts * rr_target, 2)
        elif ob['Type'] == 'Bearish OB' and c_close < c_ema:
            direction, entry, sl = "SELL 🔴", ob['Low'], round(ob['High'] * 1.001, 2)
            risk_pts = sl - entry
            if risk_pts <= 0: continue
            target = round(entry - risk_pts * rr_target, 2)
        else:
            continue
        result, pnl = "OPEN ⏳", 0.0
        for j in range(idx + 2, len(df)):
            hi, lo = float(df['High'].iloc[j]), float(df['Low'].iloc[j])
            if "BUY" in direction:
                if lo <= sl: result, pnl = "LOSS ❌", -risk_amt; break
                elif hi >= target: result, pnl = "WIN ✅", risk_amt * rr_target; break
            else:
                if hi >= sl: result, pnl = "LOSS ❌", -risk_amt; break
                elif lo <= target: result, pnl = "WIN ✅", risk_amt * rr_target; break
        trades.append({"Time": str(ob['Time'])[:16], "Type": direction, "Entry": entry, "SL": sl, f"T (1:{rr_target})": target, "Result": result, "P&L": round(pnl, 2)})
    return pd.DataFrame(trades)

# --- SIDEBAR CONTROLS ---
st.sidebar.title("⚙️ OrderBlock Controls")
col_tf, col_pd = st.sidebar.columns(2)
with col_tf:
    interval = st.selectbox("Timeframe", ["5m", "15m", "30m", "1h", "1d"], index=1)
with col_pd:
    period_options = ["1d", "5d", "1mo"] if interval in ["5m", "15m", "30m"] else ["1mo", "3mo", "6mo", "1y"]
    period = st.selectbox("Period", period_options, index=1 if len(period_options) > 1 else 0)

chart_height = st.sidebar.slider("📏 Compact Chart Height (px)", 320, 750, 400, 20)
chart_candles = st.sidebar.slider("SMC Chart Zoom (Candles)", 30, 140, 55, 5)
auto_be_global = st.sidebar.toggle("🔄 Auto-Breakeven SL at 1:1 R:R", value=True)
live_sector_refresh = st.sidebar.toggle("🔴 Auto-Update Sectors (60s)", value=True)

st.sidebar.markdown("---")
sniper_mode = st.sidebar.toggle("🎯 Sniper A+ Strategy Mode", value=True)
use_conf_filter = st.sidebar.checkbox("⚡ RSI + Volume Filter", value=False)
capital = st.sidebar.number_input("Trading Capital", min_value=5000, value=100000, step=5000)
risk_pct = st.sidebar.slider("Risk per Trade (%)", 0.5, 5.0, 1.0, 0.5)
max_daily_loss_pct = st.sidebar.slider("Max Daily Loss Gate (%)", 1.0, 10.0, 3.0, 0.5)
rr1 = st.sidebar.number_input("Target 1 (R:R)", min_value=1.0, value=2.0, step=0.5)
rr2 = st.sidebar.number_input("Target 2 (R:R)", min_value=1.5, value=3.0, step=0.5)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 Telegram Alerts")
tg_token = st.sidebar.text_input("Bot Token", value=get_secret("TG_TOKEN"), type="password")
tg_chat_id = st.sidebar.text_input("Chat ID", value=get_secret("TG_CHAT_ID"))
only_ob_fvg = st.sidebar.checkbox("Sirf High-Prob (OB + FVG)", value=True)

if st.sidebar.button("🔔 Test Telegram", use_container_width=True):
    ok, msg = send_telegram_alert(tg_token, tg_chat_id, "✅ *OrderBlock Pro Bot Connected!*")
    st.sidebar.success("Sent!") if ok else st.sidebar.error(msg)

if st.sidebar.button("🔄 Refresh All Data", use_container_width=True):
    st.cache_data.clear()

# --- COMPACT NATIVE TOP HEADER ---
virtual_equity = capital + st.session_state.paper_cash_pnl
st.markdown(f"""
<div style="display:flex; justify-content:space-between; align-items:center; padding-bottom:4px;">
    <div style="display:flex; align-items:center; gap:8px;">
        <span style="font-size:19px; font-weight:800; letter-spacing:-0.4px; background:linear-gradient(90deg,#34d399,#818cf8); -webkit-background-clip:text; -webkit-text-fill-color:transparent;">⚡ OrderBlock Pro</span>
        <span style="background:linear-gradient(90deg,#6366f1,#8b5cf6); color:white; padding:2px 8px; border-radius:999px; font-size:10px; font-weight:700;">● LIVE</span>
    </div>
    <div style="background:rgba(17,24,39,0.8); border:1px solid #1e293b; padding:3px 10px; border-radius:999px; font-size:11.5px;">
        Kunal • <b style="color:#34d399;">₹{virtual_equity:,.0f}</b>
    </div>
</div>
""", unsafe_allow_html=True)

# --- TOP QUICK-PULSE STRIP (NIFTY 50, SENSEX, BTC/USD) ---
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
pulse_html += '</div>'
st.markdown(pulse_html, unsafe_allow_html=True)

# --- COMPACT GLOBAL SYMBOL SELECTOR ---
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

# --- PRE-LOAD ACTIVE SYMBOL DATA ---
df = get_market_data(symbol, period, interval)
plan, fvgs, obs, struct_events, sweeps, orb = None, [], [], [], [], None
mtf = {"1H Trend": "N/A", "1D Trend": "N/A"}
pd_high = pd_low = pd_eq = last_price = 0.0
pd_zone, trend, last_rsi, wait_msg = "N/A", "N/A", 50.0, "Data load ho raha hai..."
ai_score, ai_grade, ai_color, ai_reasons = 0, "WAIT", "#94a3b8", []
bsl_lvl = ssl_lvl = 0.0
bsl_swept = ssl_swept = False
poc_lvl = None
sniper_tgt = None
absorption = None

if df is not None and len(df) > 10:
    fvgs = detect_fvg(df)
    obs = detect_order_blocks(df)
    struct_events = detect_structure(df)
    sweeps = detect_liquidity_sweeps(df)
    orb = detect_nse_orb(df, symbol, interval)
    pd_high, pd_low, pd_eq, pd_zone = get_premium_discount(df)
    plan, last_price, trend, last_rsi, wait_msg = generate_trade_plan(df, obs, capital, risk_pct, rr1, rr2, use_conf_filter)
    mtf = get_mtf_trends(symbol)
    ai_score, ai_grade, ai_color, ai_reasons = compute_ai_setup_rating(plan, mtf, fvgs, struct_events, sweeps, last_rsi, pd_zone)
    bsl_lvl, ssl_lvl, bsl_swept, ssl_swept = compute_liquidity_pools(df)
    _, _, poc_lvl = calculate_volume_profile(df.tail(55))
    sniper_tgt = compute_sniper_targets(df, plan, obs, fvgs, bsl_lvl, ssl_lvl, poc_lvl)
    absorption = detect_cvd_absorption(df)

# --- GLOWING PILL TABS ---
tab_chart, tab_quant, tab_replay, tab_sniper, tab_futures, tab_liq, tab_home, tab_scan, tab_bt, tab_risk, tab_journal, tab_news = st.tabs([
    "📊 SMC Chart",
    "🧠 Quant & AI",
    "⏪ Bar Replay",
    "🎯 Sniper Targets",
    "🔮 Futures",
    "🗺️ Liquidity",
    "🔥 Live Map",
    "🔍 Scanner",
    "⏳ Time Machine",
    "🛡️ Risk",
    "📓 Journal",
    "📰 News"
])

# ==========================================
# TAB 1: COMPACT SMC PRO CHART + PAPER TRADES + AUTO BREAKEVEN
# ==========================================
with tab_chart:
    if df is not None and len(df) > 10:
        st.markdown(f"""
        <div class="ai-box">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div><b>🤖 AI SMC Rating ({symbol}):</b> <span style="color:{ai_color}; font-weight:800;">{ai_grade}</span></div>
                <div style="font-size:16px; font-weight:800; color:{ai_color};">{ai_score}%</div>
            </div>
            <div class="muted" style="margin-top:2px;">{pd_zone} • {' • '.join(ai_reasons)}</div>
        </div>
        """, unsafe_allow_html=True)

        gate_ok, gate_notes = evaluate_risk_gate(plan, capital, max_daily_loss_pct, rr1, curr_sym, sniper_mode=sniper_mode, ai_score=ai_score)
        st.markdown(f"""
        <div class="{'gate-pass' if gate_ok else 'gate-block'}">
            <b>{'🚦 SNIPER GATE: PASS 🟢' if gate_ok else '🚦 SNIPER GATE: BLOCK 🔴'}</b>
            <span class="muted"> • {' | '.join(gate_notes)}</span>
        </div>
        """, unsafe_allow_html=True)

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
            tv_html = f"""
            <!DOCTYPE html><html><head><style>html,body{{margin:0;padding:0;background:#090c12;overflow:hidden;}}</style></head>
            <body><div class="tradingview-widget-container" style="height:{chart_height}px;width:100%;">
            <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" async>
            {{"width":"100%","height":{chart_height},"symbol":"{tv_sym}","interval":"{tv_tf}","timezone":"Asia/Kolkata","theme":"dark","style":"1","locale":"en","backgroundColor":"#090c12","gridColor":"rgba(31,41,55,0.35)","allow_symbol_change":true,"hide_side_toolbar":true,"calendar":false}}
            </script></div></body></html>"""
            components.html(tv_html, height=chart_height)
        else:
            with st.expander("🎛️ Chart Layers (OB, FVG, BOS, Liquidity, VP)", expanded=False):
                r1c1, r1c2, r1c3, r1c4 = st.columns(4)
                show_ob = r1c1.checkbox("OB", value=True)
                show_fvg = r1c2.checkbox("FVG", value=True)
                show_bos = r1c3.checkbox("BOS/CHoCH", value=True)
                show_liq = r1c4.checkbox("💧Liquidity", value=True)
                r2c1, r2c2, r2c3, r2c4 = st.columns(4)
                show_pd = r2c1.checkbox("Prem/Disc", value=True)
                show_vp = r2c2.checkbox("Vol Profile", value=True)
                show_orb = r2c3.checkbox("NSE ORB", value=False)
                show_ema = r2c4.checkbox("50 EMA", value=True)

            time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
            df['Time_Str'] = pd.to_datetime(df['Time']).dt.strftime(time_fmt)
            time_to_str = dict(zip(df['Time'], df['Time_Str']))
            plot_df = df.tail(chart_candles).copy()
            valid_times = set(plot_df['Time_Str'])
            first_t, last_t = plot_df['Time_Str'].iloc[0], plot_df['Time_Str'].iloc[-1]

            fig = go.Figure(data=[go.Candlestick(
                x=plot_df['Time_Str'], open=plot_df['Open'], high=plot_df['High'],
                low=plot_df['Low'], close=plot_df['Close'], name='Price',
                increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
            )])

            if show_ema:
                fig.add_trace(go.Scatter(x=plot_df['Time_Str'], y=plot_df['EMA50'], line=dict(color='orange', width=1.4), name='50 EMA'))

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

            if show_orb and orb:
                orb_x0 = time_to_str.get(orb['Start_Time'], first_t)
                if orb_x0 not in valid_times: orb_x0 = first_t
                fig.add_shape(type="rect", x0=orb_x0, y0=orb['Low'], x1=last_t, y1=orb['High'], fillcolor="rgba(168, 85, 247, 0.08)", line=dict(color="#a855f7", width=1, dash="dash"))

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
        default_p_qty = plan['qty'] if (plan and plan['qty'] > 0) else 25
        p_qty = p1.number_input("Qty", min_value=1, value=int(default_p_qty), step=1, label_visibility="collapsed")
        if p2.button(f"🟢 BUY / LONG @ {curr_sym}{last_price:,.1f}", type="primary", use_container_width=True):
            sl_val = plan['sl'] if plan else round(last_price * 0.992, 2)
            st.session_state.paper_positions.append({"id": f"{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Long", "Entry": round(last_price, 2), "SL": sl_val, "Orig_SL": sl_val, "BE": False, "Qty": int(p_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"BUY Placed: {symbol} x {p_qty}")
            st.rerun()
        if p3.button(f"🔴 SELL / SHORT @ {curr_sym}{last_price:,.1f}", use_container_width=True):
            sl_val = plan['sl'] if plan else round(last_price * 1.008, 2)
            st.session_state.paper_positions.append({"id": f"{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Short", "Entry": round(last_price, 2), "SL": sl_val, "Orig_SL": sl_val, "BE": False, "Qty": int(p_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"SELL Placed: {symbol} x {p_qty}")
            st.rerun()

        if st.session_state.paper_positions:
            st.markdown("##### 🎮 Open Paper Positions (Auto-Breakeven Active)")
            for idx_p, pos in enumerate(list(st.session_state.paper_positions)):
                if pos["Symbol"] == symbol:
                    curr_p = last_price
                else:
                    pos_df = get_market_data(pos["Symbol"], "1d", "15m")
                    curr_p = float(pos_df['Close'].iloc[-1]) if (pos_df is not None and not pos_df.empty) else pos["Entry"]
                run_pnl = (curr_p - pos["Entry"]) * pos["Qty"] if pos["Direction"] == "Long" else (pos["Entry"] - curr_p) * pos["Qty"]

                # Auto-Breakeven check at 1:1 R:R
                orig_sl = pos.get("Orig_SL", pos["Entry"] * (0.992 if pos["Direction"] == "Long" else 1.008))
                r_dist = max(abs(pos["Entry"] - orig_sl), pos["Entry"] * 0.002)
                if auto_be_global and not pos.get("BE", False):
                    if (pos["Direction"] == "Long" and curr_p >= pos["Entry"] + r_dist) or (pos["Direction"] == "Short" and curr_p <= pos["Entry"] - r_dist):
                        st.session_state.paper_positions[idx_p]["SL"] = pos["Entry"]
                        st.session_state.paper_positions[idx_p]["BE"] = True

                be_tag = ' <span class="badge-bull">🔒 BE LOCKED</span>' if st.session_state.paper_positions[idx_p].get("BE") else ""
                pcs = get_currency(pos["Symbol"])
                pc1, pc2 = st.columns([4, 1])
                with pc1:
                    cls = "green-txt" if run_pnl >= 0 else "red-txt"
                    b = '<span class="badge-bull">Long</span>' if pos["Direction"] == "Long" else '<span class="badge-bear">Short</span>'
                    st.markdown(f'<div class="journal-row"><div><b>{pos["Symbol"]}</b> {b}{be_tag} <span class="muted">• {pos["Qty"]} @ {pcs}{pos["Entry"]}</span></div><div class="{cls}">{pcs}{run_pnl:+,.1f}</div></div>', unsafe_allow_html=True)
                with pc2:
                    if st.button("❌ Close", key=f"close_{pos['id']}_{idx_p}", use_container_width=True):
                        st.session_state.journal.append({"Date": datetime.now().strftime("%d %b %H:%M"), "Symbol": pos["Symbol"], "Direction": pos["Direction"], "Qty": pos["Qty"], "Entry": pos["Entry"], "Exit": round(curr_p, 2), "Fees": 0.0, "P&L": round(run_pnl, 2)})
                        st.session_state.paper_cash_pnl += round(run_pnl, 2)
                        st.session_state.paper_positions.pop(idx_p)
                        st.toast("Closed & Saved to Journal!")
                        st.rerun()
    else:
        st.warning("Is symbol ka data abhi load nahi hua. Koi aur symbol ya timeframe try karein.")

# ==========================================
# TAB 2: 🧠 QUANT RADAR & AI (MACRO + EXPIRY SHIELD + CVD ABSORPTION + HINGLISH EXPLAINER)
# ==========================================
with tab_quant:
    # 1. Global Macro & Correlation Radar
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
    m_html += '</div>'
    st.markdown(m_html, unsafe_allow_html=True)

    # 2. High-Impact Event & Expiry Shield
    is_warn, sh_title, sh_sub = get_event_expiry_shield()
    st.markdown(f"""
    <div class="{'shield-warn' if is_warn else 'shield-safe'}">
        <div style="font-weight:800; font-size:13px; color:{'#fbbf24' if is_warn else '#34d399'};">{sh_title}</div>
        <div class="muted" style="margin-top:2px;">{sh_sub}</div>
    </div>
    """, unsafe_allow_html=True)

    # 3. Delta Divergence & Absorption Radar Chart (Price + CVD Subplot)
    if df is not None and len(df) > 20:
        q_df = df.tail(45).copy()
        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        q_df['Time_Str'] = pd.to_datetime(q_df['Time']).dt.strftime(time_fmt)
        t_map = dict(zip(q_df['Time'], q_df['Time_Str']))

        q_fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_heights=[0.7, 0.3])
        q_fig.add_trace(go.Candlestick(
            x=q_df['Time_Str'], open=q_df['Open'], high=q_df['High'],
            low=q_df['Low'], close=q_df['Close'], name='Price',
            increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
        ), row=1, col=1)

        cvd_clr = '#34d399' if float(q_df['CVD'].iloc[-1]) >= float(q_df['CVD'].iloc[0]) else '#f87171'
        q_fig.add_trace(go.Scatter(
            x=q_df['Time_Str'], y=q_df['CVD'], mode='lines', name='CVD',
            line=dict(color=cvd_clr, width=2), fill='tozeroy',
            fill_color='rgba(52,211,153,0.12)' if cvd_clr == '#34d399' else 'rgba(248,113,113,0.12)'
        ), row=2, col=1)

        if absorption and absorption['Time'] in t_map:
            ax_t = t_map[absorption['Time']]
            q_fig.add_annotation(
                x=ax_t, y=absorption['Price'], text=f"⚡ {absorption['Type']}",
                showarrow=True, arrowhead=2, arrowcolor='#34d399' if absorption['Dir'] == 'bull' else '#f87171',
                bgcolor='#0f172a', bordercolor='#34d399' if absorption['Dir'] == 'bull' else '#f87171',
                font=dict(color='#34d399' if absorption['Dir'] == 'bull' else '#f87171', size=10),
                row=1, col=1
            )

        q_fig.update_layout(
            template="plotly_dark", height=min(chart_height, 370),
            paper_bgcolor="#090c12", plot_bgcolor="#0e131d",
            xaxis_rangeslider_visible=False, showlegend=False,
            margin=dict(l=4, r=4, t=12, b=10)
        )
        q_fig.update_xaxes(type="category", nticks=5, showgrid=False)
        q_fig.update_yaxes(side="right", gridcolor="#1f2937")
        st.plotly_chart(q_fig, use_container_width=True, config={"displayModeBar": False})

        # 4. 1-Click AI Setup Explainer (Hinglish)
        ai_lines = build_hinglish_ai_explainer(symbol, plan, mtf, pd_zone, sweeps, absorption, macro_data, ai_score, ai_grade)
        st.markdown(f"""
        <div class="ai-box">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                <span style="font-weight:800; font-size:13.5px;">🧠 AI SETUP EXPLAINER (Hinglish)</span>
                <span style="color:{ai_color}; font-weight:800; font-size:12.5px;">Score: {ai_score}% ({ai_grade})</span>
            </div>
            <div style="font-size:12.5px; line-height:1.6;">{'<br>'.join(ai_lines)}</div>
        </div>
        """, unsafe_allow_html=True)

        if st.button("📲 Share AI Explainer to Telegram", use_container_width=True):
            clean_txt = "\n".join([ln.replace("**", "*") for ln in ai_lines])
            ok, res = send_telegram_alert(tg_token, tg_chat_id, f"🧠 *OrderBlock Pro AI Report — {symbol}*\n{clean_txt}")
            st.toast("Sent!" if ok else res)
    else:
        st.info("Valid symbol select karein.")

# ==========================================
# TAB 3: ⏪ BAR REPLAY + AUTO TRAILING SL / BREAKEVEN ENGINE
# ==========================================
with tab_replay:
    if df is not None and len(df) > 35:
        total_bars = len(df)
        if st.session_state.replay_symbol != symbol:
            st.session_state.replay_symbol = symbol
            st.session_state.replay_idx = max(25, total_bars - 35)
            st.session_state.replay_trade = None

        st.session_state.replay_idx = min(max(25, st.session_state.replay_idx), total_bars - 1)
        r_idx = st.session_state.replay_idx
        rep_df = df.iloc[:r_idx + 1].copy()
        cur_bar = rep_df.iloc[-1]
        cur_close = round(float(cur_bar['Close']), 2)
        cur_high, cur_low = float(cur_bar['High']), float(cur_bar['Low'])

        # Auto-Trailing SL & Breakeven Engine update on active replay trade
        rt = st.session_state.replay_trade
        if rt is not None:
            r_dist = max(abs(rt["Entry"] - rt["Orig_SL"]), rt["Entry"] * 0.002)
            if rt["Dir"] == "Long":
                if auto_be_global and not rt["BE"] and cur_high >= rt["Entry"] + r_dist:
                    rt["SL"] = rt["Entry"]
                    rt["BE"] = True
                    st.toast("🔒 1:1 R:R Hit! Auto Trailing SL moved to Breakeven!")
                if cur_low <= rt["SL"]:
                    pnl = round((rt["SL"] - rt["Entry"]) * rt["Qty"], 2)
                    st.session_state.replay_log.append(f"{symbol} LONG closed @ {rt['SL']} ({'BREAKEVEN 🔒' if rt['BE'] else 'SL ❌'}): {curr_sym}{pnl:+,.1f}")
                    st.session_state.replay_trade = None
                    rt = None
                elif cur_high >= rt["Target"]:
                    pnl = round((rt["Target"] - rt["Entry"]) * rt["Qty"], 2)
                    st.session_state.replay_log.append(f"{symbol} LONG TARGET HIT 🎯 @ {rt['Target']}: {curr_sym}{pnl:+,.1f}")
                    st.session_state.replay_trade = None
                    rt = None
            else:
                if auto_be_global and not rt["BE"] and cur_low <= rt["Entry"] - r_dist:
                    rt["SL"] = rt["Entry"]
                    rt["BE"] = True
                    st.toast("🔒 1:1 R:R Hit! Auto Trailing SL moved to Breakeven!")
                if cur_high >= rt["SL"]:
                    pnl = round((rt["Entry"] - rt["SL"]) * rt["Qty"], 2)
                    st.session_state.replay_log.append(f"{symbol} SHORT closed @ {rt['SL']} ({'BREAKEVEN 🔒' if rt['BE'] else 'SL ❌'}): {curr_sym}{pnl:+,.1f}")
                    st.session_state.replay_trade = None
                    rt = None
                elif cur_low <= rt["Target"]:
                    pnl = round((rt["Entry"] - rt["Target"]) * rt["Qty"], 2)
                    st.session_state.replay_log.append(f"{symbol} SHORT TARGET HIT 🎯 @ {rt['Target']}: {curr_sym}{pnl:+,.1f}")
                    st.session_state.replay_trade = None
                    rt = None

        # Header Status Card
        if rt is not None:
            live_rpnl = round((cur_close - rt["Entry"]) * rt["Qty"] if rt["Dir"] == "Long" else (rt["Entry"] - cur_close) * rt["Qty"], 2)
            st.markdown(f"""
            <div class="{'ob-card-bull' if live_rpnl >= 0 else 'ob-card-bear'}">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <b>⏪ REPLAY {rt['Dir'].upper()} • Bar {r_idx + 1}/{total_bars}</b>
                    <span class="{'green-txt' if live_rpnl>=0 else 'red-txt'}">{curr_sym}{live_rpnl:+,.1f} {'🔒 RISK-FREE' if rt['BE'] else ''}</span>
                </div>
                <div class="muted" style="margin-top:3px;">
                    Entry: <b>{curr_sym}{rt['Entry']}</b> | Active SL: <b>{curr_sym}{rt['SL']}</b> | Target: <b>{curr_sym}{rt['Target']}</b>
                </div>
            </div>""", unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div class="ai-box">
                <div style="display:flex; justify-content:space-between;">
                    <b>⏪ BAR REPLAY PRACTICE ({symbol})</b>
                    <span class="muted">Bar {r_idx + 1} / {total_bars}</span>
                </div>
                <div class="muted">Current Candle Close: <b style="color:#f8fafc;">{curr_sym}{cur_close:,.2f}</b> • Auto-Breakeven: <b>{'ON 🟢' if auto_be_global else 'OFF'}</b></div>
            </div>""", unsafe_allow_html=True)

        # Replay Chart
        vis_rep = rep_df.tail(45).copy()
        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        vis_rep['Time_Str'] = pd.to_datetime(vis_rep['Time']).dt.strftime(time_fmt)
        rep_obs = detect_order_blocks(rep_df, max_obs=2)

        r_fig = go.Figure(data=[go.Candlestick(
            x=vis_rep['Time_Str'], open=vis_rep['Open'], high=vis_rep['High'],
            low=vis_rep['Low'], close=vis_rep['Close'],
            increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
        )])
        v_first, v_last = vis_rep['Time_Str'].iloc[0], vis_rep['Time_Str'].iloc[-1]
        for ob in rep_obs:
            r_fig.add_shape(type="rect", x0=v_first, x1=v_last, y0=ob['Low'], y1=ob['High'],
                            fillcolor="rgba(0,150,255,0.16)" if "Bullish" in ob['Type'] else "rgba(255,120,0,0.16)", line_width=0)
        if rt is not None:
            r_fig.add_hline(y=rt["Target"], line_color="#34d399", line_width=1.6, annotation_text=f"🎯 TARGET {rt['Target']}", annotation_position="top right", annotation_font_size=9)
            r_fig.add_hline(y=rt["Entry"], line_dash="dash", line_color="#60a5fa", annotation_text=f"ENTRY {rt['Entry']}", annotation_position="top left", annotation_font_size=9)
            r_fig.add_hline(y=rt["SL"], line_dash="dot", line_color="#34d399" if rt["BE"] else "#f87171",
                            annotation_text=f"{'🔒 BREAKEVEN SL' if rt['BE'] else 'SL'} {rt['SL']}", annotation_position="bottom right", annotation_font_size=9)
        r_fig.update_layout(
            template="plotly_dark", height=min(chart_height, 340), paper_bgcolor="#090c12", plot_bgcolor="#0e131d",
            xaxis_type="category", xaxis=dict(nticks=5, showgrid=False), yaxis=dict(side="right", gridcolor="#1f2937"),
            xaxis_rangeslider_visible=False, margin=dict(l=4, r=4, t=10, b=8), showlegend=False
        )
        st.plotly_chart(r_fig, use_container_width=True, config={"displayModeBar": False})

        # Replay Controls Bar
        rc1, rc2, rc3, rc4 = st.columns(4)
        if rc1.button("⏮️ Rewind", use_container_width=True):
            st.session_state.replay_idx = max(25, total_bars - 40)
            st.session_state.replay_trade = None
            st.rerun()
        if rc2.button("⏭️ +1 Bar", type="primary", use_container_width=True):
            if st.session_state.replay_idx < total_bars - 1:
                st.session_state.replay_idx += 1
                st.rerun()
        if rc3.button("⏩ +5 Bars", use_container_width=True):
            st.session_state.replay_idx = min(total_bars - 1, st.session_state.replay_idx + 5)
            st.rerun()
        if rc4.button("🔄 Reset", use_container_width=True):
            st.session_state.replay_trade = None
            st.session_state.replay_log = []
            st.rerun()

        # Practice BUY / SELL Buttons
        rp1, rp2 = st.columns(2)
        atr_est = max(float((rep_df['High'] - rep_df['Low']).tail(10).mean()), cur_close * 0.003)
        if rp1.button("🟢 PRACTICE BUY / LONG", type="primary", use_container_width=True, key="rep_buy"):
            sl_p = round(cur_close - atr_est * 1.2, 2)
            tg_p = round(cur_close + atr_est * 1.2 * rr1, 2)
            st.session_state.replay_trade = {"Dir": "Long", "Entry": cur_close, "SL": sl_p, "Orig_SL": sl_p, "Target": tg_p, "Qty": 50, "BE": False}
            st.rerun()
        if rp2.button("🔴 PRACTICE SELL / SHORT", use_container_width=True, key="rep_sell"):
            sl_p = round(cur_close + atr_est * 1.2, 2)
            tg_p = round(cur_close - atr_est * 1.2 * rr1, 2)
            st.session_state.replay_trade = {"Dir": "Short", "Entry": cur_close, "SL": sl_p, "Orig_SL": sl_p, "Target": tg_p, "Qty": 50, "BE": False}
            st.rerun()

        if st.session_state.replay_log:
            with st.expander("📋 Replay Trade History", expanded=True):
                for lg in reversed(st.session_state.replay_log[-5:]):
                    st.caption(lg)
    else:
        st.info("Bar Replay ke liye kam se kam 35 candles chahiye. Sidebar se Period '5d' ya '1mo' select karein.")

# ==========================================
# TAB 4: 🎯 SNIPER TARGETS (EXACT PINPOINT TARGET ENGINE)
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
                Confluence: <b style="color:#34d399;">{sniper_tgt['conf_pct']}%</b> ({sniper_tgt['near_cnt']}/5 Overlap) • Distance: <b>{sniper_tgt['dist_pts']} pts</b> • R:R <b>1:{sniper_tgt['rr']}</b>
            </div>
            <div style="display:flex; gap:14px; margin-top:7px; font-size:12px; flex-wrap:wrap;">
                <div><b>T1 (Pinpoint):</b> <span class="green-txt">{curr_sym}{sniper_tgt['t1']:,.2f}</span></div>
                <div><b>T2 (Ext):</b> <span style="color:#60a5fa; font-weight:700;">{curr_sym}{sniper_tgt['t2']:,.2f}</span></div>
                <div><b>T3 (BSL/SSL):</b> <span class="amber-txt">{curr_sym}{sniper_tgt['t3']:,.2f}</span></div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        t_df = df.tail(45).copy()
        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        t_df['Time_Str'] = pd.to_datetime(t_df['Time']).dt.strftime(time_fmt)
        tf_first, tf_last = t_df['Time_Str'].iloc[0], t_df['Time_Str'].iloc[-1]

        t_fig = go.Figure(data=[go.Candlestick(x=t_df['Time_Str'], open=t_df['Open'], high=t_df['High'], low=t_df['Low'], close=t_df['Close'], increasing_line_color='#26a69a', decreasing_line_color='#ef5350')])
        band = max(abs(sniper_tgt['pinpoint'] - sniper_tgt['entry']) * 0.08, last_price * 0.0015)
        t_fig.add_shape(type="rect", x0=tf_first, x1=tf_last, y0=sniper_tgt['pinpoint'] - band, y1=sniper_tgt['pinpoint'] + band, fillcolor="rgba(250, 204, 21, 0.2)", line=dict(color="#eab308", width=1.2))
        t_fig.add_hline(y=sniper_tgt['pinpoint'], line_color="#34d399", line_width=1.8, annotation_text=f"🎯 TARGET: {sniper_tgt['pinpoint']}", annotation_position="top right", annotation_font_size=10)
        t_fig.add_hline(y=sniper_tgt['entry'], line_dash="dash", line_color="#60a5fa", annotation_text=f"ENTRY: {sniper_tgt['entry']}", annotation_position="top left", annotation_font_size=9)
        t_fig.add_hline(y=sniper_tgt['sl'], line_dash="dot", line_color="#f87171", annotation_text=f"SL: {sniper_tgt['sl']}", annotation_position="bottom right", annotation_font_size=9)
        t_fig.update_layout(template="plotly_dark", height=min(chart_height, 340), paper_bgcolor="#090c12", plot_bgcolor="#0e131d", xaxis_type="category", xaxis=dict(nticks=5, showgrid=False), yaxis=dict(side="right", gridcolor="#1f2937"), xaxis_rangeslider_visible=False, margin=dict(l=4, r=4, t=12, b=10), showlegend=False)
        st.plotly_chart(t_fig, use_container_width=True, config={"displayModeBar": False})

        cvd_now = float(df['Vol_Delta'].tail(15).sum())
        is_b = sniper_tgt["is_bull"]
        p_htf = ("BULLISH" in mtf.get("1H Trend", "") and "BULLISH" in mtf.get("1D Trend", "")) if is_b else ("BEARISH" in mtf.get("1H Trend", "") and "BEARISH" in mtf.get("1D Trend", ""))
        p_swp = (ssl_swept or any(s['Dir'] == "up" for s in sweeps[-2:])) if is_b else (bsl_swept or any(s['Dir'] == "down" for s in sweeps[-2:]))
        p_zon = ("DISCOUNT" in pd_zone) if is_b else ("PREMIUM" in pd_zone)
        p_ob = bool(obs)
        p_cvd = (cvd_now > 0) if is_b else (cvd_now < 0)

        pills = [("HTF", p_htf), ("SWEEP", p_swp), ("ZONE", p_zon), ("OB", p_ob), ("CVD", p_cvd)]
        st.markdown('<div class="pill-wrap">' + "".join([f'<span class="{"chk-pill-ok" if ok else "chk-pill-no"}">{"✓" if ok else "○"} {lbl}</span>' for lbl, ok in pills]) + '</div>', unsafe_allow_html=True)

        with st.expander("📐 Target Confluence Matrix (5 Institutional Levels)", expanded=True):
            m_html = "".join([f'<div class="matrix-row"><span class="muted">✓ {name}</span><b>{curr_sym}{val:,.2f}</b></div>' for name, val in sniper_tgt["matrix"]])
            st.markdown(f'<div class="ob-card-neutral">{m_html}</div>', unsafe_allow_html=True)

        st1, st2 = st.columns(2)
        s_qty = plan['qty'] if (plan and plan['qty'] > 0) else 25
        if st1.button(f"🟢 EXECUTE SNIPER ({st_dir})", type="primary", use_container_width=True, key="exec_sniper_tgt"):
            st.session_state.paper_positions.append({"id": f"TGT_{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Long" if is_b else "Short", "Entry": round(last_price, 2), "SL": sniper_tgt['sl'], "Orig_SL": sniper_tgt['sl'], "BE": False, "Qty": int(s_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"Sniper Order Placed: {symbol}")
            st.rerun()
        if st2.button("🔔 SEND TARGET ALERT (TELEGRAM)", use_container_width=True, key="tg_sniper_tgt"):
            msg = f"🎯 *EXACT SNIPER TARGET — {symbol}*\nDirection: {st_dir}\nEntry: {curr_sym}{sniper_tgt['entry']} | SL: {curr_sym}{sniper_tgt['sl']}\n🎯 Pinpoint T1: {curr_sym}{sniper_tgt['t1']} ({sniper_tgt['conf_pct']}%)\nT2: {curr_sym}{sniper_tgt['t2']} | T3: {curr_sym}{sniper_tgt['t3']}"
            ok, res = send_telegram_alert(tg_token, tg_chat_id, msg)
            st.toast("Target Alert Sent!" if ok else res)

# ==========================================
# TAB 5: 🔮 FUTURES & ORDER FLOW (60-CANDLE PROJECTION + CVD)
# ==========================================
with tab_futures:
    if df is not None and len(df) > 25:
        hist_n, fut_n = 36, 60
        hist_df = df.tail(hist_n).copy().reset_index(drop=True)
        cur_p = float(hist_df['Close'].iloc[-1])

        is_long_f = True if (not plan or "BUY" in plan['direction']) else False
        f_sl = float(plan['sl']) if plan else round(cur_p * (0.99 if is_long_f else 1.01), 2)
        f_target = float(sniper_tgt['pinpoint']) if sniper_tgt else round(cur_p * (1.02 if is_long_f else 0.98), 2)
        f_qty = plan['qty'] if (plan and plan['qty'] > 0) else 50

        sim60 = run_time_machine(df, cur_p, f_sl, f_target, is_long=is_long_f, n_sims=5000, horizon_bars=fut_n)
        if sim60:
            x_hist = list(range(hist_n))
            x_fut = list(range(hist_n - 1, hist_n - 1 + fut_n + 1))
            p85, p50, p15 = np.insert(sim60["p85"], 0, cur_p), np.insert(sim60["p50"], 0, cur_p), np.insert(sim60["p15"], 0, cur_p)

            proj_fig = go.Figure()
            proj_fig.add_trace(go.Candlestick(x=x_hist, open=hist_df['Open'], high=hist_df['High'], low=hist_df['Low'], close=hist_df['Close'], increasing_line_color='#26a69a', decreasing_line_color='#ef5350'))
            proj_fig.add_trace(go.Scatter(x=x_fut, y=p85, mode='lines', line=dict(color='#34d399', dash='dash', width=1.6)))
            proj_fig.add_trace(go.Scatter(x=x_fut, y=p15, mode='lines', line=dict(color='#60a5fa', dash='dash', width=1.3), fill='tonexty', fillcolor='rgba(16, 185, 129, 0.12)'))
            proj_fig.add_trace(go.Scatter(x=x_fut, y=p50, mode='lines', line=dict(color='#818cf8', width=2)))
            proj_fig.add_vline(x=hist_n - 1, line_dash="dot", line_color="#94a3b8")
            proj_fig.add_hline(y=f_target, line_dash="dot", line_color="#34d399", annotation_text=f"TARGET {f_target} ({sim60['target_pct']}%)", annotation_position="top right", annotation_font_size=9)
            proj_fig.add_hline(y=f_sl, line_dash="dot", line_color="#f87171", annotation_text=f"SL {f_sl} ({sim60['stop_pct']}%)", annotation_position="bottom right", annotation_font_size=9)
            proj_fig.update_layout(template="plotly_dark", height=min(chart_height, 360), paper_bgcolor="#090c12", plot_bgcolor="#0e131d", margin=dict(l=4, r=4, t=12, b=10), xaxis_rangeslider_visible=False, xaxis=dict(showgrid=False, showticklabels=False), yaxis=dict(side="right", gridcolor="#1f2937"), showlegend=False)
            st.plotly_chart(proj_fig, use_container_width=True, config={"displayModeBar": False})

            pb1, pb2, pb3 = st.columns(3)
            pb1.markdown(f'<div class="ob-card-bull"><div class="muted">TARGET PATH</div><div class="green-txt">{sim60["target_pct"]}% 🎯</div></div>', unsafe_allow_html=True)
            pb2.markdown(f'<div class="ob-card-neutral"><div class="muted">SIDEWAYS</div><div class="amber-txt">{sim60["open_pct"]}% ⏳</div></div>', unsafe_allow_html=True)
            pb3.markdown(f'<div class="ob-card-bear"><div class="muted">SL RISK</div><div class="red-txt">{sim60["stop_pct"]}% 🛑</div></div>', unsafe_allow_html=True)

        cvd_recent = float(df['Vol_Delta'].tail(15).sum())
        ema_spread = round(cur_p - float(df['EMA20'].iloc[-1]), 2)
        f1, f2, f3 = st.columns(3)
        f1.markdown(f'<div class="metric-card"><div class="muted">CVD (15 Bars)</div><div class="{"green-txt" if cvd_recent>=0 else "red-txt"}">{fmt_compact(cvd_recent)}</div></div>', unsafe_allow_html=True)
        f2.markdown(f'<div class="metric-card"><div class="muted">EMA20 Basis</div><div class="{"green-txt" if ema_spread>=0 else "red-txt"}">{ema_spread:+.2f} pts</div></div>', unsafe_allow_html=True)
        f3.markdown(f'<div class="metric-card"><div class="muted">Confluence</div><div style="color:{ai_color};font-weight:800;">{ai_score}%</div></div>', unsafe_allow_html=True)

        ex1, ex2 = st.columns(2)
        if ex1.button("🟢 BUY / LONG FUTURES", type="primary", use_container_width=True, key="fut_buy"):
            st.session_state.paper_positions.append({"id": f"FUT_{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Long", "Entry": round(cur_p, 2), "SL": f_sl, "Orig_SL": f_sl, "BE": False, "Qty": int(f_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"Futures LONG Placed: {symbol}")
            st.rerun()
        if ex2.button("🔴 SHORT FUTURES", use_container_width=True, key="fut_sell"):
            st.session_state.paper_positions.append({"id": f"FUT_{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Short", "Entry": round(cur_p, 2), "SL": f_sl, "Orig_SL": f_sl, "BE": False, "Qty": int(f_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"Futures SHORT Placed: {symbol}")
            st.rerun()

# ==========================================
# TAB 6: 🗺️ LIQUIDITY MAP (STOP-HUNT POOLS)
# ==========================================
with tab_liq:
    if df is not None and len(df) > 20:
        liq_df = df.tail(50).copy()
        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        liq_df['Time_Str'] = pd.to_datetime(liq_df['Time']).dt.strftime(time_fmt)
        l_first, l_last = liq_df['Time_Str'].iloc[0], liq_df['Time_Str'].iloc[-1]
        price_span = max(bsl_lvl - ssl_lvl, float(liq_df['Close'].iloc[-1]) * 0.005)
        band_h = price_span * 0.055

        liq_fig = go.Figure(data=[go.Candlestick(x=liq_df['Time_Str'], open=liq_df['Open'], high=liq_df['High'], low=liq_df['Low'], close=liq_df['Close'], increasing_line_color='#26a69a', decreasing_line_color='#ef5350')])
        liq_fig.add_shape(type="rect", x0=l_first, x1=l_last, y0=bsl_lvl - band_h * 0.5, y1=bsl_lvl + band_h, fillcolor="rgba(239, 68, 68, 0.28)", line=dict(color="rgba(249, 115, 22, 0.85)", width=1.1))
        liq_fig.add_hline(y=bsl_lvl, line_dash="dot", line_color="#fb923c", annotation_text=f"🔴 BSL: {bsl_lvl}", annotation_position="top right", annotation_font_size=9)
        liq_fig.add_shape(type="rect", x0=l_first, x1=l_last, y0=ssl_lvl - band_h, y1=ssl_lvl + band_h * 0.5, fillcolor="rgba(16, 185, 129, 0.26)", line=dict(color="rgba(45, 212, 191, 0.85)", width=1.1))
        liq_fig.add_hline(y=ssl_lvl, line_dash="dot", line_color="#2dd4bf", annotation_text=f"🟢 SSL: {ssl_lvl}", annotation_position="bottom right", annotation_font_size=9)
        if poc_lvl:
            liq_fig.add_hline(y=poc_lvl, line_dash="dash", line_color="#eab308", annotation_text=f"POC: {poc_lvl}", annotation_position="bottom left", annotation_font_size=9)
        liq_fig.update_layout(template="plotly_dark", height=min(chart_height, 360), paper_bgcolor="#090c12", plot_bgcolor="#0e131d", xaxis_type="category", xaxis=dict(nticks=5, showgrid=False), yaxis=dict(side="right", gridcolor="#1f2937"), xaxis_rangeslider_visible=False, margin=dict(l=4, r=4, t=12, b=10), showlegend=False)
        st.plotly_chart(liq_fig, use_container_width=True, config={"displayModeBar": False})

        cvd_val = float(df['Vol_Delta'].tail(15).sum())
        lm1, lm2, lm3 = st.columns(3)
        lm1.markdown(f'<div class="metric-card"><div class="muted">BSL Pool</div><div><b>{curr_sym}{bsl_lvl:,.1f}</b> <span class="{"green-txt" if bsl_swept else "amber-txt"}">({"SWEPT" if bsl_swept else "OPEN"})</span></div></div>', unsafe_allow_html=True)
        lm2.markdown(f'<div class="metric-card"><div class="muted">SSL Pool</div><div><b>{curr_sym}{ssl_lvl:,.1f}</b> <span class="{"green-txt" if ssl_swept else "amber-txt"}">({"SWEPT" if ssl_swept else "OPEN"})</span></div></div>', unsafe_allow_html=True)
        lm3.markdown(f'<div class="metric-card"><div class="muted">CVD Flow</div><div class="{"green-txt" if cvd_val>=0 else "red-txt"}">{fmt_compact(cvd_val)}</div></div>', unsafe_allow_html=True)

        sn1, sn2 = st.columns(2)
        is_bull_l = True if (plan and "BUY" in plan['direction']) or (not plan and "BULLISH" in trend) else False
        s_qty = plan['qty'] if (plan and plan['qty'] > 0) else 25
        if sn1.button("🟢 EXECUTE SNIPER ENTRY", type="primary", use_container_width=True, key="sniper_exec_l"):
            sl_v = ssl_lvl if is_bull_l else bsl_lvl
            st.session_state.paper_positions.append({"id": f"LIQ_{symbol}_{datetime.now().strftime('%H%M%S')}", "Symbol": symbol, "Direction": "Long" if is_bull_l else "Short", "Entry": round(last_price, 2), "SL": sl_v, "Orig_SL": sl_v, "BE": False, "Qty": int(s_qty), "Time": datetime.now().strftime("%d %b %H:%M")})
            st.toast(f"Liquidity Entry Placed: {symbol}")
            st.rerun()
        if sn2.button("🔄 RE-EVALUATE POOLS", use_container_width=True, key="sniper_reeval_l"):
            st.cache_data.clear()
            st.rerun()

# ==========================================
# TAB 7: 🔥 LIVE MARKET HEATMAP + SECTOR FLOW
# ==========================================
with tab_home:
    hm_mode = st.radio("Heatmap Mode", ["🇮🇳 India (Sensex)", "🪙 Crypto 24/7"], horizontal=True, label_visibility="collapsed")
    if hm_mode == "🇮🇳 India (Sensex)":
        hm_widget_html = """<!DOCTYPE html><html><head><style>html,body{margin:0;padding:0;background:#090c12;overflow:hidden;}</style></head><body>
        <div class="tradingview-widget-container" style="height:380px;width:100%;"><script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-stock-heatmap.js" async>
        {"exchanges":[],"dataSource":"SENSEX","grouping":"sector","blockSize":"market_cap_basic","blockColor":"change","locale":"en","colorTheme":"dark","hasTopBar":false,"isZoomEnabled":true,"hasSymbolTooltip":true,"width":"100%","height":380}
        </script></div></body></html>"""
    else:
        hm_widget_html = """<!DOCTYPE html><html><head><style>html,body{margin:0;padding:0;background:#090c12;overflow:hidden;}</style></head><body>
        <div class="tradingview-widget-container" style="height:380px;width:100%;"><script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-crypto-coins-heatmap.js" async>
        {"dataSource":"Crypto","blockSize":"market_cap_calc","blockColor":"24h_close_change|5","locale":"en","colorTheme":"dark","hasTopBar":false,"isZoomEnabled":true,"hasSymbolTooltip":true,"width":"100%","height":380}
        </script></div></body></html>"""
    components.html(hm_widget_html, height=385)

    def render_sector_board():
        flow_series, sector_summary = get_sector_flow_data()
        if flow_series:
            c_str, c_weak = st.columns(2)
            with c_str:
                st.markdown("##### 📈 STRONGEST")
                for sec in sector_summary[:3]:
                    st.markdown(f'<div class="ob-card-bull"><div style="display:flex;justify-content:space-between;"><b>{sec["Sector"].replace("NIFTY ","")}</b><span class="green-txt">{sec["Change (%)"]:+.2f}%</span></div></div>', unsafe_allow_html=True)
            with c_weak:
                st.markdown("##### 📉 WEAKEST")
                for sec in reversed(sector_summary[-3:]):
                    st.markdown(f'<div class="ob-card-bear"><div style="display:flex;justify-content:space-between;"><b>{sec["Sector"].replace("NIFTY ","")}</b><span class="red-txt">{sec["Change (%)"]:+.2f}%</span></div></div>', unsafe_allow_html=True)

    if live_sector_refresh and hasattr(st, "fragment"):
        @st.fragment(run_every=60)
        def live_sector_fragment():
            render_sector_board()
        live_sector_fragment()
    else:
        render_sector_board()

# ==========================================
# TAB 8: 🔍 MULTI-MARKET SCANNER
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

# ==========================================
# TAB 9: ⏳ TIME MACHINE + BACKTEST
# ==========================================
with tab_bt:
    if df is not None and len(df) > 20:
        cur_p = float(df['Close'].iloc[-1])
        def_dir = "Long" if (not plan or "BUY" in plan['direction']) else "Short"
        def_entry = float(plan['entry']) if plan else round(cur_p, 2)
        def_sl = float(plan['sl']) if plan else round(cur_p * 0.99, 2)
        def_t1 = float(sniper_tgt['pinpoint']) if sniper_tgt else round(cur_p * 1.02, 2)

        tm1, tm2, tm3, tm4 = st.columns(4)
        tm_dir = tm1.selectbox("Dir", ["Long", "Short"], index=0 if def_dir == "Long" else 1)
        tm_entry = tm2.number_input("Entry", value=def_entry, step=1.0, key="tm_e")
        tm_sl = tm3.number_input("SL", value=def_sl, step=1.0, key="tm_s")
        tm_target = tm4.number_input("Target", value=def_t1, step=1.0, key="tm_t")

        if st.button("🚀 Run 10,000x Odds Simulation", type="primary", use_container_width=True):
            sim = run_time_machine(df, tm_entry, tm_sl, tm_target, is_long=(tm_dir == "Long"), n_sims=10000, horizon_bars=30)
            if sim:
                s1, s2, s3 = st.columns(3)
                s1.metric("🎯 Target", f"{sim['target_pct']}%")
                s2.metric("🛑 SL Hit", f"{sim['stop_pct']}%")
                s3.metric("Verdict", sim["verdict"])
                sim_fig = go.Figure()
                x_ax = list(range(1, 31))
                for path in sim["sample_paths"]:
                    sim_fig.add_trace(go.Scatter(x=x_ax, y=path, mode="lines", line=dict(color="rgba(129, 140, 248, 0.28)", width=1.1), showlegend=False))
                sim_fig.add_hline(y=tm_target, line_dash="dot", line_color="#34d399")
                sim_fig.add_hline(y=tm_sl, line_dash="dot", line_color="#f87171")
                sim_fig.update_layout(template="plotly_dark", height=250, paper_bgcolor="#0e131d", plot_bgcolor="#0e131d", margin=dict(l=8, r=8, t=10, b=8), xaxis=dict(gridcolor="#1f2937"), yaxis=dict(gridcolor="#1f2937"))
                st.plotly_chart(sim_fig, use_container_width=True, config={"displayModeBar": False})

        bt_df = run_smc_backtest(df, rr1, capital, risk_pct)
        if not bt_df.empty:
            closed = bt_df[bt_df["Result"] != "OPEN ⏳"]
            wins, losses = len(closed[closed["Result"].str.contains("WIN")]), len(closed[closed["Result"].str.contains("LOSS")])
            wr = round((wins / (wins + losses)) * 100, 1) if (wins + losses) > 0 else 0.0
            b1, b2, b3 = st.columns(3)
            b1.metric("Setups", len(bt_df))
            b2.metric("Win Rate", f"{wr}%")
            b3.metric("Net P&L", f"{curr_sym}{closed['P&L'].sum():,.0f}")
            st.dataframe(bt_df, use_container_width=True, hide_index=True)

# ==========================================
# TAB 10: 🛡️ RISK MANAGER
# ==========================================
with tab_risk:
    col_r1, col_r2 = st.columns(2)
    with col_r1:
        loss_today = st.number_input(f"Aaj ka Loss ({curr_sym})", min_value=0.0, value=float(abs(min(0.0, st.session_state.paper_cash_pnl))), step=500.0)
        rem = capital * (max_daily_loss_pct / 100) - loss_today
        st.error("🛑 STOP TRADING! Daily limit hit.") if rem <= 0 else st.success(f"✅ Safe! Remaining risk budget: {curr_sym}{rem:,.0f}")
    with col_r2:
        e_p = st.number_input("Entry", value=float(plan['entry']) if plan else 1000.0)
        s_p = st.number_input("SL", value=float(plan['sl']) if plan else 980.0)
        t_q = st.number_input("Qty", min_value=1, value=int(plan['qty']) if plan and plan['qty'] > 0 else 50)
        rps, is_l = abs(e_p - s_p), e_p >= s_p
        t1_p = round(e_p + rps * rr1, 2) if is_l else round(e_p - rps * rr1, 2)
        t2_p = round(e_p + rps * rr2, 2) if is_l else round(e_p - rps * rr2, 2)
        st.info(f"**T1 ({curr_sym}{t1_p}):** 50% Book ({t_q//2} qty) → SL to Entry\n\n**T2 ({curr_sym}{t2_p}):** Exit rest ({t_q - t_q//2} qty)")

# ==========================================
# TAB 11: 📓 TRADING JOURNAL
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
                st.session_state.journal.append({"Date": datetime.now().strftime("%d %b %H:%M"), "Symbol": j_sym.upper(), "Direction": j_dir, "Qty": j_qty, "Entry": round(j_entry, 2), "Exit": round(j_exit, 2), "Fees": round(j_fees, 2), "P&L": round(gross - j_fees, 2)})
                st.rerun()

    if st.session_state.journal:
        j_df = pd.DataFrame(st.session_state.journal)
        j_df["P&L"] = pd.to_numeric(j_df["P&L"], errors="coerce").fillna(0.0)
        net_pnl = round(j_df["P&L"].sum(), 2)
        wins_df = j_df[j_df["P&L"] > 0]
        wr = round((len(wins_df) / len(j_df)) * 100, 1)
        st.markdown(f'<div class="ob-card-neutral"><div class="muted">Net P&L ({len(j_df)} trades • {wr}% WR)</div><div style="font-size:24px;" class="{"green-txt" if net_pnl>=0 else "red-txt"}">{curr_sym}{net_pnl:+,.2f}</div></div>', unsafe_allow_html=True)
        for row in reversed(st.session_state.journal):
            badge = '<span class="badge-bull">Long</span>' if row.get("Direction") == "Long" else '<span class="badge-bear">Short</span>'
            pnl_v = float(row.get("P&L", 0))
            st.markdown(f'<div class="journal-row"><div><b>{row.get("Symbol")}</b> {badge}<div class="muted">{row.get("Date")} • Qty {row.get("Qty")}</div></div><div class="{"green-txt" if pnl_v>=0 else "red-txt"}">{curr_sym}{pnl_v:+,.1f}</div></div>', unsafe_allow_html=True)
        c_dl, c_clr = st.columns(2)
        c_dl.download_button("⬇️ CSV", j_df.to_csv(index=False).encode("utf-8"), file_name=f"journal_{datetime.now().strftime('%Y%m%d')}.csv", mime="text/csv", use_container_width=True)
        if c_clr.button("🗑️ Clear", use_container_width=True):
            st.session_state.journal = []
            st.rerun()
    else:
        st.info("Abhi journal khali hai. Kisi bhi tab se 1-Click Paper Trade place karo!")

# ==========================================
# TAB 12: 📰 LIVE NEWS
# ==========================================
with tab_news:
    news_items = get_stock_news(symbol)
    if not news_items:
        st.info(f"**{symbol}** ke liye abhi koi recent news nahi mili.")
    else:
        for n in news_items:
            date_txt = f" • {n['date']}" if n["date"] else ""
            st.markdown(f'<div class="news-card"><a href="{n["link"]}" target="_blank">{n["title"]} ↗</a><div class="muted" style="margin-top:4px;">{n["publisher"]}{date_txt}</div></div>', unsafe_allow_html=True)
