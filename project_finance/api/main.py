from fastapi import FastAPI
import subprocess
from pathlib import Path
import pandas as pd
import yaml
from datetime import datetime
from typing import List
import logging

app = FastAPI(title="Project Finance API", version="0.3.0")

# -----------------------------
# Config et paths
# -----------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "parquet"
LOG_DIR = BASE_DIR / "data" / "log"
SCRIPTS_DIR = BASE_DIR / "scripts"
CONFIG_PATH = BASE_DIR / "config" / "tickers.yaml"

LOG_DIR.mkdir(parents=True, exist_ok=True)
log_file = LOG_DIR / f"api_run_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    filename=log_file,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# Charger la config
with open(CONFIG_PATH, "r") as f:
    tickers_config = yaml.safe_load(f)

WATCHLIST = tickers_config.get("watchlist", [])
EXCLUDE_TICKERS = set(tickers_config.get("exclude", []))

# -----------------------------
# Endpoints Scripts
# -----------------------------
@app.get("/run_script/{script_name}")
def run_script(script_name: str):
    """Lance un script Python depuis le dossier scripts"""
    script_path = SCRIPTS_DIR / f"{script_name}.py"
    if not script_path.exists():
        return {"status": "error", "message": f"Script {script_name} introuvable"}
    try:
        subprocess.run(["python", str(script_path)], check=True)
        logging.info(f"{script_name} exécuté avec succès")
        return {"status": "success", "message": f"Script {script_name} exécuté"}
    except subprocess.CalledProcessError as e:
        logging.error(f"Erreur sur {script_name}: {e}")
        return {"status": "error", "message": str(e)}

@app.get("/run_all_scripts")
def run_all_scripts():
    """Lance tous les scripts du dossier scripts et met à jour les parquets"""
    scripts = sorted(SCRIPTS_DIR.glob("*.py"))  # tri pour ordre logique
    results = {}
    for script in scripts:
        try:
            subprocess.run(["python", str(script)], check=True)
            logging.info(f"{script.name} exécuté avec succès")
            results[script.name] = "success"
        except subprocess.CalledProcessError as e:
            logging.error(f"Erreur sur {script.name}: {e}")
            results[script.name] = f"error: {e}"
    return results

# -----------------------------
# Endpoints Parquets
# -----------------------------
@app.get("/list_parquets")
def list_parquets():
    """Liste tous les fichiers Parquet dans data/parquet"""
    files = [f.name for f in DATA_DIR.glob("*.parquet")]
    return {"parquets": files}

@app.get("/get_parquet/{file_name}")
def get_parquet(file_name: str, rows: int = 10):
    """Renvoie les premières lignes d'un fichier Parquet"""
    file_path = DATA_DIR / file_name
    if not file_path.exists():
        return {"status": "error", "message": "Fichier introuvable"}
    df = pd.read_parquet(file_path)

    # Optionnel : filtrer par WATCHLIST si colonne ticker
    if "ticker" in df.columns and WATCHLIST:
        df = df[df["ticker"].isin(WATCHLIST)]

    return df.head(rows).to_dict(orient="records")

# -----------------------------
# Endpoint automatique : update Parquets
# -----------------------------
@app.get("/update_parquets")
def update_parquets():
    """
    Lance tous les scripts pour générer/mettre à jour les fichiers Parquet.
    Equivalent à update_parquets.py, mais via API.
    """
    logging.info("Début de la mise à jour des parquets via FastAPI")
    results = run_all_scripts()
    parquet_files = [f.name for f in DATA_DIR.glob("*.parquet")]
    logging.info("Fin de la mise à jour des parquets")
    return {
        "status": "success",
        "scripts_run": results,
        "parquets_updated": parquet_files
    }
