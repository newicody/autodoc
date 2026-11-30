# Roadmap de développement — parcours d'une requête GitHub jusqu'au retour Git

Cette roadmap est l'axe de développement de MissiPy. Elle décrit un seul parcours fonctionnel, depuis une nouvelle entrée sur un board GitHub jusqu'à la livraison finale dans Git. Les rapports opérationnels périodiques constituent un second flux Git permanent, distinct du livrable de la requête.

Les étapes peuvent nécessiter plusieurs patches intermédiaires. Une étape n'est déclarée terminée qu'après raccordement et validation du parcours concerné. Le manuel UNIX reste une seule page, mise à jour pour décrire le code réellement présent ; il ne raconte pas l'historique des patches.

## Invariants d'architecture

- Le Scheduler est l'unique autorité d'admission, de sélection, de priorité et d'orchestration des tâches.
- Le Scheduler ne possède pas une connaissance omnisciente ou automatiquement actualisée de tous les systèmes. Chaque composant est responsable de ses informations cellulaires (charge, nature de l'activité, état, capacités, besoins, interactions et fraîcheur) et peut les transmettre à la demande à un composant, à KernelTelemetry ou à tous les destinataires. Le contrat versionné `missipy.cell_state.v1` porte ces informations dans des champs descriptifs propres au producteur ; les valeurs inconnues restent absentes et ne sont pas assimilées à zéro.
- Les informations communicables comprennent la disponibilité, les capacités, les réservations, les compétences, les interfaces, l'état des communications et les statistiques d'utilisation.
- Les statistiques décrivent séparément l'utilisation des composants et l'évolution des recherches/cellules.
- Les mécanismes de sécurité et de politique prévus doivent encadrer les demandes, les communications, l'admission et les mutations. Ils sont réutilisés ; aucun système de sécurité parallèle n'est créé.
- PostgreSQL est l'autorité durable. Qdrant est une projection de recherche/rappel reconstructible ; il ne remplace pas PostgreSQL.
- Les laboratoires et spécialistes sont des capacités appelées par les handlers sous l'autorité du Scheduler. Ils ne possèdent pas de Scheduler, queue, bus, registre ou orchestrateur parallèle.
- Les laboratoires peuvent collaborer en échangeant des résultats et en lisant les données persistées dans PostgreSQL. Ces données peuvent être moins fraîches que l'état courant d'un autre laboratoire ; leur date, version et provenance doivent rester explicites.
- EventBus transporte les messages cellulaires adressés ou diffusés ainsi que les événements destinés à l'observation. Il ne décide ni de l'admission ni de l'exécution. Cell Lens, PassiveSupervisor et VisPy restent des mécanismes d'observation/représentation, sans autorité de décision. KernelTelemetry est un composant consommateur parmi les autres, jamais un passage obligatoire.
- La charge physique et la capacité logique du Scheduler restent distinctes. Une mesure CPU/GPU/RAM ne permet pas de déduire une capacité d'admission.
- La présence d'un module, d'un contrat ou d'un adaptateur ne prouve pas que le flux complet est raccordé ou exploitable.
- Les échanges internes réutilisent les interfaces déjà définies : requêtes/réponses corrélées du noyau, contrats de commandes et de routes, notifications et journalisation. Les échanges volumineux utilisent des espaces mémoire partagés ; `memfd` est la cible à raccorder aux routes existantes.
- `AF_UNIX / SOCK_SEQPACKET` et `SCM_RIGHTS` ne sont pas imposés aux échanges internes du Scheduler. Ils ne seront envisagés que si la composition interprocessus réelle nécessite un transfert explicite de descripteur. Aucun nouveau bus ni canal gRPC général n'est introduit.
- Le cycle de vie des espaces mémoire (création, attachement, détachement, fermeture/libération et contrôle des accès ou « vannes ») relève des modules dédiés, distincts du Scheduler et du transport.

## 01. Entrée Projects, cadrage Copilot et premier artefact

**Déclencheur initial actuellement décrit par le bundle :** ouverture d'une Issue `[Recherche]` dans `newicody/projects` (`issues.opened`). La carte ProjectV2 est la surface de classement et de suivi ; sa création ne vaut pas admission d'une tâche par le Scheduler.

Composants :
- GitHub Issues et ProjectV2
- Formulaires et workflow du bundle Projects
- Copilot
- Artefact initial de cadrage
- Réponse de cohérence du serveur
- Artefact reformulé par Copilot
- Réconciliateur de configuration ProjectV2
- Installateur des fichiers du bundle
- Installateur de la configuration ProjectV2

Le cadrage initial suit exactement cette séquence, sans boucle :

```text
Nouvelle Issue de recherche
    → Copilot dégrossit la demande
    → Artefact initial : forme du rapport scientifique attendu
    → Serveur examine la cohérence, les données, capacités et contraintes
    → Une réponse structurée du serveur
    → Copilot reformule une demande précise
    → Publication de l'artefact reformulé
```

Copilot identifie en particulier les représentations scientifiques nécessaires à un rapport complet : données attendues, mesures, analyses, visualisations, preuves, comparaisons et structure du livrable. Le serveur retravaille cette proposition au regard de ses capacités et contraintes réelles, puis répond une seule fois. Copilot tient compte de cette réponse et publie la demande précise. Aucun ping-pong de clarification récursif n'est prévu.

Cette séquence de cadrage n'est pas le lancement de l'exécution. Le lancement d'un cycle reste la transition ProjectV2 vers `En cours`, issue d'une intention opérateur (`Recherche`, `Développement` ou `Production`) et traitée par le dispatch idempotent existant. L'ouverture de l'Issue et la transition `En cours` ont donc des rôles différents : cadrer, puis demander l'exécution.

Le mode Projects doit conserver les cartes durables, les vues, les champs, les thèmes et l'historique append-only des cycles déjà définis. L'installation est répartie en deux scripts indépendants : l'un copie les seuls fichiers gérés du bundle depuis le manifeste, l'autre réconcilie les champs et vues ProjectV2. Ils ne configurent ni secrets ni permissions Actions. Les conflits de fichiers exigent une confirmation explicite ; les fichiers non gérés sont préservés.

En parallèle, le serveur prépare et publie périodiquement dans le dépôt Git un rapport de fonctionnement et d'utilisation. Ce flux est indépendant du cadrage Copilot et du livrable scientifique.

**Résultat attendu :** une recherche durable configurée dans Projects, un cadrage initial effectué en un seul échange serveur/Copilot et un artefact précis publié, sans admission implicite d'une tâche.

**État vérifié :** le déclenchement `issues.opened` du workflow initial,
la production du premier avis Copilot v2, sa publication append-only dans Git,
la restauration d'un artefact déjà publié sans réécriture et le commentaire
consultatif ont été validés sur le dépôt Projects. Cette validation porte
uniquement sur ce premier sous-parcours ; aucun identifiant d'Issue ou de run
ponctuel n'est conservé ici comme procédure.

Le contrat du premier avis exige les éléments de cadrage scientifique :
`concrete_objective`, `expected_result`, `provided_constraints`,
`success_criteria`, `scientific_representations`, `data_requirements`,
`analysis_requirements`, `visualization_requirements`,
`evidence_requirements` et `report_outline`. Ces champs expriment les
besoins proposés par Copilot, pas des données ou capacités réputées présentes.

**Limites actuelles :** le publisher serveur
`tools/publish_git_exchange_server_response.py` et le workflow source de
reformulation `autodoc-copilot-refinement.yml` existent. Le fournisseur
d'instantanés des composants, l'appel vivant du publisher serveur et
l'activation de la chaîne complète dans le parcours réel ne sont pas encore
démontrés. La reformulation Copilot après réponse serveur n'est donc pas
déclarée validée.

Deux installateurs indépendants sont présents :
`tools/install_github_projects_bundle.py` installe les fichiers gérés depuis le
manifeste avec contrôle des conflits ; `tools/install_github_projectv2.py`
applique séparément les champs et vues déclarés. Leur présence ne signifie pas
que le déploiement distant a été exécuté. Les secrets Actions restent une
configuration distincte. Un script
d'acceptation fonctionnelle devra également être ajouté pour déclencher un
test contrôlé et vérifier automatiquement le workflow, l'artefact Git, sa
reprise et le commentaire. Ces scripts sont des travaux à réaliser, pas des
commandes déjà disponibles.

**Périmètre accepté :** entrée GitHub, premier artefact Copilot, publication
Git, restauration/rejeu idempotent et commentaire consultatif. Ce sous-parcours
est validé ; le cadrage complet A1 → A2 → A3 et son raccordement au parcours
serveur restent ouverts.

**Manuel UNIX :** une seule page, [`man/man7/missipy.7`](../man/man7/missipy.7),
décrit les composants actuellement présents et leurs limites.

## 02. Communication à la demande et état propre des composants

Des contrats d'instantané et un agrégateur d'évaluation scientifique sont présents. Le contrat `missipy.cell_state.v1` et le pont EventBus → Cell Lens acceptent maintenant les publications cellulaires riches en plus des observations historiques `missipy.cell.v1`. Les messages ordinaires `CELL_MESSAGE` ne sont pas interprétés comme des états cellulaires. Cette première intégration ne prouve pas encore que les composants métiers publient effectivement leur état. Le modèle cible combine les réponses à la demande et les publications autonomes des composants. Chaque composant reste propriétaire de ses informations et peut les transmettre à un destinataire précis, à KernelTelemetry ou en diffusion générale. La collecte réelle et son intégration au traitement serveur restent à démontrer.

**Objectif :** permettre au Scheduler d'interroger les composants sans leur imposer un registre central omniscient.

Composants :
- Scheduler
- Composants interrogés
- Interfaces de communication
- ControlProxy, lorsque le transport l'exige
- Message Journal, lorsque la traçabilité du transport l'exige

Chaque composant peut publier de sa propre initiative ou répondre à une demande les informations qu'il détient sur son fonctionnement. Les destinataires possibles sont un composant précis, KernelTelemetry ou l'ensemble des abonnés concernés :

- disponibilité et état de préparation ;
- capacités et limites ;
- capacités déjà réservées ou engagées ;
- compétences et types de traitement supportés ;
- interfaces et modes de communication ;
- état des échanges, erreurs, délais et fraîcheur des informations ;
- statistiques d'utilisation et résultats opérationnels.

Le Scheduler ne suppose pas qu'une information est connue si le composant ne l'a pas fournie. Une information absente, inconnue ou périmée reste explicitement inconnue ou périmée.

Le serveur peut agréger les informations reçues pour ses rapports opérationnels et pour sa réponse unique de cohérence au cadrage initial Copilot, sans transformer cette agrégation en autorité concurrente du Scheduler. Cette réponse doit distinguer les capacités vérifiées, les limites, les données manquantes et les représentations scientifiques réalisables ; elle ne déclenche pas l'exécution.

Les échanges internes ne nécessitent pas un nouveau canal de contrôle par défaut. Le noyau possède déjà un chemin de requête/réponse corrélée ; les échanges de travail s'appuient sur les contrats de commandes et de routes, les trames en zones `/dev/shm`, ainsi que les notifications et mécanismes de drainage existants. Pour les gros volumes, la cible est `memfd`, à raccorder au cycle de vie des routes et aux modules qui contrôlent les accès. `AF_UNIX / SOCK_SEQPACKET` et `SCM_RIGHTS` ne seront ajoutés que si un transfert de descripteur entre processus l'exige explicitement. Voir [Communication locale et espaces mémoire partagés](architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).

Le dépôt contient déjà des briques historiques de routes (ControlFS, ControlProxy, SHM Runtime, leases et cycle de génération). Elles constituent une base à auditer et à raccorder, mais le mécanisme historique est principalement fondé sur des fichiers mmap et des manifestes ; il ne réalise pas encore le transport `memfd / SCM_RIGHTS` retenu ici. Le raccordement au runtime OpenRC actuellement installé n'est pas démontré.

**Résultat attendu :** chaque composant expose une interface de réponse exploitable ; le Scheduler peut demander les informations nécessaires au moment où il en a besoin, et les données volumineuses disposent de points d'entrée/sortie partagés sous contrôle.

## 03. Sécurité, politiques et autorisations

**Objectif :** intégrer les mécanismes de sécurité prévus au parcours réel.

Composants :
- Policy Engine
- Policy Engine Runtime
- Policy Contracts
- Admission Control
- Authorized Adapters
- Audit et Provenance

Les règles de sécurité encadrent les opérations selon les contrats et frontières déjà prévus : accès aux systèmes, opérations permises, admission, lecture, proposition, approbation et mutation externe.

Cette étape doit auditer et raccorder les mécanismes présents dans le dépôt. Elle ne doit pas inventer une seconde autorité de permissions ni permettre à Copilot, à un laboratoire ou à un handler de contourner le Scheduler et les contrôles d'accès.

**Résultat attendu :** chaque opération sensible passe par les contrôles prévus et laisse les traces nécessaires.

## 04. Admission et distribution par le Scheduler

**Objectif :** transformer la demande en tâches exécutables et les affecter sous l'autorité unique du Scheduler.

Composants :
- PostgreSQL
- Scheduler
- Task Admission
- Task Graph
- Handler Catalog
- Dispatcher
- Handler Factory

Le Scheduler :
1. reçoit une demande ou une tâche durable ;
2. applique les politiques et contrôles d'admission ;
3. interroge les composants concernés pour obtenir leurs informations utiles ;
4. compare les compétences requises aux capacités annoncées ;
5. tient compte des réservations et des statistiques disponibles ;
6. décide de l'admission, de la priorité et de l'affectation ;
7. distribue la tâche au handler choisi.

Les composants décrivent leur état ; le Scheduler prend les décisions d'orchestration. Aucun registre ou orchestrateur parallèle n'est introduit.

**Résultat attendu :** une tâche admise et affectée à un handler compatible, avec une décision durable et traçable.

## 05. Exécution et communication entre composants

**Objectif :** exécuter les tâches, transmettre les demandes et récupérer les résultats ou les erreurs.

Composants :
- Dispatcher
- Handlers
- Handler Execution
- Step Runner
- Continuation Store
- Adaptateurs
- ControlProxy
- Runtime
- PostgreSQL

Flux attendu :

```text
Scheduler
    → Dispatcher
    → Handler
    → Adaptateur / interface
    → Système cible
    → Résultat ou erreur
    → Handler
    → PostgreSQL
    → Scheduler
```

Les échanges doivent rendre identifiables le destinataire, l'interface utilisée, l'état de transmission, le résultat, les erreurs, les délais et les possibilités de reprise. Dans le processus local, EventBus transporte les messages cellulaires courts adressés ou diffusés et les événements observables ; il ne remplace pas le Scheduler pour les décisions d'exécution. Les échanges entre processus et le transfert éventuel de descripteurs `memfd` doivent être raccordés au mécanisme IPC réellement requis par la composition. `AF_UNIX / SOCK_SEQPACKET` et `SCM_RIGHTS` restent conditionnels à un besoin explicite, et ne sont pas imposés à tous les échanges. Les espaces `memfd` servent de buffers de données et de points d'entrée/sortie ; les modules dédiés gèrent leur création, attachement, détachement, libération et contrôle des accès (« vannes »). ControlProxy et les modules de routes gèrent l'état désiré, la matérialisation, les leases et le cycle de vie des routes déjà autorisées ; ils ne constituent pas une autorité de décision ni un canal de communication général. Aucun canal gRPC général n'est prévu.



Le dépôt contient déjà une chaîne historique de préparation des routes : état désiré ControlFS, tick explicite ControlProxyPump, matérialisation mmap, statut actif, leases et cycle de génération (`candidate → active → draining → closed → cleanup`). Cette base n'est pas encore un transport `memfd / SCM_RIGHTS`. Le reconciler RouteProxy reste un plan dry-run, le pump reporte les suppressions/mises à jour, et la composition OpenRC installée ne démontre pas le raccordement de cette chaîne. L'étape doit donc réutiliser ces modules, choisir un cycle de génération canonique et achever leur raccordement avant de considérer les ouvertures/fermetures comme opérationnelles. L'audit de composition montre que la fondation OpenRC construit un Dispatcher vide, que le bundle installé ne l'expose pas comme port et que le service n'enregistre pas `ControlProxySchedulerRouteRequestHandler`. Le handler du `RouteRuntimeManager` et le handshake historique restent deux chemins distincts ; ils ne sont pas raccordés en un parcours unique. Le raccordement doit enregistrer le handler dans le Dispatcher canonique, construire un seul manager de routes, puis faire déléguer le handler existant au cycle de générations et prouver le drainage/révocation avant nettoyage. Attention : `RouteRuntimeManager` ne pilote actuellement pas `RouteLease`, tandis que l'ancien handshake crée un bail rattaché à l'ancien statut actif. Le bail devra être rattaché à une génération précise avant de fusionner ces chemins ; le `lease.json` indexé uniquement par route ne prouve pas la libération des consommateurs d'une génération donnée. Voir [Communication locale et espaces mémoire partagés](architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md).

**Résultat attendu :** les tâches peuvent être exécutées, suivies, persistées et reprises sans perdre l'autorité du Scheduler.

## 06. Recherche, contexte et collaboration des laboratoires

**Objectif :** faire travailler ensemble les capacités de recherche, les spécialistes et les laboratoires.

Composants :
- Context Engine
- PostgreSQL
- E5
- OpenVINO
- Qdrant
- Research Tools
- Laboratory Framework
- Laboratories
- Specialists
- Handler Catalog

Les laboratoires sont appelés par les handlers et collaborent au moyen de leurs interfaces et contrats. Ils peuvent partager des résultats par PostgreSQL : un laboratoire peut donc lire une version persistée qui n'est pas le tout dernier état en mémoire ou en cours de production chez un autre laboratoire.

Les échanges doivent conserver :
- l'identité de la donnée ;
- sa date et sa version ;
- sa provenance ;
- son état de fraîcheur ;
- les références permettant de retrouver la donnée durable.

La fraîcheur requise dépend de la tâche. Une donnée persistée plus ancienne peut être acceptable pour une synthèse ou une collaboration asynchrone ; elle ne doit pas être présentée comme l'état instantané d'un autre laboratoire.

PostgreSQL demeure l'autorité durable. Qdrant fournit une projection de recherche/rappel ; les éléments retenus sont réhydratés depuis SQL lorsque nécessaire. Le profil E5 canonique reste en 384 dimensions.

**Résultat attendu :** les laboratoires et spécialistes collaborent sans orchestrateur parallèle, avec une fraîcheur et une provenance explicites des données échangées.

## 07. Résultats, preuves et synthèse

**Objectif :** consolider les résultats produits pendant la recherche.

Composants :
- Evidence Aggregation
- Provenance
- Digest Deduplication
- Contradiction Detection
- Liaison Synthesis
- PostgreSQL
- Qdrant

Les résultats des handlers et des laboratoires sont rassemblés, reliés à leur provenance, dédupliqués et confrontés. Les preuves et décisions durables sont conservées dans PostgreSQL ; Qdrant peut en fournir une projection de rappel.

Le périmètre exact du passage obligatoire par chacun de ces composants reste à confirmer par l'audit des parcours existants. La roadmap ne présume pas que toutes les requêtes nécessitent systématiquement toutes les formes d'agrégation.

**Résultat attendu :** des résultats traçables et une synthèse exploitable, avec les contradictions et incertitudes conservées au lieu d'être masquées.

## 08. Recherche adaptative pilotée par le Scheduler

**Objectif :** permettre au Scheduler de faire évoluer le graphe de recherche selon les observations et les résultats.

Composants :
- Scheduler
- Task Graph
- Context Engine
- Research Statistics
- Cell Statistics
- Component Usage Statistics
- Resource Reservations
- PostgreSQL

Le Scheduler exploite les retours des tâches pour :
- mesurer couverture, fréquence, nouveauté, rendement et incertitude des cellules ;
- repérer les cellules ou régions sous-représentées ;
- réévaluer l'intérêt des branches de recherche ;
- réviser les priorités ;
- abandonner explicitement une branche devenue peu intéressante ;
- préserver les tâches indépendantes ;
- réaffecter les travaux selon les capacités et réservations disponibles.

Deux familles de statistiques restent distinctes :
- **statistiques de recherche/cellules** : couverture, fréquence, nouveauté, résultats, incertitude et évolution des branches ;
- **statistiques d'utilisation des composants** : tâches traitées, durée, occupation, attente, succès, échecs, indisponibilités et erreurs de communication.

Les décisions, justifications, états et possibilités de reprise sont persistés dans PostgreSQL. La charge logique est calculée à partir des tâches, files, budgets et réservations du Scheduler, et non déduite des seules mesures matérielles.

**Résultat attendu :** un graphe de recherche évolutif dont le Scheduler reste l'unique autorité.

## 09. Observation, statistiques et rapport opérationnel périodique

**Objectif :** observer le fonctionnement réel des composants et publier régulièrement leur état d'utilisation dans Git.

Composants :
- EventBus
- EventBus Cell Lens Bridge
- Cell Observation Journal
- Cell Snapshot
- Cell Lens
- PassiveSupervisor
- VisPy
- Hardware Collector
- Hardware Contracts
- Component Usage Statistics
- Operational Report
- Git Publisher

Les composants publient leurs informations cellulaires selon leur activité et leur charge. Ils peuvent s'adresser directement à un composant, diffuser à tous ou transmettre à KernelTelemetry ; aucun destinataire n'est obligatoire. EventBus transporte ces messages et les événements observables sur une même infrastructure. Il ne commande ni le Scheduler ni les composants. Cell Lens, PassiveSupervisor et VisPy observent et représentent les informations sans décider.

Le rapport opérationnel doit notamment présenter :
- les composants actifs, prêts, occupés, indisponibles ou inconnus ;
- les capacités et réservations communiquées par les composants ;
- les statistiques d'utilisation et d'exécution ;
- les durées, attentes, succès, échecs et indisponibilités ;
- les erreurs et états de communication ;
- les observations matérielles, séparées de la charge logique du Scheduler ;
- les horodatages, la fraîcheur et les lacunes de collecte.

**Cadence cible :** le serveur pousse dans le dépôt Git un nouvel état de rapport toutes les 30 secondes. Ce flux périodique est indépendant des branches, commits et pull requests utilisés pour livrer le résultat d'une requête.

Les contrats HardwareSample et HardwareCell sont alimentés par LinuxHardwareCollector. KernelTelemetry et LinuxHardwareCollector produisent désormais chacun des états `missipy.cell_state.v1` et les publient en broadcast sur EventBus, sous leur propre identité. Le Scheduler ne fabrique pas ces états : il démarre et arrête les producteurs dans le cycle de vie du processus. LinuxHardwareCollector conserve son dernier échantillon ; le rapport opérationnel lit ce snapshot pour éviter une seconde collecte matérielle au même cycle. Les cellules CPU et mémoire gardent la capacité Scheduler explicitement inconnue.

**Résultat attendu :** un historique Git périodique du fonctionnement et de l'utilisation du serveur, sans transformer les outils d'observation en contrôleurs.

**État du code — première tranche raccordée, étape non clôturée :**

- Le Scheduler possède une tâche périodique distincte de son horloge ContextEngine, avec une cadence par défaut de 30 secondes.
- La collecte à la demande existante reste disponible pour obtenir un état ponctuel. Elle ne constitue pas le canal général de communication cellulaire : les composants peuvent aussi publier leurs propres informations via EventBus.
- La tâche périodique assemble les sources qui lui sont explicitement raccordées, relève les mesures matérielles disponibles et publie un événement d'observation `OPERATIONAL_REPORT`.
- `ComponentProxy` expose des compteurs propres à sa frontière de dispatch (opérations démarrées, réussies, échouées, en cours et durées). Ces mesures décrivent le proxy et ne remplacent pas les statistiques cellulaires que chaque composant doit produire lui-même.
- Le collecteur Linux lit `/proc/stat` et `/proc/meminfo`, puis produit des `HardwareSample` et `HardwareCell`. Les métriques CPU et mémoire physiques sont séparées de la capacité Scheduler, laissée explicitement inconnue. Le premier échantillon CPU reste partiel tant qu'une base de comparaison n'existe pas.
- Le rapport est assemblé sous le schéma `missipy.server.operational_report.v1`. Le publisher Git écrit un instantané JSON dans un worktree configuré, crée un commit limité à ce fichier et pousse la branche configurée. Il refuse un worktree sur une autre branche ou contenant déjà des changements indexés.

La composition installée tente de raccorder ces briques au Scheduler canonique ; ce raccordement doit échouer explicitement si le port de rapport n'est pas exposé, plutôt que d'être ignoré silencieusement. La publication Git reste inactive tant que `AUTODOC_OPERATIONAL_GIT_WORKTREE` et `AUTODOC_OPERATIONAL_GIT_BRANCH` ne sont pas tous deux configurés ; `AUTODOC_OPERATIONAL_GIT_REMOTE` et `AUTODOC_OPERATIONAL_GIT_PATH` sont facultatifs. Le chemin par défaut est `autodoc/operational/server-report.json`.

**Première tranche de producteurs cellulaires :** KernelTelemetry publie les compteurs queue/dispatch et LinuxHardwareCollector publie deux cellules matérielles (CPU et mémoire) via `CELL_MESSAGE`. Le pont Cell Lens existant reconnaît le contrat riche et peut conserver ces états dans le journal lorsqu'il est démarré ; son démarrage dans la composition installée reste à raccorder. Des tests ciblent la publication individuelle et le démarrage/arrêt par le Scheduler, mais ils n'ont pas encore été exécutés dans cette session.

**Limites restantes :** les contextes retournés ne sont pas encore normalisés systématiquement en `ServerComponentStateSnapshot` ; les capacités, réservations, états de communication et statistiques métier par composant dépendent toujours de ce que chaque composant expose. Le collecteur matériel couvre actuellement CPU et mémoire procfs, pas encore GPU, hwmon, stockage ou réseau. La chaîne n'a pas encore été exécutée dans la composition installée ni vérifiée par un push Git réel. Les tests ajoutés restent à exécuter. Cette tranche ne valide donc pas l'étape 09.

## 10. Copilot contextualisé par l'état du système

**Objectif :** permettre à Copilot de produire des propositions et artefacts en tenant compte du contexte opérationnel disponible.

Composants :
- GitHub ProjectV2
- Copilot
- Server Routing Context
- Scheduler
- Task Graph
- Laboratories
- Specialists
- Research Statistics
- Component Usage Statistics
- Operational Report

Pendant le cadrage initial de l'étape 01, le serveur fournit une seule réponse structurée, bornée, datée et traçable à l'artefact Copilot. Elle précise notamment les représentations scientifiques réalisables, les données et outils disponibles, les capacités et réservations communiquées, les contraintes, les incertitudes et les lacunes. Copilot reformule alors la demande et clôt ce cadrage : aucun nouvel échange de clarification automatique n'est engagé.

Après publication du rapport scientifique dans Git, Copilot peut consulter les résultats et proposer une nouvelle itération d'amélioration. Cette proposition est un nouveau cycle de la même recherche durable (ou une actualisation liée selon le modèle Projects), conserve les références et l'historique des cycles précédents et repasse par les contrôles d'admission du Scheduler. Il s'agit d'une réaction aux résultats publiés, pas de la reprise du dialogue initial.

Copilot reste consultatif. Il ne peut ni admettre une tâche, ni sélectionner un handler, ni modifier les priorités durables, ni lancer directement un laboratoire ou un processus. Le Scheduler conserve toutes les décisions d'exécution.

**Résultat attendu :** Copilot dispose d'un contexte réel et actualisé selon les informations disponibles, sans devenir une autorité d'orchestration.

## 11. Construction du livrable final

**Objectif :** assembler le résultat final de la requête à partir des résultats et preuves disponibles.

Composants :
- Evidence Aggregation
- Liaison Synthesis
- Final Deliverable
- Publication Evidence
- Publication Plan
- PostgreSQL

Le livrable conserve les références aux résultats, preuves, sources, versions et décisions qui le justifient. Il est préparé pour validation et publication.

**Résultat attendu :** un livrable durable, traçable et prêt à être soumis à la revue prévue.

## 12. Validation et retour final dans Git

**Objectif :** livrer le résultat de la requête dans le dépôt Git et reporter son état final sur le board.

Composants :
- Publication Plan
- Human Review
- Git Adapter
- Git Writer
- Git Branch
- Git Commit
- Pull Request
- GitHub ProjectV2
- PostgreSQL
- Scheduler

Flux attendu :

```text
Final Deliverable
    → Publication Plan
    → Human Review
    → Git Adapter
    → Git Writer
    → Branch / Commit / Pull Request
    → GitHub ProjectV2
    → État final durable
```

La validation humaine et les autorisations requises précèdent les mutations externes. Le retour dans GitHub ProjectV2 reflète l'état du travail ; PostgreSQL conserve l'état durable de la requête. Une proposition Copilot née de la consultation d'un résultat publié ouvre, si elle est retenue par l'opérateur, un nouveau cycle lié à la même recherche : elle ne contourne ni la transition opérateur requise ni l'admission du Scheduler.

Le Git Writer et le parcours complet de livraison doivent être démontrés de bout en bout. La présence d'un plan, d'un adaptateur ou d'un contrat de publication ne suffit pas à prouver que le résultat est effectivement livré.

**Résultat attendu :** le livrable est publié dans Git, et la requête dispose d'un état final traçable dans PostgreSQL et sur le board.

## Ordre de réalisation

1. Entrée Projects, cadrage Copilot en un échange, artefact précis, installation/réconciliation du mode Projects et définition du flux de rapport périodique.
2. Interfaces de communication à la demande et remontée des informations propres aux composants.
3. Raccordement des politiques, contrôles de sécurité et autorisations.
4. Admission, sélection et distribution des tâches par le Scheduler.
5. Exécution, communication, retours d'état et reprise durable.
6. Recherche, contexte et collaboration des laboratoires avec fraîcheur explicite des données.
7. Consolidation des résultats et des preuves, après confirmation du périmètre réellement nécessaire.
8. Recherche adaptative et statistiques de recherche/composants sous autorité du Scheduler.
9. Observation, collecte, statistiques et Git Push du rapport toutes les 30 secondes.
10. Contexte serveur consultatif de Copilot.
11. Construction du livrable final.
12. Validation, publication et retour final dans Git.

## Règle de clôture d'une étape et manuel

Une étape est clôturée lorsque :
- ses composants producteurs et consommateurs sont identifiés ;
- les interfaces et échanges sont raccordés ;
- les autorités et contrôles de sécurité sont respectés ;
- les états, erreurs, fraîcheurs et reprises sont traités ;
- les données durables et les statistiques nécessaires sont traçables ;
- le parcours est validé par des preuves adaptées.

Une étape finale peut regrouper plusieurs patches. Les patches intermédiaires ne créent pas de chapitre prématuré. Une fois l'étape validée, son chapitre est ajouté au manuel organisé dans le même ordre que le parcours d'une requête.

Les noms de composants de cette roadmap désignent des responsabilités logiques. Ils ne certifient pas que chaque responsabilité est déjà implémentée ou raccordée. L'état réel est établi par audit du code courant et par les preuves d'exécution, pas par la seule présence des noms dans ce document.
