# Liaison Scheduler B → fondation et ports durables OpenRC — 0287 r16 r60

## Objectif

Relier la fondation PostgreSQL/OpenVINO/Qdrant existante au bundle de
composants r16-r58, sans créer de nouveau noyau. Scheduler B est le Scheduler
canonique unique du processus. Il est construit par
`build_autonomous_scheduler()` dans le lanceur OpenRC Love et injecté dans la
fabrique de composants.

La fabrique durable reçoit la fondation déjà ouverte et construit uniquement
des adaptateurs autour de ses ressources et ports. Elle ne construit ni
Scheduler, Dispatcher, EventBus, queue, Registry ni backend concurrent.

## Composition actuelle après correction du 16 décembre 2026

```text
tools/run_github_research_love_openrc_scheduler_0287.py
  → build_autonomous_scheduler()                         [Scheduler B]
  → build_github_research_love_openrc_service_bundle(
        scheduler=B)
      → build_github_research_love_externally_managed_installed_components(
            scheduler=B)
          → build_love_externally_managed_installed_backend_foundation(
                scheduler=B)
              → ouvre le binding PostgreSQL et les ressources E5/Qdrant
              → enregistre LovePostgreSqlAuthorityComponent
                dans B.registry via ComponentProxy
      → construit le bundle r16-r58 autour de B
  → démarre B par le service OpenRC
```

La fondation exige que Scheduler B soit encore arrêté au moment de la
composition, que son Dispatcher appartienne au même Scheduler et partage le
même EventBus, et que l'autorité PostgreSQL ne soit pas déjà enregistrée.
Elle inscrit ensuite le composant PostgreSQL sur la Registry canonique avant
le démarrage de `Scheduler.run()`. Le binding reste possédé et fermé par le
composant PostgreSQL ; le callback de fermeture du bundle reste idempotent
pour les échecs de composition ou les fermetures anticipées.

## Alignement obligatoire

La liaison vérifie avant de rendre le bundle :

- la même instance Scheduler B et le même `scheduler_ref` ;
- la même révision de base PostgreSQL ;
- la même collection Qdrant ;
- la dimension OpenVINO E5 et Qdrant égale à 384 ;
- les méthodes des quatre fournisseurs de handlers ;
- le store de continuation, le constructeur du step runner et le store
  d'observation relationnel.

Toute divergence ferme les ressources de la fondation et échoue avant le
démarrage du service.

## Autorités et limites restantes

Le Scheduler B canonique reste l'autorité d'orchestration. PostgreSQL reste
l'autorité durable. Qdrant reste projection et rappel. OpenVINO reste le moteur
d'embedding injecté. OpenRC possède seulement le processus et ses fermetures.

La correction du noyau ne termine pas le raccord des backends :

- la continuation, le claim, le lancement et la clôture utilisent encore
  certains ports DB-API synchrones injectés au runtime Love ; ils doivent être
  exposés à travers le composant PostgreSQL et son worker existant, sans
  connexion ni client supplémentaire ;
- le `SchedulerCanonicalBoundedCycle` reste déclenché par
  `GitHubResearchLoveExternallyManagedRuntime.run_tick()`, depuis la boucle
  du service Love ; il n'est pas encore intégré dans `Scheduler.run()` ;
- les adaptateurs E5/Qdrant restent ouverts comme ressources par la fondation ;
  leur enregistrement comme composants cellulaires dans B et leurs échanges
  CELL_MESSAGE/DataHandle/memfd ne sont pas prouvés par cette liaison ;
- la fabrique r16-r63 des providers et de la réhydratation READY reste à
  configurer ; son exemple de configuration est volontairement fail-closed.

Aucune file JSONL et aucun stockage interne JSON ne sont ajoutés. Les mappings
sont seulement des reçus de frontière. Les dix handlers et les quatre
providers restent des étapes métier, pas des composants supplémentaires.

## Frontière suivante

Terminer la fabrique r16-r63 et la réhydratation READY, puis intégrer le cycle
borné au cycle d'événements Scheduler B sans seconde boucle. Raccorder ensuite
les ports PostgreSQL de claim/continuation/lancement/clôture au composant
cellulaire existant, avant de migrer les dispatchs spécialistes et les appels
directs E5/Qdrant. Le service OpenRC reste non activé avant les validations
locales et le smoke test réel.
