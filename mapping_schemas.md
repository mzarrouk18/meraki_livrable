# Mapping des schémas — ÉCLAT Beauté & LUMEN Maison vers le modèle cible

Périmètre Phase 1 (cf. L1 — ADR-003 schéma en étoile). Cible : `fact_commandes` + `dim_marque`, `dim_date`, `dim_produit`, `dim_client`.

## ÉCLAT Beauté (Shopify, CSV)

| Colonne source       | Colonne cible (table)                  | Règle de conversion                                                                 |
|-----------------------|------------------------------------------|---------------------------------------------------------------------------------------|
| `order_id`            | `fact_commandes.order_id_source`         | Conservé pour traçabilité uniquement — **pas une clé unique fiable** (cf. rapport qualité), ne sert jamais de clé primaire |
| —                      | `fact_commandes.order_line_key`          | Généré (`ECL-00000`…) — clé technique de ligne, garantit l'unicité |
| `created_at`           | `fact_commandes.date_id` (via `dim_date.date_iso`) | Déjà en ISO 8601 (YYYY-MM-DD) — parsing direct, jointure sur `dim_date` |
| `customer_email`       | `dim_client.client_source_id`            | Valeur manquante → sentinelle `client_inconnu@eclat.fr` ; `client_id` = `ECLAT-<email>` |
| `sku`                  | `dim_produit.produit_source_id`          | `produit_id` = `ECLAT-<sku>` |
| `product_name`         | `dim_produit.nom_produit`                | Copié tel quel |
| `product_category`     | `dim_produit.code_categorie`             | Mappé via `ref_categories.csv` (ex. `Skincare` → `SOIN_VISAGE`) |
| `quantity`             | `fact_commandes.quantite`                | Valeur négative conservée et **typée** `type_ligne = RETOUR` (au lieu de `VENTE`) |
| `unit_price_eur`       | `fact_commandes.prix_unitaire_eur`       | Copié tel quel (déjà en EUR) |
| `total_price_eur`      | `fact_commandes.montant_total_eur`       | Copié tel quel — vérifié cohérent avec quantité × prix unitaire (0 anomalie) |
| `currency`             | —                                         | Non repris (100% EUR sur ce périmètre — colonne redondante) |

## LUMEN Maison (PrestaShop, CSV)

| Colonne source       | Colonne cible (table)                  | Règle de conversion                                                                 |
|-----------------------|------------------------------------------|---------------------------------------------------------------------------------------|
| `id_commande`          | `fact_commandes.order_id_source`         | Conservé pour traçabilité |
| —                      | `fact_commandes.order_line_key`          | Généré (`LUM-00000`…) |
| `date_commande`        | `fact_commandes.date_id` (via `dim_date.date_iso`) | **Format source DD/MM/YYYY → converti en ISO 8601** (règle identique à l'exemple ADR-001 fourni en L1) |
| `id_client`            | `dim_client.client_source_id`            | Valeur manquante → sentinelle `client_inconnu_lumen` ; `client_id` = `LUMEN-<id>` |
| `reference_produit`    | `dim_produit.produit_source_id`          | `produit_id` = `LUMEN-<reference>` |
| `nom_produit`          | `dim_produit.nom_produit`                | Copié tel quel |
| `categorie`             | `dim_produit.code_categorie`             | Mappé via `ref_categories.csv` (ex. `Cuisine` → `CUISINE`) |
| `quantite`             | `fact_commandes.quantite`                | Aucune valeur négative observée sur cette source |
| `prix_unitaire_ttc`    | `fact_commandes.prix_unitaire_eur`       | Copié tel quel (devise unique EUR implicite, pas de colonne devise côté source) |
| `total_ttc`            | `fact_commandes.montant_total_eur`       | Copié tel quel — vérifié cohérent (0 anomalie) |

## Colonnes de lineage ajoutées (toutes sources)

| Colonne                | Origine                                    |
|--------------------------|---------------------------------------------|
| `marque_id`               | Injecté à l'extraction (`ECLAT` / `LUMEN`) |
| `source_system`           | Injecté à l'extraction (`Shopify_CSV` / `PrestaShop_CSV`) |
| `ingested_at`              | Horodatage UTC de l'extraction |

## Table de référence des catégories

Cf. `pipeline/ref_categories.csv` — mapping `marque, categorie_source → categorie_normalisee, code_categorie`. Conçue pour être étendue sans modification de structure lors de l'intégration de FORME / TENUE / VOLT (Phase 2 et 3), conformément à l'ADR-003.
