# Autodoc / MissiPy — documentation de référence

Cette documentation décrit le fonctionnement réellement présent dans le code et
les raccordements vérifiés. Elle suit le parcours d'une requête GitHub jusqu'à
son traitement et son retour dans Git ; elle ne constitue ni un catalogue de
patches ni un journal de développement.

## Parcours et documents de référence

- [Roadmap du parcours GitHub → Git](ROADMAP.md) — étapes, objectifs et état de réalisation.
- [Plan de câblage runtime de bout en bout](architecture/AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md) — parcours entrée/sortie, dépendances, preuves et phases avant reprise du runtime.
- [Contrat de développement](DEVELOPMENT_CONTRACT.md) — décisions, règles de programmation, progression et état de reprise (document de travail des mainteneurs).
- [Installation générale](INSTALLATION.md) — environnement, privilèges OpenRC, authentification GitHub CLI et configuration du suivi Git Exchange/ProjectV2. Les modèles init.d/conf.d sont dans [contrib/openrc](../contrib/openrc/).
- [Bundle GitHub Projects](../templates/github/projects-repository/README.md) — contenu du bundle et périmètre externe.
- [Installation du bundle Projects](../templates/github/projects-repository/INSTALLATION.md) — deux installateurs séparés, leurs jetons et leurs confirmations.
- [Manuel technique unique](../man/man7/missipy.7) — résumé du code actuellement décrit.

## Architecture impliquée dans le parcours

- [Automate cellulaire](architecture/CELLULAR_AUTOMATON.md)
- [Noyau et Scheduler](architecture/KERNEL_AND_SCHEDULER.md)
- [Communication locale et espaces mémoire](architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md)
- [État des composants](architecture/SERVER_COMPONENT_STATE.md)
- [Cadrage scientifique Copilot–serveur](architecture/COPILOT_SCIENTIFIC_FRAMING.md)
- [Échange des artefacts par Git](architecture/GIT_ARTIFACT_EXCHANGE.md)
- [Recherche et contexte](architecture/RESEARCH_AND_CONTEXT.md)
- [Laboratoires spécialisés et exécution des recherches](architecture/LABORATORIES_AND_RESEARCH_EXECUTION.md)
- [Données, inférence et observation](architecture/DATA_INFERENCE_OBSERVABILITY.md)

La communication reste un flux cellulaire unique. Cell Lens en extrait trois lectures liées : messages EventBus, références de blocs DataHandle/memfd et interactions observées avec l'environnement. Elles ne forment pas trois tunnels indépendants. Les limites de transfert des descripteurs memfd entre processus sont précisées dans [Communication locale et espaces mémoire partagés](architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).

Les références transversales sont [Dépendances](DEPENDENCIES.md) et
[Licences](LICENSES.md). Les graphes Graphviz courants sont dans
[architecture/current](architecture/current/).

## Autorité et statut des informations

Le code de la branche consultée établit ce qui est implémenté. Les tests
établissent ce qui est vérifié dans leur périmètre ; une interface, un contrat,
un script ou un workflow présent ne prouve pas à lui seul un parcours complet
en exploitation.

Le Scheduler reste l'autorité unique d'admission et d'orchestration.
PostgreSQL conserve l'état métier durable ; Qdrant est une projection
reconstructible. EventBus transporte les messages cellulaires ciblés ou diffusés et publie les faits observables sur le même flux ; PassiveSupervisor et les vues VisPy restent des consommateurs passifs.
Les laboratoires et spécialistes n'ont pas d'orchestrateur parallèle.

Les objectifs non raccordés sont décrits comme tels dans la roadmap. Les
anciens audits, rapports de patches, essais et procédures remplacées sont
conservés sous `doc/history/` à titre d'archives ; ils ne sont pas des
instructions d'exploitation actuelles. La page UNIX reste unique :
`man/man7/missipy.7`.

### Lecture des graphes courants

Les graphes Graphviz de `architecture/current/` utilisent une légende de maturité commune : vert = raccordé/opérationnel dans le parcours représenté ; bleu = implémenté mais non raccordé ou activable sous configuration ; gris = module présent mais dormant/non composé ; orange = statut à réexaminer ; rouge = abandon explicitement acté ; violet = cible non implémentée ; turquoise = contrat/interface sans intégration opérationnelle. Un élément n'est jamais coloré « abandonné » sur la seule base de son ancienneté ou de son nom. Les traits pointillés signalent un raccordement optionnel, conditionnel ou projeté ; ils ne signifient pas à eux seuls que le code n'existe pas.\n\nLes diagrammes `.dot` sont des vues statiques. Leur zoom éventuel ne fournit pas de navigation sémantique entre niveaux. La navigation spatiale, le zoom, l'orbit, la sélection d'une cellule/composant et le recentrage animé avec retour à la vue globale sont, eux, implémentés dans `tools/visualize_cell_population_vispy.py` (Cell Lens). Le drill-down cliquable d'un domaine d'architecture vers un sous-graphe dédié reste une évolution à concevoir.\n\nLe flux Git courant est `copilot-initial` → Issue résultat enfant dans ProjectV2 → `copilot-server-plan` → récepteur Scheduler. Aucun `server-response.json` n'est publié dans ce parcours ; le flux `server-response` → `copilot-refined` reste historique. Le récepteur soumet une proposition au Scheduler, mais le handler métier qui la transforme en commande durable de recherche reste à raccorder. Les modules de recherche `ready_run`, tâches, admission, exécution et continuation PostgreSQL sont présents mais leur composition installée doit être vérifiée. Le Scheduler reste l'autorité unique.


### Deux navigations et deux langages visuels

Les diagrammes d'architecture décrivent les composants logiciels, leurs contrats,
leurs dépendances et la maturité de leur raccordement. Leur zoom attendu est
hiérarchique et sémantique : vue globale → domaine → détails du domaine.
Le zoom caméra et la sélection d'objets dans Cell Lens ne réalisent pas cette
navigation entre graphes. Les sources Graphviz sont actuellement statiques ;
le drill-down interactif reste à implémenter.

La représentation cellulaire est une vue dynamique distincte, intégrée à
l'architecture comme sous-système d'observation. Elle possède son propre
vocabulaire de couleurs pour les cellules, messages, ressources, états inactifs
et alertes. Ces couleurs ne doivent jamais être interprétées comme les états
d'implémentation des composants logiciels. La palette proposée est indiquée
dans `40_observation.dot` ; son application complète au renderer Cell Lens
reste à vérifier.
