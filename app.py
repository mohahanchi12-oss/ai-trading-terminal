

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
st.caption("MULTI-CRYPTO MARKET | PAPER TRADING")
st.success("SYSTEM ONLINE — SIMULATION ONLY")

@st.cache_data(ttl=60)
def get_ticker_data():
    exchange = ccxt.kraken({"enableRateLimit": True})
    symbols = ["BTC/USD", "ETH/USD", "SOL/USD"]
    data = []

    for symbol in symbols:
        ticker = exchange.fetch_ticker(symbol)
        data.append({
            "CRYPTO": symbol,
            "PRICE USD": ticker["last"],
            "CHANGE 24H %": ticker.get("percentage")
        })

    return pd.DataFrame(data)

@st.cache_data(ttl=60)
def get_chart_data(symbol):
    exchange = ccxt.kraken({"enableRateLimit": True})
    candles = exchange.fetch_ohlcv(
        symbol,
        timeframe="1h",
        limit=100
    )

    df = pd.DataFrame(
        candles,
        columns=["Time", "Open", "High", "Low", "Close", "Volume"]
    )
    df["Time"] = pd.to_datetime(df["Time"], unit="ms")
    return df

try:
    market = get_ticker_data()

    st.subheader("RADAR AI — MARKET SCANNER")
    st.dataframe(
        market,
        use_container_width=True,
        hide_index=True
    )

    btc = market.loc[market["CRYPTO"] == "BTC/USD", "PRICE USD"].iloc[0]

    a, b, c = st.columns(3)
    a.metric("BITCOIN", f"${btc:,.2f}")
    b.metric("VIRTUAL CAPITAL", "100.00 €")
    c.metric("OPEN POSITIONS", "0 / 2")

    st.divider()

    st.subheader("MARKET CHART")
    selected = st.selectbox(
        "Choose cryptocurrency",
        ["BTC/USD", "ETH/USD", "SOL/USD"]
    )

    df = get_chart_data(selected)

    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df["Time"],
        open=df["Open"],
        high=df["High"],
        low=df["Low"],
        close=df["Close"],
        name=selected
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

    agents = [
        "RADAR AI",
        "ANALYST AI",
        "TREND AI",
        "SENTIMENT AI",
        "RISK AI",
        "EXECUTOR AI",
        "BOSS AI"
    ]

    for agent in agents:
        st.write("🟢", agent, "— DEMO")

    st.subheader("OPEN POSITIONS")
    st.info("No open positions.")

    st.subheader("TRADE HISTORY")
    st.info("No trades recorded.")

except Exception as e:
    st.error("Market data error")
    st.code(str(e))

st.caption("AI TRADING TERMINAL | PAPER MODE | NO REAL ORDERS")


