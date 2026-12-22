# 0297 — Typage SQL et propagation explicite du rollback

## Base et portée
- Branche : `docs/unification-027x`
- Base : `0e6d6c89`
- Lot E-7 de l'audit Pyright/Ruff, limité à l'autorité SQL de fin d'exécution d'un handler Scheduler.

## Modifications
- Valide strictement les valeurs entières renvoyées par DB-API, sans conversion permissive ni assertion.
- Conserve les interceptions `Exception` aux frontières DB-API multi-driver avec justifications locales `BLE001`.
- Remplace le rollback silencieux par une erreur explicite qui chaîne un `ExceptionGroup` contenant l'erreur primaire et celle du rollback.
- Ajoute des tests pour les valeurs SQL non entières et l'échec simultané de commit et rollback.
- Met à jour le document directeur de reprise.

## Invariants conservés
Atomicité de la transaction, collisions de reçu, rejeu idempotent, styles DB-API `qmark` et `format`, et Scheduler comme seule autorité d'orchestration.

## Validation
Tests et contrôles statiques non exécutés par l'assistant. Validation locale du mainteneur requise avant clôture du lot.
