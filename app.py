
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

st_autorefresh(interval=60000, key="automatic_refresh")

STATE_FILE = "paper_trading.json"
SYMBOLS = ["BTC/USD", "ETH/USD", "SOL/USD"]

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
# PERSISTENCIA DE LA CUENTA
# ==========================================

def default_state():
    return {
        "paper_cash": 100.0,
        "positions": [],
        "history": []
    }


def load_state():
    if not os.path.exists(STATE_FILE):
        return default_state()

    try:
        with open(STATE_FILE, "r") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            return default_state()

        data.setdefault("paper_cash", 100.0)
        data.setdefault("positions", [])
        data.setdefault("history", [])

        return data

    except Exception:
        return default_state()


def save_state():
    temp_file = STATE_FILE + ".tmp"

    with open(temp_file, "w") as file:
        json.dump(st.session_state.paper_data, file, indent=4)

    os.replace(temp_file, STATE_FILE)


if "paper_data" not in st.session_state:
    st.session_state.paper_data = load_state()


# ==========================================
# DATOS DE MERCADO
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
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume"
        ]
    )

    df["timestamp"] = pd.to_datetime(
        df["timestamp"],
        unit="ms"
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
        span=20,
        adjust=False
    ).mean()

    delta = df["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    df["RSI"] = 100 - (100 / (1 + rs))

    df["RSI"] = df["RSI"].fillna(50)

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
# CARGAR MERCADOS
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
            "Precio": None,
            "RSI": None,
            "Tendencia": "SIN DATOS",
            "Señal": "ESPERAR"
        })


# ==========================================
# CABECERA
# ==========================================

st.title("📈 AI TRADING TERMINAL")

st.caption(
    "AUTOMATED MARKET ANALYSIS | PAPER TRADING ONLY"
)

data = st.session_state.paper_data

cash = float(data["paper_cash"])
positions = data["positions"]
history = data["history"]


# ==========================================
# CAPITAL Y RESULTADOS
# ==========================================

total_invested = sum(
    float(p["amount"]) for p in positions
)

unrealized_pnl = 0.0
positions_value = 0.0

for position in positions:
    symbol = position["symbol"]

    if symbol in market_data:
        current_price = float(
            market_data[symbol]["close"].iloc[-1]
        )

        quantity = float(position["quantity"])
        entry = float(position["entry"])

        current_value = quantity * current_price

        positions_value += current_value
        unrealized_pnl += current_value - float(position["amount"])

    else:
        positions_value += float(position["amount"])


equity = cash + positions_value
total_pnl = equity - 100.0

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

selected = st.selectbox(
    "Seleccionar activo",
    SYMBOLS
)

selected_df = market_data.get(selected)

if selected_df is not None:

    analyzed, signal, trend, rsi = analyze_market(selected_df)

    price = float(analyzed["close"].iloc[-1])
    ema = float(analyzed["EMA20"].iloc[-1])

    a1, a2, a3 = st.columns(3)

    a1.metric("PRECIO ACTUAL", f"{price:.6f}")
    a2.metric("RSI", f"{rsi:.2f}")
    a3.metric("SEÑAL", signal)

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
        name="EMA20",
        line=dict(width=2)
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
    rsi = None

    st.warning("No hay datos disponibles para este activo.")


# ==========================================
# TREND AI
# ==========================================

st.divider()
st.subheader("📊 TREND AI")

if selected_df is not None:
    st.write(f"Activo: **{selected}**")
    st.write(f"Tendencia: **{trend}**")
    st.write(f"Precio frente a EMA20: **{'Por encima' if price > ema else 'Por debajo'}**")
else:
    st.info("Esperando datos de mercado.")


# ==========================================
# SENTIMENT AI
# ==========================================

st.divider()
st.subheader("🌐 SENTIMENT AI")

st.info(
    "Módulo preparado. Actualmente no está conectado "
    "a una fuente externa de sentimiento."
)


# ==========================================
# RISK AI
# ==========================================

st.divider()
st.subheader("🛡️ RISK AI")

risk_capital = st.number_input(
    "Capital de referencia (USDT)",
    min_value=1.0,
    value=100.0
)

risk_percent = st.slider(
    "Riesgo por operación (%)",
    min_value=0.5,
    max_value=5.0,
    value=1.0
)

stop_percent = st.slider(
    "Stop Loss (%)",
    min_value=1.0,
    max_value=10.0,
    value=3.0
)

risk_amount = risk_capital * risk_percent / 100
position_size = risk_amount / (stop_percent / 100)

st.write(f"Riesgo estimado: **{risk_amount:.2f} USDT**")
st.write(f"Tamaño teórico de posición: **{position_size:.2f} USDT**")


# ==========================================
# EXECUTOR AI — PAPER TRADING
# ==========================================

st.divider()
st.subheader("🤖 EXECUTOR AI — PAPER MODE")

st.write(f"Efectivo disponible: **{cash:.2f} USDT**")

investment = st.number_input(
    "Inversión simulada (USDT)",
    min_value=1.0,
    max_value=25.0,
    value=25.0,
    step=1.0
)

if st.button("🟢 BUY — SIMULATION ONLY"):

    if selected_df is None:
        st.error("No hay precio disponible.")

    elif len(positions) >= 2:
        st.error("Máximo de 2 posiciones abiertas.")

    elif investment > cash:
        st.error("No tienes suficiente efectivo virtual.")

    else:
        entry_price = float(
            selected_df["close"].iloc[-1]
        )

        new_position = {
            "symbol": selected,
            "entry": entry_price,
            "amount": float(investment),
            "quantity": float(investment) / entry_price,
            "date": datetime.now().isoformat()
        }

        data["positions"].append(new_position)
        data["paper_cash"] -= float(investment)

        save_state()

        st.success("Compra simulada guardada correctamente.")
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
        quantity = float(position["quantity"])

        if symbol in market_data:

            current_price = float(
                market_data[symbol]["close"].iloc[-1]
            )

            current_value = quantity * current_price
            pnl = current_value - amount

        else:
            current_price = entry
            current_value = amount
            pnl = 0.0

        col1, col2, col3, col4 = st.columns(4)

        col1.write(f"**{symbol}**")
        col2.write(f"Entrada: {entry:.8f}")
        col3.write(f"Actual: {current_price:.8f}")

        col4.metric(
            "P/L",
            f"{pnl:+.4f} USDT",
            delta=f"{(pnl / amount * 100):+.2f}%"
        )

        st.write(f"Valor actual: {current_value:.4f} USDT")

        if st.button(
            f"🔴 SELL — CLOSE {symbol}",
            key=f"sell_{i}"
        ):

            data["paper_cash"] += current_value

            history.append({
                "symbol": symbol,
                "entry": entry,
                "exit": current_price,
                "amount": amount,
                "pnl": pnl,
                "date": datetime.now().isoformat()
            })

            positions.pop(i)

            save_state()
            st.rerun()

else:
    st.info("No hay posiciones abiertas.")


# ==========================================
# TRADE HISTORY
# ==========================================

st.divider()
st.subheader("📜 TRADE HISTORY")

if history:

    history_df = pd.DataFrame(history)

    st.dataframe(
        history_df,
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

st.write(f"Activo analizado: **{selected}**")
st.write(f"Señal actual: **{signal}**")
st.write(f"Tendencia: **{trend}**")
st.write(f"Patrimonio virtual: **{equity:.2f} USDT**")

if signal == "COMPRA":
    st.success("El análisis técnico detecta condiciones favorables.")
elif signal == "EVITAR":
    st.warning("El análisis técnico detecta condiciones desfavorables.")
else:
    st.info("El sistema recomienda esperar.")

st.caption(
    "AI TRADING TERMINAL 3.0 | PAPER MODE | NO REAL ORDERS"
)






