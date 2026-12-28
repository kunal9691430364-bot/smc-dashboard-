import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests
from datetime import datetime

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

# --- CUSTOM DARK NEON CSS ---
st.markdown("""
<style>
    .stApp { background-color: #090c12; color: #e6edf3; }
    .block-container { padding-top: 0.7rem; padding-left: 0.6rem; padding-right: 0.6rem; max-width: 100%; }
    section[data-testid="stSidebar"] { background-color: #0d111a; border-right: 1px solid #1f2937; }
    .ob-card-bull {
        background: linear-gradient(145deg, #0b1915 0%, #0d131a 100%);
        border: 1px solid rgba(16, 185, 129, 0.45);
        border-radius: 14px; padding: 14px 16px; margin-bottom: 12px;
        box-shadow: 0 0 18px rgba(16, 185, 129, 0.08);
    }
    .ob-card-bear {
        background: linear-gradient(145deg, #1b0e14 0%, #0d131a 100%);
        border: 1px solid rgba(239, 68, 68, 0.45);
        border-radius: 14px; padding: 14px 16px; margin-bottom: 12px;
        box-shadow: 0 0 18px rgba(239, 68, 68, 0.08);
    }
    .ob-card-neutral {
        background: #111622; border: 1px solid #1f2937;
        border-radius: 14px; padding: 14px 16px; margin-bottom: 12px;
    }
    .metric-card {
        background: linear-gradient(145deg, #101624 0%, #0c1018 100%);
        border: 1px solid #1e293b; border-radius: 12px;
        padding: 12px 14px; margin-bottom: 10px;
    }
    .news-card {
        background: #111622; border: 1px solid #1e293b;
        border-left: 3px solid #818cf8;
        border-radius: 12px; padding: 14px 16px; margin-bottom: 10px;
    }
    .news-card a { color: #e6edf3; text-decoration: none; font-weight: 700; font-size: 15px; }
    .news-card a:hover { color: #818cf8; }
    .badge-bull {
        background: rgba(16, 185, 129, 0.2); color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.5);
        padding: 3px 10px; border-radius: 6px; font-size: 11px; font-weight: 700;
    }
    .badge-bear {
        background: rgba(239, 68, 68, 0.2); color: #f87171;
        border: 1px solid rgba(239, 68, 68, 0.5);
        padding: 3px 10px; border-radius: 6px; font-size: 11px; font-weight: 700;
    }
    .badge-tag {
        background: #1e293b; color: #94a3b8;
        padding: 3px 8px; border-radius: 5px; font-size: 10px; font-weight: 600; margin-left: 6px;
    }
    .ai-box {
        background: linear-gradient(90deg, #111827 0%, #171530 100%);
        border: 1px solid #4f46e5; border-radius: 12px;
        padding: 12px 16px; margin: 10px 0;
    }
    .gate-pass {
        background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.45);
        border-radius: 10px; padding: 10px 14px; margin-bottom: 10px;
    }
    .gate-block {
        background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.45);
        border-radius: 10px; padding: 10px 14px; margin-bottom: 10px;
    }
    .journal-stat-box {
        background: #111622; border: 1px solid #1e293b;
        border-radius: 12px; padding: 14px; margin-bottom: 10px;
    }
    .journal-row {
        background: #111622; border: 1px solid #1e293b; border-radius: 10px;
        padding: 10px 14px; margin-bottom: 8px;
        display: flex; justify-content: space-between; align-items: center;
    }
    .checklist-box {
        background: #0f1523; border: 1px solid #26324d;
        border-radius: 12px; padding: 14px 16px; margin: 10px 0;
        line-height: 1.85; font-size: 13.5px;
    }
    .muted { color: #8b949e; font-size: 12px; }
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

def get_currency(symbol):
    return "$" if symbol.endswith("-USD") else "₹"

def get_greeting():
    hr = datetime.now().hour
    return "Good morning" if hr < 12 else ("Good afternoon" if hr < 17 else "Good evening")

def map_to_tv_symbol(sym):
    mapping = {
        "^BSESN": "BSE:SENSEX",
        "^NSEI": "BSE:SENSEX",
        "^NSEBANK": "BSE:HDFCBANK",
        "BTC-USD": "BINANCE:BTCUSDT",
        "ETH-USD": "BINANCE:ETHUSDT",
        "SOL-USD": "BINANCE:SOLUSDT",
        "BNB-USD": "BINANCE:BNBUSDT",
        "XRP-USD": "BINANCE:XRPUSDT",
        "ADA-USD": "BINANCE:ADAUSDT"
    }
    if sym in mapping:
        return mapping[sym]
    if sym.endswith(".NS") or sym.endswith(".BO"):
        return f"BSE:{sym.split('.')[0]}"
    if sym.endswith("-USD"):
        return f"BINANCE:{sym.replace('-USD', 'USDT')}"
    return sym

def map_to_tv_interval(tf):
    return {"5m": "5", "15m": "15", "30m": "30", "1h": "60", "1d": "D"}.get(tf, "15")

def fmt_compact(val):
    av = abs(val)
    sign = "+" if val > 0 else ("-" if val < 0 else "")
    if av >= 1_000_000:
        return f"{sign}{av/1_000_000:.2f}M"
    if av >= 1_000:
        return f"{sign}{av/1_000:.1f}K"
    return f"{sign}{av:.1f}"

# --- TELEGRAM ALERTS ---
def send_telegram_alert(bot_token, chat_id, message):
    if not bot_token or not chat_id:
        return False, "Bot Token ya Chat ID missing hai."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        res = requests.post(url, json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}, timeout=10)
        return (True, "Alert sent!") if res.status_code == 200 else (False, f"Error {res.status_code}")
    except Exception as e:
        return False, str(e)

# 1. Data Fetching + Indicators + CVD Order Flow
@st.cache_data(ttl=45)
def get_market_data(symbol, period, interval):
    try:
        df = yf.download(symbol, period=period, interval=interval, progress=False)
        if df.empty:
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

        # Cumulative Volume Delta (CVD) Approximation from OHLCV
        candle_range = (df['High'] - df['Low']).replace(0, np.nan)
        buy_ratio = ((df['Close'] - df['Low']) - (df['High'] - df['Close'])) / candle_range
        buy_ratio = buy_ratio.fillna(0.0)
        if df['Volume'].sum() > 0:
            df['Vol_Delta'] = buy_ratio * df['Volume']
        else:
            df['Vol_Delta'] = buy_ratio * 1000.0
        df['CVD'] = df['Vol_Delta'].cumsum()
        return df
    except Exception:
        return None

@st.cache_data(ttl=300)
def get_stock_news(symbol):
    try:
        ticker = yf.Ticker(symbol)
        raw_news = ticker.news or []
        parsed = []
        for item in raw_news[:12]:
            content = item.get("content", item)
            title = content.get("title") or item.get("title")
            link = (
                (content.get("canonicalUrl") or {}).get("url")
                or (content.get("clickThroughUrl") or {}).get("url")
                or item.get("link")
                or "#"
            )
            publisher = (
                (content.get("provider") or {}).get("displayName")
                or item.get("publisher")
                or "Market News"
            )
            pub_date = content.get("pubDate") or ""
            if pub_date:
                pub_date = pub_date[:16].replace("T", " ")
            if title:
                parsed.append({"title": title, "publisher": publisher, "link": link, "date": pub_date})
        return parsed
    except Exception:
        return []

@st.cache_data(ttl=45)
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

# 2. FULL SMC + ICT DETECTION ENGINE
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

def compute_ai_setup_rating(plan, mtf, fvgs, struct_events, sweeps, last_rsi, pd_zone):
    if not plan:
        return 25, "AVOID ❌", "#f87171", ["OB aur 50 EMA trend align nahi hain"]
    score = 30
    reasons = ["OB + 50 EMA Aligned (+30)"]
    is_buy = "BUY" in plan['direction']

    if (is_buy and "DISCOUNT" in pd_zone) or (not is_buy and "PREMIUM" in pd_zone):
        score += 15
        reasons.append("Prem/Disc Zone Aligned (+15)")
    if (is_buy and "BULLISH" in mtf.get("1H Trend", "")) or (not is_buy and "BEARISH" in mtf.get("1H Trend", "")):
        score += 15
        reasons.append("1H MTF Aligned (+15)")
    if (is_buy and "BULLISH" in mtf.get("1D Trend", "")) or (not is_buy and "BEARISH" in mtf.get("1D Trend", "")):
        score += 15
        reasons.append("1D MTF Aligned (+15)")
    if fvgs and ((is_buy and "Bullish" in fvgs[-1]['Type']) or (not is_buy and "Bearish" in fvgs[-1]['Type'])):
        score += 10
        reasons.append("FVG Confluence (+10)")
    if struct_events and ((is_buy and struct_events[-1]['Dir'] == "up") or (not is_buy and struct_events[-1]['Dir'] == "down")):
        score += 10
        reasons.append(f"{struct_events[-1]['Label']} Confirmed (+10)")
    if sweeps and ((is_buy and sweeps[-1]['Dir'] == "up") or (not is_buy and sweeps[-1]['Dir'] == "down")):
        score += 5
        reasons.append("Liquidity Sweep (+5)")

    score = min(score, 100)
    if score >= 80:
        return score, "A+ SNIPER 🔥", "#34d399", reasons
    elif score >= 60:
        return score, "B GRADE 👍", "#60a5fa", reasons
    elif score >= 45:
        return score, "C (RISKY) ⚠️", "#fbbf24", reasons
    return score, "AVOID ❌", "#f87171", reasons

# --- PASS / BLOCK RISK GATE ---
def evaluate_risk_gate(plan, capital, max_daily_loss_pct, rr1, curr_sym, sniper_mode=False, ai_score=0):
    if not plan:
        return False, ["Active SMC setup nahi hai (WAIT mode)"]
    issues = []
    max_daily_amt = capital * (max_daily_loss_pct / 100)
    today_loss = abs(min(0.0, st.session_state.paper_cash_pnl))
    if sniper_mode and ai_score < 75:
        issues.append(f"Sniper A+ Mode ON hai: Score ({ai_score}%) 75% se kam hai")
    if today_loss >= max_daily_amt:
        issues.append(f"Daily loss limit ({curr_sym}{max_daily_amt:,.0f}) hit ho chuki hai")
    if rr1 < 1.5:
        issues.append(f"Target R:R (1:{rr1}) 1.5 se kam hai")
    if plan['qty'] <= 0:
        issues.append("Position size 0 hai (Risk/Capital adjust karein)")
    if plan['risk_amt'] > max(0.0, max_daily_amt - today_loss):
        issues.append("Is trade ka risk remaining daily budget se zyada hai")
    if issues:
        return False, issues
    return True, [f"Risk {curr_sym}{plan['risk_amt']:,.0f} safe", f"R:R 1:{rr1} OK", f"Qty {plan['qty']} approved"]

# --- TIME MACHINE & 60-CANDLE FUTURE PROJECTION ---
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

    t_pct = round((target_first / n_sims) * 100, 1)
    s_pct = round((stop_first / n_sims) * 100, 1)
    o_pct = round((still_open / n_sims) * 100, 1)

    verdict = "FAVORABLE EDGE 🟢" if t_pct >= s_pct + 8 else ("POOR ODDS 🔴" if s_pct >= t_pct + 8 else "COIN FLIP 🟡")
    return {
        "target_pct": t_pct, "stop_pct": s_pct, "open_pct": o_pct,
        "verdict": verdict, "sample_paths": paths[:25],
        "p85": np.percentile(paths, 85, axis=0),
        "p50": np.percentile(paths, 50, axis=0),
        "p15": np.percentile(paths, 15, axis=0)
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
        if idx + 2 >= len(df):
            continue
        c_close, c_ema = float(df['Close'].iloc[idx + 1]), float(df['EMA50'].iloc[idx + 1])
        if ob['Type'] == 'Bullish OB' and c_close > c_ema:
            direction, entry, sl = "BUY 🟢", ob['High'], round(ob['Low'] * 0.999, 2)
            risk_pts = entry - sl
            if risk_pts <= 0:
                continue
            target = round(entry + risk_pts * rr_target, 2)
        elif ob['Type'] == 'Bearish OB' and c_close < c_ema:
            direction, entry, sl = "SELL 🔴", ob['Low'], round(ob['High'] * 1.001, 2)
            risk_pts = sl - entry
            if risk_pts <= 0:
                continue
            target = round(entry - risk_pts * rr_target, 2)
        else:
            continue
        result, pnl = "OPEN ⏳", 0.0
        for j in range(idx + 2, len(df)):
            hi, lo = float(df['High'].iloc[j]), float(df['Low'].iloc[j])
            if "BUY" in direction:
                if lo <= sl:
                    result, pnl = "LOSS ❌", -risk_amt
                    break
                elif hi >= target:
                    result, pnl = "WIN ✅", risk_amt * rr_target
                    break
            else:
                if hi >= sl:
                    result, pnl = "LOSS ❌", -risk_amt
                    break
                elif lo <= target:
                    result, pnl = "WIN ✅", risk_amt * rr_target
                    break
        trades.append({"Time": str(ob['Time'])[:16], "Type": direction, "Entry": entry, "SL": sl, f"Target (1:{rr_target})": target, "Result": result, "Est. P&L": round(pnl, 2)})
    return pd.DataFrame(trades)

# --- SIDEBAR CONTROLS ---
st.sidebar.title("⚙️ OrderBlock Controls")
col_tf, col_pd = st.sidebar.columns(2)
with col_tf:
    interval = st.selectbox("Timeframe", ["5m", "15m", "30m", "1h", "1d"], index=1)
with col_pd:
    period_options = ["1d", "5d", "1mo"] if interval in ["5m", "15m", "30m"] else ["1mo", "3mo", "6mo", "1y"]
    period = st.selectbox("Data Period", period_options, index=1 if len(period_options) > 1 else 0)

chart_height = st.sidebar.slider("📏 Chart Height (px)", 480, 900, 600, 20)
chart_candles = st.sidebar.slider("SMC Chart Zoom (Candles)", 30, 150, 65, 5)
live_sector_refresh = st.sidebar.toggle("🔴 Auto-Update Sectors (60s)", value=True)

st.sidebar.markdown("---")
sniper_mode = st.sidebar.toggle("🎯 Sniper A+ Strategy Mode", value=True, help="Sirf 75%+ confluence wale high-probability setups ko PASS karega.")
use_conf_filter = st.sidebar.checkbox("⚡ RSI + Volume Filter", value=False)
capital = st.sidebar.number_input("Virtual / Trading Capital", min_value=5000, value=100000, step=5000)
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

if st.sidebar.button("🔄 Refresh Data", use_container_width=True):
    st.cache_data.clear()

# --- TOP HEADER + LIVE TICKER TAPE ---
virtual_equity = capital + st.session_state.paper_cash_pnl
st.markdown(f"""
<div style="display:flex; justify-content:space-between; align-items:center; padding-bottom:6px; border-bottom:1px solid #1f2937; margin-bottom:6px;">
    <div>
        <div style="font-size:21px; font-weight:800; letter-spacing:-0.5px;">⚡ OrderBlock <span style="color:#818cf8;">Pro</span></div>
        <div class="muted">{get_greeting()}, Kunal • Paper Equity: <b style="color:#34d399;">₹{virtual_equity:,.0f}</b></div>
    </div>
    <div style="background:linear-gradient(90deg,#6366f1,#8b5cf6); color:white; padding:5px 12px; border-radius:20px; font-size:12px; font-weight:700;">
        ● LIVE
    </div>
</div>
""", unsafe_allow_html=True)

ticker_html = """
<!DOCTYPE html>
<html>
<head><style>html, body { margin:0; padding:0; background:#090c12; overflow:hidden; }</style></head>
<body>
<div class="tradingview-widget-container">
  <div class="tradingview-widget-container__widget"></div>
  <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-ticker-tape.js" async>
  {
    "symbols": [
      {"proName": "BSE:SENSEX", "title": "SENSEX"},
      {"proName": "BINANCE:BTCUSDT", "title": "BTC/USDT"},
      {"proName": "BINANCE:ETHUSDT", "title": "ETH/USDT"},
      {"proName": "BINANCE:SOLUSDT", "title": "SOL/USDT"},
      {"proName": "BSE:RELIANCE", "title": "RELIANCE"},
      {"proName": "BSE:HDFCBANK", "title": "HDFC BANK"},
      {"proName": "BSE:TCS", "title": "TCS"},
      {"proName": "BSE:INFY", "title": "INFY"}
    ],
    "showSymbolLogo": true,
    "isTransparent": true,
    "displayMode": "adaptive",
    "colorTheme": "dark",
    "locale": "en"
  }
  </script>
</div>
</body>
</html>
"""
components.html(ticker_html, height=48)

# --- TABS (ADDED FUTURES & ORDER FLOW + LIQUIDITY MAP) ---
tab_home, tab_chart, tab_futures, tab_liq, tab_scan, tab_bt, tab_risk, tab_journal, tab_news = st.tabs([
    "🔥 Live Market",
    "📊 SMC Chart",
    "🔮 Futures & Order Flow",
    "🗺️ Liquidity Map",
    "🔍 Scanner",
    "⏳ Time Machine",
    "🛡️ Risk",
    "📓 Journal",
    "📰 News"
])

symbol_map = {
    "Bitcoin 24/7 (BTC-USD)": "BTC-USD",
    "Ethereum 24/7 (ETH-USD)": "ETH-USD",
    "Solana 24/7 (SOL-USD)": "SOL-USD",
    "Sensex (^BSESN)": "^BSESN",
    "Bank Nifty (^NSEBANK)": "^NSEBANK",
    "Nifty 50 (^NSEI)": "^NSEI"
}

# Shared defaults
df = None
plan = None
fvgs, obs, struct_events, sweeps = [], [], [], []
mtf = {"1H Trend": "N/A", "1D Trend": "N/A"}
pd_high, pd_low, pd_eq, pd_zone = 0.0, 0.0, 0.0, "N/A"
ai_score, ai_grade, ai_color, ai_reasons = 0, "WAIT", "#94a3b8", []
last_price, trend, last_rsi = 0.0, "N/A", 50.0
symbol, curr_sym = "BTC-USD", "$"

# ==========================================
# TAB 1: REAL-TIME TRADINGVIEW HEATMAP + SECTOR FLOW
# ==========================================
with tab_home:
    hm_c1, hm_c2 = st.columns([2, 2])
    with hm_c1:
        st.markdown("#### 🔥 LIVE MARKET HEATMAP")
    with hm_c2:
        hm_mode = st.radio("Heatmap Mode", ["🇮🇳 India (Sensex)", "🪙 Crypto 24/7"], horizontal=True, label_visibility="collapsed")

    if hm_mode == "🇮🇳 India (Sensex)":
        hm_widget_html = """
        <!DOCTYPE html>
        <html>
        <head><style>html, body { margin:0; padding:0; height:100%; background:#090c12; overflow:hidden; }</style></head>
        <body>
        <div class="tradingview-widget-container" style="height:440px; width:100%;">
          <div class="tradingview-widget-container__widget" style="height:440px; width:100%;"></div>
          <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-stock-heatmap.js" async>
          {
            "exchanges": [],
            "dataSource": "SENSEX",
            "grouping": "sector",
            "blockSize": "market_cap_basic",
            "blockColor": "change",
            "locale": "en",
            "symbolUrl": "",
            "colorTheme": "dark",
            "hasTopBar": false,
            "isDataSetEnabled": false,
            "isZoomEnabled": true,
            "hasSymbolTooltip": true,
            "width": "100%",
            "height": 440
          }
          </script>
        </div>
        </body>
        </html>
        """
    else:
        hm_widget_html = """
        <!DOCTYPE html>
        <html>
        <head><style>html, body { margin:0; padding:0; height:100%; background:#090c12; overflow:hidden; }</style></head>
        <body>
        <div class="tradingview-widget-container" style="height:440px; width:100%;">
          <div class="tradingview-widget-container__widget" style="height:440px; width:100%;"></div>
          <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-crypto-coins-heatmap.js" async>
          {
            "dataSource": "Crypto",
            "blockSize": "market_cap_calc",
            "blockColor": "24h_close_change|5",
            "locale": "en",
            "symbolUrl": "",
            "colorTheme": "dark",
            "hasTopBar": false,
            "isDataSetEnabled": false,
            "isZoomEnabled": true,
            "hasSymbolTooltip": true,
            "width": "100%",
            "height": 440
          }
          </script>
        </div>
        </body>
        </html>
        """
    components.html(hm_widget_html, height=445)

    def render_sector_board():
        st.markdown("#### 🌊 NSE SECTOR FLOW (5D Normalized %)")
        flow_series, sector_summary = get_sector_flow_data()
        if flow_series:
            s_fig = go.Figure()
            for sec_name, (_, p_vals) in flow_series.items():
                last_v = float(p_vals.iloc[-1])
                s_fig.add_trace(go.Scatter(
                    x=list(range(len(p_vals))), y=p_vals, mode='lines',
                    name=f"{sec_name.replace('NIFTY ', '')} ({last_v:+.1f}%)",
                    line=dict(color="#34d399" if last_v >= 0 else "#f87171", width=2)
                ))
            s_fig.add_hline(y=0, line_dash="dot", line_color="#475569")
            s_fig.update_layout(
                template="plotly_dark", height=280,
                paper_bgcolor="#0e131d", plot_bgcolor="#0e131d",
                margin=dict(l=10, r=10, t=12, b=10),
                xaxis=dict(visible=False),
                yaxis=dict(ticksuffix="%", autorange=True, gridcolor="#1f2937", zeroline=False),
                legend=dict(orientation="h", yanchor="top", y=-0.08, xanchor="left", x=0, font=dict(size=10))
            )
            st.plotly_chart(s_fig, use_container_width=True, config={"displayModeBar": False})

            c_str, c_weak = st.columns(2)
            with c_str:
                st.markdown("##### 📈 STRONGEST SECTORS")
                for sec in sector_summary[:3]:
                    st.markdown(f"""
                    <div class="ob-card-bull">
                        <div style="display:flex; justify-content:space-between;">
                            <div><b>{sec['Sector']}</b> <span class="badge-tag">LIVE</span></div>
                            <div class="green-txt">{sec['Change (%)']:+.2f}%</div>
                        </div>
                        <div class="muted">LTP: ₹{sec['Price']:,.2f}</div>
                    </div>""", unsafe_allow_html=True)
            with c_weak:
                st.markdown("##### 📉 WEAKEST SECTORS")
                for sec in reversed(sector_summary[-3:]):
                    st.markdown(f"""
                    <div class="ob-card-bear">
                        <div style="display:flex; justify-content:space-between;">
                            <div><b>{sec['Sector']}</b> <span class="badge-tag">LIVE</span></div>
                            <div class="red-txt">{sec['Change (%)']:+.2f}%</div>
                        </div>
                        <div class="muted">LTP: ₹{sec['Price']:,.2f}</div>
                    </div>""", unsafe_allow_html=True)

    if live_sector_refresh and hasattr(st, "fragment"):
        @st.fragment(run_every=60)
        def live_sector_fragment():
            render_sector_board()
        live_sector_fragment()
    else:
        render_sector_board()

# ==========================================
# TAB 2: TRADINGVIEW LIVE + FULL SMC PRO CHART + PAPER TRADE
# ==========================================
with tab_chart:
    c_top1, c_top2 = st.columns([2, 2])
    with c_top1:
        market_choice = st.selectbox("Market / Stock / Crypto", list(symbol_map.keys()) + ["Custom Symbol"], label_visibility="collapsed")
    with c_top2:
        chart_view = st.radio("Chart View", ["📊 SMC Pro Chart", "📺 TradingView Live"], horizontal=True, label_visibility="collapsed")

    symbol = st.text_input("Custom Symbol (e.g. RELIANCE.NS / XRP-USD)", value="RELIANCE.NS").strip().upper() if market_choice == "Custom Symbol" else symbol_map[market_choice]
    curr_sym = get_currency(symbol)

    df = get_market_data(symbol, period, interval)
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

        st.markdown(f"""
        <div class="ai-box">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div><b>🤖 AI SMC Rating ({symbol}):</b> <span style="color:{ai_color}; font-weight:800; font-size:15px;">{ai_grade}</span></div>
                <div style="font-size:18px; font-weight:800; color:{ai_color};">{ai_score}%</div>
            </div>
            <div class="muted" style="margin-top:4px;">Zone: <b>{pd_zone}</b> • {' • '.join(ai_reasons)}</div>
        </div>
        """, unsafe_allow_html=True)

        gate_ok, gate_notes = evaluate_risk_gate(plan, capital, max_daily_loss_pct, rr1, curr_sym, sniper_mode=sniper_mode, ai_score=ai_score)
        gate_cls = "gate-pass" if gate_ok else "gate-block"
        gate_lbl = "🚦 SNIPER GATE: PASS 🟢" if gate_ok else "🚦 SNIPER GATE: BLOCK 🔴"
        st.markdown(f"""
        <div class="{gate_cls}">
            <b>{gate_lbl}</b> <span class="muted">• {' | '.join(gate_notes)}</span>
        </div>
        """, unsafe_allow_html=True)

        if plan:
            col_b1, col_b2 = st.columns([4, 1])
            with col_b1:
                st.success(f"**{plan['direction']} ({plan['ob_type']}):** Entry `{curr_sym}{plan['entry']}` | SL `{curr_sym}{plan['sl']}` | T1 `{curr_sym}{plan['t1']}` | T2 `{curr_sym}{plan['t2']}` | Qty `{plan['qty']}`")
            with col_b2:
                if st.button("📲 Telegram", use_container_width=True):
                    msg = f"🚨 *{symbol}* ({interval}) | AI: {ai_grade} ({ai_score}%)\n{plan['direction']}\nEntry: {curr_sym}{plan['entry']} | SL: {curr_sym}{plan['sl']}\nT1: {curr_sym}{plan['t1']} | T2: {curr_sym}{plan['t2']}"
                    ok, res = send_telegram_alert(tg_token, tg_chat_id, msg)
                    st.toast("Sent!" if ok else res)
        else:
            st.caption(f"⏳ SMC Signal: {wait_msg}  |  📊 1H: {mtf.get('1H Trend')}  |  📅 1D: {mtf.get('1D Trend')}")

        # --- 1-CLICK LIVE PAPER TRADING BAR ---
        p1, p2, p3 = st.columns([1, 1, 1])
        default_p_qty = plan['qty'] if (plan and plan['qty'] > 0) else 10
        p_qty = p1.number_input("Paper Qty", min_value=1, value=int(default_p_qty), step=1, label_visibility="collapsed")
        if p2.button(f"🟢 Paper BUY @ {curr_sym}{last_price:,.2f}", use_container_width=True):
            st.session_state.paper_positions.append({
                "id": f"{symbol}_{datetime.now().strftime('%H%M%S')}",
                "Symbol": symbol, "Direction": "Long", "Entry": round(last_price, 2),
                "Qty": int(p_qty), "Time": datetime.now().strftime("%d %b %H:%M")
            })
            st.toast(f"Paper BUY executed: {symbol} x {p_qty}")
            st.rerun()
        if p3.button(f"🔴 Paper SELL @ {curr_sym}{last_price:,.2f}", use_container_width=True):
            st.session_state.paper_positions.append({
                "id": f"{symbol}_{datetime.now().strftime('%H%M%S')}",
                "Symbol": symbol, "Direction": "Short", "Entry": round(last_price, 2),
                "Qty": int(p_qty), "Time": datetime.now().strftime("%d %b %H:%M")
            })
            st.toast(f"Paper SELL executed: {symbol} x {p_qty}")
            st.rerun()

        if st.session_state.paper_positions:
            st.markdown("##### 🎮 Active Paper Positions")
            for idx_p, pos in enumerate(list(st.session_state.paper_positions)):
                if pos["Symbol"] == symbol:
                    curr_p = last_price
                else:
                    tmp_df = get_market_data(pos["Symbol"], "1d", "15m")
                    curr_p = float(tmp_df['Close'].iloc[-1]) if tmp_df is not None else pos["Entry"]
                run_pnl = (curr_p - pos["Entry"]) * pos["Qty"] if pos["Direction"] == "Long" else (pos["Entry"] - curr_p) * pos["Qty"]
                pcs = get_currency(pos["Symbol"])
                pc1, pc2 = st.columns([4, 1])
                with pc1:
                    cls = "green-txt" if run_pnl >= 0 else "red-txt"
                    b = '<span class="badge-bull">Long</span>' if pos["Direction"] == "Long" else '<span class="badge-bear">Short</span>'
                    st.markdown(f"""
                    <div class="journal-row">
                        <div><b>{pos['Symbol']}</b> {b} <span class="muted">• Qty {pos['Qty']} @ {pcs}{pos['Entry']}</span></div>
                        <div class="{cls}">LTP {pcs}{curr_p:,.2f} | {pcs}{run_pnl:+,.2f}</div>
                    </div>""", unsafe_allow_html=True)
                with pc2:
                    if st.button("❌ Close", key=f"close_{pos['id']}_{idx_p}", use_container_width=True):
                        closed_trade = {
                            "Date": datetime.now().strftime("%d %b %H:%M"),
                            "Symbol": pos["Symbol"], "Direction": pos["Direction"],
                            "Qty": pos["Qty"], "Entry": pos["Entry"],
                            "Exit": round(curr_p, 2), "Fees": 0.0, "P&L": round(run_pnl, 2)
                        }
                        st.session_state.journal.append(closed_trade)
                        st.session_state.paper_cash_pnl += round(run_pnl, 2)
                        st.session_state.paper_positions.pop(idx_p)
                        st.toast("Trade Closed & Saved to Journal!")
                        st.rerun()

    if chart_view == "📺 TradingView Live":
        tv_sym = map_to_tv_symbol(symbol)
        tv_tf = map_to_tv_interval(interval)
        show_tv_tools = st.checkbox("✏️ Drawing Tools", value=False)
        hide_toolbar_js = "false" if show_tv_tools else "true"

        tv_html = f"""
        <!DOCTYPE html>
        <html>
        <head><style>html, body {{ margin: 0; padding: 0; height: 100%; width: 100%; background: #090c12; overflow: hidden; }}</style></head>
        <body>
            <div class="tradingview-widget-container" style="height:{chart_height}px; width:100%;">
              <div class="tradingview-widget-container__widget" style="height:{chart_height}px; width:100%;"></div>
              <script type="text/javascript" src="https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js" async>
              {{
                "width": "100%",
                "height": {chart_height},
                "symbol": "{tv_sym}",
                "interval": "{tv_tf}",
                "timezone": "Asia/Kolkata",
                "theme": "dark",
                "style": "1",
                "locale": "en",
                "backgroundColor": "#090c12",
                "gridColor": "rgba(31, 41, 55, 0.35)",
                "allow_symbol_change": true,
                "hide_side_toolbar": {hide_toolbar_js},
                "calendar": false,
                "support_host": "https://www.tradingview.com"
              }}
              </script>
            </div>
        </body>
        </html>
        """
        components.html(tv_html, height=chart_height)
    else:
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

        if df is not None and len(df) > 10:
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
                fig.add_trace(go.Scatter(x=plot_df['Time_Str'], y=plot_df['EMA50'], line=dict(color='orange', width=1.5), name='50 EMA'))

            vp_max = 1
            if show_vp:
                centers, vals, poc = calculate_volume_profile(plot_df)
                if centers and max(vals) > 0:
                    vp_max = max(vals)
                    fig.add_trace(go.Bar(x=vals, y=centers, orientation='h', xaxis='x2', marker=dict(color='rgba(99, 102, 241, 0.22)'), showlegend=False))
                    fig.add_hline(y=poc, line_dash="dot", line_color="#eab308", annotation_text=f"POC {poc}", annotation_position="top left", annotation_font_size=9)

            if show_pd:
                fig.add_shape(type="rect", x0=first_t, y0=pd_eq, x1=last_t, y1=pd_high, fillcolor="rgba(239, 68, 68, 0.05)", line_width=0)
                fig.add_shape(type="rect", x0=first_t, y0=pd_low, x1=last_t, y1=pd_eq, fillcolor="rgba(16, 185, 129, 0.05)", line_width=0)
                fig.add_hline(y=pd_eq, line_dash="dash", line_color="#94a3b8", annotation_text=f"EQ 50% ({pd_eq})", annotation_position="bottom left", annotation_font_size=9)

            if show_fvg:
                for fvg in fvgs:
                    x0 = time_to_str.get(fvg['Time'], first_t)
                    if x0 not in valid_times:
                        x0 = first_t
                    fig.add_shape(type="rect", x0=x0, y0=fvg['Bottom'], x1=last_t, y1=fvg['Top'], fillcolor="rgba(0,255,100,0.14)" if "Bullish" in fvg['Type'] else "rgba(255,50,50,0.14)", line_width=0)

            if show_ob:
                for ob in obs:
                    x0 = time_to_str.get(ob['Time'], first_t)
                    if x0 not in valid_times:
                        x0 = first_t
                    fig.add_shape(type="rect", x0=x0, y0=ob['Low'], x1=last_t, y1=ob['High'], fillcolor="rgba(0,150,255,0.22)" if "Bullish" in ob['Type'] else "rgba(255,120,0,0.22)", line=dict(color="deepskyblue" if "Bullish" in ob['Type'] else "orangered", width=1.2))

            if show_bos:
                for ev in struct_events:
                    b_t = time_to_str.get(ev['Break_Time'])
                    if b_t not in valid_times:
                        continue
                    s_t = time_to_str.get(ev['Start_Time'], first_t)
                    if s_t not in valid_times:
                        s_t = first_t
                    fig.add_shape(type="line", x0=s_t, y0=ev['Level'], x1=b_t, y1=ev['Level'], line=dict(color=ev['Color'], width=1.2, dash="dot"))
                    fig.add_annotation(x=b_t, y=ev['Level'], text=ev['Label'], showarrow=False, yshift=9 if ev['Dir'] == "up" else -9, font=dict(color=ev['Color'], size=9))

            if show_liq:
                for sw in sweeps:
                    sw_t = time_to_str.get(sw['Time'])
                    if sw_t in valid_times:
                        fig.add_annotation(x=sw_t, y=sw['Price'], text="💧SSL" if sw['Dir'] == "up" else "💧BSL", showarrow=False, yshift=-12 if sw['Dir'] == "up" else 12, font=dict(color="#38bdf8" if sw['Dir'] == "up" else "#fb7185", size=9))

            if show_orb and orb:
                orb_x0 = time_to_str.get(orb['Start_Time'], first_t)
                if orb_x0 not in valid_times:
                    orb_x0 = first_t
                fig.add_shape(type="rect", x0=orb_x0, y0=orb['Low'], x1=last_t, y1=orb['High'], fillcolor="rgba(168, 85, 247, 0.08)", line=dict(color="#a855f7", width=1, dash="dash"))

            if plan:
                fig.add_hline(y=plan['entry'], line_dash="dash", line_color="#00BFFF", annotation_text=f"ENTRY {plan['entry']}", annotation_position="top right", annotation_font_size=10)
                fig.add_hline(y=plan['sl'], line_dash="dash", line_color="#FF4B4B", annotation_text=f"SL {plan['sl']}", annotation_position="bottom right", annotation_font_size=10)
                fig.add_hline(y=plan['t1'], line_dash="dot", line_color="#00FF7F", annotation_text=f"T1 {plan['t1']}", annotation_position="top right", annotation_font_size=10)

            fig.update_layout(
                template="plotly_dark", paper_bgcolor="#090c12", plot_bgcolor="#0e131d",
                xaxis_type="category", xaxis=dict(nticks=6, showgrid=False),
                xaxis2=dict(overlaying='x', side='top', showgrid=False, visible=False, range=[0, vp_max * 4.5]),
                yaxis=dict(side="right"), xaxis_rangeslider_visible=False,
                height=chart_height, margin=dict(l=5, r=5, t=20, b=15),
                legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0)
            )
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

# ==========================================
# TAB 3: 🔮 FUTURES & ORDER FLOW (60-CANDLE PROJECTION + CVD)
# ==========================================
with tab_futures:
    st.markdown(f"#### 🔮 FUTURE PRICE PROJECTION (60 CANDLES) — `{symbol}`")
    if df is not None and len(df) > 25:
        hist_n = 40
        fut_n = 60
        hist_df = df.tail(hist_n).copy().reset_index(drop=True)
        cur_p = float(hist_df['Close'].iloc[-1])

        is_long_f = True if (not plan or "BUY" in plan['direction']) else False
        f_entry = float(plan['entry']) if plan else round(cur_p, 2)
        f_sl = float(plan['sl']) if plan else round(cur_p * (0.99 if is_long_f else 1.01), 2)
        f_target = float(plan['t1']) if plan else round(cur_p * (1.02 if is_long_f else 0.98), 2)
        f_qty = plan['qty'] if (plan and plan['qty'] > 0) else 50

        sim60 = run_time_machine(df, cur_p, f_sl, f_target, is_long=is_long_f, n_sims=5000, horizon_bars=fut_n)

        if sim60:
            x_hist = list(range(hist_n))
            x_fut = list(range(hist_n - 1, hist_n - 1 + fut_n + 1))
            p85 = np.insert(sim60["p85"], 0, cur_p)
            p50 = np.insert(sim60["p50"], 0, cur_p)
            p15 = np.insert(sim60["p15"], 0, cur_p)

            proj_fig = go.Figure()
            proj_fig.add_trace(go.Candlestick(
                x=x_hist, open=hist_df['Open'], high=hist_df['High'],
                low=hist_df['Low'], close=hist_df['Close'], name='Live Price',
                increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
            ))

            # Shaded projection cone
            proj_fig.add_trace(go.Scatter(x=x_fut, y=p85, mode='lines', line=dict(color='#34d399', dash='dash', width=1.8), name='Bullish Envelope (85%)'))
            proj_fig.add_trace(go.Scatter(x=x_fut, y=p15, mode='lines', line=dict(color='#60a5fa', dash='dash', width=1.5), fill='tonexty', fillcolor='rgba(16, 185, 129, 0.12)', name='Lower Envelope (15%)'))
            proj_fig.add_trace(go.Scatter(x=x_fut, y=p50, mode='lines', line=dict(color='#818cf8', width=2.2), name='Median Path'))

            for sp in sim60["sample_paths"][:6]:
                proj_fig.add_trace(go.Scatter(x=x_fut, y=np.insert(sp, 0, cur_p), mode='lines', line=dict(color='rgba(96, 165, 250, 0.25)', width=1), showlegend=False))

            proj_fig.add_vline(x=hist_n - 1, line_dash="dot", line_color="#94a3b8")
            proj_fig.add_hline(y=f_target, line_dash="dot", line_color="#34d399", annotation_text=f"TARGET: {f_target} ({sim60['target_pct']}%)", annotation_position="top right", annotation_font_size=10)
            proj_fig.add_hline(y=cur_p, line_dash="dot", line_color="#60a5fa", annotation_text=f"CURRENT: {round(cur_p, 2)}", annotation_position="top left", annotation_font_size=10)
            proj_fig.add_hline(y=f_sl, line_dash="dot", line_color="#f87171", annotation_text=f"SL: {f_sl} ({sim60['stop_pct']}% Risk)", annotation_position="bottom right", annotation_font_size=10)

            proj_fig.update_layout(
                template="plotly_dark", height=420, paper_bgcolor="#0b0f18", plot_bgcolor="#0e131d",
                margin=dict(l=8, r=8, t=20, b=15), xaxis_rangeslider_visible=False,
                xaxis=dict(title="Historical Candles  |  60 Future Candles Projection", showgrid=False, showticklabels=False),
                yaxis=dict(side="right", gridcolor="#1f2937"),
                legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0, font=dict(size=10))
            )
            st.plotly_chart(proj_fig, use_container_width=True, config={"displayModeBar": False})

            # Probability badges row
            pb1, pb2, pb3 = st.columns(3)
            pb1.markdown(f'<div class="ob-card-bull"><div class="muted">CONTINUATION / TARGET PATH</div><div class="green-txt" style="font-size:18px;">{sim60["target_pct"]}% 🎯</div></div>', unsafe_allow_html=True)
            pb2.markdown(f'<div class="ob-card-neutral"><div class="muted">SIDEWAYS / OPEN</div><div class="amber-txt" style="font-size:18px;">{sim60["open_pct"]}% ⏳</div></div>', unsafe_allow_html=True)
            pb3.markdown(f'<div class="ob-card-bear"><div class="muted">SL HIT RISK</div><div class="red-txt" style="font-size:18px;">{sim60["stop_pct"]}% 🛑</div></div>', unsafe_allow_html=True)

        # --- FUTURES & ORDER FLOW DATA CARDS ---
        st.markdown("#### 📊 FUTURES & ORDER FLOW DATA")
        cvd_recent = float(df['Vol_Delta'].tail(15).sum())
        vol_now = float(df['Volume'].tail(10).mean())
        vol_avg = float(df['Vol_MA20'].iloc[-1]) if float(df['Vol_MA20'].iloc[-1]) > 0 else 1.0
        vol_chg_pct = round(((vol_now - vol_avg) / vol_avg) * 100, 1) if df['Volume'].sum() > 0 else 0.0
        ema_spread = round(cur_p - float(df['EMA20'].iloc[-1]), 2)

        buildup_lbl = "LONG BUILD-UP 🟢" if (ema_spread >= 0 and cvd_recent >= 0) else ("SHORT BUILD-UP 🔴" if (ema_spread < 0 and cvd_recent < 0) else "MIXED / CHOPPY 🟡")
        flow_lbl = "Institutions Aggressive Buying ⚡" if cvd_recent > 0 else "Institutions Selling Pressure ⚡"
        cvd_cls = "green-txt" if cvd_recent >= 0 else "red-txt"

        f1, f2 = st.columns(2)
        with f1:
            st.markdown(f"""
            <div class="metric-card">
                <div class="muted">Volume / Activity Momentum</div>
                <div style="font-size:18px; font-weight:800; margin-top:4px;">{fmt_compact(vol_now)} <span class="{'green-txt' if vol_chg_pct>=0 else 'red-txt'}">({vol_chg_pct:+.1f}%)</span></div>
                <div class="muted" style="margin-top:4px;">Status: <b>{buildup_lbl}</b></div>
            </div>""", unsafe_allow_html=True)
        with f2:
            st.markdown(f"""
            <div class="metric-card">
                <div class="muted">CVD (Cumulative Volume Delta - 15 Bars)</div>
                <div class="{cvd_cls}" style="font-size:18px; margin-top:4px;">{fmt_compact(cvd_recent)}</div>
                <div class="muted" style="margin-top:4px;">{flow_lbl}</div>
            </div>""", unsafe_allow_html=True)

        f3, f4, f5 = st.columns(3)
        with f3:
            st.markdown(f"""
            <div class="metric-card">
                <div class="muted">EMA20 Momentum Basis</div>
                <div class="{'green-txt' if ema_spread>=0 else 'red-txt'}" style="font-size:16px; margin-top:4px;">{ema_spread:+.2f} pts</div>
                <div class="muted">{'Bullish Premium' if ema_spread>=0 else 'Bearish Discount'}</div>
            </div>""", unsafe_allow_html=True)
        with f4:
            st.markdown(f"""
            <div class="metric-card">
                <div class="muted">Order Flow Delta</div>
                <div style="font-size:14px; font-weight:700; margin-top:6px;">{flow_lbl}</div>
            </div>""", unsafe_allow_html=True)
        with f5:
            st.markdown(f"""
            <div class="metric-card">
                <div class="muted">Futures Confluence Score</div>
                <div style="font-size:17px; font-weight:800; color:{ai_color}; margin-top:4px;">{ai_score}% ({ai_grade})</div>
            </div>""", unsafe_allow_html=True)

        # --- FUTURES SMC SIGNAL + 1-CLICK EXECUTION ---
        st.markdown("#### 🚨 FUTURES SMC SIGNALS")
        setup_hdr = f"{'BUY LONG' if is_long_f else 'SELL SHORT'} SETUP ({symbol})"
        card_cls = "ob-card-bull" if is_long_f else "ob-card-bear"
        st.markdown(f"""
        <div class="{card_cls}">
            <div style="font-weight:800; margin-bottom:8px;">{setup_hdr}</div>
            <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:12px;">
                <div><div class="muted">Entry</div><b>{curr_sym}{f_entry:,.2f}</b></div>
                <div><div class="muted">Target</div><b class="green-txt">{curr_sym}{f_target:,.2f}</b></div>
                <div><div class="muted">SL</div><b class="red-txt">{curr_sym}{f_sl:,.2f}</b></div>
                <div><div class="muted">R:R</div><b>1:{rr1}</b></div>
                <div><div class="muted">Suggested Qty</div><b>{f_qty}</b></div>
            </div>
        </div>""", unsafe_allow_html=True)

        ex1, ex2 = st.columns(2)
        if ex1.button(f"🟢 BUY / LONG FUTURES ({symbol})", use_container_width=True, key="fut_buy"):
            st.session_state.paper_positions.append({
                "id": f"FUT_{symbol}_{datetime.now().strftime('%H%M%S')}",
                "Symbol": symbol, "Direction": "Long", "Entry": round(cur_p, 2),
                "Qty": int(f_qty), "Time": datetime.now().strftime("%d %b %H:%M")
            })
            st.toast(f"Futures LONG Paper Trade Placed: {symbol} x {f_qty}")
            st.rerun()
        if ex2.button(f"🔴 SHORT FUTURES ({symbol})", use_container_width=True, key="fut_sell"):
            st.session_state.paper_positions.append({
                "id": f"FUT_{symbol}_{datetime.now().strftime('%H%M%S')}",
                "Symbol": symbol, "Direction": "Short", "Entry": round(cur_p, 2),
                "Qty": int(f_qty), "Time": datetime.now().strftime("%d %b %H:%M")
            })
            st.toast(f"Futures SHORT Paper Trade Placed: {symbol} x {f_qty}")
            st.rerun()
    else:
        st.info("Data load hone ke liye pehle **📊 SMC Chart** tab mein valid symbol select karein.")

# ==========================================
# TAB 4: 🗺️ LIQUIDITY MAP (STOP-HUNT POOLS + SNIPER CHECKLIST)
# ==========================================
with tab_liq:
    st.markdown(f"#### 🌊 INSTITUTIONAL LIQUIDITY HEATMAP (STOP-HUNT POOLS) — `{symbol}`")
    if df is not None and len(df) > 20:
        liq_df = df.tail(55).copy()
        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        liq_df['Time_Str'] = pd.to_datetime(liq_df['Time']).dt.strftime(time_fmt)
        l_first, l_last = liq_df['Time_Str'].iloc[0], liq_df['Time_Str'].iloc[-1]

        bsl_lvl, ssl_lvl, bsl_swept, ssl_swept = compute_liquidity_pools(df)
        _, _, poc_lvl = calculate_volume_profile(liq_df)
        price_span = max(bsl_lvl - ssl_lvl, float(liq_df['Close'].iloc[-1]) * 0.005)
        band_h = price_span * 0.055

        liq_fig = go.Figure(data=[go.Candlestick(
            x=liq_df['Time_Str'], open=liq_df['Open'], high=liq_df['High'],
            low=liq_df['Low'], close=liq_df['Close'], name='Price',
            increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
        )])

        # Glowing BSL Pool (Red/Orange above swing high)
        liq_fig.add_shape(type="rect", x0=l_first, x1=l_last, y0=bsl_lvl - band_h * 0.5, y1=bsl_lvl + band_h,
                          fillcolor="rgba(239, 68, 68, 0.28)", line=dict(color="rgba(249, 115, 22, 0.85)", width=1.2))
        liq_fig.add_hline(y=bsl_lvl, line_dash="dot", line_color="#fb923c",
                          annotation_text=f"🔴 BSL POOL: {bsl_lvl} ({'SWEPT ✅' if bsl_swept else 'HEAVY STOP CLUSTER'})",
                          annotation_position="top right", annotation_font_size=10)

        # Glowing SSL Pool (Green/Cyan below swing low)
        liq_fig.add_shape(type="rect", x0=l_first, x1=l_last, y0=ssl_lvl - band_h, y1=ssl_lvl + band_h * 0.5,
                          fillcolor="rgba(16, 185, 129, 0.26)", line=dict(color="rgba(45, 212, 191, 0.85)", width=1.2))
        liq_fig.add_hline(y=ssl_lvl, line_dash="dot", line_color="#2dd4bf",
                          annotation_text=f"🟢 SSL POOL: {ssl_lvl} ({'SWEEP COMPLETED ✅' if ssl_swept else 'STOP CLUSTER'})",
                          annotation_position="bottom right", annotation_font_size=10)

        # Latest FVG Retest Zone
        if fvgs:
            lf = fvgs[-1]
            liq_fig.add_shape(type="rect", x0=l_first, x1=l_last, y0=lf['Bottom'], y1=lf['Top'],
                              fillcolor="rgba(251, 191, 36, 0.16)", line=dict(color="rgba(251, 191, 36, 0.6)", width=1))

        # POC Line
        if poc_lvl:
            liq_fig.add_hline(y=poc_lvl, line_dash="dash", line_color="#eab308",
                              annotation_text=f"POC: {poc_lvl}", annotation_position="bottom left", annotation_font_size=10)

        liq_fig.update_layout(
            template="plotly_dark", height=420, paper_bgcolor="#0b0f18", plot_bgcolor="#0e131d",
            xaxis_type="category", xaxis=dict(nticks=6, showgrid=False),
            yaxis=dict(side="right", gridcolor="#1f2937"),
            xaxis_rangeslider_visible=False, margin=dict(l=8, r=8, t=20, b=15), showlegend=False
        )
        st.plotly_chart(liq_fig, use_container_width=True, config={"displayModeBar": False})

        # --- LIQUIDITY SWEEPS & ORDER BOOK METRICS ---
        st.markdown("#### 💧 LIQUIDITY SWEEPS & ORDER FLOW METRICS")
        cvd_val = float(df['Vol_Delta'].tail(15).sum())
        lm1, lm2, lm3 = st.columns(3)
        with lm1:
            st.markdown(f"""
            <div class="metric-card">
                <div class="muted">BSL Hunt Status (Upside)</div>
                <div style="font-size:17px; font-weight:800; margin-top:4px;">{curr_sym}{bsl_lvl:,.2f} <span class="{'green-txt' if bsl_swept else 'amber-txt'}">({'SWEPT ✅' if bsl_swept else 'PENDING'})</span></div>
                <div class="muted">Buy Stop Liquidity Cluster</div>
            </div>""", unsafe_allow_html=True)
        with lm2:
            st.markdown(f"""
            <div class="metric-card">
                <div class="muted">SSL Hunt Status (Downside)</div>
                <div style="font-size:17px; font-weight:800; margin-top:4px;">{curr_sym}{ssl_lvl:,.2f} <span class="{'green-txt' if ssl_swept else 'amber-txt'}">({'SWEPT ✅' if ssl_swept else 'PENDING'})</span></div>
                <div class="muted">Sell Stop Liquidity Cluster</div>
            </div>""", unsafe_allow_html=True)
        with lm3:
            st.markdown(f"""
            <div class="metric-card">
                <div class="muted">Cumulative Volume Delta (CVD)</div>
                <div class="{'green-txt' if cvd_val>=0 else 'red-txt'}" style="font-size:17px; margin-top:4px;">{fmt_compact(cvd_val)}</div>
                <div class="muted">{'Institutional Buying Absorption 🟢' if cvd_val>=0 else 'Institutional Selling Pressure 🔴'}</div>
            </div>""", unsafe_allow_html=True)

        # --- SNIPER A+ 5-POINT CONFLUENCE CHECKLIST ---
        st.markdown("#### 🎯 SNIPER A+ CONFLUENCE CHECKLIST")
        is_bull_bias = True if (plan and "BUY" in plan['direction']) or (not plan and "BULLISH" in trend) else False

        chk_mtf = ("BULLISH" in mtf.get("1H Trend", "") and "BULLISH" in mtf.get("1D Trend", "")) if is_bull_bias else ("BEARISH" in mtf.get("1H Trend", "") and "BEARISH" in mtf.get("1D Trend", ""))
        chk_sweep = (ssl_swept or any(s['Dir'] == "up" for s in sweeps[-2:])) if is_bull_bias else (bsl_swept or any(s['Dir'] == "down" for s in sweeps[-2:]))
        chk_zone = ("DISCOUNT" in pd_zone) if is_bull_bias else ("PREMIUM" in pd_zone)
        chk_ob_fvg = bool(plan and fvgs and (("BUY" in plan['direction'] and "Bullish" in fvgs[-1]['Type']) or ("SELL" in plan['direction'] and "Bearish" in fvgs[-1]['Type'])))
        chk_cvd = (cvd_val > 0) if is_bull_bias else (cvd_val < 0)

        checks = [
            (chk_mtf, f"High Timeframe Alignment (1H: {mtf.get('1H Trend')} | 1D: {mtf.get('1D Trend')})"),
            (chk_sweep, "Liquidity Swept (SSL/BSL Stop Hunt Completed)"),
            (chk_zone, f"Price in Optimal Zone ({pd_zone})"),
            (chk_ob_fvg, "Order Block + FVG Confluence Confirmed"),
            (chk_cvd, f"CVD Order Flow Aligned ({fmt_compact(cvd_val)})")
        ]
        passed_cnt = sum(1 for ok, _ in checks if ok)
        checklist_score = int((passed_cnt / 5) * 100)
        rating_txt = "A+ SNIPER 🔥" if checklist_score >= 80 else ("B GRADE 👍" if checklist_score >= 60 else "WAIT / LOW CONFLUENCE ⚠️")
        rating_clr = "#34d399" if checklist_score >= 80 else ("#60a5fa" if checklist_score >= 60 else "#fbbf24")

        chk_html = ""
        for ok, label in checks:
            icon = "✅" if ok else "⬜"
            status_tag = '<span class="green-txt">CONFIRMED</span>' if ok else '<span class="muted">PENDING</span>'
            chk_html += f"<div>{icon} {label} — {status_tag}</div>"

        st.markdown(f"""
        <div class="checklist-box">
            {chk_html}
            <div style="margin-top:10px; padding-top:8px; border-top:1px solid #1e293b; font-size:15px;">
                🎯 <b>SETUP RATING:</b> <span style="color:{rating_clr}; font-weight:800;">{rating_txt} ({checklist_score}% Score)</span>
            </div>
        </div>""", unsafe_allow_html=True)

        # --- RISK & EXECUTION PANEL ---
        st.markdown("#### 🛡️ RISK & EXECUTION PANEL")
        s_entry = float(plan['entry']) if plan else round(last_price, 2)
        s_target = bsl_lvl if is_bull_bias else ssl_lvl
        s_sl = float(plan['sl']) if plan else (ssl_lvl if is_bull_bias else bsl_lvl)
        s_qty = plan['qty'] if (plan and plan['qty'] > 0) else 25

        st.markdown(f"""
        <div class="{'ob-card-bull' if is_bull_bias else 'ob-card-bear'}">
            <b>{'BUY LONG' if is_bull_bias else 'SELL SHORT'} SNIPER SETUP:</b>
            Entry <b>{curr_sym}{s_entry:,.2f}</b> | Liquidity Target <b>{curr_sym}{s_target:,.2f}</b> | SL <b>{curr_sym}{s_sl:,.2f}</b> | Qty <b>{s_qty}</b>
        </div>""", unsafe_allow_html=True)

        sn1, sn2 = st.columns(2)
        if sn1.button("🟢 EXECUTE SNIPER ENTRY (Paper)", use_container_width=True, key="sniper_exec"):
            st.session_state.paper_positions.append({
                "id": f"SNIPER_{symbol}_{datetime.now().strftime('%H%M%S')}",
                "Symbol": symbol, "Direction": "Long" if is_bull_bias else "Short",
                "Entry": round(last_price, 2), "Qty": int(s_qty),
                "Time": datetime.now().strftime("%d %b %H:%M")
            })
            st.toast(f"Sniper Entry Executed: {symbol} x {s_qty}")
            st.rerun()
        if sn2.button("🔄 RE-EVALUATE LIQUIDITY", use_container_width=True, key="sniper_reeval"):
            st.cache_data.clear()
            st.rerun()
    else:
        st.info("Data load hone ke liye pehle **📊 SMC Chart** tab mein valid symbol select karein.")

# ==========================================
# TAB 5: MULTI-MARKET SCANNER
# ==========================================
with tab_scan:
    st.subheader(f"🔍 Multi-Market SMC Scanner ({interval})")
    scan_market = st.radio("Watchlist:", ["🇮🇳 NSE/BSE", "🪙 24/7 Crypto", "🌍 All"], horizontal=True)
    base_list = INDIAN_WATCHLIST if "NSE" in scan_market else (CRYPTO_WATCHLIST if "Crypto" in scan_market else INDIAN_WATCHLIST + CRYPTO_WATCHLIST)
    selected_stocks = st.multiselect("Symbols:", options=base_list, default=base_list)
    signal_filter = st.selectbox("Filter", ["All Active Setups", "BUY / LONG Only", "SELL / SHORT Only", "Show All"])
    auto_send_tg = st.checkbox("📲 Auto-send Telegram Alerts", value=False)

    if st.button("🚀 Run Scan", type="primary", use_container_width=True):
        results = []
        prog = st.progress(0)
        for idx, sym in enumerate(selected_stocks):
            s_df = get_market_data(sym, period, interval)
            c_sym = get_currency(sym)
            if s_df is not None and len(s_df) > 10:
                s_fvgs, s_obs = detect_fvg(s_df), detect_order_blocks(s_df)
                s_plan, s_price, _, s_rsi, _ = generate_trade_plan(s_df, s_obs, capital, risk_pct, rr1, rr2, use_conf_filter)
                has_fvg = bool(s_plan and s_fvgs and (("BUY" in s_plan['direction'] and "Bullish" in s_fvgs[-1]['Type']) or ("SELL" in s_plan['direction'] and "Bearish" in s_fvgs[-1]['Type'])))
                if auto_send_tg and s_plan and (has_fvg if only_ob_fvg else True):
                    send_telegram_alert(tg_token, tg_chat_id, f"🚨 *{sym}* ({interval})\n{s_plan['direction']} | Entry {c_sym}{s_plan['entry']} | SL {c_sym}{s_plan['sl']} | T1 {c_sym}{s_plan['t1']}")
                results.append({
                    "Symbol": sym, "Price": f"{c_sym}{round(s_price, 2)}", "RSI": s_rsi,
                    "Signal": s_plan['direction'] if s_plan else "WAIT ⏳",
                    "Confluence": "YES 🔥" if has_fvg else "No",
                    "Entry": s_plan['entry'] if s_plan else None, "SL": s_plan['sl'] if s_plan else None, "T1": s_plan['t1'] if s_plan else None
                })
            prog.progress((idx + 1) / len(selected_stocks))
        prog.empty()
        if results:
            res_df = pd.DataFrame(results)
            if signal_filter == "All Active Setups":
                res_df = res_df[res_df["Signal"] != "WAIT ⏳"]
            elif "BUY" in signal_filter:
                res_df = res_df[res_df["Signal"].str.contains("BUY")]
            elif "SELL" in signal_filter:
                res_df = res_df[res_df["Signal"].str.contains("SELL")]
            st.dataframe(res_df, use_container_width=True, hide_index=True)

# ==========================================
# TAB 6: TIME MACHINE (10,000x ODDS SIMULATOR) + SMC BACKTESTER
# ==========================================
with tab_bt:
    st.subheader(f"⏳ Time Machine — 10,000x Odds Simulator ({symbol})")
    if df is not None and len(df) > 20:
        cur_p = float(df['Close'].iloc[-1])
        def_dir = "Long" if (not plan or "BUY" in plan['direction']) else "Short"
        def_entry = float(plan['entry']) if plan else round(cur_p, 2)
        def_sl = float(plan['sl']) if plan else round(cur_p * 0.99, 2)
        def_t1 = float(plan['t1']) if plan else round(cur_p * 1.02, 2)

        tm1, tm2, tm3, tm4, tm5 = st.columns(5)
        tm_dir = tm1.selectbox("Direction", ["Long", "Short"], index=0 if def_dir == "Long" else 1)
        tm_entry = tm2.number_input("Entry", value=def_entry, step=1.0, key="tm_e")
        tm_sl = tm3.number_input("Stop Loss", value=def_sl, step=1.0, key="tm_s")
        tm_target = tm4.number_input("Target", value=def_t1, step=1.0, key="tm_t")
        tm_bars = tm5.slider("Horizon (Candles)", 10, 60, 25, 5)

        if st.button("🚀 Run 10,000x Time Machine", type="primary", use_container_width=True):
            sim = run_time_machine(df, tm_entry, tm_sl, tm_target, is_long=(tm_dir == "Long"), n_sims=10000, horizon_bars=tm_bars)
            if sim:
                s1, s2, s3, s4 = st.columns(4)
                s1.metric("🎯 Target First", f"{sim['target_pct']}%")
                s2.metric("🛑 Stop First", f"{sim['stop_pct']}%")
                s3.metric("⏳ Still Open", f"{sim['open_pct']}%")
                s4.metric("Verdict", sim["verdict"])

                sim_fig = go.Figure()
                x_ax = list(range(1, tm_bars + 1))
                for path in sim["sample_paths"]:
                    sim_fig.add_trace(go.Scatter(x=x_ax, y=path, mode="lines", line=dict(color="rgba(129, 140, 248, 0.28)", width=1.2), showlegend=False))
                sim_fig.add_hline(y=tm_target, line_dash="dot", line_color="#34d399", annotation_text=f"TARGET {tm_target}")
                sim_fig.add_hline(y=tm_entry, line_dash="dash", line_color="#60a5fa", annotation_text=f"ENTRY {tm_entry}")
                sim_fig.add_hline(y=tm_sl, line_dash="dot", line_color="#f87171", annotation_text=f"SL {tm_sl}")
                sim_fig.update_layout(
                    template="plotly_dark", height=290, paper_bgcolor="#0e131d", plot_bgcolor="#0e131d",
                    margin=dict(l=10, r=10, t=15, b=10), xaxis=dict(title="Future Candles", gridcolor="#1f2937"),
                    yaxis=dict(gridcolor="#1f2937")
                )
                st.plotly_chart(sim_fig, use_container_width=True, config={"displayModeBar": False})

        st.markdown("---")
        st.subheader(f"📜 Historical SMC Backtest — {symbol} ({interval})")
        bt_df = run_smc_backtest(df, rr1, capital, risk_pct)
        if bt_df.empty:
            st.info("Is period mein koi complete setup nahi mila. Sidebar se Data Period badhayein.")
        else:
            closed = bt_df[bt_df["Result"] != "OPEN ⏳"]
            wins, losses = len(closed[closed["Result"].str.contains("WIN")]), len(closed[closed["Result"].str.contains("LOSS")])
            wr = round((wins / (wins + losses)) * 100, 1) if (wins + losses) > 0 else 0.0
            b1, b2, b3 = st.columns(3)
            b1.metric("Total Setups", len(bt_df))
            b2.metric("Win Rate", f"{wr}%", f"{wins}W / {losses}L")
            b3.metric("Net P&L", f"{curr_sym}{closed['Est. P&L'].sum():,.2f}")
            st.dataframe(bt_df, use_container_width=True, hide_index=True)

# ==========================================
# TAB 7: RISK & EXIT MANAGER
# ==========================================
with tab_risk:
    st.subheader("🛡️ Risk & Partial Exit Manager")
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
# TAB 8: PRO TRADING JOURNAL (LOCAL + CSV)
# ==========================================
with tab_journal:
    with st.expander("➕ Manual Trade Add / CSV Restore", expanded=len(st.session_state.journal) == 0):
        uploaded_csv = st.file_uploader("Purana Journal (CSV) upload karein", type=["csv"])
        if uploaded_csv is not None:
            try:
                st.session_state.journal = pd.read_csv(uploaded_csv).to_dict("records")
                st.success("Journal load ho gaya!")
            except Exception as e:
                st.error(f"Error: {e}")

        with st.form("pro_journal_form", clear_on_submit=True):
            j1, j2, j3 = st.columns(3)
            with j1:
                j_sym = st.text_input("Symbol", value=symbol)
                j_dir = st.selectbox("Direction", ["Long", "Short"])
            with j2:
                j_entry = st.number_input("Entry Price", min_value=0.0, value=0.0, step=1.0)
                j_exit = st.number_input("Exit Price", min_value=0.0, value=0.0, step=1.0)
            with j3:
                j_qty = st.number_input("Qty", min_value=1, value=1, step=1)
                j_fees = st.number_input("Fees", min_value=0.0, value=0.0, step=5.0)
            if st.form_submit_button("✅ Save Trade", use_container_width=True):
                gross = (j_exit - j_entry) * j_qty if j_dir == "Long" else (j_entry - j_exit) * j_qty
                t_obj = {
                    "Date": datetime.now().strftime("%d %b %H:%M"), "Symbol": j_sym.upper(),
                    "Direction": j_dir, "Qty": j_qty, "Entry": round(j_entry, 2),
                    "Exit": round(j_exit, 2), "Fees": round(j_fees, 2), "P&L": round(gross - j_fees, 2)
                }
                st.session_state.journal.append(t_obj)
                st.rerun()

    if st.session_state.journal:
        j_df = pd.DataFrame(st.session_state.journal)
        j_df["P&L"] = pd.to_numeric(j_df["P&L"], errors="coerce").fillna(0.0)
        total_t = len(j_df)
        wins_df, loss_df = j_df[j_df["P&L"] > 0], j_df[j_df["P&L"] < 0]
        win_cnt, loss_cnt = len(wins_df), len(loss_df)
        wr = round((win_cnt / total_t) * 100, 1) if total_t else 0.0
        net_pnl = round(j_df["P&L"].sum(), 2)
        total_fees = round(pd.to_numeric(j_df["Fees"], errors="coerce").fillna(0.0).sum(), 2) if "Fees" in j_df.columns else 0.0

        gross_win, gross_loss = wins_df["P&L"].sum(), abs(loss_df["P&L"].sum())
        pf = round(gross_win / gross_loss, 2) if gross_loss > 0 else (round(gross_win, 2) if gross_win > 0 else 0.0)
        exp = round(net_pnl / total_t, 2) if total_t else 0.0
        avg_w = round(wins_df["P&L"].mean(), 1) if win_cnt else 0.0
        avg_l = round(abs(loss_df["P&L"].mean()), 1) if loss_cnt else 0.0

        long_df, short_df = j_df[j_df["Direction"] == "Long"], j_df[j_df["Direction"] == "Short"]
        long_pnl, short_pnl = round(long_df["P&L"].sum(), 2), round(short_df["P&L"].sum(), 2)

        st.markdown(f"""
        <div class="ob-card-neutral">
            <div class="muted">Net P&L</div>
            <div style="font-size:28px;" class="{'green-txt' if net_pnl>=0 else 'red-txt'}">{curr_sym}{net_pnl:+,.2f}</div>
            <div class="muted">{total_t} trades • {win_cnt} wins • {curr_sym}{total_fees:,.0f} fees</div>
            <div style="display:flex; gap:20px; margin-top:10px; font-size:13px;">
                <div>📈 <b>Long</b> ({len(long_df)}): <span class="{'green-txt' if long_pnl>=0 else 'red-txt'}">{curr_sym}{long_pnl:+,.0f}</span></div>
                <div>📉 <b>Short</b> ({len(short_df)}): <span class="{'green-txt' if short_pnl>=0 else 'red-txt'}">{curr_sym}{short_pnl:+,.0f}</span></div>
            </div>
        </div>""", unsafe_allow_html=True)

        j_df["Cum_PnL"] = j_df["P&L"].cumsum()
        j_df["Drawdown"] = j_df["Cum_PnL"] - j_df["Cum_PnL"].cummax().clip(lower=0)
        eq_fig = go.Figure()
        eq_fig.add_trace(go.Scatter(x=list(range(1, len(j_df)+1)), y=j_df["Cum_PnL"], name="Cumulative P&L", mode="lines", line=dict(color="#818cf8", width=2.5), fill="tozeroy", fillcolor="rgba(129,140,248,0.14)"))
        eq_fig.add_trace(go.Scatter(x=list(range(1, len(j_df)+1)), y=j_df["Drawdown"], name="Drawdown", mode="lines", line=dict(color="#f87171", width=2)))
        eq_fig.update_layout(template="plotly_dark", height=240, paper_bgcolor="#0e131d", plot_bgcolor="#0e131d", margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(title="Trade #", gridcolor="#1f2937"), yaxis=dict(gridcolor="#1f2937"), legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
        st.plotly_chart(eq_fig, use_container_width=True, config={"displayModeBar": False})

        g1, g2 = st.columns(2)
        with g1:
            st.markdown(f'<div class="journal-stat-box"><div class="muted">Win rate</div><div style="font-size:20px;font-weight:700;">{wr}%</div><div class="muted">{win_cnt} of {total_t} trades</div></div><div class="journal-stat-box"><div class="muted">Expectancy</div><div style="font-size:20px;" class="{"green-txt" if exp>=0 else "red-txt"}">{curr_sym}{exp:+,.2f}</div><div class="muted">per trade</div></div>', unsafe_allow_html=True)
        with g2:
            st.markdown(f'<div class="journal-stat-box"><div class="muted">Profit factor</div><div style="font-size:20px;" class="green-txt">{pf}</div><div class="muted">{curr_sym}{gross_win:,.0f} won • {curr_sym}{gross_loss:,.0f} lost</div></div><div class="journal-stat-box"><div class="muted">Avg win / loss</div><div style="font-size:18px;"><span class="green-txt">{curr_sym}{avg_w:,.0f}</span> / <span class="red-txt">{curr_sym}{avg_l:,.0f}</span></div><div class="muted">payoff ratio</div></div>', unsafe_allow_html=True)

        st.markdown("##### 📋 Trade History")
        for row in reversed(st.session_state.journal):
            badge = '<span class="badge-bull">Long</span>' if row.get("Direction") == "Long" else '<span class="badge-bear">Short</span>'
            pnl_v = float(row.get("P&L", 0))
            st.markdown(f"""
            <div class="journal-row">
                <div><b>{row.get('Symbol')}</b> &nbsp;{badge}<div class="muted">{row.get('Date')} • Qty {row.get('Qty')}</div></div>
                <div style="text-align:right;"><div class="{'green-txt' if pnl_v>=0 else 'red-txt'}" style="font-size:15px;">{curr_sym}{pnl_v:+,.2f}</div><div class="muted">{row.get('Entry')} → {row.get('Exit')}</div></div>
            </div>""", unsafe_allow_html=True)

        c_dl, c_clr = st.columns(2)
        c_dl.download_button("⬇️ Download CSV", j_df.to_csv(index=False).encode("utf-8"), file_name=f"journal_{datetime.now().strftime('%Y%m%d')}.csv", mime="text/csv", use_container_width=True)
        if c_clr.button("🗑️ Clear Journal", use_container_width=True):
            st.session_state.journal = []
            st.rerun()
    else:
        st.info("Abhi journal khali hai. Chart, Futures, ya Liquidity Map tab se 1-Click Paper Trade karo!")

# ==========================================
# TAB 9: LIVE MARKET NEWS
# ==========================================
with tab_news:
    st.subheader("📰 Live Market & Crypto News")
    news_options = [f"Active Chart ({symbol})", "RELIANCE.NS", "HDFCBANK.NS", "TCS.NS", "INFY.NS", "BTC-USD", "ETH-USD", "SOL-USD"]
    n_choice = st.selectbox("News ke liye Symbol select karein:", news_options)
    news_sym = symbol if n_choice.startswith("Active Chart") else n_choice

    with st.spinner(f"{news_sym} ki latest news load ho rahi hai..."):
        news_items = get_stock_news(news_sym)

    if not news_items:
        st.info(f"**{news_sym}** ke liye abhi koi recent news nahi mili. Upar dropdown se `RELIANCE.NS` ya `BTC-USD` try karein.")
    else:
        for n in news_items:
            date_txt = f" • {n['date']}" if n["date"] else ""
            st.markdown(f"""
            <div class="news-card">
                <a href="{n['link']}" target="_blank">{n['title']} ↗</a>
                <div class="muted" style="margin-top:6px;">{n['publisher']}{date_txt}</div>
            </div>
            """, unsafe_allow_html=True)
