# Échéance durable de reprise Scheduler — 0287

## Objectif

Empêcher la remise en file immédiate d'une tâche `RETRY_WAIT` lorsque la
politique du handler impose un backoff. Le délai fait maintenant partie du
modèle typé `SchedulerTask` et du graphe conservé dans PostgreSQL.

Cette tranche ne prétend pas raccorder l'admission complète : elle ferme
uniquement la sémantique du retry déjà exprimée par les handlers et
`SchedulerRetryPolicy`.

## Calcul de l'échéance

Le ticket transactionnel de lancement transporte la politique
`SchedulerRetryPolicy` provenant du candidat d'admission. La référence de
politique doit correspondre exactement à
`HandlerExecutionPolicy.retry_policy_ref` et les paramètres de délai sont
inclus dans le digest du ticket.

Après classification d'un échec, lorsque celui-ci est retryable et que le
budget de tentatives n'est pas épuisé, l'exécuteur calcule :

```text
retry_not_before = failed_at + retry_policy.delay_seconds(attempt.number)
```

La tâche passe à `RETRY_WAIT` et porte cette date. Une issue non retryable ou
un budget épuisé produit un état terminal et ne porte aucune échéance.

## Modèle, digest et transport

`SchedulerTask.retry_not_before` est une chaîne UTC. Le champ n'est présent
dans le digest de tâche que lorsqu'il est non vide : les tâches et graphes
historiques dont les digests ont été calculés avant cette évolution restent
valides. La transition `RETRY_WAIT → READY` efface l'échéance ; toute autre
sortie de `RETRY_WAIT` l'efface aussi.

Le client cellulaire PostgreSQL transporte et réhydrate le champ dans les
mappings typés des tâches. Le résultat de readiness porte également
`retry_backoff_active`, avec une valeur par défaut false pour les anciennes
enveloppes.

## Promotion

`SchedulerTaskGraph.promote_ready(occurred_at=...)` calcule le readiness à
l'instant de promotion. Une tâche `RETRY_WAIT` demeure bloquée tant que
`occurred_at < retry_not_before`. À l'égalité ou après l'échéance, elle peut
être promue normalement si ses dépendances et barrières sont satisfaites.
L'heure de promotion est ainsi le seul instant utilisé pour décider de
l'expiration du backoff.

## PostgreSQL

La table `scheduler_tasks` reçoit
`retry_not_before TEXT NOT NULL DEFAULT ''`. L'initialisation de l'autorité
SQL de lancement ajoute la colonne aux schémas déjà existants sans modifier
les tâches historiques. Les opérations existantes réutilisent cette même
table et la même transaction :

- insertion initiale et mise à jour lors du lancement ;
- persistance de la tâche résultante dans le commit terminal ;
- mise à jour lors de la promotion du graphe ;
- lecture lors du chargement du snapshot durable.

Aucune table, connexion, queue ou autorité supplémentaire n'est créée.
L'ouverture runtime de PostgreSQL vérifie le schéma mais n'exécute pas de
migration. Pour appliquer la colonne sur une installation existante, lancer
explicitement `python tools/install_postgresql_schema_0287.py` après le pull
et avant le redémarrage du service. Cet installateur réutilise la même
initialisation idempotente de l'autorité SQL de lancement.

Les anciens enregistrements `RETRY_WAIT` dont l'historique ne contient aucune
échéance gardent `retry_not_before=''` et conservent leur ancienne
sémantique : aucune durée passée ne peut être reconstruite sans donnée
historique ni politique attestée. Le code n'invente donc pas un backoff
rétroactif.

## Validation attendue

Les tests couvrent le calcul du délai depuis le ticket, la validation d'une
échéance qui ne précède pas l'échec, l'effacement lors de la promotion, le
blocage juste avant l'échéance, la promotion à l'échéance, le round-trip SQL,
le commit d'une issue `RETRY_WAIT` et la migration d'un ancien schéma.

## Limites encore ouvertes

Cette évolution ne raccorde pas encore `SchedulerTaskAdmissionPlanner` au
cycle durable B. Les politiques timeout/resource profile des dix handlers,
les exigences de ressources et les charges de budget doivent toujours être
résolues explicitement. `max_admissions_per_cycle` et le calcul fairness ne
sont pas encore appliqués au chemin de continuation. La fabrique
`execution_components` reste donc volontairement vide.


## Garde contre le contournement direct

Le contrôle n'est pas limité à `SchedulerTaskGraph` :
`SchedulerTask.mark_ready()` refuse aussi la transition si
`occurred_at < retry_not_before`. Un appelant ne peut donc pas contourner le
readiness du graphe en invoquant directement la mutation du modèle.

Un appel à `SchedulerTaskGraph.readiness_plan()` doit fournir
`occurred_at` lorsqu'une tâche `RETRY_WAIT` porte une échéance durable ;
sans horloge, la méthode échoue fermé au lieu de déclarer la tâche prête.
`promote_ready()` fournit toujours cet horodatage.

Le digest de readiness n'ajoute le marqueur `retry_backoff_active` que
lorsqu'il est vrai. Les anciens digests dont toutes les évaluations portaient
ce marqueur à false restent donc compatibles avec les enveloppes antérieures.
