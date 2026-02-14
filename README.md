# Streamlit — Precio vs Total Return vs Dividendos (Yahoo Finance)

App en Streamlit para comparar acciones con datos de Yahoo Finance (vía `yfinance`).

## Qué corrige esta versión
- Los **dividendos cash** ahora se descargan con `yf.download(..., actions=True)` y se agregan por mes.
- Además de `Adj Close` (precio ajustado), calcula un **Índice de Retorno Total** explícito:
  - TR_mes = (Close_fin_mes + Dividendos_mes) / Close_fin_mes_anterior
  - Índice base 100 acumulado

## Cómo correr
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

## Deploy (Streamlit Cloud)
Sube el repo a GitHub y apunta a `app.py`.

## Notas
- `UL` = Unilever ADR (NYSE). Londres: `ULVR.L`
- Yahoo puede aplicar rate limits; si falla, intenta más tarde o reduce periodo/tickers.
