
import streamlit as st
import ccxt
import pandas as pd
import plotly.graph_objects as go

# ==========================================
# CONFIGURATION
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
    padding: 14px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

st.title("⚡ AI TRADING TERMINAL")
st.caption("AUTONOMOUS CRYPTO ANALYSIS | PAPER TRADING")
st.success("SYSTEM ONLINE — SIMULATION ONLY")

# ==========================================
# PAPER ACCOUNT
# ==========================================

if "paper_cash" not in st.session_state:
    st.session_state.paper_cash = 100.0
    st.session_state.paper_positions = []
    st.session_state.paper_history = []

# ==========================================
# MARKET DATA
# ==========================================

exchange = ccxt.kraken({
    "enableRateLimit": True
})

SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD"]

@st.cache_data(ttl=60)
def get_chart_data(symbol):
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
        df["Time"],
        unit="ms"
    )

    return df

# ==========================================
# TECHNICAL ANALYSIS
# ==========================================

def analyze_market(df):

    df = df.copy()

    df["EMA20"] = (
        df["Close"].ewm(span=20, adjust=False).mean()
    )

    delta = df["Close"].diff()

    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.rolling(14).mean()
    avg_loss = losses.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, float("nan"))

    df["RSI"] = 100 - (100 / (1 + rs))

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

    return df, rsi, signal

# ==========================================
# RADAR AI
# ==========================================

st.divider()
st.header("📡 RADAR AI — MARKET SCANNER")

try:

    radar_results = []

    for symbol in SYMBOLS:

        market_df = get_chart_data(symbol)
        market_df, rsi, signal = analyze_market(market_df)

        radar_results.append({
            "CRYPTO": symbol,
            "PRICE USD": round(
                float(market_df["Close"].iloc[-1]), 4
            ),
            "RSI": round(float(rsi), 2)
            if pd.notna(rsi) else None,
            "SIGNAL": signal
        })

    radar = pd.DataFrame(radar_results)

    st.dataframe(
        radar,
        use_container_width=True,
        hide_index=True
    )

    # ======================================
    # MARKET CHART
    # ======================================

    st.divider()
    st.header("📊 ANALYST AI — MARKET ANALYSIS")

    selected = st.selectbox(
        "Select cryptocurrency",
        SYMBOLS
    )

    df = get_chart_data(selected)
    df, rsi, signal = analyze_market(df)

    price = float(df["Close"].iloc[-1])

    col1, col2, col3 = st.columns(3)

    col1.metric("MARKET PRICE", f"${price:,.4f}")
    col2.metric(
        "RSI",
        f"{rsi:.2f}" if pd.notna(rsi) else "N/A"
    )
    col3.metric("SIGNAL", signal)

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
        height=450,
        xaxis_rangeslider_visible=False
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    # ======================================
    # RISK AI
    # ======================================

    st.divider()
    st.header("🛡️ RISK AI — RISK MANAGEMENT")

    capital = 100.0
    risk_percent = 1.0
    stop_percent = 3.0
    target_percent = 6.0

    risk_euros = capital * risk_percent / 100

    r1, r2, r3 = st.columns(3)

    r1.metric("MAX RISK", f"{risk_euros:.2f} €")
    r2.metric("STOP LOSS", "-3.0%")
    r3.metric("TAKE PROFIT", "+6.0%")

    st.write("**Position size calculator**")

    entry_price = st.number_input(
        "Simulated entry price (€)",
        min_value=0.01,
        value=100.0,
        step=1.0
    )

    stop_price = entry_price * 0.97
    target_price = entry_price * 1.06

    position_size = risk_euros / 0.03

    st.write(f"Position size: {position_size:.2f} €")
    st.write(f"Stop Loss: {stop_price:.4f} €")
    st.write(f"Take Profit: {target_price:.4f} €")

    # ======================================
    # EXECUTOR AI — PAPER TRADING
    # ======================================

    st.divider()
    st.header("🤖 EXECUTOR AI — SIMULATED TRADING")

    cash = st.session_state.paper_cash
    positions = st.session_state.paper_positions

    open_value = sum(
        p["amount"] for p in positions
    )

    unrealized_pnl = 0.0

    for p in positions:
        current_df = get_chart_data(p["symbol"])
        current_price = float(current_df["Close"].iloc[-1])
        unrealized_pnl += (
            current_price - p["entry"]
        ) * p["quantity"]

    account_value = cash + open_value + unrealized_pnl

    e1, e2, e3 = st.columns(3)

    e1.metric("VIRTUAL CASH", f"{cash:.2f} USDT")
    e2.metric("OPEN POSITIONS", f"{len(positions)} / 2")
    e3.metric("ACCOUNT EQUITY", f"{account_value:.2f} USDT")

    st.write("### Open simulated position")

    trade_amount = st.number_input(
        "Investment (USDT)",
        min_value=1.0,
        max_value=25.0,
        value=25.0,
        step=1.0,
        key="trade_amount"
    )

    if st.button("🟢 BUY — SIMULATION ONLY"):

        current_price = float(df["Close"].iloc[-1])

        if len(positions) >= 2:
            st.warning("Maximum of 2 open positions.")

        elif trade_amount > st.session_state.paper_cash:
            st.warning("Not enough virtual cash.")

        else:

            st.session_state.paper_positions.append({
                "symbol": selected,
                "entry": current_price,
                "amount": trade_amount,
                "quantity": trade_amount / current_price
            })

            st.session_state.paper_cash -= trade_amount

            st.success("PAPER BUY EXECUTED!")
            st.rerun()

    st.write("### OPEN POSITIONS")

    for i, position in enumerate(
        st.session_state.paper_positions
    ):

        current_df = get_chart_data(position["symbol"])
        current_price = float(current_df["Close"].iloc[-1])

        pnl = (
            current_price - position["entry"]
        ) * position["quantity"]

        st.write(f"**{position['symbol']}**")

        p1, p2, p3 = st.columns(3)

        p1.metric("ENTRY", f"{position['entry']:.4f}")
        p2.metric("CURRENT", f"{current_price:.4f}")
        p3.metric("PNL", f"{pnl:+.2f} USDT")

        if st.button(
            "🔴 SELL POSITION",
            key=f"sell_{i}"
        ):

            st.session_state.paper_cash += (
                position["amount"] + pnl
            )

            st.session_state.paper_history.append({
                "Crypto": position["symbol"],
                "Entry": position["entry"],
                "Exit": current_price,
                "Profit/Loss": round(pnl, 4)
            })

            st.session_state.paper_positions.pop(i)
            st.rerun()

    # ======================================
    # TRADE HISTORY
    # ======================================

    st.divider()
    st.subheader("📜 TRADE HISTORY")

    if st.session_state.paper_history:

        st.dataframe(
            pd.DataFrame(
                st.session_state.paper_history
            ),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No closed trades yet.")

    # ======================================
    # BOSS AI
    # ======================================

    st.divider()
    st.header("🧠 BOSS AI — SYSTEM OVERVIEW")

    st.write(f"Selected asset: {selected}")
    st.write(f"Technical signal: {signal}")
    st.write(f"Virtual account equity: {account_value:.2f} USDT")

    if signal == "COMPRA":
        st.success("BOSS AI: Potential setup detected. Review before simulation.")
    elif signal == "EVITAR":
        st.warning("BOSS AI: Risk conditions detected. Avoid new entry.")
    else:
        st.info("BOSS AI: Waiting for a clearer setup.")

except Exception as e:

    st.error("SYSTEM ERROR — MARKET OR ANALYSIS")
    st.code(str(e))

st.caption(
    "AI TRADING TERMINAL | PAPER MODE | NO REAL ORDERS"
)




