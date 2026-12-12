# Laboratoires spécialisés et exécution des recherches

## Statut et périmètre

Ce document consolide les contrats et règles déjà présents dans MissiPy et fixe une organisation cible pour les laboratoires spécialisés. Il distingue les mécanismes déjà implémentés des raccordements encore à réaliser. La présence d'un logiciel, d'un contrat ou d'un adaptateur ne prouve ni son installation ni sa disponibilité opérationnelle.

Le principe directeur est simple : **un Scheduler canonique, plusieurs laboratoires spécialisés, des fournisseurs d'exécution adaptés à chaque logiciel**. Un laboratoire n'est ni un Scheduler, ni un gestionnaire de processus, ni un bus.

## 1. Modèle conceptuel : ne pas confondre les responsabilités

| Objet | Responsabilité | Autorité |
|---|---|---|
| Recherche / commande durable | Objectif, contraintes, révision, budget global, provenance | PostgreSQL |
| Graphe de tâches | Étapes, dépendances, barrières, branches et ordre admissible | Scheduler |
| Tâche | Unité de travail bornée et typée | Scheduler |
| Tentative | Exécution concrète d'un handler pour une tâche | Scheduler |
| Laboratoire | Ensemble déclaré de capacités, contrats, fournisseurs et contraintes d'exécution | Contrat de laboratoire, composition par le Scheduler |
| Spécialiste | Capacité métier portable : analyse, calcul, synthèse, conception, etc. | Handler spécialisé |
| Visite | Invocation bornée d'un spécialiste dans un laboratoire | Scheduler |
| Fournisseur / backend | Adaptation vers une bibliothèque, une application locale ou un service distant | Frontière d'intégration du laboratoire |
| Logiciel scientifique | Outil effectif appelé par un fournisseur : FreeCAD, KiCad, solveur, modèle, etc. | Runtime externe, jamais le Scheduler |

Une même recherche peut mobiliser plusieurs laboratoires et un spécialiste peut être compatible avec plusieurs laboratoires. Le transfert d'un spécialiste ou d'une demande conserve les références de recherche, conversation, visite parente, contexte, évidences et route de retour.

## 2. Contrats et code déjà présents

Le dépôt possède déjà plusieurs briques qu'il faut réutiliser :

- `laboratory_framework_contract_0273.py` : `LaboratoryDescriptor`, `LaboratoryResourceBudget`, `LaboratoryVisitRequest` et `LaboratoryVisitResult`. Le descripteur distingue les frontières `in_process`, `local_process` et `remote_service`.
- `scheduler_laboratory_visit_binding_0274.py` : chemin de visite via le Scheduler existant, sa PolicyEngine, sa queue, son Dispatcher et un handler de visite. Le provider fictif déterministe sert de squelette de validation, pas de preuve d'un laboratoire réel.
- `portable_specialist_contract_0284.py` : identité portable, capacités, profil d'exécution et compatibilité avec plusieurs laboratoires.
- `specialist_laboratory_message_contract_0284.py`, `specialist_laboratory_message_v2_0287.py` et `specialist_laboratory_transfer_contract_0284.py` : conversations, demandes, analyses, livraisons d'artefacts, acquittements, erreurs, continuité et transfert entre laboratoires.
- `multi_laboratory_evidence_*_0287.py` : agrégation, provenance, déduplication, détection de contradictions, pondération et historique des évidences.
- `scheduler_task_model.py`, `scheduler_task_graph.py`, `scheduler_task_admission.py`, `scheduler_task_launch_preparation.py`, `scheduler_handler_instance_lifecycle.py`, `scheduler_handler_execution.py` et `scheduler_canonical_continuation.py` : modèle de tâches, graphe, admission, lancement, cycle de vie, exécution bornée et continuation durable.
- `github_research_love_*_0287.py` : exemple concret de pipeline spécialisé composé avec les handlers existants, les transactions PostgreSQL et les projections Qdrant.

Ces surfaces ne signifient pas que tous les laboratoires envisagés sont déjà instanciés. Le laboratoire fictif et le laboratoire spécialisé « love » sont des preuves de contrats et de composition ciblée ; ils ne constituent pas encore un catalogue opérationnel de tous les domaines scientifiques.

## 3. Organisation d'exécution

### 3.1 Une chaîne unique sous le Scheduler

Toute tâche durable suit la chaîne canonique :

```text
Commande de recherche / révision
  -> graphe Scheduler typé
  -> admission et réservation proposées
  -> transaction de lancement PostgreSQL
  -> résolution exacte handler + capability + version de contrat
  -> création et armement du handler
  -> exécution bornée de la tentative
  -> résultat / échec / annulation / expiration
  -> transaction de clôture PostgreSQL
  -> continuation du graphe
```

Le laboratoire intervient derrière le handler choisi. Il ne crée ni file, ni Dispatcher, ni EventBus, ni registre, ni Scheduler. Il ne choisit pas la tâche suivante et ne décide pas de la reprise.

### 3.2 Composition d'un laboratoire

Un laboratoire spécialisé expose un descripteur immuable qui indique au minimum :

- son identité stable et sa version de contrat ;
- ses capacités et les contrats d'entrée/sortie acceptés ;
- les spécialistes compatibles ;
- la frontière d'exécution (`in_process`, `local_process`, `remote_service`) ;
- les dépendances logicielles et versions vérifiées ;
- les ressources nécessaires et les limites maximales ;
- les droits réseau, fichiers, périphériques et accès aux données ;
- son état : déclaré, désactivé, indisponible ou prêt.

La disponibilité doit être vérifiée à l'initialisation par le composant concerné : exécutable réellement présent, version lisible, configuration valide, répertoires accessibles, licence disponible si nécessaire, périphérique détecté et service joignable. Un logiciel déclaré ou un binaire trouvé ne suffit pas à démontrer qu'une capacité complète est prête.

Les dépendances facultatives sont chargées paresseusement. L'indisponibilité d'un solveur ou d'un logiciel graphique ne doit pas empêcher le Scheduler ni les laboratoires indépendants de démarrer.

### 3.3 Trois frontières d'exécution

- **`in_process`** : bibliothèque Python ou API native légère, sans besoin d'isolation de processus. Les imports restent dans l'adaptateur du laboratoire, jamais dans le noyau.
- **`local_process`** : application native, GUI automatisée ou solveur long/vulnérable. Le processus appartient à une tentative Scheduler précise ; il n'est pas un service d'orchestration autonome. Il est lancé par un port d'exécution explicitement injecté, avec arguments séparés (pas de shell implicite), environnement filtré, répertoire de travail dédié, budgets, capture de sortie bornée et fermeture/reaping garantis.
- **`remote_service`** : service distant explicitement configuré, avec autorisation réseau, identité, délais, quotas et politique de reprise. Aucun accès réseau n'est implicite.

Le contrat `execution_boundary` existe déjà. En revanche, le dépôt ne démontre pas encore un adaptateur générique et complet de gestion de processus scientifiques locaux pour toutes ces frontières. Il faudra le raccorder au cycle de vie des handlers existants, sans créer un ProcessManager ou un orchestrateur parallèle.

### 3.4 Cycle de vie d'un logiciel ou d'un processus

1. Déclarer la capacité et ses dépendances.
2. Vérifier la disponibilité et les contraintes au hook `initialize()` du composant concerné.
3. Ne charger le backend qu'au moment où une tâche admise en a besoin.
4. Créer une tentative avec budget, deadline, ressources et identité de révision.
5. Ouvrir le backend ou lancer le processus exactement pour cette tentative.
6. Fournir des points de progression/checkpoint bornés ; les journaux sont des observations, pas l'autorité de l'état.
7. À la fin, à l'échec, à l'annulation ou à l'expiration, fermer le backend et libérer les ressources.
8. Persister l'issue corrélée et reprendre le graphe par la continuation canonique.

Pour un processus externe, annuler la coroutine Python ne prouve pas que le processus enfant est arrêté. Le closer du handler doit donc arrêter le processus exact qu'il possède, attendre sa terminaison et récolter son code de retour. Une future implémentation devra gérer explicitement les descendants/process groups, les délais de grâce et le nettoyage après timeout ou arrêt du serveur. Aucun `pkill` par nom de programme ni arrêt global d'un logiciel partagé n'est acceptable.

### 3.5 Actualisation, révision et annulation pendant le travail

Une recherche en cours n'est pas modifiée silencieusement :

- Une actualisation de sources, de contraintes ou de méthode crée une nouvelle révision immuable de la commande et un nouveau graphe ou une nouvelle branche de continuation.
- Les tâches déjà terminées restent des résultats historiques avec leur digest, leurs sources et leur version.
- Le Scheduler compare la révision et les références d'entrée avant de promouvoir ou de clôturer un résultat.
- Les tâches devenues obsolètes peuvent recevoir une demande d'annulation explicite. L'annulation est une transition Scheduler, pas un effet de bord Copilot ou du laboratoire.
- Une tentative est arrêtée de manière coopérative à un point sûr ; les processus externes sont ensuite terminés et récoltés par leur closer.
- Les tâches indépendantes encore valides peuvent continuer. Il ne faut pas interrompre tout un laboratoire parce qu'une branche du graphe est actualisée.
- Une nouvelle exécution conserve les checkpoints et résultats réutilisables, mais ne réutilise jamais un résultat dont le digest, la version de source ou les hypothèses ne correspondent plus.

Le modèle de tâche connaît déjà les états `PAUSED`, `CANCELLED` et `TIMED_OUT`. `SchedulerHandlerExecutionService` accepte déjà un `SchedulerCancellationSignal`, attend ce signal ou la fin du handler et tente systématiquement la fermeture. Cela couvre l'annulation coopérative d'une coroutine. La terminaison effective des processus externes, la politique de checkpoint et le raccordement générique de l'actualisation à toutes les recherches restent à démontrer.

### 3.6 Procédures interactives et validation humaine

Une procédure qui attend une décision humaine ne doit pas monopoliser un handler ni garder un processus bloqué indéfiniment. Elle produit un état `needs_context` ou une tâche `PAUSED`, conserve un checkpoint et expose une demande structurée. La réponse humaine devient une nouvelle entrée corrélée ; le Scheduler réadmet la suite après validation. Les validations de publication, de sécurité et d'accès restent des portes explicites.

### 3.7 Ressources et calculs longs

Chaque visite de laboratoire porte un `LaboratoryResourceBudget` et chaque tâche une politique de ressources et de reprise. Les recherches exploratoires (Monte-Carlo, MCTS, optimisation, génération multi-candidats, reranking itératif) portent en plus un budget explicite d'évaluations et de durée.

Le profil doit distinguer au minimum CPU, mémoire, GPU/accélérateur, durée murale, nombre d'évaluations, stockage temporaire, volume de sortie, accès réseau et parallélisme. Une réservation Scheduler est une capacité logique ; elle ne prouve pas à elle seule une isolation physique par cgroups, rlimits ou quotas GPU. Les mécanismes OS de limitation restent à sélectionner et tester dans le provider concerné.

Pour les calculs actualisables, préférer des lots/checkpoints déterministes : sauvegarder les graines, paramètres, plage d'échantillons, version du modèle et résultats intermédiaires ; interrompre à une frontière sûre ; reprendre ou recalculer seulement les lots invalidés.

## 4. Collaboration et circulation des données

Les laboratoires communiquent par les contrats de messages et de transfert existants, sous l'autorité du Scheduler. Les références d'artefacts et d'évidences portent digest, producteur, visite, provenance, média et taille.

- EventBus transporte l'enveloppe de contrôle, les corrélations, les notifications de cycle de vie et les références.
- Les données métier transférées utilisent les blocs memfd via les proxies communs, petits ou grands ; JSON structuré est également placé dans un bloc memfd.
- PostgreSQL est l'autorité durable des commandes, tâches, transitions, tentatives et résultats.
- Qdrant est une projection/rappel reconstructible, jamais l'autorité.
- Chaque producteur garde ses résultats locaux jusqu'à acquittement explicite ; lecture ou sélection ne vaut pas transmission.
- L'agrégation multi-laboratoires conserve la provenance, déduplique par digest et signale les contradictions au lieu de les masquer.

Le chemin memfd actuel est intra-processus. Le passage de descripteurs entre processus via `SCM_RIGHTS` n'est pas encore implémenté. Le transport des données vers un processus local externe ne doit donc pas être supposé opérationnel simplement parce que la frontière `local_process` est déclarée.

## 5. Catalogue de logiciels et bibliothèques candidates

Ce catalogue est une carte de capacités à étudier, pas une liste de dépendances à installer en bloc. Les outils sont facultatifs par laboratoire, et leur statut doit être vérifié sur l'hôte cible. Une même bibliothèque peut servir plusieurs laboratoires.

| Domaine | Bibliothèques / logiciels candidats | Usage principal |
|---|---|---|
| Calcul scientifique Python | NumPy, SciPy, pandas, Polars, xarray, SymPy, mpmath, statsmodels | Tableaux, calcul numérique, séries, algèbre symbolique, statistiques |
| Optimisation et recherche | SciPy optimize, CVXPY, Pyomo, CasADi, OR-Tools, HiGHS, CBC, IPOPT | Optimisation continue, contraintes, planification et recherche de solutions |
| Monte-Carlo et incertitude | NumPy Generator, SciPy, Numba, JAX, PyMC, emcee, SALib, Optuna | Échantillonnage, inférence bayésienne, sensibilité, optimisation et calculs reproductibles |
| Recherche documentaire | Crossref, OpenAlex, arXiv, Semantic Scholar APIs, Zotero | Découverte bibliographique, métadonnées, références et corpus |
| Scraping et acquisition web | Scrapy, BeautifulSoup, lxml, trafilatura, selectolax, Playwright | Collecte contrôlée, extraction, rendu navigateur et normalisation des sources |
| Langage et recherche sémantique | multilingual-e5-small + OpenVINO, tokenizers, Transformers, sentence-transformers, spaCy, rerankers | Embeddings, recherche multilingue, extraction et classement |
| Deep learning | PyTorch, JAX, ONNX Runtime, OpenVINO | Entraînement, inférence, conversion et exécution de modèles |
| Génération d'images et vision | Diffusers, ComfyUI, OpenCV, Pillow, modèles de vision | Génération contrôlée, traitement d'images, segmentation et analyse visuelle |
| Voix et audio | Piper, Kokoro, Coqui TTS, Whisper/faster-whisper | Synthèse vocale, transcription et analyse audio |
| Procédures interactives | JupyterLab, ipykernel, ipywidgets, Panel, Dash | Expériences interactives, notebooks, formulaires et validation humaine |
| Graphes et réseaux | NetworkX, igraph, graph-tool, Graphviz, Gephi, Cytoscape | Graphes de connaissances, dépendances, réseaux et visualisation |
| CAO et géométrie | FreeCAD, Open CASCADE, CadQuery, build123d, Blender | Géométrie paramétrique, CAO, scripts et rendu |
| Électronique et circuits | KiCad, pcbnew, SKiDL, xschem, ngspice, GHDL, Verilator | Schémas, génération PCB, simulation analogique et logique numérique |
| Maillage et post-traitement | SALOME, Gmsh, meshio, PyVista, ParaView | Préparation de géométrie/maillage, conversion et visualisation scientifique |
| Mécanique, FEM et CFD | Code_Aster, CalculiX, OpenFOAM, SU2, Elmer, FEniCSx, PETSc, SLEPc | Structures, mécanique des fluides, multiphysique et solveurs |
| Chimie moléculaire | RDKit, Open Babel, Avogadro, Psi4, PySCF | Structures moléculaires, conversion, chimio-informatique et chimie quantique |
| Matériaux et atomistique | ASE, pymatgen, matminer, CP2K, Quantum ESPRESSO, LAMMPS, OVITO | Structures cristallines, propriétés, simulation atomistique et analyse |
| Transport/rayonnement | OpenMC, Geant4 | Monte-Carlo neutronique, particules et transport |

### Priorités de vérification

1. **Socle déjà présent dans l'architecture** : Python, PostgreSQL, Qdrant, OpenVINO et multilingual-e5-small (384 dimensions), contrats Scheduler, recherche documentaire et échange Git.
2. **Logiciels déjà travaillés dans l'environnement** : SALOME 9.16 sur Gentoo ; confirmer les exécutables, versions, modules et API réellement accessibles avant de déclarer le laboratoire mécanique/maillage prêt.
3. **Domaines explicitement visés** : FreeCAD, KiCad, Monte-Carlo, image, voix, chimie, maths, langage, mécanique, CFD, matériaux, scraping, deep learning, graphes et solveurs. Leur présence dans ce catalogue ne signifie pas qu'ils sont installés.
4. **Choix par preuve** : retenir un outil lorsqu'un cas d'usage le justifie, après comparaison de la licence, des formats, de l'API, des performances, de la reproductibilité, de la disponibilité Gentoo et du coût de maintenance. Ne pas installer plusieurs outils concurrents sans besoin mesuré.

## 6. Règles d'intégration des dépendances

- Bibliothèque standard prioritaire dans le noyau et les contrats.
- Une dépendance scientifique est confinée au provider/adaptateur du laboratoire concerné.
- Pas de chargement global des logiciels au démarrage ; découverte et vérification par capacité.
- Les versions, exécutables, modèles, licences et paramètres sont enregistrés avec les résultats.
- Un logiciel GUI ou solveur natif est exécuté derrière `local_process`, pas importé dans le Scheduler.
- Les données d'entrée/sortie volumineuses passent par les contrats d'artefacts et memfd ; aucun Pickle entre composants.
- Pas de CLI par composant comme API runtime. Jupyter et les interfaces graphiques sont des surfaces opérateur, pas des autorités d'exécution.
- Toute nouvelle bibliothèque est justifiée et déclarée dans `DEPENDENCIES.md` et dans le rapport de phase.

## 7. État et prochaines étapes

| Sujet | État après audit documentaire |
|---|---|
| Contrats laboratoire/spécialiste/visite/transfert | Présents |
| Liaison d'une visite au Scheduler existant | Présente avec provider fictif déterministe |
| Graphe de tâches, admission, budget, lancement et continuation SQL | Briques présentes dans le parcours 0287 |
| Exemple de pipeline spécialisé avec plusieurs handlers | Présent pour le laboratoire « love » |
| Agrégation multi-laboratoires et provenance | Contrats et modules présents |
| Catalogue opérationnel de laboratoires installés | Non établi |
| Vérification des exécutables et dépendances par laboratoire | À généraliser |
| Adaptateur générique de processus local et nettoyage des descendants | Non établi |
| Annulation coroutine par signal Scheduler | Présente |
| Arrêt garanti des solveurs/processus externes à l'annulation | Non établi |
| Actualisation générique d'une recherche en cours et invalidation sélective | À raccorder et valider |
| Procédures interactives avec pause/checkpoint/reprise | États et contrats partiels ; parcours générique à valider |
| Raccordement du nouvel artefact Copilot au handler métier de recherche | En attente |

L'ordre recommandé est : consolider le contrat de composition des laboratoires ; inventorier les capacités réellement disponibles sur l'hôte ; définir et tester l'adaptateur de processus local avec arrêt propre ; raccorder actualisation/annulation/checkpoints ; puis intégrer un premier laboratoire réel à la chaîne Scheduler. Le premier laboratoire doit être choisi à partir d'un logiciel déjà disponible et d'un cas de recherche représentatif, pas d'un catalogue théorique.
