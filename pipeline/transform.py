"""
TRANSFORM — Etape 3 de l'approche ELT .
Applique dans le Data Warehouse, sur les donnees de staging.
Normalise les formats divergents (dates -> ISO 8601 cf. exemple ADR fourni,
categories -> ref_categories.csv, valeurs manquantes) et construit les
tables du schema en etoile  : fact_commandes + dimensions.
"""

import pandas as pd

CATEGORIES_REF = pd.read_csv("pipeline/ref_categories.csv")


# ---------------------------------------------------------------------
# Normalisation par marque (regles specifiques a chaque source)
# ---------------------------------------------------------------------

def clean_eclat(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # Regle qualite 1 : suppression des doublons stricts (lignes identiques)
    n_avant = len(df)
    df = df.drop_duplicates(
        subset=[c for c in df.columns if not c.startswith("_")]
    )
    n_doublons = n_avant - len(df)

    # Regle qualite 2 : order_id n'est pas une cle unique fiable (meme
    # order_id reutilise sur des dates/produits differents) -> on ne
    # l'utilise jamais comme cle primaire, seulement comme reference
    # source pour tracabilite. Cle technique = index de ligne.
    df = df.reset_index(drop=True)
    df["order_line_key"] = "ECL-" + df.index.astype(str).str.zfill(5)
    df["order_id_source"] = df["order_id"].astype(str)

    # Regle qualite 3 : email client manquant -> valeur sentinelle explicite
    df["customer_email"] = df["customer_email"].fillna("client_inconnu@eclat.fr")

    # Regle qualite 4 : dates deja en ISO 8601 (YYYY-MM-DD)
    df["date_iso"] = pd.to_datetime(df["created_at"], format="%Y-%m-%d").dt.date.astype(str)

    # Regle qualite 5 : quantite negative = ligne de retour/remboursement
    # (verifie : total_price_eur = quantity * unit_price_eur reste coherent
    # meme en negatif -> ce ne sont pas des erreurs de saisie, on les
    # conserve et on les type explicitement)
    df["type_ligne"] = df["quantity"].apply(lambda q: "RETOUR" if q < 0 else "VENTE")

    # Mapping categories vers la table de reference inter-marques
    ref = CATEGORIES_REF[CATEGORIES_REF["marque"] == "ECLAT"]
    df = df.merge(
        ref[["categorie_source", "code_categorie"]],
        left_on="product_category", right_on="categorie_source", how="left"
    )

    out = pd.DataFrame({
        "order_line_key": df["order_line_key"],
        "order_id_source": df["order_id_source"],
        "marque": "ECLAT",
        "date_iso": df["date_iso"],
        "client_source_id": df["customer_email"],
        "produit_source_id": df["sku"],
        "nom_produit": df["product_name"],
        "code_categorie": df["code_categorie"],
        "quantite": df["quantity"],
        "prix_unitaire_eur": df["unit_price_eur"],
        "montant_total_eur": df["total_price_eur"],
        "type_ligne": df["type_ligne"],
        "source_system": df["_source_system"],
        "ingested_at": df["_ingested_at"],
    })
    out.attrs["doublons_stricts_supprimes"] = n_doublons
    return out


def clean_lumen(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    n_avant = len(df)
    df = df.drop_duplicates(
        subset=[c for c in df.columns if not c.startswith("_")]
    )
    doublons = n_avant - len(df)

    df = df.reset_index(drop=True)
    df["order_line_key"] = "LUM-" + df.index.astype(str).str.zfill(5)
    df["order_id_source"] = df["id_commande"].astype(str)

    # Regle qualite (ADR-001, exemple fourni) : DD/MM/YYYY -> ISO 8601
    df["date_iso"] = pd.to_datetime(
        df["date_commande"], format="%d/%m/%Y"
    ).dt.date.astype(str)

    # id_client manquant -> sentinelle explicite
    df["id_client"] = df["id_client"].fillna(-1).astype(int).astype(str)
    df["id_client"] = df["id_client"].replace("-1", "client_inconnu_lumen")

    df["type_ligne"] = df["quantite"].apply(lambda q: "RETOUR" if q < 0 else "VENTE")

    ref = CATEGORIES_REF[CATEGORIES_REF["marque"] == "LUMEN"]
    df = df.merge(
        ref[["categorie_source", "code_categorie"]],
        left_on="categorie", right_on="categorie_source", how="left"
    )

    out = pd.DataFrame({
        "order_line_key": df["order_line_key"],
        "order_id_source": df["order_id_source"],
        "marque": "LUMEN",
        "date_iso": df["date_iso"],
        "client_source_id": df["id_client"],
        "produit_source_id": df["reference_produit"],
        "nom_produit": df["nom_produit"],
        "code_categorie": df["code_categorie"],
        "quantite": df["quantite"],
        "prix_unitaire_eur": df["prix_unitaire_ttc"],
        "montant_total_eur": df["total_ttc"],
        "type_ligne": df["type_ligne"],
        "source_system": df["_source_system"],
        "ingested_at": df["_ingested_at"],
    })
    out.attrs["doublons_stricts_supprimes"] = doublons
    return out


# ---------------------------------------------------------------------
# Construction du schema en etoile 
# ---------------------------------------------------------------------

def build_dim_marque() -> pd.DataFrame:
    """
    Toutes les marques sont presentes des le depart ;
    les marques non encore integrees portent le statut 'non_integre'.
    """
    
    return pd.DataFrame([
        {"marque_id": "ECLAT", "nom_marque": "ECLAT Beaute", "systeme_source": "Shopify", "statut": "integre"},
        {"marque_id": "LUMEN", "nom_marque": "LUMEN Maison", "systeme_source": "PrestaShop", "statut": "integre"},
        {"marque_id": "FORME", "nom_marque": "FORME Sport", "systeme_source": "Magento", "statut": "non_integre"},
        {"marque_id": "TENUE", "nom_marque": "TENUE Mode", "systeme_source": "SAP ERP", "statut": "non_integre"},
        {"marque_id": "VOLT", "nom_marque": "VOLT Electronique", "systeme_source": "API interne", "statut": "non_integre"},
    ])


def build_dim_date(dates: pd.Series) -> pd.DataFrame:
    d = pd.to_datetime(dates.unique())
    dim = pd.DataFrame({"date_iso": d.astype(str)})
    dim["date_id"] = pd.to_datetime(dim["date_iso"]).dt.strftime("%Y%m%d").astype(int)
    dim["annee"] = pd.to_datetime(dim["date_iso"]).dt.year
    dim["trimestre"] = pd.to_datetime(dim["date_iso"]).dt.quarter
    dim["mois"] = pd.to_datetime(dim["date_iso"]).dt.month
    dim["jour"] = pd.to_datetime(dim["date_iso"]).dt.day
    dim["jour_semaine"] = pd.to_datetime(dim["date_iso"]).dt.day_name()
    return dim.sort_values("date_id").reset_index(drop=True)[
        ["date_id", "date_iso", "annee", "trimestre", "mois", "jour", "jour_semaine"]
    ]


def build_dim_produit(fact_src: pd.DataFrame) -> pd.DataFrame:
    prod = fact_src[["marque", "produit_source_id", "nom_produit", "code_categorie"]].drop_duplicates()
    prod["produit_id"] = prod["marque"] + "-" + prod["produit_source_id"]
    return prod[["produit_id", "marque", "produit_source_id", "nom_produit", "code_categorie"]].rename(
        columns={"marque": "marque_id"}
    ).reset_index(drop=True)


def build_dim_client(fact_src: pd.DataFrame) -> pd.DataFrame:
    cli = fact_src[["marque", "client_source_id"]].drop_duplicates()
    cli["client_id"] = cli["marque"] + "-" + cli["client_source_id"].astype(str)
    cli["statut"] = cli["client_source_id"].apply(
        lambda x: "inconnu" if "inconnu" in str(x) else "connu"
    )
    return cli[["client_id", "marque", "client_source_id", "statut"]].rename(
        columns={"marque": "marque_id"}
    ).reset_index(drop=True)


def build_fact_commandes(fact_src: pd.DataFrame, dim_date: pd.DataFrame) -> pd.DataFrame:
    df = fact_src.copy()
    df["produit_id"] = df["marque"] + "-" + df["produit_source_id"]
    df["client_id"] = df["marque"] + "-" + df["client_source_id"].astype(str)
    df = df.merge(dim_date[["date_id", "date_iso"]], on="date_iso", how="left")
    return df[[
        "order_line_key", "order_id_source", "marque", "date_id", "produit_id",
        "client_id", "quantite", "prix_unitaire_eur", "montant_total_eur",
        "type_ligne", "source_system", "ingested_at",
    ]].rename(columns={"marque": "marque_id"})
