# scripts/enrich_daily_with_technicals.py

import pandas as pd
import numpy as np
from pathlib import Path
import logging
import time

# -----------------------------
# Logging
# -----------------------------
log_path = Path("data/logs/enrich_daily_with_technicals.log")
log_path.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    filename=log_path,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# -----------------------------
# Config
# -----------------------------
INPUT_PATH = Path("data/parquet/daily.parquet")
OUTPUT_PATH = Path("data/parquet/daily_technical.parquet")
ROLL_WINDOWS = [10, 20, 50, 100]  # fenêtres pour moyennes mobiles

# -----------------------------
# Helpers: Technical indicators
# -----------------------------
def compute_technicals(df):
    df = df.sort_values("Date").copy()
    
    # Daily returns
    df["ret"] = df["Close"].pct_change()
    
    # Log returns
    df["log_ret"] = np.log1p(df["ret"])
    
    # Moving averages
    for w in ROLL_WINDOWS:
        df[f"SMA_{w}"] = df["Close"].rolling(w).mean()
        df[f"EMA_{w}"] = df["Close"].ewm(span=w, adjust=False).mean()
    
    # Volatility (rolling std)
    for w in ROLL_WINDOWS:
        df[f"vol_{w}"] = df["ret"].rolling(w).std()
    
    # Bollinger Bands (20-day SMA)
    df["BB_Mid"] = df["Close"].rolling(20).mean()
    df["BB_Upper"] = df["BB_Mid"] + 2 * df["Close"].rolling(20).std()
    df["BB_Lower"] = df["BB_Mid"] - 2 * df["Close"].rolling(20).std()
    
    # RSI 14
    delta = df["Close"].diff()
    up, down = delta.clip(lower=0), -delta.clip(upper=0)
    roll_up = up.rolling(14).mean()
    roll_down = down.rolling(14).mean()
    rs = roll_up / roll_down
    df["RSI_14"] = 100 - 100 / (1 + rs)
    
    # MACD
    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["MACD_Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
    
    return df

# -----------------------------
# Script principal
# -----------------------------
def main():
    if not INPUT_PATH.exists():
        logging.error(f"Input file {INPUT_PATH} not found")
        return

    df_daily = pd.read_parquet(INPUT_PATH)
    df_daily["Date"] = pd.to_datetime(df_daily["Date"])
    
    # Compute technicals per ticker
    records = []
    tickers = df_daily["ticker"].unique()
    for t in tickers:
        try:
            df_t = df_daily[df_daily["ticker"] == t].copy()
            df_tech = compute_technicals(df_t)
            records.append(df_tech)
            logging.info(f"Technicals computed for {t}")
        except Exception as e:
            logging.error(f"Error processing {t}: {e}")
        time.sleep(1)  # limiter les calculs simultanés

    df_technical = pd.concat(records, ignore_index=True)
    
    # Save parquet
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df_technical.to_parquet(OUTPUT_PATH, index=False)
    logging.info(f"Technical data saved to {OUTPUT_PATH}")
    print(f"Saved technical indicators: {OUTPUT_PATH}")

if __name__ == "__main__":
    main()
