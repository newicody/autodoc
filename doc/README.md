# Autodoc / MissiPy — documentation de référence

Cette documentation décrit le fonctionnement réellement présent dans le code et
les raccordements vérifiés. Elle suit le parcours d'une requête GitHub jusqu'à
son traitement et son retour dans Git ; elle ne constitue ni un catalogue de
patches ni un journal de développement.

## Parcours et documents de référence

- [Roadmap du parcours GitHub → Git](ROADMAP.md) — étapes, objectifs et état de réalisation.
- [Contrat de développement](DEVELOPMENT_CONTRACT.md) — décisions, règles de programmation, progression et état de reprise (document de travail des mainteneurs).
- [Installation générale](INSTALLATION.md) — environnement, privilèges OpenRC et authentification du service. Les modèles init.d/conf.d sont dans [contrib/openrc](../contrib/openrc/).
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

Les graphes Graphviz de `architecture/current/` distinguent les raccords documentés des évolutions à réaliser : les traits pleins représentent les mécanismes et contrats présents selon les documents de référence ; les traits pointillés représentent les adaptateurs, préparations ou intégrations encore à raccorder. En particulier, les contrats d'identité cryptographique et de permissions locales existent, mais le vérificateur de signature/XKMS n'est pas encore intégré au watcher Git. La préparation anticipée OpenVINO/Qdrant/RAM reste une cible bornée et non autoritative. Aucun graphe ne confère au serveur, à XKMS, à EventBus ou aux laboratoires l'autorité du Scheduler.
