
import streamlit as st
import ccxt
import pandas as pd
import plotly.graph_objects as go

# ==========================================
# 1. CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI TRADING TERMINAL",
    page_icon="📈",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background-color: #080b10;
    color: white;
}
h1, h2, h3 {
    color: #00e59b !important;
}
[data-testid="stMetric"] {
    background: #111820;
    border: 1px solid #263442;
    padding: 12px;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)

st.title("⚡ AI TRADING TERMINAL")
st.caption("MULTI-AGENT CRYPTO TERMINAL")
st.success("SYSTEM ONLINE — PAPER TRADING ONLY")

SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD"]

# ==========================================
# 2. PAPER ACCOUNT
# ==========================================

if "paper_cash" not in st.session_state:
    st.session_state.paper_cash = 100.0

if "paper_positions" not in st.session_state:
    st.session_state.paper_positions = []

if "paper_history" not in st.session_state:
    st.session_state.paper_history = []

# ==========================================
# 3. MARKET DATA
# ==========================================

@st.cache_data(ttl=60)
def get_market_data(symbol):
    exchange = ccxt.kraken({
        "enableRateLimit": True,
        "timeout": 15000
    })

    candles = exchange.fetch_ohlcv(
        symbol,
        timeframe="1h",
        limit=100
    )

    df = pd.DataFrame(
        candles,
        columns=[
            "Time", "Open", "High",
            "Low", "Close", "Volume"
        ]
    )

    df["Time"] = pd.to_datetime(
        df["Time"], unit="ms"
    )

    return df


def safe_market_data(symbol):
    try:
        return get_market_data(symbol), None
    except Exception as error:
        return None, str(error)


# ==========================================
# 4. ANALYST AI
# ==========================================

def analyze_market(df):
    df = df.copy()

    df["EMA20"] = df["Close"].ewm(
        span=20,
        adjust=False
    ).mean()

    delta = df["Close"].diff()

    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.rolling(14).mean()
    avg_loss = losses.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, float("nan"))
    df["RSI"] = 100 - (100 / (1 + rs))

    if (avg_loss.iloc[-1] == 0
            and avg_gain.iloc[-1] > 0):
        df.loc[df.index[-1], "RSI"] = 100

    price = float(df["Close"].iloc[-1])
    ema = float(df["EMA20"].iloc[-1])
    rsi = df["RSI"].iloc[-1]

    if pd.isna(rsi):
        signal = "ESPERAR"
    elif price > ema and 50 < rsi < 70:
        signal = "COMPRA"
    elif rsi >= 70:
        signal = "EVITAR"
    elif rsi <= 30:
        signal = "VIGILAR"
    else:
        signal = "ESPERAR"

    trend = "ALCISTA" if price > ema else "BAJISTA"

    return df, rsi, signal, trend


# ==========================================
# 5. RADAR AI
# ==========================================

st.divider()
st.header("📡 RADAR AI — MARKET SCANNER")

market_data = {}
radar_results = []

for symbol in SYMBOLS:
    df, error = safe_market_data(symbol)

    if df is not None:
        market_data[symbol] = df
        analyzed, rsi, signal, trend = analyze_market(df)

        radar_results.append({
            "CRYPTO": symbol,
            "PRICE USD": round(float(df["Close"].iloc[-1]), 4),
            "RSI": round(float(rsi), 2)
            if pd.notna(rsi) else None,
            "TREND": trend,
            "SIGNAL": signal
        })
    else:
        radar_results.append({
            "CRYPTO": symbol,
            "PRICE USD": "Unavailable",
            "RSI": "-",
            "TREND": "UNKNOWN",
            "SIGNAL": "NO DATA"
        })

radar = pd.DataFrame(radar_results)

st.dataframe(
    radar,
    use_container_width=True,
    hide_index=True
)

# ==========================================
# 6. ANALYST AI
# ==========================================

st.divider()
st.header("📊 ANALYST AI — TECHNICAL ANALYSIS")

selected = st.selectbox(
    "Select cryptocurrency",
    SYMBOLS
)

selected_df = market_data.get(selected)
selected_signal = "NO DATA"
selected_trend = "UNKNOWN"
selected_rsi = None
current_price = None

if selected_df is not None:
    df, selected_rsi, selected_signal, selected_trend = (
        analyze_market(selected_df)
    )

    current_price = float(df["Close"].iloc[-1])

    a, b, c = st.columns(3)

    a.metric("PRICE", f"${current_price:,.4f}")
    b.metric(
        "RSI",
        f"{selected_rsi:.2f}"
        if pd.notna(selected_rsi) else "N/A"
    )
    c.metric("SIGNAL", selected_signal)

    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=df["Time"],
        open=df["Open"],
        high=df["High"],
        low=df["Low"],
        close=df["Close"],
        name=selected
    ))

    fig.add_trace(go.Scatter(
        x=df["Time"],
        y=df["EMA20"],
        name="EMA 20"
    ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#080b10",
        plot_bgcolor="#080b10",
        height=420,
        xaxis_rangeslider_visible=False
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )
else:
    st.warning("Market data unavailable for this asset.")

# ==========================================
# 7. TREND AI
# ==========================================

st.divider()
st.header("📈 TREND AI")

if selected_df is not None:
    st.metric("MARKET TREND", selected_trend)

    if selected_trend == "ALCISTA":
        st.success("Price is above EMA 20.")
    else:
        st.warning("Price is below EMA 20.")
else:
    st.info("Waiting for market data.")

# ==========================================
# 8. SENTIMENT AI
# ==========================================

st.divider()
st.header("🌐 SENTIMENT AI")

st.info(
    "Sentiment source not connected yet. "
    "No social sentiment data is being invented."
)

# ==========================================
# 9. RISK AI
# ==========================================

st.divider()
st.header("🛡️ RISK AI — RISK MANAGEMENT")

virtual_capital = 100.0
risk_percent = 1.0
stop_percent = 3.0
target_percent = 6.0

risk_amount = virtual_capital * risk_percent / 100

r1, r2, r3 = st.columns(3)

r1.metric("MAX RISK", f"{risk_amount:.2f} USDT")
r2.metric("STOP LOSS", "-3%")
r3.metric("TAKE PROFIT", "+6%")

risk_entry = st.number_input(
    "Example entry price (USDT)",
    min_value=0.01,
    value=100.0,
    step=1.0
)

risk_stop = risk_entry * 0.97
risk_target = risk_entry * 1.06
risk_size = risk_amount / 0.03

st.write(f"Position size example: {risk_size:.2f} USDT")
st.write(f"Stop Loss example: {risk_stop:.4f}")
st.write(f"Take Profit example: {risk_target:.4f}")

# ==========================================
# 10. EXECUTOR AI
# ==========================================

st.divider()
st.header("🤖 EXECUTOR AI — PAPER TRADING")

positions = st.session_state.paper_positions
cash = st.session_state.paper_cash

open_value = sum(
    p["amount"] for p in positions
)

unrealized_pnl = 0.0

for position in positions:
    position_df = market_data.get(position["symbol"])

    if position_df is not None:
        market_price = float(position_df["Close"].iloc[-1])
        unrealized_pnl += (
            market_price - position["entry"]
        ) * position["quantity"]

account_equity = cash + open_value + unrealized_pnl

e1, e2, e3 = st.columns(3)

e1.metric("VIRTUAL CASH", f"{cash:.2f} USDT")
e2.metric("OPEN POSITIONS", f"{len(positions)} / 2")
e3.metric("ACCOUNT EQUITY", f"{account_equity:.2f} USDT")

st.write("### Open simulated position")

trade_amount = st.number_input(
    "Investment (USDT)",
    min_value=1.0,
    max_value=25.0,
    value=25.0,
    step=1.0,
    key="investment_amount"
)

if st.button("🟢 BUY — SIMULATION ONLY"):

    if selected_df is None:
        st.error("Cannot buy: market price unavailable.")

    elif len(st.session_state.paper_positions) >= 2:
        st.warning("Maximum of 2 open positions.")

    elif trade_amount > st.session_state.paper_cash:
        st.warning("Not enough virtual cash.")

    else:
        entry = float(selected_df["Close"].iloc[-1])

        st.session_state.paper_positions.append({
            "symbol": selected,
            "entry": entry,
            "amount": trade_amount,
            "quantity": trade_amount / entry
        })

        st.session_state.paper_cash -= trade_amount

        st.success("Simulated position opened!")
        st.rerun()

# ==========================================
# 11. OPEN POSITIONS
# ==========================================

st.subheader("OPEN POSITIONS")

if not st.session_state.paper_positions:
    st.info("No open positions.")

for i, position in enumerate(
    st.session_state.paper_positions
):

    position_df = market_data.get(position["symbol"])

    if position_df is None:
        st.warning(
            f"Price unavailable for {position['symbol']}. "
            "Cannot calculate current PnL."
        )
        continue

    market_price = float(position_df["Close"].iloc[-1])

    pnl = (
        market_price - position["entry"]
    ) * position["quantity"]

    st.write(f"**{position['symbol']}**")

    p1, p2, p3 = st.columns(3)

    p1.metric("ENTRY", f"{position['entry']:.4f}")
    p2.metric("CURRENT", f"{market_price:.4f}")
    p3.metric("PNL", f"{pnl:+.2f} USDT")

    if st.button("🔴 SELL POSITION", key=f"sell_{i}"):

        st.session_state.paper_cash += (
            position["amount"] + pnl
        )

        st.session_state.paper_history.append({
            "Crypto": position["symbol"],
            "Entry": position["entry"],
            "Exit": market_price,
            "Profit/Loss": round(pnl, 4)
        })

        st.session_state.paper_positions.pop(i)
        st.rerun()

# ==========================================
# 12. TRADE HISTORY
# ==========================================

st.divider()
st.header("📜 TRADE HISTORY")

if st.session_state.paper_history:
    st.dataframe(
        pd.DataFrame(st.session_state.paper_history),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No closed trades yet.")

# ==========================================
# 13. BOSS AI
# ==========================================

st.divider()
st.header("🧠 BOSS AI — DECISION CENTER")

st.write(f"Selected asset: {selected}")
st.write(f"Technical signal: {selected_signal}")
st.write(f"Market trend: {selected_trend}")
st.write(f"Virtual equity: {account_equity:.2f} USDT")

if selected_signal == "COMPRA":
    st.success(
        "BOSS AI: Potential setup detected. "
        "Manual review before simulated entry."
    )
elif selected_signal == "EVITAR":
    st.warning(
        "BOSS AI: Conditions indicate caution."
    )
else:
    st.info(
        "BOSS AI: Waiting for a clearer setup."
    )

# ==========================================
# 14. FOOTER
# ==========================================

st.divider()

st.caption(
    "AI TRADING TERMINAL | VERSION 2.0 | "
    "PAPER MODE | NO REAL ORDERS"
)





