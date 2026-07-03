"""
LOAD — Etape finale de l'approche ELT (cf. ADR-002).
Charge automatiquement les CSV outputs dans une base SQLite
avec le schema en etoile defini en ADR-003.

Reproductible : a chaque execution du pipeline, la base est
reconstruite proprement (drop + recreate) depuis les CSV de sortie.
Usage standalone : python -m pipeline.load
"""

import sqlite3
import pandas as pd
import os


DDL = {
    "dim_marque": """
        CREATE TABLE IF NOT EXISTS dim_marque (
            marque_id       TEXT PRIMARY KEY,
            nom_marque      TEXT NOT NULL,
            systeme_source  TEXT,
            statut          TEXT CHECK(statut IN ('integre','non_integre'))
        )
    """,
    "dim_date": """
        CREATE TABLE IF NOT EXISTS dim_date (
            date_id         INTEGER PRIMARY KEY,
            date_iso        TEXT NOT NULL,
            annee           INTEGER,
            trimestre       INTEGER,
            mois            INTEGER,
            jour            INTEGER,
            jour_semaine    TEXT
        )
    """,
    "dim_produit": """
        CREATE TABLE IF NOT EXISTS dim_produit (
            produit_id          TEXT PRIMARY KEY,
            marque_id           TEXT REFERENCES dim_marque(marque_id),
            produit_source_id   TEXT,
            nom_produit         TEXT,
            code_categorie      TEXT
        )
    """,
    "dim_client": """
        CREATE TABLE IF NOT EXISTS dim_client (
            client_id           TEXT PRIMARY KEY,
            marque_id           TEXT REFERENCES dim_marque(marque_id),
            client_source_id    TEXT,
            statut              TEXT CHECK(statut IN ('connu','inconnu'))
        )
    """,
    "fact_commandes": """
        CREATE TABLE IF NOT EXISTS fact_commandes (
            order_line_key      TEXT PRIMARY KEY,
            order_id_source     TEXT,
            marque_id           TEXT REFERENCES dim_marque(marque_id),
            date_id             INTEGER REFERENCES dim_date(date_id),
            produit_id          TEXT REFERENCES dim_produit(produit_id),
            client_id           TEXT REFERENCES dim_client(client_id),
            quantite            INTEGER,
            prix_unitaire_eur   REAL,
            montant_total_eur   REAL,
            type_ligne          TEXT CHECK(type_ligne IN ('VENTE','RETOUR')),
            source_system       TEXT,
            ingested_at         TEXT
        )
    """,
}

# Ordre de chargement : dimensions d'abord, fait en dernier (contraintes FK)
LOAD_ORDER = ["dim_marque", "dim_date", "dim_produit", "dim_client", "fact_commandes"]


def load_to_sql(output_dir: str = "output", db_path: str = "output/meraki_datawarehouse.db") -> str:
    """
    Lit tous les CSV de output_dir et les charge dans la base SQLite db_path.
    Reproductible : chaque appel repart d'une base propre (if_exists='replace').
    Retourne le chemin de la base creee.
    """
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")

    for table in LOAD_ORDER:
        csv_path = os.path.join(output_dir, f"{table}.csv")
        if not os.path.exists(csv_path):
            print(f"  [WARN] {csv_path} introuvable, table {table} ignoree")
            continue

        conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.execute(DDL[table])

        df = pd.read_csv(csv_path)
        df.to_sql(table, conn, if_exists="append", index=False)
        print(f"  {table}: {len(df)} lignes chargees")

    conn.commit()

    # Verification rapide : CA par marque
    print("\n  -- Verification CA par marque --")
    cur = conn.execute("""
        SELECT m.nom_marque,
               COUNT(*)                       AS nb_lignes,
               ROUND(SUM(f.montant_total_eur), 2) AS ca_eur
        FROM fact_commandes f
        JOIN dim_marque m ON f.marque_id = m.marque_id
        GROUP BY m.nom_marque
    """)
    for row in cur:
        print(f"  {row[0]}: {row[1]} lignes | CA = {row[2]:,} EUR")

    conn.close()
    return db_path


if __name__ == "__main__":
    print("=== Load standalone ===")
    db = load_to_sql()
    print(f"\nBase creee : {db}")