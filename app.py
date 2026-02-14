import datetime as dt
import pandas as pd
import yfinance as yf
import streamlit as st
import matplotlib.pyplot as plt

st.set_page_config(page_title="Acciones — Precio, Total Return y Dividendos", layout="wide")

def to_excel_bytes(df: pd.DataFrame) -> bytes:
    import io
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Monthly")
    return output.getvalue()

@st.cache_data(show_spinner=False, ttl=60*30)
def fetch_daily_actions(tickers, start, end):
    # Descarga diaria con acciones corporativas (dividendos/splits)
    return yf.download(
        tickers=tickers,
        start=start,
        end=end + dt.timedelta(days=1),
        interval="1d",
        actions=True,
        auto_adjust=False,
        group_by="ticker",
        progress=False,
        threads=True,
    )

def extract_series(df: pd.DataFrame, tickers, field: str) -> pd.DataFrame:
    """
    Retorna DataFrame [fecha x tickers] para un campo (Adj Close, Close, Dividends).
    Soporta 1 ticker (columnas simples) o varios (MultiIndex por ticker).
    """
    if df is None or len(df) == 0:
        return pd.DataFrame()

    if isinstance(df.columns, pd.MultiIndex):
        out = {}
        for t in tickers:
            if t in df.columns.get_level_values(0):
                sub = df[t]
                if field in sub.columns:
                    out[t] = sub[field]
        return pd.DataFrame(out)
    else:
        # 1 ticker: columnas simples
        if field in df.columns:
            return pd.DataFrame({tickers[0]: df[field]})
        return pd.DataFrame()

def monthly_last(df_daily: pd.DataFrame) -> pd.DataFrame:
    if df_daily.empty:
        return df_daily
    d = df_daily.copy()
    d.index = pd.to_datetime(d.index)
    return d.resample("MS").last().dropna(how="all")

def monthly_sum(df_daily: pd.DataFrame) -> pd.DataFrame:
    if df_daily.empty:
        return df_daily
    d = df_daily.copy()
    d.index = pd.to_datetime(d.index)
    return d.resample("MS").sum().fillna(0.0)

def total_return_index_monthly(close_m: pd.DataFrame, div_m: pd.DataFrame) -> pd.DataFrame:
    """
    Índice de retorno total mensual (base 100), usando:
      TR_mes = (Close_fin_mes + Dividendos_mes) / Close_fin_mes_anterior
    """
    if close_m.empty:
        return close_m

    close_m = close_m.copy()
    div_m = div_m.reindex(close_m.index).fillna(0.0)

    tr_factor = pd.DataFrame(index=close_m.index, columns=close_m.columns, dtype=float)

    for t in close_m.columns:
        c = close_m[t].astype(float)
        d = div_m[t].astype(float)
        c_prev = c.shift(1)
        f = (c + d) / c_prev
        f.iloc[0] = 1.0
        tr_factor[t] = f.replace([pd.NA, float("inf"), -float("inf")], pd.NA).fillna(1.0)

    return (tr_factor.cumprod()) * 100

def price_index(adjclose_m: pd.DataFrame) -> pd.DataFrame:
    if adjclose_m.empty:
        return adjclose_m
    base = adjclose_m.iloc[0]
    return (adjclose_m / base) * 100

# --------------------------
# UI
# --------------------------
st.title("Comparador de Acciones — Precio, Retorno Total y Dividendos (mensual)")
st.caption("Datos: Yahoo Finance (yfinance). Mensual: precios = último del mes, dividendos = suma del mes.")

st.sidebar.header("Parámetros")
default_tickers = "PG,UL"
tickers_input = st.sidebar.text_input("Tickers (coma)", value=default_tickers)
tickers = [t.strip().upper() for t in tickers_input.split(",") if t.strip()]

today = dt.date.today()
default_start = today - dt.timedelta(days=365*5)

c1, c2 = st.sidebar.columns(2)
start_date = c1.date_input("Inicio", value=default_start, max_value=today)
end_date = c2.date_input("Fin", value=today, min_value=start_date, max_value=today)

line_mode = st.sidebar.selectbox(
    "Líneas a graficar",
    options=[
        "Índice Retorno Total (Close + Dividendos, base 100)",
        "Índice Precio (Adj Close, base 100)",
        "Precio (Adj Close)"
    ],
    index=0
)

show_table = st.sidebar.checkbox("Mostrar tabla", value=True)
allow_download = st.sidebar.checkbox("Descargar Excel", value=True)

st.sidebar.markdown("---")
st.sidebar.write("Notas:")
st.sidebar.write("• UL = Unilever ADR (NYSE). Londres: ULVR.L")
st.sidebar.write("• Dividendos son cash por acción y se agregan por mes.")

if not tickers:
    st.error("Ingresa al menos un ticker.")
    st.stop()

with st.spinner("Descargando datos diarios (con dividendos)..."):
    daily = fetch_daily_actions(tickers, start_date, end_date)

if daily is None or len(daily) == 0:
    st.error("No se pudieron descargar datos. Revisa tickers/fechas o intenta más tarde (Yahoo limita requests).")
    st.stop()

adj_d = extract_series(daily, tickers, "Adj Close")
close_d = extract_series(daily, tickers, "Close")
div_d = extract_series(daily, tickers, "Dividends")

# Mensual
adj_m = monthly_last(adj_d)
close_m = monthly_last(close_d)
div_m = monthly_sum(div_d)

# Elegir líneas
if line_mode.startswith("Índice Retorno Total"):
    lines = total_return_index_monthly(close_m, div_m)
    y_label = "Índice Retorno Total (base 100)"
elif line_mode.startswith("Índice Precio"):
    lines = price_index(adj_m)
    y_label = "Índice Precio (Adj Close, base 100)"
else:
    lines = adj_m
    y_label = "Precio (Adj Close)"

# --------------------------
# Chart
# --------------------------
st.subheader("Gráfica: Líneas (precio/índice) + Barras (dividendos cash mensuales)")

fig, ax1 = plt.subplots(figsize=(12, 5))

for t in tickers:
    if t in lines.columns and lines[t].notna().any():
        ax1.plot(lines.index, lines[t], label=t)

ax1.set_ylabel(y_label)
ax1.set_xlabel("Mes")
ax1.grid(True)
ax1.legend(loc="upper left")

ax2 = ax1.twinx()
for t in tickers:
    if t in div_m.columns:
        ax2.bar(div_m.index, div_m[t], alpha=0.25, label=f"Dividendos {t}")

ax2.set_ylabel("Dividendos (cash) por acción — suma mensual")
ax2.legend(loc="upper right")

st.pyplot(fig, clear_figure=True)

# --------------------------
# Quick metrics
# --------------------------
st.subheader("Resumen del periodo")
cols = st.columns(min(4, len(tickers)))
last_date = lines.index.max().date()

for i, t in enumerate(tickers):
    with cols[i % len(cols)]:
        last_line = float(lines[t].dropna().iloc[-1]) if t in lines.columns and lines[t].notna().any() else float("nan")
        div_12m = float(div_m[t].tail(12).sum()) if t in div_m.columns else 0.0
        st.metric(f"{t} — Último ({last_date})", f"{last_line:,.2f}")
        st.metric(f"{t} — Dividendos últimos 12M", f"{div_12m:,.2f}")

# --------------------------
# Table + Export
# --------------------------
if show_table:
    st.subheader("Tabla mensual (auditoría)")
    out = pd.concat(
        {
            "AdjClose": adj_m,
            "Close": close_m,
            "DivCashMonthly": div_m,
            "PriceIndex_AdjClose": price_index(adj_m),
            "TotalReturnIndex": total_return_index_monthly(close_m, div_m),
        },
        axis=1
    )
    st.dataframe(out, use_container_width=True)

    if allow_download:
        st.download_button(
            "Descargar Excel (mensual)",
            data=to_excel_bytes(out),
            file_name=f"yahoo_{'_'.join(tickers)}_{start_date}_{end_date}_mensual.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
