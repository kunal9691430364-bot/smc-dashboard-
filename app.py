import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests

# Page Configuration
st.set_page_config(
    page_title="SMC Pro Institutional Terminal v2.0",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded"
)

DEFAULT_WATCHLIST = [
    "^NSEI", "^NSEBANK", "^BSESN",
    "RELIANCE.NS", "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS",
    "INFY.NS", "TCS.NS", "BHARTIARTL.NS", "ITC.NS",
    "LT.NS", "AXISBANK.NS", "KOTAKBANK.NS", "TATAMOTORS.NS",
    "M&M.NS", "SUNPHARMA.NS", "BAJFINANCE.NS"
]

# Index F&O Config (Strike Step & Lot Size)
INDEX_FO_CONFIG = {
    "^NSEI": {"name": "NIFTY", "step": 50, "lot": 75},
    "^NSEBANK": {"name": "BANKNIFTY", "step": 100, "lot": 30},
    "^BSESN": {"name": "SENSEX", "step": 100, "lot": 20},
}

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

# --- 1. DATA FETCHING + INDICATORS ---
@st.cache_data(ttl=60)
def get_market_data(symbol, period, interval):
    try:
        df = yf.download(symbol, period=period, interval=interval, progress=False)
        if df.empty or len(df) < 20:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df.reset_index(inplace=True)
        time_col = 'Datetime' if 'Datetime' in df.columns else 'Date'
        df.rename(columns={time_col: 'Time'}, inplace=True)

        # Indicators: 50 EMA, 200 EMA, RSI 14, Volume MA
        df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()
        delta = df['Close'].diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        df['RSI'] = 100 - (100 / (1 + rs))
        df['VolMA'] = df['Volume'].rolling(20).mean() if 'Volume' in df.columns else 0
        return df
    except Exception:
        return None

# --- 2. PDH / PDL (PREVIOUS DAY HIGH / LOW LIQUIDITY) ---
def get_pdh_pdl(df):
    try:
        temp = df.copy()
        temp['DateOnly'] = pd.to_datetime(temp['Time']).dt.date
        unique_dates = temp['DateOnly'].unique()
        if len(unique_dates) >= 2:
            prev_day = temp[temp['DateOnly'] == unique_dates[-2]]
            return round(float(prev_day['High'].max()), 2), round(float(prev_day['Low'].min()), 2)
    except Exception:
        pass
    return None, None

# --- 3. SWING STRUCTURE (BOS / CHoCH) ---
def detect_structure(df, lookback=5):
    bos_events = []
    highs = df['High'].values
    lows = df['Low'].values
    closes = df['Close'].values
    times = df['Time'].values

    last_swing_high = None
    last_swing_low = None

    for i in range(lookback, len(df) - lookback):
        if highs[i] == max(highs[i - lookback:i + lookback + 1]):
            last_swing_high = highs[i]
        if lows[i] == min(lows[i - lookback:i + lookback + 1]):
            last_swing_low = lows[i]

        if last_swing_high and closes[i] > last_swing_high:
            bos_events.append({'Type': 'Bullish BOS', 'Time': times[i], 'Price': round(float(last_swing_high), 2)})
            last_swing_high = None
        elif last_swing_low and closes[i] < last_swing_low:
            bos_events.append({'Type': 'Bearish BOS', 'Time': times[i], 'Price': round(float(last_swing_low), 2)})
            last_swing_low = None

    return bos_events[-4:]

# --- 4. FAIR VALUE GAP (FVG) ---
def detect_fvg(df, max_fvgs=5):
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

# --- 5. ORDER BLOCKS (OB) ---
def detect_order_blocks(df, max_obs=4):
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
                    'Low': round(float(curr['Low']), 2)
                })
        elif curr['Close'] > curr['Open'] and nxt['Close'] < nxt['Open']:
            if nxt['Close'] < curr['Low'] and (nxt['Open'] - nxt['Close']) > 1.5 * (curr['Close'] - curr['Open']):
                obs.append({
                    'Type': 'Bearish OB',
                    'Time': curr['Time'],
                    'High': round(float(curr['High']), 2),
                    'Low': round(float(curr['Low']), 2)
                })
    return obs[-max_obs:]

# --- 6. F&O ATM OPTION STRIKE HELPER ---
def get_fo_suggestion(symbol, spot_price, direction):
    if symbol not in INDEX_FO_CONFIG:
        return None
    cfg = INDEX_FO_CONFIG[symbol]
    atm_strike = int(round(spot_price / cfg['step']) * cfg['step'])
    opt_type = "CE" if "BUY" in direction else "PE"
    return f"{cfg['name']} {atm_strike} {opt_type} (1 Lot = {cfg['lot']})"

# --- 7. TRADE PLAN + CONFIDENCE SCORE ---
def generate_trade_plan(df, obs, fvgs, bos_events, symbol, capital, risk_pct, rr1, rr2):
    last_price = float(df['Close'].iloc[-1])
    last_ema = float(df['EMA50'].iloc[-1])
    last_rsi = float(df['RSI'].iloc[-1]) if pd.notna(df['RSI'].iloc[-1]) else 50.0
    trend = "BULLISH 🟢" if last_price > last_ema else "BEARISH 🔴"

    if not obs:
        return None, last_price, trend, "Koi strong Order Block detect nahi hua."

    latest_ob = obs[-1]
    score = 0

    if latest_ob['Type'] == 'Bullish OB' and last_price > last_ema:
        direction = "BUY / LONG 🟢"
        entry = latest_ob['High']
        sl = round(latest_ob['Low'] * 0.999, 2)
        risk_per_unit = entry - sl
        t1 = round(entry + (risk_per_unit * rr1), 2)
        t2 = round(entry + (risk_per_unit * rr2), 2)
        score += 40  # OB + EMA50 aligned
        if fvgs and "Bullish" in fvgs[-1]['Type']:
            score += 25
        if bos_events and "Bullish" in bos_events[-1]['Type']:
            score += 20
        if 45 <= last_rsi <= 70:
            score += 15

    elif latest_ob['Type'] == 'Bearish OB' and last_price < last_ema:
        direction = "SELL / SHORT 🔴"
        entry = latest_ob['Low']
        sl = round(latest_ob['High'] * 1.001, 2)
        risk_per_unit = sl - entry
        t1 = round(entry - (risk_per_unit * rr1), 2)
        t2 = round(entry - (risk_per_unit * rr2), 2)
        score += 40  # OB + EMA50 aligned
        if fvgs and "Bearish" in fvgs[-1]['Type']:
            score += 25
        if bos_events and "Bearish" in bos_events[-1]['Type']:
            score += 20
        if 30 <= last_rsi <= 55:
            score += 15
    else:
        return None, last_price, trend, f"Wait: Latest OB ({latest_ob['Type']}) aur 50 EMA Trend ({trend}) align nahi ho rahe."

    risk_amount = capital * (risk_pct / 100)
    qty = int(risk_amount / risk_per_unit) if risk_per_unit > 0 else 0
    grade = "A+ 🔥" if score >= 80 else ("B ✅" if score >= 60 else "C ⚠️")
    fo_pick = get_fo_suggestion(symbol, last_price, direction)

    plan = {
        'direction': direction,
        'ob_type': latest_ob['Type'],
        'entry': round(entry, 2),
        'sl': sl,
        't1': t1,
        't2': t2,
        'risk_pts': round(risk_per_unit, 2),
        'risk_amt': round(risk_amount, 2),
        'qty': qty,
        'score': score,
        'grade': grade,
        'rsi': round(last_rsi, 1),
        'fo_pick': fo_pick
    }
    return plan, last_price, trend, None

# --- 8. STRATEGY BACKTESTER ---
def run_backtest(df, rr_target=2.0):
    trades = []
    in_trade = False
    trade = {}

    for i in range(50, len(df) - 1):
        row = df.iloc[i]
        prev = df.iloc[i - 1]

        if not in_trade:
            # Bullish OB + EMA50
            if prev['Close'] < prev['Open'] and row['Close'] > row['Open']:
                if row['Close'] > prev['High'] and row['Close'] > row['EMA50'] and (row['Close'] - row['Open']) > 1.5 * (prev['Open'] - prev['Close']):
                    entry = float(row['Close'])
                    sl = float(prev['Low']) * 0.999
                    risk = entry - sl
                    if risk > 0:
                        in_trade = True
                        trade = {'Type': 'LONG', 'EntryTime': row['Time'], 'Entry': round(entry, 2), 'SL': round(sl, 2), 'Target': round(entry + risk * rr_target, 2)}
            # Bearish OB + EMA50
            elif prev['Close'] > prev['Open'] and row['Close'] < row['Open']:
                if row['Close'] < prev['Low'] and row['Close'] < row['EMA50'] and (row['Open'] - row['Close']) > 1.5 * (prev['Close'] - prev['Open']):
                    entry = float(row['Close'])
                    sl = float(prev['High']) * 1.001
                    risk = sl - entry
                    if risk > 0:
                        in_trade = True
                        trade = {'Type': 'SHORT', 'EntryTime': row['Time'], 'Entry': round(entry, 2), 'SL': round(sl, 2), 'Target': round(entry - risk * rr_target, 2)}
        else:
            if trade['Type'] == 'LONG':
                if row['Low'] <= trade['SL']:
                    trade.update({'ExitTime': row['Time'], 'Result': 'LOSS ❌', 'Points': round(trade['SL'] - trade['Entry'], 2)})
                    trades.append(trade)
                    in_trade = False
                elif row['High'] >= trade['Target']:
                    trade.update({'ExitTime': row['Time'], 'Result': 'WIN ✅', 'Points': round(trade['Target'] - trade['Entry'], 2)})
                    trades.append(trade)
                    in_trade = False
            else:
                if row['High'] >= trade['SL']:
                    trade.update({'ExitTime': row['Time'], 'Result': 'LOSS ❌', 'Points': round(trade['Entry'] - trade['SL'], 2)})
                    trades.append(trade)
                    in_trade = False
                elif row['Low'] <= trade['Target']:
                    trade.update({'ExitTime': row['Time'], 'Result': 'WIN ✅', 'Points': round(trade['Entry'] - trade['Target'], 2)})
                    trades.append(trade)
                    in_trade = False

    return pd.DataFrame(trades)

# --- SIDEBAR CONTROLS ---
st.sidebar.title("⚙️ Pro Terminal Controls")

col_tf, col_pd = st.sidebar.columns(2)
with col_tf:
    interval = st.selectbox("Timeframe", ["5m", "15m", "30m", "1h", "1d"], index=1)
with col_pd:
    period_options = ["1d", "5d", "1mo"] if interval in ["5m", "15m", "30m"] else ["1mo", "3mo", "6mo", "1y"]
    period = st.selectbox("Data Period", period_options, index=1 if len(period_options) > 1 else 0)

st.sidebar.markdown("---")
st.sidebar.subheader("💰 Risk Management")
capital = st.sidebar.number_input("Trading Capital (₹)", min_value=5000, value=100000, step=5000)
risk_pct = st.sidebar.slider("Risk per Trade (%)", min_value=0.5, max_value=5.0, value=1.0, step=0.5)
rr1 = st.sidebar.number_input("Target 1 (R:R)", min_value=1.0, value=2.0, step=0.5)
rr2 = st.sidebar.number_input("Target 2 (R:R)", min_value=1.5, value=3.0, step=0.5)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 Telegram Alert Bot")
default_token = st.secrets.get("TELEGRAM_BOT_TOKEN", "") if hasattr(st, "secrets") else ""
default_chat = st.secrets.get("TELEGRAM_CHAT_ID", "") if hasattr(st, "secrets") else ""

tg_token = st.sidebar.text_input("Bot Token", value=default_token, type="password", placeholder="123456:ABC-DEF...")
tg_chat_id = st.sidebar.text_input("Chat ID", value=default_chat, placeholder="987654321")
min_score_alert = st.sidebar.slider("Min Score for Auto-Alert (%)", 40, 100, 65, 5)

if st.sidebar.button("🔔 Test Telegram Alert", use_container_width=True):
    ok, msg = send_telegram_alert(tg_token, tg_chat_id, "✅ *SMC Pro Terminal v2.0 Connected!*\nLive Institutional Alerts Active.")
    st.sidebar.success("Test message sent!") if ok else st.sidebar.error(f"Failed: {msg}")

if st.sidebar.button("🔄 Refresh Live Data", use_container_width=True):
    st.cache_data.clear()

# --- MAIN TABS ---
st.title("🔥 SMC Pro Institutional Terminal v2.0 (NSE / BSE)")
tab_chart, tab_scan, tab_bt = st.tabs(["📊 Live Chart & F&O Setup", "🔍 Multi-Stock Scanner", "📈 Strategy Backtester"])

# ==========================================
# TAB 1: SINGLE CHART ANALYZER
# ==========================================
with tab_chart:
    c1, c2, c3, c4, c5 = st.columns([2, 1, 1, 1, 1])
    with c1:
        market_choice = st.selectbox("Market / Stock", ["Bank Nifty (^NSEBANK)", "Nifty 50 (^NSEI)", "Sensex (^BSESN)", "Custom NSE/BSE Stock"])
    with c2:
        show_ob = st.checkbox("Order Blocks", value=True)
    with c3:
        show_fvg = st.checkbox("FVG Zones", value=True)
    with c4:
        show_pdh = st.checkbox("PDH / PDL", value=True)
    with c5:
        show_ema = st.checkbox("50 EMA", value=True)

    symbol_map = {"Bank Nifty (^NSEBANK)": "^NSEBANK", "Nifty 50 (^NSEI)": "^NSEI", "Sensex (^BSESN)": "^BSESN"}
    symbol = st.text_input("Stock Symbol (e.g. RELIANCE.NS)", value="RELIANCE.NS").strip().upper() if market_choice == "Custom NSE/BSE Stock" else symbol_map[market_choice]

    with st.spinner(f"{symbol} load ho raha hai..."):
        df = get_market_data(symbol, period, interval)

    if df is None:
        st.error("Data fetch nahi ho paya. Symbol check karein.")
    else:
        fvgs = detect_fvg(df)
        obs = detect_order_blocks(df)
        bos_events = detect_structure(df)
        pdh, pdl = get_pdh_pdl(df)
        plan, last_price, trend, wait_msg = generate_trade_plan(df, obs, fvgs, bos_events, symbol, capital, risk_pct, rr1, rr2)

        m1, m2, m3, m4, m5 = st.columns(5)
        prev_close = float(df['Close'].iloc[-2])
        m1.metric("LTP", f"₹{last_price:,.2f}", f"{last_price - prev_close:+.2f}")
        m2.metric("50 EMA Trend", trend)
        m3.metric("Signal", plan['direction'] if plan else "WAIT ⏳")
        m4.metric("Setup Score", f"{plan['score']}% ({plan['grade']})" if plan else "—")
        m5.metric("Qty (Risk)", f"{plan['qty']}" if plan else "—", f"₹{plan['risk_amt']:,.0f}" if plan else None)

        if plan:
            fo_line = f" | 🎯 **F&O Pick:** `{plan['fo_pick']}`" if plan['fo_pick'] else ""
            col_b1, col_b2 = st.columns([4, 1])
            with col_b1:
                st.success(f"**{plan['grade']} Setup ({plan['ob_type']}):** Entry `{plan['entry']}` | SL `{plan['sl']}` | **T1:** `{plan['t1']}` | **T2:** `{plan['t2']}`{fo_line}")
            with col_b2:
                if st.button("📲 Send Alert", use_container_width=True):
                    fo_tg = f"\n📌 *F&O Strike:* {plan['fo_pick']}" if plan['fo_pick'] else ""
                    alert_text = (
                        f"🚨 *SMC PRO ALERT: {symbol}* ({interval})\n"
                        f"━━━━━━━━━━━━━━━\n"
                        f"📊 *Signal:* {plan['direction']}\n"
                        f"⭐ *Score:* {plan['score']}% ({plan['grade']})\n"
                        f"💰 *LTP:* ₹{last_price:,.2f}{fo_tg}\n"
                        f"🎯 *Entry:* ₹{plan['entry']}\n"
                        f"🛑 *Stop Loss:* ₹{plan['sl']}\n"
                        f"✅ *T1 (1:{rr1}):* ₹{plan['t1']}\n"
                        f"🚀 *T2 (1:{rr2}):* ₹{plan['t2']}\n"
                        f"📦 *Qty:* {plan['qty']} _(Risk: ₹{plan['risk_amt']})_"
                    )
                    ok, msg = send_telegram_alert(tg_token, tg_chat_id, alert_text)
                    st.toast("Telegram alert bhej diya!" if ok else f"Error: {msg}")
        else:
            st.warning(f"⏳ {wait_msg}")

        # Chart
        fig = go.Figure(data=[go.Candlestick(x=df['Time'], open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], name='Price')])
        if show_ema:
            fig.add_trace(go.Scatter(x=df['Time'], y=df['EMA50'], line=dict(color='orange', width=1.5), name='50 EMA'))

        last_time = df['Time'].iloc[-1]
        if show_pdh and pdh and pdl:
            fig.add_hline(y=pdh, line_dash="dot", line_color="yellow", annotation_text=f"PDH: {pdh}")
            fig.add_hline(y=pdl, line_dash="dot", line_color="cyan", annotation_text=f"PDL: {pdl}")

        if show_fvg:
            for fvg in fvgs:
                color = "rgba(0, 255, 100, 0.15)" if "Bullish" in fvg['Type'] else "rgba(255, 50, 50, 0.15)"
                fig.add_shape(type="rect", x0=fvg['Time'], y0=fvg['Bottom'], x1=last_time, y1=fvg['Top'], fillcolor=color, line_width=0)

        if show_ob:
            for ob in obs:
                fill = "rgba(0, 150, 255, 0.25)" if "Bullish" in ob['Type'] else "rgba(255, 120, 0, 0.25)"
                border = "deepskyblue" if "Bullish" in ob['Type'] else "orangered"
                fig.add_shape(type="rect", x0=ob['Time'], y0=ob['Low'], x1=last_time, y1=ob['High'], fillcolor=fill, line=dict(color=border, width=1.2))

        if plan:
            fig.add_hline(y=plan['entry'], line_dash="dash", line_color="#00BFFF", annotation_text=f"ENTRY: {plan['entry']}")
            fig.add_hline(y=plan['sl'], line_dash="dash", line_color="#FF4B4B", annotation_text=f"SL: {plan['sl']}")
            fig.add_hline(y=plan['t1'], line_dash="dot", line_color="#00FF7F", annotation_text=f"T1: {plan['t1']}")
            fig.add_hline(y=plan['t2'], line_dash="dot", line_color="#32CD32", annotation_text=f"T2: {plan['t2']}")

        fig.update_layout(template="plotly_dark", xaxis_rangeslider_visible=False, height=620, margin=dict(l=20, r=20, t=30, b=20))
        st.plotly_chart(fig, use_container_width=True)

# ==========================================
# TAB 2: MULTI-STOCK SCANNER
# ==========================================
with tab_scan:
    st.subheader(f"🔍 Institutional SMC Scanner ({interval})")
    col_w, col_f = st.columns([3, 1])
    with col_w:
        selected_stocks = st.multiselect("Watchlist:", options=DEFAULT_WATCHLIST, default=DEFAULT_WATCHLIST)
    with col_f:
        signal_filter = st.selectbox("Filter", ["All Active Setups", "A+ Setups Only (80%+)", "BUY Only", "SELL Only", "Show All"])

    auto_send_tg = st.checkbox("📲 High-Score setups ka Telegram Alert auto-send karein", value=False)

    if st.button("🚀 Run Institutional Scan", type="primary", use_container_width=True):
        results, alerts_sent = [], 0
        progress = st.progress(0)
        status = st.empty()

        for idx, sym in enumerate(selected_stocks):
            status.text(f"Scanning {sym} ({idx+1}/{len(selected_stocks)})...")
            s_df = get_market_data(sym, period, interval)
            if s_df is not None:
                s_fvgs = detect_fvg(s_df)
                s_obs = detect_order_blocks(s_df)
                s_bos = detect_structure(s_df)
                s_plan, s_price, s_trend, _ = generate_trade_plan(s_df, s_obs, s_fvgs, s_bos, sym, capital, risk_pct, rr1, rr2)

                if auto_send_tg and s_plan and s_plan['score'] >= min_score_alert:
                    fo_tg = f"\n📌 *F&O:* {s_plan['fo_pick']}" if s_plan['fo_pick'] else ""
                    msg = (
                        f"🚨 *SCANNER ALERT: {sym}* ({interval})\n"
                        f"📊 *Signal:* {s_plan['direction']} | ⭐ *Score:* {s_plan['score']}% ({s_plan['grade']})\n"
                        f"💰 *LTP:* ₹{s_price:,.2f}{fo_tg}\n"
                        f"🎯 *Entry:* ₹{s_plan['entry']} | 🛑 *SL:* ₹{s_plan['sl']}\n"
                        f"✅ *T1:* ₹{s_plan['t1']} | 🚀 *T2:* ₹{s_plan['t2']}"
                    )
                    ok, _ = send_telegram_alert(tg_token, tg_chat_id, msg)
                    if ok:
                        alerts_sent += 1

                results.append({
                    "Symbol": sym,
                    "LTP (₹)": round(s_price, 2),
                    "Trend": s_trend,
                    "Signal": s_plan['direction'] if s_plan else "WAIT ⏳",
                    "Score": f"{s_plan['score']}% ({s_plan['grade']})" if s_plan else "0%",
                    "ScoreNum": s_plan['score'] if s_plan else 0,
                    "F&O Pick": s_plan['fo_pick'] if (s_plan and s_plan['fo_pick']) else "Cash",
                    "Entry": s_plan['entry'] if s_plan else None,
                    "SL": s_plan['sl'] if s_plan else None,
                    "T1": s_plan['t1'] if s_plan else None,
                    "T2": s_plan['t2'] if s_plan else None,
                    "Qty": s_plan['qty'] if s_plan else 0
                })
            progress.progress((idx + 1) / len(selected_stocks))

        status.empty()
        progress.empty()

        if auto_send_tg:
            st.success(f"📲 {alerts_sent} Telegram alert(s) bheje gaye!") if alerts_sent else st.info("Koi setup min score threshold par nahi aaya.")

        if results:
            res_df = pd.DataFrame(results).sort_values(by="ScoreNum", ascending=False)
            if signal_filter == "All Active Setups":
                f_df = res_df[res_df["Signal"] != "WAIT ⏳"]
            elif signal_filter == "A+ Setups Only (80%+)":
                f_df = res_df[res_df["ScoreNum"] >= 80]
            elif signal_filter == "BUY Only":
                f_df = res_df[res_df["Signal"].str.contains("BUY")]
            elif signal_filter == "SELL Only":
                f_df = res_df[res_df["Signal"].str.contains("SELL")]
            else:
                f_df = res_df

            st.dataframe(f_df.drop(columns=["ScoreNum"]), use_container_width=True, hide_index=True)

# ==========================================
# TAB 3: STRATEGY BACKTESTER
# ==========================================
with tab_bt:
    st.subheader("📈 OB + 50 EMA Strategy Backtester")
    bt_sym = st.selectbox("Backtest Symbol", ["^NSEBANK", "^NSEI", "^BSESN", "RELIANCE.NS", "HDFCBANK.NS", "SBIN.NS", "TATAMOTORS.NS"])
    bt_rr = st.slider("Backtest Target Risk:Reward", 1.5, 4.0, 2.0, 0.5)

    if st.button("⚡ Run Backtest", type="primary"):
        bt_df = get_market_data(bt_sym, period, interval)
        if bt_df is not None:
            trades_df = run_backtest(bt_df, rr_target=bt_rr)
            if trades_df.empty:
                st.info("Is period/timeframe me koi complete trade nahi mila. Data Period badha kar try karein (e.g. `1mo`).")
            else:
                total = len(trades_df)
                wins = len(trades_df[trades_df['Result'].str.contains("WIN")])
                win_rate = round((wins / total) * 100, 1)
                net_pts = round(trades_df['Points'].sum(), 2)

                b1, b2, b3, b4 = st.columns(4)
                b1.metric("Total Trades", total)
                b2.metric("Wins", wins)
                b3.metric("Win Rate", f"{win_rate}%")
                b4.metric("Net Points", f"{net_pts:+.2f}")

                st.dataframe(trades_df, use_container_width=True, hide_index=True)
