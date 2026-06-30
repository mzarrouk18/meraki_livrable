# Limites connues du pipeline — Phase 1 (ÉCLAT + LUMEN)

Document d'honnêteté technique (cf. consigne L3.4). Ce qui n'est pas géré aujourd'hui, et ce qui devra être renforcé avant une mise en production.

## 1. Granularité commande non disponible côté ÉCLAT
`order_id` ÉCLAT n'étant pas une clé fiable (cf. rapport qualité §2), le pipeline traite chaque **ligne** comme une transaction atomique. Il est aujourd'hui impossible de répondre à "combien de commandes distinctes" pour ÉCLAT — seulement à "combien de lignes / quel chiffre d'affaires". À lever avec l'équipe ÉCLAT pour comprendre l'origine de la réutilisation d'`order_id` côté export Shopify.

## 2. Devise non vérifiée dynamiquement
Le pipeline suppose que toutes les données sont en EUR (vérifié pour ÉCLAT via la colonne `currency` à 100 % EUR ; supposé pour LUMEN qui n'a pas de colonne devise). Aucune conversion de devise n'est implémentée — non bloquant pour ces deux marques mais **devra être traité explicitement pour VOLT Électronique** (Phase 3), dont le brief mentionne une devise potentiellement différente.

## 3. Pas de gestion d'historisation (SCD)
`dim_produit` et `dim_client` sont reconstruites entièrement à chaque exécution du pipeline (pas de Slowly Changing Dimension). Un changement de nom de produit ou de catégorie entre deux exécutions écrasera l'historique. Acceptable pour un MVP sur 5 jours ; à concevoir avant mise en production (cf. ADR-003, table dim_produit appelée à évoluer).

## 4. Volumétrie non testée à l'échelle
Le pipeline traite ~2 500 lignes en quelques secondes en mémoire (pandas). Le registre des risques (L2) anticipe un risque de volumétrie réelle > 500k lignes ; ce cas n'a pas été testé. Au-delà de quelques centaines de milliers de lignes, une migration vers un traitement par batch ou un moteur SQL (DuckDB) serait nécessaire.

## 5. Pas de tests automatisés
Le pipeline a été validé manuellement (vérifications ponctuelles : nulls, doublons, cohérence arithmétique). Aucun test unitaire ou de non-régression n'est en place — mentionné comme jalon en Phase 2 dans la feuille de route L1 ("tests de non-régression").

## 6. Staging non sécurisé
La zone de staging contient les données brutes non normalisées (y compris emails clients en clair). Conformément à l'ADR-002, l'accès devrait être restreint aux data engineers — cette restriction n'est pas techniquement implémentée à ce stade (pas de gestion des droits sur le système de fichiers local), seulement documentée comme règle de gouvernance à appliquer en Phase 1 réelle (cf. L4).

## 7. Catégorisation produit non vérifiée sémantiquement
Le mapping vers `ref_categories.csv` est un mapping 1-pour-1 simple (renommage/code). Aucune harmonisation sémantique inter-marques n'a été tentée (ex. regrouper "Soin du visage" et une future catégorie FORME équivalente sous un référentiel produit groupe unique) — hors périmètre Phase 1, à anticiper en Phase 2/3.

## 8. Pas de contrôle de cohérence date commande / date livraison
Aucune des deux sources ne fournit de date de livraison — seulement une date de commande. Le contrôle de cohérence temporelle classique (livraison antérieure à la commande) ne peut donc pas être implémenté sur ce périmètre. À demander explicitement aux équipes ÉCLAT/LUMEN si cette donnée existe côté système source mais n'a pas été incluse dans l'export, avant la Phase 2.

