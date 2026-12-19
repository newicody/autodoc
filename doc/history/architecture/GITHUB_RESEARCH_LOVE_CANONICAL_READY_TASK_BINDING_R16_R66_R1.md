# Raccord d'une tâche déjà décidée — r16-r66-r1

## Décision

Le cycle borné du Scheduler canonique choisit une tâche `ready`. Le service de
lancement existant résout ensuite son `SchedulerHandlerBinding` dans le catalogue
des dix handlers. r16-r66 ne duplique aucune de ces responsabilités.

La nouvelle frontière relit seulement :

1. la commande typée par `task.command_ref` dans le store PostgreSQL existant ;
2. le candidat et le plan d'admission déjà décidés et durables ;
3. les ports d'exécution déjà injectés par la composition installée.

Elle remet ensuite au runner r16-r65 le catalogue et la fabrique du bootstrap
complet **par identité**, sans examiner `capability_ref` et sans résoudre un
handler.

## Chaîne d'autorité

```text
SchedulerCanonicalBoundedCycle
  -> task_ref ready déjà choisi
  -> réhydratation commande + admission durable
  -> SchedulerTaskLaunchPreparationService
  -> SchedulerHandlerCatalog déjà assemblé
  -> SchedulerHandlerBinding
  -> ExplicitSchedulerHandlerFactory déjà assemblée
  -> handler
```

## Interdictions

Cette frontière ne crée ni Scheduler, ni Dispatcher, ni EventBus, ni catalogue,
ni fabrique de handlers, ni routeur de capacités. Elle ne planifie pas, ne
réserve pas et ne modifie pas le graphe.

## Étape suivante

r16-r67 fournira les lectures PostgreSQL concrètes de l'admission et les ports
d'exécution génériques, puis raccordera cette frontière à la composition OpenRC.
Les quatre fournisseurs métier restent attachés aux builders explicites des dix
handlers ; ils ne sont jamais sélectionnés par un routeur central.

## Correction r1

Le sink d'information reste un protocole passif inchangé. Les frontières r65 et
r66 vérifient structurellement la présence de `publish` au lieu de modifier le
contrat canonique uniquement pour permettre un `isinstance`.


## Correction d'audit r16-r67 — 19 décembre 2026

La mention « candidat et plan d'admission déjà décidés et durables » ci-dessus
ne décrit pas le code SQL actuel et est supersédée par l'audit
[GITHUB_RESEARCH_LOVE_ADMISSION_REHYDRATION_AUDIT_R16_R67.md](GITHUB_RESEARCH_LOVE_ADMISSION_REHYDRATION_AUDIT_R16_R67.md).

Le snapshot SQL `SchedulerTaskAdmissionSqlSnapshot` fournit le budget de
commande et l'inventaire des ressources ; il ne contient ni candidat ni plan.
La table SQL de lancement conserve le digest du plan et les effets atomiques
(réservation, consommation de budget, tentative et transition) au moment du
commit. Il n'existe pas de plan complet à relire avant cette transaction.
L'état `READY` prouve la satisfaction des dépendances/barrières, pas l'admission.

Le cycle durable courant choisit la première tâche prête puis appelle le runner ;
il n'appelle pas `SchedulerTaskAdmissionPlanner`. Les valeurs nécessaires
aux candidats (timeout, retry par handler, besoins des profils et charges de
budget) ne sont pas toutes résolues par les cinq INI. Le lecteur concret et la
fabrique `execution_components` restent donc à construire après raccordement
de ces contrats, sans déclarer une admission préexistante.

La frontière accepte maintenant un lecteur synchrone ou asynchrone afin de
pouvoir réutiliser l'opération cellulaire PostgreSQL sans la rendre bloquante.
Cette compatibilité d'interface ne constitue pas encore le lecteur concret.
