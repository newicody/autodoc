# Transport Git des artefacts Copilot–serveur

## Principe

Les échanges de cadrage sont asynchrones et passent par des artefacts versionnés
dans le dépôt de gestion `newicody/projects`. GitHub Actions est le pont entre
les Issues, Copilot et le dépôt Git ; MissiPy ne communique pas directement
avec une session Copilot. Le composant `GitExchangeComponent`, intégré au
Scheduler B canonique, interroge périodiquement l'arbre Git et traite les
artefacts découverts.

L'Issue racine porte la hiérarchie durable des demandes et des travaux. Les Issues
de réponse et de travail sont des enfants vérifiés de cette racine. ProjectV2 est
le support de gestion du projet : il organise les Issues, leurs colonnes et leur
statut de travail. Son identifiant est une configuration explicite du composant.
Le déplacement d'un élément entre colonnes change son statut et donc son contexte.
Poubelle détecte périodiquement ces changements par lecture GraphQL, sans
webhook, puis les conserve dans l'historique SQL et publie une nouvelle étape dans
la section d'activité gérée de l'Issue racine. Ce changement de contexte ne vaut
jamais admission ni autorisation d'exécution.

Le parcours nominal v2 est :

1. une Issue initiale est créée dans la hiérarchie GitHub ;
2. GitHub Actions demande à Copilot le premier avis et publie
   `copilot-initial.json` dans Git ;
3. Git Exchange détecte cet artefact, collecte à la demande les états des
   composants MissiPy via les interfaces cellulaires existantes, puis crée ou
   retrouve une nouvelle Issue de réponse serveur, enfant directe de l'Issue
   racine ;
4. MissiPy publie `server-context.json` (rôle v2 `server_context`) avec les
   références de la racine, de l'Issue source et de la nouvelle Issue de
   réponse ;
5. la publication Git déclenche GitHub Actions, qui relit le contexte exact et
   l'Issue de réponse. Copilot affine l'orientation initiale en fonction de
   l'activité réelle du serveur et publie un candidat non autoritatif ;
6. Git Exchange récupère le candidat, vérifie son contexte et sa filiation,
   puis publie l'artefact canonique append-only `copilot-orientation.json`.
   Au scan suivant, il relit cet artefact et son `server_context` exact, puis
   transmet une requête d'intake typée à Poubelle par `CELL_MESSAGE`.
   Poubelle vérifie l'Issue humaine et la filiation GitHub, persiste le snapshot
   et l'intake dans PostgreSQL avec readback, puis émet l'invocation typée
   `sdf.intake.invoke` au SDF pour l'analyse scientifique pré-admission.

Aucun webhook entrant, endpoint HTTP ou secret HMAC n'intervient dans ce parcours.
La réconciliation ProjectV2 est un polling périodique indépendant du polling des
artefacts Git : elle observe les changements de statut, sans faire d'une transition
un ordre d'exécution Scheduler.

## Chemins canoniques

Pour une Issue source et un cycle :

- premier avis Copilot v1 :
  `autodoc/exchanges/issues/<source>/cycles/<cycle>/copilot-initial.json` ;
- contexte serveur v2 :
  `autodoc/exchanges/issues/<root>/cycles/<cycle>/sources/<source>/server-context.json` ;
- candidat Copilot non autoritatif :
  `autodoc/exchange-candidates/copilot-orientation/issues/<root>/cycles/<cycle>/sources/<source>/candidate.json` ;
- orientation canonique v2 :
  `autodoc/exchanges/issues/<root>/cycles/<cycle>/sources/<source>/copilot-orientation.json`.

Les chemins v2 sont root-scoped. L'Issue source peut être la racine ou une
Issue enfant. L'Issue de réponse serveur est une nouvelle Issue enfant directe
de la racine, même lorsque l'Issue source est déjà une sous-Issue.

Les enveloppes v2 portent le dépôt, les références distinctes de la racine, de
la source et du résultat, le cycle, le rôle, l'horodatage, le payload, son
digest SHA-256, le chemin canonique, les références/digests de prédécesseur et
une preuve structurelle de filiation. La filiation est aussi revérifiée par
lecture GitHub avant publication et avant persistance.

## Premier avis — producteur existant

Le workflow source
`templates/github/projects-repository/.github/workflows/autodoc-controlled-research.yml`
réagit à `issues.opened` dans `newicody/projects`, en excluant explicitement
les Issues de réponse MissiPy (titre `[MissiPy]` ou marqueur
`autodoc:server-result:`) pour éviter une nouvelle demande initiale en boucle.
Pour une Issue de recherche, il construit la demande, demande le premier avis
Copilot et publie
`copilot-initial.json` avec `AUTODOC_EXCHANGE_GIT_TOKEN`. Cet artefact décrit
l'objectif, le résultat attendu, les représentations, les données, analyses,
visualisations, preuves et livrables envisagés. Il reste consultatif et ne
déclenche aucun calcul.

## Détection, collecte et Issue de réponse serveur

Le watcher Git examine l'arbre de la branche configurée à intervalle régulier
(30 secondes par défaut). Cette scrutation porte uniquement sur l'index Git ;
elle ne constitue pas une interrogation périodique de tous les composants.
La collecte des états intervient lorsqu'un nouvel artefact initial est
détecté.

Le processeur du composant Git Exchange :

1. lit les compteurs et l'activité exposés par le Scheduler ;
2. demande les contextes aux composants propriétaires via
   `EventType.CONTEXT_REQUEST` et le `ContextRequestHandler` déjà enregistré ;
3. construit des `ServerComponentStateSnapshot` avec états, disponibilité,
   fraîcheur, communication, capacités, réservations, interfaces, statistiques,
   représentations, données disponibles/manquantes, contraintes et erreurs ;
4. conserve les valeurs inconnues, partielles et leur provenance ; une capacité
   déclarée ne devient pas automatiquement une ressource disponible ;
5. construit le contenu de l'Issue de réponse serveur ;
6. crée ou retrouve cette Issue de manière idempotente et la rattache à l'Issue
   racine par l'API GitHub des sous-Issues ;
7. publie ensuite le contexte serveur v2 dans Git.

L'Issue de réponse est le livrable humain de la collecte. Elle décrit la
disponibilité, l'activité en cours, l'architecture et les interfaces exposées,
les possibilités, les limites et les inconnues. Elle ne remplace jamais
l'Issue initiale et ne se réduit pas à une mise à jour du corps de l'Issue
racine.

Le marqueur `autodoc:server-result:<24 hex>` est déterministe pour le dépôt,
la racine, la source, le cycle et le digest de l'artefact initial. Une reprise
retrouve l'Issue, vérifie son parent et réutilise cette identité au lieu de
créer un doublon. Le marqueur ne remplace pas la vérification de parentage.

Le payload de `server_context` conserve notamment l'artefact initial et son
digest, le numéro/URL/marqueur de l'Issue de réponse, les instantanés des
composants, l'évaluation du cadrage scientifique et les limites d'autorité.
L'Issue et l'artefact décrivent le même retour serveur ; l'artefact Git est la
référence structurée consommée par Actions.

## Réponse Copilot et orientation affinée

Le workflow
`templates/github/projects-repository/.github/workflows/autodoc-copilot-orientation.yml`
se déclenche sur la publication Git de `server-context.json`. Il récupère
l'enveloppe v2 exacte, puis relit l'Issue de réponse serveur référencée par
`result_issue_ref`. Il transmet les deux à Copilot.

Copilot confronte la demande initiale à l'activité réellement observée et
précise :

- la formulation du problème, l'axe de recherche et la forme de solution ;
- l'architecture et les responsabilités des composants ;
- les laboratoires candidats, sans les présenter comme affectés ou disponibles ;
- les rôles spécialistes et les capacités nécessaires ;
- les interactions, livrables, critères de réussite, alternatives et inconnues.

Le candidat est publié sous
`autodoc/exchange-candidates/copilot-orientation/`. Il reste non fiable,
consultatif et non autoritatif. Le workflow interdit les outils de lecture,
d'écriture, de shell, d'URL et de mémoire ; Copilot ne peut ni modifier le
dépôt ni lancer un travail.

Le cycle accepte une seule réponse canonique pour un `server_context` donné.
L'absence de candidat ne produit aucune invocation : le watcher continue ses
scans et attend une publication ultérieure. Une réponse tardive reste recevable
tant qu'elle référence exactement le même `server_context` immuable et que la
filiation GitHub est toujours vérifiée. Une répétition identique est un rejeu
sans nouveau commit ni nouvel intake. Le workflow refuse de remplacer un
`candidate.json` déjà présent ; au niveau de l'artefact canonique, un digest
différent sur le même chemin append-only est une collision rejetée. Une
orientation contradictoire ne remplace donc jamais la réponse acceptée : elle
doit être reformulée dans un nouveau cycle/contexte, qui conserve le lien avec
l'historique précédent.

Au scan suivant, Git Exchange récupère le candidat et vérifie :

- le dépôt, le rôle, le chemin et le schéma strict du candidat ;
- le digest et la référence exacte du `server_context` ;
- l'identité de la racine, de l'Issue source, de l'Issue de réponse et du cycle ;
- le parentage réel de l'Issue de réponse par lecture GitHub.

Le processeur publie alors l'artefact canonique append-only
`copilot-orientation.json`. Au scan ultérieur, le watcher relit cet artefact et
son prédécesseur `server_context`, puis transmet les deux à Poubelle par une
requête cellulaire `poubelle.intake.prepare`. La référence de requête est
déterministe à partir du type de candidat, de la référence d'artefact et de son
digest. Le SHA du commit observé est conservé comme provenance, mais ne participe
pas à l'identité : la tête de branche peut avancer entre deux scans du même
artefact immuable. Poubelle réutilise également le commit de première observation
déjà conservé dans le snapshot SQL lors d'un rejeu, afin de préserver son identité
durable.

Poubelle est le propriétaire de l'intake. Elle vérifie les références et la
filiation GitHub, relit l'Issue humaine exacte, refuse tout changement par
rapport à `request_artifact_ref`, puis conserve le snapshot Issue-first et les
objets d'intake dans l'autorité PostgreSQL existante. Les écritures ne sont
considérées acquises qu'après readback du snapshot, des révisions et des
références d'invocation. Poubelle retourne à GitExchange un reçu corrélé qui
confirme l'intake durable ; ce reçu ne constitue ni un rapport au Scheduler ni
une décision scientifique.

Après ce readback, Poubelle émet le message cellulaire typé
`sdf.intake.invoke` au composant SDF. Le SDF n'accepte pas de candidature
GitExchange directe : il vérifie que l'émetteur est Poubelle, relit
l'invocation durable et son Issue humaine autoritative, puis engage son analyse
scientifique initiale pré-admission. L'orientation Copilot demeure un indice
consultatif que le SDF peut retenir, nuancer ou contredire.

Aucun message de proposition ou de rapport séparé n'est envoyé au Scheduler.
Le Scheduler B fournit le transport cellulaire canonique et conserve ses
autorités d'admission, de réservation et d'exécution pour les tâches
ultérieures. La réception du candidat, le readback Poubelle et le démarrage de
l'analyse initiale SDF ne valent pas admission Scheduler.

## Composition runtime

`GitExchangeComponent` est enregistré dans la composition canonique
`build_autonomous_scheduler()`. Il utilise le watcher périodique, le
`GitExchangeServerProcessor`, les callbacks d'intake et les interfaces
cellulaires existantes. Il ne crée ni serveur HTTP, ni webhook, ni watcher
autonome en parallèle, ni manager, ni Scheduler supplémentaire.

La collecte des contextes utilise le `ContextRequestHandler` existant et les
composants propriétaires. GitExchange ne possède pas l'intake SQL :
`PoubelleIntakeProcessor` réutilise `PostgreSqlCellClient` et le composant
PostgreSQL pour les écritures, readbacks et reprises. Aucune connexion SQL
directe ni nouvelle couche de stockage n'est introduite. Le builder canonique
compose les composants existants dans le Scheduler B ; les observations Cell
Lens restent passives.

ProjectV2 est le tableau de gestion du projet, et non une simple décoration du
snapshot. Ses colonnes peuvent être gérées manuellement ou automatiquement selon
le processus de l'opérateur. Le composant observe périodiquement les changements
du champ `Status`, conserve chaque transition dans l'historique SQL append-only
et publie les 100 étapes les plus récentes dans la section d'activité de l'Issue
racine. L'historique SQL append-only conserve l'intégralité des transitions.
Le tableau et ses statuts orientent le contexte de travail, mais ne constituent
pas une autorisation d'admission ou d'exécution.

## Compatibilité historique

La surveillance ProjectV2 requiert le node ID du tableau dans
`AUTODOC_EXCHANGE_PROJECT_V2_ID` et le node ID exact du champ `Status` dans
`AUTODOC_EXCHANGE_PROJECT_V2_STATUS_FIELD_ID`. Le composant lit ce champ et les
éléments Issue du tableau, résout chaque Issue vers sa racine GitHub, compare
son état avec les observations persistées sous la référence de contexte de cette
racine, puis republie l'historique des étapes de statut sur cette Issue racine. Les Issues hors du
dépôt configuré, les items sans Issue et les items sans statut sont ignorés.
La pagination est bornée et les erreurs transitoires sont isolées du Scheduler.

Les cycles v1 restent lisibles :

- `copilot-initial.json` → `server-response.json` →
  `copilot-refined.json` ;
- `copilot-initial.json` → `copilot-server-plan.json`.

Le watcher et les récepteurs conservent ces chemins historiques. Ils ne
définissent pas le nouveau parcours v2, qui utilise explicitement
`server_context` puis `copilot_orientation`. Les artefacts v1 ne doivent pas
être confondus avec les enveloppes v2 root-scoped.

## Intégrité, identité et permissions

Le transport Git assure la traçabilité et l'intégrité par digest ; il ne
constitue pas une preuve d'identité du producteur. Les artefacts Copilot
restent non fiables et non autoritatifs. Le modèle cible de signature et de
permissions demeure distinct du transport :

- chaque artefact Copilot entrant devrait porter une preuve de signature liée
  à une clé publique ;
- une empreinte de clé devrait être associée localement à un principal
  Autodoc, puis à zéro ou plusieurs groupes ;
- les permissions effectives devraient être évaluées pour l'action précise
  (soumission initiale, consultation, préparation, orientation, admission,
  exécution) ;
- l'absence d'association, une association désactivée ou une permission
  absente devrait entraîner un refus par défaut ;
- XKMS peut contribuer à la découverte ou à la résolution de clés publiques,
  mais ne constitue ni une autorité de permissions ni une preuve de possession
  de la clé privée.

**État d'implémentation :** les contrats de sécurité et de permissions peuvent
exister séparément, mais la vérification cryptographique concrète n'est pas
raccordée au watcher ni au récepteur. Le parcours v2 vérifie les schémas,
digests, références et parentages GitHub ; il ne doit pas être présenté comme
une authentification cryptographique Copilot déjà active. La vérification de
signature et la réévaluation des permissions restent à raccorder avant de
considérer l'identité du producteur comme prouvée.

## Permissions d'exploitation

Le compte GitHub CLI du service doit pouvoir lire l'arbre Git, publier les
artefacts et créer/rattacher les Issues enfants dans `newicody/projects`.
Le workflow d'orientation utilise le jeton Actions pour lire les Issues et le
secret `AUTODOC_EXCHANGE_GIT_TOKEN` pour publier le candidat dans Git. Aucun
secret ou jeton n'est versionné.

Le bundle de workflows est maintenu dans
`templates/github/projects-repository/` et son installation dans
`newicody/projects` reste une opération explicite. Le code présent dans
Autodoc ne prouve pas, à lui seul, que le workflow est déjà déployé dans le
dépôt Projects.

## Préparation anticipée et chemin de données

Une éventuelle préparation anticipée reste opportuniste, bornée et non
autoritative. Elle peut réutiliser les contrats et adaptateurs existants :

- PostgreSQL reste l'autorité durable ;
- Qdrant reste une projection vectorielle de rappel, réhydratable depuis SQL ;
- OpenVINO exécute les modèles et produit notamment les embeddings E5 ;
- RAM, NVMe et memfd/DataHandle restent utilisés selon les chemins de données
  existants.

Une ressource préparée n'est ni une admission ni une autorisation d'exécution.
À réception de l'orientation, le Scheduler réévalue le besoin réel et décide
de réutiliser, compléter ou libérer cette préparation. Aucun transport ou
orchestrateur supplémentaire n'est introduit.


## Délégation locale — LocalProcess comme service partagé

Les appels GitHub de GitExchange passent par `LocalProcessComponent`, mais
GitExchange n'en est pas l'unique client. D'autres composants peuvent appeler
le même service avec leur façade cellulaire, dès lors que leur référence figure
dans `allowed_caller_component_refs`. Le parent hiérarchique de
LocalProcess décrit son placement/ownership et ne constitue pas une ACL
d'appelants. Les opérations restent bornées par les contrats allowlistés de
`LocalProcessRequest` ; l'accès partagé n'autorise jamais une commande shell
ou un exécutable arbitraire.


## Snapshot durable de la demande humaine source

Pour le parcours v2, le publisher `server_context` conserve dans sa section
`request` la référence `request_artifact_ref` construite à partir de la
première Issue autoritative. À réception de `copilot_orientation`,
Poubelle relit l'Issue source par l'opération REST allowlistée de
`LocalProcessComponent`. Il vérifie le dépôt, le numéro, la nature Issue
(et non Pull Request), l'URL canonique et recalcule la référence avec le même
algorithme que le constructeur de la demande initiale. Si le titre, le corps
ou la révision GitHub ont changé depuis cette demande, l'intake échoue fermé :
il ne remplace pas la demande initiale par son état courant.

Le contenu de l'Issue est ensuite sérialisé canoniquement et stocké dans le CAS
existant par `PostgreSqlCellClient`, `CELL_MESSAGE` et un `DataHandle`
memfd. Le descripteur SQL porte dépôt, Issue, demande initiale, horodatage,
digest et taille ; le readback relit les octets CAS et vérifie leur digest et
leur taille. Le snapshot de projet référence ce descripteur sous
`proposal.authoritative_source_issue`. L'orientation Copilot reste une
proposition consultative distincte ; ni le contenu initial ni l'orientation
ne créent une admission ou une autorisation d'exécution.

Le snapshot est ensuite complété par le paquet Love décrit dans la section
suivante : l'intake construit et persiste, à partir de la demande humaine, un
`LoveStudyRequest`, un `SpecialistTaskRequest` et une
`LaboratoryVisitRequest`. Ces objets restent propositionnels : la tâche
demande une soumission ultérieure au Scheduler sans intégrer sa décision, et
la visite est marquée `proposal_only=true`. Cette étape ne vaut ni admission,
ni réservation, ni visite exécutée, ni travail spécialiste. Les anciennes
publications `server_context` sans `request_artifact_ref` ne satisfont pas ce
contrat d'intake.


## Création du paquet Love depuis la demande GitHub humaine

À la réception de l'orientation v2, Poubelle relit l'Issue source par
l'opération REST allowlistée de LocalProcess et vérifie qu'elle correspond
toujours exactement à la référence `request_artifact_ref` construite au
démarrage du cycle. L'Issue source doit utiliser le formulaire de recherche :
`Question ou objectif` et `Résultat attendu` sont obligatoires,
`Paramètres et précisions` est facultatif, et `Niveau de contexte` doit
être l'une des valeurs `Complet`, `Condensé` ou `Minimal`.

Le contenu humain, et non le texte proposé par Copilot, construit le
`LoveStudyRequest`. Les critères de réussite viennent de « Résultat attendu » ;
les contraintes viennent uniquement des précisions de l'Issue. L'orientation
Copilot reste une pièce consultative distincte et ne remplace aucun de ces
champs. Le composant utilise le `base_revision_ref` déjà fourni par la
configuration Love installée, vérifie que la révision parent est acceptée dans
PostgreSQL, puis construit le paquet d'étude, la première
`SpecialistTaskRequest` et la `LaboratoryVisitRequest` avec leurs références
stables.

Le paquet utilise actuellement `GitHubResearchLoveIntakePersistence` et
l'autorité PostgreSQL existante : corps source dans le CAS par DataHandle/memfd,
contrats typés dans l'objet/révision append-only, contrôles de rejeu et readback
du digest/de la taille. Poubelle conserve l'identité de l'intake et transmet au
SDF uniquement la commande d'invocation durable prévue par son contrat ; aucun
`SCHEDULER_RESEARCH_PROPOSAL` ni rapport séparé n'est soumis au Scheduler.
Cette forme Love reste la compatibilité technique du code actuel, mais n'est
pas la cible du premier parcours Gare/SDF : sa simplification vers un intake
de recherche générique appartient aux étapes suivantes. Aucune admission,
réservation, visite ni exécution spécialiste n'est créée à cette étape.
