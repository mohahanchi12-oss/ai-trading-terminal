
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
# AI TRADING TERMINAL 11.0
# SOLANA MEMECOINS + PERPETUALS + AI SCORING
# READ ONLY / PAPER MODE
# ============================================================

import requests
import pandas as pd
import streamlit as st
import re


# ============================================================
# 9.0 — MEMECOIN RADAR SOLANA
# ============================================================

@st.cache_data(ttl=60)
def at9_get_memecoins():

    base = "https://api.dexscreener.com"

    profiles_response = requests.get(
        base + "/token-profiles/latest/v1",
        timeout=20
    )
    profiles_response.raise_for_status()

    boosts_response = requests.get(
        base + "/token-boosts/latest/v1",
        timeout=20
    )
    boosts_response.raise_for_status()

    profiles = profiles_response.json()
    boosts = boosts_response.json()

    if not isinstance(profiles, list):
        profiles = []

    if not isinstance(boosts, list):
        boosts = []

    candidates = {}

    for item in profiles + boosts:

        if not isinstance(item, dict):
            continue

        if item.get("chainId") != "solana":
            continue

        address = item.get("tokenAddress")

        if address:
            candidates[address] = item

    addresses = list(candidates.keys())[:30]

    if not addresses:
        return pd.DataFrame()

    response = requests.get(
        base + "/tokens/v1/solana/" + ",".join(addresses),
        timeout=25
    )
    response.raise_for_status()

    pairs = response.json()

    if not isinstance(pairs, list):
        return pd.DataFrame()

    rows = []

    for pair in pairs:

        if not isinstance(pair, dict):
            continue

        liquidity_data = pair.get("liquidity") or {}
        volume_data = pair.get("volume") or {}
        changes = pair.get("priceChange") or {}
        txns = pair.get("txns") or {}
        tx24 = txns.get("h24") or {}
        token = pair.get("baseToken") or {}

        liquidity = liquidity_data.get("usd")
        volume = volume_data.get("h24")

        try:
            liquidity = float(liquidity or 0)
            volume = float(volume or 0)
        except (ValueError, TypeError):
            liquidity = 0
            volume = 0

        try:
            price = float(pair.get("priceUsd") or 0)
        except (ValueError, TypeError):
            price = 0

        try:
            h1 = float(changes.get("h1") or 0)
        except (ValueError, TypeError):
            h1 = 0

        try:
            h6 = float(changes.get("h6") or 0)
        except (ValueError, TypeError):
            h6 = 0

        try:
            buys = int(tx24.get("buys") or 0)
            sells = int(tx24.get("sells") or 0)
        except (ValueError, TypeError):
            buys = 0
            sells = 0

        rows.append({

            "Token": token.get("symbol", "UNKNOWN"),

            "Nombre": token.get("name", "Unknown"),

            "Direccion": token.get("address", ""),

            "DEX": pair.get("dexId", "Unknown"),

            "Precio USD": price,

            "Liquidez USD": liquidity,

            "Volumen 24h": volume,

            "Cambio 1h %": h1,

            "Cambio 6h %": h6,

            "Compras 24h": buys,

            "Ventas 24h": sells,

            "Edad": pair.get("pairCreatedAt")

        })

    return pd.DataFrame(rows)


# ============================================================
# 9.1 — PERPETUAL RADAR
# ============================================================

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
# 10.0 — AI SCORING ENGINE
# ============================================================

def at10_normalize(text):

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(text).lower()
    )


def at10_get_value(row, aliases):

    normalized = {
        at10_normalize(k): v
        for k, v in row.items()
    }

    for alias in aliases:

        key = at10_normalize(alias)

        if key not in normalized:
            continue

        value = normalized[key]

        if isinstance(value, dict):

            for subkey in ["usd", "value", "price"]:
                if subkey in value:
                    value = value[subkey]
                    break

        try:

            number = pd.to_numeric(
                value,
                errors="coerce"
            )

            if pd.notna(number):
                return float(number), True

        except Exception:
            pass

    return 0.0, False


# ============================================================
# MEMECOIN SCORING
# ============================================================

def at10_memecoin_score(row):

    liquidity, has_liquidity = at10_get_value(
        row,
        ["Liquidez USD", "liquidity", "liquidityUsd"]
    )

    volume, has_volume = at10_get_value(
        row,
        ["Volumen 24h", "volume24h", "volume"]
    )

    h1, has_h1 = at10_get_value(
        row,
        ["Cambio 1h %", "change_h1", "priceChange1h"]
    )

    h6, has_h6 = at10_get_value(
        row,
        ["Cambio 6h %", "change_h6", "priceChange6h"]
    )

    buys, has_buys = at10_get_value(
        row,
        ["Compras 24h", "buys24h", "buys"]
    )

    sells, has_sells = at10_get_value(
        row,
        ["Ventas 24h", "sells24h", "sells"]
    )

    if not has_liquidity or not has_volume:

        missing = []

        if not has_liquidity:
            missing.append("liquidez")

        if not has_volume:
            missing.append("volumen")

        return None, "DATOS INCOMPLETOS", ", ".join(missing)

    score = 0
    reasons = []

    # LIQUIDEZ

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
        reasons.append("Liquidez inferior a 20k")

    # VOLUMEN / LIQUIDEZ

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

    # MOMENTUM

    if has_h1 and h1 > 0:
        score += 10
        reasons.append("Momentum positivo 1h")

    if has_h6 and h6 > 0:
        score += 15
        reasons.append("Momentum positivo 6h")

    # COMPRAS / VENTAS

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

    # FILTRO DE LIQUIDEZ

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


# ============================================================
# PERPETUAL SCORING
# ============================================================

def at10_perp_score(row):

    change, has_change = at10_get_value(
        row,
        ["Cambio 24h %", "change_24h", "change24h"]
    )

    volume, has_volume = at10_get_value(
        row,
        ["Volumen 24h", "volume_24h", "dayNtlVlm"]
    )

    funding, has_funding = at10_get_value(
        row,
        ["Funding %", "funding", "funding_rate"]
    )

    oi, has_oi = at10_get_value(
        row,
        ["Open Interest", "openInterest", "oi"]
    )

    if not has_change or not has_volume:

        return (
            None,
            "DATOS INCOMPLETOS",
            "Faltan datos de cambio o volumen"
        )

    score = 0
    reasons = []

    # TENDENCIA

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

    # VOLUMEN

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

    # OPEN INTEREST

    if has_oi and oi > 0:
        score += 15
        reasons.append("Open interest presente")

    # FUNDING: EXPRESADO EN PORCENTAJE

    if has_funding:

        if abs(funding) <= 0.01:
            score += 20
            reasons.append("Funding equilibrado")

        elif abs(funding) <= 0.05:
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
# INTERFACE 11.0
# ============================================================

st.divider()

st.header("AI TRADING TERMINAL 11.0")

st.subheader("GLOBAL MARKET INTELLIGENCE")

st.warning(
    "PAPER MODE — Solo lectura. "
    "Sin wallets ni órdenes reales."
)

tab_meme, tab_perp = st.tabs([
    "🚀 SOLANA MEMECOINS",
    "📊 PERPETUAL MARKETS"
])


# ============================================================
# MEMECOINS INTERFACE
# ============================================================

with tab_meme:

    st.subheader("SOLANA MEMECOIN SCANNER")

    st.caption(
        "Tokens descubiertos mediante perfiles y boosts recientes "
        "de DEX Screener, con pares indexados de distintos DEX."
    )

    if st.button(
        "🔄 ACTUALIZAR MEMECOINS",
        key="at11_meme_refresh"
    ):

        at9_get_memecoins.clear()

    try:

        meme_df = at9_get_memecoins()

        if meme_df.empty:

            st.info(
                "No se encontraron pares. "
                "Intenta actualizar más tarde."
            )

        else:

            results = []

            for _, row in meme_df.iterrows():

                score, signal, reasons = at10_memecoin_score(row)

                results.append({

                    "Token": row["Token"],

                    "Nombre": row["Nombre"],

                    "DEX": row["DEX"],

                    "Puntuación": (
                        score if score is not None else "N/D"
                    ),

                    "Señal": signal,

                    "Liquidez USD": row["Liquidez USD"],

                    "Volumen 24h": row["Volumen 24h"],

                    "Cambio 1h %": row["Cambio 1h %"],

                    "Cambio 6h %": row["Cambio 6h %"],

                    "Compras 24h": row["Compras 24h"],

                    "Ventas 24h": row["Ventas 24h"],

                    "Motivos": reasons,

                    "Direccion": row["Direccion"]

                })

            ranking = pd.DataFrame(results)

            ranking["_orden"] = pd.to_numeric(
                ranking["Puntuación"],
                errors="coerce"
            )

            ranking = ranking.sort_values(
                "_orden",
                ascending=False,
                na_position="last"
            ).drop(columns=["_orden"])

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Pares encontrados",
                len(ranking)
            )

            c2.metric(
                "Con liquidez >= 20k",
                int(
                    (ranking["Liquidez USD"] >= 20000).sum()
                )
            )

            c3.metric(
                "Datos incompletos",
                int(
                    (ranking["Señal"] == "DATOS INCOMPLETOS").sum()
                )
            )

            st.dataframe(
                ranking.drop(columns=["Direccion"]),
                use_container_width=True,
                hide_index=True
            )

            with st.expander("🔍 DETALLES DE TOKENS"):

                selected = st.selectbox(
                    "Selecciona un token",
                    ranking.index,
                    format_func=lambda x: (
                        str(ranking.loc[x, "Token"]) +
                        " — " +
                        str(ranking.loc[x, "Nombre"])
                    ),
                    key="at11_selected_meme"
                )

                selected_token = ranking.loc[selected]

                st.write("Dirección del token:")

                st.code(str(selected_token["Direccion"]))

                st.write("DEX:", selected_token["DEX"])

                st.write(
                    "Motivos:",
                    selected_token["Motivos"]
                )

    except Exception as error:

        st.error(
            f"Error en el radar de memecoins: {error}"
        )


# ============================================================
# PERPETUALS INTERFACE
# ============================================================

with tab_perp:

    st.subheader("PERPETUAL MARKETS SCANNER")

    st.caption(
        "Datos públicos de mercados perpetuos de Hyperliquid."
    )

    if st.button(
        "🔄 ACTUALIZAR PERPETUOS",
        key="at11_perp_refresh"
    ):

        at9_get_perps.clear()

    try:

        perps_df = at9_get_perps()

        if not perps_df.empty:

            results = []

            for _, row in perps_df.iterrows():

                score, signal, reasons = at10_perp_score(row)

                results.append({

                    "Mercado": row["Mercado"],

                    "Puntuación": (
                        score if score is not None else "N/D"
                    ),

                    "Señal": signal,

                    "Mark Price": row["Mark Price"],

                    "Cambio 24h %": row["Cambio 24h %"],

                    "Funding %": row["Funding %"],

                    "Open Interest": row["Open Interest"],

                    "Volumen 24h": row["Volumen 24h"],

                    "Motivos": reasons

                })

            perp_ranking = pd.DataFrame(results)

            perp_ranking["_orden"] = pd.to_numeric(
                perp_ranking["Puntuación"],
                errors="coerce"
            )

            perp_ranking = perp_ranking.sort_values(
                "_orden",
                ascending=False,
                na_position="last"
            ).drop(columns=["_orden"])

            search = st.text_input(
                "Buscar mercado",
                placeholder="BTC, ETH, SOL, DOGE...",
                key="at11_search_perp"
            )

            if search:

                perp_ranking = perp_ranking[
                    perp_ranking["Mercado"].str.contains(
                        search,
                        case=False,
                        na=False
                    )
                ]

            st.metric(
                "Mercados analizados",
                len(perp_ranking)
            )

            st.dataframe(
                perp_ranking,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info("No hay mercados disponibles.")

    except Exception as error:

        st.error(
            f"Error en el radar de perpetuos: {error}"
        )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "AI TRADING TERMINAL 11.0 | SOLANA + PERPETUALS | "
    "READ ONLY | PAPER MODE"
)

# ============================================================
# AI TRADING TERMINAL 12.0 — PAPER EXECUTOR
# ============================================================

import streamlit as st
import pandas as pd
from datetime import datetime

# CONFIGURACION PAPER
AT12_CAPITAL_INICIAL = 100.0
AT12_MAX_OPERACION = 25.0
AT12_MAX_POSICIONES = 2
AT12_STOP_LOSS = -3.0
AT12_TAKE_PROFIT = 6.0

# ESTADO DEL SISTEMA
if "at12_cash" not in st.session_state:
    st.session_state.at12_cash = AT12_CAPITAL_INICIAL

if "at12_positions" not in st.session_state:
    st.session_state.at12_positions = []

if "at12_history" not in st.session_state:
    st.session_state.at12_history = []


def at12_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def at12_current_price(position, memes, perps):
    try:
        if position["tipo"] == "MEMECOIN":
            rows = memes[
                memes["Direccion"].astype(str) == str(position["key"])
            ]
            if not rows.empty:
                return at12_number(rows.iloc[0]["Precio USD"])

        if position["tipo"] == "PERP":
            rows = perps[
                perps["Mercado"].astype(str) == str(position["key"])
            ]
            if not rows.empty:
                return at12_number(rows.iloc[0]["Mark Price"])

    except Exception:
        pass

    return 0.0


def at12_close_position(index, price, reason):
    position = st.session_state.at12_positions[index]

    entry = position["entrada"]
    investment = position["inversion"]

    if entry <= 0 or price <= 0:
        return

    direction = 1 if position["direccion"] == "LONG" else -1
    change_pct = ((price - entry) / entry) * 100 * direction
    profit = investment * change_pct / 100

    st.session_state.at12_cash += investment + profit

    st.session_state.at12_history.append({
        "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Activo": position["activo"],
        "Tipo": position["tipo"],
        "Direccion": position["direccion"],
        "Entrada": entry,
        "Salida": price,
        "Inversion": investment,
        "Resultado USDT": round(profit, 4),
        "Resultado %": round(change_pct, 2),
        "Motivo": reason
    })

    st.session_state.at12_positions.pop(index)


# OBTENER DATOS ACTUALES
try:
    at12_memes = at9_get_memecoins()
    if not isinstance(at12_memes, pd.DataFrame):
        at12_memes = pd.DataFrame()
except Exception:
    at12_memes = pd.DataFrame()

try:
    at12_perps = at9_get_perps()
    if not isinstance(at12_perps, pd.DataFrame):
        at12_perps = pd.DataFrame()
except Exception:
    at12_perps = pd.DataFrame()


# COMPROBAR STOP LOSS Y TAKE PROFIT
at12_remaining = []

for position in st.session_state.at12_positions:
    current = at12_current_price(position, at12_memes, at12_perps)

    if current <= 0:
        at12_remaining.append(position)
        continue

    direction = 1 if position["direccion"] == "LONG" else -1
    change = ((current - position["entrada"]) /
              position["entrada"]) * 100 * direction

    if change <= AT12_STOP_LOSS:
        st.session_state.at12_cash += (
            position["inversion"] +
            position["inversion"] * change / 100
        )

        st.session_state.at12_history.append({
            "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Activo": position["activo"],
            "Tipo": position["tipo"],
            "Direccion": position["direccion"],
            "Entrada": position["entrada"],
            "Salida": current,
            "Inversion": position["inversion"],
            "Resultado USDT": round(position["inversion"] * change / 100, 4),
            "Resultado %": round(change, 2),
            "Motivo": "STOP LOSS"
        })

    elif change >= AT12_TAKE_PROFIT:
        st.session_state.at12_cash += (
            position["inversion"] +
            position["inversion"] * change / 100
        )

        st.session_state.at12_history.append({
            "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Activo": position["activo"],
            "Tipo": position["tipo"],
            "Direccion": position["direccion"],
            "Entrada": position["entrada"],
            "Salida": current,
            "Inversion": position["inversion"],
            "Resultado USDT": round(position["inversion"] * change / 100, 4),
            "Resultado %": round(change, 2),
            "Motivo": "TAKE PROFIT"
        })

    else:
        at12_remaining.append(position)

st.session_state.at12_positions = at12_remaining


# INTERFAZ
st.divider()
st.header("🤖 AI TRADING TERMINAL 12.0")
st.subheader("PAPER EXECUTOR — SIMULATED TRADING")

at12_invested = sum(
    p["inversion"] for p in st.session_state.at12_positions
)

at12_unrealized = 0.0

for position in st.session_state.at12_positions:
    price = at12_current_price(position, at12_memes, at12_perps)
    if price > 0 and position["entrada"] > 0:
        direction = 1 if position["direccion"] == "LONG" else -1
        pct = ((price - position["entrada"]) /
               position["entrada"]) * 100 * direction
        at12_unrealized += position["inversion"] * pct / 100

at12_total = (
    st.session_state.at12_cash +
    at12_invested +
    at12_unrealized
)

c1, c2, c3, c4 = st.columns(4)

c1.metric("💰 CASH", f"{st.session_state.at12_cash:.2f} USDT")
c2.metric("📊 INVERTIDO", f"{at12_invested:.2f} USDT")
c3.metric("📈 PNL ABIERTO", f"{at12_unrealized:+.2f} USDT")
c4.metric("🏦 VALOR TOTAL", f"{at12_total:.2f} USDT")

st.caption(
    f"Máximo por operación: {AT12_MAX_OPERACION} USDT | "
    f"Posiciones: {len(st.session_state.at12_positions)}/"
    f"{AT12_MAX_POSICIONES} | "
    f"SL: {AT12_STOP_LOSS}% | TP: +{AT12_TAKE_PROFIT}%"
)

# APERTURA DE OPERACIONES
tab_meme, tab_perp = st.tabs([
    "🚀 MEMECOINS SOLANA",
    "📊 PERPETUALS"
])


def at12_open_trade(tipo, activo, key, price, direction):
    if price <= 0:
        st.error("Precio no válido.")
        return

    if len(st.session_state.at12_positions) >= AT12_MAX_POSICIONES:
        st.error("Has alcanzado el máximo de posiciones.")
        return

    investment = min(
        AT12_MAX_OPERACION,
        st.session_state.at12_cash
    )

    if investment <= 0:
        st.error("No queda capital disponible.")
        return

    st.session_state.at12_cash -= investment

    st.session_state.at12_positions.append({
        "tipo": tipo,
        "activo": str(activo),
        "key": str(key),
        "direccion": direction,
        "entrada": price,
        "inversion": investment,
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })

    st.success(
        f"OPERACIÓN SIMULADA ABIERTA: {activo} — "
        f"{direction} — {investment:.2f} USDT"
    )


with tab_meme:
    st.subheader("Memecoins disponibles")

    if at12_memes.empty:
        st.warning("No hay memecoins disponibles en este momento.")
    else:
        meme_options = []

        for i, row in at12_memes.iterrows():
            name = str(row.get("Nombre", "Token"))
            token = str(row.get("Token", ""))
            price = at12_number(row.get("Precio USD", 0))
            meme_options.append(
                f"{i} | {name} ({token}) | ${price:.8f}"
            )

        selected_meme = st.selectbox(
            "Selecciona una memecoin",
            meme_options,
            key="at12_meme_select"
        )

        meme_index = int(selected_meme.split("|")[0].strip())
        meme_row = at12_memes.loc[meme_index]

        meme_name = str(meme_row.get("Nombre", "Token"))
        meme_price = at12_number(meme_row.get("Precio USD", 0))
        meme_address = str(meme_row.get("Direccion", ""))

        st.write(f"**Activo:** {meme_name}")
        st.write(f"**Precio:** ${meme_price:.10f}")
        st.write(
            f"**Liquidez:** "
            f"${at12_number(meme_row.get('Liquidez USD', 0)):,.2f}"
        )

        if st.button("🟢 COMPRAR EN PAPER", key="at12_buy_meme"):
            at12_open_trade(
                "MEMECOIN",
                meme_name,
                meme_address,
                meme_price,
                "LONG"
            )


with tab_perp:
    st.subheader("Mercados perpetuos")

    if at12_perps.empty:
        st.warning("No hay mercados perpetuos disponibles.")
    else:
        perp_options = at12_perps["Mercado"].astype(str).tolist()

        selected_perp = st.selectbox(
            "Selecciona un mercado",
            perp_options,
            key="at12_perp_select"
        )

        perp_rows = at12_perps[
            at12_perps["Mercado"].astype(str) == selected_perp
        ]

        if not perp_rows.empty:
            perp_row = perp_rows.iloc[0]
            perp_price = at12_number(perp_row.get("Mark Price", 0))

            st.write(f"**Mercado:** {selected_perp}")
            st.write(f"**Mark Price:** ${perp_price:,.6f}")
            st.write(
                f"**Cambio 24h:** "
                f"{at12_number(perp_row.get('Cambio 24h %', 0)):+.2f}%"
            )
            st.write(
                f"**Funding:** "
                f"{at12_number(perp_row.get('Funding %', 0)):.4f}%"
            )

            direction = st.radio(
                "Dirección simulada",
                ["LONG", "SHORT"],
                horizontal=True,
                key="at12_perp_direction"
            )

            if st.button("⚡ ABRIR PERP EN PAPER", key="at12_open_perp"):
                at12_open_trade(
                    "PERP",
                    selected_perp,
                    selected_perp,
                    perp_price,
                    direction
                )


# POSICIONES ABIERTAS
st.divider()
st.subheader("📂 OPEN POSITIONS")

if not st.session_state.at12_positions:
    st.info("No hay posiciones abiertas.")
else:
    for i, position in enumerate(st.session_state.at12_positions):
        current = at12_current_price(
            position, at12_memes, at12_perps
        )

        if current > 0:
            direction = 1 if position["direccion"] == "LONG" else -1
            pct = (
                (current - position["entrada"]) /
                position["entrada"]
            ) * 100 * direction

            pnl = position["inversion"] * pct / 100
        else:
            pct = 0.0
            pnl = 0.0

        with st.container(border=True):
            st.write(
                f"**{position['activo']}** — "
                f"{position['tipo']} — {position['direccion']}"
            )
            st.write(f"Entrada: ${position['entrada']:.10f}")
            st.write(f"Precio actual: ${current:.10f}")
            st.write(f"Inversión: {position['inversion']:.2f} USDT")
            st.write(f"Resultado: {pnl:+.2f} USDT ({pct:+.2f}%)")

            if st.button(
                "Cerrar posición",
                key=f"at12_close_{i}"
            ):
                if current > 0:
                    at12_close_position(i, current, "CIERRE MANUAL")
                    st.rerun()
                else:
                    st.error("No se puede cerrar: precio no disponible.")


# HISTORIAL
st.divider()
st.subheader("📜 PAPER TRADE HISTORY")

if st.session_state.at12_history:
    history_df = pd.DataFrame(st.session_state.at12_history)
    st.dataframe(history_df, use_container_width=True)

    total_trades = len(history_df)
    winners = len(
        history_df[history_df["Resultado USDT"] > 0]
    )
    win_rate = winners / total_trades * 100

    h1, h2, h3 = st.columns(3)
    h1.metric("Operaciones cerradas", total_trades)
    h2.metric("Win Rate", f"{win_rate:.1f}%")
    h3.metric(
        "Beneficio realizado",
        f"{history_df['Resultado USDT'].sum():+.2f} USDT"
    )
else:
    st.info("Todavía no hay operaciones cerradas.")

st.caption(
    "AI TRADING TERMINAL 12.0 | PAPER MODE | "
    "Sin órdenes reales ni conexión de wallets."
)

# ============================================================
# AI TRADING TERMINAL 13.0 — AUTO SIGNALS AI
# READ ONLY / PAPER MODE
# ============================================================

import pandas as pd
import streamlit as st


def at13_num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def at13_memecoin_signal(row):
    liquidity = at13_num(row.get("Liquidez USD", 0))
    volume = at13_num(row.get("Volumen 24h", 0))
    change1 = at13_num(row.get("Cambio 1h %", 0))
    change6 = at13_num(row.get("Cambio 6h %", 0))
    buys = at13_num(row.get("Compras 24h", 0))
    sells = at13_num(row.get("Ventas 24h", 0))

    score = 0
    reasons = []

    if liquidity < 20000:
        return 0, "EVITAR", "Liquidez inferior a 20.000 USD"

    score += 20
    reasons.append("Liquidez suficiente")

    if volume <= 0:
        return 0, "EVITAR", "Volumen no disponible"

    ratio = volume / liquidity

    if ratio >= 2:
        score += 25
        reasons.append("Volumen muy elevado")
    elif ratio >= 1:
        score += 18
        reasons.append("Buen volumen")
    elif ratio >= 0.3:
        score += 10
        reasons.append("Volumen moderado")

    if change1 > 0 and change6 > 0:
        score += 25
        reasons.append("Momentum positivo")
    elif change1 > 0 or change6 > 0:
        score += 12
        reasons.append("Momentum mixto")
    else:
        reasons.append("Momentum negativo")

    total = buys + sells

    if total > 0:
        buy_ratio = buys / total

        if buy_ratio >= 0.65:
            score += 20
            reasons.append("Presión compradora")
        elif buy_ratio >= 0.52:
            score += 12
            reasons.append("Compras superiores a ventas")
        else:
            reasons.append("Presión vendedora")
    else:
        return 0, "EVITAR", "Compras y ventas no disponibles"

    if score >= 75:
        signal = "ENTRAR"
    elif score >= 50:
        signal = "ESPERAR"
    else:
        signal = "EVITAR"

    return score, signal, " | ".join(reasons)


def at13_perp_signal(row):
    change = at13_num(row.get("Cambio 24h %", 0))
    volume = at13_num(row.get("Volumen 24h", 0))
    funding = at13_num(row.get("Funding %", 0))
    oi = at13_num(row.get("Open Interest", 0))

    score = 0
    reasons = []

    if volume <= 0 or oi <= 0:
        return 0, "EVITAR", "Volumen u open interest no disponible", "NEUTRAL"

    direction = "LONG" if change >= 0 else "SHORT"

    score += 20
    reasons.append("Mercado con actividad")

    if abs(change) >= 5:
        score += 25
        reasons.append("Movimiento fuerte")
    elif abs(change) >= 2:
        score += 18
        reasons.append("Movimiento moderado")
    elif abs(change) >= 0.5:
        score += 10
        reasons.append("Movimiento ligero")

    if direction == "LONG" and funding > 0.05:
        score -= 15
        reasons.append("Funding elevado para LONG")
    elif direction == "SHORT" and funding < -0.05:
        score -= 15
        reasons.append("Funding desfavorable para SHORT")
    else:
        score += 15
        reasons.append("Funding sin penalización elevada")

    if volume >= 10000000:
        score += 20
        reasons.append("Volumen alto")
    elif volume >= 1000000:
        score += 12
        reasons.append("Volumen aceptable")

    if abs(change) < 0.5:
        score -= 10
        reasons.append("Poco movimiento")

    score = max(0, min(100, score))

    if score >= 75:
        signal = "ENTRAR"
    elif score >= 50:
        signal = "ESPERAR"
    else:
        signal = "EVITAR"

    return score, signal, " | ".join(reasons), direction


# ------------------------------------------------------------
# ANALISIS DE MERCADOS
# ------------------------------------------------------------

st.divider()
st.header("🧠 AI TRADING TERMINAL 13.0")
st.subheader("AUTO SIGNALS AI")

at13_memes = at12_memes.copy() if isinstance(
    at12_memes, pd.DataFrame
) else pd.DataFrame()

at13_perps = at12_perps.copy() if isinstance(
    at12_perps, pd.DataFrame
) else pd.DataFrame()

at13_meme_results = []
at13_perp_results = []

for _, row in at13_memes.iterrows():
    score, signal, reason = at13_memecoin_signal(row)

    at13_meme_results.append({
        "Token": row.get("Token", ""),
        "Nombre": row.get("Nombre", ""),
        "Precio USD": at13_num(row.get("Precio USD", 0)),
        "Liquidez USD": at13_num(row.get("Liquidez USD", 0)),
        "Volumen 24h": at13_num(row.get("Volumen 24h", 0)),
        "Score": score,
        "Señal": signal,
        "Motivo": reason
    })

for _, row in at13_perps.iterrows():
    score, signal, reason, direction = at13_perp_signal(row)

    at13_perp_results.append({
        "Mercado": row.get("Mercado", ""),
        "Dirección": direction,
        "Cambio 24h %": at13_num(row.get("Cambio 24h %", 0)),
        "Funding %": at13_num(row.get("Funding %", 0)),
        "Score": score,
        "Señal": signal,
        "Motivo": reason
    })

at13_meme_df = pd.DataFrame(at13_meme_results)
at13_perp_df = pd.DataFrame(at13_perp_results)

if not at13_meme_df.empty:
    at13_meme_df = at13_meme_df.sort_values(
        "Score", ascending=False
    )

if not at13_perp_df.empty:
    at13_perp_df = at13_perp_df.sort_values(
        "Score", ascending=False
    )

# ------------------------------------------------------------
# RESUMEN
# ------------------------------------------------------------

at13_all_signals = []

if not at13_meme_df.empty:
    at13_all_signals.extend(
        at13_meme_df["Señal"].tolist()
    )

if not at13_perp_df.empty:
    at13_all_signals.extend(
        at13_perp_df["Señal"].tolist()
    )

at13_entries = at13_all_signals.count("ENTRAR")
at13_waiting = at13_all_signals.count("ESPERAR")
at13_avoided = at13_all_signals.count("EVITAR")

a1, a2, a3, a4 = st.columns(4)

a1.metric("Señales analizadas", len(at13_all_signals))
a2.metric("🟢 ENTRAR", at13_entries)
a3.metric("🟡 ESPERAR", at13_waiting)
a4.metric("🔴 EVITAR", at13_avoided)

# ------------------------------------------------------------
# TABLAS
# ------------------------------------------------------------

tab13_meme, tab13_perp = st.tabs([
    "🚀 MEMECOINS",
    "📊 PERPETUALS"
])

with tab13_meme:
    st.write("### Ranking de memecoins")

    if at13_meme_df.empty:
        st.warning("No hay datos suficientes.")
    else:
        st.dataframe(
            at13_meme_df,
            use_container_width=True,
            hide_index=True
        )

        best_meme = at13_meme_df.iloc[0]

        st.write("### Mejor oportunidad detectada")
        st.write(f"**Token:** {best_meme['Nombre']}")
        st.write(f"**Score:** {best_meme['Score']}/100")
        st.write(f"**Señal:** {best_meme['Señal']}")
        st.write(f"**Motivo:** {best_meme['Motivo']}")

with tab13_perp:
    st.write("### Ranking de mercados perpetuos")

    if at13_perp_df.empty:
        st.warning("No hay datos suficientes.")
    else:
        st.dataframe(
            at13_perp_df,
            use_container_width=True,
            hide_index=True
        )

        best_perp = at13_perp_df.iloc[0]

        st.write("### Mejor oportunidad detectada")
        st.write(f"**Mercado:** {best_perp['Mercado']}")
        st.write(f"**Dirección:** {best_perp['Dirección']}")
        st.write(f"**Score:** {best_perp['Score']}/100")
        st.write(f"**Señal:** {best_perp['Señal']}")
        st.write(f"**Motivo:** {best_perp['Motivo']}")

st.caption(
    "AI TRADING TERMINAL 13.0 | "
    "Scoring experimental, no probabilidad de éxito | PAPER MODE"
)

# ============================================================
# AI TRADING TERMINAL 14.0 — AUTO PAPER TRADING
# ============================================================

st.divider()
st.header("🤖 AI TRADING TERMINAL 14.0")
st.subheader("AUTO PAPER TRADING ENGINE")

AT14_MIN_SCORE = 80

if "at14_enabled" not in st.session_state:
    st.session_state.at14_enabled = False

if "at14_log" not in st.session_state:
    st.session_state.at14_log = []

at14_col1, at14_col2 = st.columns(2)

with at14_col1:
    st.metric(
        "Motor automático",
        "ACTIVO" if st.session_state.at14_enabled else "PAUSADO"
    )

with at14_col2:
    st.metric("Score mínimo", f"{AT14_MIN_SCORE}/100")

st.session_state.at14_enabled = st.toggle(
    "Activar operaciones automáticas PAPER",
    value=st.session_state.at14_enabled,
    key="at14_toggle"
)

# COMPROBAR ACTIVOS YA ABIERTOS
at14_open_keys = {
    (p["tipo"], p["key"])
    for p in st.session_state.at12_positions
}

at14_new_trades = 0

if st.session_state.at14_enabled:

    # MEMECOINS
    if not at13_meme_df.empty:
        for _, signal_row in at13_meme_df.iterrows():

            if at14_new_trades >= AT12_MAX_POSICIONES:
                break

            if signal_row["Señal"] != "ENTRAR":
                continue

            if at13_num(signal_row["Score"]) < AT14_MIN_SCORE:
                continue

            token_name = str(signal_row["Nombre"])

            matching = at12_memes[
                at12_memes["Token"].astype(str)
                == str(signal_row["Token"])
            ]

            if matching.empty:
                continue

            market_row = matching.iloc[0]

            token_address = str(market_row["Direccion"])
            token_price = at13_num(market_row["Precio USD"])

            if ("MEMECOIN", token_address) in at14_open_keys:
                continue

            if len(st.session_state.at12_positions) >= AT12_MAX_POSICIONES:
                break

            if st.session_state.at12_cash <= 0:
                break

            at12_open_trade(
                "MEMECOIN",
                token_name,
                token_address,
                token_price,
                "LONG"
            )

            at14_open_keys.add(("MEMECOIN", token_address))
            at14_new_trades += 1

    # PERPETUOS
    if not at13_perp_df.empty:
        for _, signal_row in at13_perp_df.iterrows():

            if at14_new_trades >= AT12_MAX_POSICIONES:
                break

            if signal_row["Señal"] != "ENTRAR":
                continue

            if at13_num(signal_row["Score"]) < AT14_MIN_SCORE:
                continue

            market_name = str(signal_row["Mercado"])

            matching = at12_perps[
                at12_perps["Mercado"].astype(str)
                == market_name
            ]

            if matching.empty:
                continue

            market_row = matching.iloc[0]
            market_price = at13_num(market_row["Mark Price"])
            direction = str(signal_row["Dirección"])

            if ("PERP", market_name) in at14_open_keys:
                continue

            if len(st.session_state.at12_positions) >= AT12_MAX_POSICIONES:
                break

            if st.session_state.at12_cash <= 0:
                break

            at12_open_trade(
                "PERP",
                market_name,
                market_name,
                market_price,
                direction
            )

            at14_open_keys.add(("PERP", market_name))
            at14_new_trades += 1

    if at14_new_trades:
        st.success(
            f"{at14_new_trades} operación(es) PAPER abiertas automáticamente."
        )
    else:
        st.info("No hay señales que cumplan todos los filtros.")

else:
    st.info("Motor automático pausado. No se abrirán nuevas operaciones.")

# HISTORIAL DEL MOTOR
st.write("### Estado del motor")

st.write(f"Posiciones abiertas: {len(st.session_state.at12_positions)}")
st.write(f"Capital disponible: {st.session_state.at12_cash:.2f} USDT")

st.caption(
    "Las órdenes son simuladas. El motor solo evalúa señales "
    "cuando Streamlit ejecuta o actualiza la aplicación."
)

# ============================================================
# AI TRADING TERMINAL 15.0 — PERFORMANCE AI
# ============================================================

import pandas as pd
import streamlit as st

st.divider()
st.header("📈 AI TRADING TERMINAL 15.0")
st.subheader("PERFORMANCE AI — SYSTEM ANALYTICS")

# DATOS
at15_history = pd.DataFrame(st.session_state.at12_history)
at15_positions = st.session_state.at12_positions

at15_initial = 100.0
at15_cash = float(st.session_state.at12_cash)

at15_invested = sum(
    float(p["inversion"]) for p in at15_positions
)

at15_unrealized = 0.0

for position in at15_positions:
    current = at12_current_price(
        position, at12_memes, at12_perps
    )

    entry = float(position["entrada"])

    if current > 0 and entry > 0:
        direction = 1 if position["direccion"] == "LONG" else -1

        change = (
            (current - entry) / entry
        ) * 100 * direction

        at15_unrealized += (
            float(position["inversion"]) * change / 100
        )

at15_realized = 0.0

if not at15_history.empty:
    at15_realized = float(
        at15_history["Resultado USDT"].sum()
    )

at15_total = (
    at15_cash +
    at15_invested +
    at15_unrealized
)

at15_return = (
    (at15_total / at15_initial) - 1
) * 100

# METRICAS PRINCIPALES
st.write("### 🏦 Capital y rendimiento")

c1, c2, c3 = st.columns(3)

c1.metric("Capital inicial", "100.00 USDT")
c2.metric("Valor actual", f"{at15_total:.2f} USDT")
c3.metric("Rentabilidad total", f"{at15_return:+.2f}%")

c4, c5, c6 = st.columns(3)

c4.metric("Cash disponible", f"{at15_cash:.2f} USDT")
c5.metric("PNL realizado", f"{at15_realized:+.2f} USDT")
c6.metric("PNL abierto", f"{at15_unrealized:+.2f} USDT")

# ESTADISTICAS
st.divider()
st.write("### 🎯 Estadísticas de trading")

if not at15_history.empty:

    total_trades = len(at15_history)

    winners = at15_history[
        at15_history["Resultado USDT"] > 0
    ]

    losers = at15_history[
        at15_history["Resultado USDT"] < 0
    ]

    win_rate = len(winners) / total_trades * 100

    avg_win = (
        winners["Resultado USDT"].mean()
        if not winners.empty else 0
    )

    avg_loss = (
        losers["Resultado USDT"].mean()
        if not losers.empty else 0
    )

    gross_profit = winners["Resultado USDT"].sum()
    gross_loss = abs(losers["Resultado USDT"].sum())

    profit_factor = (
        gross_profit / gross_loss
        if gross_loss > 0 else None
    )

    # DRAWDOWN SOBRE OPERACIONES CERRADAS
    equity = [at15_initial]

    for result in at15_history["Resultado USDT"]:
        equity.append(equity[-1] + float(result))

    peak = equity[0]
    max_drawdown = 0.0

    for value in equity:
        peak = max(peak, value)

        if peak > 0:
            drawdown = (peak - value) / peak * 100
            max_drawdown = max(max_drawdown, drawdown)

    a, b, c = st.columns(3)

    a.metric("Operaciones cerradas", total_trades)
    b.metric("Win Rate", f"{win_rate:.1f}%")
    c.metric("Drawdown máximo", f"{max_drawdown:.2f}%")

    d, e, f = st.columns(3)

    d.metric("Operaciones ganadoras", len(winners))
    e.metric("Operaciones perdedoras", len(losers))
    f.metric(
        "Profit Factor",
        f"{profit_factor:.2f}" if profit_factor is not None else "N/D"
    )

    st.write(f"Ganancia media: {avg_win:+.4f} USDT")
    st.write(f"Pérdida media: {avg_loss:+.4f} USDT")

else:
    st.info("Aún no hay operaciones cerradas para calcular estadísticas.")

# ANALISIS POR MERCADO
st.divider()
st.write("### 🔍 Rendimiento por mercado")

if not at15_history.empty:

    market_stats = at15_history.groupby("Tipo").agg(
        Operaciones=("Resultado USDT", "count"),
        Beneficio=("Resultado USDT", "sum"),
        Resultado_medio=("Resultado USDT", "mean")
    ).reset_index()

    st.dataframe(
        market_stats,
        use_container_width=True,
        hide_index=True
    )

else:
    st.info("Todavía no hay resultados por mercado.")

# POSICIONES ABIERTAS
st.divider()
st.write("### 📂 Posiciones abiertas")

if at15_positions:

    open_rows = []

    for position in at15_positions:

        current = at12_current_price(
            position, at12_memes, at12_perps
        )

        entry = float(position["entrada"])

        if current > 0 and entry > 0:
            direction = 1 if position["direccion"] == "LONG" else -1

            change = (
                (current - entry) / entry
            ) * 100 * direction

            pnl = float(position["inversion"]) * change / 100
        else:
            change = 0
            pnl = 0

        open_rows.append({
            "Activo": position["activo"],
            "Tipo": position["tipo"],
            "Dirección": position["direccion"],
            "Entrada": entry,
            "Precio actual": current,
            "Resultado %": round(change, 2),
            "PNL USDT": round(pnl, 4)
        })

    st.dataframe(
        pd.DataFrame(open_rows),
        use_container_width=True,
        hide_index=True
    )

else:
    st.info("No hay posiciones abiertas.")

# HISTORIAL
st.divider()
st.write("### 📜 Historial completo")

if not at15_history.empty:
    st.dataframe(
        at15_history.sort_index(ascending=False),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No hay operaciones cerradas todavía.")

st.caption(
    "15.0 PERFORMANCE AI | PAPER MODE | "
    "Estadísticas basadas en operaciones simuladas."
)

# ============================================================
# AI TRADING TERMINAL 16.0 — BACKTEST PRO FIXED
# HYPERLIQUID PERPETUALS / PAPER RESEARCH
# ============================================================

import streamlit as st
import pandas as pd
import requests
import time

AT16_URL = "https://api.hyperliquid.xyz/info"

AT16_CAPITAL = 100.0
AT16_TRADE_SIZE = 25.0
AT16_STOP = 0.03
AT16_TAKE = 0.06
AT16_FEE = 0.0005
AT16_DAYS = 30


# ------------------------------------------------------------
# HISTORICAL DATA
# ------------------------------------------------------------

def at16_get_candles(coin, days=30):

    end_time = int(time.time() * 1000)
    start_time = end_time - days * 86400000

    payload = {
        "type": "candleSnapshot",
        "req": {
            "coin": coin,
            "interval": "1h",
            "startTime": start_time,
            "endTime": end_time
        }
    }

    response = requests.post(
        AT16_URL,
        json=payload,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    if not isinstance(data, list) or not data:
        return pd.DataFrame()

    df = pd.DataFrame(data)

    required = ["t", "o", "h", "l", "c"]

    if not all(col in df.columns for col in required):
        return pd.DataFrame()

    for col in required:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    df = df.dropna(subset=required)
    df = df.sort_values("t")
    df = df.drop_duplicates("t")

    df["Fecha"] = pd.to_datetime(
        df["t"],
        unit="ms",
        utc=True
    )

    return df.reset_index(drop=True)


# ------------------------------------------------------------
# BACKTEST ENGINE
# ------------------------------------------------------------

def at16_backtest(df, coin):

    if df.empty or len(df) < 60:
        return None

    data = df.copy()

    data["EMA20"] = data["c"].ewm(
        span=20,
        adjust=False
    ).mean()

    data["EMA50"] = data["c"].ewm(
        span=50,
        adjust=False
    ).mean()

    data["Cruce"] = 0

    data.loc[
        (data["EMA20"] > data["EMA50"]) &
        (data["EMA20"].shift(1) <= data["EMA50"].shift(1)),
        "Cruce"
    ] = 1

    data.loc[
        (data["EMA20"] < data["EMA50"]) &
        (data["EMA20"].shift(1) >= data["EMA50"].shift(1)),
        "Cruce"
    ] = -1

    cash = AT16_CAPITAL
    position = None

    trades = []
    equity_curve = []

    for i in range(51, len(data)):

        row = data.iloc[i]
        previous = data.iloc[i - 1]

        open_price = float(row["o"])
        high = float(row["h"])
        low = float(row["l"])
        close = float(row["c"])

        # ----------------------------------------------------
        # CHECK EXISTING POSITION
        # ----------------------------------------------------

        if position is not None:

            entry = position["entry"]
            direction = position["direction"]

            if direction == "LONG":

                stop_price = entry * (1 - AT16_STOP)
                take_price = entry * (1 + AT16_TAKE)

                stop_hit = low <= stop_price
                take_hit = high >= take_price

            else:

                stop_price = entry * (1 + AT16_STOP)
                take_price = entry * (1 - AT16_TAKE)

                stop_hit = high >= stop_price
                take_hit = low <= take_price

            exit_price = None
            reason = None

            # Conservative assumption:
            # SL is considered first if both are touched.

            if stop_hit:

                exit_price = stop_price
                reason = "STOP LOSS"

            elif take_hit:

                exit_price = take_price
                reason = "TAKE PROFIT"

            if exit_price is not None:

                direction_factor = (
                    1 if direction == "LONG" else -1
                )

                gross_pct = (
                    (exit_price - entry) / entry
                ) * direction_factor

                entry_fee = (
                    AT16_TRADE_SIZE * AT16_FEE
                )

                exit_fee = (
                    AT16_TRADE_SIZE *
                    (exit_price / entry) *
                    AT16_FEE
                )

                pnl = (
                    AT16_TRADE_SIZE * gross_pct
                    - entry_fee
                    - exit_fee
                )

                # RETURN RESERVED CAPITAL + NET PNL
                cash += AT16_TRADE_SIZE + pnl

                trades.append({
                    "Mercado": coin,
                    "Dirección": direction,
                    "Entrada": entry,
                    "Salida": exit_price,
                    "Resultado USDT": pnl,
                    "Resultado %": gross_pct * 100,
                    "Motivo": reason,
                    "Fecha": row["Fecha"]
                })

                position = None

        # ----------------------------------------------------
        # NEW ENTRY
        # ----------------------------------------------------

        if (
            position is None
            and int(previous["Cruce"]) != 0
            and cash >= AT16_TRADE_SIZE
        ):

            direction = (
                "LONG"
                if int(previous["Cruce"]) == 1
                else "SHORT"
            )

            # RESERVE CAPITAL WHEN OPENING
            cash -= AT16_TRADE_SIZE

            position = {
                "direction": direction,
                "entry": open_price
            }

        # EQUITY = CASH + RESERVED CAPITAL + UNREALIZED PNL
        unrealized = 0.0

        if position is not None:

            direction_factor = (
                1 if position["direction"] == "LONG"
                else -1
            )

            gross_pct = (
                (close - position["entry"])
                / position["entry"]
            ) * direction_factor

            unrealized = (
                AT16_TRADE_SIZE * gross_pct
                - AT16_TRADE_SIZE * AT16_FEE
            )

        current_equity = (
            cash
            + (
                AT16_TRADE_SIZE
                if position is not None else 0
            )
            + unrealized
        )

        equity_curve.append({
            "Fecha": row["Fecha"],
            "Capital": current_equity
        })

    # --------------------------------------------------------
    # CLOSE FINAL POSITION
    # --------------------------------------------------------

    if position is not None:

        entry = position["entry"]
        direction = position["direction"]

        exit_price = float(data.iloc[-1]["c"])

        direction_factor = (
            1 if direction == "LONG" else -1
        )

        gross_pct = (
            (exit_price - entry) / entry
        ) * direction_factor

        entry_fee = AT16_TRADE_SIZE * AT16_FEE

        exit_fee = (
            AT16_TRADE_SIZE *
            (exit_price / entry) *
            AT16_FEE
        )

        pnl = (
            AT16_TRADE_SIZE * gross_pct
            - entry_fee
            - exit_fee
        )

        cash += AT16_TRADE_SIZE + pnl

        trades.append({
            "Mercado": coin,
            "Dirección": direction,
            "Entrada": entry,
            "Salida": exit_price,
            "Resultado USDT": pnl,
            "Resultado %": gross_pct * 100,
            "Motivo": "CIERRE FINAL",
            "Fecha": data.iloc[-1]["Fecha"]
        })

        position = None

        equity_curve.append({
            "Fecha": data.iloc[-1]["Fecha"],
            "Capital": cash
        })

    # --------------------------------------------------------
    # STATISTICS
    # --------------------------------------------------------

    trades_df = pd.DataFrame(trades)

    equity_df = pd.DataFrame(equity_curve)

    if not trades_df.empty:

        wins = trades_df[
            trades_df["Resultado USDT"] > 0
        ]

        losses = trades_df[
            trades_df["Resultado USDT"] < 0
        ]

        win_rate = (
            len(wins) / len(trades_df)
        ) * 100

        total_pnl = float(
            trades_df["Resultado USDT"].sum()
        )

        gross_profit = float(
            wins["Resultado USDT"].sum()
        )

        gross_loss = abs(float(
            losses["Resultado USDT"].sum()
        ))

        profit_factor = (
            gross_profit / gross_loss
            if gross_loss > 0 else None
        )

    else:

        win_rate = 0.0
        total_pnl = 0.0
        profit_factor = None

    if not equity_df.empty:

        peaks = equity_df["Capital"].cummax()

        drawdowns = (
            (peaks - equity_df["Capital"])
            / peaks
        ) * 100

        max_drawdown = float(drawdowns.max())

    else:

        max_drawdown = 0.0

    return {
        "mercado": coin,
        "operaciones": len(trades_df),
        "win_rate": win_rate,
        "pnl": total_pnl,
        "capital_final": cash,
        "rentabilidad": (
            cash / AT16_CAPITAL - 1
        ) * 100,
        "drawdown": max_drawdown,
        "profit_factor": profit_factor,
        "trades": trades_df,
        "equity": equity_df
    }


# ------------------------------------------------------------
# USER INTERFACE
# ------------------------------------------------------------

st.divider()

st.header("🧪 AI TRADING TERMINAL 16.0")
st.subheader("BACKTEST PRO — FIXED ENGINE")

at16_markets = []

if (
    isinstance(at12_perps, pd.DataFrame)
    and not at12_perps.empty
    and "Mercado" in at12_perps.columns
):

    at16_markets = sorted(
        at12_perps["Mercado"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

if not at16_markets:

    st.warning(
        "No se han encontrado mercados de Hyperliquid."
    )

else:

    at16_coin = st.selectbox(
        "Selecciona mercado",
        at16_markets,
        key="at16_coin_fixed"
    )

    st.write("Periodo: 30 días")
    st.write("Velas: 1 hora")
    st.write("Capital: 100 USDT")
    st.write("Tamaño: 25 USDT")
    st.write("Stop Loss: -3%")
    st.write("Take Profit: +6%")
    st.write("Comisión: 0,05% por lado")

    if st.button(
        "🚀 EJECUTAR BACKTEST CORREGIDO",
        key="at16_run_fixed"
    ):

        try:

            with st.spinner(
                "Descargando histórico y calculando..."
            ):

                historical = at16_get_candles(
                    at16_coin,
                    AT16_DAYS
                )

                result = at16_backtest(
                    historical,
                    at16_coin
                )

            if result is None:

                st.error(
                    "No hay suficientes datos históricos."
                )

            else:

                st.session_state["at16_fixed_result"] = result

                st.success(
                    "Backtest corregido terminado."
                )

        except Exception as error:

            st.error(
                f"Error en el backtest: {error}"
            )


# ------------------------------------------------------------
# RESULTS
# ------------------------------------------------------------

if "at16_fixed_result" in st.session_state:

    result = st.session_state["at16_fixed_result"]

    st.divider()

    st.subheader(
        f"📊 RESULTADOS — {result['mercado']}"
    )

    a, b, c = st.columns(3)

    a.metric(
        "Capital final",
        f"{result['capital_final']:.2f} USDT"
    )

    b.metric(
        "Rentabilidad",
        f"{result['rentabilidad']:+.2f}%"
    )

    c.metric(
        "Beneficio neto",
        f"{result['pnl']:+.2f} USDT"
    )

    d, e, f = st.columns(3)

    d.metric(
        "Operaciones",
        result["operaciones"]
    )

    e.metric(
        "Win Rate",
        f"{result['win_rate']:.1f}%"
    )

    f.metric(
        "Drawdown máximo",
        f"{result['drawdown']:.2f}%"
    )

    st.write(
        "**Profit Factor:**",
        (
            f"{result['profit_factor']:.2f}"
            if result["profit_factor"] is not None
            else "N/D"
        )
    )

    st.write("### 📈 Curva de capital")

    if not result["equity"].empty:

        st.line_chart(
            result["equity"].set_index("Fecha")["Capital"]
        )

    st.write("### 📜 Operaciones")

    if not result["trades"].empty:

        st.dataframe(
            result["trades"],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No se han generado operaciones."
        )

st.caption(
    "AI TRADING TERMINAL 16.0 FIXED | "
    "PAPER MODE | Sin órdenes reales."
)

# ============================================================
# AI TRADING TERMINAL 17.0
# STRATEGY AI — BTC COMPARISON
# PAPER MODE ONLY
# ============================================================

import pandas as pd
import streamlit as st


AT17_TRADE_SIZE = 25.0
AT17_CAPITAL = 100.0
AT17_STOP = 0.03
AT17_TAKE = 0.06
AT17_FEE = 0.0005


# ------------------------------------------------------------
# INDICATORS
# ------------------------------------------------------------

def at17_indicators(df):

    data = df.copy()

    data["EMA20"] = data["c"].ewm(
        span=20, adjust=False
    ).mean()

    data["EMA50"] = data["c"].ewm(
        span=50, adjust=False
    ).mean()

    data["EMA200"] = data["c"].ewm(
        span=200, adjust=False
    ).mean()

    delta = data["c"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, float("nan"))

    data["RSI"] = 100 - (100 / (1 + rs))

    data["MOMENTUM"] = (
        data["c"] / data["c"].shift(5) - 1
    ) * 100

    data["SIGNAL"] = 0

    data.loc[
        (data["EMA20"] > data["EMA50"]) &
        (data["EMA20"].shift(1) <= data["EMA50"].shift(1)),
        "SIGNAL"
    ] = 1

    data.loc[
        (data["EMA20"] < data["EMA50"]) &
        (data["EMA20"].shift(1) >= data["EMA50"].shift(1)),
        "SIGNAL"
    ] = -1

    return data


# ------------------------------------------------------------
# STRATEGY BACKTEST
# ------------------------------------------------------------

def at17_run_strategy(df, coin, filtered=True):

    if df.empty or len(df) < 220:
        return None

    data = at17_indicators(df)

    cash = AT17_CAPITAL
    position = None

    trades = []
    equity_points = []

    for i in range(201, len(data)):

        row = data.iloc[i]
        previous = data.iloc[i - 1]

        open_price = float(row["o"])
        high = float(row["h"])
        low = float(row["l"])
        close = float(row["c"])

        # ----------------------------------------------------
        # EXIT
        # ----------------------------------------------------

        if position is not None:

            entry = position["entry"]
            direction = position["direction"]

            if direction == "LONG":

                stop_price = entry * (1 - AT17_STOP)
                take_price = entry * (1 + AT17_TAKE)

                stop_hit = low <= stop_price
                take_hit = high >= take_price

            else:

                stop_price = entry * (1 + AT17_STOP)
                take_price = entry * (1 - AT17_TAKE)

                stop_hit = high >= stop_price
                take_hit = low <= take_price

            exit_price = None
            reason = None

            if stop_hit:
                exit_price = stop_price
                reason = "STOP LOSS"

            elif take_hit:
                exit_price = take_price
                reason = "TAKE PROFIT"

            if exit_price is not None:

                factor = 1 if direction == "LONG" else -1

                gross_pct = (
                    (exit_price - entry) / entry
                ) * factor

                entry_fee = AT17_TRADE_SIZE * AT17_FEE

                exit_fee = (
                    AT17_TRADE_SIZE *
                    (exit_price / entry) *
                    AT17_FEE
                )

                pnl = (
                    AT17_TRADE_SIZE * gross_pct
                    - entry_fee
                    - exit_fee
                )

                cash += AT17_TRADE_SIZE + pnl

                trades.append({
                    "Mercado": coin,
                    "Dirección": direction,
                    "Entrada": entry,
                    "Salida": exit_price,
                    "PNL USDT": pnl,
                    "Resultado %": gross_pct * 100,
                    "Motivo": reason,
                    "Fecha": row["Fecha"]
                })

                position = None

        # ----------------------------------------------------
        # ENTRY SIGNAL
        # ----------------------------------------------------

        signal = int(previous["SIGNAL"])

        if filtered:

            ema200 = previous["EMA200"]
            rsi = previous["RSI"]
            momentum = previous["MOMENTUM"]
            previous_close = previous["c"]

            if pd.isna(ema200) or pd.isna(rsi) or pd.isna(momentum):
                signal = 0

            elif signal == 1:

                if not (
                    previous_close > ema200
                    and 50 <= rsi <= 70
                    and momentum > 0
                ):
                    signal = 0

            elif signal == -1:

                if not (
                    previous_close < ema200
                    and 30 <= rsi <= 50
                    and momentum < 0
                ):
                    signal = 0

        if (
            position is None
            and signal != 0
            and cash >= AT17_TRADE_SIZE
        ):

            direction = "LONG" if signal == 1 else "SHORT"

            cash -= AT17_TRADE_SIZE

            position = {
                "direction": direction,
                "entry": open_price
            }

        # ----------------------------------------------------
        # EQUITY
        # ----------------------------------------------------

        unrealized = 0.0
        reserved = 0.0

        if position is not None:

            factor = (
                1 if position["direction"] == "LONG"
                else -1
            )

            gross_pct = (
                (close - position["entry"])
                / position["entry"]
            ) * factor

            unrealized = (
                AT17_TRADE_SIZE * gross_pct
                - AT17_TRADE_SIZE * AT17_FEE
            )

            reserved = AT17_TRADE_SIZE

        equity_points.append({
            "Fecha": row["Fecha"],
            "Capital": cash + reserved + unrealized
        })

    # --------------------------------------------------------
    # FINAL CLOSE
    # --------------------------------------------------------

    if position is not None:

        entry = position["entry"]
        direction = position["direction"]

        exit_price = float(data.iloc[-1]["c"])

        factor = 1 if direction == "LONG" else -1

        gross_pct = (
            (exit_price - entry) / entry
        ) * factor

        entry_fee = AT17_TRADE_SIZE * AT17_FEE

        exit_fee = (
            AT17_TRADE_SIZE *
            (exit_price / entry) *
            AT17_FEE
        )

        pnl = (
            AT17_TRADE_SIZE * gross_pct
            - entry_fee
            - exit_fee
        )

        cash += AT17_TRADE_SIZE + pnl

        trades.append({
            "Mercado": coin,
            "Dirección": direction,
            "Entrada": entry,
            "Salida": exit_price,
            "PNL USDT": pnl,
            "Resultado %": gross_pct * 100,
            "Motivo": "CIERRE FINAL",
            "Fecha": data.iloc[-1]["Fecha"]
        })

        equity_points.append({
            "Fecha": data.iloc[-1]["Fecha"],
            "Capital": cash
        })

    # --------------------------------------------------------
    # STATISTICS
    # --------------------------------------------------------

    trades_df = pd.DataFrame(trades)
    equity_df = pd.DataFrame(equity_points)

    if len(trades_df):

        wins = trades_df[trades_df["PNL USDT"] > 0]
        losses = trades_df[trades_df["PNL USDT"] < 0]

        win_rate = len(wins) / len(trades_df) * 100

        pnl = float(trades_df["PNL USDT"].sum())

        gross_profit = float(wins["PNL USDT"].sum())
        gross_loss = abs(float(losses["PNL USDT"].sum()))

        profit_factor = (
            gross_profit / gross_loss
            if gross_loss > 0 else None
        )

    else:

        win_rate = 0.0
        pnl = 0.0
        profit_factor = None

    if len(equity_df):

        peak = equity_df["Capital"].cummax()

        drawdown = (
            (peak - equity_df["Capital"]) / peak
        ) * 100

        max_drawdown = float(drawdown.max())

    else:

        max_drawdown = 0.0

    return {
        "capital": cash,
        "pnl": pnl,
        "return": (cash / AT17_CAPITAL - 1) * 100,
        "trades": len(trades_df),
        "win_rate": win_rate,
        "drawdown": max_drawdown,
        "profit_factor": profit_factor,
        "history": trades_df,
        "equity": equity_df
    }


# ------------------------------------------------------------
# USER INTERFACE
# ------------------------------------------------------------

st.divider()

st.header("🧠 STRATEGY AI 17.0")
st.caption("BTC — Comparación de estrategias | PAPER MODE")

st.write("**Mercado:** BTC")
st.write("**Periodo:** últimos 30 días")
st.write("**Temporalidad:** 1 hora")
st.write("**Capital:** 100 USDT")
st.write("**Operación:** 25 USDT")
st.write("**Stop Loss:** -3%")
st.write("**Take Profit:** +6%")

if st.button(
    "🚀 COMPARAR ESTRATEGIAS BTC",
    key="at17_compare"
):

    try:

        with st.spinner("Analizando BTC y comparando estrategias..."):

            historical = at16_get_candles("BTC", 30)

            base_result = at17_run_strategy(
                historical,
                "BTC",
                filtered=False
            )

            ai_result = at17_run_strategy(
                historical,
                "BTC",
                filtered=True
            )

            if base_result is None or ai_result is None:

                st.error("No hay suficientes datos históricos.")

            else:

                st.session_state["at17_base"] = base_result
                st.session_state["at17_ai"] = ai_result

                st.success("Comparación terminada.")

    except Exception as error:

        st.error(f"Error: {error}")


# ------------------------------------------------------------
# COMPARISON RESULTS
# ------------------------------------------------------------

if (
    "at17_base" in st.session_state
    and "at17_ai" in st.session_state
):

    base = st.session_state["at17_base"]
    ai = st.session_state["at17_ai"]

    st.subheader("📊 RESULTADOS COMPARADOS")

    comparison = pd.DataFrame([
        {
            "Estrategia": "BASE EMA20/50",
            "Capital final": base["capital"],
            "Rentabilidad %": base["return"],
            "Operaciones": base["trades"],
            "Win Rate %": base["win_rate"],
            "Drawdown %": base["drawdown"]
        },
        {
            "Estrategia": "AI FILTERED",
            "Capital final": ai["capital"],
            "Rentabilidad %": ai["return"],
            "Operaciones": ai["trades"],
            "Win Rate %": ai["win_rate"],
            "Drawdown %": ai["drawdown"]
        }
    ])

    st.dataframe(
        comparison.round(2),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("📈 Curvas de capital")

    base_curve = base["equity"].copy()
    ai_curve = ai["equity"].copy()

    if not base_curve.empty:
        st.write("BASE EMA20/50")
        st.line_chart(
            base_curve.set_index("Fecha")["Capital"]
        )

    if not ai_curve.empty:
        st.write("AI FILTERED")
        st.line_chart(
            ai_curve.set_index("Fecha")["Capital"]
        )

    st.subheader("📜 Operaciones AI FILTERED")

    if not ai["history"].empty:

        st.dataframe(
            ai["history"],
            use_container_width=True,
            hide_index=True
        )

    st.write("### 🏆 Profit Factor")

    st.write(
        "BASE:",
        round(base["profit_factor"], 2)
        if base["profit_factor"] is not None else "N/D"
    )

    st.write(
        "AI:",
        round(ai["profit_factor"], 2)
        if ai["profit_factor"] is not None else "N/D"
    )

    difference = ai["return"] - base["return"]

    st.metric(
        "Diferencia AI vs BASE",
        f"{difference:+.2f} puntos porcentuales"
    )

st.caption(
    "Módulo experimental. Resultados históricos, "
    "sin garantía de resultados futuros. PAPER MODE."
)

# ============================================================
# AI TRADING TERMINAL 18.0
# MULTI-STRATEGY ENGINE
# BTC / HYPERLIQUID / PAPER MODE
# ============================================================

import numpy as np
import pandas as pd
import streamlit as st


# ------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------

AT18_CAPITAL = 100.0
AT18_TRADE_SIZE = 25.0

AT18_STOP = 0.025
AT18_TAKE = 0.05

AT18_FEE = 0.0005
AT18_SLIPPAGE = 0.0005

AT18_MIN_TRADES = 5


# ------------------------------------------------------------
# INDICATORS
# ------------------------------------------------------------

def at18_prepare_data(df):

    data = df.copy()

    for col in ["o", "h", "l", "c"]:
        data[col] = pd.to_numeric(
            data[col], errors="coerce"
        )

    if "v" not in data.columns:
        data["v"] = 0.0

    data["v"] = pd.to_numeric(
        data["v"], errors="coerce"
    ).fillna(0)

    data = data.dropna(
        subset=["o", "h", "l", "c"]
    ).reset_index(drop=True)

    # Trend
    data["EMA20"] = data["c"].ewm(
        span=20, adjust=False
    ).mean()

    data["EMA50"] = data["c"].ewm(
        span=50, adjust=False
    ).mean()

    data["EMA200"] = data["c"].ewm(
        span=200, adjust=False
    ).mean()

    # RSI
    delta = data["c"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    data["RSI"] = 100 - (100 / (1 + rs))

    # Momentum
    data["ROC12"] = (
        data["c"] / data["c"].shift(12) - 1
    ) * 100

    # Volume
    data["VOL_SMA"] = data["v"].rolling(20).mean()

    # Breakout levels: previous 20 candles only
    data["HIGH20"] = (
        data["h"].rolling(20).max().shift(1)
    )

    data["LOW20"] = (
        data["l"].rolling(20).min().shift(1)
    )

    # Bollinger Bands
    data["BB_MID"] = data["c"].rolling(20).mean()

    data["BB_STD"] = data["c"].rolling(20).std()

    data["BB_UPPER"] = (
        data["BB_MID"] + 2 * data["BB_STD"]
    )

    data["BB_LOWER"] = (
        data["BB_MID"] - 2 * data["BB_STD"]
    )

    return data


# ------------------------------------------------------------
# STRATEGY SIGNALS
# ------------------------------------------------------------

def at18_get_signal(row, strategy):

    close = row["c"]
    rsi = row["RSI"]

    if pd.isna(rsi):
        return 0

    # 1. TREND FOLLOWING
    if strategy == "TREND FOLLOWING":

        if (
            close > row["EMA200"]
            and row["EMA20"] > row["EMA50"]
            and close > row["EMA20"]
            and 45 <= rsi <= 68
        ):
            return 1

        if (
            close < row["EMA200"]
            and row["EMA20"] < row["EMA50"]
            and close < row["EMA20"]
            and 32 <= rsi <= 55
        ):
            return -1

    # 2. BREAKOUT
    elif strategy == "BREAKOUT":

        if (
            not pd.isna(row["HIGH20"])
            and close > row["HIGH20"]
        ):
            return 1

        if (
            not pd.isna(row["LOW20"])
            and close < row["LOW20"]
        ):
            return -1

    # 3. MOMENTUM
    elif strategy == "MOMENTUM":

        if (
            row["ROC12"] > 1.0
            and row["v"] > row["VOL_SMA"] * 1.1
        ):
            return 1

        if (
            row["ROC12"] < -1.0
            and row["v"] > row["VOL_SMA"] * 1.1
        ):
            return -1

    # 4. MEAN REVERSION
    elif strategy == "MEAN REVERSION":

        if (
            close < row["BB_LOWER"]
            and rsi < 30
        ):
            return 1

        if (
            close > row["BB_UPPER"]
            and rsi > 70
        ):
            return -1

    return 0


# ------------------------------------------------------------
# BACKTEST ENGINE
# ------------------------------------------------------------

def at18_backtest(data, strategy, start_index, end_index):

    cash = AT18_CAPITAL
    position = None

    trades = []
    equity_points = []

    for i in range(start_index + 1, end_index):

        row = data.iloc[i]
        previous = data.iloc[i - 1]

        open_price = float(row["o"])
        high = float(row["h"])
        low = float(row["l"])
        close = float(row["c"])

        previous_signal = at18_get_signal(
            previous, strategy
        )

        closed_this_bar = False

        # ----------------------------------------------------
        # EXIT
        # ----------------------------------------------------

        if position is not None:

            entry = position["entry"]
            direction = position["direction"]

            if direction == "LONG":

                stop_price = entry * (1 - AT18_STOP)
                take_price = entry * (1 + AT18_TAKE)

                stop_hit = low <= stop_price
                take_hit = high >= take_price

            else:

                stop_price = entry * (1 + AT18_STOP)
                take_price = entry * (1 - AT18_TAKE)

                stop_hit = high >= stop_price
                take_hit = low <= take_price

            exit_price = None
            reason = None

            # Conservative: stop wins if both touched.
            if stop_hit:

                exit_price = stop_price
                reason = "STOP LOSS"

            elif take_hit:

                exit_price = take_price
                reason = "TAKE PROFIT"

            elif (
                previous_signal != 0
                and previous_signal != position["signal"]
            ):

                exit_price = open_price
                reason = "SIGNAL REVERSAL"

            if exit_price is not None:

                # Adverse slippage on exit
                if direction == "LONG":
                    execution_exit = (
                        exit_price * (1 - AT18_SLIPPAGE)
                    )
                else:
                    execution_exit = (
                        exit_price * (1 + AT18_SLIPPAGE)
                    )

                factor = (
                    1 if direction == "LONG" else -1
                )

                gross_pct = (
                    (execution_exit - entry) / entry
                ) * factor

                entry_fee = AT18_TRADE_SIZE * AT18_FEE

                exit_fee = (
                    AT18_TRADE_SIZE
                    * (execution_exit / entry)
                    * AT18_FEE
                )

                pnl = (
                    AT18_TRADE_SIZE * gross_pct
                    - entry_fee
                    - exit_fee
                )

                cash += AT18_TRADE_SIZE + pnl

                trades.append({
                    "Estrategia": strategy,
                    "Dirección": direction,
                    "Entrada": entry,
                    "Salida": execution_exit,
                    "PNL USDT": pnl,
                    "Resultado %": gross_pct * 100,
                    "Motivo": reason,
                    "Fecha": row["Fecha"]
                })

                position = None
                closed_this_bar = True

        # ----------------------------------------------------
        # ENTRY
        # ----------------------------------------------------

        if (
            position is None
            and not closed_this_bar
            and previous_signal != 0
            and cash >= AT18_TRADE_SIZE
        ):

            direction = (
                "LONG" if previous_signal == 1
                else "SHORT"
            )

            # Adverse slippage on entry
            if direction == "LONG":
                execution_entry = (
                    open_price * (1 + AT18_SLIPPAGE)
                )
            else:
                execution_entry = (
                    open_price * (1 - AT18_SLIPPAGE)
                )

            cash -= AT18_TRADE_SIZE

            position = {
                "direction": direction,
                "entry": execution_entry,
                "signal": previous_signal
            }

        # ----------------------------------------------------
        # MARK TO MARKET
        # ----------------------------------------------------

        reserved = 0.0
        unrealized = 0.0

        if position is not None:

            factor = (
                1 if position["direction"] == "LONG"
                else -1
            )

            gross_pct = (
                (close - position["entry"])
                / position["entry"]
            ) * factor

            unrealized = (
                AT18_TRADE_SIZE * gross_pct
                - AT18_TRADE_SIZE * AT18_FEE
            )

            reserved = AT18_TRADE_SIZE

        equity = cash + reserved + unrealized

        equity_points.append({
            "Fecha": row["Fecha"],
            "Capital": equity
        })

    # --------------------------------------------------------
    # FINAL CLOSE
    # --------------------------------------------------------

    if position is not None:

        entry = position["entry"]
        direction = position["direction"]

        raw_exit = float(data.iloc[end_index - 1]["c"])

        if direction == "LONG":
            execution_exit = raw_exit * (1 - AT18_SLIPPAGE)
        else:
            execution_exit = raw_exit * (1 + AT18_SLIPPAGE)

        factor = 1 if direction == "LONG" else -1

        gross_pct = (
            (execution_exit - entry) / entry
        ) * factor

        entry_fee = AT18_TRADE_SIZE * AT18_FEE

        exit_fee = (
            AT18_TRADE_SIZE
            * (execution_exit / entry)
            * AT18_FEE
        )

        pnl = (
            AT18_TRADE_SIZE * gross_pct
            - entry_fee
            - exit_fee
        )

        cash += AT18_TRADE_SIZE + pnl

        trades.append({
            "Estrategia": strategy,
            "Dirección": direction,
            "Entrada": entry,
            "Salida": execution_exit,
            "PNL USDT": pnl,
            "Resultado %": gross_pct * 100,
            "Motivo": "CIERRE FINAL",
            "Fecha": data.iloc[end_index - 1]["Fecha"]
        })

        equity_points.append({
            "Fecha": data.iloc[end_index - 1]["Fecha"],
            "Capital": cash
        })

    # --------------------------------------------------------
    # METRICS
    # --------------------------------------------------------

    trades_df = pd.DataFrame(trades)
    equity_df = pd.DataFrame(equity_points)

    if len(trades_df):

        wins = trades_df[
            trades_df["PNL USDT"] > 0
        ]

        losses = trades_df[
            trades_df["PNL USDT"] < 0
        ]

        win_rate = (
            len(wins) / len(trades_df)
        ) * 100

        total_pnl = float(
            trades_df["PNL USDT"].sum()
        )

        gross_profit = float(
            wins["PNL USDT"].sum()
        )

        gross_loss = abs(float(
            losses["PNL USDT"].sum()
        ))

        profit_factor = (
            gross_profit / gross_loss
            if gross_loss > 0 else None
        )

    else:

        win_rate = 0.0
        total_pnl = 0.0
        profit_factor = None

    if len(equity_df):

        peaks = equity_df["Capital"].cummax()

        drawdowns = (
            (peaks - equity_df["Capital"]) / peaks
        ) * 100

        max_drawdown = float(drawdowns.max())

    else:

        max_drawdown = 0.0

    return {
        "capital": cash,
        "pnl": total_pnl,
        "return": (cash / AT18_CAPITAL - 1) * 100,
        "trades": len(trades_df),
        "win_rate": win_rate,
        "drawdown": max_drawdown,
        "profit_factor": profit_factor,
        "history": trades_df,
        "equity": equity_df
    }


# ------------------------------------------------------------
# RUN ALL STRATEGIES
# ------------------------------------------------------------

AT18_STRATEGIES = [
    "TREND FOLLOWING",
    "BREAKOUT",
    "MOMENTUM",
    "MEAN REVERSION"
]


st.divider()

st.header("⚡ AI TRADING TERMINAL 18.0")
st.subheader("MULTI-STRATEGY ENGINE")

st.write("Mercado: BTC")
st.write("Periodo: últimos 30 días")
st.write("Temporalidad: 1 hora")
st.write("Capital por prueba: 100 USDT")
st.write("Tamaño por operación: 25 USDT")
st.write("Stop Loss: 2,5%")
st.write("Take Profit: 5%")
st.write("Comisión y slippage incluidos en la simulación.")

if st.button(
    "🚀 ANALIZAR LAS 4 ESTRATEGIAS",
    key="at18_run"
):

    try:

        with st.spinner(
            "Descargando BTC y evaluando las cuatro estrategias..."
        ):

            historical = at16_get_candles("BTC", 30)

            if historical.empty or len(historical) < 300:

                st.error(
                    "No hay suficientes velas para evaluar las estrategias."
                )

            else:

                prepared = at18_prepare_data(historical)

                split = int(len(prepared) * 0.70)

                results = {}

                for strategy in AT18_STRATEGIES:

                    train = at18_backtest(
                        prepared,
                        strategy,
                        200,
                        split
                    )

                    validation = at18_backtest(
                        prepared,
                        strategy,
                        split,
                        len(prepared)
                    )

                    results[strategy] = {
                        "train": train,
                        "validation": validation
                    }

                st.session_state["at18_results"] = results

                st.success(
                    "Evaluación terminada."
                )

    except Exception as error:

        st.error(
            f"Error en el motor 18.0: {error}"
        )


# ------------------------------------------------------------
# RESULTS
# ------------------------------------------------------------

if "at18_results" in st.session_state:

    results = st.session_state["at18_results"]

    st.subheader("📊 ENTRENAMIENTO — 70%")

    train_rows = []

    for strategy, result in results.items():

        r = result["train"]

        train_rows.append({
            "Estrategia": strategy,
            "Capital final": round(r["capital"], 2),
            "Rentabilidad %": round(r["return"], 2),
            "Operaciones": r["trades"],
            "Win Rate %": round(r["win_rate"], 1),
            "Drawdown %": round(r["drawdown"], 2),
            "Profit Factor": (
                round(r["profit_factor"], 2)
                if r["profit_factor"] is not None
                else "N/D"
            )
        })

    st.dataframe(
        pd.DataFrame(train_rows),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🧪 VALIDACIÓN — 30%")

    validation_rows = []

    for strategy, result in results.items():

        r = result["validation"]

        validation_rows.append({
            "Estrategia": strategy,
            "Capital final": round(r["capital"], 2),
            "Rentabilidad %": round(r["return"], 2),
            "Operaciones": r["trades"],
            "Win Rate %": round(r["win_rate"], 1),
            "Drawdown %": round(r["drawdown"], 2),
            "Profit Factor": (
                round(r["profit_factor"], 2)
                if r["profit_factor"] is not None
                else "N/D"
            )
        })

    validation_df = pd.DataFrame(validation_rows)

    st.dataframe(
        validation_df,
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------------
    # BEST VALIDATION RESULT
    # --------------------------------------------------------

    eligible = [
        strategy
        for strategy, result in results.items()
        if result["validation"]["trades"] >= AT18_MIN_TRADES
    ]

    if eligible:

        best = max(
            eligible,
            key=lambda strategy: (
                results[strategy]["validation"]["return"]
            )
        )

        best_result = results[best]["validation"]

        st.subheader("🏆 MEJOR RESULTADO EN VALIDACIÓN")

        st.write(f"**Estrategia:** {best}")

        st.metric(
            "Rentabilidad de validación",
            f"{best_result['return']:+.2f}%"
        )

        st.metric(
            "Operaciones",
            best_result["trades"]
        )

        st.caption(
            "La mejor estrategia se selecciona por rentabilidad "
            "en validación solo para comparar. No significa que "
            "esté demostrada ni que vaya a ser rentable."
        )

        st.subheader("📈 Curva de validación")

        if not best_result["equity"].empty:

            st.line_chart(
                best_result["equity"].set_index("Fecha")["Capital"]
            )

        st.subheader("📜 Operaciones de la estrategia")

        if not best_result["history"].empty:

            st.dataframe(
                best_result["history"],
                use_container_width=True,
                hide_index=True
            )

    else:

        st.warning(
            "Ninguna estrategia alcanza el mínimo de "
            "operaciones para una comparación razonable."
        )

st.caption(
    "AI TRADING TERMINAL 18.0 | PAPER MODE | "
    "Backtest experimental, sin órdenes reales."
)

# ============================================================
# AI TRADING TERMINAL 19.0
# BTC RESEARCH LAB — 180 DAYS
# 1H / 4H / WALK-FORWARD / BUY & HOLD
# PAPER MODE ONLY
# ============================================================

import streamlit as st
import pandas as pd
import requests
import time


AT19_URL = "https://api.hyperliquid.xyz/info"
AT19_DAYS = 180
AT19_CHUNK_DAYS = 30


# ------------------------------------------------------------
# DOWNLOAD 180 DAYS IN CHUNKS
# ------------------------------------------------------------

def at19_get_history(coin="BTC", days=180):

    end_time = int(time.time() * 1000)
    start_time = end_time - days * 86400000

    chunk_ms = AT19_CHUNK_DAYS * 86400000

    all_candles = []
    cursor = start_time

    while cursor < end_time:

        chunk_end = min(
            cursor + chunk_ms,
            end_time
        )

        payload = {
            "type": "candleSnapshot",
            "req": {
                "coin": coin,
                "interval": "1h",
                "startTime": cursor,
                "endTime": chunk_end
            }
        }

        response = requests.post(
            AT19_URL,
            json=payload,
            timeout=30
        )

        response.raise_for_status()

        result = response.json()

        if isinstance(result, list):
            all_candles.extend(result)

        cursor = chunk_end

        time.sleep(0.15)

    if not all_candles:
        return pd.DataFrame()

    df = pd.DataFrame(all_candles)

    required = ["t", "o", "h", "l", "c"]

    if not all(col in df.columns for col in required):
        return pd.DataFrame()

    for col in required:
        df[col] = pd.to_numeric(
            df[col], errors="coerce"
        )

    if "v" not in df.columns:
        df["v"] = 0.0

    df["v"] = pd.to_numeric(
        df["v"], errors="coerce"
    ).fillna(0)

    df = df.dropna(
        subset=["t", "o", "h", "l", "c"]
    )

    df = df.drop_duplicates("t")
    df = df.sort_values("t")

    df["Fecha"] = pd.to_datetime(
        df["t"],
        unit="ms",
        utc=True
    )

    return df.reset_index(drop=True)


# ------------------------------------------------------------
# CONVERT 1H TO 4H
# ------------------------------------------------------------

def at19_make_4h(df):

    if df.empty:
        return pd.DataFrame()

    data = df.copy()

    data = data.set_index("Fecha")

    result = data.resample("4h").agg({
        "o": "first",
        "h": "max",
        "l": "min",
        "c": "last",
        "v": "sum"
    })

    result = result.dropna(
        subset=["o", "h", "l", "c"]
    )

    result = result.reset_index()

    return result


# ------------------------------------------------------------
# BUY & HOLD BENCHMARK
# Same 25 USDT exposure as each strategy
# ------------------------------------------------------------

def at19_buy_hold(df, start_index, end_index):

    if end_index - start_index < 2:
        return None

    entry_raw = float(
        df.iloc[start_index]["o"]
    )

    exit_raw = float(
        df.iloc[end_index - 1]["c"]
    )

    entry = entry_raw * (1 + AT18_SLIPPAGE)
    exit_price = exit_raw * (1 - AT18_SLIPPAGE)

    gross_pct = (
        exit_price / entry - 1
    )

    entry_fee = AT18_TRADE_SIZE * AT18_FEE

    exit_fee = (
        AT18_TRADE_SIZE
        * (exit_price / entry)
        * AT18_FEE
    )

    pnl = (
        AT18_TRADE_SIZE * gross_pct
        - entry_fee
        - exit_fee
    )

    capital = AT18_CAPITAL + pnl

    return {
        "capital": capital,
        "pnl": pnl,
        "return": (
            capital / AT18_CAPITAL - 1
        ) * 100
    }


# ------------------------------------------------------------
# MAX DRAWDOWN FROM EQUITY
# ------------------------------------------------------------

def at19_drawdown(equity):

    if equity.empty:
        return 0.0

    peak = equity["Capital"].cummax()

    dd = (
        (peak - equity["Capital"]) / peak
    ) * 100

    return float(dd.max())


# ------------------------------------------------------------
# RUN ONE TIMEFRAME
# ------------------------------------------------------------

def at19_evaluate_timeframe(df, timeframe):

    if df.empty or len(df) < 400:
        return None

    prepared = at18_prepare_data(df)

    split = int(len(prepared) * 0.70)

    if split <= 200 or len(prepared) - split < 50:
        return None

    output = {}

    for strategy in AT18_STRATEGIES:

        train = at18_backtest(
            prepared,
            strategy,
            200,
            split
        )

        validation = at18_backtest(
            prepared,
            strategy,
            split,
            len(prepared)
        )

        train_benchmark = at19_buy_hold(
            prepared,
            200,
            split
        )

        validation_benchmark = at19_buy_hold(
            prepared,
            split,
            len(prepared)
        )

        output[strategy] = {
            "train": train,
            "validation": validation,
            "train_benchmark": train_benchmark,
            "validation_benchmark": validation_benchmark
        }

    return output


# ------------------------------------------------------------
# RESULTS TABLE
# ------------------------------------------------------------

def at19_build_table(results, period):

    rows = []

    for timeframe, strategies in results.items():

        for strategy, values in strategies.items():

            result = values[period]

            benchmark = values[
                "train_benchmark"
                if period == "train"
                else "validation_benchmark"
            ]

            rows.append({
                "Temporalidad": timeframe,
                "Estrategia": strategy,
                "Rentabilidad %": round(
                    result["return"], 2
                ),
                "Buy & Hold %": round(
                    benchmark["return"], 2
                ),
                "Diferencia vs BTC": round(
                    result["return"] - benchmark["return"], 2
                ),
                "Operaciones": result["trades"],
                "Win Rate %": round(
                    result["win_rate"], 1
                ),
                "Drawdown %": round(
                    result["drawdown"], 2
                ),
                "Profit Factor": (
                    round(result["profit_factor"], 2)
                    if result["profit_factor"] is not None
                    else None
                )
            })

    return pd.DataFrame(rows)


# ============================================================
# USER INTERFACE
# ============================================================

st.divider()

st.header("🔬 AI TRADING TERMINAL 19.0")
st.subheader("BTC RESEARCH LAB")

st.write("Mercado: BTC")
st.write("Histórico: 180 días")
st.write("Temporalidades: 1h y 4h")
st.write("Entrenamiento: 70%")
st.write("Validación: 30%")
st.write("Capital simulado: 100 USDT")
st.write("Exposición por operación: 25 USDT")

st.info(
    "Este módulo investiga estrategias. "
    "No ejecuta compras ni ventas reales."
)

if st.button(
    "🚀 INICIAR INVESTIGACIÓN BTC",
    key="at19_run"
):

    try:

        with st.spinner(
            "Descargando 180 días de BTC..."
        ):

            history_1h = at19_get_history(
                "BTC",
                AT19_DAYS
            )

            history_4h = at19_make_4h(
                history_1h
            )

        if history_1h.empty:

            st.error(
                "No se han podido descargar los datos."
            )

        else:

            st.write(
                f"Velas 1h descargadas: {len(history_1h)}"
            )

            st.write(
                f"Velas 4h calculadas: {len(history_4h)}"
            )

            with st.spinner(
                "Probando estrategias y benchmarks..."
            ):

                results = {}

                if len(history_1h) >= 400:

                    results["1H"] = at19_evaluate_timeframe(
                        history_1h,
                        "1H"
                    )

                if len(history_4h) >= 400:

                    results["4H"] = at19_evaluate_timeframe(
                        history_4h,
                        "4H"
                    )

                results = {
                    key: value
                    for key, value in results.items()
                    if value is not None
                }

                st.session_state["at19_results"] = results

                st.session_state["at19_history_1h"] = history_1h

                st.success(
                    "Investigación terminada."
                )

    except Exception as error:

        st.error(
            f"Error en investigación: {error}"
        )


# ============================================================
# DISPLAY RESULTS
# ============================================================

if "at19_results" in st.session_state:

    results = st.session_state["at19_results"]

    st.divider()

    st.subheader("📊 ENTRENAMIENTO — 70%")

    train_table = at19_build_table(
        results,
        "train"
    )

    st.dataframe(
        train_table,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🧪 VALIDACIÓN — 30%")

    validation_table = at19_build_table(
        results,
        "validation"
    )

    st.dataframe(
        validation_table,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🏆 MEJORES RESULTADOS DE VALIDACIÓN")

    valid_candidates = validation_table[
        validation_table["Operaciones"] >= 5
    ]

    if not valid_candidates.empty:

        best = valid_candidates.sort_values(
            "Diferencia vs BTC",
            ascending=False
        ).iloc[0]

        st.write(
            f"**Estrategia:** {best['Estrategia']}"
        )

        st.write(
            f"**Temporalidad:** {best['Temporalidad']}"
        )

        st.metric(
            "Rentabilidad",
            f"{best['Rentabilidad %']:+.2f}%"
        )

        st.metric(
            "Diferencia frente a Buy & Hold",
            f"{best['Diferencia vs BTC']:+.2f} puntos"
        )

        if best["Diferencia vs BTC"] <= 0:

            st.warning(
                "La estrategia no ha superado a Buy & Hold "
                "en esta validación."
            )

        else:

            st.success(
                "Ha superado a Buy & Hold en esta muestra. "
                "Todavía necesita más pruebas."
            )

    else:

        st.warning(
            "Ninguna estrategia tiene suficientes operaciones "
            "en validación."
        )

    st.caption(
        "Importante: el benchmark usa 25 USDT de exposición, "
        "igual que cada operación de las estrategias. "
        "No incluye funding histórico ni liquidaciones. "
        "Los resultados no garantizan beneficios futuros."
    )

st.caption(
    "AI TRADING TERMINAL 19.0 | BTC | PAPER MODE"
)

# ============================================================
# AI TRADING TERMINAL 21.1
# SCALPING STRATEGY LAB
# SOLANA MEMECOINS + HYPERLIQUID PERPS
# 1 MINUTE | PAPER MODE ONLY
# ============================================================

import streamlit as st
import pandas as pd
import requests
import time
import numpy as np


# ------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------

AT21_INITIAL_CAPITAL = 100.0
AT21_TRADE_SIZE = 25.0

AT21_GECKO = "https://api.geckoterminal.com/api/v2"
AT21_HYPERLIQUID = "https://api.hyperliquid.xyz/info"

AT21_MEME_LIMIT = 3
AT21_PERP_LIMIT = 3

AT21_STRATEGIES = [
    "EMA MOMENTUM",
    "BREAKOUT",
    "RSI REVERSAL"
]

AT21_COSTS = {
    "MEMECOIN": {
        "fee": 0.001,
        "slippage": 0.0015,
        "stop": 0.008,
        "take": 0.016
    },
    "PERP": {
        "fee": 0.0005,
        "slippage": 0.0005,
        "stop": 0.0035,
        "take": 0.007
    }
}


# ------------------------------------------------------------
# COMMON DATA CLEANING
# ------------------------------------------------------------

def at21_clean_candles(df):

    if df is None or df.empty:
        return pd.DataFrame()

    df = df.copy()

    required = ["o", "h", "l", "c", "v"]

    for col in required:

        if col not in df.columns:
            return pd.DataFrame()

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        )

    df = df.dropna(
        subset=required
    )

    df = df[
        (df["o"] > 0) &
        (df["h"] > 0) &
        (df["l"] > 0) &
        (df["c"] > 0)
    ]

    df = df.sort_values("t") if "t" in df.columns else df

    df = df.reset_index(drop=True)

    return df


# ------------------------------------------------------------
# SOLANA MEMECOIN DATA — 1 MINUTE
# ------------------------------------------------------------

@st.cache_data(ttl=120)
def at21_get_meme_candles(token_address):

    try:

        headers = {
            "Accept": "application/json;version=20230302"
        }

        pool_url = (
            f"{AT21_GECKO}/networks/solana/"
            f"tokens/{token_address}/pools"
        )

        response = requests.get(
            pool_url,
            headers=headers,
            timeout=20
        )

        response.raise_for_status()

        pools = response.json().get(
            "data",
            []
        )

        if not pools:
            return pd.DataFrame()

        # Select pool with highest reported liquidity
        best_pool = max(
            pools,
            key=lambda p: float(
                p.get("attributes", {}).get(
                    "reserve_in_usd", 0
                ) or 0
            )
        )

        pool_address = best_pool.get(
            "attributes", {}
        ).get("address")

        if not pool_address:
            return pd.DataFrame()

        time.sleep(1.2)

        candle_url = (
            f"{AT21_GECKO}/networks/solana/"
            f"pools/{pool_address}/ohlcv/minute"
        )

        candle_response = requests.get(
            candle_url,
            params={
                "aggregate": 1,
                "limit": 1000,
                "currency": "usd"
            },
            headers=headers,
            timeout=20
        )

        candle_response.raise_for_status()

        candle_data = (
            candle_response.json()
            .get("data", {})
            .get("attributes", {})
            .get("ohlcv_list", [])
        )

        if not candle_data:
            return pd.DataFrame()

        df = pd.DataFrame(
            candle_data,
            columns=["t", "o", "h", "l", "c", "v"]
        )

        return at21_clean_candles(df)

    except Exception:
        return pd.DataFrame()


# ------------------------------------------------------------
# HYPERLIQUID PERPETUAL MARKETS
# ------------------------------------------------------------

@st.cache_data(ttl=120)
def at21_get_perp_markets():

    try:

        response = requests.post(
            AT21_HYPERLIQUID,
            json={
                "type": "metaAndAssetCtxs"
            },
            timeout=20
        )

        response.raise_for_status()

        data = response.json()

        meta = data[0]
        contexts = data[1]

        markets = []

        for asset, context in zip(
            meta["universe"],
            contexts
        ):

            symbol = asset.get("name")

            if not symbol or symbol == "BTC":
                continue

            volume = float(
                context.get("dayNtlVlm", 0) or 0
            )

            if volume <= 0:
                continue

            markets.append({
                "symbol": symbol,
                "volume": volume
            })

        markets.sort(
            key=lambda x: x["volume"],
            reverse=True
        )

        return markets[:AT21_PERP_LIMIT]

    except Exception:
        return []


# ------------------------------------------------------------
# HYPERLIQUID 1 MINUTE CANDLES
# ------------------------------------------------------------

@st.cache_data(ttl=60)
def at21_get_perp_candles(coin):

    try:

        end_time = int(
            time.time() * 1000
        )

        # Latest 5000 one-minute candles
        start_time = (
            end_time - 5000 * 60 * 1000
        )

        response = requests.post(
            AT21_HYPERLIQUID,
            json={
                "type": "candleSnapshot",
                "req": {
                    "coin": coin,
                    "interval": "1m",
                    "startTime": start_time,
                    "endTime": end_time
                }
            },
            timeout=30
        )

        response.raise_for_status()

        candles = response.json()

        if not candles:
            return pd.DataFrame()

        df = pd.DataFrame(candles)

        df = df.rename(
            columns={
                "t": "t",
                "o": "o",
                "h": "h",
                "l": "l",
                "c": "c",
                "v": "v"
            }
        )

        return at21_clean_candles(df)

    except Exception:
        return pd.DataFrame()


# ------------------------------------------------------------
# INDICATORS
# ------------------------------------------------------------

def at21_indicators(df):

    df = df.copy()

    df["EMA9"] = (
        df["c"].ewm(
            span=9,
            adjust=False
        ).mean()
    )

    df["EMA21"] = (
        df["c"].ewm(
            span=21,
            adjust=False
        ).mean()
    )

    delta = df["c"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1/14,
        adjust=False,
        min_periods=14
    ).mean()

    avg_loss = loss.ewm(
        alpha=1/14,
        adjust=False,
        min_periods=14
    ).mean()

    rs = avg_gain / avg_loss.replace(
        0,
        np.nan
    )

    df["RSI"] = (
        100 - (100 / (1 + rs))
    )

    df["HIGH15"] = (
        df["h"].shift(1)
        .rolling(15)
        .max()
    )

    df["LOW15"] = (
        df["l"].shift(1)
        .rolling(15)
        .min()
    )

    df["VOL20"] = (
        df["v"].shift(1)
        .rolling(20)
        .mean()
    )

    return df


# ------------------------------------------------------------
# STRATEGY SIGNALS
# ------------------------------------------------------------

def at21_signal(row, strategy, market):

    if pd.isna(row["RSI"]):
        return 0

    if strategy == "EMA MOMENTUM":

        if (
            row["EMA9"] > row["EMA21"]
            and row["c"] > row["EMA9"]
            and row["RSI"] > 50
            and row["RSI"] < 75
        ):
            return 1

        if (
            market == "PERP"
            and row["EMA9"] < row["EMA21"]
            and row["c"] < row["EMA9"]
            and row["RSI"] < 50
            and row["RSI"] > 25
        ):
            return -1

    elif strategy == "BREAKOUT":

        if (
            pd.notna(row["HIGH15"])
            and row["c"] > row["HIGH15"]
        ):
            return 1

        if (
            market == "PERP"
            and pd.notna(row["LOW15"])
            and row["c"] < row["LOW15"]
        ):
            return -1

    elif strategy == "RSI REVERSAL":

        if row["RSI"] < 30:
            return 1

        if (
            market == "PERP"
            and row["RSI"] > 70
        ):
            return -1

    return 0


# ------------------------------------------------------------
# 1 MINUTE BACKTEST ENGINE
# ------------------------------------------------------------

def at21_backtest(df, strategy, market):

    df = at21_indicators(df)

    config = AT21_COSTS[market]

    fee = config["fee"]
    slippage = config["slippage"]

    stop = config["stop"]
    take = config["take"]

    cash = AT21_INITIAL_CAPITAL

    position = None

    trades = []
    equity_values = []

    for i in range(50, len(df)):

        row = df.iloc[i]
        previous = df.iloc[i - 1]

        signal = at21_signal(
            previous,
            strategy,
            market
        )

        open_price = float(row["o"])
        high = float(row["h"])
        low = float(row["l"])
        close = float(row["c"])

        # ----------------------------------------------------
        # CHECK OPEN POSITION
        # ----------------------------------------------------

        if position is not None:

            side = position["side"]
            entry = position["entry"]

            exit_price = None
            reason = None

            if side == 1:

                stop_price = entry * (1 - stop)
                take_price = entry * (1 + take)

                # Conservative: stop first if both touched
                if low <= stop_price:

                    exit_price = stop_price
                    reason = "STOP LOSS"

                elif high >= take_price:

                    exit_price = take_price
                    reason = "TAKE PROFIT"

                elif signal == -1:

                    exit_price = open_price
                    reason = "OPPOSITE SIGNAL"

            else:

                stop_price = entry * (1 + stop)
                take_price = entry * (1 - take)

                if high >= stop_price:

                    exit_price = stop_price
                    reason = "STOP LOSS"

                elif low <= take_price:

                    exit_price = take_price
                    reason = "TAKE PROFIT"

                elif signal == 1:

                    exit_price = open_price
                    reason = "OPPOSITE SIGNAL"

            if exit_price is not None:

                if side == 1:
                    gross_return = (
                        exit_price / entry
                    ) - 1

                else:
                    gross_return = (
                        entry / exit_price
                    ) - 1

                total_cost = 2 * (
                    fee + slippage
                )

                pnl = AT21_TRADE_SIZE * (
                    gross_return - total_cost
                )

                cash += pnl

                trades.append({

                    "PNL": pnl,
                    "Reason": reason,
                    "Side": "LONG" if side == 1 else "SHORT"

                })

                position = None

        # ----------------------------------------------------
        # OPEN NEW POSITION
        # ----------------------------------------------------

        if position is None and signal != 0:

            if market == "MEMECOIN" and signal == -1:
                signal = 0

            if signal != 0:

                position = {
                    "side": signal,
                    "entry": open_price
                }

        equity_values.append(cash)

    # --------------------------------------------------------
    # CLOSE FINAL POSITION
    # --------------------------------------------------------

    if position is not None:

        final_price = float(
            df.iloc[-1]["c"]
        )

        entry = position["entry"]
        side = position["side"]

        if side == 1:
            gross_return = (
                final_price / entry
            ) - 1
        else:
            gross_return = (
                entry / final_price
            ) - 1

        total_cost = 2 * (
            fee + slippage
        )

        pnl = AT21_TRADE_SIZE * (
            gross_return - total_cost
        )

        cash += pnl

        trades.append({
            "PNL": pnl,
            "Reason": "END OF DATA",
            "Side": "LONG" if side == 1 else "SHORT"
        })

        position = None

    # --------------------------------------------------------
    # METRICS
    # --------------------------------------------------------

    trade_df = pd.DataFrame(trades)

    if trade_df.empty:

        return {
            "return": 0.0,
            "trades": 0,
            "win_rate": 0.0,
            "drawdown": 0.0,
            "profit_factor": 0.0
        }

    pnls = trade_df["PNL"]

    wins = pnls[pnls > 0]
    losses = pnls[pnls < 0]

    win_rate = (
        len(wins) / len(pnls)
    ) * 100

    profit_factor = (
        wins.sum() / abs(losses.sum())
        if len(losses) > 0
        else 99.0 if len(wins) > 0 else 0.0
    )

    equity = pd.Series(
        [AT21_INITIAL_CAPITAL] + equity_values
    )

    peak = equity.cummax()

    drawdown = (
        (equity - peak) / peak
    ).min() * 100

    return {

        "return": (
            (cash / AT21_INITIAL_CAPITAL) - 1
        ) * 100,

        "trades": len(trade_df),

        "win_rate": win_rate,

        "drawdown": abs(drawdown),

        "profit_factor": profit_factor

    }


# ------------------------------------------------------------
# RUN ONE ASSET
# ------------------------------------------------------------

def at21_test_asset(name, df, market):

    results = []

    if df is None or len(df) < 100:
        return results

    for strategy in AT21_STRATEGIES:

        try:

            result = at21_backtest(
                df.copy(),
                strategy,
                market
            )

            results.append({

                "Mercado": market,
                "Activo": str(name),
                "Temporalidad": "1M",
                "Estrategia": strategy,

                "Rentabilidad %": result["return"],

                "Operaciones": result["trades"],

                "Win Rate %": result["win_rate"],

                "Drawdown %": result["drawdown"],

                "Profit Factor": result["profit_factor"]

            })

        except Exception:
            continue

    return results


# ------------------------------------------------------------
# DASHBOARD
# ------------------------------------------------------------

st.divider()

st.header("🧠 AI TRADING TERMINAL 21.1")

st.subheader("⚡ SCALPING STRATEGY LAB")

st.write("Mercados: Solana Memecoins + Hyperliquid Perps")
st.write("Temporalidad: 1 minuto")
st.write("Capital virtual: 100 USDT")
st.write("Tamaño por operación: 25 USDT")
st.write("BTC: EXCLUIDO")
st.write("Modo: PAPER ONLY")


# ------------------------------------------------------------
# EXECUTE LAB
# ------------------------------------------------------------

if st.button(
    "🚀 EJECUTAR SCALPING LAB",
    key="at21_scalping_lab_20261229"
):

    all_results = []

    try:

        # -----------------------------------------------
        # MEMECOINS
        # -----------------------------------------------

        with st.spinner(
            "Descargando datos de memecoins..."
        ):

            memes = at9_get_memecoins()

            if (
                memes is not None
                and not memes.empty
                and "Direccion" in memes.columns
            ):

                candidates = memes.copy()

                if "Liquidez USD" in candidates.columns:

                    candidates["Liquidez USD"] = pd.to_numeric(
                        candidates["Liquidez USD"],
                        errors="coerce"
                    )

                    candidates = candidates[
                        candidates["Liquidez USD"] >= 20000
                    ]

                    candidates = candidates.sort_values(
                        "Liquidez USD",
                        ascending=False
                    )

                candidates = (
                    candidates.drop_duplicates(
                        subset=["Direccion"]
                    )
                    .head(AT21_MEME_LIMIT)
                )

                for _, row in candidates.iterrows():

                    token_name = row.get(
                        "Nombre",
                        row["Direccion"]
                    )

                    token_address = str(
                        row["Direccion"]
                    )

                    meme_df = at21_get_meme_candles(
                        token_address
                    )

                    if not meme_df.empty:

                        meme_results = at21_test_asset(
                            token_name,
                            meme_df,
                            "MEMECOIN"
                        )

                        all_results.extend(
                            meme_results
                        )

        # -----------------------------------------------
        # PERPETUALS
        # -----------------------------------------------

        with st.spinner(
            "Descargando velas de perps..."
        ):

            markets = at21_get_perp_markets()

            for market in markets:

                coin = market["symbol"]

                perp_df = at21_get_perp_candles(
                    coin
                )

                if not perp_df.empty:

                    perp_results = at21_test_asset(
                        coin,
                        perp_df,
                        "PERP"
                    )

                    all_results.extend(
                        perp_results
                    )

        # -----------------------------------------------
        # SAVE RESULTS
        # -----------------------------------------------

        if all_results:

            final_results = pd.DataFrame(
                all_results
            )

            st.session_state[
                "at21_scalping_results"
            ] = final_results

            st.success(
                "Scalping Lab terminado."
            )

        else:

            st.warning(
                "No se han obtenido datos suficientes. "
                "Comprueba las fuentes o los límites de API."
            )

    except Exception as error:

        st.error(
            f"Error del laboratorio: {error}"
        )


# ------------------------------------------------------------
# DISPLAY RESULTS
# ------------------------------------------------------------

if "at21_scalping_results" in st.session_state:

    results = st.session_state[
        "at21_scalping_results"
    ]

    st.divider()

    st.subheader("📊 RESULTADOS DE TODAS LAS ESTRATEGIAS")

    st.dataframe(
        results.round(2),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🏆 MEJORES RESULTADOS")

    eligible = results[
        results["Operaciones"] >= 5
    ].copy()

    if not eligible.empty:

        summary = (
            eligible.groupby(
                ["Mercado", "Activo", "Estrategia"]
            )
            .agg(
                Rentabilidad=("Rentabilidad %", "mean"),
                Operaciones=("Operaciones", "sum"),
                Win_Rate=("Win Rate %", "mean"),
                Drawdown=("Drawdown %", "mean"),
                Profit_Factor=("Profit Factor", "mean")
            )
            .reset_index()
            .sort_values(
                "Rentabilidad",
                ascending=False
            )
        )

        st.dataframe(
            summary.round(2),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.warning(
            "No hay estrategias con cinco o más operaciones. "
            "No se puede seleccionar una ganadora."
        )

    st.info(
        "Las velas de 1 minuto contienen mucho ruido. "
        "Los costes de esta simulación son estimaciones, "
        "no tarifas verificadas. No se incluyen funding, "
        "liquidaciones, impacto real de mercado ni "
        "deslizamiento variable. Resultados solo de investigación."
    )


# ------------------------------------------------------------
# FOOTER
# ------------------------------------------------------------

st.caption(
    "AI TRADING TERMINAL 21.1 | "
    "1 MINUTE SCALPING LAB | PAPER MODE"
)

# ============================================================
# AI TRADING TERMINAL 22.0
# QUALITY ENGINE - FIXED BACKTEST CORE
# PAPER MODE
# ============================================================

import numpy as np
import pandas as pd
import streamlit as st

AT22_INITIAL_CAPITAL = 100.0
AT22_TRADE_SIZE = 25.0

AT22_COSTS = {
    "MEMECOIN": {
        "fee": 0.001,
        "slippage": 0.0015,
        "stop": 0.012,
        "take": 0.024
    },
    "PERP": {
        "fee": 0.0005,
        "slippage": 0.0005,
        "stop": 0.005,
        "take": 0.010
    }
}


def at22_prepare_data(raw):

    if raw is None or len(raw) < 150:
        return pd.DataFrame()

    df = raw.copy()

    required = ["t", "o", "h", "l", "c", "v"]

    if not all(x in df.columns for x in required):
        return pd.DataFrame()

    for col in required:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=required).copy()

    # Normalizar timestamps a segundos.
    if df["t"].median() > 1e11:
        df["t"] = df["t"] / 1000

    df["t"] = pd.to_datetime(
        df["t"], unit="s", utc=True
    )

    df = (
        df.sort_values("t")
        .drop_duplicates("t")
        .reset_index(drop=True)
    )

    if len(df) < 150:
        return pd.DataFrame()

    # Indicadores 1m.
    df["EMA9"] = df["c"].ewm(
        span=9, adjust=False
    ).mean()

    df["EMA21"] = df["c"].ewm(
        span=21, adjust=False
    ).mean()

    delta = df["c"].diff()

    gain = delta.clip(lower=0).ewm(
        alpha=1/14, adjust=False
    ).mean()

    loss = (-delta.clip(upper=0)).ewm(
        alpha=1/14, adjust=False
    ).mean()

    rs = gain / loss.replace(0, np.nan)

    df["RSI"] = 100 - 100 / (1 + rs)

    df["VOL20"] = df["v"].rolling(20).mean()

    df["VOL_RATIO"] = (
        df["v"] / df["VOL20"].replace(0, np.nan)
    )

    # Velas 5m cerradas.
    five = (
        df.set_index("t")
        .resample("5min", label="left", closed="left")
        .agg({
            "o": "first",
            "h": "max",
            "l": "min",
            "c": "last",
            "v": "sum"
        })
        .dropna()
        .reset_index()
    )

    five["EMA21_5"] = five["c"].ewm(
        span=21, adjust=False
    ).mean()

    five["EMA50_5"] = five["c"].ewm(
        span=50, adjust=False
    ).mean()

    # Timestamp de disponibilidad: cierre de vela 5m.
    five["t"] = five["t"] + pd.Timedelta(minutes=5)

    five = five[[
        "t", "c", "EMA21_5", "EMA50_5"
    ]].rename(columns={"c": "c_5"})

    df = pd.merge_asof(
        df.sort_values("t"),
        five.sort_values("t"),
        on="t",
        direction="backward"
    )

    df = df.dropna().reset_index(drop=True)

    return df


def at22_signal(row, market, mode):

    long_signal = (
        row["c"] > row["EMA9"]
        and row["EMA9"] > row["EMA21"]
        and row["c_5"] > row["EMA21_5"]
        and row["EMA21_5"] > row["EMA50_5"]
        and 52 <= row["RSI"] <= 68
        and row["VOL_RATIO"] >= 1.2
    )

    short_signal = (
        row["c"] < row["EMA9"]
        and row["EMA9"] < row["EMA21"]
        and row["c_5"] < row["EMA21_5"]
        and row["EMA21_5"] < row["EMA50_5"]
        and 32 <= row["RSI"] <= 48
        and row["VOL_RATIO"] >= 1.2
    )

    if mode == "LONG":
        return 1 if long_signal else 0

    if mode == "SHORT":
        if market != "PERP":
            return 0
        return -1 if short_signal else 0

    if long_signal:
        return 1

    if market == "PERP" and short_signal:
        return -1

    return 0


def at22_backtest(df, market, mode="BOTH"):

    if df is None or len(df) < 100:
        return None

    cfg = AT22_COSTS[market]

    fee = cfg["fee"]
    slip = cfg["slippage"]

    cash = AT22_INITIAL_CAPITAL
    position = None

    trades = []
    equity_curve = [cash]

    for i in range(60, len(df)):

        previous = df.iloc[i - 1]
        row = df.iloc[i]

        signal = at22_signal(
            previous, market, mode
        )

        raw_open = float(row["o"])
        raw_close = float(row["c"])

        if raw_open <= 0 or raw_close <= 0:
            equity_curve.append(cash)
            continue

        # Salidas: primero stop, luego take.
        if position is not None:

            side = position["side"]

            exit_raw = None
            reason = None

            if side == 1:

                if row["l"] <= position["stop"]:
                    exit_raw = position["stop"]
                    reason = "STOP LOSS"

                elif row["h"] >= position["take"]:
                    exit_raw = position["take"]
                    reason = "TAKE PROFIT"

                elif signal == -1:
                    exit_raw = raw_open
                    reason = "OPPOSITE SIGNAL"

            else:

                if row["h"] >= position["stop"]:
                    exit_raw = position["stop"]
                    reason = "STOP LOSS"

                elif row["l"] <= position["take"]:
                    exit_raw = position["take"]
                    reason = "TAKE PROFIT"

                elif signal == 1:
                    exit_raw = raw_open
                    reason = "OPPOSITE SIGNAL"

            if exit_raw is not None:

                if side == 1:

                    exec_exit = exit_raw * (1 - slip)

                    actual_pnl = (
                        position["size"]
                        * (
                            exec_exit /
                            position["entry_exec"] - 1
                        )
                    )

                    gross_pnl = (
                        position["size"]
                        * (
                            exit_raw /
                            position["entry_raw"] - 1
                        )
                    )

                else:

                    exec_exit = exit_raw * (1 + slip)

                    actual_pnl = (
                        position["size"]
                        * (
                            position["entry_exec"] /
                            exec_exit - 1
                        )
                    )

                    gross_pnl = (
                        position["size"]
                        * (
                            position["entry_raw"] /
                            exit_raw - 1
                        )
                    )

                exit_fee = position["size"] * fee

                # La comisión de entrada ya se descontó.
                cash += (
                    position["size"]
                    + actual_pnl
                    - exit_fee
                )

                total_fees = (
                    position["entry_fee"] + exit_fee
                )

                trades.append({
                    "Dirección": (
                        "LONG" if side == 1 else "SHORT"
                    ),
                    "Bruto": gross_pnl,
                    "Comisiones": total_fees,
                    "Deslizamiento": gross_pnl - actual_pnl,
                    "Resultado": actual_pnl - total_fees,
                    "Motivo": reason
                })

                position = None

                equity_curve.append(cash)
                continue

        # Entradas.
        if position is None and signal != 0:

            entry_fee = AT22_TRADE_SIZE * fee

            if cash >= AT22_TRADE_SIZE + entry_fee:

                side = signal

                if side == 1:

                    entry_exec = raw_open * (1 + slip)

                    stop = entry_exec * (1 - cfg["stop"])
                    take = entry_exec * (1 + cfg["take"])

                else:

                    entry_exec = raw_open * (1 - slip)

                    stop = entry_exec * (1 + cfg["stop"])
                    take = entry_exec * (1 - cfg["take"])

                cash -= AT22_TRADE_SIZE + entry_fee

                position = {
                    "side": side,
                    "size": AT22_TRADE_SIZE,
                    "entry_raw": raw_open,
                    "entry_exec": entry_exec,
                    "entry_fee": entry_fee,
                    "stop": stop,
                    "take": take
                }

        # Valoración de posición abierta.
        if position is None:
            equity_curve.append(cash)

        elif position["side"] == 1:

            mark = (
                position["size"]
                * raw_close / position["entry_exec"]
            )

            equity_curve.append(cash + mark)

        else:

            mark = (
                position["size"]
                * position["entry_exec"] / raw_close
            )

            equity_curve.append(cash + mark)

    # Cierre final.
    if position is not None:

        raw_exit = float(df.iloc[-1]["c"])

        if position["side"] == 1:

            exec_exit = raw_exit * (1 - slip)

            actual_pnl = (
                position["size"]
                * (
                    exec_exit /
                    position["entry_exec"] - 1
                )
            )

            gross_pnl = (
                position["size"]
                * (
                    raw_exit /
                    position["entry_raw"] - 1
                )
            )

        else:

            exec_exit = raw_exit * (1 + slip)

            actual_pnl = (
                position["size"]
                * (
                    position["entry_exec"] /
                    exec_exit - 1
                )
            )

            gross_pnl = (
                position["size"]
                * (
                    position["entry_raw"] /
                    raw_exit - 1
                )
            )

        exit_fee = position["size"] * fee

        cash += (
            position["size"]
            + actual_pnl
            - exit_fee
        )

        total_fees = position["entry_fee"] + exit_fee

        trades.append({
            "Dirección": (
                "LONG" if position["side"] == 1 else "SHORT"
            ),
            "Bruto": gross_pnl,
            "Comisiones": total_fees,
            "Deslizamiento": gross_pnl - actual_pnl,
            "Resultado": actual_pnl - total_fees,
            "Motivo": "END OF DATA"
        })

        equity_curve.append(cash)

    trade_df = pd.DataFrame(trades)

    pnl = cash - AT22_INITIAL_CAPITAL

    if len(trade_df):

        wins = trade_df["Resultado"] > 0

        winrate = wins.mean() * 100

        gains = trade_df.loc[
            trade_df["Resultado"] > 0,
            "Resultado"
        ].sum()

        losses = abs(
            trade_df.loc[
                trade_df["Resultado"] < 0,
                "Resultado"
            ].sum()
        )

        pf = gains / losses if losses > 0 else (
            float("inf") if gains > 0 else 0
        )

    else:

        winrate = 0
        pf = 0

    eq = pd.Series(equity_curve)

    dd = (
        eq / eq.cummax() - 1
    ) * 100

    return {
        "Rentabilidad %": pnl / AT22_INITIAL_CAPITAL * 100,
        "Operaciones": len(trade_df),
        "Winrate %": winrate,
        "Drawdown %": abs(dd.min()),
        "Profit Factor": pf,
        "Capital final": cash,
        "Trades": trades,
        "Equity": equity_curve
    }


def at22_evaluate(df, market, mode):

    n = len(df)

    a = int(n * 0.60)
    b = int(n * 0.80)

    # Los indicadores tienen contexto anterior,
    # pero solo se operan las filas del periodo.
    train = at22_backtest(
        df.iloc[:a].copy(),
        market,
        mode
    )

    validation = at22_backtest(
        df.iloc[:b].copy(),
        market,
        mode
    )

    test = at22_backtest(
        df.copy(),
        market,
        mode
    )

    return {
        "TRAIN": train,
        "VALIDATION": validation,
        "TEST": test
    }


# ============================================================
# QUALITY ENGINE 22.0 UI
# ============================================================

st.divider()
st.header("🧠 QUALITY ENGINE 22.0")
st.caption("Memecoins + Perps | PAPER MODE")

at22_mode = st.selectbox(
    "Modo de estrategia",
    ["LONG", "SHORT", "BOTH"],
    key="at22_fixed_mode"
)

if st.button(
    "🚀 EJECUTAR QUALITY ENGINE",
    key="at22_fixed_execute"
):

    assets = []

    try:
        memes = at9_get_memecoins()

        if memes is not None and not memes.empty:

            memes = memes.sort_values(
                "Volumen 24h",
                ascending=False
            )

            for _, item in memes.head(2).iterrows():

                address = item["Direccion"]

                assets.append({
                    "name": str(item["Nombre"]),
                    "market": "MEMECOIN",
                    "loader": lambda a=address: at21_get_meme_candles(a)
                })

    except Exception as e:
        st.warning(f"Memecoins: {e}")

    try:
        perps = at21_get_perp_markets()

        if perps is not None and not perps.empty:

            perps = perps[
                perps["Mercado"].astype(str).str.upper() != "BTC"
            ]

            for _, item in perps.head(2).iterrows():

                coin = item["Mercado"]

                assets.append({
                    "name": str(coin),
                    "market": "PERP",
                    "loader": lambda c=coin: at21_get_perp_candles(c)
                })

    except Exception as e:
        st.warning(f"Perps: {e}")

    results = {}
    progress = st.progress(0)

    for i, asset in enumerate(assets):

        try:

            raw = asset["loader"]()

            prepared = at22_prepare_data(raw)

            if prepared.empty:
                continue

            result = at22_evaluate(
                prepared,
                asset["market"],
                at22_mode
            )

            results[asset["name"]] = {
                "Mercado": asset["market"],
                **result
            }

        except Exception as e:
            st.warning(
                f"{asset['name']}: {e}"
            )

        progress.progress((i + 1) / max(len(assets), 1))

    st.session_state["at22_results"] = results

    rows = []

    for name, result in results.items():

        for period in ["TRAIN", "VALIDATION", "TEST"]:

            metrics = result[period]

            if metrics is None:
                continue

            rows.append({
                "Activo": name,
                "Mercado": result["Mercado"],
                "Periodo": period,
                "Rentabilidad %": metrics["Rentabilidad %"],
                "Operaciones": metrics["Operaciones"],
                "Winrate %": metrics["Winrate %"],
                "Drawdown %": metrics["Drawdown %"],
                "Profit Factor": metrics["Profit Factor"]
            })

    if rows:

        st.subheader("📊 RESULTADOS")

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.warning("No hay datos suficientes.")

st.caption("22.0 — PAPER MODE ONLY")


# ============================================================
# AI TRADING TERMINAL 23.0
# TRADE DIAGNOSTICS
# ============================================================

st.divider()
st.header("🔬 TRADE DIAGNOSTICS 23.0")
st.caption("Análisis de operaciones: bruto, costes, dirección y salidas.")

def at23_find_test_trades(data, path=""):
    found = []

    if isinstance(data, dict):
        for key, value in data.items():
            current_path = f"{path}/{key}"

            if isinstance(value, dict):
                period = str(key).lower()

                if period in ["test", "testing", "prueba"]:
                    trades = value.get("Trades", value.get("trades", []))
                    if isinstance(trades, list):
                        found.append((current_path, trades))

                found.extend(at23_find_test_trades(value, current_path))

            elif isinstance(value, list):
                found.extend(at23_find_test_trades(value, current_path))

    elif isinstance(data, list):
        for index, value in enumerate(data):
            found.extend(
                at23_find_test_trades(value, f"{path}/{index}")
            )

    return found


def at23_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def at23_analyze(trades):
    rows = []

    for trade in trades:
        if not isinstance(trade, dict):
            continue

        rows.append({
            "Dirección": str(
                trade.get("Dirección", "DESCONOCIDA")
            ).upper(),
            "Bruto": at23_number(trade.get("Bruto", 0)),
            "Comisiones": at23_number(
                trade.get("Comisiones", 0)
            ),
            "Deslizamiento": at23_number(
                trade.get("Deslizamiento", 0)
            ),
            "Resultado": at23_number(
                trade.get("Resultado", 0)
            ),
            "Motivo": str(
                trade.get("Motivo", "DESCONOCIDO")
            ).upper()
        })

    return pd.DataFrame(rows)


if st.button(
    "🔍 ANALIZAR OPERACIONES TEST",
    key="at23_diagnostics_button"
):

    results = st.session_state.get("at22_results")

    if not results:
        st.warning(
            "No hay resultados del módulo 22.0. "
            "Ejecuta primero el QUALITY ENGINE."
        )

    else:
        test_groups = at23_find_test_trades(results)

        if not test_groups:
            st.warning(
                "No se encontraron operaciones TEST. "
                "Comprueba que el backtest haya generado trades."
            )

        else:
            all_trades = []

            for path, trades in test_groups:
                for trade in trades:
                    if isinstance(trade, dict):
                        trade_copy = trade.copy()
                        trade_copy["Activo / Periodo"] = path
                        all_trades.append(trade_copy)

            df23 = at23_analyze(all_trades)

            if df23.empty:
                st.warning("No hay operaciones para analizar.")

            else:
                st.subheader("📊 RESULTADO GLOBAL TEST")

                gross = df23["Bruto"].sum()
                fees = df23["Comisiones"].sum()
                slippage = df23["Deslizamiento"].sum()
                net = df23["Resultado"].sum()

                c1, c2, c3, c4 = st.columns(4)

                c1.metric("Resultado bruto", f"{gross:+.4f} USDT")
                c2.metric("Comisiones", f"{fees:.4f} USDT")
                c3.metric("Deslizamiento", f"{slippage:.4f} USDT")
                c4.metric("Resultado neto", f"{net:+.4f} USDT")

                st.subheader("🟢 LONG vs 🔴 SHORT")

                direction_table = (
                    df23.groupby("Dirección")
                    .agg(
                        Operaciones=("Resultado", "count"),
                        Bruto=("Bruto", "sum"),
                        Comisiones=("Comisiones", "sum"),
                        Deslizamiento=("Deslizamiento", "sum"),
                        Neto=("Resultado", "sum")
                    )
                    .reset_index()
                )

                st.dataframe(
                    direction_table,
                    use_container_width=True,
                    hide_index=True
                )

                st.subheader("🚪 MOTIVOS DE CIERRE")

                reason_table = (
                    df23.groupby("Motivo")
                    .agg(
                        Operaciones=("Resultado", "count"),
                        Resultado=("Resultado", "sum")
                    )
                    .reset_index()
                )

                st.dataframe(
                    reason_table,
                    use_container_width=True,
                    hide_index=True
                )

                st.subheader("📋 HISTORIAL DE OPERACIONES")

                st.dataframe(
                    df23,
                    use_container_width=True,
                    hide_index=True
                )

                st.subheader("🧠 DIAGNÓSTICO AUTOMÁTICO")

                if gross <= 0:
                    st.error(
                        "La estrategia pierde antes de descontar "
                        "los costes. Hay que revisar las entradas."
                    )

                elif net <= 0:
                    st.warning(
                        "La estrategia genera beneficio bruto, "
                        "pero los costes se comen el resultado."
                    )

                else:
                    st.success(
                        "El resultado neto de las operaciones "
                        "TEST es positivo."
                    )

                if not direction_table.empty:
                    worst = direction_table.sort_values(
                        "Neto"
                    ).iloc[0]

                    st.info(
                        f"La dirección con peor resultado es "
                        f"{worst['Dirección']}: "
                        f"{worst['Neto']:+.4f} USDT."
                    )

                st.caption(
                    "Diagnóstico basado en los trades guardados "
                    "por el módulo 22.0. No representa resultados "
                    "de trading real."
                )

st.caption("AI TRADING TERMINAL 23.0 — PAPER MODE")

# ============================================================
# AI TRADING TERMINAL 24.0
# LONG VS SHORT COMPARISON LAB
# PAPER MODE ONLY
# ============================================================

import pandas as pd
import streamlit as st
import numpy as np

st.divider()
st.header("⚔️ STRATEGY LAB 24.0")
st.caption("LONG vs SHORT vs BOTH | Independent comparison")

AT24_MODES = ["LONG", "SHORT", "BOTH"]


def at24_get_assets():

    assets = []

    # SOLANA MEMECOINS
    try:
        memes = at9_get_memecoins()

        if memes is not None and not memes.empty:

            memes = memes.sort_values(
                "Volumen 24h",
                ascending=False
            )

            for _, item in memes.head(2).iterrows():

                address = item["Direccion"]

                assets.append({
                    "name": str(item["Nombre"]),
                    "market": "MEMECOIN",
                    "loader": lambda a=address: at21_get_meme_candles(a)
                })

    except Exception as e:
        st.warning(f"Error memecoins: {e}")

    # PERPETUAL MARKETS
    try:
        perps = at21_get_perp_markets()

        if perps is not None and not perps.empty:

            perps = perps[
                perps["Mercado"].astype(str).str.upper() != "BTC"
            ]

            for _, item in perps.head(2).iterrows():

                coin = item["Mercado"]

                assets.append({
                    "name": str(coin),
                    "market": "PERP",
                    "loader": lambda c=coin: at21_get_perp_candles(c)
                })

    except Exception as e:
        st.warning(f"Error perps: {e}")

    return assets


def at24_run_comparison():

    assets = at24_get_assets()

    results = []
    total = max(len(assets), 1)

    progress = st.progress(0)
    status = st.empty()

    for index, asset in enumerate(assets):

        name = asset["name"]
        market = asset["market"]

        status.info(f"Analizando {name}...")

        try:

            raw = asset["loader"]()

            prepared = at22_prepare_data(raw)

            if prepared.empty:
                continue

            # Mismos datos para las tres variantes.
            for mode in AT24_MODES:

                # SHORT no existe para memecoins.
                if market == "MEMECOIN" and mode == "SHORT":
                    continue

                evaluated = at22_evaluate(
                    prepared.copy(),
                    market,
                    mode
                )

                test = evaluated.get("TEST")
                validation = evaluated.get("VALIDATION")
                train = evaluated.get("TRAIN")

                if test is None:
                    continue

                results.append({
                    "Activo": name,
                    "Mercado": market,
                    "Estrategia": mode,

                    "Train %": (
                        train["Rentabilidad %"]
                        if train else 0
                    ),

                    "Validación %": (
                        validation["Rentabilidad %"]
                        if validation else 0
                    ),

                    "TEST %": test["Rentabilidad %"],
                    "Operaciones": test["Operaciones"],
                    "Winrate %": test["Winrate %"],
                    "Drawdown %": test["Drawdown %"],
                    "Profit Factor": test["Profit Factor"],

                    "Trades": test["Trades"]
                })

        except Exception as e:

            st.warning(f"{name}: {e}")

        progress.progress((index + 1) / total)

    status.success("Comparación terminada.")

    return results


if st.button(
    "🚀 COMPARAR LONG VS SHORT",
    key="at24_execute_comparison"
):

    with st.spinner("Ejecutando las tres estrategias..."):

        at24_results = at24_run_comparison()

    st.session_state["at24_results"] = at24_results


# ============================================================
# DISPLAY RESULTS
# ============================================================

at24_results = st.session_state.get(
    "at24_results",
    []
)

if at24_results:

    df24 = pd.DataFrame(at24_results)

    st.subheader("📊 COMPARACIÓN GENERAL")

    st.dataframe(
        df24.drop(columns=["Trades"]),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🏆 RENTABILIDAD TEST")

    pivot = df24.pivot_table(
        index="Activo",
        columns="Estrategia",
        values="TEST %",
        aggfunc="first"
    )

    st.bar_chart(pivot)

    st.subheader("📉 RIESGO Y OPERACIONES")

    risk_table = df24[[
        "Activo",
        "Mercado",
        "Estrategia",
        "Operaciones",
        "Winrate %",
        "Drawdown %",
        "Profit Factor"
    ]]

    st.dataframe(
        risk_table,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("🔎 RESULTADOS POR DIRECCIÓN")

    for market in ["MEMECOIN", "PERP"]:

        market_df = df24[
            df24["Mercado"] == market
        ]

        if not market_df.empty:

            st.write(f"**{market}**")

            grouped = (
                market_df.groupby("Estrategia")
                .agg({
                    "TEST %": "mean",
                    "Operaciones": "sum",
                    "Winrate %": "mean",
                    "Drawdown %": "mean"
                })
                .reset_index()
            )

            st.dataframe(
                grouped,
                use_container_width=True,
                hide_index=True
            )

    # No declarar ganadora una estrategia sin operaciones.
    valid = df24[
        (df24["Operaciones"] >= 5)
        & (df24["Profit Factor"] > 0)
    ]

    st.subheader("🧠 MEJOR RESULTADO OBSERVADO")

    if not valid.empty:

        best = valid.sort_values(
            "TEST %",
            ascending=False
        ).iloc[0]

        st.metric(
            "Mejor resultado TEST",
            f"{best['TEST %']:+.2f}%",
            f"{best['Activo']} — {best['Estrategia']}"
        )

        st.caption(
            "Es el mejor resultado observado, no una garantía "
            "de rentabilidad futura."
        )

    else:

        st.warning(
            "No hay estrategias con al menos 5 operaciones. "
            "No podemos elegir una ganadora todavía."
        )

    st.subheader("📋 HISTORIAL DE OPERACIONES")

    selected_asset = st.selectbox(
        "Selecciona un activo",
        df24["Activo"].unique(),
        key="at24_asset_detail"
    )

    selected_mode = st.selectbox(
        "Selecciona estrategia",
        df24[
            df24["Activo"] == selected_asset
        ]["Estrategia"].unique(),
        key="at24_mode_detail"
    )

    selected = df24[
        (df24["Activo"] == selected_asset)
        & (df24["Estrategia"] == selected_mode)
    ]

    if not selected.empty:

        trades = selected.iloc[0]["Trades"]

        if trades:

            st.dataframe(
                pd.DataFrame(trades),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info("Esta estrategia no generó operaciones.")

else:

    st.info(
        "Pulsa COMPARAR LONG VS SHORT para comenzar el análisis."
    )

st.caption("AI TRADING TERMINAL 24.0 — PAPER MODE")

