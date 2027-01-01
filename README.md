# smc-dashboard-
# 📈 SMC Pro Trader Terminal (NSE / BSE)

An institutional-grade **Smart Money Concepts (SMC)** trading dashboard and multi-stock scanner built with **Streamlit**, **Plotly**, and **yFinance** for Indian Stock Markets (Nifty 50, Bank Nifty, Sensex & NSE/BSE Stocks).

## 🔥 Key Features
- **SMC Auto Markings:** Order Blocks (OB), Fair Value Gaps (FVG), Break of Structure (BOS), and Previous Day High/Low (PDH/PDL) liquidity zones.
- **Multi-Timeframe (MTF) Confluence:** Automatically checks Higher Timeframe (HTF) 50 EMA trend alongside RSI and OB/FVG alignment.
- **Pro Confidence Score (0–100%):** Grades every setup (`A+ 🔥`, `B ✅`, `C ⚠️`) to filter out weak signals.
- **F&O Auto Strike Helper:** Suggests ATM CE/PE strikes and lot sizes for Nifty, Bank Nifty, and Sensex.
- **Multi-Stock Scanner:** Scans top Nifty stocks and indices in one click with BUY/SELL and A+ filters.
- **Strategy Backtester:** Tests OB + 50 EMA strategy on historical data with Win Rate (%) and Net Points report.
- **Telegram Alert Bot:** Instant trade alerts with Entry, Stop Loss, Target 1 (1:2), Target 2 (1:3), and Position Size.

## 🚀 Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
