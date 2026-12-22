# Autorité SQL des commandes de recherche GitHub — 0287 r16-r25

## Décision

Une demande GitHub admissible devient une instance de
`GitHubResearchSchedulerCommand`. Elle n'est jamais stockée comme document JSON
interne et n'est jamais déposée dans une file JSONL canonique.

Le JSON reste limité à la frontière GitHub et aux rapports temporaires de CLI :

```text
GitHub JSON
  -> validation de frontière
  -> classes Python immuables
  -> tables PostgreSQL normalisées
  -> reconstruction des mêmes classes
  -> Scheduler local canonique
```

## Modèle de classes

```text
SchedulerCommand
└── AuthorizedSchedulerCommand
    └── GitHubResearchSchedulerCommand
```

La commande spécialisée compose :

- `SchedulerAuthorization` ;
- `GitHubResearchCorrelation` ;
- `GitHubResearchPayload` ;
- `ResearchExecutionBudget` ;
- `SchedulerRouteRequest`.

L'héritage exprime la spécialisation réelle de la commande. La composition
porte les sous-contrats. Aucune métaclasse n'est nécessaire pour cette unité.

## Modèle relationnel

L'adaptateur `DbApiGitHubResearchSchedulerCommandStore` utilise la connexion
DB-API déjà possédée par `LovePostgreSqlAuthorityBinding` et crée les tables :

- `scheduler_commands` ;
- `scheduler_command_authorizations` ;
- `scheduler_command_github_correlations` ;
- `scheduler_command_research_payloads` ;
- `scheduler_command_context_refs` ;
- `scheduler_command_evidence_refs` ;
- `scheduler_command_execution_budgets` ;
- `scheduler_command_route_requests` ;
- `scheduler_command_states`.

Aucune de ces tables ne contient de colonne JSON. Les références multiples sont
des lignes ordonnées et non des tableaux sérialisés.

L'initialisation DDL de cette autorité est réservée à
`install_love_postgresql_schema()`, l'opération explicite d'installation et
de migration. Elle construit `command_store` puis appelle
`command_store.initialize_schema()`. À l'ouverture du runtime,
`open_love_postgresql_authority()` réutilise la même connexion PostgreSQL,
vérifie le schéma déjà installé et lie le store ; il ne crée pas les tables.
Cette séparation évite qu'un démarrage de service modifie implicitement le
schéma de production.

## Invariants

- `command_ref` et `command_digest` sont immuables et uniques ;
- `policy_decision_id`, `request_id` et `task_id` restent uniques ;
- un seul ordre de recherche est accepté pour un triplet
  `repository / issue_number / run_id` ;
- un rejeu strictement identique retourne `idempotent_replay=true` ;
- une collision provoque un rollback de tout le graphe relationnel ;
- l'état initial est `pending`, version `1` ;
- le Scheduler, le Dispatcher, l'EventBus, le laboratoire et Qdrant ne sont pas
  appelés par l'adaptateur SQL.

## Frontières

```text
r16-r25
  construit la commande typée
  persiste le graphe relationnel
  initialise l'état pending
  s'arrête

r16-r26
  fera réclamer atomiquement une commande pending
  par le Scheduler local canonique déjà actif
```

La file historique `scheduler.route_requests.jsonl` reste uniquement une trace
de compatibilité de r16-r24 et ne participe pas au chemin canonique.

## Claim et reprise du runtime par référence

Le runtime utilise `claim_or_resume_active()` et ne consomme que le
`command_ref` retourné. Quand une commande est déjà active pour le Scheduler,
la lecture ciblée de cette référence suffit. Quand aucune commande n'est
active, le même appel effectue le CTE atomique de claim et lit sa clause
`RETURNING`, sans reconstruire à ce stade le payload relationnel complet ni
son état.

Le chemin runtime passe ainsi à deux SELECT au premier claim (recherche
d'activité puis claim atomique), et un SELECT lors d'une reprise active.
La reconstruction complète de `GitHubResearchSchedulerCommand` reste
disponible dans `claim_next_pending()` et `get_command()` pour les appelants
qui ont réellement besoin de l'objet typé. La reprise reste prioritaire sur
tout nouveau claim et l'UPDATE conditionnel/RETURNING demeure l'unique
transition atomique de `pending` vers `claimed`.

## Réhydratation bornée de la commande typée

Le chemin `claim_or_resume_active()` ne demande pas le payload typé : il
retourne uniquement la référence et n'appelle donc jamais `get_command()`.
La reconstruction reste réservée aux consommateurs qui demandent réellement
l'objet `GitHubResearchSchedulerCommand`.

Cette reconstruction effectue trois SELECT bornés, indépendamment du nombre
de références associées : une lecture de la racine jointe aux cinq relations
obligatoires à cardinalité un, puis une lecture ordonnée des références de
contexte et une lecture ordonnée des preuves. Les jointures externes rendent
détectable toute relation obligatoire manquante ; elles ne transforment pas
une commande relationnellement incomplète en commande inexistante.

Le claim typé `claim_next_pending()` conserve son CTE atomique et sa lecture
d'état distincte. Son coût de reconstruction complet est de cinq SELECT :
un pour le claim, trois pour la commande et un pour l'état. Les tests de
comptage protègent ces deux coûts et le refus d'une relation obligatoire
absente. Les contrats de retour, l'ordre des références, la validation des
valeurs numériques et les transactions restent inchangés.

