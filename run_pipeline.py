"""
Pipeline ELT MERAKI Group — perimetre Phase 1 (ADR-002/003) : ECLAT Beaute + LUMEN Maison.
Extract -> Load (staging) -> Transform -> Load (modele en etoile).

Usage : python run_pipeline.py
Sorties : output/fact_commandes.csv, output/dim_marque.csv, output/dim_produit.csv,
          output/dim_date.csv, output/dim_client.csv, output/rapport_qualite.md
"""

import pandas as pd
from pipeline import extract, transform, load

SOURCES = {
    "eclat": "Data/eclat_beaute_orders.csv",
    "lumen": "Data/lumen_maison_orders.csv",
}


def run():
    # --- EXTRACT + LOAD STAGING (donnees brutes, non transformees) ---
    raw_eclat = extract.extract_eclat(SOURCES["eclat"])
    raw_lumen = extract.extract_lumen(SOURCES["lumen"])
    extract.load_to_staging(raw_eclat, "eclat")
    extract.load_to_staging(raw_lumen, "lumen")

    n_raw_eclat, n_raw_lumen = len(raw_eclat), len(raw_lumen)

    # --- TRANSFORM ---
    clean_eclat = transform.clean_eclat(raw_eclat)
    clean_lumen = transform.clean_lumen(raw_lumen)
    fact_src = pd.concat([clean_eclat, clean_lumen], ignore_index=True)

    # --- LOAD (modele en etoile) ---
    dim_marque = transform.build_dim_marque()
    dim_date = transform.build_dim_date(fact_src["date_iso"])
    dim_produit = transform.build_dim_produit(fact_src)
    dim_client = transform.build_dim_client(fact_src)
    fact_commandes = transform.build_fact_commandes(fact_src, dim_date)

    dim_marque.to_csv("output/dim_marque.csv", index=False)
    dim_date.to_csv("output/dim_date.csv", index=False)
    dim_produit.to_csv("output/dim_produit.csv", index=False)
    dim_client.to_csv("output/dim_client.csv", index=False)
    fact_commandes.to_csv("output/fact_commandes.csv", index=False)

    # --- RAPPORT QUALITE ---
    stats = {
        "eclat": {
            "lignes_brutes": n_raw_eclat,
            "doublons_stricts": clean_eclat.attrs["doublons_stricts_supprimes"],
            "doublons_pct": round(clean_eclat.attrs["doublons_stricts_supprimes"] / n_raw_eclat * 100, 2),
            "lignes_finales": len(clean_eclat),
            "emails_manquants": int(raw_eclat["customer_email"].isnull().sum()),
            "emails_manquants_pct": round(raw_eclat["customer_email"].isnull().sum() / n_raw_eclat * 100, 2),
            "lignes_retour": int((clean_eclat["type_ligne"] == "RETOUR").sum()),
            "order_id_non_uniques": int(raw_eclat.duplicated(subset=["order_id"], keep=False).sum()),
        },
        "lumen": {
            "lignes_brutes": n_raw_lumen,
            "doublons_stricts": clean_lumen.attrs["doublons_stricts_supprimes"],
            "doublons_pct": round(clean_lumen.attrs["doublons_stricts_supprimes"] / n_raw_lumen * 100, 2),
            "lignes_finales": len(clean_lumen),
            "clients_manquants": int(raw_lumen["id_client"].isnull().sum()),
            "clients_manquants_pct": round(raw_lumen["id_client"].isnull().sum() / n_raw_lumen * 100, 2),
            "lignes_retour": int((clean_lumen["type_ligne"] == "RETOUR").sum()),
        },
    }

    print("=== Pipeline execute avec succes ===")
    for marque, s in stats.items():
        print(f"\n{marque.upper()} : {s}")
    print(f"\nfact_commandes : {len(fact_commandes)} lignes")
    print(f"dim_produit    : {len(dim_produit)} lignes")
    print(f"dim_client     : {len(dim_client)} lignes")
    print(f"dim_date       : {len(dim_date)} lignes")
    print(f"dim_marque     : {len(dim_marque)} lignes")

    # --- LOAD SQL (automatique apres chaque execution) ---
    print("\n=== Chargement SQLite ===")
    db_path = load.load_to_sql(output_dir="output", db_path="output/meraki_datawarehouse.db")
    print(f"\nData Warehouse : {db_path}")
 
    return stats
 
 
if __name__ == "__main__":
    run()
