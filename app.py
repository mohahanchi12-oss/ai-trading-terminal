

import streamlit as st
import ccxt
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(
    page_title="AI TRADING TERMINAL",
    page_icon="📈",
    layout="wide"
)

st.markdown("""
<style>
.stApp {background-color: #080b10; color: white;}
h1, h2, h3 {color: #00e59b !important;}
</style>
""", unsafe_allow_html=True)

st.title("⚡ AI TRADING TERMINAL")
st.caption("MARKET ANALYSIS | PAPER TRADING")
st.success("SYSTEM ONLINE — SIMULATION ONLY")

exchange = ccxt.kraken({"enableRateLimit": True})

@st.cache_data(ttl=60)
def get_chart_data(symbol):
    candles = exchange.fetch_ohlcv(
        symbol, timeframe="1h", limit=100
    )
    df = pd.DataFrame(
        candles,
        columns=["Time", "Open", "High", "Low", "Close", "Volume"]
    )
    df["Time"] = pd.to_datetime(df["Time"], unit="ms")
    return df

def analyze_market(df):
    df["EMA20"] = df["Close"].ewm(span=20).mean()

    delta = df["Close"].diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.rolling(14).mean()
    avg_loss = losses.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, float("nan"))
    df["RSI"] = 100 - (100 / (1 + rs))

    price = df["Close"].iloc[-1]
    ema = df["EMA20"].iloc[-1]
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

try:
    st.subheader("RADAR AI")

    symbols = ["BTC/USD", "ETH/USD", "SOL/USD"]
    results = []

    for symbol in symbols:
        df = get_chart_data(symbol)
        df, rsi, signal = analyze_market(df)

        results.append({
            "CRYPTO": symbol,
            "PRICE USD": round(df["Close"].iloc[-1], 4),
            "RSI": round(rsi, 2) if pd.notna(rsi) else None,
            "SIGNAL": signal
        })

    market = pd.DataFrame(results)
    st.dataframe(market, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("ANALYST AI")

    selected = st.selectbox("Choose cryptocurrency", symbols)

    df = get_chart_data(selected)
    df, rsi, signal = analyze_market(df)

    a, b, c = st.columns(3)
    a.metric("PRICE", f"${df['Close'].iloc[-1]:,.4f}")
    b.metric("RSI", f"{rsi:.2f}" if pd.notna(rsi) else "N/A")
    c.metric("SIGNAL", signal)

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

    st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("AI AGENTS")

    for agent in [
        "RADAR AI", "ANALYST AI", "TREND AI",
        "SENTIMENT AI", "RISK AI", "EXECUTOR AI", "BOSS AI"
    ]:
        st.write("🟢", agent, "— DEMO")

    # EXECUTOR AI — PAPER TRADING
    st.divider()
    st.subheader("🤖 EXECUTOR AI — SIMULATED TRADING")

    if "paper_cash" not in st.session_state:
        st.session_state.paper_cash = 100.0
        st.session_state.paper_positions = []
        st.session_state.paper_history = []

    cash = st.session_state.paper_cash
    positions = st.session_state.paper_positions

    st.metric("VIRTUAL CASH", f"{cash:.2f} USDT")
    st.metric("OPEN POSITIONS", f"{len(positions)} / 2")

    st.write("**Open simulated position**")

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
        elif trade_amount > cash:
            st.warning("Not enough virtual cash.")
        else:
            positions.append({
                "symbol": selected,
                "entry": current_price,
                "amount": trade_amount,
                "quantity": trade_amount / current_price
            })
            st.session_state.paper_cash -= trade_amount
            st.success("Simulated position opened!")

    st.write("**Open positions**")

    for i, position in enumerate(positions):
        market_price = float(
            get_chart_data(position["symbol"])["Close"].iloc[-1]
        )

        pnl = (
            (market_price - position["entry"])
            * position["quantity"]
        )

        st.write(
            f"{position['symbol']} | "
            f"Entry: {position['entry']:.4f} | "
            f"Current PnL: {pnl:+.2f} USDT"
        )

        if st.button("🔴 SELL POSITION", key=f"sell_{i}"):
            st.session_state.paper_cash += (
                position["amount"] + pnl
            )

            st.session_state.paper_history.append({
                "Crypto": position["symbol"],
                "Profit/Loss": round(pnl, 2)
            })

            positions.pop(i)
            st.rerun()

    st.write("**Closed trades**")

    if st.session_state.paper_history:
        st.dataframe(
            pd.DataFrame(st.session_state.paper_history),
            use_container_width=True
        )
    else:
        st.info("No closed trades yet.")

    st.subheader("PAPER TRADING")
    
    st.divider()
    st.subheader("🛡️ RISK AI — RISK MANAGEMENT")

    capital = 100.00
    risk_percent = 1.0
    stop_percent = 3.0
    target_percent = 6.0
    max_positions = 2

    risk_euros = capital * risk_percent / 100

    risk_a, risk_b, risk_c = st.columns(3)
    risk_a.metric("MAX RISK / TRADE", f"{risk_euros:.2f} €")
    risk_b.metric("STOP LOSS", f"-{stop_percent:.1f}%")
    risk_c.metric("TAKE PROFIT", f"+{target_percent:.1f}%")

    st.write("**Position size calculator**")

    entry_price = st.number_input(
        "Simulated entry price (€)",
        min_value=0.01,
        value=100.00,
        step=1.0
    )

    stop_price = entry_price * (1 - stop_percent / 100)
    target_price = entry_price * (1 + target_percent / 100)

    position_size = risk_euros / (stop_percent / 100)

    st.write(f"Simulated position size: {position_size:.2f} €")
    st.write(f"Stop Loss price: {stop_price:.4f} €")
    st.write(f"Take Profit price: {target_price:.4f} €")

    st.info(
        "RISK AI is calculating hypothetical risk. "
        "No orders are being placed."
    )

    st.metric("VIRTUAL CAPITAL", "100.00 €")
    st.info("No real orders. Signals are experimental.")

except Exception as e:
    st.error("Market analysis error")
    st.code(str(e))

st.caption("AI TRADING TERMINAL | PAPER MODE | NO REAL ORDERS")

