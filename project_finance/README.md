# PROJET FINANCE

## Objectif
Ce projet a pour but d’analyser les entreprises selon différents critères financiers (dividendes, market cap, revenus, etc.) grâce aux données extraites depuis companiesmarketcap.com.
L’idée est de :

Collecter automatiquement les données brutes chaque jour.

Stocker l’historique en format Parquet (facile à utiliser ensuite en SQL).

Analyser les tendances (évolution des dividendes, valorisations, comparaisons sectorielles, etc.).

## Structure du projet
project_dividendes/
│── data/                      # Stockage des données
│   ├── parquet/               # Données historiques (format parquet)
│   └── logs/                  # Logs des extractions (suivi des jobs)
│
│── scripts/                   # Scripts Python
│   ├── fetch_data.py          # Fonction générique pour télécharger et stocker un dataset
│   ├── update_all.py          # Script maître qui lance toutes les extractions
│   └── analyze.py             # Analyses exploratoires (KPIs, graphiques, tendances)
│
│── config/
│   └── urls.yaml              # Liste des URLs à extraire (dividendes, market cap, etc.)
│
│── requirements.txt           # Librairies Python nécessaires
│── README.md                  # Documentation du projet


## Description des dossiers
*  data/
parquet/ : contient les fichiers historiques .parquet par critère.
Exemple :
dividend_yield.parquet
market_cap.parquet
Chaque fichier est mis à jour quotidiennement avec la date de saisie pour garder l’historique.

* logs/ : fichiers de logs des extractions.
Utile pour tracer les erreurs ou vérifier si les jobs tournent bien.


* scripts/
fetch_data.py

Contient la fonction principale pour télécharger un CSV depuis une URL et le stocker dans parquet/.

Gère la déduplication (même entreprise + même date ne sont pas dupliquées).

update_all.py

Script maître.

Parcourt le fichier config/urls.yaml.

Télécharge et met à jour tous les fichiers en une seule commande.

analyze.py

Contient les fonctions pour explorer les données.

Exemples :

Suivi de l’évolution des dividendes par entreprise.

Classement des entreprises par rendement / PER.

Analyse sectorielle.


* config/
urls.yaml

Liste les datasets à extraire.


* Fichiers racine
requirements.txt
Contient les dépendances Python minimales :



## Analyses envisagées
Évolution historique des rendements de dividendes.

Classement par capitalisation boursière et suivi des changements.

Comparaison sectorielle (secteurs qui versent le plus de dividendes).

Indicateurs financiers clés : PER, marge nette, ROE.