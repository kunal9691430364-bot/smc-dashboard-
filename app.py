import streamlit as st
import yfinance as yf
import pandas as pd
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

# --- CUSTOM DARK NEON CSS ---
st.markdown("""
<style>
    .stApp {
        background-color: #090c12;
        color: #e6edf3;
    }
    section[data-testid="stSidebar"] {
        background-color: #0d111a;
        border-right: 1px solid #1f2937;
    }
    /* Custom Neon Cards */
    .ob-card-bull {
        background: linear-gradient(145deg, #0b1915 0%, #0d131a 100%);
        border: 1px solid rgba(16, 185, 129, 0.45);
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 12px;
        box-shadow: 0 0 18px rgba(16, 185, 129, 0.08);
    }
    .ob-card-bear {
        background: linear-gradient(145deg, #1b0e14 0%, #0d131a 100%);
        border: 1px solid rgba(239, 68, 68, 0.45);
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 12px;
        box-shadow: 0 0 18px rgba(239, 68, 68, 0.08);
    }
    .ob-card-neutral {
        background: #111622;
        border: 1px solid #1f2937;
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 12px;
    }
    .badge-bull {
        background: rgba(16, 185, 129, 0.2);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.5);
        padding: 3px 10px;
        border-radius: 6px;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.5px;
    }
    .badge-bear {
        background: rgba(239, 68, 68, 0.2);
        color: #f87171;
        border: 1px solid rgba(239, 68, 68, 0.5);
        padding: 3px 10px;
        border-radius: 6px;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.5px;
    }
    .badge-tag {
        background: #1e293b;
        color: #94a3b8;
        padding: 3px 8px;
        border-radius: 5px;
        font-size: 10px;
        font-weight: 600;
        margin-left: 6px;
    }
    .journal-stat-box {
        background: #111622;
        border: 1px solid #1e293b;
        border-radius: 12px;
        padding: 14px;
        margin-bottom: 10px;
    }
    .journal-row {
        background: #111622;
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 10px 14px;
        margin-bottom: 8px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .muted { color: #8b949e; font-size: 12px; }
    .green-txt { color: #34d399; font-weight: 700; }
    .red-txt { color: #f87171; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

INDIAN_WATCHLIST = [
    "^NSEI", "^NSEBANK", "^BSESN",
    "RELIANCE.NS", "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS",
    "INFY.NS", "TCS.NS", "BHARTIARTL.NS", "ITC.NS",
    "LT.NS", "AXISBANK.NS", "KOTAKBANK.NS", "TATAMOTORS.NS",
    "M&M.NS", "SUNPHARMA.NS", "BAJFINANCE.NS"
]

CRYPTO_WATCHLIST = [
    "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD", "ADA-USD"
]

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
    if hr < 12:
        return "Good morning"
    elif hr < 17:
        return "Good afternoon"
    return "Good evening"

# --- TELEGRAM ALERT FUNCTION ---
def send_telegram_alert(bot_token, chat_id, message):
    if not bot_token or not chat_id:
        return False, "Bot Token ya Chat ID missing hai."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message, "parse_mode": "Markdown"}
    try:
        res = requests.post(url, json=payload, timeout=10)
        if res.status_code == 200:
            return True, "Alert sent!"
        return False, f"Error {res.status_code}: {res.text}"
    except Exception as e:
        return False, str(e)

# 1. Data Fetching + Indicators
@st.cache_data(ttl=60)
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
        return df
    except Exception:
        return None

@st.cache_data(ttl=300)
def get_sector_flow_data():
    flow_series = {}
    summary = []
    for name, sym in NSE_SECTORS.items():
        sdf = get_market_data(sym, "5d", "15m")
        if sdf is not None and len(sdf) > 5:
            base = float(sdf['Close'].iloc[0])
            pct_series = ((sdf['Close'] - base) / base) * 100
            last_pct = round(float(pct_series.iloc[-1]), 2)
            flow_series[name] = (sdf['Time'].tail(40), pct_series.tail(40))
            summary.append({
                "Sector": name,
                "Symbol": sym,
                "Change (%)": last_pct,
                "Price": round(float(sdf['Close'].iloc[-1]), 2)
            })
    summary.sort(key=lambda x: x["Change (%)"], reverse=True)
    return flow_series, summary

@st.cache_data(ttl=300)
def get_mtf_trends(symbol):
    trends = {}
    for label, pd_val, int_val in [("1H Trend", "1mo", "1h"), ("1D Trend", "6mo", "1d")]:
        t_df = get_market_data(symbol, pd_val, int_val)
        if t_df is not None and len(t_df) > 10:
            last_c = float(t_df['Close'].iloc[-1])
            last_e = float(t_df['EMA50'].iloc[-1])
            trends[label] = "BULLISH 🟢" if last_c > last_e else "BEARISH 🔴"
        else:
            trends[label] = "N/A"
    return trends

# 2. SMC Detection Functions
def detect_fvg(df, max_fvgs=4):
    fvgs = []
    for i in range(2, len(df)):
        if df['Low'].iloc[i] > df['High'].iloc[i-2]:
            fvgs.append({'Type': 'Bullish FVG', 'Time': df['Time'].iloc[i-1], 'Top': round(float(df['Low'].iloc[i]), 2), 'Bottom': round(float(df['High'].iloc[i-2]), 2)})
        elif df['High'].iloc[i] < df['Low'].iloc[i-2]:
            fvgs.append({'Type': 'Bearish FVG', 'Time': df['Time'].iloc[i-1], 'Top': round(float(df['Low'].iloc[i-2]), 2), 'Bottom': round(float(df['High'].iloc[i]), 2)})
    return fvgs[-max_fvgs:]

def detect_order_blocks(df, max_obs=3):
    obs = []
    for i in range(2, len(df) - 1):
        curr = df.iloc[i]
        nxt = df.iloc[i+1]
        if curr['Close'] < curr['Open'] and nxt['Close'] > nxt['Open']:
            if nxt['Close'] > curr['High'] and (nxt['Close'] - nxt['Open']) > 1.5 * (curr['Open'] - curr['Close']):
                obs.append({'Type': 'Bullish OB', 'Time': curr['Time'], 'High': round(float(curr['High']), 2), 'Low': round(float(curr['Low']), 2), 'Idx': i})
        elif curr['Close'] > curr['Open'] and nxt['Close'] < nxt['Open']:
            if nxt['Close'] < curr['Low'] and (nxt['Open'] - nxt['Close']) > 1.5 * (curr['Close'] - curr['Open']):
                obs.append({'Type': 'Bearish OB', 'Time': curr['Time'], 'High': round(float(curr['High']), 2), 'Low': round(float(curr['Low']), 2), 'Idx': i})
    return obs[-max_obs:]

def detect_structure(df, swing_len=3, max_events=5):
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
            color = "#00FFAA" if label == "CHoCH" else "#00BFFF"
            events.append({"Label": label, "Dir": "up", "Start_Time": last_sh_time, "Break_Time": c_time, "Level": round(last_sh, 2), "Color": color})
            structure_trend, sh_broken = "bullish", True
        elif last_sl is not None and not sl_broken and c_close < last_sl:
            label = "CHoCH" if structure_trend == "bullish" else "BOS"
            color = "#FF3366" if label == "CHoCH" else "#FF8C00"
            events.append({"Label": label, "Dir": "down", "Start_Time": last_sl_time, "Break_Time": c_time, "Level": round(last_sl, 2), "Color": color})
            structure_trend, sl_broken = "bearish", True
    return events[-max_events:]

def generate_trade_plan(df, obs, capital, risk_pct, rr1, rr2, use_conf_filter=False):
    last_price = float(df['Close'].iloc[-1])
    last_ema = float(df['EMA50'].iloc[-1])
    last_rsi = round(float(df['RSI'].iloc[-1]), 1)
    last_vol = float(df['Volume'].iloc[-1])
    vol_ma = float(df['Vol_MA20'].iloc[-1])
    trend = "BULLISH 🟢" if last_price > last_ema else "BEARISH 🔴"

    if not obs:
        return None, last_price, trend, last_rsi, "Koi strong Order Block detect nahi hua."

    latest_ob = obs[-1]
    if latest_ob['Type'] == 'Bullish OB' and last_price > last_ema:
        if use_conf_filter:
            if not ((50 <= last_rsi <= 75) and (True if vol_ma == 0 else last_vol >= vol_ma * 0.9)):
                return None, last_price, trend, last_rsi, f"Filter Wait: RSI ({last_rsi}) ya Volume pending."
        entry = latest_ob['High']
        sl = round(latest_ob['Low'] * 0.999, 2)
        risk_per_unit = entry - sl
        t1 = round(entry + (risk_per_unit * rr1), 2)
        t2 = round(entry + (risk_per_unit * rr2), 2)
        direction = "BUY / LONG 🟢"
    elif latest_ob['Type'] == 'Bearish OB' and last_price < last_ema:
        if use_conf_filter:
            if not ((25 <= last_rsi <= 50) and (True if vol_ma == 0 else last_vol >= vol_ma * 0.9)):
                return None, last_price, trend, last_rsi, f"Filter Wait: RSI ({last_rsi}) ya Volume pending."
        entry = latest_ob['Low']
        sl = round(latest_ob['High'] * 1.001, 2)
        risk_per_unit = sl - entry
        t1 = round(entry - (risk_per_unit * rr1), 2)
        t2 = round(entry - (risk_per_unit * rr2), 2)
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
    trades = []
    obs = detect_order_blocks(df, max_obs=100)
    risk_amt = capital * (risk_pct / 100)
    for ob in obs:
        idx = ob['Idx']
        if idx + 2 >= len(df):
            continue
        candle_close, candle_ema = float(df['Close'].iloc[idx + 1]), float(df['EMA50'].iloc[idx + 1])
        if ob['Type'] == 'Bullish OB' and candle_close > candle_ema:
            direction, entry, sl = "BUY 🟢", ob['High'], round(ob['Low'] * 0.999, 2)
            risk_pts = entry - sl
            if risk_pts <= 0:
                continue
            target = round(entry + risk_pts * rr_target, 2)
        elif ob['Type'] == 'Bearish OB' and candle_close < candle_ema:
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

def make_mini_sparkline(df, is_bull=True):
    sub = df.tail(30)
    color = "#34d399" if is_bull else "#f87171"
    fill = "rgba(52, 211, 153, 0.12)" if is_bull else "rgba(248, 113, 113, 0.12)"
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=list(range(len(sub))), y=sub['Close'],
        mode='lines', line=dict(color=color, width=2),
        fill='tozeroy', fillcolor=fill
    ))
    fig.update_layout(
        template="plotly_dark", height=95,
        margin=dict(l=0, r=0, t=5, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        showlegend=False
    )
    return fig

# --- SIDEBAR CONTROLS ---
st.sidebar.title("⚙️ OrderBlock Controls")
col_tf, col_pd = st.sidebar.columns(2)
with col_tf:
    interval = st.selectbox("Timeframe", ["5m", "15m", "30m", "1h", "1d"], index=1)
with col_pd:
    period_options = ["1d", "5d", "1mo"] if interval in ["5m", "15m", "30m"] else ["1mo", "3mo", "6mo", "1y"]
    period = st.selectbox("Data Period", period_options, index=1 if len(period_options) > 1 else 0)

chart_candles = st.sidebar.slider("Chart Zoom (Candles)", 30, 150, 65, 5)
enable_auto_refresh = st.sidebar.toggle("🔄 Auto-Refresh", value=False)
refresh_min = st.sidebar.selectbox("Refresh Interval", [1, 3, 5], index=0, format_func=lambda x: f"Har {x} min")
refresh_sec = refresh_min * 60 if enable_auto_refresh else None

st.sidebar.markdown("---")
use_conf_filter = st.sidebar.checkbox("⚡ RSI + Volume Filter", value=False)
capital = st.sidebar.number_input("Trading Capital", min_value=5000, value=100000, step=5000)
risk_pct = st.sidebar.slider("Risk per Trade (%)", 0.5, 5.0, 1.0, 0.5)
rr1 = st.sidebar.number_input("Target 1 (R:R)", min_value=1.0, value=2.0, step=0.5)
rr2 = st.sidebar.number_input("Target 2 (R:R)", min_value=1.5, value=3.0, step=0.5)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 Telegram Alerts")
tg_token = st.sidebar.text_input("Bot Token", type="password")
tg_chat_id = st.sidebar.text_input("Chat ID")
only_ob_fvg = st.sidebar.checkbox("Sirf High-Prob (OB + FVG)", value=True)

if st.sidebar.button("🔔 Test Telegram", use_container_width=True):
    ok, msg = send_telegram_alert(tg_token, tg_chat_id, "✅ *OrderBlock Pro Bot Connected!*")
    st.sidebar.success("Sent!") if ok else st.sidebar.error(msg)

if st.sidebar.button("🔄 Refresh Data", use_container_width=True):
    st.cache_data.clear()

# --- TOP HEADER ---
st.markdown(f"""
<div style="display:flex; justify-content:space-between; align-items:center; padding-bottom:10px; border-bottom:1px solid #1f2937; margin-bottom:15px;">
    <div>
        <div style="font-size:22px; font-weight:800; letter-spacing:-0.5px;">⚡ OrderBlock <span style="color:#818cf8;">Pro</span></div>
        <div class="muted">{get_greeting()}, Kunal • NSE / BSE / Crypto Terminal</div>
    </div>
    <div style="background:linear-gradient(90deg,#6366f1,#8b5cf6); color:white; padding:6px 14px; border-radius:20px; font-size:12px; font-weight:700;">
        ● LIVE
    </div>
</div>
""", unsafe_allow_html=True)

tab_home, tab_chart, tab_scan, tab_bt, tab_risk, tab_journal = st.tabs([
    "🔥 Market & Flow",
    "📊 Chart",
    "🔍 Scanner",
    "⏳ Backtest",
    "🛡️ Risk",
    "📓 Journal"
])

symbol_map = {
    "Bank Nifty (^NSEBANK)": "^NSEBANK",
    "Nifty 50 (^NSEI)": "^NSEI",
    "Sensex (^BSESN)": "^BSESN",
    "Bitcoin 24/7 (BTC-USD)": "BTC-USD",
    "Ethereum 24/7 (ETH-USD)": "ETH-USD",
    "Solana 24/7 (SOL-USD)": "SOL-USD"
}

# ==========================================
# TAB 1: MARKET & SECTOR FLOW (ORDERBLOCK HOME)
# ==========================================
with tab_home:
    st.markdown("#### 🌊 SECTOR FLOW (5D Normalized %)")
    with st.spinner("NSE Sectors load ho rahe hain..."):
        flow_series, sector_summary = get_sector_flow_data()

    if flow_series:
        s_fig = go.Figure()
        for sec_name, (t_vals, p_vals) in flow_series.items():
            last_v = float(p_vals.iloc[-1])
            line_col = "#34d399" if last_v >= 0 else "#f87171"
            s_fig.add_trace(go.Scatter(
                x=list(range(len(p_vals))), y=p_vals,
                mode='lines', name=f"{sec_name} ({last_v:+.2f}%)",
                line=dict(color=line_col, width=2)
            ))
        s_fig.add_hline(y=0, line_dash="dot", line_color="#475569")
        s_fig.update_layout(
            template="plotly_dark", height=260,
            paper_bgcolor="#0e131d", plot_bgcolor="#0e131d",
            margin=dict(l=10, r=10, t=10, b=10),
            xaxis=dict(visible=False),
            yaxis=dict(ticksuffix="%", gridcolor="#1f2937"),
            legend=dict(orientation="h", yanchor="top", y=-0.05, font=dict(size=10))
        )
        st.plotly_chart(s_fig, use_container_width=True)

        # Strongest & Weakest Cards
        c_str, c_weak = st.columns(2)
        with c_str:
            st.markdown("##### 📈 STRONGEST SECTORS")
            for sec in sector_summary[:3]:
                st.markdown(f"""
                <div class="ob-card-bull">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <div><b>{sec['Sector']}</b> <span class="badge-tag">BROAD</span></div>
                        <div class="green-txt">{sec['Change (%)']:+.2f}%</div>
                    </div>
                    <div class="muted" style="margin-top:4px;">LTP: ₹{sec['Price']:,.2f}</div>
                </div>
                """, unsafe_allow_html=True)
        with c_weak:
            st.markdown("##### 📉 WEAKEST SECTORS")
            for sec in reversed(sector_summary[-3:]):
                st.markdown(f"""
                <div class="ob-card-bear">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <div><b>{sec['Sector']}</b> <span class="badge-tag">BROAD</span></div>
                        <div class="red-txt">{sec['Change (%)']:+.2f}%</div>
                    </div>
                    <div class="muted" style="margin-top:4px;">LTP: ₹{sec['Price']:,.2f}</div>
                </div>
                """, unsafe_allow_html=True)
    else:
        st.info("Sector flow data abhi available nahi hai.")

    st.markdown("---")
    st.markdown("#### 🎯 TOP BULLISH & BEARISH SETUP CARDS")
    if st.button("⚡ Scan Top Setups (Cards View)", type="primary", use_container_width=True):
        bull_cards, bear_cards = [], []
        prog = st.progress(0)
        quick_list = INDIAN_WATCHLIST[:12] + ["BTC-USD", "ETH-USD"]
        for i, sym in enumerate(quick_list):
            q_df = get_market_data(sym, period, interval)
            if q_df is not None and len(q_df) > 15:
                q_obs = detect_order_blocks(q_df)
                q_plan, q_price, q_trend, q_rsi, _ = generate_trade_plan(q_df, q_obs, capital, risk_pct, rr1, rr2)
                if q_plan:
                    card_obj = {"sym": sym, "price": q_price, "rsi": q_rsi, "plan": q_plan, "df": q_df}
                    if "BUY" in q_plan['direction']:
                        bull_cards.append(card_obj)
                    else:
                        bear_cards.append(card_obj)
            prog.progress((i + 1) / len(quick_list))
        prog.empty()

        cb1, cb2 = st.columns(2)
        with cb1:
            st.markdown("##### 🟢 TOP BULLISH")
            if not bull_cards:
                st.caption("Abhi koi active Bullish OB setup nahi mila.")
            for item in bull_cards[:4]:
                cs = get_currency(item['sym'])
                p = item['plan']
                st.markdown(f"""
                <div class="ob-card-bull">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <div><span class="badge-bull">BULLISH</span> <span class="badge-tag">MOMENTUM</span></div>
                        <div style="font-size:16px; font-weight:800;">{item['sym']}</div>
                    </div>
                    <div style="display:flex; justify-content:space-between; margin-top:10px; font-size:12px;">
                        <div><span class="muted">OB ZONE</span><br><b>{cs}{p['ob_low']} - {cs}{p['ob_high']}</b></div>
                        <div><span class="muted">SL (S1)</span><br><b class="red-txt">{cs}{p['sl']}</b></div>
                        <div><span class="muted">TARGET (R1)</span><br><b class="green-txt">{cs}{p['t1']}</b></div>
                        <div><span class="muted">R:R</span><br><b>1:{rr1}</b></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                st.plotly_chart(make_mini_sparkline(item['df'], is_bull=True), use_container_width=True, key=f"spark_b_{item['sym']}")

        with cb2:
            st.markdown("##### 🔴 TOP BEARISH")
            if not bear_cards:
                st.caption("Abhi koi active Bearish OB setup nahi mila.")
            for item in bear_cards[:4]:
                cs = get_currency(item['sym'])
                p = item['plan']
                st.markdown(f"""
                <div class="ob-card-bear">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <div><span class="badge-bear">BEARISH</span> <span class="badge-tag">PRESSURE</span></div>
                        <div style="font-size:16px; font-weight:800;">{item['sym']}</div>
                    </div>
                    <div style="display:flex; justify-content:space-between; margin-top:10px; font-size:12px;">
                        <div><span class="muted">OB ZONE</span><br><b>{cs}{p['ob_low']} - {cs}{p['ob_high']}</b></div>
                        <div><span class="muted">SL (R1)</span><br><b class="red-txt">{cs}{p['sl']}</b></div>
                        <div><span class="muted">TARGET (S1)</span><br><b class="green-txt">{cs}{p['t1']}</b></div>
                        <div><span class="muted">R:R</span><br><b>1:{rr1}</b></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                st.plotly_chart(make_mini_sparkline(item['df'], is_bull=False), use_container_width=True, key=f"spark_s_{item['sym']}")

# ==========================================
# TAB 2: SINGLE CHART ANALYZER
# ==========================================
with tab_chart:
    c1, c2, c3, c4, c5 = st.columns([2, 1, 1, 1, 1])
    with c1:
        market_choice = st.selectbox("Market / Stock / Crypto", list(symbol_map.keys()) + ["Custom Symbol"])
    with c2:
        show_ob = st.checkbox("Order Blocks", value=True)
    with c3:
        show_fvg = st.checkbox("FVG", value=True)
    with c4:
        show_bos = st.checkbox("BOS / CHoCH", value=True)
    with c5:
        show_ema = st.checkbox("50 EMA", value=True)

    if market_choice == "Custom Symbol":
        symbol = st.text_input("Symbol (e.g. RELIANCE.NS / XRP-USD)", value="RELIANCE.NS").strip().upper()
    else:
        symbol = symbol_map[market_choice]

    curr_sym = get_currency(symbol)

    def render_live_chart():
        live_df = get_market_data(symbol, period, interval)
        if live_df is None:
            st.error("Data fetch nahi ho paya.")
            return None, None

        fvgs = detect_fvg(live_df)
        obs = detect_order_blocks(live_df)
        struct_events = detect_structure(live_df)
        live_plan, last_price, trend, last_rsi, wait_msg = generate_trade_plan(
            live_df, obs, capital, risk_pct, rr1, rr2, use_conf_filter=use_conf_filter
        )
        mtf = get_mtf_trends(symbol)

        m1, m2, m3, m4 = st.columns(4)
        prev_close = float(live_df['Close'].iloc[-2]) if len(live_df) > 1 else last_price
        m1.metric("Price", f"{curr_sym}{last_price:,.2f}", f"{last_price - prev_close:+.2f}")
        m2.metric(f"{interval} Trend", trend)
        m3.metric("RSI (14)", f"{last_rsi}")
        m4.metric("Signal", live_plan['direction'] if live_plan else "WAIT ⏳")

        st.caption(f"📊 **1H:** {mtf.get('1H Trend')}  |  📅 **1D:** {mtf.get('1D Trend')}  |  🕒 {datetime.now().strftime('%H:%M:%S')}")

        if live_plan:
            col_b1, col_b2 = st.columns([4, 1])
            with col_b1:
                st.success(f"**{live_plan['ob_type']}:** Entry `{curr_sym}{live_plan['entry']}` | SL `{curr_sym}{live_plan['sl']}` | T1 `{curr_sym}{live_plan['t1']}` | T2 `{curr_sym}{live_plan['t2']}` | Qty `{live_plan['qty']}`")
            with col_b2:
                if st.button("📲 Telegram", use_container_width=True):
                    msg = f"🚨 *{symbol}* ({interval})\nSignal: {live_plan['direction']}\nEntry: {curr_sym}{live_plan['entry']}\nSL: {curr_sym}{live_plan['sl']}\nT1: {curr_sym}{live_plan['t1']} | T2: {curr_sym}{live_plan['t2']}"
                    ok, res = send_telegram_alert(tg_token, tg_chat_id, msg)
                    st.toast("Sent!" if ok else res)
        else:
            st.warning(f"⏳ {wait_msg}")

        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        live_df['Time_Str'] = pd.to_datetime(live_df['Time']).dt.strftime(time_fmt)
        time_to_str = dict(zip(live_df['Time'], live_df['Time_Str']))

        plot_df = live_df.tail(chart_candles).copy()
        valid_times = set(plot_df['Time_Str'])
        first_t, last_t = plot_df['Time_Str'].iloc[0], plot_df['Time_Str'].iloc[-1]

        fig = go.Figure(data=[go.Candlestick(
            x=plot_df['Time_Str'], open=plot_df['Open'], high=plot_df['High'],
            low=plot_df['Low'], close=plot_df['Close'], name='Price',
            increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
        )])

        if show_ema:
            fig.add_trace(go.Scatter(x=plot_df['Time_Str'], y=plot_df['EMA50'], line=dict(color='orange', width=1.5), name='50 EMA'))
        if show_fvg:
            for fvg in fvgs:
                x0 = time_to_str.get(fvg['Time'], first_t)
                if x0 not in valid_times:
                    x0 = first_t
                color = "rgba(0, 255, 100, 0.14)" if "Bullish" in fvg['Type'] else "rgba(255, 50, 50, 0.14)"
                fig.add_shape(type="rect", x0=x0, y0=fvg['Bottom'], x1=last_t, y1=fvg['Top'], fillcolor=color, line_width=0)
        if show_ob:
            for ob in obs:
                x0 = time_to_str.get(ob['Time'], first_t)
                if x0 not in valid_times:
                    x0 = first_t
                fill = "rgba(0, 150, 255, 0.22)" if "Bullish" in ob['Type'] else "rgba(255, 120, 0, 0.22)"
                border = "deepskyblue" if "Bullish" in ob['Type'] else "orangered"
                fig.add_shape(type="rect", x0=x0, y0=ob['Low'], x1=last_t, y1=ob['High'], fillcolor=fill, line=dict(color=border, width=1.2))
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
        if live_plan:
            fig.add_hline(y=live_plan['entry'], line_dash="dash", line_color="#00BFFF", annotation_text=f"ENTRY {live_plan['entry']}", annotation_position="top right", annotation_font_size=10)
            fig.add_hline(y=live_plan['sl'], line_dash="dash", line_color="#FF4B4B", annotation_text=f"SL {live_plan['sl']}", annotation_position="bottom right", annotation_font_size=10)
            fig.add_hline(y=live_plan['t1'], line_dash="dot", line_color="#00FF7F", annotation_text=f"T1 {live_plan['t1']}", annotation_position="top right", annotation_font_size=10)
            fig.add_hline(y=live_plan['t2'], line_dash="dot", line_color="#32CD32", annotation_text=f"T2 {live_plan['t2']}", annotation_position="top right", annotation_font_size=10)

        fig.update_layout(
            template="plotly_dark", paper_bgcolor="#090c12", plot_bgcolor="#0e131d",
            xaxis_type="category", xaxis=dict(nticks=6, showgrid=False), yaxis=dict(side="right"),
            xaxis_rangeslider_visible=False, height=520, margin=dict(l=10, r=10, t=20, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0)
        )
        st.plotly_chart(fig, use_container_width=True)
        return live_df, live_plan

    if enable_auto_refresh and hasattr(st, "fragment"):
        @st.fragment(run_every=refresh_sec)
        def auto_chart_wrapper():
            render_live_chart()
        auto_chart_wrapper()
        df = get_market_data(symbol, period, interval)
        plan = generate_trade_plan(df, detect_order_blocks(df), capital, risk_pct, rr1, rr2, use_conf_filter)[0] if df is not None else None
    else:
        df, plan = render_live_chart()

# ==========================================
# TAB 3: MULTI-MARKET SCANNER
# ==========================================
with tab_scan:
    st.subheader(f"🔍 Multi-Market SMC Scanner ({interval})")
    scan_market = st.radio("Watchlist:", ["🇮🇳 NSE/BSE", "🪙 24/7 Crypto", "🌍 All"], horizontal=True)
    base_list = INDIAN_WATCHLIST if "NSE" in scan_market else (CRYPTO_WATCHLIST if "Crypto" in scan_market else INDIAN_WATCHLIST + CRYPTO_WATCHLIST)
    selected_stocks = st.multiselect("Symbols:", options=base_list, default=base_list)
    signal_filter = st.selectbox("Filter", ["All Active Setups", "BUY / LONG Only", "SELL / SHORT Only", "Show All"])
    auto_send_tg = st.checkbox("📲 Auto-send Telegram Alerts", value=False)

    if st.button("🚀 Run Scan", type="primary", use_container_width=True):
        results, alerts_sent = [], 0
        prog = st.progress(0)
        for idx, sym in enumerate(selected_stocks):
            s_df = get_market_data(sym, period, interval)
            c_sym = get_currency(sym)
            if s_df is not None and len(s_df) > 10:
                s_fvgs, s_obs = detect_fvg(s_df), detect_order_blocks(s_df)
                s_plan, s_price, s_trend, s_rsi, _ = generate_trade_plan(s_df, s_obs, capital, risk_pct, rr1, rr2, use_conf_filter)
                has_fvg = bool(s_plan and s_fvgs and (("BUY" in s_plan['direction'] and "Bullish" in s_fvgs[-1]['Type']) or ("SELL" in s_plan['direction'] and "Bearish" in s_fvgs[-1]['Type'])))
                if auto_send_tg and s_plan and (has_fvg if only_ob_fvg else True):
                    ok, _ = send_telegram_alert(tg_token, tg_chat_id, f"🚨 *{sym}* ({interval})\n{s_plan['direction']} | Entry {c_sym}{s_plan['entry']} | SL {c_sym}{s_plan['sl']} | T1 {c_sym}{s_plan['t1']}")
                    if ok:
                        alerts_sent += 1
                results.append({
                    "Symbol": sym, "Price": f"{c_sym}{round(s_price, 2)}", "RSI": s_rsi,
                    "Signal": s_plan['direction'] if s_plan else "WAIT ⏳",
                    "Confluence": "YES 🔥" if has_fvg else "No",
                    "Entry": s_plan['entry'] if s_plan else None,
                    "SL": s_plan['sl'] if s_plan else None,
                    "T1": s_plan['t1'] if s_plan else None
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
# TAB 4: BACKTESTER
# ==========================================
with tab_bt:
    st.subheader(f"⏳ SMC Backtester — {symbol} ({interval})")
    if df is not None and len(df) > 20:
        bt_df = run_smc_backtest(df, rr1, capital, risk_pct)
        if bt_df.empty:
            st.info("Is period mein koi complete setup nahi mila. Sidebar se Data Period badhayein.")
        else:
            closed = bt_df[bt_df["Result"] != "OPEN ⏳"]
            wins = len(closed[closed["Result"].str.contains("WIN")])
            losses = len(closed[closed["Result"].str.contains("LOSS")])
            wr = round((wins / (wins + losses)) * 100, 1) if (wins + losses) > 0 else 0.0
            b1, b2, b3 = st.columns(3)
            b1.metric("Total Setups", len(bt_df))
            b2.metric("Win Rate", f"{wr}%", f"{wins}W / {losses}L")
            b3.metric("Net P&L", f"{curr_sym}{closed['Est. P&L'].sum():,.2f}")
            st.dataframe(bt_df, use_container_width=True, hide_index=True)

# ==========================================
# TAB 5: RISK & EXIT MANAGER
# ==========================================
with tab_risk:
    st.subheader("🛡️ Risk & Partial Exit Manager")
    col_r1, col_r2 = st.columns(2)
    with col_r1:
        daily_limit_pct = st.slider("Max Daily Loss (%)", 1.0, 10.0, 3.0, 0.5)
        loss_today = st.number_input(f"Aaj ka Loss ({curr_sym})", min_value=0.0, value=0.0, step=500.0)
        rem = capital * (daily_limit_pct / 100) - loss_today
        st.error("🛑 STOP TRADING! Daily limit hit.") if rem <= 0 else st.success(f"✅ Safe! Remaining risk budget: {curr_sym}{rem:,.0f}")
    with col_r2:
        e_p = st.number_input("Entry", value=float(plan['entry']) if plan else 1000.0)
        s_p = st.number_input("SL", value=float(plan['sl']) if plan else 980.0)
        t_q = st.number_input("Qty", min_value=1, value=int(plan['qty']) if plan and plan['qty'] > 0 else 50)
        rps = abs(e_p - s_p)
        is_l = e_p >= s_p
        t1_p = round(e_p + rps * rr1, 2) if is_l else round(e_p - rps * rr1, 2)
        t2_p = round(e_p + rps * rr2, 2) if is_l else round(e_p - rps * rr2, 2)
        st.info(f"**T1 ({curr_sym}{t1_p}):** 50% Book ({t_q//2} qty) → SL to Entry\n\n**T2 ({curr_sym}{t2_p}):** Exit rest ({t_q - t_q//2} qty)")

# ==========================================
# TAB 6: PRO TRADING JOURNAL (SCREENSHOT STYLE)
# ==========================================
with tab_journal:
    if "journal" not in st.session_state:
        st.session_state.journal = []

    with st.expander("➕ Naya Trade Add Karein / CSV Load Karein", expanded=len(st.session_state.journal) == 0):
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
                j_fees = st.number_input("Fees & Charges", min_value=0.0, value=0.0, step=5.0)
            if st.form_submit_button("✅ Save Trade", use_container_width=True):
                gross = (j_exit - j_entry) * j_qty if j_dir == "Long" else (j_entry - j_exit) * j_qty
                net = round(gross - j_fees, 2)
                st.session_state.journal.append({
                    "Date": datetime.now().strftime("%d %b %H:%M"),
                    "Symbol": j_sym.upper(),
                    "Direction": j_dir,
                    "Qty": j_qty,
                    "Entry": round(j_entry, 2),
                    "Exit": round(j_exit, 2),
                    "Fees": round(j_fees, 2),
                    "P&L": net
                })
                st.rerun()

    if st.session_state.journal:
        j_df = pd.DataFrame(st.session_state.journal)
        total_t = len(j_df)
        wins_df = j_df[j_df["P&L"] > 0]
        loss_df = j_df[j_df["P&L"] < 0]
        win_cnt, loss_cnt = len(wins_df), len(loss_df)
        wr = round((win_cnt / total_t) * 100, 1) if total_t else 0.0
        net_pnl = round(j_df["P&L"].sum(), 2)
        total_fees = round(j_df["Fees"].sum(), 2) if "Fees" in j_df.columns else 0.0

        gross_win = wins_df["P&L"].sum()
        gross_loss = abs(loss_df["P&L"].sum())
        profit_factor = round(gross_win / gross_loss, 2) if gross_loss > 0 else (round(gross_win, 2) if gross_win > 0 else 0.0)
        expectancy = round(net_pnl / total_t, 2) if total_t else 0.0
        avg_win = round(wins_df["P&L"].mean(), 1) if win_cnt else 0.0
        avg_loss = round(abs(loss_df["P&L"].mean()), 1) if loss_cnt else 0.0

        long_df = j_df[j_df["Direction"] == "Long"]
        short_df = j_df[j_df["Direction"] == "Short"]
        long_pnl = round(long_df["P&L"].sum(), 2)
        short_pnl = round(short_df["P&L"].sum(), 2)

        pnl_cls = "green-txt" if net_pnl >= 0 else "red-txt"
        st.markdown(f"""
        <div class="ob-card-neutral">
            <div class="muted">Net P&L</div>
            <div style="font-size:28px;" class="{pnl_cls}">{curr_sym}{net_pnl:+,.2f}</div>
            <div class="muted" style="margin-top:4px;">{total_t} trades • {win_cnt} wins • {curr_sym}{total_fees:,.0f} fees</div>
            <div style="display:flex; gap:20px; margin-top:12px; font-size:13px;">
                <div>📈 <b>Long</b> ({len(long_df)}): <span class="{'green-txt' if long_pnl>=0 else 'red-txt'}">{curr_sym}{long_pnl:+,.0f}</span></div>
                <div>📉 <b>Short</b> ({len(short_df)}): <span class="{'green-txt' if short_pnl>=0 else 'red-txt'}">{curr_sym}{short_pnl:+,.0f}</span></div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Cumulative P&L vs Drawdown Chart
        j_df["Cum_PnL"] = j_df["P&L"].cumsum()
        j_df["Peak"] = j_df["Cum_PnL"].cummax().clip(lower=0)
        j_df["Drawdown"] = j_df["Cum_PnL"] - j_df["Peak"]

        eq_fig = go.Figure()
        eq_fig.add_trace(go.Scatter(
            x=list(range(1, len(j_df) + 1)), y=j_df["Cum_PnL"],
            name="Cumulative P&L", mode="lines",
            line=dict(color="#818cf8", width=2.5),
            fill="tozeroy", fillcolor="rgba(129, 140, 248, 0.14)"
        ))
        eq_fig.add_trace(go.Scatter(
            x=list(range(1, len(j_df) + 1)), y=j_df["Drawdown"],
            name="Drawdown", mode="lines",
            line=dict(color="#f87171", width=2)
        ))
        eq_fig.update_layout(
            template="plotly_dark", height=250,
            paper_bgcolor="#0e131d", plot_bgcolor="#0e131d",
            margin=dict(l=10, r=10, t=10, b=10),
            xaxis=dict(title="Trade #", gridcolor="#1f2937"),
            yaxis=dict(gridcolor="#1f2937"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0)
        )
        st.plotly_chart(eq_fig, use_container_width=True)

        # 4-Box Pro Analytics Grid
        g1, g2 = st.columns(2)
        with g1:
            st.markdown(f"""
            <div class="journal-stat-box">
                <div class="muted">Win rate</div>
                <div style="font-size:20px; font-weight:700;">{wr}%</div>
                <div class="muted">{win_cnt} of {total_t} trades</div>
            </div>
            <div class="journal-stat-box">
                <div class="muted">Expectancy</div>
                <div style="font-size:20px;" class="{'green-txt' if expectancy>=0 else 'red-txt'}">{curr_sym}{expectancy:+,.2f}</div>
                <div class="muted">per trade</div>
            </div>
            """, unsafe_allow_html=True)
        with g2:
            st.markdown(f"""
            <div class="journal-stat-box">
                <div class="muted">Profit factor</div>
                <div style="font-size:20px;" class="green-txt">{profit_factor}</div>
                <div class="muted">{curr_sym}{gross_win:,.0f} won • {curr_sym}{gross_loss:,.0f} lost</div>
            </div>
            <div class="journal-stat-box">
                <div class="muted">Avg win / loss</div>
                <div style="font-size:18px;"><span class="green-txt">{curr_sym}{avg_win:,.0f}</span> / <span class="red-txt">{curr_sym}{avg_loss:,.0f}</span></div>
                <div class="muted">payoff ratio</div>
            </div>
            """, unsafe_allow_html=True)

        # Styled Trade List (Long / Short Badges)
        st.markdown("##### 📋 Trade History")
        for row in reversed(st.session_state.journal):
            badge = '<span class="badge-bull">Long</span>' if row["Direction"] == "Long" else '<span class="badge-bear">Short</span>'
            p_cls = "green-txt" if row["P&L"] >= 0 else "red-txt"
            st.markdown(f"""
            <div class="journal-row">
                <div>
                    <div><b>{row['Symbol']}</b> &nbsp;{badge}</div>
                    <div class="muted">{row['Date']} • Qty {row['Qty']}</div>
                </div>
                <div style="text-align:right;">
                    <div class="{p_cls}" style="font-size:15px;">{curr_sym}{row['P&L']:+,.2f}</div>
                    <div class="muted">{row['Entry']} → {row['Exit']}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        c_dl, c_clr = st.columns(2)
        with c_dl:
            st.download_button("⬇️ Download CSV", j_df.to_csv(index=False).encode("utf-8"), file_name=f"journal_{datetime.now().strftime('%Y%m%d')}.csv", mime="text/csv", use_container_width=True)
        with c_clr:
            if st.button("🗑️ Clear Journal", use_container_width=True):
                st.session_state.journal = []
                st.rerun()
    else:
        st.info("Abhi journal khali hai. Upar '➕ Naya Trade Add Karein' se apna pehla paper trade add karo—turant Cumulative P&L graph aur Pro Stats dikhne lagenge!")
