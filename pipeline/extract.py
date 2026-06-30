"""
EXTRACT — Etape 1 de l'approche ELT.
Un module de chargement par marque. Aucune transformation ici :
les donnees sont chargees telles quelles dans la zone de staging,
avec ajout de metadonnees de lineage (source, horodatage d'ingestion).

Conforme ADR-002 : "les donnees brutes restent disponibles pour
audit et debogage" -> staging = copie fidele de la source.
"""

import pandas as pd
from datetime import datetime, timezone


def _stamp_lineage(df: pd.DataFrame, source_system: str, marque: str) -> pd.DataFrame:
    df = df.copy()
    df["_source_system"] = source_system
    df["_marque_source"] = marque
    df["_ingested_at"] = datetime.now(timezone.utc).isoformat()
    return df


def extract_eclat(path: str) -> pd.DataFrame:
    """ECLAT Beaute - Shopify - export CSV."""
    df = pd.read_csv(path)
    return _stamp_lineage(df, source_system="Shopify_CSV", marque="ECLAT")


def extract_lumen(path: str) -> pd.DataFrame:
    """LUMEN Maison - PrestaShop - export CSV."""
    df = pd.read_csv(path)
    return _stamp_lineage(df, source_system="PrestaShop_CSV", marque="LUMEN")


def load_to_staging(df: pd.DataFrame, name: str, staging_dir: str = "staging") -> str:
    """Persiste la zone de staging brute (audit/debogage, acces restreint
    aux data engineers - regle de gouvernance, cf. ADR-002 / L4)."""
    out_path = f"{staging_dir}/{name}_staging.csv"
    df.to_csv(out_path, index=False)
    return out_path
