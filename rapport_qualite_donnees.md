# Rapport de qualité des données — ÉCLAT Beauté & LUMEN Maison

Périmètre : Phase 1 (cf. L1). Données auditées en staging (avant transformation), résultats après application des règles de traitement décrites ci-dessous.

## 1. Synthèse

| Indicateur                          | ÉCLAT Beauté          | LUMEN Maison           |
|--------------------------------------|------------------------|--------------------------|
| Lignes brutes (staging)               | 1 507                  | 1 010                    |
| Doublons stricts détectés             | 8 (0,53 %)             | 10 (0,99 %)               |
| Lignes finales (après dédoublonnage)  | 1 499                  | 1 000                     |
| Valeurs identifiant client manquantes | 50 (3,32 %)            | 47 (4,65 %)                |
| Lignes de type retour (quantité < 0)  | 18 (1,2 %)             | 0                          |
| Incohérence quantité × prix ≠ total   | 0                       | 0                          |
| Taux de rejet final                   | 0,53 %                 | 0,99 %                     |

Aucune ligne n'a été **rejetée** au sens strict (exclue du pipeline) : seules les 18 lignes de doublons stricts (8 + 10) ont été supprimées avant chargement. Toutes les autres anomalies ont été **traitées** (normalisées) plutôt qu'exclues, conformément à une logique de préservation maximale de l'information en zone de staging (ADR-002).

## 2. Anomalie majeure — `order_id` ÉCLAT non unique

**Constat :** sur les 1 507 lignes ÉCLAT, **1 119 lignes (74 %)** partagent un `order_id` avec au moins une autre ligne portant une **date de commande et/ou un produit différents** — ce n'est donc pas un cas normal de panier multi-articles (qui partagerait la même date). L'`order_id` source semble réutilisé/recyclé côté Shopify exporté, et ne peut **pas** servir de clé primaire fiable.

**Stratégie de traitement :** `order_id` est conservé en tant que `order_id_source` à titre de traçabilité uniquement. Une clé technique de substitution (`order_line_key`, ex. `ECL-00000`) garantit l'unicité de chaque ligne dans `fact_commandes`. Ce choix est documenté pour que l'équipe métier ne s'appuie jamais sur `order_id` pour des jointures ou des comptages de commandes uniques.

**Limite assumée :** sans clé de commande fiable côté source, il est actuellement impossible de **regrouper plusieurs lignes en une seule commande logique** (panier). Le modèle traite chaque ligne comme une transaction atomique. Cette limite est documentée dans le fichier `limites_connues.md` — à lever en Phase 2 en concertation avec ÉCLAT sur la fiabilité de leur export.

## 3. Doublons stricts

8 lignes ÉCLAT et 10 lignes LUMEN sont des **doublons exacts** (toutes colonnes identiques, y compris date et montant) — probablement des doubles extractions lors du export source. Stratégie : suppression systématique via `drop_duplicates()` avant chargement, sur les colonnes métier (hors métadonnées de lineage technique, pour ne pas fausser la déduplication par un horodatage d'ingestion différent).

## 4. Valeurs manquantes

- **ÉCLAT** : 50 emails clients manquants (3,32 %). Stratégie : remplacement par une valeur sentinelle explicite `client_inconnu@eclat.fr`, ce qui crée une entrée `dim_client` dédiée "client inconnu" plutôt que de fausser les comptages par un `NULL` silencieux.
- **LUMEN** : 47 identifiants clients manquants (4,65 %). Même stratégie : sentinelle `client_inconnu_lumen`.

Ce choix est assumé pour la Phase 1 ; en Phase 2, ces sentinelles doivent être surveillées dans le rapport de gouvernance (cf. L4) — un taux de clients inconnus croissant signalerait une dégradation de la qualité de capture côté source, pas un problème pipeline.

## 5. Lignes de retour (ÉCLAT uniquement)

18 lignes (1,2 %) présentent une quantité négative avec un montant total négatif cohérent (`quantité × prix unitaire = montant total` vérifié sur 100 % des lignes, y compris négatives). Il s'agit de **retours/remboursements légitimes**, pas d'erreurs de saisie. Stratégie : conservées et explicitement typées (`type_ligne = RETOUR`) plutôt que supprimées, pour ne pas fausser le chiffre d'affaires net consolidé attendu par Olivier Mercier (CFO).

## 6. Formats de date

- **ÉCLAT** : déjà en ISO 8601 (YYYY-MM-DD) — aucune conversion nécessaire, 0 anomalie de parsing sur 1 507 lignes.
- **LUMEN** : format source DD/MM/YYYY, converti en ISO 8601 sans cas limite détecté (0 erreur de parsing sur 1 010 lignes) — le risque "cas limites de dates" identifié dans le registre des risques (L2) ne s'est pas matérialisé sur ce jeu de données, à surveiller si le volume augmente en Phase 2.

## 7. Cohérence arithmétique

100 % des lignes (ÉCLAT et LUMEN confondues) respectent `montant_total = quantité × prix_unitaire` à 0,01 € près. Aucune incohérence détectée — pas de stratégie de correction nécessaire sur ce point pour la Phase 1.

## 7bis. Cohérence temporelle (date de livraison vs date de commande)

**Non applicable sur ce périmètre.** Ni ÉCLAT (Shopify) ni LUMEN (PrestaShop) n'exposent de colonne de date de livraison dans cet export — seule la date de commande (`created_at` / `date_commande`) est disponible. Le contrôle "date de livraison antérieure à la date de commande" cité en exemple dans la consigne n'a donc pas pu être réalisé faute de donnée source. C'est un manque identifié côté source à signaler : si un futur export inclut une date de livraison, ce contrôle devra être ajouté au pipeline de transformation (`livraison_iso >= date_iso`, sinon ligne flaguée en anomalie). Ajouté également à `limites_connues.md`.

## 8. Catégories produit

5 catégories ÉCLAT (anglais) et 6 catégories LUMEN (français) mappées à 100 % vers `ref_categories.csv` — aucune valeur de catégorie source non reconnue. La table de référence est conçue pour être étendue sans changement de structure lors de l'ajout de FORME / TENUE / VOLT.
