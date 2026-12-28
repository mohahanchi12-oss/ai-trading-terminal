
import streamlit as st
import pandas as pd
import numpy as np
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
    color: #ffffff;
}
[data-testid="stMetric"] {
    background: #111820;
    border: 1px solid #263442;
    padding: 18px;
    border-radius: 12px;
}
h1, h2, h3 {
    color: #00e59b !important;
}
</style>
""", unsafe_allow_html=True)

st.title("⚡ AI TRADING TERMINAL")
st.caption("AUTONOMOUS CRYPTO TRADING SYSTEM")

st.success("SYSTEM ONLINE — PAPER TRADING")

# Capital virtual
capital = 100.00
profit = 0.00
positions = 0

a, b, c, d = st.columns(4)

a.metric("ACCOUNT EQUITY", "100.00 €")
b.metric("TOTAL PNL", "0.00 €")
c.metric("OPEN POSITIONS", "0 / 2")
d.metric("WIN RATE", "0%")

st.divider()

left, right = st.columns([2, 1])

with left:
    st.subheader("MARKET CHART")

    prices = np.cumsum(np.random.randn(100)) + 100

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        y=prices,
        mode="lines",
        name="BTC",
        line=dict(color="#00e59b", width=2)
    ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#080b10",
        plot_bgcolor="#080b10",
        height=350
    )

    st.plotly_chart(fig, use_container_width=True)

with right:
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
        st.write("🟢", agent, "— READY")

st.divider()

st.subheader("OPEN POSITIONS")

st.info("No open positions. Waiting for market data.")

st.subheader("TRADE HISTORY")

st.info("No trades recorded yet.")

st.caption("AI TRADING TERMINAL | VERSION 1.0 | SIMULATION ONLY")
