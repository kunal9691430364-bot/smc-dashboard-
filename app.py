import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests

# Page Configuration
st.set_page_config(
    page_title="SMC Pro Trading Terminal (NSE/BSE + USD Global)",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Watchlists
INDIA_WATCHLIST = [
    "^NSEI", "^NSEBANK", "^BSESN",
    "RELIANCE.NS", "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS",
    "INFY.NS", "TCS.NS", "BHARTIARTL.NS", "ITC.NS",
    "LT.NS", "AXISBANK.NS", "KOTAKBANK.NS", "TATAMOTORS.NS",
    "M&M.NS", "SUNPHARMA.NS", "BAJFINANCE.NS"
]

USD_WATCHLIST = [
    "^GSPC", "^NDX", "^DJI",
    "NVDA", "AAPL", "TSLA", "MSFT", "AMZN", "META", "GOOGL",
    "GC=F", "CL=F", "EURUSD=X", "USDINR=X",
    "BTC-USD", "ETH-USD", "SOL-USD"
]

INDEX_FO_CONFIG = {
    "^NSEI": {"name": "NIFTY", "step": 50, "lot": 75},
    "^NSEBANK": {"name": "BANKNIFTY", "step": 100, "lot": 30},
    "^BSESN": {"name": "SENSEX", "step": 100, "lot": 20},
}

# --- SAFE SECRETS LOADER ---
def get_secret(key, default=""):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default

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
        if df.empty or len(df) < 15:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df.reset_index(inplace=True)
        time_col = 'Datetime' if 'Datetime' in df.columns else 'Date'
        df.rename(columns={time_col: 'Time'}, inplace=True)

        df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()
        delta = df['Close'].diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        df['RSI'] = 100 - (100 / (1 + rs))
        return df
    except Exception:
        return None

# Higher Timeframe (MTF) Trend Check
@st.cache_data(ttl=120)
def get_htf_trend(symbol, current_interval):
    htf_map = {"5m": ("1h", "1mo"), "15m": ("1h", "1mo"), "30m": ("1d", "3mo"), "1h": ("1d", "6mo"), "1d": ("1wk", "1y")}
    htf_int, htf_pd = htf_map.get(current_interval, ("1h", "1mo"))
    hdf = get_market_data(symbol, htf_pd, htf_int)
    if hdf is None or len(hdf) < 5:
        return "NEUTRAL", htf_int
    last_c = float(hdf['Close'].iloc[-1])
    last_e = float(hdf['EMA50'].iloc[-1])
    return ("BULLISH 🟢" if last_c > last_e else "BEARISH 🔴"), htf_int

# PDH / PDL Liquidity Levels
def get_pdh_pdl(df):
    try:
        temp = df.copy()
        temp['DateOnly'] = pd.to_datetime(temp['Time']).dt.date
        unique_dates = temp['DateOnly'].unique()
        if len(unique_dates) >= 2:
            prev_day = temp[temp['DateOnly'] == unique_dates[-2]]
            return round(float(prev_day['High'].max()), 4), round(float(prev_day['Low'].min()), 4)
    except Exception:
        pass
    return None, None

# Break of Structure (BOS) Detection
def detect_bos(df, lookback=5):
    bos_list = []
    highs = df['High'].values
    lows = df['Low'].values
    closes = df['Close'].values
    times = df['Time'].values
    last_sh, last_sl = None, None

    for i in range(lookback, len(df) - lookback):
        if highs[i] == max(highs[i - lookback:i + lookback + 1]):
            last_sh = highs[i]
        if lows[i] == min(lows[i - lookback:i + lookback + 1]):
            last_sl = lows[i]

        if last_sh and closes[i] > last_sh:
            bos_list.append({'Type': 'Bullish BOS', 'Time': times[i], 'Price': round(float(last_sh), 4)})
            last_sh = None
        elif last_sl and closes[i] < last_sl:
            bos_list.append({'Type': 'Bearish BOS', 'Time': times[i], 'Price': round(float(last_sl), 4)})
            last_sl = None
    return bos_list[-4:]

# 2. Fair Value Gap (FVG) Detection
def detect_fvg(df, max_fvgs=5):
    fvgs = []
    for i in range(2, len(df)):
        if df['Low'].iloc[i] > df['High'].iloc[i-2]:
            fvgs.append({
                'Type': 'Bullish FVG',
                'Time': df['Time'].iloc[i-1],
                'Top': round(float(df['Low'].iloc[i]), 4),
                'Bottom': round(float(df['High'].iloc[i-2]), 4)
            })
        elif df['High'].iloc[i] < df['Low'].iloc[i-2]:
            fvgs.append({
                'Type': 'Bearish FVG',
                'Time': df['Time'].iloc[i-1],
                'Top': round(float(df['Low'].iloc[i-2]), 4),
                'Bottom': round(float(df['High'].iloc[i]), 4)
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
                    'High': round(float(curr['High']), 4),
                    'Low': round(float(curr['Low']), 4)
                })
        elif curr['Close'] > curr['Open'] and nxt['Close'] < nxt['Open']:
            if nxt['Close'] < curr['Low'] and (nxt['Open'] - nxt['Close']) > 1.5 * (curr['Close'] - curr['Open']):
                obs.append({
                    'Type': 'Bearish OB',
                    'Time': curr['Time'],
                    'High': round(float(curr['High']), 4),
                    'Low': round(float(curr['Low']), 4)
                })
    return obs[-max_obs:]

# F&O ATM Strike Helper (India Indices)
def get_fo_suggestion(symbol, spot_price, direction):
    if symbol not in INDEX_FO_CONFIG:
        return None
    cfg = INDEX_FO_CONFIG[symbol]
    atm = int(round(spot_price / cfg['step']) * cfg['step'])
    opt = "CE" if "BUY" in direction else "PE"
    return f"{cfg['name']} {atm} {opt} (1 Lot = {cfg['lot']})"

# 4. Trade Setup, Confidence Score & Position Sizing
def generate_trade_plan(df, obs, fvgs, bos_list, htf_trend, symbol, capital, risk_pct, rr1, rr2):
    last_price = float(df['Close'].iloc[-1])
    last_ema = float(df['EMA50'].iloc[-1])
    last_rsi = float(df['RSI'].iloc[-1]) if pd.notna(df['RSI'].iloc[-1]) else 50.0
    trend = "BULLISH 🟢" if last_price > last_ema else "BEARISH 🔴"
    decimals = 4 if last_price < 10 else 2

    if not obs:
        return None, last_price, trend, "Koi strong Order Block detect nahi hua."

    latest_ob = obs[-1]
    score = 0
    has_fvg = False

    if latest_ob['Type'] == 'Bullish OB' and last_price > last_ema:
        entry = latest_ob['High']
        sl = round(latest_ob['Low'] * 0.999, decimals)
        risk_per_unit = entry - sl
        t1 = round(entry + (risk_per_unit * rr1), decimals)
        t2 = round(entry + (risk_per_unit * rr2), decimals)
        direction = "BUY / LONG 🟢"
        score += 35
        if fvgs and "Bullish" in fvgs[-1]['Type']:
            score += 25
            has_fvg = True
        if bos_list and "Bullish" in bos_list[-1]['Type']:
            score += 15
        if "BULLISH" in htf_trend:
            score += 15
        if 45 <= last_rsi <= 70:
            score += 10

    elif latest_ob['Type'] == 'Bearish OB' and last_price < last_ema:
        entry = latest_ob['Low']
        sl = round(latest_ob['High'] * 1.001, decimals)
        risk_per_unit = sl - entry
        t1 = round(entry - (risk_per_unit * rr1), decimals)
        t2 = round(entry - (risk_per_unit * rr2), decimals)
        direction = "SELL / SHORT 🔴"
        score += 35
        if fvgs and "Bearish" in fvgs[-1]['Type']:
            score += 25
            has_fvg = True
        if bos_list and "Bearish" in bos_list[-1]['Type']:
            score += 15
        if "BEARISH" in htf_trend:
            score += 15
        if 30 <= last_rsi <= 55:
            score += 10
    else:
        return None, last_price, trend, f"Wait: Latest OB ({latest_ob['Type']}) aur 50 EMA Trend ({trend}) align nahi ho rahe."

    risk_amount = capital * (risk_pct / 100)
    qty = round(risk_amount / risk_per_unit, 2) if (risk_per_unit > 0 and last_price > 1000) else (int(risk_amount / risk_per_unit) if risk_per_unit > 0 else 0)
    grade = "A+ 🔥" if score >= 80 else ("B ✅" if score >= 60 else "C ⚠️")

    plan = {
        'direction': direction,
        'ob_type': latest_ob['Type'],
        'entry': round(entry, decimals),
        'sl': sl,
        't1': t1,
        't2': t2,
        'risk_pts': round(risk_per_unit, decimals),
        'risk_amt': round(risk_amount, 2),
        'qty': qty,
        'score': score,
        'grade': grade,
        'has_fvg': has_fvg,
        'rsi': round(last_rsi, 1),
        'fo_pick': get_fo_suggestion(symbol, last_price, direction)
    }
    return plan, last_price, trend, None

# 5. Strategy Backtester
def run_backtest(df, rr_target=2.0):
    trades = []
    in_trade = False
    trade = {}

    for i in range(50, len(df) - 1):
        row = df.iloc[i]
        prev = df.iloc[i - 1]

        if not in_trade:
            if prev['Close'] < prev['Open'] and row['Close'] > row['Open']:
                if row['Close'] > prev['High'] and row['Close'] > row['EMA50'] and (row['Close'] - row['Open']) > 1.5 * (prev['Open'] - prev['Close']):
                    entry = float(row['Close'])
                    sl = float(prev['Low']) * 0.999
                    risk = entry - sl
                    if risk > 0:
                        in_trade = True
                        trade = {'Type': 'LONG', 'EntryTime': row['Time'], 'Entry': round(entry, 2), 'SL': round(sl, 2), 'Target': round(entry + risk * rr_target, 2)}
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
st.sidebar.title("⚙️ Pro Setup Controls")

# Market Region Switcher
market_region = st.sidebar.radio(
    "🌍 Market Select Karein",
    ["🇮🇳 Indian Market (NSE/BSE)", "🇺🇸 USD / Global Market"],
    index=0
)

is_usd = "USD" in market_region
curr_sym = "$" if is_usd else "₹"
active_watchlist = USD_WATCHLIST if is_usd else INDIA_WATCHLIST

col_tf, col_pd = st.sidebar.columns(2)
with col_tf:
    interval = st.selectbox("Timeframe", ["5m", "15m", "30m", "1h", "1d"], index=1)
with col_pd:
    period_options = ["1d", "5d", "1mo"] if interval in ["5m", "15m", "30m"] else ["1mo", "3mo", "6mo", "1y"]
    period = st.selectbox("Data Period", period_options, index=1 if len(period_options) > 1 else 0)

st.sidebar.markdown("---")
st.sidebar.subheader("💰 Risk Management")
default_cap = 10000 if is_usd else 100000
cap_step = 500 if is_usd else 5000
capital = st.sidebar.number_input(f"Trading Capital ({curr_sym})", min_value=100, value=default_cap, step=cap_step)
risk_pct = st.sidebar.slider("Risk per Trade (%)", min_value=0.5, max_value=5.0, value=1.0, step=0.5)
rr1 = st.sidebar.number_input("Target 1 (Risk:Reward)", min_value=1.0, value=2.0, step=0.5)
rr2 = st.sidebar.number_input("Target 2 (Risk:Reward)", min_value=1.5, value=3.0, step=0.5)

st.sidebar.markdown("---")
st.sidebar.subheader("📲 Telegram Alert Bot")
tg_token = st.sidebar.text_input("Bot Token", value=get_secret("TELEGRAM_BOT_TOKEN"), type="password", placeholder="123456:ABC-DEF...")
tg_chat_id = st.sidebar.text_input("Chat ID", value=get_secret("TELEGRAM_CHAT_ID"), placeholder="987654321")
only_ob_fvg = st.sidebar.checkbox("Sirf High-Prob (OB + FVG) par alert bhejein", value=True)

if st.sidebar.button("🔔 Test Telegram Alert", use_container_width=True):
    ok, msg = send_telegram_alert(tg_token, tg_chat_id, f"✅ *SMC Pro Trader Bot Connected!*\nActive Market: {market_region}")
    st.sidebar.success("Test message bhej diya gaya!") if ok else st.sidebar.error(f"Failed: {msg}")

if st.sidebar.button("🔄 Refresh Live Data", use_container_width=True):
    st.cache_data.clear()

# --- MAIN NAVIGATION ---
st.title(f"📈 SMC Pro Trader Terminal — {market_region}")
main_tab1, main_tab2, main_tab3 = st.tabs(["📊 Single Chart Analyzer", "🔍 Multi-Stock SMC Scanner", "📈 Strategy Backtester"])

# ==========================================
# TAB 1: SINGLE CHART ANALYZER
# ==========================================
with main_tab1:
    c1, c2, c3, c4, c5 = st.columns([2, 1, 1, 1, 1])
    with c1:
        if is_usd:
            market_options = [
                "NASDAQ 100 (^NDX)", "S&P 500 (^GSPC)", "Dow Jones (^DJI)",
                "Gold Futures (GC=F)", "Bitcoin (BTC-USD)", "Ethereum (ETH-USD)",
                "EUR/USD (EURUSD=X)", "USD/INR (USDINR=X)", "NVIDIA (NVDA)",
                "Custom USD Ticker"
            ]
            symbol_map = {
                "NASDAQ 100 (^NDX)": "^NDX", "S&P 500 (^GSPC)": "^GSPC", "Dow Jones (^DJI)": "^DJI",
                "Gold Futures (GC=F)": "GC=F", "Bitcoin (BTC-USD)": "BTC-USD", "Ethereum (ETH-USD)": "ETH-USD",
                "EUR/USD (EURUSD=X)": "EURUSD=X", "USD/INR (USDINR=X)": "USDINR=X", "NVIDIA (NVDA)": "NVDA"
            }
        else:
            market_options = ["Bank Nifty (^NSEBANK)", "Nifty 50 (^NSEI)", "Sensex (^BSESN)", "Custom NSE/BSE Stock"]
            symbol_map = {"Bank Nifty (^NSEBANK)": "^NSEBANK", "Nifty 50 (^NSEI)": "^NSEI", "Sensex (^BSESN)": "^BSESN"}

        market_choice = st.selectbox("Market / Asset Select Karein", market_options)
    with c2:
        show_ob = st.checkbox("Order Blocks (OB)", value=True)
    with c3:
        show_fvg = st.checkbox("Fair Value Gaps (FVG)", value=True)
    with c4:
        show_pdh = st.checkbox("PDH / PDL + BOS", value=True)
    with c5:
        show_ema = st.checkbox("50 EMA Line", value=True)

    if "Custom" in market_choice:
        placeholder_sym = "TSLA" if is_usd else "RELIANCE.NS"
        symbol = st.text_input(f"Symbol dalein (e.g. {placeholder_sym})", value=placeholder_sym).strip().upper()
    else:
        symbol = symbol_map[market_choice]

    with st.spinner(f"{symbol} ka data load ho raha hai..."):
        df = get_market_data(symbol, period, interval)
        htf_trend, htf_int = get_htf_trend(symbol, interval)

    if df is None:
        st.error("Data fetch nahi ho paya. Symbol check karein.")
    else:
        fvgs = detect_fvg(df)
        obs = detect_order_blocks(df)
        bos_list = detect_bos(df)
        pdh, pdl = get_pdh_pdl(df)
        plan, last_price, trend, wait_msg = generate_trade_plan(df, obs, fvgs, bos_list, htf_trend, symbol, capital, risk_pct, rr1, rr2)

        m1, m2, m3, m4, m5 = st.columns(5)
        prev_close = float(df['Close'].iloc[-2]) if len(df) > 1 else last_price
        price_diff = round(last_price - prev_close, 4 if last_price < 10 else 2)

        m1.metric("Current Price", f"{curr_sym}{last_price:,.2f}" if last_price >= 10 else f"{curr_sym}{last_price:.4f}", f"{price_diff:+}")
        m2.metric("50 EMA Trend", trend, f"HTF ({htf_int}): {htf_trend}")
        m3.metric("Active Signal", plan['direction'] if plan else "WAIT ⏳")
        m4.metric("Pro Score", f"{plan['score']}% ({plan['grade']})" if plan else "—", f"RSI: {plan['rsi']}" if plan else None)
        m5.metric("Recommended Qty", f"{plan['qty']} units" if plan else "—", f"Max Risk: {curr_sym}{plan['risk_amt']:,.0f}" if plan else None)

        if plan:
            fo_str = f" | 📌 **F&O:** `{plan['fo_pick']}`" if plan['fo_pick'] else ""
            col_b1, col_b2 = st.columns([4, 1])
            with col_b1:
                st.success(f"**{plan['grade']} Setup ({plan['ob_type']}):** Entry `{curr_sym}{plan['entry']}` | SL `{curr_sym}{plan['sl']}` | **T1 (1:{rr1}):** `{curr_sym}{plan['t1']}` | **T2 (1:{rr2}):** `{curr_sym}{plan['t2']}`{fo_str}")
            with col_b2:
                if st.button("📲 Send to Telegram", use_container_width=True):
                    fo_tg = f"\n📌 *F&O Strike:* {plan['fo_pick']}" if plan['fo_pick'] else ""
                    alert_text = (
                        f"🚨 *SMC PRO ALERT: {symbol}* ({interval})\n"
                        f"━━━━━━━━━━━━━━━\n"
                        f"📊 *Signal:* {plan['direction']}\n"
                        f"⭐ *Score:* {plan['score']}% ({plan['grade']}) | HTF: {htf_trend}\n"
                        f"💰 *LTP:* {curr_sym}{last_price:,.2f}{fo_tg}\n"
                        f"🎯 *Entry:* {curr_sym}{plan['entry']}\n"
                        f"🛑 *Stop Loss:* {curr_sym}{plan['sl']}\n"
                        f"✅ *Target 1 (1:{rr1}):* {curr_sym}{plan['t1']} _(50% Book)_\n"
                        f"🚀 *Target 2 (1:{rr2}):* {curr_sym}{plan['t2']} _(Full Exit)_\n"
                        f"📦 *Qty:* {plan['qty']} _(Risk: {curr_sym}{plan['risk_amt']})_"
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

        if show_pdh and pdh and pdl:
            fig.add_hline(y=pdh, line_dash="dot", line_color="yellow", annotation_text=f"PDH: {pdh}")
            fig.add_hline(y=pdl, line_dash="dot", line_color="cyan", annotation_text=f"PDL: {pdl}")

        if show_pdh and bos_list:
            for b in bos_list:
                b_color = "#00FF7F" if "Bullish" in b['Type'] else "#FF4B4B"
                fig.add_annotation(x=b['Time'], y=b['Price'], text="BOS", showarrow=True, arrowhead=2, font=dict(color=b_color, size=10), arrowcolor=b_color)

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

        sub1, sub2, sub3, sub4 = st.tabs(["📦 Order Blocks (OB)", "⚡ Fair Value Gaps (FVG)", "📐 Structure (BOS)", "📋 Profit Booking Rules"])
        with sub1:
            st.dataframe(pd.DataFrame(obs), use_container_width=True) if obs else st.info("Koi recent OB nahi mila.")
        with sub2:
            st.dataframe(pd.DataFrame(fvgs), use_container_width=True) if fvgs else st.info("Koi recent FVG nahi mila.")
        with sub3:
            st.dataframe(pd.DataFrame(bos_list), use_container_width=True) if bos_list else st.info("Koi recent BOS nahi mila.")
        with sub4:
            if plan:
                st.markdown(f"""
                * **Direction:** {plan['direction']} | **Grade:** {plan['grade']} ({plan['score']}%) | **HTF ({htf_int}):** {htf_trend}
                * **Entry:** `{curr_sym}{plan['entry']}` | **Stop Loss:** `{curr_sym}{plan['sl']}` *(Risk: {curr_sym}{plan['risk_pts']} pts)*
                * **Position Size:** `{plan['qty']}` qty *(Max Risk: {curr_sym}{plan['risk_amt']} — {risk_pct}% of {curr_sym}{capital:,})*
                * **Step 1 (T1 — `{curr_sym}{plan['t1']}`):** **50% quantity** profit book karein aur SL shift karke **Entry (`{curr_sym}{plan['entry']}`)** par le aayein.
                * **Step 2 (T2 — `{curr_sym}{plan['t2']}`):** Bachi hui **50% quantity** full profit book karein.
                """)
            else:
                st.info("Valid setup banne par detailed profit booking plan yahan dikhega.")

# ==========================================
# TAB 2: MULTI-STOCK SMC SCANNER + AUTO ALERTS
# ==========================================
with main_tab2:
    st.subheader(f"🔍 Live SMC Scanner — {market_region} ({interval})")

    col_w, col_f = st.columns([3, 1])
    with col_w:
        selected_stocks = st.multiselect("Scan Watchlist:", options=active_watchlist, default=active_watchlist)
    with col_f:
        signal_filter = st.selectbox("Signal Filter", ["All Active Setups", "A+ Setups Only (80%+)", "BUY / LONG Only", "SELL / SHORT Only", "Show All (Include WAIT)"])

    auto_send_tg = st.checkbox("📲 Scan complete hone par matching setups ka Telegram Alert auto-send karein", value=False)

    if st.button("🚀 Run Multi-Asset Scan", type="primary", use_container_width=True):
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

                if s_df is not None and len(s_df) > 15:
                    s_fvgs = detect_fvg(s_df)
                    s_obs = detect_order_blocks(s_df)
                    s_bos = detect_bos(s_df)
                    s_htf, _ = get_htf_trend(sym, interval)
                    s_plan, s_price, s_trend, _ = generate_trade_plan(s_df, s_obs, s_fvgs, s_bos, s_htf, sym, capital, risk_pct, rr1, rr2)

                    has_fvg_conf = s_plan['has_fvg'] if s_plan else False
                    fvg_confluence = "YES 🔥 (OB + FVG)" if has_fvg_conf else "No"

                    if auto_send_tg and s_plan:
                        should_send = has_fvg_conf if only_ob_fvg else True
                        if should_send:
                            fo_tg = f"\n📌 *F&O Strike:* {s_plan['fo_pick']}" if s_plan['fo_pick'] else ""
                            alert_msg = (
                                f"🚨 *SMC SCANNER ALERT: {sym}* ({interval})\n"
                                f"━━━━━━━━━━━━━━━\n"
                                f"📊 *Signal:* {s_plan['direction']}\n"
                                f"⭐ *Score:* {s_plan['score']}% ({s_plan['grade']}) | {fvg_confluence}\n"
                                f"💰 *LTP:* {curr_sym}{s_price:,.2f}{fo_tg}\n"
                                f"🎯 *Entry:* {curr_sym}{s_plan['entry']}\n"
                                f"🛑 *Stop Loss:* {curr_sym}{s_plan['sl']}\n"
                                f"✅ *T1 (1:{rr1}):* {curr_sym}{s_plan['t1']} _(50% Book)_\n"
                                f"🚀 *T2 (1:{rr2}):* {curr_sym}{s_plan['t2']} _(Full Exit)_\n"
                                f"📦 *Qty:* {s_plan['qty']} _(Risk: {curr_sym}{s_plan['risk_amt']})_"
                            )
                            ok, _ = send_telegram_alert(tg_token, tg_chat_id, alert_msg)
                            if ok:
                                alerts_sent += 1

                    results.append({
                        "Symbol": sym,
                        f"Price ({curr_sym})": round(s_price, 4 if s_price < 10 else 2),
                        "Trend (50 EMA)": s_trend,
                        "HTF Trend": s_htf,
                        "Signal": s_plan['direction'] if s_plan else "WAIT ⏳",
                        "Score": f"{s_plan['score']}% ({s_plan['grade']})" if s_plan else "0%",
                        "ScoreNum": s_plan['score'] if s_plan else 0,
                        "Confluence": fvg_confluence,
                        "F&O Pick": s_plan['fo_pick'] if (s_plan and s_plan['fo_pick']) else ("USD/Spot" if is_usd else "Cash"),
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
                res_df = pd.DataFrame(results).sort_values(by="ScoreNum", ascending=False)

                if signal_filter == "All Active Setups":
                    filtered_df = res_df[res_df["Signal"] != "WAIT ⏳"]
                elif signal_filter == "A+ Setups Only (80%+)":
                    filtered_df = res_df[res_df["ScoreNum"] >= 80]
                elif signal_filter == "BUY / LONG Only":
                    filtered_df = res_df[res_df["Signal"].str.contains("BUY")]
                elif signal_filter == "SELL / SHORT Only":
                    filtered_df = res_df[res_df["Signal"].str.contains("SELL")]
                else:
                    filtered_df = res_df

                buy_cnt = len(res_df[res_df["Signal"].str.contains("BUY")])
                sell_cnt = len(res_df[res_df["Signal"].str.contains("SELL")])
                conf_cnt = len(res_df[res_df["Confluence"].str.contains("YES")])
                aplus_cnt = len(res_df[res_df["ScoreNum"] >= 80])

                s1, s2, s3, s4 = st.columns(4)
                s1.metric("🟢 Bullish Setups", buy_cnt)
                s2.metric("🔴 Bearish Setups", sell_cnt)
                s3.metric("🔥 High-Prob (OB + FVG)", conf_cnt)
                s4.metric("⭐ A+ Setups (80%+)", aplus_cnt)

                if filtered_df.empty:
                    st.info("Selected filter ke hisaab se abhi koi active setup nahi mila.")
                else:
                    st.dataframe(filtered_df.drop(columns=["ScoreNum"]), use_container_width=True, hide_index=True)

# ==========================================
# TAB 3: STRATEGY BACKTESTER
# ==========================================
with main_tab3:
    st.subheader(f"📈 OB + 50 EMA Strategy Backtester ({market_region})")
    col_bt1, col_bt2 = st.columns(2)
    with col_bt1:
        bt_sym = st.selectbox("Backtest Symbol Select Karein", active_watchlist, index=0)
    with col_bt2:
        bt_rr = st.slider("Target Risk:Reward", 1.5, 4.0, 2.0, 0.5)

    if st.button("⚡ Run Backtest", type="primary"):
        bt_df = get_market_data(bt_sym, period, interval)
        if bt_df is not None:
            trades_df = run_backtest(bt_df, rr_target=bt_rr)
            if trades_df.empty:
                st.info("Is period/timeframe me koi complete trade nahi mila. Sidebar me Data Period badha kar (`1mo`) try karein.")
            else:
                total = len(trades_df)
                wins = len(trades_df[trades_df['Result'].str.contains("WIN")])
                win_rate = round((wins / total) * 100, 1)
                net_pts = round(trades_df['Points'].sum(), 2)

                b1, b2, b3, b4 = st.columns(4)
                b1.metric("Total Trades", total)
                b2.metric("Winning Trades", wins)
                b3.metric("Win Rate", f"{win_rate}%")
                b4.metric("Net Points", f"{net_pts:+.2f}")

                st.dataframe(trades_df, use_container_width=True, hide_index=True)
