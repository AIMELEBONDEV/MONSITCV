import yfinance as yf
import pandas as pd
from datetime import date
from pathlib import Path
import yaml
import time
import logging

# -----------------------------
# Logging
# -----------------------------
log_path = Path("data/logs/fetch_data.log")
log_path.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=log_path,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# -----------------------------
# Charger les tickers depuis YAML
# -----------------------------
def load_tickers(yaml_file="config/tickers.yaml"):
    with open(yaml_file, "r") as f:
        config = yaml.safe_load(f)
    return [item["symbol"] for item in config["tickers"]]

# -----------------------------
# Sauvegarde parquet robuste
# -----------------------------
def save_parquet(df_new, path, subset_cols):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        df_old = pd.read_parquet(path)
        df_all = pd.concat([df_old, df_new], ignore_index=True)
    else:
        df_all = df_new
    df_all = df_all.drop_duplicates(subset=subset_cols)
    df_all.to_parquet(path, index=False)
    return len(df_new), len(df_all)

# -----------------------------
# Collecte principale
# -----------------------------
def fetch_all_data(ticker):
    tk = yf.Ticker(ticker)
    today = date.today()
    results = {}

    # Indicators
    info = tk.info
    bs = tk.balance_sheet
    data = {
        "ticker": ticker,
        "date_extraction": today,
        "market_cap": info.get("marketCap"),
        "earnings": info.get("netIncomeToCommon"),
        "revenue": info.get("totalRevenue"),
        "employees": info.get("fullTimeEmployees"),
        "pe_ratio": info.get("trailingPE"),
        "dividend_yield_pct": (info.get("dividendYield") or 0) * 100,
        "operating_margin": info.get("operatingMargins"),
        "total_debt": info.get("totalDebt"),
        "price_to_book": info.get("priceToBook"),
        "roe": info.get("returnOnEquity"),
        "roa": info.get("returnOnAssets"),
        "eps": info.get("trailingEps"),
        "gross_margins": info.get("grossMargins"),
        "ebitda_margins": info.get("ebitdaMargins"),
        "recommendation_mean": info.get("recommendationMean")
    }
    if not bs.empty:
        latest_col = bs.columns[0]
        data["total_assets"] = bs.loc["Total Assets", latest_col] if "Total Assets" in bs.index else None
        data["total_liabilities"] = bs.loc["Total Liab", latest_col] if "Total Liab" in bs.index else None
        data["cash_on_hand"] = bs.loc["Cash", latest_col] if "Cash" in bs.index else None
    results["indicators"] = pd.DataFrame([data])

    # Quarterly financials
    try:
        qf = tk.quarterly_financials.T.reset_index().rename(columns={"index": "date"})
        qf.insert(0, "ticker", ticker)
        qf["date_extraction"] = today
        results["quarterly_financials"] = qf
    except Exception:
        results["quarterly_financials"] = pd.DataFrame()

    # Quarterly earnings (via income_stmt)
    try:
        qe = tk.quarterly_income_stmt.T.reset_index().rename(columns={"index": "date"})
        qe.insert(0, "ticker", ticker)
        qe["date_extraction"] = today
        results["quarterly_earnings"] = qe
    except Exception:
        results["quarterly_earnings"] = pd.DataFrame()

    # EPS forecasts
    try:
        ef = tk.earnings_forecasts
        if ef is not None and not ef.empty:
            ef = ef.reset_index().rename(columns={"index": "period"})
            ef.insert(0, "ticker", ticker)
            ef["date_extraction"] = today
            results["eps_forecasts"] = ef
        else:
            results["eps_forecasts"] = pd.DataFrame()
    except Exception:
        results["eps_forecasts"] = pd.DataFrame()

    # Analyst recommendations
    try:
        rec = tk.recommendations
        if rec is not None and not rec.empty:
            rec = rec.reset_index().rename(columns={"index": "date"})
            rec.insert(0, "ticker", ticker)
            rec["date_extraction"] = today
            results["analyst_recommendations"] = rec
        else:
            results["analyst_recommendations"] = pd.DataFrame()
    except Exception:
        results["analyst_recommendations"] = pd.DataFrame()

    return results

# -----------------------------
# Main
# -----------------------------
def main():
    tickers = load_tickers()
    out_dir = Path("data/parquet")

    for t in tickers:
        try:
            data = fetch_all_data(t)
            summary = []

            # Save each dataset
            n, total = save_parquet(data["indicators"], out_dir / "indicators.parquet", ["ticker", "date_extraction"])
            summary.append(f"indicators {n}→{total}")

            n, total = save_parquet(data["quarterly_financials"], out_dir / "quarterly_financials.parquet", ["ticker", "date"])
            summary.append(f"q_fin {n}→{total}")

            n, total = save_parquet(data["quarterly_earnings"], out_dir / "quarterly_earnings.parquet", ["ticker", "date"])
            summary.append(f"q_earn {n}→{total}")

            n, total = save_parquet(data["eps_forecasts"], out_dir / "eps_forecasts.parquet", ["ticker", "period"])
            summary.append(f"eps_fc {n}→{total}")

            n, total = save_parquet(data["analyst_recommendations"], out_dir / "analyst_recommendations.parquet", ["ticker", "date"])
            summary.append(f"reco {n}→{total}")

            logging.info(f"{t} ✅ " + " | ".join(summary))
        except Exception as e:
            logging.error(f"{t} ❌ {e}")

        time.sleep(2)

if __name__ == "__main__":
    main()
