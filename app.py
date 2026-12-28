
import streamlit as st
import pandas as pd
import numpy as np
import ccxt
import plotly.graph_objects as go
import json
import os
from datetime import datetime
from streamlit_autorefresh import st_autorefresh

# ==========================================
# CONFIGURACION
# ==========================================

st.set_page_config(
    page_title="AI TRADING TERMINAL",
    page_icon="📈",
    layout="wide"
)

st_autorefresh(interval=60000, key="refresh")

STATE_FILE = "paper_trading.json"
SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD"]

INITIAL_CAPITAL = 100.0
MAX_INVESTMENT = 25.0
MAX_POSITIONS = 2
STOP_LOSS = -3.0
TAKE_PROFIT = 6.0

st.markdown("""
<style>
.stApp {
    background-color: #080d12;
    color: white;
}
[data-testid="stMetric"] {
    background-color: #111a22;
    padding: 15px;
    border-radius: 10px;
}
h1, h2, h3 {
    color: #00e676;
}
</style>
""", unsafe_allow_html=True)


# ==========================================
# PERSISTENCIA
# ==========================================

def default_state():
    return {
        "paper_cash": INITIAL_CAPITAL,
        "positions": [],
        "history": []
    }


def load_state():
    if not os.path.exists(STATE_FILE):
        return default_state()

    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)

        if not isinstance(data, dict):
            return default_state()

        data.setdefault("paper_cash", INITIAL_CAPITAL)
        data.setdefault("positions", [])
        data.setdefault("history", [])

        return data

    except Exception:
        return default_state()


def save_state():
    temp = STATE_FILE + ".tmp"

    with open(temp, "w") as f:
        json.dump(st.session_state.paper_data, f, indent=4)

    os.replace(temp, STATE_FILE)


if "paper_data" not in st.session_state:
    st.session_state.paper_data = load_state()

data = st.session_state.paper_data


# ==========================================
# MERCADO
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
            "timestamp", "open", "high",
            "low", "close", "volume"
        ]
    )

    df["timestamp"] = pd.to_datetime(
        df["timestamp"], unit="ms"
    )

    return df


def safe_market_data(symbol):
    try:
        return get_market_data(symbol), None
    except Exception as error:
        return None, str(error)


def analyze_market(df):
    df = df.copy()

    df["EMA20"] = df["close"].ewm(
        span=20, adjust=False
    ).mean()

    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    df["RSI"] = (
        100 - (100 / (1 + rs))
    ).fillna(50)

    price = float(df["close"].iloc[-1])
    ema = float(df["EMA20"].iloc[-1])
    rsi = float(df["RSI"].iloc[-1])

    if price > ema and rsi < 70:
        signal = "COMPRA"
    elif price < ema or rsi > 75:
        signal = "EVITAR"
    else:
        signal = "ESPERAR"

    trend = "ALCISTA" if price > ema else "BAJISTA"

    return df, signal, trend, rsi


# ==========================================
# RADAR
# ==========================================

market_data = {}
radar_results = []

for symbol in SYMBOLS:
    df, error = safe_market_data(symbol)

    if df is not None:
        analyzed, signal, trend, rsi = analyze_market(df)

        market_data[symbol] = analyzed

        radar_results.append({
            "Activo": symbol,
            "Precio": float(analyzed["close"].iloc[-1]),
            "RSI": round(rsi, 2),
            "Tendencia": trend,
            "Señal": signal
        })

    else:
        radar_results.append({
            "Activo": symbol,
            "Precio": "N/D",
            "RSI": "N/D",
            "Tendencia": "SIN DATOS",
            "Señal": "ESPERAR"
        })


# ==========================================
# CIERRES AUTOMATICOS
# ==========================================

remaining_positions = []
closed_positions = []

for position in data["positions"]:

    symbol = position["symbol"]

    if symbol not in market_data:
        remaining_positions.append(position)
        continue

    current_price = float(
        market_data[symbol]["close"].iloc[-1]
    )

    entry = float(position["entry"])
    amount = float(position["amount"])
    quantity = float(position["quantity"])

    current_value = quantity * current_price
    pnl_percent = (
        (current_price / entry) - 1
    ) * 100

    reason = None

    if pnl_percent <= STOP_LOSS:
        reason = "STOP LOSS"

    elif pnl_percent >= TAKE_PROFIT:
        reason = "TAKE PROFIT"

    if reason:

        pnl = current_value - amount

        data["paper_cash"] += current_value

        closed_positions.append({
            "symbol": symbol,
            "entry": entry,
            "exit": current_price,
            "amount": amount,
            "pnl": pnl,
            "pnl_percent": pnl_percent,
            "reason": reason,
            "date": datetime.now().isoformat()
        })

    else:
        remaining_positions.append(position)

data["positions"] = remaining_positions

if closed_positions:
    data["history"].extend(closed_positions)
    save_state()


# ==========================================
# CABECERA
# ==========================================

st.title("📈 AI TRADING TERMINAL")

st.caption(
    "VERSION 4.0 | AUTOMATED PAPER TRADING"
)

if closed_positions:
    for trade in closed_positions:
        st.success(
            f"{trade['symbol']} cerrado por "
            f"{trade['reason']} | "
            f"{trade['pnl']:+.2f} USDT"
        )


# ==========================================
# CAPITAL
# ==========================================

cash = float(data["paper_cash"])
positions = data["positions"]
history = data["history"]

positions_value = 0.0
unrealized_pnl = 0.0

for position in positions:

    symbol = position["symbol"]
    amount = float(position["amount"])

    if symbol in market_data:

        current_price = float(
            market_data[symbol]["close"].iloc[-1]
        )

        value = (
            float(position["quantity"]) * current_price
        )

        positions_value += value
        unrealized_pnl += value - amount

    else:
        positions_value += amount

equity = cash + positions_value
total_pnl = equity - INITIAL_CAPITAL

c1, c2, c3, c4 = st.columns(4)

c1.metric("CAPITAL", f"{equity:.2f} USDT")
c2.metric("EFECTIVO", f"{cash:.2f} USDT")
c3.metric("P/L ABIERTO", f"{unrealized_pnl:+.2f} USDT")
c4.metric("RESULTADO TOTAL", f"{total_pnl:+.2f} USDT")


# ==========================================
# RADAR AI
# ==========================================

st.divider()
st.subheader("🔎 RADAR AI")

st.dataframe(
    pd.DataFrame(radar_results),
    use_container_width=True,
    hide_index=True
)


# ==========================================
# ANALYST AI
# ==========================================

st.divider()
st.subheader("🧠 ANALYST AI")

selected = st.selectbox("Seleccionar activo", SYMBOLS)
selected_df = market_data.get(selected)

if selected_df is not None:

    analyzed, signal, trend, rsi = analyze_market(selected_df)

    price = float(analyzed["close"].iloc[-1])
    ema = float(analyzed["EMA20"].iloc[-1])

    a, b, c = st.columns(3)
    a.metric("PRECIO", f"{price:.6f}")
    b.metric("RSI", f"{rsi:.2f}")
    c.metric("SEÑAL", signal)

    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=analyzed["timestamp"],
        open=analyzed["open"],
        high=analyzed["high"],
        low=analyzed["low"],
        close=analyzed["close"],
        name="Precio"
    ))

    fig.add_trace(go.Scatter(
        x=analyzed["timestamp"],
        y=analyzed["EMA20"],
        name="EMA20"
    ))

    fig.update_layout(
        template="plotly_dark",
        height=450,
        xaxis_rangeslider_visible=False
    )

    st.plotly_chart(fig, use_container_width=True)

else:
    signal = "SIN DATOS"
    trend = "SIN DATOS"
    price = None
    st.warning("No hay datos para este activo.")


# ==========================================
# TREND AI
# ==========================================

st.divider()
st.subheader("📊 TREND AI")

st.write(f"Activo: {selected}")
st.write(f"Tendencia: {trend}")


# ==========================================
# SENTIMENT AI
# ==========================================

st.divider()
st.subheader("🌐 SENTIMENT AI")

st.info(
    "Pendiente de conectar a una fuente externa "
    "de sentimiento."
)


# ==========================================
# RISK AI
# ==========================================

st.divider()
st.subheader("🛡️ RISK AI")

st.write(f"Stop Loss: **{STOP_LOSS}%**")
st.write(f"Take Profit: **+{TAKE_PROFIT}%**")
st.write(f"Riesgo máximo configurado: **2 posiciones**")


# ==========================================
# EXECUTOR AI
# ==========================================

st.divider()
st.subheader("🤖 EXECUTOR AI — PAPER MODE")

st.write(f"Efectivo: **{cash:.2f} USDT**")

investment = st.number_input(
    "Inversión simulada (USDT)",
    min_value=1.0,
    max_value=MAX_INVESTMENT,
    value=25.0,
    step=1.0
)

if st.button("🟢 BUY — SIMULATION ONLY"):

    if selected_df is None:
        st.error("No hay precio disponible.")

    elif len(positions) >= MAX_POSITIONS:
        st.error("Máximo de posiciones alcanzado.")

    elif investment > cash:
        st.error("Efectivo insuficiente.")

    else:

        entry = float(
            selected_df["close"].iloc[-1]
        )

        data["positions"].append({
            "symbol": selected,
            "entry": entry,
            "amount": float(investment),
            "quantity": float(investment) / entry,
            "date": datetime.now().isoformat()
        })

        data["paper_cash"] -= float(investment)

        save_state()

        st.success("Compra simulada guardada.")
        st.rerun()


# ==========================================
# OPEN POSITIONS
# ==========================================

st.divider()
st.subheader("📂 OPEN POSITIONS")

if positions:

    for i, position in enumerate(positions):

        symbol = position["symbol"]
        entry = float(position["entry"])
        amount = float(position["amount"])

        if symbol in market_data:

            current_price = float(
                market_data[symbol]["close"].iloc[-1]
            )

            value = (
                float(position["quantity"]) * current_price
            )

            pnl = value - amount

            pnl_percent = (
                current_price / entry - 1
            ) * 100

        else:
            current_price = entry
            value = amount
            pnl = 0.0
            pnl_percent = 0.0

        a, b, c, d = st.columns(4)

        a.write(f"**{symbol}**")
        b.write(f"Entrada: {entry:.8f}")
        c.write(f"Actual: {current_price:.8f}")

        d.metric(
            "P/L",
            f"{pnl:+.4f} USDT",
            delta=f"{pnl_percent:+.2f}%"
        )

        st.caption(
            f"Stop: {STOP_LOSS}% | "
            f"Take Profit: +{TAKE_PROFIT}%"
        )

        if st.button("🔴 SELL — CLOSE", key=f"sell_{i}"):

            data["paper_cash"] += value

            history.append({
                "symbol": symbol,
                "entry": entry,
                "exit": current_price,
                "amount": amount,
                "pnl": pnl,
                "pnl_percent": pnl_percent,
                "reason": "CIERRE MANUAL",
                "date": datetime.now().isoformat()
            })

            positions.pop(i)

            save_state()
            st.rerun()

else:
    st.info("No hay posiciones abiertas.")


# ==========================================
# HISTORIAL
# ==========================================

st.divider()
st.subheader("📜 TRADE HISTORY")

if history:
    st.dataframe(
        pd.DataFrame(history),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("Todavía no hay operaciones cerradas.")


# ==========================================
# BOSS AI
# ==========================================

st.divider()
st.subheader("👑 BOSS AI")

st.write(f"Activo: **{selected}**")
st.write(f"Señal: **{signal}**")
st.write(f"Tendencia: **{trend}**")
st.write(f"Patrimonio virtual: **{equity:.2f} USDT**")

if signal == "COMPRA":
    st.success("Condiciones técnicas favorables.")
elif signal == "EVITAR":
    st.warning("Condiciones técnicas desfavorables.")
else:
    st.info("Esperar confirmación.")

st.caption(
    "AI TRADING TERMINAL 4.0 | PAPER MODE | NO REAL ORDERS"
)







