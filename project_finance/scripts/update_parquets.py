# scripts/update_parquets.py
import subprocess
from pathlib import Path
from datetime import datetime
import logging

BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "data" / "log"
LOG_DIR.mkdir(exist_ok=True)

log_file = LOG_DIR / f"update_parquets_{datetime.now().strftime('%Y%m%d')}.log"

logging.basicConfig(
    filename=log_file,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

SCRIPTS = [
    BASE_DIR / "scripts" / "fetch_daily_data.py",
    BASE_DIR / "scripts" / "fetch_indicators_data.py",
    BASE_DIR / "scripts" / "enrich_daily_with_technicals.py",
    BASE_DIR / "scripts" / "generate_trading_signals.py",
    # Si tu veux exécuter ton notebook -> gérer à part avec papermill
]

for script in SCRIPTS:
    logging.info(f"Lancement du script {script.name} ...")
    try:
        subprocess.run(["python", str(script)], check=True)
        logging.info(f"{script.name} terminé avec succès")
    except subprocess.CalledProcessError as e:
        logging.error(f"Erreur lors de l'exécution de {script.name}: {e}")
