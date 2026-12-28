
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
    page_title="AI TRADING TERMINAL 5.0",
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
    padding: 14px;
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
            saved = json.load(f)

        if not isinstance(saved, dict):
            return default_state()

        saved.setdefault("paper_cash", INITIAL_CAPITAL)
        saved.setdefault("positions", [])
        saved.setdefault("history", [])

        return saved

    except Exception:
        return default_state()


def save_state():
    temp = STATE_FILE + ".tmp"

    with open(temp, "w") as f:
        json.dump(data, f, indent=4)

    os.replace(temp, STATE_FILE)


if "paper_data" not in st.session_state:
    st.session_state.paper_data = load_state()

data = st.session_state.paper_data


# ==========================================
# MERCADO KRAKEN
# ==========================================

@st.cache_data(ttl=30)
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

    ticker = exchange.fetch_ticker(symbol)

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

    current_price = ticker.get("last")

    if current_price is None:
        current_price = df["close"].iloc[-1]

    return df, float(current_price)


def safe_market_data(symbol):
    try:
        return get_market_data(symbol), None
    except Exception as error:
        return None, str(error)


# ==========================================
# SMART ANALYST
# ==========================================

def analyze_market(df, current_price):

    df = df.copy()

    df["EMA20"] = df["close"].ewm(
        span=20,
        adjust=False
    ).mean()

    df["EMA50"] = df["close"].ewm(
        span=50,
        adjust=False
    ).mean()

    delta = df["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    df["RSI"] = (
        100 - (100 / (1 + rs))
    )

    df["RSI"] = df["RSI"].fillna(50)

    ema20 = float(df["EMA20"].iloc[-1])
    ema50 = float(df["EMA50"].iloc[-1])
    rsi = float(df["RSI"].iloc[-1])

    # MOMENTUM AI
    price_3 = float(df["close"].iloc[-4])

    if price_3 > 0:
        momentum = (
            current_price / price_3 - 1
        ) * 100
    else:
        momentum = 0

    # VOLUME AI
    recent_volume = float(
        df["volume"].iloc[-1]
    )

    average_volume = float(
        df["volume"].iloc[-21:-1].mean()
    )

    if average_volume > 0:
        volume_ratio = (
            recent_volume / average_volume
        )
    else:
        volume_ratio = 0

    # SCORE DE 0 A 100
    trend_score = 25 if (
        current_price > ema20 > ema50
    ) else 10 if current_price > ema20 else 0

    if 50 <= rsi <= 65:
        rsi_score = 20
    elif 40 <= rsi < 50 or 65 < rsi <= 70:
        rsi_score = 12
    else:
        rsi_score = 0

    if momentum >= 1:
        momentum_score = 30
    elif momentum >= 0.3:
        momentum_score = 22
    elif momentum > 0:
        momentum_score = 12
    else:
        momentum_score = 0

    if volume_ratio >= 1.5:
        volume_score = 25
    elif volume_ratio >= 1:
        volume_score = 18
    elif volume_ratio >= 0.7:
        volume_score = 10
    else:
        volume_score = 0

    score = (
        trend_score
        + rsi_score
        + momentum_score
        + volume_score
    )

    # DECISION
    if score >= 80:
        signal = "SEÑAL FUERTE"
    elif score >= 60:
        signal = "INTERESANTE"
    elif score >= 40:
        signal = "ESPERAR"
    else:
        signal = "EVITAR"

    trend = (
        "ALCISTA"
        if current_price > ema20
        else "BAJISTA"
    )

    return {
        "ema20": ema20,
        "ema50": ema50,
        "rsi": rsi,
        "momentum": momentum,
        "volume_ratio": volume_ratio,
        "trend_score": trend_score,
        "rsi_score": rsi_score,
        "momentum_score": momentum_score,
        "volume_score": volume_score,
        "score": score,
        "signal": signal,
        "trend": trend
    }


# ==========================================
# CARGAR ACTIVOS
# ==========================================

market_data = {}
analyses = {}
radar_results = []

for symbol in SYMBOLS:

    result, error = safe_market_data(symbol)

    if result is not None:

        df, current_price = result

        analysis = analyze_market(
            df,
            current_price
        )

        market_data[symbol] = {
            "df": df,
            "price": current_price
        }

        analyses[symbol] = analysis

        radar_results.append({
            "Activo": symbol,
            "Precio": current_price,
            "Score": analysis["score"],
            "RSI": round(analysis["rsi"], 2),
            "Momentum": round(analysis["momentum"], 3),
            "Volumen x": round(analysis["volume_ratio"], 2),
            "Tendencia": analysis["trend"],
            "Señal": analysis["signal"]
        })

    else:
        radar_results.append({
            "Activo": symbol,
            "Precio": "N/D",
            "Score": "N/D",
            "RSI": "N/D",
            "Momentum": "N/D",
            "Volumen x": "N/D",
            "Tendencia": "SIN DATOS",
            "Señal": "ESPERAR"
        })


# ==========================================
# CIERRES AUTOMATICOS SIMULADOS
# ==========================================

remaining_positions = []
closed_positions = []

for position in data["positions"]:

    symbol = position["symbol"]

    if symbol not in market_data:
        remaining_positions.append(position)
        continue

    current_price = market_data[symbol]["price"]

    entry = float(position["entry"])
    amount = float(position["amount"])
    quantity = float(position["quantity"])

    current_value = quantity * current_price

    pnl_percent = (
        current_price / entry - 1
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
    "VERSION 5.0 | SMART ANALYST | PAPER MODE"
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

positions_value = 0
unrealized_pnl = 0

for position in positions:

    symbol = position["symbol"]
    amount = float(position["amount"])

    if symbol in market_data:

        current_price = market_data[symbol]["price"]

        value = (
            float(position["quantity"]) * current_price
        )

        positions_value += value
        unrealized_pnl += value - amount

    else:
        positions_value += amount

equity = cash + positions_value
total_pnl = equity - INITIAL_CAPITAL

a, b, c, d = st.columns(4)

a.metric("CAPITAL", f"{equity:.2f} USDT")
b.metric("EFECTIVO", f"{cash:.2f} USDT")
c.metric("P/L ABIERTO", f"{unrealized_pnl:+.2f} USDT")
d.metric("RESULTADO TOTAL", f"{total_pnl:+.2f} USDT")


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
# SELECCION DE ACTIVO
# ==========================================

st.divider()
st.subheader("🧠 SMART ANALYST")

selected = st.selectbox(
    "Seleccionar activo",
    SYMBOLS
)

selected_data = market_data.get(selected)
analysis = analyses.get(selected)

if selected_data:

    df = selected_data["df"]
    price = selected_data["price"]

    st.metric(
        "PRECIO ACTUAL",
        f"{price:.6f} USDT"
    )

    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=df["timestamp"],
        open=df["open"],
        high=df["high"],
        low=df["low"],
        close=df["close"],
        name="Precio"
    ))

    fig.add_trace(go.Scatter(
        x=df["timestamp"],
        y=df["close"].ewm(span=20).mean(),
        name="EMA20"
    ))

    fig.update_layout(
        template="plotly_dark",
        height=400,
        xaxis_rangeslider_visible=False
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

else:
    st.warning("No hay datos de mercado disponibles.")


# ==========================================
# MOMENTUM AI
# ==========================================

st.divider()
st.subheader("⚡ MOMENTUM AI")

if analysis:

    st.metric(
        "Momentum",
        f"{analysis['momentum']:+.3f}%"
    )

    st.write(
        "El indicador compara el precio actual "
        "con el precio de hace tres velas."
    )

    if analysis["momentum"] > 0:
        st.success("Momentum positivo.")
    else:
        st.warning("Momentum negativo o sin fuerza.")


# ==========================================
# VOLUME AI
# ==========================================

st.divider()
st.subheader("📊 VOLUME AI")

if analysis:

    st.metric(
        "Volumen frente a media",
        f"{analysis['volume_ratio']:.2f}x"
    )

    if analysis["volume_ratio"] >= 1.5:
        st.success("Volumen elevado.")
    elif analysis["volume_ratio"] >= 1:
        st.info("Volumen normal o superior a la media.")
    else:
        st.warning("Volumen inferior a la media.")


# ==========================================
# SIGNAL SCORE
# ==========================================

st.divider()
st.subheader("🎯 SIGNAL SCORE")

if analysis:

    st.progress(
        analysis["score"] / 100
    )

    st.metric(
        "PUNTUACION",
        f"{analysis['score']} / 100"
    )

    score_table = pd.DataFrame({
        "Indicador": [
            "Tendencia",
            "RSI",
            "Momentum",
            "Volumen"
        ],
        "Puntos": [
            analysis["trend_score"],
            analysis["rsi_score"],
            analysis["momentum_score"],
            analysis["volume_score"]
        ],
        "Máximo": [25, 20, 30, 25]
    })

    st.dataframe(
        score_table,
        use_container_width=True,
        hide_index=True
    )


# ==========================================
# TREND AI
# ==========================================

st.divider()
st.subheader("📈 TREND AI")

if analysis:
    st.write(f"Tendencia: **{analysis['trend']}**")
    st.write(f"EMA20: **{analysis['ema20']:.6f}**")
    st.write(f"EMA50: **{analysis['ema50']:.6f}**")


# ==========================================
# SENTIMENT AI
# ==========================================

st.divider()
st.subheader("🌐 SENTIMENT AI")

st.info(
    "Pendiente de conectar a noticias y redes sociales. "
    "Actualmente no genera datos de sentimiento reales."
)


# ==========================================
# RISK AI
# ==========================================

st.divider()
st.subheader("🛡️ RISK AI")

st.write(f"Capital inicial: {INITIAL_CAPITAL} USDT")
st.write(f"Máximo por operación: {MAX_INVESTMENT} USDT")
st.write(f"Máximo posiciones: {MAX_POSITIONS}")
st.write(f"Stop Loss: {STOP_LOSS}%")
st.write(f"Take Profit: +{TAKE_PROFIT}%")


# ==========================================
# EXECUTOR AI
# ==========================================

st.divider()
st.subheader("🤖 EXECUTOR AI — PAPER MODE")

st.write(
    f"Efectivo disponible: **{cash:.2f} USDT**"
)

investment = st.number_input(
    "Inversión simulada",
    min_value=1.0,
    max_value=MAX_INVESTMENT,
    value=25.0,
    step=1.0
)

if st.button("🟢 BUY — SIMULATION ONLY"):

    if selected_data is None:
        st.error("No hay precio disponible.")

    elif len(positions) >= MAX_POSITIONS:
        st.error("Máximo de posiciones alcanzado.")

    elif investment > cash:
        st.error("Efectivo insuficiente.")

    else:

        entry = selected_data["price"]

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

            current_price = market_data[symbol]["price"]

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
            pnl = 0
            pnl_percent = 0

        col1, col2, col3, col4 = st.columns(4)

        col1.write(f"**{symbol}**")
        col2.write(f"Entrada: {entry:.6f}")
        col3.write(f"Actual: {current_price:.6f}")

        col4.metric(
            "P/L",
            f"{pnl:+.4f} USDT",
            delta=f"{pnl_percent:+.2f}%"
        )

        st.caption(
            f"Stop Loss: {STOP_LOSS}% | "
            f"Take Profit: +{TAKE_PROFIT}%"
        )

        if st.button(
            "🔴 SELL — CLOSE",
            key=f"sell_{i}"
        ):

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
# TRADE HISTORY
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
st.subheader("👑 BOSS AI 5.0")

if analysis:

    score = analysis["score"]

    st.metric(
        "ACTIVO ANALIZADO",
        selected
    )

    st.metric(
        "SIGNAL SCORE",
        f"{score}/100"
    )

    st.write(
        f"Señal: **{analysis['signal']}**"
    )

    st.write(
        f"Tendencia: **{analysis['trend']}**"
    )

    if score >= 80:
        st.success(
            "Condiciones técnicas fuertes. "
            "Requiere confirmación antes de operar."
        )

    elif score >= 60:
        st.info(
            "Condiciones interesantes, pero "
            "todavía hay riesgos."
        )

    elif score >= 40:
        st.warning(
            "Se recomienda esperar."
        )

    else:
        st.error(
            "Condiciones técnicas débiles."
        )

else:
    st.warning("Sin datos suficientes para decidir.")


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "AI TRADING TERMINAL 5.0 | SMART ANALYST | "
    "PAPER MODE | NO REAL ORDERS"
)

# ============================================================
# AI TRADING TERMINAL 6.0 - BACKTEST AI
# SOLO SIMULACION HISTORICA - NO OPERA CON DINERO REAL
# ============================================================

@st.cache_data(ttl=3600)
def bt_get_history(symbol, limit=720):
    exchange = ccxt.kraken({"enableRateLimit": True})
    candles = exchange.fetch_ohlcv(
        symbol,
        timeframe="1h",
        limit=limit
    )

    df = pd.DataFrame(
        candles,
        columns=["timestamp", "open", "high", "low", "close", "volume"]
    )

    df["timestamp"] = pd.to_datetime(
        df["timestamp"], unit="ms"
    )

    return df


def bt_indicators(df):
    df = df.copy()

    df["ema20"] = df["close"].ewm(
        span=20, adjust=False
    ).mean()

    df["ema50"] = df["close"].ewm(
        span=50, adjust=False
    ).mean()

    delta = df["close"].diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(
        alpha=1/14, adjust=False, min_periods=14
    ).mean()

    avg_loss = losses.ewm(
        alpha=1/14, adjust=False, min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))
    df["rsi"] = df["rsi"].fillna(50)

    df["momentum"] = (
        df["close"] > df["close"].shift(3)
    )

    df["volume_avg"] = df["volume"].shift(1).rolling(20).mean()

    df["volume_ratio"] = (
        df["volume"] / df["volume_avg"].replace(0, np.nan)
    )

    df["volume_ratio"] = df["volume_ratio"].fillna(0)

    return df


def bt_calculate_score(row):
    score = 0

    if row["ema20"] > row["ema50"]:
        score += 25

    if 50 <= row["rsi"] <= 70:
        score += 20

    if row["momentum"]:
        score += 30

    if row["volume_ratio"] >= 1.2:
        score += 25

    return score


def bt_run_backtest(df, capital=100):
    df = bt_indicators(df)

    initial_capital = capital
    cash = capital
    position = None

    stop_loss = 0.03
    take_profit = 0.06
    investment = 25
    fee_rate = 0.001

    trades = []
    equity_points = []

    for i in range(55, len(df)):
        row = df.iloc[i]
        previous = df.iloc[i - 1]

        current_open = float(row["open"])
        current_close = float(row["close"])
        current_high = float(row["high"])
        current_low = float(row["low"])

        # 1. Gestionar una posición abierta
        if position is not None:
            entry = position["entry"]
            qty = position["qty"]

            sl_price = entry * (1 - stop_loss)
            tp_price = entry * (1 + take_profit)

            exit_price = None
            reason = None

            # Si ambos niveles se tocan en la misma vela,
            # asumimos primero el Stop Loss (criterio conservador).
            if current_low <= sl_price:
                exit_price = sl_price
                reason = "STOP LOSS"

            elif current_high >= tp_price:
                exit_price = tp_price
                reason = "TAKE PROFIT"

            if exit_price is not None:
                gross_value = qty * exit_price
                exit_fee = gross_value * fee_rate
                cash += gross_value - exit_fee

                total_cost = position["cost"] + position["entry_fee"]
                net_profit = cash - position["cash_before"]

                trades.append({
                    "Entrada": position["date"],
                    "Salida": row["timestamp"],
                    "Precio entrada": entry,
                    "Precio salida": exit_price,
                    "Resultado USDT": net_profit,
                    "Motivo": reason
                })

                position = None

        # 2. Buscar una entrada usando SOLO la vela anterior
        if position is None:
            score = bt_calculate_score(previous)

            if score >= 80 and cash >= investment * (1 + fee_rate):
                entry_price = current_open

                entry_fee = investment * fee_rate
                qty = investment / entry_price

                cash_before = cash
                cash -= investment + entry_fee

                position = {
                    "entry": entry_price,
                    "qty": qty,
                    "cost": investment,
                    "entry_fee": entry_fee,
                    "cash_before": cash_before,
                    "date": row["timestamp"]
                }

        # 3. Calcular el valor total de la cuenta
        if position is not None:
            equity = cash + position["qty"] * current_close
        else:
            equity = cash

        equity_points.append({
            "Fecha": row["timestamp"],
            "Capital": equity
        })

    # 4. Cerrar cualquier posición que siga abierta
    if position is not None:
        last_price = float(df.iloc[-1]["close"])

        gross_value = position["qty"] * last_price
        exit_fee = gross_value * fee_rate
        cash += gross_value - exit_fee

        net_profit = cash - position["cash_before"]

        trades.append({
            "Entrada": position["date"],
            "Salida": df.iloc[-1]["timestamp"],
            "Precio entrada": position["entry"],
            "Precio salida": last_price,
            "Resultado USDT": net_profit,
            "Motivo": "FIN DE DATOS"
        })

        position = None

        if equity_points:
            equity_points[-1]["Capital"] = cash

    # 5. Calcular Buy & Hold como referencia
    first_price = float(df.iloc[55]["close"])
    last_price = float(df.iloc[-1]["close"])

    bh_qty = (initial_capital * (1 - fee_rate)) / first_price
    bh_value = bh_qty * last_price * (1 - fee_rate)
    bh_return = (bh_value / initial_capital - 1) * 100

    # 6. Estadísticas
    final_capital = cash
    total_return = (
        (final_capital / initial_capital) - 1
    ) * 100

    winners = [
        t for t in trades if t["Resultado USDT"] > 0
    ]

    losers = [
        t for t in trades if t["Resultado USDT"] <= 0
    ]

    win_rate = (
        len(winners) / len(trades) * 100
        if trades else 0
    )

    equity_df = pd.DataFrame(equity_points)

    if not equity_df.empty:
        equity_df["Maximo"] = equity_df["Capital"].cummax()

        drawdown = (
            equity_df["Capital"] / equity_df["Maximo"] - 1
        ) * 100

        max_drawdown = abs(float(drawdown.min()))
    else:
        max_drawdown = 0

    return {
        "final_capital": final_capital,
        "return": total_return,
        "trades": trades,
        "win_rate": win_rate,
        "max_drawdown": max_drawdown,
        "buy_hold": bh_return,
        "equity": equity_df
    }


# ============================================================
# INTERFAZ BACKTEST AI
# ============================================================

st.divider()

st.header("BACKTEST AI")
st.caption("Pruebas históricas de estrategias · PAPER MODE")

st.warning(
    "Simulación educativa. Los resultados históricos no garantizan "
    "beneficios futuros. No se envían órdenes reales."
)

bt_col1, bt_col2 = st.columns(2)

with bt_col1:
    bt_symbol = st.selectbox(
        "Criptomoneda",
        ["BTC/USD", "ETH/USD", "SOL/USD"],
        key="bt_symbol"
    )

with bt_col2:
    bt_days = st.selectbox(
        "Periodo histórico",
        [7, 14, 30],
        index=2,
        format_func=lambda x: f"{x} días",
        key="bt_days"
    )

st.caption(
    "Velas de 1 hora · Capital inicial: 100 USDT · "
    "Inversión por operación: 25 USDT · "
    "Comisión: 0,1% por operación."
)

if st.button("EJECUTAR BACKTEST", type="primary", key="run_backtest"):

    try:
        with st.spinner("Analizando datos históricos de Kraken..."):

            bt_market = bt_get_history(bt_symbol, 720)

            # Excluir la última vela, que puede estar incompleta
            if len(bt_market) > 1:
                bt_market = bt_market.iloc[:-1].copy()

            # Seleccionar periodo
            bt_cutoff = (
                bt_market["timestamp"].max()
                - pd.Timedelta(days=bt_days)
            )

            bt_market = bt_market[
                bt_market["timestamp"] >= bt_cutoff
            ].copy()

            if len(bt_market) < 60:
                st.error("No hay suficientes datos históricos.")
            else:
                bt_result = bt_run_backtest(
                    bt_market,
                    capital=100
                )

                st.success("BACKTEST COMPLETADO")

                m1, m2, m3, m4 = st.columns(4)

                m1.metric(
                    "Capital final",
                    f'{bt_result["final_capital"]:.2f} USDT'
                )

                m2.metric(
                    "Rentabilidad",
                    f'{bt_result["return"]:+.2f}%'
                )

                m3.metric(
                    "Win rate",
                    f'{bt_result["win_rate"]:.1f}%'
                )

                m4.metric(
                    "Max Drawdown",
                    f'{bt_result["max_drawdown"]:.2f}%'
                )

                st.subheader("PERFORMANCE AI")

                st.write(
                    f'Operaciones cerradas: {len(bt_result["trades"])}'
                )

                st.write(
                    f'Buy & Hold: {bt_result["buy_hold"]:+.2f}%'
                )

                st.write(
                    f'Estrategia AI: {bt_result["return"]:+.2f}%'
                )

                st.subheader("EQUITY CURVE")

                if not bt_result["equity"].empty:
                    bt_chart = bt_result["equity"].set_index("Fecha")

                    st.line_chart(
                        bt_chart[["Capital"]],
                        height=300
                    )

                st.subheader("TRADE HISTORY")

                if bt_result["trades"]:
                    bt_trades_df = pd.DataFrame(
                        bt_result["trades"]
                    )

                    st.dataframe(
                        bt_trades_df,
                        use_container_width=True,
                        hide_index=True
                    )
                else:
                    st.info(
                        "No se encontraron operaciones con esta estrategia."
                    )

                st.subheader("BOSS AI — INFORME")

                if bt_result["return"] > bt_result["buy_hold"]:
                    st.write(
                        "La estrategia superó a Buy & Hold en este periodo."
                    )
                elif bt_result["return"] < bt_result["buy_hold"]:
                    st.write(
                        "Buy & Hold obtuvo mejor resultado en este periodo."
                    )
                else:
                    st.write(
                        "La estrategia y Buy & Hold obtuvieron resultados iguales."
                    )

                if bt_result["max_drawdown"] > 15:
                    st.warning(
                        "Riesgo histórico elevado: drawdown superior al 15%."
                    )
                else:
                    st.info(
                        "Drawdown histórico igual o inferior al 15%."
                    )

                st.caption(
                    "El backtest ejecuta señales al abrir la vela siguiente. "
                    "Si Stop Loss y Take Profit aparecen tocados en una misma "
                    "vela, se supone que se ejecuta primero el Stop Loss. "
                    "No incluye deslizamiento ni garantías de ejecución."
                               
                )

                
    except Exception as error:
        st.error(f"Error en Backtest AI: {error}")


# ============================================================
# AI TRADING TERMINAL 7.0 - STRATEGY OPTIMIZER
# ============================================================

def bt7_simulate(df, start_idx, end_idx, params):
    initial_capital = 100.0
    cash = initial_capital
    position = None

    investment = 25.0
    fee = 0.001
    stop_loss = 0.03
    take_profit = 0.06

    trades = []
    equity_points = []

    for i in range(max(start_idx, 55), end_idx):
        row = df.iloc[i]
        previous = df.iloc[i - 1]

        open_price = float(row["open"])
        high_price = float(row["high"])
        low_price = float(row["low"])
        close_price = float(row["close"])

        # Gestion de posicion abierta
        if position is not None:
            sl_price = position["entry"] * (1 - stop_loss)
            tp_price = position["entry"] * (1 + take_profit)

            exit_price = None
            reason = None

            # Supuesto conservador si se tocan ambos niveles
            if low_price <= sl_price:
                exit_price = sl_price
                reason = "STOP LOSS"
            elif high_price >= tp_price:
                exit_price = tp_price
                reason = "TAKE PROFIT"

            if exit_price is not None:
                gross = position["qty"] * exit_price
                cash += gross * (1 - fee)

                profit = cash - position["cash_before"]

                trades.append({
                    "Resultado USDT": profit,
                    "Motivo": reason
                })

                position = None

        # Señal calculada con la vela anterior
        if position is None:
            trend_ok = (
                previous["ema20"] > previous["ema50"]
                if params["trend"] else True
            )

            rsi_ok = (
                previous["rsi"] >= 45
                and previous["rsi"] <= params["rsi_max"]
            )

            volume_ok = (
                previous["volume_ratio"] >= params["volume"]
            )

            momentum_ok = (
                bool(previous["momentum"])
                if params["momentum"] else True
            )

            if trend_ok and rsi_ok and volume_ok and momentum_ok:
                if cash >= investment * (1 + fee):
                    entry_price = open_price
                    qty = investment / entry_price

                    cash_before = cash
                    cash -= investment * (1 + fee)

                    position = {
                        "entry": entry_price,
                        "qty": qty,
                        "cash_before": cash_before
                    }

        # Valor de la cuenta
        if position is not None:
            equity = cash + position["qty"] * close_price
        else:
            equity = cash

        equity_points.append(equity)

    # Cerrar al final del periodo
    if position is not None:
        final_price = float(df.iloc[end_idx - 1]["close"])
        gross = position["qty"] * final_price
        cash += gross * (1 - fee)

        profit = cash - position["cash_before"]

        trades.append({
            "Resultado USDT": profit,
            "Motivo": "FIN DE PERIODO"
        })

        if equity_points:
            equity_points[-1] = cash

    total_return = (cash / initial_capital - 1) * 100

    winners = [
        t for t in trades if t["Resultado USDT"] > 0
    ]

    win_rate = (
        len(winners) / len(trades) * 100
        if trades else 0
    )

    if equity_points:
        values = pd.Series(equity_points)
        peaks = values.cummax()
        drawdowns = (values / peaks - 1) * 100
        max_drawdown = abs(float(drawdowns.min()))
    else:
        max_drawdown = 0

    # Penalizar resultados con muy pocas operaciones
    ranking_score = total_return - (max_drawdown * 0.5)

    if len(trades) < 3:
        ranking_score -= 5

    return {
        "return": total_return,
        "trades": len(trades),
        "win_rate": win_rate,
        "drawdown": max_drawdown,
        "ranking_score": ranking_score,
        "final_capital": cash
    }


def bt7_prepare_data(df):
    df = df.copy()

    df["ema20"] = df["close"].ewm(
        span=20, adjust=False
    ).mean()

    df["ema50"] = df["close"].ewm(
        span=50, adjust=False
    ).mean()

    delta = df["close"].diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(
        alpha=1/14, adjust=False, min_periods=14
    ).mean()

    avg_loss = losses.ewm(
        alpha=1/14, adjust=False, min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    df["rsi"] = (100 - (100 / (1 + rs))).fillna(50)

    df["momentum"] = (
        df["close"] > df["close"].shift(3)
    )

    volume_avg = df["volume"].shift(1).rolling(20).mean()

    df["volume_ratio"] = (
        df["volume"] / volume_avg.replace(0, np.nan)
    ).fillna(0)

    return df


def bt7_optimizer(df):
    from itertools import product

    df = bt7_prepare_data(df)

    split = int(len(df) * 0.70)

    if split <= 60 or len(df) - split < 30:
        raise ValueError(
            "No hay suficientes velas para separar entrenamiento y validacion."
        )

    combinations = []

    # 2 x 3 x 3 x 2 = 36 estrategias
    for trend, rsi_max, volume, momentum in product(
        [True, False],
        [60, 65, 70],
        [1.0, 1.2, 1.5],
        [True, False]
    ):
        params = {
            "trend": trend,
            "rsi_max": rsi_max,
            "volume": volume,
            "momentum": momentum
        }

        train = bt7_simulate(
            df, 55, split, params
        )

        combinations.append({
            "params": params,
            "train": train
        })

    # Elegir la mejor SOLO con entrenamiento
    combinations.sort(
        key=lambda x: x["train"]["ranking_score"],
        reverse=True
    )

    best = combinations[0]

    # Evaluacion independiente: 30% final
    validation = bt7_simulate(
        df, split, len(df), best["params"]
    )

    # Comparar con comprar y mantener durante validacion
    first_price = float(df.iloc[split]["open"])
    last_price = float(df.iloc[-1]["close"])

    bh_qty = (100 * (1 - 0.001)) / first_price
    bh_final = bh_qty * last_price * (1 - 0.001)
    bh_return = (bh_final / 100 - 1) * 100

    return {
        "best": best,
        "validation": validation,
        "buy_hold": bh_return,
        "combinations": combinations,
        "split": split,
        "data": df
    }


# ============================================================
# OPTIMIZER AI - INTERFACE
# ============================================================

st.divider()
st.header("AI TRADING TERMINAL 7.0")
st.subheader("STRATEGY OPTIMIZER")
st.caption("36 estrategias · Entrenamiento 70% · Validacion 30%")

st.warning(
    "Solo simulacion historica. Optimizar una estrategia no garantiza "
    "que funcione en el futuro. No se realizan compras reales."
)

bt7_days = st.selectbox(
    "Periodo de datos BTC",
    [14, 30],
    index=1,
    key="bt7_days"
)

st.write(
    "El optimizador probará filtros de tendencia, RSI, volumen y momentum."
)

if st.button(
    "INICIAR OPTIMIZACION AI",
    type="primary",
    key="bt7_start"
):
    try:
        with st.spinner("Probando 36 estrategias sobre BTC..."):

            bt7_raw = bt_get_history("BTC/USD", 720)

            # Excluir la ultima vela posiblemente incompleta
            bt7_raw = bt7_raw.iloc[:-1].copy()

            cutoff = (
                bt7_raw["timestamp"].max()
                - pd.Timedelta(days=bt7_days)
            )

            bt7_raw = bt7_raw[
                bt7_raw["timestamp"] >= cutoff
            ].copy()

            if len(bt7_raw) < 100:
                st.error("No hay suficientes datos para optimizar.")
            else:
                result7 = bt7_optimizer(bt7_raw)

                best7 = result7["best"]
                valid7 = result7["validation"]
                params7 = best7["params"]

                st.success("OPTIMIZACION COMPLETADA")

                st.subheader("MEJOR ESTRATEGIA EN ENTRENAMIENTO")

                c1, c2, c3 = st.columns(3)

                c1.metric(
                    "Rentabilidad",
                    f'{best7["train"]["return"]:+.2f}%'
                )

                c2.metric(
                    "Operaciones",
                    best7["train"]["trades"]
                )

                c3.metric(
                    "Drawdown",
                    f'{best7["train"]["drawdown"]:.2f}%'
                )

                st.write("**Configuracion encontrada:**")
                st.write(
                    f'- Filtro de tendencia: {"ON" if params7["trend"] else "OFF"}'
                )
                st.write(f'- RSI maximo: {params7["rsi_max"]}')
                st.write(f'- Volumen minimo: {params7["volume"]}x')
                st.write(
                    f'- Confirmacion momentum: {"ON" if params7["momentum"] else "OFF"}'
                )

                st.divider()
                st.subheader("VALIDACION — DATOS NO UTILIZADOS")

                v1, v2, v3, v4 = st.columns(4)

                v1.metric(
                    "Rentabilidad",
                    f'{valid7["return"]:+.2f}%'
                )

                v2.metric(
                    "Capital final",
                    f'{valid7["final_capital"]:.2f} USDT'
                )

                v3.metric(
                    "Win rate",
                    f'{valid7["win_rate"]:.1f}%'
                )

                v4.metric(
                    "Drawdown",
                    f'{valid7["drawdown"]:.2f}%'
                )

                st.write(
                    f'Operaciones de validacion: {valid7["trades"]}'
                )

                st.write(
                    f'Buy & Hold en validacion: {result7["buy_hold"]:+.2f}%'
                )

                st.divider()
                st.subheader("RANKING DE ESTRATEGIAS")

                ranking_rows = []

                for number, item in enumerate(
                    result7["combinations"][:10], start=1
                ):
                    p = item["params"]
                    t = item["train"]

                    ranking_rows.append({
                        "Puesto": number,
                        "Tendencia": "ON" if p["trend"] else "OFF",
                        "RSI max": p["rsi_max"],
                        "Volumen": p["volume"],
                        "Momentum": "ON" if p["momentum"] else "OFF",
                        "Rentabilidad": round(t["return"], 2),
                        "Operaciones": t["trades"],
                        "Drawdown": round(t["drawdown"], 2)
                    })

                st.dataframe(
                    pd.DataFrame(ranking_rows),
                    use_container_width=True,
                    hide_index=True
                )

                st.divider()
                st.subheader("BOSS AI — DIAGNOSTICO")

                if valid7["trades"] < 3:
                    st.warning(
                        "Muy pocas operaciones en validacion. "
                        "No hay evidencia suficiente para valorar la estrategia."
                    )
                elif valid7["return"] > 0 and valid7["return"] > result7["buy_hold"]:
                    st.success(
                        "La estrategia obtuvo un resultado positivo y superó "
                        "a Buy & Hold en este periodo de validacion."
                    )
                elif valid7["return"] > 0:
                    st.info(
                        "La estrategia fue positiva, pero no superó a Buy & Hold."
                    )
                else:
                    st.error(
                        "La estrategia perdió dinero en validacion. "
                        "No debe considerarse lista."
                    )

                st.caption(
                    "La estrategia se selecciona usando solo el 70% inicial. "
                    "El 30% final se reserva para evaluarla. Los resultados "
                    "no predicen el futuro. Se simulan comisiones del 0,1% "
                    "por entrada y salida, sin deslizamiento."
                )

    except Exception as error7:
        st.error(f"Error en Optimizer AI: {error7}")


    except Exception as bt_error:
        st.error(f"Error en el backtest: {bt_error}")
        
# ============================================================
# AI TRADING TERMINAL 8.0 - MULTI COIN AI
# SOLO PAPER BACKTEST
# ============================================================

st.divider()
st.header("AI TRADING TERMINAL 8.0")
st.subheader("MULTI-COIN AI")
st.caption("BTC · ETH · SOL | Comparacion de estrategias")

st.warning(
    "Pruebas historicas exclusivamente. No realiza operaciones reales "
    "ni garantiza resultados futuros."
)

bt8_periods = st.multiselect(
    "Periodos que quieres comparar",
    [7, 14, 30],
    default=[7, 14, 30],
    key="bt8_periods"
)

st.write(
    "Se probaran 36 combinaciones por moneda y periodo, "
    "con entrenamiento del 70% y validacion del 30%."
)

if st.button(
    "INICIAR MULTI-COIN AI",
    type="primary",
    key="bt8_start"
):

    if not bt8_periods:
        st.warning("Selecciona al menos un periodo.")

    else:
        bt8_rows = []
        bt8_errors = []

        try:
            with st.spinner(
                "Analizando BTC, ETH y SOL. Esto puede tardar..."
            ):

                bt8_symbols = [
                    "BTC/USD",
                    "ETH/USD",
                    "SOL/USD"
                ]

                for symbol in bt8_symbols:

                    try:
                        # Descargar datos historicos
                        raw = bt_get_history(symbol, 720)

                        # Excluir vela posiblemente incompleta
                        raw = raw.iloc[:-1].copy()

                        for days in bt8_periods:

                            cutoff = (
                                raw["timestamp"].max()
                                - pd.Timedelta(days=days)
                            )

                            period_data = raw[
                                raw["timestamp"] >= cutoff
                            ].copy()

                            if len(period_data) < 100:
                                bt8_errors.append(
                                    f"{symbol} - {days} dias: "
                                    "datos insuficientes"
                                )
                                continue

                            # Ejecutar optimizador 7.0
                            result = bt7_optimizer(period_data)

                            best = result["best"]
                            validation = result["validation"]
                            params = best["params"]

                            bt8_rows.append({
                                "Moneda": symbol,
                                "Periodo": f"{days} dias",
                                "Entrenamiento": round(
                                    best["train"]["return"], 2
                                ),
                                "Validacion": round(
                                    validation["return"], 2
                                ),
                                "Win rate": round(
                                    validation["win_rate"], 1
                                ),
                                "Operaciones": validation["trades"],
                                "Drawdown": round(
                                    validation["drawdown"], 2
                                ),
                                "Buy & Hold": round(
                                    result["buy_hold"], 2
                                ),
                                "RSI max": params["rsi_max"],
                                "Volumen": params["volume"],
                                "Tendencia": (
                                    "ON" if params["trend"] else "OFF"
                                ),
                                "Momentum": (
                                    "ON" if params["momentum"] else "OFF"
                                )
                            })

                    except Exception as coin_error:
                        bt8_errors.append(
                            f"{symbol}: {coin_error}"
                        )

            if bt8_rows:

                bt8_df = pd.DataFrame(bt8_rows)

                st.success(
                    f"Analisis completado: {len(bt8_rows)} pruebas."
                )

                st.subheader("GLOBAL PERFORMANCE")

                positive = int(
                    (bt8_df["Validacion"] > 0).sum()
                )

                total = len(bt8_df)

                c1, c2, c3 = st.columns(3)

                c1.metric("Pruebas", total)

                c2.metric(
                    "Validaciones positivas",
                    f"{positive}/{total}"
                )

                c3.metric(
                    "Porcentaje positivo",
                    f"{positive / total * 100:.1f}%"
                )

                st.subheader("COMPARACION MULTI-COIN")

                st.dataframe(
                    bt8_df[
                        [
                            "Moneda",
                            "Periodo",
                            "Entrenamiento",
                            "Validacion",
                            "Win rate",
                            "Operaciones",
                            "Drawdown",
                            "Buy & Hold"
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True
                )

                st.subheader("STRATEGY RANKING")

                # Solo pruebas con al menos 3 operaciones
                reliable = bt8_df[
                    bt8_df["Operaciones"] >= 3
                ].copy()

                if not reliable.empty:

                    reliable = reliable.sort_values(
                        by=["Validacion", "Drawdown"],
                        ascending=[False, True]
                    )

                    st.dataframe(
                        reliable[
                            [
                                "Moneda",
                                "Periodo",
                                "Validacion",
                                "Drawdown",
                                "Operaciones",
                                "RSI max",
                                "Volumen",
                                "Tendencia",
                                "Momentum"
                            ]
                        ],
                        use_container_width=True,
                        hide_index=True
                    )

                    winner = reliable.iloc[0]

                    st.subheader("BOSS AI — MEJOR RESULTADO")

                    st.write(
                        f"Moneda: {winner['Moneda']}"
                    )

                    st.write(
                        f"Periodo: {winner['Periodo']}"
                    )

                    st.write(
                        f"Validacion: {winner['Validacion']:+.2f}%"
                    )

                    st.write(
                        f"Drawdown: {winner['Drawdown']:.2f}%"
                    )

                    st.caption(
                        "Es la mejor prueba de esta comparacion, "
                        "no una recomendacion de compra."
                    )

                else:
                    st.warning(
                        "Ninguna prueba tuvo al menos 3 operaciones "
                        "en validacion. No hay evidencia suficiente."
                    )

                st.subheader("RENTABILIDAD POR MONEDA")

                coin_chart = bt8_df.pivot(
                    index="Periodo",
                    columns="Moneda",
                    values="Validacion"
                )

                st.bar_chart(
                    coin_chart,
                    height=300
                )

                st.caption(
                    "Cada moneda y periodo se optimiza por separado. "
                    "Los resultados son historicos y no equivalen "
                    "a una cartera que opere simultaneamente."
                )

            else:
                st.error(
                    "No se pudo completar ninguna prueba."
                )

            if bt8_errors:
                with st.expander("Avisos y errores"):
                    for message in bt8_errors:
                        st.write(message)

        except Exception as error:
            st.error(
                f"Error general en Multi-Coin AI: {error}"
            )

# ============================================================
# AI TRADING TERMINAL 9.0
# MEMECOIN + PERPETUAL RADAR
# READ ONLY / PAPER MODE
# ============================================================

import requests


@st.cache_data(ttl=60)
def at9_get_memecoins():
    base = "https://api.dexscreener.com"

    profiles = requests.get(
        base + "/token-profiles/latest/v1",
        timeout=15
    )
    profiles.raise_for_status()

    boosts = requests.get(
        base + "/token-boosts/latest/v1",
        timeout=15
    )
    boosts.raise_for_status()

    candidates = {}

    for item in profiles.json() + boosts.json():
        if item.get("chainId") == "solana":
            address = item.get("tokenAddress")
            if address:
                candidates[address] = item

    addresses = list(candidates.keys())[:30]

    if not addresses:
        return pd.DataFrame()

    response = requests.get(
        base + "/tokens/v1/solana/" + ",".join(addresses),
        timeout=20
    )
    response.raise_for_status()

    pairs = response.json()

    rows = []

    for pair in pairs:
        dex = str(pair.get("dexId", "")).lower()

        # Solo mercados relacionados con Pump.fun
        if "pump" not in dex:
            continue

        liquidity = (pair.get("liquidity") or {}).get("usd") or 0
        volume = (pair.get("volume") or {}).get("h24") or 0
        changes = pair.get("priceChange") or {}
        txns = pair.get("txns") or {}
        tx24 = txns.get("h24") or {}

        buys = tx24.get("buys", 0) or 0
        sells = tx24.get("sells", 0) or 0

        token = pair.get("baseToken") or {}

        rows.append({
            "Token": token.get("symbol", "UNKNOWN"),
            "Nombre": token.get("name", "Unknown"),
            "Direccion": token.get("address", ""),
            "DEX": pair.get("dexId", ""),
            "Precio USD": float(pair.get("priceUsd") or 0),
            "Liquidez USD": float(liquidity),
            "Volumen 24h": float(volume),
            "Cambio 1h %": float(changes.get("h1") or 0),
            "Cambio 6h %": float(changes.get("h6") or 0),
            "Compras 24h": buys,
            "Ventas 24h": sells,
            "Edad": pair.get("pairCreatedAt")
        })

    return pd.DataFrame(rows)


@st.cache_data(ttl=30)
def at9_get_perps():
    response = requests.post(
        "https://api.hyperliquid.xyz/info",
        json={"type": "metaAndAssetCtxs"},
        timeout=20
    )
    response.raise_for_status()

    result = response.json()

    universe = result[0].get("universe", [])
    contexts = result[1]

    rows = []

    for market, ctx in zip(universe, contexts):
        mark = float(ctx.get("markPx") or 0)
        funding = float(ctx.get("funding") or 0)
        oi = float(ctx.get("openInterest") or 0)
        volume = float(ctx.get("dayNtlVlm") or 0)
        previous = float(ctx.get("prevDayPx") or 0)

        change = (
            (mark / previous - 1) * 100
            if previous > 0 else 0
        )

        rows.append({
            "Mercado": market.get("name", ""),
            "Mark Price": mark,
            "Cambio 24h %": change,
            "Funding %": funding * 100,
            "Open Interest": oi,
            "Volumen 24h": volume
        })

    return pd.DataFrame(rows)


# ============================================================
# INTERFACE 9.0
# ============================================================

st.divider()
st.header("AI TRADING TERMINAL 9.0")
st.subheader("GLOBAL CRYPTO RADAR")

st.warning(
    "SOLO LECTURA Y PAPER MODE. No conecta carteras, "
    "no firma transacciones y no ejecuta órdenes."
)

radar1, radar2 = st.tabs([
    "MEMECOINS — PUMP.FUN",
    "PERPETUALS — HYPERLIQUID"
])

with radar1:
    st.subheader("PUMP.FUN MEMECOIN RADAR")

    st.caption(
        "Tokens Solana con pares detectados en Pump.fun / PumpSwap "
        "a través de DEX Screener."
    )

    if st.button("ACTUALIZAR MEMECOINS", key="at9_meme_refresh"):
        at9_get_memecoins.clear()

    try:
        meme_df = at9_get_memecoins()

        if meme_df.empty:
            st.info(
                "No se encontraron pares de Pump.fun en esta consulta. "
                "Puede que los tokens nuevos todavía no tengan un par "
                "indexado en DEX Screener."
            )
        else:
            minimum_liquidity = st.number_input(
                "Liquidez mínima USD",
                min_value=0,
                value=5000,
                step=1000,
                key="at9_min_liquidity"
            )

            filtered = meme_df[
                meme_df["Liquidez USD"] >= minimum_liquidity
            ].copy()

            filtered["Actividad"] = (
                filtered["Compras 24h"] +
                filtered["Ventas 24h"]
            )

            filtered = filtered.sort_values(
                "Volumen 24h",
                ascending=False
            )

            a, b, c = st.columns(3)

            a.metric("Pares encontrados", len(meme_df))
            b.metric("Filtrados", len(filtered))
            c.metric(
                "Volumen total",
                f'${filtered["Volumen 24h"].sum():,.0f}'
            )

            st.dataframe(
                filtered.drop(columns=["Direccion", "Edad"]),
                use_container_width=True,
                hide_index=True
            )

            st.subheader("TOKEN DETAILS")

            selected = st.selectbox(
                "Selecciona un token",
                filtered.index.tolist(),
                format_func=lambda x: (
                    str(filtered.loc[x, "Token"]) +
                    " — " +
                    str(filtered.loc[x, "Nombre"])
                ),
                key="at9_selected_meme"
            )

            token = filtered.loc[selected]

            st.write("**Direccion del token:**")
            st.code(str(token["Direccion"]))

            st.write(
                f'Liquidez: ${token["Liquidez USD"]:,.2f}'
            )

            st.write(
                f'Volumen 24h: ${token["Volumen 24h"]:,.2f}'
            )

            st.write(
                f'Compras / ventas: '
                f'{token["Compras 24h"]} / {token["Ventas 24h"]}'
            )

    except Exception as error:
        st.error(f"Error en Memecoin Radar: {error}")


with radar2:
    st.subheader("PERPETUAL MARKETS RADAR")

    st.caption(
        "Datos publicos de mercados perpetuos de Hyperliquid."
    )

    if st.button("ACTUALIZAR PERPS", key="at9_perps_refresh"):
        at9_get_perps.clear()

    try:
        perps_df = at9_get_perps()

        if not perps_df.empty:

            search_perp = st.text_input(
                "Buscar mercado",
                placeholder="Ejemplo: DOGE, PEPE, BTC",
                key="at9_perp_search"
            )

            if search_perp:
                perps_df = perps_df[
                    perps_df["Mercado"].str.contains(
                        search_perp,
                        case=False,
                        na=False
                    )
                ]

            perps_df = perps_df.sort_values(
                "Volumen 24h",
                ascending=False
            )

            st.metric(
                "Mercados disponibles",
                len(perps_df)
            )

            st.dataframe(
                perps_df,
                use_container_width=True,
                hide_index=True
            )

            st.caption(
                "El funding positivo normalmente implica pagos "
                "de largos a cortos; el negativo, de cortos a largos. "
                "Open Interest se expresa en unidades del activo."
            )

        else:
            st.info("No hay mercados disponibles.")

    except Exception as error:
        st.error(f"Error en Perpetual Radar: {error}")


st.divider()
st.caption(
    "AI TRADING TERMINAL 9.0 | MARKET DATA ONLY | PAPER MODE"
)

# ============================================================
# AI TRADING TERMINAL 10.0 — AI SCORING ENGINE FIXED
# SOLO LECTURA / PAPER MODE
# ============================================================

import pandas as pd
import streamlit as st
import re


# ---------- LECTOR DE DATOS ROBUSTO ----------

def at10_normalize(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def at10_get_value(row, aliases):
    normalized = {
        at10_normalize(k): v
        for k, v in row.items()
    }

    for alias in aliases:
        key = at10_normalize(alias)

        if key in normalized:
            value = normalized[key]

            # Algunos datos pueden venir como diccionarios
            if isinstance(value, dict):
                for subkey in ["usd", "value", "price"]:
                    if subkey in value:
                        value = value[subkey]
                        break

            try:
                number = pd.to_numeric(value, errors="coerce")
                if pd.notna(number):
                    return float(number), True
            except Exception:
                pass

    return 0.0, False


# ---------- SCORING MEMECOINS ----------

def at10_memecoin_score(row):

    liquidity, has_liquidity = at10_get_value(
        row, ["liquidity", "liquidity_usd", "liquidityUsd"]
    )

    volume, has_volume = at10_get_value(
        row, ["volume24h", "volume_24h", "volumeUsd24h", "volume"]
    )

    h1, has_h1 = at10_get_value(
        row, ["change_h1", "priceChange_h1", "h1", "priceChange1h"]
    )

    h6, has_h6 = at10_get_value(
        row, ["change_h6", "priceChange_h6", "h6", "priceChange6h"]
    )

    buys, has_buys = at10_get_value(
        row, ["buys24h", "buys_24h", "buys", "txnsBuys24h"]
    )

    sells, has_sells = at10_get_value(
        row, ["sells24h", "sells_24h", "sells", "txnsSells24h"]
    )

    # No inventar datos si la API no los ha entregado
    if not has_liquidity or not has_volume:
        missing = []
        if not has_liquidity:
            missing.append("liquidez")
        if not has_volume:
            missing.append("volumen")

        return None, "DATOS INCOMPLETOS", "Faltan: " + ", ".join(missing)

    score = 0
    reasons = []

    # Liquidez
    if liquidity >= 100000:
        score += 25
        reasons.append("Liquidez alta")
    elif liquidity >= 50000:
        score += 20
        reasons.append("Buena liquidez")
    elif liquidity >= 20000:
        score += 14
        reasons.append("Liquidez aceptable")
    elif liquidity >= 10000:
        score += 7
        reasons.append("Liquidez reducida")
    else:
        reasons.append("Liquidez inferior a 20.000 USD")

    # Volumen relativo a liquidez
    ratio = volume / liquidity if liquidity > 0 else 0

    if ratio >= 3:
        score += 20
        reasons.append("Volumen muy elevado")
    elif ratio >= 1:
        score += 15
        reasons.append("Buen volumen")
    elif ratio >= 0.3:
        score += 10
        reasons.append("Volumen moderado")
    elif volume > 0:
        score += 5

    # Momentum
    if has_h1 and h1 > 0:
        score += 10
        reasons.append("Momentum positivo 1h")

    if has_h6 and h6 > 0:
        score += 15
        reasons.append("Momentum positivo 6h")

    # Compras y ventas
    if has_buys and has_sells:
        total = buys + sells

        if total > 0:
            buy_ratio = buys / total

            if buy_ratio >= 0.65:
                score += 20
                reasons.append("Presión compradora fuerte")
            elif buy_ratio >= 0.55:
                score += 15
                reasons.append("Más compras que ventas")
            elif buy_ratio >= 0.50:
                score += 10
                reasons.append("Actividad equilibrada")
            else:
                score += 3
                reasons.append("Presión vendedora")

    score = min(100, score)

    if liquidity < 20000:
        signal = "EVITAR"
    elif score >= 80:
        signal = "OPORTUNIDAD FUERTE"
    elif score >= 65:
        signal = "INTERESANTE"
    elif score >= 45:
        signal = "ESPERAR"
    else:
        signal = "EVITAR"

    return score, signal, ", ".join(reasons)


# ---------- SCORING PERPETUOS ----------

def at10_perp_score(row):

    change, has_change = at10_get_value(
        row, ["change_24h", "change24h", "price_change_24h"]
    )

    volume, has_volume = at10_get_value(
        row, ["volume_24h", "volume24h", "dayNtlVlm"]
    )

    funding, has_funding = at10_get_value(
        row, ["funding", "funding_rate"]
    )

    oi, has_oi = at10_get_value(
        row, ["open_interest", "openInterest", "oi"]
    )

    if not has_change or not has_volume:
        return None, "DATOS INCOMPLETOS", "Faltan datos de cambio o volumen"

    score = 0
    reasons = []

    # Tendencia
    if change >= 5:
        score += 25
        reasons.append("Tendencia alcista fuerte")
    elif change > 0:
        score += 18
        reasons.append("Tendencia alcista")
    elif change > -3:
        score += 10
        reasons.append("Movimiento moderado")
    else:
        reasons.append("Tendencia bajista")

    # Volumen
    if volume >= 100000000:
        score += 25
        reasons.append("Volumen muy alto")
    elif volume >= 20000000:
        score += 20
        reasons.append("Buen volumen")
    elif volume >= 5000000:
        score += 12
        reasons.append("Volumen moderado")
    elif volume > 0:
        score += 5

    # Open interest
    if has_oi and oi > 0:
        score += 15
        reasons.append("Open interest presente")

    # Funding
    if has_funding:
        if abs(funding) <= 0.0001:
            score += 20
            reasons.append("Funding equilibrado")
        elif abs(funding) <= 0.0005:
            score += 12
            reasons.append("Funding moderado")
        else:
            score += 3
            reasons.append("Funding elevado")

    if volume < 1000000:
        score = min(score, 44)
        reasons.append("Volumen insuficiente")

    score = min(100, score)

    if score >= 80:
        signal = "OPORTUNIDAD FUERTE"
    elif score >= 65:
        signal = "INTERESANTE"
    elif score >= 45:
        signal = "ESPERAR"
    else:
        signal = "EVITAR"

    return score, signal, ", ".join(reasons)


# ============================================================
# INTERFAZ 10.0
# ============================================================

st.divider()
st.header("🧠 AI SCORING ENGINE 10.0")
st.caption("Motor experimental de análisis · PAPER MODE")

score_tab1, score_tab2 = st.tabs([
    "🚀 MEMECOIN SCORING",
    "📊 PERPETUAL SCORING"
])


# ---------- MEMECOINS ----------

with score_tab1:

    st.subheader("Ranking de memecoins")

    if st.button("🔄 Actualizar análisis de memecoins",
                 key="at10_meme_refresh"):

        try:
            at9_get_memecoins.clear()
        except Exception:
            pass

    try:
        score_memes = at9_get_memecoins()

        if isinstance(score_memes, pd.DataFrame) and not score_memes.empty:

            results = []

            for _, row in score_memes.iterrows():

                score, signal, reasons = at10_memecoin_score(row)

                liquidity, _ = at10_get_value(
                    row, ["liquidity", "liquidity_usd", "liquidityUsd"]
                )

                volume, _ = at10_get_value(
                    row, ["volume24h", "volume_24h", "volumeUsd24h", "volume"]
                )

                token = row.get(
                    "token",
                    row.get("symbol", row.get("name", "Desconocido"))
                )

                results.append({
                    "Token": token,
                    "Puntuación": score if score is not None else "N/D",
                    "Señal": signal,
                    "Liquidez USD": liquidity,
                    "Volumen 24h": volume,
                    "Motivos": reasons
                })

            meme_ranking = pd.DataFrame(results)

            meme_ranking["_orden"] = pd.to_numeric(
                meme_ranking["Puntuación"], errors="coerce"
            )

            meme_ranking = meme_ranking.sort_values(
                "_orden", ascending=False, na_position="last"
            ).drop(columns=["_orden"])

            st.dataframe(
                meme_ranking,
                use_container_width=True,
                hide_index=True
            )

            st.metric("Memecoins analizadas", len(meme_ranking))

            incomplete = sum(
                meme_ranking["Señal"] == "DATOS INCOMPLETOS"
            )

            st.caption(
                f"Registros con datos incompletos: {incomplete}"
            )

            with st.expander("🔍 Diagnóstico de datos recibidos"):

                st.write("Columnas recibidas:")
                st.write(score_memes.columns.tolist())

                st.write("Primeros registros originales:")
                st.dataframe(
                    score_memes.head(5),
                    use_container_width=True
                )

        else:
            st.warning("No hay datos de memecoins disponibles.")

    except Exception as e:
        st.error(f"Error analizando memecoins: {e}")


# ---------- PERPETUOS ----------

with score_tab2:

    st.subheader("Ranking de perpetuos")

    if st.button("🔄 Actualizar análisis de perpetuos",
                 key="at10_perp_refresh"):

        try:
            at9_get_perps.clear()
        except Exception:
            pass

    try:
        score_perps = at9_get_perps()

        if isinstance(score_perps, pd.DataFrame) and not score_perps.empty:

            results = []

            for _, row in score_perps.iterrows():

                score, signal, reasons = at10_perp_score(row)

                change, _ = at10_get_value(
                    row, ["change_24h", "change24h", "price_change_24h"]
                )

                funding, _ = at10_get_value(
                    row, ["funding", "funding_rate"]
                )

                volume, _ = at10_get_value(
                    row, ["volume_24h", "volume24h", "dayNtlVlm"]
                )

                results.append({
                    "Mercado": row.get("market", "Desconocido"),
                    "Puntuación": score if score is not None else "N/D",
                    "Señal": signal,
                    "Cambio 24h %": change,
                    "Funding": funding,
                    "Volumen 24h": volume,
                    "Motivos": reasons
                })

            perp_ranking = pd.DataFrame(results)

            perp_ranking["_orden"] = pd.to_numeric(
                perp_ranking["Puntuación"], errors="coerce"
            )

            perp_ranking = perp_ranking.sort_values(
                "_orden", ascending=False, na_position="last"
            ).drop(columns=["_orden"])

            st.dataframe(
                perp_ranking,
                use_container_width=True,
                hide_index=True
            )

            st.metric("Perpetuos analizados", len(perp_ranking))

            with st.expander("🔍 Diagnóstico de datos recibidos"):

                st.write("Columnas recibidas:")
                st.write(score_perps.columns.tolist())

                st.write("Primeros registros originales:")
                st.dataframe(
                    score_perps.head(5),
                    use_container_width=True
                )

        else:
            st.warning("No hay datos de perpetuos disponibles.")

    except Exception as e:
        st.error(f"Error analizando perpetuos: {e}")


st.caption(
    "AI TRADING TERMINAL 10.0 · PAPER MODE · "
    "Puntuaciones experimentales, sin órdenes reales."
)


