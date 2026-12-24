import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import requests
from datetime import datetime

# Page Configuration
st.set_page_config(
    page_title="SMC Pro Trading Dashboard & Telegram Alerts",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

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

def get_currency(symbol):
    return "$" if symbol.endswith("-USD") else "₹"

# --- TELEGRAM ALERT FUNCTION ---
def send_telegram_alert(bot_token, chat_id, message):
    if not bot_token or not chat_id:
        return False, "Bot Token ya Chat ID missing hai."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        res = requests.post(url, json=payload, timeout=10)
        if res.status_code == 200:
            return True, "Alert sent!"
        return False, f"Error {res.status_code}: {res.text}"
    except Exception as e:
        return False, str(e)

# 1. Data Fetching + Indicators (50 EMA, RSI 14, Vol MA 20)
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

        # 50 EMA
        df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()

        # RSI 14
        delta = df['Close'].diff()
        gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        rs = gain / loss.replace(0, pd.NA)
        df['RSI'] = (100 - (100 / (1 + rs))).fillna(50.0)

        # Volume MA 20
        if 'Volume' in df.columns:
            df['Vol_MA20'] = df['Volume'].rolling(20).mean().fillna(0)
        else:
            df['Volume'] = 0
            df['Vol_MA20'] = 0

        return df
    except Exception:
        return None

# Multi-Timeframe Trend (1H & 1D)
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

# News Fetching
@st.cache_data(ttl=300)
def get_stock_news(symbol):
    try:
        ticker = yf.Ticker(symbol)
        raw_news = ticker.news or []
        parsed = []
        for item in raw_news[:10]:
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
            if title:
                parsed.append({"title": title, "publisher": publisher, "link": link})
        return parsed
    except Exception:
        return []

# 2. Fair Value Gap (FVG) Detection
def detect_fvg(df, max_fvgs=4):
    fvgs = []
    for i in range(2, len(df)):
        if df['Low'].iloc[i] > df['High'].iloc[i-2]:
            fvgs.append({
                'Type': 'Bullish FVG',
                'Time': df['Time'].iloc[i-1],
                'Top': round(float(df['Low'].iloc[i]), 2),
                'Bottom': round(float(df['High'].iloc[i-2]), 2)
            })
        elif df['High'].iloc[i] < df['Low'].iloc[i-2]:
            fvgs.append({
                'Type': 'Bearish FVG',
                'Time': df['Time'].iloc[i-1],
                'Top': round(float(df['Low'].iloc[i-2]), 2),
                'Bottom': round(float(df['High'].iloc[i]), 2)
            })
    return fvgs[-max_fvgs:]

# 3. Order Block (OB) Detection
def detect_order_blocks(df, max_obs=3):
    obs = []
    for i in range(2, len(df) - 1):
        curr = df.iloc[i]
        nxt = df.iloc[i+1]
        if curr['Close'] < curr['Open'] and nxt['Close'] > nxt['Open']:
            if nxt['Close'] > curr['High'] and (nxt['Close'] - nxt['Open']) > 1.5 * (curr['Open'] - curr['Close']):
                obs.append({
                    'Type': 'Bullish OB',
                    'Time': curr['Time'],
                    'High': round(float(curr['High']), 2),
                    'Low': round(float(curr['Low']), 2),
                    'Idx': i
                })
        elif curr['Close'] > curr['Open'] and nxt['Close'] < nxt['Open']:
            if nxt['Close'] < curr['Low'] and (nxt['Open'] - nxt['Close']) > 1.5 * (curr['Close'] - curr['Open']):
                obs.append({
                    'Type': 'Bearish OB',
                    'Time': curr['Time'],
                    'High': round(float(curr['High']), 2),
                    'Low': round(float(curr['Low']), 2),
                    'Idx': i
                })
    return obs[-max_obs:]

# 4. BOS & CHoCH Detection
def detect_structure(df, swing_len=3, max_events=5):
    events = []
    if len(df) < swing_len * 2 + 5:
        return events

    highs = df['High'].values
    lows = df['Low'].values
    closes = df['Close'].values
    times = df['Time'].values

    last_sh = None
    last_sh_time = None
    last_sl = None
    last_sl_time = None
    sh_broken = False
    sl_broken = False
    structure_trend = None

    for i in range(swing_len, len(df) - swing_len):
        window_h = highs[i - swing_len: i + swing_len + 1]
        window_l = lows[i - swing_len: i + swing_len + 1]

        if highs[i] == max(window_h):
            last_sh = float(highs[i])
            last_sh_time = times[i]
            sh_broken = False

        if lows[i] == min(window_l):
            last_sl = float(lows[i])
            last_sl_time = times[i]
            sl_broken = False

        check_idx = i + swing_len
        c_close = float(closes[check_idx])
        c_time = times[check_idx]

        if last_sh is not None and not sh_broken and c_close > last_sh:
            label = "CHoCH" if structure_trend == "bearish" else "BOS"
            color = "#00FFAA" if label == "CHoCH" else "#00BFFF"
            events.append({
                "Label": label,
                "Dir": "up",
                "Start_Time": last_sh_time,
                "Break_Time": c_time,
                "Level": round(last_sh, 2),
                "Color": color
            })
            structure_trend = "bullish"
            sh_broken = True

        elif last_sl is not None and not sl_broken and c_close < last_sl:
            label = "CHoCH" if structure_trend == "bullish" else "BOS"
            color = "#FF3366" if label == "CHoCH" else "#FF8C00"
            events.append({
                "Label": label,
                "Dir": "down",
                "Start_Time": last_sl_time,
                "Break_Time": c_time,
                "Level": round(last_sl, 2),
                "Color": color
            })
            structure_trend = "bearish"
            sl_broken = True

    return events[-max_events:]

# 5. Trade Setup & Position Sizing (with RSI & Volume Filter)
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
            rsi_ok = 50 <= last_rsi <= 75
            vol_ok = True if vol_ma == 0 else (last_vol >= vol_ma * 0.9)
            if not (rsi_ok and vol_ok):
                return None, last_price, trend, last_rsi, f"Filter Wait: RSI ({last_rsi}) ya Volume confirmation pending hai."
        entry = latest_ob['High']
        sl = round(latest_ob['Low'] * 0.999, 2)
        risk_per_unit = entry - sl
        t1 = round(entry + (risk_per_unit * rr1), 2)
        t2 = round(entry + (risk_per_unit * rr2), 2)
        direction = "BUY / LONG 🟢"
    elif latest_ob['Type'] == 'Bearish OB' and last_price < last_ema:
        if use_conf_filter:
            rsi_ok = 25 <= last_rsi <= 50
            vol_ok = True if vol_ma == 0 else (last_vol >= vol_ma * 0.9)
            if not (rsi_ok and vol_ok):
                return None, last_price, trend, last_rsi, f"Filter Wait: RSI ({last_rsi}) ya Volume confirmation pending hai."
        entry = latest_ob['Low']
        sl = round(latest_ob['High'] * 1.001, 2)
        risk_per_unit = sl - entry
        t1 = round(entry - (risk_per_unit * rr1), 2)
        t2 = round(entry - (risk_per_unit * rr2), 2)
        direction = "SELL / SHORT 🔴"
    else:
        return None, last_price, trend, last_rsi, f"Wait: Latest OB ({latest_ob['Type']}) aur 50 EMA Trend ({trend}) align nahi ho rahe."

    risk_amount = capital * (risk_pct / 100)
    qty = int(risk_amount / risk_per_unit) if risk_per_unit > 0 else 0

    plan = {
        'direction': direction,
        'ob_type': latest_ob['Type'],
        'entry': round(entry, 2),
        'sl': sl,
        't1': t1,
        't2': t2,
        'risk_pts': round(risk_per_unit, 2),
        'risk_amt': round(risk_amount, 2),
        'qty': qty
    }
    return plan, last_price, trend, last_rsi, None

# 6. SMC Backtester Engine
def run_smc_backtest(df, rr_target, capital, risk_pct):
    trades = []
    obs = detect_order_blocks(df, max_obs=100)
    risk_amt = capital * (risk_pct / 100)

    for ob in obs:
        idx = ob['Idx']
        if idx + 2 >= len(df):
            continue
        candle_close = float(df['Close'].iloc[idx + 1])
        candle_ema = float(df['EMA50'].iloc[idx + 1])

        if ob['Type'] == 'Bullish OB' and candle_close > candle_ema:
            direction = "BUY 🟢"
            entry = ob['High']
            sl = round(ob['Low'] * 0.999, 2)
            risk_pts = entry - sl
            if risk_pts <= 0:
                continue
            target = round(entry + risk_pts * rr_target, 2)
        elif ob['Type'] == 'Bearish OB' and candle_close < candle_ema:
            direction = "SELL 🔴"
            entry = ob['Low']
            sl = round(ob['High'] * 1.001, 2)
            risk_pts = sl - entry
            if risk_pts <= 0:
                continue
            target = round(entry - risk_pts * rr_target, 2)
        else:
            continue

        result = "OPEN ⏳"
        pnl = 0.0
        for j in range(idx + 2, len(df)):
            hi = float(df['High'].iloc[j])
            lo = float(df['Low'].iloc[j])
            if "BUY" in direction:
                if lo <= sl:
                    result = "LOSS ❌"
                    pnl = -risk_amt
                    break
                elif hi >= target:
                    result = "WIN ✅"
                    pnl = risk_amt * rr_target
                    break
            else:
                if hi >= sl:
                    result = "LOSS ❌"
                    pnl = -risk_amt
                    break
                elif lo <= target:
                    result = "WIN ✅"
                    pnl = risk_amt * rr_target
                    break

        trades.append({
            "Time": str(ob['Time'])[:16],
            "Type": direction,
            "Entry": entry,
            "SL": sl,
            f"Target (1:{rr_target})": target,
            "Result": result,
            "Est. P&L": round(pnl, 2)
        })
    return pd.DataFrame(trades)

# --- SIDEBAR CONTROLS ---
st.sidebar.title("⚙️ Pro Setup Controls")

col_tf, col_pd = st.sidebar.columns(2)
with col_tf:
    interval = st.selectbox("Timeframe", ["5m", "15m", "30m", "1h", "1d"], index=1)
with col_pd:
    period_options = ["1d", "5d", "1mo"] if interval in ["5m", "15m", "30m"] else ["1mo", "3mo", "6mo", "1y"]
    period = st.selectbox("Data Period", period_options, index=1 if len(period_options) > 1 else 0)

chart_candles = st.sidebar.slider("Chart par Candles (Zoom)", min_value=30, max_value=150, value=65, step=5)

# Auto-Refresh Control
st.sidebar.markdown("---")
st.sidebar.subheader("🔄 Live Auto-Refresh")
enable_auto_refresh = st.sidebar.toggle("Auto-Refresh ON/OFF", value=False)
refresh_min = st.sidebar.selectbox("Refresh Interval", [1, 3, 5], index=0, format_func=lambda x: f"Har {x} min")
refresh_sec = refresh_min * 60 if enable_auto_refresh else None

# Confirmation Filter
st.sidebar.markdown("---")
st.sidebar.subheader("⚡ Signal Filters")
use_conf_filter = st.sidebar.checkbox("RSI + Volume Confirmation lagayein", value=False)

st.sidebar.markdown("---")
st.sidebar.subheader("💰 Risk Management")
capital = st.sidebar.number_input("Trading Capital", min_value=5000, value=100000, step=5000)
risk_pct = st.sidebar.slider("Risk per Trade (%)", min_value=0.5, max_value=5.0, value=1.0, step=0.5)
rr1 = st.sidebar.number_input("Target 1 (Risk:Reward)", min_value=1.0, value=2.0, step=0.5)
rr2 = st.sidebar.number_input("Target 2 (Risk:Reward)", min_value=1.5, value=3.0, step=0.5)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 Telegram Alert Bot")
tg_token = st.sidebar.text_input("Bot Token", type="password", placeholder="123456:ABC-DEF...")
tg_chat_id = st.sidebar.text_input("Chat ID", placeholder="987654321")
only_ob_fvg = st.sidebar.checkbox("Sirf High-Prob (OB + FVG) par alert bhejein", value=True)

if st.sidebar.button("🔔 Test Telegram Alert", use_container_width=True):
    ok, msg = send_telegram_alert(tg_token, tg_chat_id, "✅ *SMC Pro Trader Bot Connected!*\nAapke live alerts ab ready hain.")
    if ok:
        st.sidebar.success("Test message bhej diya gaya!")
    else:
        st.sidebar.error(f"Failed: {msg}")

if st.sidebar.button("🔄 Refresh Live Data", use_container_width=True):
    st.cache_data.clear()

# --- MAIN NAVIGATION ---
st.title("📈 SMC Pro Trader Terminal (NSE / BSE / Crypto)")
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📊 Single Chart",
    "🔍 Multi-Stock Scanner",
    "⏳ SMC Backtester",
    "📰 Live News",
    "🛡️ Risk & Exit Manager",
    "📓 Trade Journal"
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
# TAB 1: SINGLE CHART ANALYZER
# ==========================================
with tab1:
    c1, c2, c3, c4, c5 = st.columns([2, 1, 1, 1, 1])
    with c1:
        market_choice = st.selectbox(
            "Market / Stock / Crypto Select Karein",
            list(symbol_map.keys()) + ["Custom Symbol (e.g. RELIANCE.NS / XRP-USD)"]
        )
    with c2:
        show_ob = st.checkbox("Order Blocks", value=True)
    with c3:
        show_fvg = st.checkbox("FVG", value=True)
    with c4:
        show_bos = st.checkbox("BOS / CHoCH", value=True)
    with c5:
        show_ema = st.checkbox("50 EMA", value=True)

    if market_choice.startswith("Custom"):
        symbol = st.text_input("Symbol dalein (NSE: RELIANCE.NS | Crypto: DOGE-USD)", value="RELIANCE.NS").strip().upper()
    else:
        symbol = symbol_map[market_choice]

    curr_sym = get_currency(symbol)

    def render_live_chart_section():
        with st.spinner(f"{symbol} ka data load ho raha hai..."):
            live_df = get_market_data(symbol, period, interval)

        if live_df is None:
            st.error("Data fetch nahi ho paya. Symbol check karein.")
            return None, None

        fvgs = detect_fvg(live_df)
        obs = detect_order_blocks(live_df)
        struct_events = detect_structure(live_df)
        live_plan, last_price, trend, last_rsi, wait_msg = generate_trade_plan(
            live_df, obs, capital, risk_pct, rr1, rr2, use_conf_filter=use_conf_filter
        )
        mtf = get_mtf_trends(symbol)

        # Top Metrics Row
        m1, m2, m3, m4, m5 = st.columns(5)
        prev_close = float(live_df['Close'].iloc[-2]) if len(live_df) > 1 else last_price
        price_diff = round(last_price - prev_close, 2)

        m1.metric("Current Price", f"{curr_sym}{last_price:,.2f}", f"{price_diff:+.2f}")
        m2.metric(f"{interval} Trend", trend)
        m3.metric("RSI (14)", f"{last_rsi}", "Overbought" if last_rsi > 70 else ("Oversold" if last_rsi < 30 else "Neutral"))
        m4.metric("Active Signal", live_plan['direction'] if live_plan else "WAIT ⏳")
        m5.metric("Recommended Qty", f"{live_plan['qty']}" if live_plan else "—", f"Risk: {curr_sym}{live_plan['risk_amt']:,.0f}" if live_plan else None)

        # Multi-Timeframe (MTF) Trend Bar
        mtf_c1, mtf_c2, mtf_c3 = st.columns(3)
        mtf_c1.info(f"**📊 MTF 1H Trend:** {mtf.get('1H Trend', 'N/A')}")
        mtf_c2.info(f"**📅 MTF 1D Trend:** {mtf.get('1D Trend', 'N/A')}")
        mtf_c3.info(f"**🕒 Last Updated:** {datetime.now().strftime('%H:%M:%S')}")

        if live_plan:
            col_b1, col_b2 = st.columns([4, 1])
            with col_b1:
                st.success(
                    f"**Setup Active ({live_plan['ob_type']}):** Entry `{curr_sym}{live_plan['entry']}` | "
                    f"SL `{curr_sym}{live_plan['sl']}` | **T1 (1:{rr1}):** `{curr_sym}{live_plan['t1']}` | "
                    f"**T2 (1:{rr2}):** `{curr_sym}{live_plan['t2']}`"
                )
            with col_b2:
                if st.button("📲 Send to Telegram", use_container_width=True):
                    alert_text = (
                        f"🚨 *SMC TRADE ALERT: {symbol}* ({interval})\n"
                        f"━━━━━━━━━━━━━━━\n"
                        f"📊 *Signal:* {live_plan['direction']}\n"
                        f"📈 *MTF:* 1H {mtf.get('1H Trend')} | 1D {mtf.get('1D Trend')}\n"
                        f"⚡ *RSI (14):* {last_rsi}\n"
                        f"💰 *LTP:* {curr_sym}{last_price:,.2f}\n"
                        f"🎯 *Entry:* {curr_sym}{live_plan['entry']}\n"
                        f"🛑 *Stop Loss:* {curr_sym}{live_plan['sl']}\n"
                        f"✅ *T1 (1:{rr1}):* {curr_sym}{live_plan['t1']} _(50% Book)_\n"
                        f"🚀 *T2 (1:{rr2}):* {curr_sym}{live_plan['t2']} _(Full Exit)_\n"
                        f"📦 *Qty:* {live_plan['qty']} _(Risk: {curr_sym}{live_plan['risk_amt']})_"
                    )
                    ok, msg = send_telegram_alert(tg_token, tg_chat_id, alert_text)
                    st.toast("Telegram alert bhej diya!" if ok else f"Error: {msg}")
        else:
            st.warning(f"⏳ {wait_msg}")

        # --- TRADINGVIEW STYLE CLEAN CHART (NO MARKET-CLOSED GAPS) ---
        time_fmt = "%d %b" if interval == "1d" else "%d %b %H:%M"
        live_df['Time_Str'] = pd.to_datetime(live_df['Time']).dt.strftime(time_fmt)
        time_to_str = dict(zip(live_df['Time'], live_df['Time_Str']))

        plot_df = live_df.tail(chart_candles).copy()
        valid_times = set(plot_df['Time_Str'])
        first_t = plot_df['Time_Str'].iloc[0]
        last_t = plot_df['Time_Str'].iloc[-1]

        fig = go.Figure(data=[go.Candlestick(
            x=plot_df['Time_Str'], open=plot_df['Open'], high=plot_df['High'],
            low=plot_df['Low'], close=plot_df['Close'], name='Price',
            increasing_line_color='#26a69a', decreasing_line_color='#ef5350'
        )])

        if show_ema:
            fig.add_trace(go.Scatter(
                x=plot_df['Time_Str'], y=plot_df['EMA50'],
                line=dict(color='orange', width=1.5), name='50 EMA'
            ))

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
                fig.add_shape(
                    type="line",
                    x0=s_t, y0=ev['Level'],
                    x1=b_t, y1=ev['Level'],
                    line=dict(color=ev['Color'], width=1.2, dash="dot")
                )
                fig.add_annotation(
                    x=b_t, y=ev['Level'],
                    text=ev['Label'], showarrow=False,
                    yshift=9 if ev['Dir'] == "up" else -9,
                    font=dict(color=ev['Color'], size=9)
                )

        if live_plan:
            fig.add_hline(y=live_plan['entry'], line_dash="dash", line_color="#00BFFF", annotation_text=f"ENTRY {live_plan['entry']}", annotation_position="top right", annotation_font_size=10)
            fig.add_hline(y=live_plan['sl'], line_dash="dash", line_color="#FF4B4B", annotation_text=f"SL {live_plan['sl']}", annotation_position="bottom right", annotation_font_size=10)
            fig.add_hline(y=live_plan['t1'], line_dash="dot", line_color="#00FF7F", annotation_text=f"T1 {live_plan['t1']}", annotation_position="top right", annotation_font_size=10)
            fig.add_hline(y=live_plan['t2'], line_dash="dot", line_color="#32CD32", annotation_text=f"T2 {live_plan['t2']}", annotation_position="top right", annotation_font_size=10)

        fig.update_layout(
            template="plotly_dark",
            xaxis_type="category",
            xaxis=dict(nticks=6, showgrid=False),
            yaxis=dict(side="right"),
            xaxis_rangeslider_visible=False,
            height=540,
            margin=dict(l=10, r=10, t=25, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0)
        )
        st.plotly_chart(fig, use_container_width=True)
        return live_df, live_plan

    if enable_auto_refresh and hasattr(st, "fragment"):
        @st.fragment(run_every=refresh_sec)
        def auto_chart_wrapper():
            render_live_chart_section()
        auto_chart_wrapper()
        df = get_market_data(symbol, period, interval)
        obs_tmp = detect_order_blocks(df) if df is not None else []
        plan = generate_trade_plan(df, obs_tmp, capital, risk_pct, rr1, rr2, use_conf_filter)[0] if df is not None else None
    else:
        df, plan = render_live_chart_section()

# ==========================================
# TAB 2: MULTI-STOCK & CRYPTO SMC SCANNER
# ==========================================
with tab2:
    st.subheader(f"🔍 Live SMC Scanner ({interval} Timeframe)")

    scan_market = st.radio("Watchlist Mode:", ["🇮🇳 Indian Market (NSE/BSE)", "🪙 24/7 Crypto", "🌍 All Combined"], horizontal=True)
    if scan_market == "🇮🇳 Indian Market (NSE/BSE)":
        base_list = INDIAN_WATCHLIST
    elif scan_market == "🪙 24/7 Crypto":
        base_list = CRYPTO_WATCHLIST
    else:
        base_list = INDIAN_WATCHLIST + CRYPTO_WATCHLIST

    col_w, col_f = st.columns([3, 1])
    with col_w:
        selected_stocks = st.multiselect("Scan Watchlist:", options=base_list, default=base_list)
    with col_f:
        signal_filter = st.selectbox("Signal Filter", ["All Active Setups", "BUY / LONG Only", "SELL / SHORT Only", "Show All (Include WAIT)"])

    auto_send_tg = st.checkbox("📲 Scan complete hone par matching setups ka Telegram Alert auto-send karein", value=False)

    if st.button("🚀 Run Multi-Market Scan", type="primary", use_container_width=True):
        if not selected_stocks:
            st.warning("Kam se kam 1 symbol select karein.")
        else:
            results = []
            alerts_sent = 0
            progress_bar = st.progress(0)
            status_text = st.empty()

            for idx, sym in enumerate(selected_stocks):
                status_text.text(f"Scanning {sym} ({idx + 1}/{len(selected_stocks)})...")
                s_df = get_market_data(sym, period, interval)
                c_sym = get_currency(sym)

                if s_df is not None and len(s_df) > 10:
                    s_fvgs = detect_fvg(s_df)
                    s_obs = detect_order_blocks(s_df)
                    s_plan, s_price, s_trend, s_rsi, _ = generate_trade_plan(
                        s_df, s_obs, capital, risk_pct, rr1, rr2, use_conf_filter=use_conf_filter
                    )

                    has_fvg_conf = False
                    if s_plan and s_fvgs:
                        latest_fvg = s_fvgs[-1]['Type']
                        if ("BUY" in s_plan['direction'] and "Bullish" in latest_fvg) or ("SELL" in s_plan['direction'] and "Bearish" in latest_fvg):
                            has_fvg_conf = True

                    fvg_confluence = "YES 🔥 (OB + FVG)" if has_fvg_conf else "No"

                    if auto_send_tg and s_plan:
                        should_send = has_fvg_conf if only_ob_fvg else True
                        if should_send:
                            alert_msg = (
                                f"🚨 *SMC SCANNER ALERT: {sym}* ({interval})\n"
                                f"━━━━━━━━━━━━━━━\n"
                                f"📊 *Signal:* {s_plan['direction']}\n"
                                f"🔥 *Confluence:* {fvg_confluence}\n"
                                f"⚡ *RSI:* {s_rsi}\n"
                                f"💰 *LTP:* {c_sym}{s_price:,.2f}\n"
                                f"🎯 *Entry:* {c_sym}{s_plan['entry']}\n"
                                f"🛑 *Stop Loss:* {c_sym}{s_plan['sl']}\n"
                                f"✅ *T1 (1:{rr1}):* {c_sym}{s_plan['t1']}\n"
                                f"🚀 *T2 (1:{rr2}):* {c_sym}{s_plan['t2']}\n"
                                f"📦 *Qty:* {s_plan['qty']}"
                            )
                            ok, _ = send_telegram_alert(tg_token, tg_chat_id, alert_msg)
                            if ok:
                                alerts_sent += 1

                    results.append({
                        "Symbol": sym,
                        "Price": f"{c_sym}{round(s_price, 2)}",
                        "RSI": s_rsi,
                        "Trend (50 EMA)": s_trend,
                        "Signal": s_plan['direction'] if s_plan else "WAIT ⏳",
                        "Confluence": fvg_confluence,
                        "Entry": s_plan['entry'] if s_plan else None,
                        "Stop Loss": s_plan['sl'] if s_plan else None,
                        f"T1 (1:{rr1})": s_plan['t1'] if s_plan else None,
                        f"T2 (1:{rr2})": s_plan['t2'] if s_plan else None,
                        "Qty": s_plan['qty'] if s_plan else 0
                    })
                progress_bar.progress((idx + 1) / len(selected_stocks))

            status_text.empty()
            progress_bar.empty()

            if auto_send_tg:
                if alerts_sent > 0:
                    st.success(f"📲 Telegram par {alerts_sent} alert(s) bhej diye gaye!")
                else:
                    st.info("Koi matching alert criteria hit nahi hua (ya Bot Token/Chat ID check karein).")

            if results:
                res_df = pd.DataFrame(results)

                if signal_filter == "All Active Setups":
                    filtered_df = res_df[res_df["Signal"] != "WAIT ⏳"]
                elif signal_filter == "BUY / LONG Only":
                    filtered_df = res_df[res_df["Signal"].str.contains("BUY")]
                elif signal_filter == "SELL / SHORT Only":
                    filtered_df = res_df[res_df["Signal"].str.contains("SELL")]
                else:
                    filtered_df = res_df

                buy_cnt = len(res_df[res_df["Signal"].str.contains("BUY")])
                sell_cnt = len(res_df[res_df["Signal"].str.contains("SELL")])
                conf_cnt = len(res_df[res_df["Confluence"].str.contains("YES")])

                s1, s2, s3 = st.columns(3)
                s1.metric("🟢 Bullish Setups", buy_cnt)
                s2.metric("🔴 Bearish Setups", sell_cnt)
                s3.metric("🔥 High-Probability (OB + FVG)", conf_cnt)

                if filtered_df.empty:
                    st.info("Selected filter ke hisaab se abhi koi active setup nahi mila.")
                else:
                    st.dataframe(filtered_df, use_container_width=True, hide_index=True)

# ==========================================
# TAB 3: SMC BACKTESTER (TIME MACHINE)
# ==========================================
with tab3:
    st.subheader(f"⏳ SMC Strategy Backtester — {symbol} ({interval} | {period})")
    st.caption("Pichle candles par Order Block + 50 EMA setups ka Win Rate aur P&L check karein.")

    if df is not None and len(df) > 20:
        bt_df = run_smc_backtest(df, rr1, capital, risk_pct)
        if bt_df.empty:
            st.info("Is timeframe aur period mein koi complete backtest setup nahi mila. Sidebar se Data Period badhayein (e.g., 1mo ya 3mo).")
        else:
            closed_trades = bt_df[bt_df["Result"] != "OPEN ⏳"]
            wins = len(closed_trades[closed_trades["Result"].str.contains("WIN")])
            losses = len(closed_trades[closed_trades["Result"].str.contains("LOSS")])
            total_closed = wins + losses
            win_rate = round((wins / total_closed) * 100, 1) if total_closed > 0 else 0.0
            net_pnl = round(closed_trades["Est. P&L"].sum(), 2)

            b1, b2, b3, b4 = st.columns(4)
            b1.metric("Total Setups", len(bt_df))
            b2.metric("Win Rate", f"{win_rate}%", f"{wins}W / {losses}L")
            b3.metric("Net Est. P&L", f"{curr_sym}{net_pnl:,.2f}")
            b4.metric("Risk per Trade", f"{curr_sym}{capital * (risk_pct / 100):,.0f}")

            st.dataframe(bt_df, use_container_width=True, hide_index=True)
    else:
        st.warning("Backtest ke liye sufficient data load nahi hua.")

# ==========================================
# TAB 4: LIVE STOCK / CRYPTO NEWS
# ==========================================
with tab4:
    st.subheader(f"📰 Latest Market News — {symbol}")
    news_items = get_stock_news(symbol)

    if not news_items:
        st.info(f"{symbol} ke liye abhi koi recent news nahi mili. Custom stock (jaise RELIANCE.NS ya BTC-USD) select karke try karein.")
    else:
        for n in news_items:
            st.markdown(f"**[{n['title']}]({n['link']})**  \n*{n['publisher']}*")
            st.markdown("---")

# ==========================================
# TAB 5: RISK & EXIT MANAGER
# ==========================================
with tab5:
    st.subheader("🛡️ Daily Risk & Partial Exit Manager")

    col_r1, col_r2 = st.columns(2)
    with col_r1:
        st.markdown("#### 1. Daily Loss Limit Check")
        daily_limit_pct = st.slider("Max Daily Loss Limit (% of Capital)", 1.0, 10.0, 3.0, 0.5)
        loss_today = st.number_input(f"Aaj ka Realized Loss ({curr_sym})", min_value=0.0, value=0.0, step=500.0)
        max_daily_loss = capital * (daily_limit_pct / 100)
        remaining_risk = max_daily_loss - loss_today

        if remaining_risk <= 0:
            st.error(f"🛑 STOP TRADING! Aapki aaj ki daily loss limit ({curr_sym}{max_daily_loss:,.0f}) poori ho chuki hai.")
        else:
            st.success(f"✅ Safe to Trade! Aaj ke liye {curr_sym}{remaining_risk:,.0f} ka risk budget bacha hai.")

    with col_r2:
        st.markdown("#### 2. Partial Profit & Trailing SL Plan")
        default_entry = float(plan['entry']) if plan else 1000.0
        default_sl = float(plan['sl']) if plan else 980.0
        default_qty = int(plan['qty']) if plan and plan['qty'] > 0 else 50

        e_price = st.number_input(f"Entry Price ({curr_sym})", value=default_entry, step=1.0)
        s_price = st.number_input(f"Stop Loss ({curr_sym})", value=default_sl, step=1.0)
        t_qty = st.number_input("Total Quantity", min_value=1, value=default_qty, step=1)

        risk_per_share = abs(e_price - s_price)
        is_long = e_price >= s_price
        t1_price = round(e_price + risk_per_share * rr1, 2) if is_long else round(e_price - risk_per_share * rr1, 2)
        t2_price = round(e_price + risk_per_share * rr2, 2) if is_long else round(e_price - risk_per_share * rr2, 2)

        half_qty = t_qty // 2
        rem_qty = t_qty - half_qty
        profit_t1 = round(half_qty * risk_per_share * rr1, 2)
        profit_t2 = round(rem_qty * risk_per_share * rr2, 2)
        total_profit = round(profit_t1 + profit_t2, 2)

        st.info(
            f"**Step 1 (T1 @ {curr_sym}{t1_price}):** {half_qty} qty book karein → **+{curr_sym}{profit_t1:,.2f}** profit.\n\n"
            f"**Step 2 (Trailing SL):** Bachi hui {rem_qty} qty ka SL shift karke **Entry ({curr_sym}{e_price})** par laayein (Zero Risk).\n\n"
            f"**Step 3 (T2 @ {curr_sym}{t2_price}):** Bachi {rem_qty} qty exit karein → **+{curr_sym}{profit_t2:,.2f}** profit.\n\n"
            f"💰 **Total Target Profit:** **{curr_sym}{total_profit:,.2f}**"
        )

# ==========================================
# TAB 6: TRADE JOURNAL (P&L TRACKER)
# ==========================================
with tab6:
    st.subheader("📓 Personal Trade Journal & P&L Tracker")

    if "journal" not in st.session_state:
        st.session_state.journal = []

    uploaded_csv = st.file_uploader("Purana Trade Journal (CSV) load karein (Optional)", type=["csv"])
    if uploaded_csv is not None:
        try:
            loaded_df = pd.read_csv(uploaded_csv)
            st.session_state.journal = loaded_df.to_dict("records")
            st.success("Purana Journal successfully load ho gaya!")
        except Exception as e:
            st.error(f"CSV load nahi ho payi: {e}")

    with st.form("add_trade_form", clear_on_submit=True):
        st.markdown("#### ➕ Naya Trade Add Karein")
        j1, j2, j3 = st.columns(3)
        with j1:
            j_sym = st.text_input("Symbol", value=symbol)
            j_dir = st.selectbox("Direction", ["BUY 🟢", "SELL 🔴"])
        with j2:
            j_entry = st.number_input("Entry Price", min_value=0.0, value=0.0, step=1.0)
            j_exit = st.number_input("Exit Price", min_value=0.0, value=0.0, step=1.0)
        with j3:
            j_qty = st.number_input("Quantity", min_value=1, value=1, step=1)
            j_notes = st.text_input("Setup / Notes", placeholder="e.g. OB + FVG + BOS")

        submitted = st.form_submit_button("✅ Save Trade to Journal", use_container_width=True)
        if submitted:
            pnl_val = (j_exit - j_entry) * j_qty if "BUY" in j_dir else (j_entry - j_exit) * j_qty
            st.session_state.journal.append({
                "Date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "Symbol": j_sym.upper(),
                "Direction": j_dir,
                "Entry": round(j_entry, 2),
                "Exit": round(j_exit, 2),
                "Qty": j_qty,
                "P&L": round(pnl_val, 2),
                "Status": "WIN ✅" if pnl_val > 0 else ("LOSS ❌" if pnl_val < 0 else "BE ⚪"),
                "Notes": j_notes
            })
            st.success("Trade Journal mein save ho gaya!")

    if st.session_state.journal:
        j_df = pd.DataFrame(st.session_state.journal)
        total_t = len(j_df)
        wins_t = len(j_df[j_df["P&L"] > 0])
        wr_t = round((wins_t / total_t) * 100, 1) if total_t > 0 else 0.0
        net_j_pnl = round(j_df["P&L"].sum(), 2)

        jm1, jm2, jm3 = st.columns(3)
        jm1.metric("Total Trades", total_t)
        jm2.metric("Journal Win Rate", f"{wr_t}%")
        jm3.metric("Net Journal P&L", f"{net_j_pnl:+,.2f}")

        st.dataframe(j_df, use_container_width=True, hide_index=True)

        c_dl, c_clr = st.columns(2)
        with c_dl:
            csv_bytes = j_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇️ Download Journal (CSV)",
                data=csv_bytes,
                file_name=f"smc_trade_journal_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        with c_clr:
            if st.button("🗑️ Clear Journal", use_container_width=True):
                st.session_state.journal = []
                st.rerun()
    else:
        st.info("Abhi journal khali hai. Upar form se apna pehla trade save karein.")
