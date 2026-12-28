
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
.stApp {
    background-color: #080b10;
    color: white;
}
h1, h2, h3 {
    color: #00e59b !important;
}
</style>
""", unsafe_allow_html=True)

st.title("⚡ AI TRADING TERMINAL")
st.caption("LIVE MARKET DATA | PAPER TRADING")

st.success("SYSTEM ONLINE — SIMULATION ONLY")

# Datos públicos del mercado
@st.cache_data(ttl=60)
def get_market_data():
    exchange = ccxt.binance({
        "enableRateLimit": True
    })
    candles = exchange.fetch_ohlcv(
        "BTC/USDT",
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
    df = get_market_data()
    price = df["Close"].iloc[-1]
    change = ((price / df["Close"].iloc[-2]) - 1) * 100

    a, b, c = st.columns(3)
    a.metric("BTC PRICE", f"${price:,.2f}")
    b.metric("1H CHANGE", f"{change:.2f}%")
    c.metric("VIRTUAL CAPITAL", "100.00 €")

    st.subheader("BTC/USDT — LIVE MARKET DATA")

    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df["Time"],
        open=df["Open"],
        high=df["High"],
        low=df["Low"],
        close=df["Close"],
        name="BTC"
    ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#080b10",
        plot_bgcolor="#080b10",
        height=450,
        xaxis_rangeslider_visible=False
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("AI AGENTS")
    for agent in [
        "RADAR AI",
        "ANALYST AI",
        "TREND AI",
        "SENTIMENT AI",
        "RISK AI",
        "EXECUTOR AI",
        "BOSS AI"
    ]:
        st.write("🟢", agent, "— READY (DEMO)")

    st.subheader("POSITIONS")
    st.info("No open positions.")

    st.subheader("TRADE HISTORY")
    st.info("No trades recorded.")

except Exception as e:
    st.error("Could not retrieve market data.")
    st.caption(str(e))

st.caption("AI TRADING TERMINAL | PAPER MODE | NO REAL ORDERS")




