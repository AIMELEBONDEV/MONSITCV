import yfinance as yf
import pandas as pd
from pathlib import Path
from datetime import date
import yaml
import logging
import time

# Logging
log_path = Path("data/logs/fetch_daily.log")
log_path.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    filename=log_path,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

def load_tickers(yaml_file="config/tickers.yaml"):
    yaml_path = Path(yaml_file)
    if not yaml_path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {yaml_path.resolve()}")
    with open(yaml_path, "r") as f:
        config = yaml.safe_load(f)
    return config["tickers"]

def get_start_date(years_back=10):
    today = date.today()
    start_year = today.year - years_back
    return date(start_year, today.month, today.day).isoformat()

def fetch_ticker_data(ticker_info, years_back=10, max_retries=3, sleep_retry=5):
    ticker = ticker_info["symbol"]
    start = get_start_date(years_back)
    end = date.today().isoformat()
    
    for attempt in range(1, max_retries + 1):
        try:
            df = yf.download(ticker, start=start, end=end, progress=False, timeout=30)
            if df.empty:
                raise ValueError("DataFrame vide renvoyé par yfinance")

            df.reset_index(inplace=True)

            # Nettoyage colonnes
            df.columns = [col if isinstance(col, str) else col[0] for col in df.columns]

            # Ajout métadonnées
            df["ticker"] = ticker
            df["company_name"] = ticker_info.get("name")
            df["sector"] = ticker_info.get("sector")
            df["industry"] = ticker_info.get("industry")

            df = df[["Date", "Open", "High", "Low", "Close", "Volume", 
                     "ticker", "company_name", "sector", "industry"]]

            logging.info(f"{ticker} récupéré ({len(df)} lignes)")
            return df

        except Exception as e:
            logging.warning(f"Tentative {attempt}/{max_retries} échouée pour {ticker}: {e}")
            time.sleep(sleep_retry)

    logging.error(f"Échec définitif : {ticker} après {max_retries} tentatives")
    return pd.DataFrame()

def main(years_back=10, sleep_sec=2):
    tickers = load_tickers()
    all_dfs = []

    for t_info in tickers:
        ticker = t_info["symbol"]
        df_ticker = fetch_ticker_data(t_info, years_back=years_back)

        if not df_ticker.empty:
            all_dfs.append(df_ticker)
            print(f"✅ {ticker} récupéré ({len(df_ticker)} lignes)")
        else:
            print(f"❌ {ticker} n’a pas été téléchargé (après retries).")

        # Pause pour éviter le blocage Yahoo Finance
        time.sleep(sleep_sec)

    # Empilement dans un seul DataFrame
    if all_dfs:
        df_all = pd.concat(all_dfs, ignore_index=True)

        out_dir = Path("data/parquet")
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "daily_data.parquet"

        df_all.to_parquet(out_path, index=False)
        print(f"\n💾 Données concaténées sauvegardées → {out_path} ({len(df_all)} lignes)")
    else:
        print("⚠️ Aucun DataFrame valide n’a été récupéré.")

if __name__ == "__main__":
    main(years_back=10, sleep_sec=2)
