import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import requests

# Page Configuration
st.set_page_config(
    page_title="SMC Pro Trading Dashboard & Telegram Alerts",
    page_icon="📈",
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

# 1. Data Fetching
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
        return df
    except Exception:
        return None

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

# 3. Order Block (OB) Detection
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

# 4. Trade Setup & Position Sizing
def generate_trade_plan(df, obs, capital, risk_pct, rr1, rr2):
    last_price = float(df['Close'].iloc[-1])
    last_ema = float(df['EMA50'].iloc[-1])
    trend = "BULLISH 🟢" if last_price > last_ema else "BEARISH 🔴"

    if not obs:
        return None, last_price, trend, "Koi strong Order Block detect nahi hua."

    latest_ob = obs[-1]

    if latest_ob['Type'] == 'Bullish OB' and last_price > last_ema:
        entry = latest_ob['High']
        sl = round(latest_ob['Low'] * 0.999, 2)
        risk_per_unit = entry - sl
        t1 = round(entry + (risk_per_unit * rr1), 2)
        t2 = round(entry + (risk_per_unit * rr2), 2)
        direction = "BUY / LONG 🟢"
    elif latest_ob['Type'] == 'Bearish OB' and last_price < last_ema:
        entry = latest_ob['Low']
        sl = round(latest_ob['High'] * 1.001, 2)
        risk_per_unit = sl - entry
        t1 = round(entry - (risk_per_unit * rr1), 2)
        t2 = round(entry - (risk_per_unit * rr2), 2)
        direction = "SELL / SHORT 🔴"
    else:
        return None, last_price, trend, f"Wait: Latest OB ({latest_ob['Type']}) aur 50 EMA Trend ({trend}) align nahi ho rahe."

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
    return plan, last_price, trend, None

# 5. SMC Backtester Engine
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
            "Est. P&L (₹)": round(pnl, 2)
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

st.sidebar.markdown("---")
st.sidebar.subheader("💰 Risk Management")
capital = st.sidebar.number_input("Trading Capital (₹)", min_value=5000, value=100000, step=5000)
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
st.title("📈 SMC Pro Trader Terminal (NSE / BSE)")
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Single Chart",
    "🔍 Multi-Stock Scanner",
    "⏳ SMC Backtester",
    "📰 Live News",
    "🛡️ Risk & Exit Manager"
])

# Shared symbol selector state
symbol_map = {
    "Bank Nifty (^NSEBANK)": "^NSEBANK",
    "Nifty 50 (^NSEI)": "^NSEI",
    "Sensex (^BSESN)": "^BSESN"
}

# ==========================================
# TAB 1: SINGLE CHART ANALYZER
# ==========================================
with tab1:
    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    with c1:
        market_choice = st.selectbox(
            "Market / Stock Select Karein",
            ["Bank Nifty (^NSEBANK)", "Nifty 50 (^NSEI)", "Sensex (^BSESN)", "Custom NSE/BSE Stock"]
        )
    with c2:
        show_ob = st.checkbox("Order Blocks (OB)", value=True)
    with c3:
        show_fvg = st.checkbox("Fair Value Gaps (FVG)", value=True)
    with c4:
        show_ema = st.checkbox("50 EMA Line", value=True)

    if market_choice == "Custom NSE/BSE Stock":
        symbol = st.text_input("Stock Symbol dalein (e.g. RELIANCE.NS)", value="RELIANCE.NS").strip().upper()
    else:
        symbol = symbol_map[market_choice]

    with st.spinner(f"{symbol} ka data load ho raha hai..."):
        df = get_market_data(symbol, period, interval)

    if df is None:
        st.error("Data fetch nahi ho paya. Symbol check karein.")
        plan = None
    else:
        fvgs = detect_fvg(df)
        obs = detect_order_blocks(df)
        plan, last_price, trend, wait_msg = generate_trade_plan(df, obs, capital, risk_pct, rr1, rr2)

        m1, m2, m3, m4 = st.columns(4)
        prev_close = float(df['Close'].iloc[-2]) if len(df) > 1 else last_price
        price_diff = round(last_price - prev_close, 2)

        m1.metric("Current Price", f"₹{last_price:,.2f}", f"{price_diff:+.2f}")
        m2.metric("50 EMA Trend", trend)
        m3.metric("Active Signal", plan['direction'] if plan else "WAIT ⏳")
        m4.metric("Recommended Qty", f"{plan['qty']} units" if plan else "—", f"Max Risk: ₹{plan['risk_amt']:,.0f}" if plan else None)

        if plan:
            col_b1, col_b2 = st.columns([4, 1])
            with col_b1:
                st.success(f"**Setup Active ({plan['ob_type']}):** Entry `{plan['entry']}` | SL `{plan['sl']}` | **T1 (1:{rr1}):** `{plan['t1']}` | **T2 (1:{rr2}):** `{plan['t2']}`")
            with col_b2:
                if st.button("📲 Send to Telegram", use_container_width=True):
                    alert_text = (
                        f"🚨 *SMC TRADE ALERT: {symbol}* ({interval})\n"
                        f"━━━━━━━━━━━━━━━\n"
                        f"📊 *Signal:* {plan['direction']}\n"
                        f"💰 *LTP:* ₹{last_price:,.2f}\n"
                        f"🎯 *Entry:* ₹{plan['entry']}\n"
                        f"🛑 *Stop Loss:* ₹{plan['sl']}\n"
                        f"✅ *Target 1 (1:{rr1}):* ₹{plan['t1']} _(50% Book)_\n"
                        f"🚀 *Target 2 (1:{rr2}):* ₹{plan['t2']} _(Full Exit)_\n"
                        f"📦 *Qty:* {plan['qty']} _(Risk: ₹{plan['risk_amt']})_"
                    )
                    ok, msg = send_telegram_alert(tg_token, tg_chat_id, alert_text)
                    st.toast("Telegram alert bhej diya!" if ok else f"Error: {msg}")
        else:
            st.warning(f"⏳ {wait_msg}")

        fig = go.Figure(data=[go.Candlestick(
            x=df['Time'], open=df['Open'], high=df['High'],
            low=df['Low'], close=df['Close'], name='Price'
        )])

        if show_ema:
            fig.add_trace(go.Scatter(x=df['Time'], y=df['EMA50'], line=dict(color='orange', width=1.5), name='50 EMA'))

        last_time = df['Time'].iloc[-1]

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

        fig.update_layout(template="plotly_dark", xaxis_rangeslider_visible=False, height=600, margin=dict(l=20, r=20, t=30, b=20))
        st.plotly_chart(fig, use_container_width=True)

# ==========================================
# TAB 2: MULTI-STOCK SMC SCANNER + AUTO ALERTS
# ==========================================
with tab2:
    st.subheader(f"🔍 Live SMC Scanner ({interval} Timeframe)")

    col_w, col_f = st.columns([3, 1])
    with col_w:
        selected_stocks = st.multiselect("Scan Watchlist:", options=DEFAULT_WATCHLIST, default=DEFAULT_WATCHLIST)
    with col_f:
        signal_filter = st.selectbox("Signal Filter", ["All Active Setups", "BUY / LONG Only", "SELL / SHORT Only", "Show All (Include WAIT)"])

    auto_send_tg = st.checkbox("📲 Scan complete hone par matching setups ka Telegram Alert auto-send karein", value=False)

    if st.button("🚀 Run Multi-Stock Scan", type="primary", use_container_width=True):
        if not selected_stocks:
            st.warning("Kam se kam 1 stock select karein.")
        else:
            results = []
            alerts_sent = 0
            progress_bar = st.progress(0)
            status_text = st.empty()

            for idx, sym in enumerate(selected_stocks):
                status_text.text(f"Scanning {sym} ({idx + 1}/{len(selected_stocks)})...")
                s_df = get_market_data(sym, period, interval)

                if s_df is not None and len(s_df) > 10:
                    s_fvgs = detect_fvg(s_df)
                    s_obs = detect_order_blocks(s_df)
                    s_plan, s_price, s_trend, _ = generate_trade_plan(s_df, s_obs, capital, risk_pct, rr1, rr2)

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
                                f"💰 *LTP:* ₹{s_price:,.2f}\n"
                                f"🎯 *Entry:* ₹{s_plan['entry']}\n"
                                f"🛑 *Stop Loss:* ₹{s_plan['sl']}\n"
                                f"✅ *T1 (1:{rr1}):* ₹{s_plan['t1']} _(50% Book)_\n"
                                f"🚀 *T2 (1:{rr2}):* ₹{s_plan['t2']} _(Full Exit)_\n"
                                f"📦 *Qty:* {s_plan['qty']} _(Risk: ₹{s_plan['risk_amt']})_"
                            )
                            ok, _ = send_telegram_alert(tg_token, tg_chat_id, alert_msg)
                            if ok:
                                alerts_sent += 1

                    results.append({
                        "Symbol": sym,
                        "Price (₹)": round(s_price, 2),
                        "Trend (50 EMA)": s_trend,
                        "Signal": s_plan['direction'] if s_plan else "WAIT ⏳",
                        "Confluence": fvg_confluence,
                        "Entry": s_plan['entry'] if s_plan else None,
                        "Stop Loss": s_plan['sl'] if s_plan else None,
                        f"Target 1 (1:{rr1})": s_plan['t1'] if s_plan else None,
                        f"Target 2 (1:{rr2})": s_plan['t2'] if s_plan else None,
                        "Qty": s_plan['qty'] if s_plan else 0
                    })
                progress_bar.progress((idx + 1) / len(selected_stocks))

            status_text.empty()
            progress_bar.empty()

            if auto_send_tg:
                if alerts_sent > 0:
                    st.success(f"📲 Telegram par {alerts_sent} alert(s) successfully bhej diye gaye!")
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
    st.caption("Yeh pichle candles par Order Block + 50 EMA setups ko test karke Win Rate aur P&L dikhata hai.")

    if df is not None and len(df) > 20:
        bt_df = run_smc_backtest(df, rr1, capital, risk_pct)
        if bt_df.empty:
            st.info("Is timeframe aur period mein koi complete backtest setup nahi mila. Sidebar se Data Period badhakar try karein (e.g., 1mo ya 3mo).")
        else:
            closed_trades = bt_df[bt_df["Result"] != "OPEN ⏳"]
            wins = len(closed_trades[closed_trades["Result"].str.contains("WIN")])
            losses = len(closed_trades[closed_trades["Result"].str.contains("LOSS")])
            total_closed = wins + losses
            win_rate = round((wins / total_closed) * 100, 1) if total_closed > 0 else 0.0
            net_pnl = round(closed_trades["Est. P&L (₹)"].sum(), 2)

            b1, b2, b3, b4 = st.columns(4)
            b1.metric("Total Setups", len(bt_df))
            b2.metric("Win Rate", f"{win_rate}%", f"{wins}W / {losses}L")
            b3.metric("Net Est. P&L", f"₹{net_pnl:,.2f}", delta_color="normal")
            b4.metric("Risk per Trade", f"₹{capital * (risk_pct / 100):,.0f}")

            st.dataframe(bt_df, use_container_width=True, hide_index=True)
    else:
        st.warning("Backtest ke liye sufficient data load nahi hua.")

# ==========================================
# TAB 4: LIVE STOCK NEWS
# ==========================================
with tab4:
    st.subheader(f"📰 Latest Market News — {symbol}")
    news_items = get_stock_news(symbol)

    if not news_items:
        st.info(f"{symbol} ke liye abhi koi recent news nahi mili. Custom stock (jaise RELIANCE.NS ya HDFCBANK.NS) select karke try karein.")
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
        loss_today = st.number_input("Aaj ka Realized Loss (₹)", min_value=0.0, value=0.0, step=500.0)
        max_daily_loss = capital * (daily_limit_pct / 100)
        remaining_risk = max_daily_loss - loss_today

        if remaining_risk <= 0:
            st.error(f"🛑 STOP TRADING! Aapki aaj ki daily loss limit (₹{max_daily_loss:,.0f}) poori ho chuki hai.")
        else:
            st.success(f"✅ Safe to Trade! Aaj ke liye ₹{remaining_risk:,.0f} ka risk budget bacha hai.")

    with col_r2:
        st.markdown("#### 2. Partial Profit & Trailing SL Plan")
        default_entry = float(plan['entry']) if plan else 1000.0
        default_sl = float(plan['sl']) if plan else 980.0
        default_qty = int(plan['qty']) if plan and plan['qty'] > 0 else 50

        e_price = st.number_input("Entry Price (₹)", value=default_entry, step=1.0)
        s_price = st.number_input("Stop Loss (₹)", value=default_sl, step=1.0)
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
            f"**Step 1 (T1 @ ₹{t1_price}):** {half_qty} qty book karein → **+₹{profit_t1:,.2f}** profit.\n\n"
            f"**Step 2 (Trailing SL):** Bachi hui {rem_qty} qty ka SL shift karke **Entry (₹{e_price})** par laayein (Zero Risk).\n\n"
            f"**Step 3 (T2 @ ₹{t2_price}):** Bachi {rem_qty} qty exit karein → **+₹{profit_t2:,.2f}** profit.\n\n"
            f"💰 **Total Target Profit:** **₹{total_profit:,.2f}**"
        )
