# scripts/generate_trading_signals.py
import pandas as pd
import numpy as np
from pathlib import Path
import logging

# -------------------------
# Config
# -------------------------
DATA_DIR = Path("data/parquet")
DAILY_TECH_PATH = DATA_DIR / "daily_technical.parquet"
QUARTERLY_FIN_PATH = DATA_DIR / "quarterly_financials.parquet"
ANALYST_RECOMM_PATH = DATA_DIR / "analyst_recommendations.parquet"
OUT_PATH = DATA_DIR / "trading_signals.parquet"

# Exclude indexes / major ETFs from ranking
EXCLUDE_TICKERS = {"^GSPC", "^FCHI", "SPY", "VOO", "IVV"}

RSI_OVERSOLD = 30
RSI_OVERBOUGHT = 70
TRAILING_STOP_PCT = 0.15  # 15% trailing stop

# weights for score components
W_TECH = 0.5
W_FUND = 0.3
W_ANALYST = 0.2

# logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# -------------------------
# Load data
# -------------------------
logger.info("Loading daily technicals...")
df_tech = pd.read_parquet(DAILY_TECH_PATH)

logger.info("Loading quarterly fundamentals...")
df_quarter = pd.read_parquet(QUARTERLY_FIN_PATH)

logger.info("Loading analyst recommendations...")
df_analyst = pd.read_parquet(ANALYST_RECOMM_PATH)

# -------------------------
# Prepare data
# -------------------------
df_tech["Date"] = pd.to_datetime(df_tech["Date"])
df_quarter = df_quarter.sort_values(["ticker","quarter_end"])
df_fin_latest = df_quarter.groupby("ticker").tail(1).set_index("ticker", drop=False)

if "period" in df_analyst.columns:
    df_analyst_latest = df_analyst[df_analyst["period"]==0].set_index("ticker", drop=False)
else:
    df_analyst_latest = df_analyst.groupby("ticker").tail(1).set_index("ticker", drop=False)

# -------------------------
# Helper: Scores
# -------------------------
def tech_score(row):
    rsi = row.get("RSI_14", np.nan)
    rsi_score = np.clip((50.0 - rsi)/50.0, -1, 1) if not pd.isna(rsi) else 0.0
    macd = row.get("MACD", np.nan)
    macd_sig = row.get("MACD_Signal", np.nan)
    macd_score = 0.5 if not pd.isna(macd) and not pd.isna(macd_sig) and macd > macd_sig else -0.5 if not pd.isna(macd) and not pd.isna(macd_sig) else 0.0
    ema20 = row.get("EMA_20", np.nan)
    ema50 = row.get("EMA_50", np.nan)
    ema_score = 0.5 if not pd.isna(ema20) and not pd.isna(ema50) and ema20 > ema50 else -0.25 if not pd.isna(ema20) and not pd.isna(ema50) else 0.0
    return rsi_score*0.6 + macd_score*0.3 + ema_score*0.1

def fund_score(ticker):
    if ticker not in df_fin_latest.index:
        return 0.0
    row = df_fin_latest.loc[ticker]
    s = 0.0
    ni = row.get("Net Income", np.nan)
    if not pd.isna(ni):
        s += 1.0 if ni > 0 else -1.0
    eps = row.get("eps", row.get("EPS", np.nan))
    if not pd.isna(eps):
        s += 0.5 if eps > 0 else -0.5
    # revenue growth
    grp = df_quarter[df_quarter["ticker"] == ticker].sort_values("quarter_end")
    if len(grp) >= 2:
        rev_now = grp.iloc[-1].get("Total Revenue", np.nan)
        rev_prev = grp.iloc[-2].get("Total Revenue", np.nan)
        if not pd.isna(rev_now) and not pd.isna(rev_prev) and rev_prev != 0:
            s += 0.5 if rev_now > rev_prev else -0.2
    return float(np.tanh(s/2.0))

def analyst_score(ticker):
    if ticker not in df_analyst_latest.index:
        return 0.0
    a = df_analyst_latest.loc[ticker]
    buy = float(a.get("buy",0) or 0) + float(a.get("strongBuy",0) or 0)
    sell = float(a.get("sell",0) or 0) + float(a.get("strongSell",0) or 0)
    total = buy + sell
    return float((buy-sell)/total) if total>0 else 0.0

# -------------------------
# Predictive objectives
# -------------------------
def expected_price(row, horizon="1M"):
    """
    Simple projection based on technical slope + fundamental score
    horizon: "1W", "1M", "3M", "1Y"
    """
    t_score = tech_score(row)
    f_score = fund_score(row["ticker"])
    multiplier = {"1W":0.02,"1M":0.05,"3M":0.15,"1Y":0.35}.get(horizon, 0.05)
    return row["Close"] * (1 + t_score*0.5 + f_score*0.5) * (1 + multiplier)

# -------------------------
# Compute signals
# -------------------------
rows = []
logger.info("Computing portfolio recommendations...")
for ticker, g in df_tech.groupby("ticker"):
    if ticker in EXCLUDE_TICKERS:
        continue
    g = g.sort_values("Date")
    prev_signal = "Hold"
    high_since_buy = None
    fscore = fund_score(ticker)
    ascore = analyst_score(ticker)

    for _, row in g.iterrows():
        date = row["Date"]
        price = row["Close"]
        if pd.isna(row.get("RSI_14")) and pd.isna(row.get("MACD")) and pd.isna(row.get("EMA_20")):
            continue

        t_score = tech_score(row)
        score = W_TECH*t_score + W_FUND*fscore + W_ANALYST*ascore

        signal = "Hold"
        if score >= 0.8 and prev_signal != "Buy":
            signal = "Buy"
        elif prev_signal=="Buy" and score<0.2:
            signal = "Sell"

        if signal=="Hold":
            if not pd.isna(row.get("RSI_14")) and row["RSI_14"]<RSI_OVERSOLD and score>=0:
                signal = "Buy"
            if not pd.isna(row.get("MACD")) and not pd.isna(row.get("MACD_Signal")) and row["MACD"]<row["MACD_Signal"] and prev_signal=="Buy":
                signal="Sell"

        if prev_signal=="Buy":
            high_since_buy = price if high_since_buy is None else max(high_since_buy, price)
            stop_price = high_since_buy*(1-TRAILING_STOP_PCT)
            if price<=stop_price:
                signal="Sell"

        if signal=="Buy":
            high_since_buy=price

        if signal in ("Buy","Sell"):
            rows.append({
                "Date": date,
                "ticker": ticker,
                "Close": price,
                "tech_subscore": t_score,
                "fund_subscore": fscore,
                "analyst_subscore": ascore,
                "score": score,
                "signal": signal,
                "objective_1W": expected_price(row,"1W"),
                "objective_1M": expected_price(row,"1M"),
                "objective_3M": expected_price(row,"3M"),
                "objective_1Y": expected_price(row,"1Y"),
                "trailing_stop": high_since_buy*(1-TRAILING_STOP_PCT) if high_since_buy else np.nan,
                "reason": f"{'RSI faible, actif survendu' if row.get('RSI_14',100)<RSI_OVERSOLD else 'Momentum et fondamentaux solides'}"
            })
            prev_signal=signal

# -------------------------
# Build df and rank
# -------------------------
df_signals = pd.DataFrame(rows)
if df_signals.empty:
    logger.warning("Aucun signal généré.")
else:
    df_signals["Date"] = pd.to_datetime(df_signals["Date"])
    df_signals=df_signals.sort_values(["Date","score"],ascending=[True,False]).reset_index(drop=True)
    df_signals["rank"] = df_signals.groupby("Date")["score"].rank(method="dense",ascending=False).astype(int)

    # save
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df_signals.to_parquet(OUT_PATH, index=False)
    logger.info(f"Signals saved to {OUT_PATH} -- {len(df_signals)} rows")
    logger.info("Sample signals:")
    logger.info(df_signals.head(10).to_string(index=False))
