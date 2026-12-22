# Données, inférence et observation

## Données et retrieval
PostgreSQL est l'autorité durable. Qdrant est une projection vectorielle de rappel ; ses points restent liés à des références durables et reconstructibles. Le rappel Qdrant doit réhydrater depuis SQL.

OpenVINO et le profil multilingual-e5-small fournissent les embeddings E5 canoniques de 384 dimensions. Toute évolution de modèle/dimension requiert une évolution explicite des contrats/index.

## Profils sémantiques spécialisés et outils opératoires

OpenVINO/E5 fournit les capacités d'encodage textuel versionnées des spécialistes. Chaque spécialiste qui utilise E5 possède son propre composant E5 standard, avec instance, identité, configuration, profils, mémoire, autorisations et cycle de vie distincts. Les profils mémoire restent des contrats portés par ce composant ; il n'y a ni E5 global mutualisé ni composant par rôle mémoire. Les poids physiques peuvent être communs sur disque si l'identité complète du pipeline est identique, sans mutualiser les instances/profils/mémoires. Les composants opératoires restent autonomes et ne dépendent pas d'E5 pour exécuter leurs opérations natives.

Qdrant est un composant de service global partagé qui porte le rappel vectoriel reconstructible, organisé par espace vectoriel strictement compatible et versionné, avec filtres specialist_ref et memory_profile_ref. Il doit être raccordé dans OpenRC avec un binding qdrant-client réel et `PostgreSqlSpecialistMemoryScopeAuthorizer` ; ce binding n'est pas encore composé dans la configuration installée. Les espaces incompatibles sont séparés ; la dimension seule ne prouve pas la compatibilité. Le composant Qdrant doit gérer plusieurs espaces dans cette instance partagée, sans un composant par spécialiste/profil. PostgreSQL conserve l'autorité durable, les versions, les preuves et les références. Les composants sémantiques ou métier coordonnent leurs demandes par CELL_MESSAGE/EventBus et DataHandle/memfd ; aucun appel direct inter-composants n'est admis.

Les outils opératoires (par exemple SALOME, solveurs numériques, traitements vidéo ou outils géométriques) restent des composants MissiPy lorsqu'ils sont intégrés au runtime, avec leurs interfaces, capacités, contraintes, états et cycle de vie propres. Ils conservent les formats et algorithmes natifs. E5 n'est pas un encodeur universel de vidéo, de géométrie ou de tableaux numériques : un composant spécialisé peut extraire une transcription, une description ou une représentation textuelle exploitable avant de solliciter E5. Le recours à E5 est optionnel et déterminé par la tâche.

La collecte de l'état serveur suit la même règle : chaque composant est propriétaire de son état et répond à une demande ciblée avec les informations qu'il détient. Dans le code actuel, `GitExchangeServerProcessor` envoie `CONTEXT_REQUEST` au Scheduler ; le `ContextRequestHandler` existant sollicite les `ComponentProxy` enregistrés et isole les erreurs. Le processeur transforme les réponses en `ServerComponentStateSnapshot`, ajoute les compteurs du Scheduler et publie le rôle v2 `server_context` dans `server-context.json`, avec filiation Issue-first vérifiée, provenance, horodatages, fraîcheur et inconnues explicites. Le protocole historique v1 `server-response.json` reste pris en charge séparément par le contrat et le watcher ; il ne faut pas confondre les deux noms ni les deux chaînes. Limite d'intégration actuelle : le processeur est construit hors Registry et lancé comme tâche applicative sœur dans `tools/run_autonomous_scheduler_openrc_0289.py` ; son statut de composant cellulaire autonome et sa composition dans Scheduler B restent à terminer. Le fichier est un artefact, pas un composant. Aucun agrégateur extérieur ne lit directement les attributs internes des composants.

## Contrats hardware
`src/contracts/hardware.py` définit `missipy.hardware_sample.v1` et `missipy.hardware_cell.v1`, unités, références typées, fraîcheur et statut. `LinuxHardwareCollector` est un composant MissiPy ordinaire piloté par `ComponentProxy` et le Scheduler. Il collecte les mesures matérielles non fournies par eBPF via `os.sysconf` et `sysfs` (charge moyenne CPU (1/5/15 min, pas un pourcentage d'utilisation), nombre de processeurs logiques, fréquence lorsqu'exposée, mémoire physique et libre (la mémoire réellement disponible n'est annoncée que si une source la fournit), températures lorsqu'elles sont exposées), puis conserve les échantillons et cellules en mémoire Python ; aucune cellule de résultat n'est émise automatiquement. Il ne lit pas `/proc` et ne publie pas directement sur EventBus. `KernelTelemetry` est un autre composant ordinaire ; il utilise le binaire système optionnel `bpftrace` pour attacher des tracepoints eBPF de cycle de vie des processus et conserve les événements dans sa mémoire Python, accessibles par requête ciblée via le même contrat `Component` / `ComponentProxy`. Le suivi commence à l'attachement des tracepoints : les processus déjà actifs ne sont pas inventoriés rétroactivement par cette première version. Si `bpftrace` est absent ou non autorisé, son statut `unavailable` est consultable sur demande sans bloquer le Scheduler. Le Scheduler démarre et arrête les deux composants depuis son Registry. Les autres familles de ressources (stockage, réseau, GPU/accélérateurs) restent à raccorder et ne doivent pas être présentées comme collectées tant qu'un producteur effectif n'existe pas.

Les échanges entre ces composants restent exclusivement cellulaires. Une demande de statut, d'inventaire de processus ou de sélection des événements retenus est un `CELL_MESSAGE` adressé à `component:kernel-telemetry` (`KernelTelemetryStatusRequest`, `KernelProcessSnapshotRequest`, `KernelTelemetrySelectionRequest`). Une demande de mesures, d'instantané ou d'historique matériel est adressée à `component:linux-hardware-collector` (`HardwareMetricsRequest`, `HardwareSnapshotRequest`, `HardwareHistoryRequest`). Les sélections sont bornées et non destructives ; les références ne sont acquittées qu'après acceptation explicite du destinataire. Le `ComponentProxy` remet la demande à l'inbox du composant ; la réponse est publiée par `EventBus.reply()` avec la corrélation de la demande. Aucun des deux composants n'appelle directement l'autre. Les diffusions cellulaires sont des notifications sans réponse unique ; une demande avec réponse doit viser un destinataire précis. Ces messages passent par le Scheduler pour admission avant leur publication sur EventBus.

## Observation
EventBus transporte les requêtes/réponses et les lots de résultats explicitement sélectionnés ; les abonnés observent les seuls messages effectivement publiés. Les événements peuvent porter des références `DataHandle` ; le journal de transport Cell Lens conserve les identifiants de blocs, leur taille lorsqu'elle est fournie, ainsi que source, destination et corrélation. Cela permet d'extraire une lecture « données » du même flux cellulaire, sans créer de tunnel séparé et sans prétendre que le FD a été transféré entre processus : `MemfdDataBlock` et `RouteGenerationMemfdConsumer` dupliquent actuellement les FD dans le même processus. Les interactions avec les processus, logiciels et matériels constituent une troisième lecture des états et relations explicitement publiés par les composants, dans la même topologie cellulaire.

Le pont passif ne s'attache jamais aux blocs memfd destinés à un autre
composant. Il journalise les métadonnées `DataHandle` visibles dans
l'événement, mais ne lit ni ne décode l'enveloppe JSON ou les blocs binaires.
Le destinataire réel attache et décode ses propres blocs. Si un résultat
sélectionné doit aussi devenir une cellule visible, son producteur ou un
consommateur explicitement autorisé publie séparément un `CellState`
descriptif ; le pont ne reconstruit pas ce contenu à partir d'un FD qui ne lui
appartient pas.

La représentation VisPy conserve une topologie unique et range ses éléments en trois groupes spatiaux : **processus et applications**, **composants du Scheduler**, **ressources matérielles**. Les événements de processus produits par `KernelTelemetry` sont classés dans la vue processus ; les cellules matérielles sont produites par `LinuxHardwareCollector`. Les deux composants sont déclarés dans le même Registry, démarrés par le même Scheduler et utilisent le même contrat d'abonnement cellulaire. Les cellules de processus sont intégrées à la scène et sélectionnables ; les composants internes, handlers et extensions restent dans le groupe Scheduler ; les cellules CPU/mémoire et autres ressources physiques publiées occupent le groupe matériel. Le collecteur matériel reste un composant logiciel interne, distinct des ressources qu'il décrit. Les groupes ne sont ni des bus ni des graphes séparés : les mêmes messages, relations et références DataHandle traversent la topologie commune.

Les tunnels animés sont désormais limités aux échanges réellement journalisés et à leurs extrémités source/destination. Les destinations `observer:*` ne deviennent pas des nœuds destinataires ; les diffusions sans destinataire unique ne créent aucun fan-out visuel. Les échanges GitHub utilisent le même moteur de liens, sans voie graphique dédiée. Les références DataHandle enrichissent l'échange existant sans créer de seconde ligne. Seules les relations explicites processus/composant sont dessinées comme liens contextuels ; les associations hôte/ressource, la provenance matérielle et les participants de dispatch restent des métadonnées. Les dépendances statiques et intégrations ControlProxy optionnelles ne sont pas présentées comme du trafic actif.

Le pont Cell Lens écrit les événements observés dans un journal append-only ; snapshots/replay et read-models passifs permettent de reconstruire une représentation. `CellLensLinuxRuntimeObserver` est strictement passif : il ne déclenche aucune collecte matérielle ou processus et ne republie aucune cellule. Les faits matériels proviennent exclusivement de `LinuxHardwareCollector`, les événements de processus de `KernelTelemetry`. `passive_supervisor_visual_read_model.py` reste un read model JSON-compatible indépendant du moteur graphique. Le renderer est bien présent dans `tools/visualize_cell_population_vispy.py` et exploite les projections/journaux : caméra Turntable 3D, zoom, orbit, déplacement, sélection des cellules et déclarations, recentrage animé, menu hiérarchique des composants et retour à la pose globale précédente. Son démarrage reste une action de lancement du Cell Lens ; il ne faut pas le confondre avec un renderer automatiquement embarqué dans chaque service Scheduler.

Les écritures métier durables passent par les surfaces SQL autorisées ; EventBus et supervision sont passifs ; les mesures physiques ne définissent pas la capacité logique ; inconnu/périmé ne devient jamais zéro.


## Distinction des représentations

Les diagrammes d'architecture utilisent une palette de maturité logicielle
(raccordé, non raccordé, dormant, à réexaminer, abandonné explicitement,
cible et contrat seul). Cette palette ne doit pas être réutilisée pour dessiner
les cellules dans Cell Lens.

Cell Lens constitue une représentation dynamique séparée, avec une palette
propre aux états cellulaires, aux messages, aux ressources et aux alertes.
Son zoom caméra est une navigation spatiale dans le graphe cellulaire. Il ne
remplace pas le zoom sémantique attendu dans les graphes d'architecture :
vue globale, sélection d'un domaine, ouverture de son sous-graphe détaillé.
Les graphes Graphviz actuels ne fournissent pas encore ce drill-down interactif.


## Stockage local et publication à la demande

Les résultats produits par les composants restent d'abord dans leurs structures
Python locales. Cette règle s'applique aux observations d'exécution de
ComponentProxy, aux événements BPF de KernelTelemetry, aux corrélations de
ComponentCorrelation et aux échantillons de LinuxHardwareCollector. La
collecte peut être continue, mais aucun résultat n'est diffusé à chaque
production, au seuil d'un lot ou à intervalle régulier.

Les requêtes ciblées permettent de sélectionner les éléments les plus récents,
les plus anciens, ceux qui restent en attente, une page après une référence,
ou ceux compris dans une période. Les sélections sont bornées par un nombre
d'éléments et un budget en octets. La lecture est non destructive ; seul un
acquittement explicite après acceptation par le destinataire marque les
références comme transmises sans libérer la mémoire du producteur. Une demande
de libération distincte ne peut viser que des références déjà acquittées. Un
timeout, un refus ou une erreur laisse les éléments en attente. Cette règle
s'applique aussi à EventRecorder : sa reprise après saturation exige une
libération explicite d'enregistrements acquittés, puis un redémarrage explicite
de l'observation. ComponentCorrelation conserve séparément les observations
Python, les événements kernel et les résultats de corrélation ; la libération
d'une source est refusée tant qu'une corrélation qui en dépend n'a pas été
acquittée. Les résultats de corrélation peuvent ensuite être libérés
indépendamment.

Les capacités mémoire sont bornées et la saturation est explicite : aucune
éviction silencieuse des anciens résultats. Un envoi en fin de traitement est
possible uniquement s'il est configuré explicitement, avec destinataire et
budgets définis ; il est désactivé par défaut.

EventBus transporte les demandes/réponses et les résultats structurés
sélectionnés. Les gros contenus restent hors des payloads EventBus et utilisent
les DataHandle et le transport memfd existants. Toute transmission passe par
le Scheduler et son PolicyEngine. Les contrats de sécurité spécifiques aux
artefacts ne sont pas détournés pour les observations internes.

## Observation du trajet mémoire E5 vers Qdrant

Cell Lens enrichit le même journal de transport, sans second observateur ni
nouveau bus. Pour chaque DataHandle effectivement porté par un événement, il
conserve en plus de l'identifiant les métadonnées descriptives déjà présentes
sur le handle : type de stockage, schéma de contenu et zone. Pour les échanges
de mémoire spécialisée, il conserve une liste blanche de références et de
qualifications : opération, `query_ref`, `embedding_ref`,
`memory_space_ref`, portée (`personal`, `project`, `shared`),
`profile_ref`, `specialist_ref`, `memory_type`,
`embedding_space_ref`, et les références projet/scientifique lorsqu'elles
existent.

Ces métadonnées n'autorisent rien. L'objet SQL et
`PostgreSqlSpecialistMemoryScopeAuthorizer` restent les autorités de portée.
Le champ `memory_space_access` complet n'est pas écrit dans le journal.
Aucun payload EventBus, texte de requête, vecteur brut, URI, hash ou descripteur
de fichier n'est persisté par cette observation.

Lorsque l'appelant transmet à l'adaptateur E5 la projection publique
`SpecialistMemorySpace.point_metadata_for(profile)`, son état `CellState`
reprend cette identité et le même `query_ref`. Le message Qdrant expose ce
`query_ref` dans les métadonnées de transport ; sa requête réelle conserve
son propre `correlation_id` EventBus pour relier demande et réponse. Cette
association dépend donc du composant appelant : elle ne crée pas implicitement
un nouveau workflow spécialiste. Ces identifiants ont des rôles distincts : le premier
relie sémantiquement l'étape E5 à l'étape Qdrant, le second corrèle un échange
de transport précis.

Dans le raccordement actuel, le vecteur float32 E5 est effectivement placé
dans un DataHandle/memfd et envoyé au composant Qdrant par
`CELL_MESSAGE`. Le résultat de rappel est également retourné par DataHandle.
Cell Lens peut donc montrer le type de bloc, sa zone
(`specialist-memory-vector` ou `qdrant-memory-result`), son destinataire,
l'opération Qdrant, la portée et le profil E5. L'état E5 apparaît comme une
cellule d'observation reliée au même `query_ref`.

**Limite à ne pas masquer :** l'appel actuel à
`LoveOpenVinoE5AsyncQueryEmbedder.embed_query()` exécute le pipeline injecté
dans le processus appelant. Le texte d'entrée ne traverse pas encore une
requête cellulaire ni un DataHandle vers un composant d'inférence. La vue ne
doit donc pas dessiner de faux transfert memfd du texte vers OpenVINO. Le
raccordement d'une capacité d'inférence cellulaire unique, réutilisant le
pipeline E5 et `BackendRegistry` existants, reste nécessaire pour rendre ce
trajet texte UTF-8 observable comme transport réel.


## Accès cellulaire aux modèles génératifs

Chaque modèle génératif activé dans config/language_models.ini possède un
LLMAccessComponent global, enregistré comme racine du Registry canonique
de Scheduler B et doté de son propre ComponentProxy. Il ne devient pas un
enfant du spécialiste qui l'utilise : plusieurs spécialistes pourront ainsi
consommer le même modèle sans posséder son runtime.

Le composant réutilise InferenceAdapter, BackendRegistry et le runtime
configuré. Il reçoit uniquement des références de composants explicitement
autorisés. Le prompt UTF-8 traverse CELL_MESSAGE avec un DataHandle/memfd
dédié ; le résultat texte revient dans un autre DataHandle, accompagné de
son modèle, sa révision, son backend, ses digests et son statut de
qualification. Le composant ne persiste pas le résultat et ne décide ni de
sa validité scientifique ni de l'admission.

Le SDF est composé comme spécialiste racine par la Gare ; il possède ses
deux composants Love et doit posséder son composant E5 standard dédié. Il
conserve uniquement des clients cellulaires vers le service LLM global et le
service Qdrant global ; il n'appelle directement aucun runtime/service. La
hiérarchie reflète ces portées : les composants Love et E5 sont enfants du
SDF ; les LLMAccessComponent et Qdrant sont des racines globales de Scheduler B.

Le premier profil génératif configuré est model:qwen3-1.7b-int4-ov,
backend OpenVINO GenAI, révision locale local-installation-unpinned, qualification
experimental. Le chargement du répertoire et la production d'une chaîne ne
constituent pas une qualification métier : le SDF refuse ce modèle par défaut
et exige un appel qui autorise explicitement l'usage expérimental. Le modèle
ne doit pas encore être présenté comme backend de production qualifié.

Cette tranche fournit la frontière cellulaire LLM et son raccord de client au
SDF ; elle ne met pas en place le SDFResearchGateway comme service, car ce
nom désigne seulement le port interne du moteur pur. Le composant racine SDF
n'implémente pas encore ce port et ne déclenche pas
SDFResearchSpecialist.analyze() : le statut source reste
`sdf_gateway_not_composed`. L'accès via un composant E5 dédié au SDF,
l'appel Qdrant global avec binding réel et l'usage de ces capacités dans
l'analyse restent des étapes distinctes. E5 reste une opération d'embedding,
pas un backend de génération.
