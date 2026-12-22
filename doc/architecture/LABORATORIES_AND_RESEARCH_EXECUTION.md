# Laboratoires spécialisés et exécution des recherches

## Statut et périmètre

Ce document consolide les contrats et règles déjà présents dans MissiPy et fixe une organisation cible pour les laboratoires spécialisés. Il distingue les mécanismes déjà implémentés des raccordements encore à réaliser. La présence d'un logiciel, d'un contrat ou d'un adaptateur ne prouve ni son installation ni sa disponibilité opérationnelle.

Le principe directeur est simple : **un Scheduler canonique, plusieurs laboratoires spécialisés, des fournisseurs d'exécution adaptés à chaque logiciel**. Un laboratoire n'est ni un Scheduler, ni un gestionnaire de processus, ni un bus. L'ordre de livraison est fixé par [le plan de mise en service fonctionnelle et d'extension](FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md) : un seul parcours réel et un seul provider en phase 1, puis extension progressive en phase 2.

## Périmètre de développement SDF

L'audit source détaillé est dans [SDF_SPECIALIST_WIRING_AUDIT_0297.md](../history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md). Les composants `ConfiguredLaboratoryComponent` exposent actuellement des métadonnées et probes ; leur état est `not_connected` / `not_configured`, sans exécution de visite. Le seul spécialiste à terminer est SDF (`research-scientist:sdf`), sans ajouter un onzième handler au bootstrap groupé de dix. Ses contrats décrivent une instruction pré-admission ; le runner READY existant est post-admission et ne sert donc pas de point d'appel. Le SDF doit recevoir une commande Scheduler typée et autorisée issue de l'intake vérifié, pas l'événement Copilot proposal-only. Le hook pré-admission détenu par Scheduler B, le gateway et ses consommateurs cellulaires, le moteur d'évaluation, la persistance/readback et la reprise restent à raccorder. L'échange Copilot déjà fonctionnel reste inchangé. Le plan SDF détaillé reste [SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md](SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md) ; l'ordre de livraison est celui du plan de mise en service fonctionnelle et d'extension.

## 0. Identité du projet de recherche dans GitHub

### 0.1 Identité durable et rôles des Issues

L'identité durable est le couple `repository + root_issue_ref`. L'Issue
racine représente le projet dans `newicody/projects`. Elle reste stable entre
les cycles. ProjectV2 est une projection facultative de pilotage et de
métadonnées ; son identifiant ne participe pas à l'identité du projet.

Les rôles doivent rester distincts :

- **Issue racine** : identité durable et objectif global du projet ;
- **Issue source** : Issue dans laquelle le cycle ou l'échange courant est
  engagé ; elle peut être la racine ou une Issue enfant ;
- **Issue résultat** : Issue qui porte la réponse ou le résultat d'une étape ;
- **Issue enfant de travail** : fil explicitement rattaché à la racine, utilisé
  pour les échanges détaillés d'un cycle ou d'un axe de recherche.

Une Issue résultat historique n'est pas considérée comme enfant par simple
convention ou proximité de numérotation : sa relation GitHub doit être
retrouvée et vérifiée.

Le snapshot durable `ResearchProjectSnapshot` est actuellement en schéma v3.
Il conserve séparément `root_issue_ref`, `source_issue_ref` et
`result_issue_ref`. L'identité `research-project:` est calculée à partir du
dépôt et de l'Issue racine ; `project_id` et `cycle_ref` peuvent être
absents. La continuité des cycles est portée par les révisions SQL et leur
référence parent, pas par ProjectV2.

### 0.2 État vérifié du transport Git Exchange

Le contrat de transport `git_artifact_exchange_envelope.v1` n'a pas encore
été aligné sur cette identité à trois rôles. Son enveloppe porte
`repository`, un seul `issue_number`, `cycle_ordinal`, le rôle, les
digests et la référence du prédécesseur. Le chemin canonique est construit
comme :

```text
autodoc/exchanges/issues/<issue_number>/cycles/<cycle>/<artifact>.json
```

Dans le flux actuel, ce numéro est celui de l'Issue source. Le snapshot
durable vérifie lui aussi les références des artefacts initial et Copilot
sous le numéro de `source_issue_ref`. Il ne faut donc pas présenter le
rangement actuel comme déjà raciné explicitement sur l'Issue racine.

Le contrat `GitHubIssueProjectLineage` distingue bien racine, source et
résultat et conserve une liste d'Issues vérifiées. Cependant, cette liste
n'exprime pas les arêtes parent-enfant. L'intake compare le dépôt, le cycle,
l'Issue source et l'Issue résultat avec l'enveloppe et le payload ; il ne
reconstruit pas lui-même la relation d'ascendance entre racine et source.
La résolution de filiation doit donc être une preuve explicite et vérifiable,
pas seulement une appartenance à une liste d'Issues.

Le processeur historique publie actuellement une Issue résultat à partir de
l'Issue source de l'enveloppe. Le publisher relit cette Issue comme parent,
cherche ses enfants et y rattache le résultat. Cela convient lorsque la
source est elle-même la racine ; si la source est déjà une Issue enfant, le
résultat risque d'être rattaché sous cette enfant plutôt que directement sous
la racine canonique. Le chemin de publication doit être corrigé pour résoudre
la racine et vérifier la relation source/résultat avant toute mutation.

### 0.3 Contrat normatif de filiation et enveloppe Git Exchange v2

La migration du transport doit rendre l'identité racine/source/résultat explicite
dans chaque artefact. Le schéma cible est
`missipy.github.git_artifact_exchange_envelope.v2`. Il ne remplace pas
l'identité durable `repository + root_issue_ref` et ne crée aucune nouvelle
autorité de projet : il transporte les références nécessaires à leur
vérification.

#### Identité et champs de l'enveloppe v2

L'enveloppe v2 porte au minimum :

- `schema` : identifiant exact du schéma v2 ;
- `repository` : dépôt canonique `owner/name`, commun aux trois Issues dans
  cette première version du contrat ;
- `root_issue_ref` : Issue racine, obligatoire et stable pour tous les cycles ;
- `source_issue_ref` : Issue qui porte l'échange courant, obligatoire ; elle
  peut être la racine ou une descendante vérifiée ;
- `result_issue_ref` : Issue résultat, nullable uniquement tant qu'elle n'a
  pas encore été créée ; lorsqu'elle existe, elle est obligatoirement une
  enfant directe de la racine ;
- `cycle_ordinal` : ordinal strictement positif du cycle du projet ;
- `role`, `producer`, `created_at`, `payload`, `payload_digest`,
  `artifact_path`, `artifact_ref`, `predecessor_ref` et
  `predecessor_digest` : métadonnées et liaison append-only de l'artefact ;
- `lineage_proof` : preuve observée de filiation décrite ci-dessous ;
- les invariants de transport `git_commit_push`, `append_only=true`,
  `github_actions_artifact_is_transport=false`,
  `direct_copilot_server_call=false` et
  `execution_authorized=false).

Les références d'Issue utilisent le format canonique déjà adopté :
`github-frame:<owner>/<repo>/issues/<number>`. Le `project_ref` reste
dérivable de `repository + root_issue_ref` par
`github_issue_project_lineage_0288.project_ref` ; il n'est pas une seconde
identité mutable. ProjectV2 demeure une liaison de contrôle facultative.

Le champ ambigu v1 `issue_number` n'est pas reconduit dans v2. Le numéro
source est extrait de `source_issue_ref`, le numéro racine de
`root_issue_ref`, et le numéro résultat de `result_issue_ref`. Aucun
consommateur ne doit interpréter un numéro isolé comme l'identité du projet.
Le payload métier ne doit pas contredire les références d'enveloppe ; à terme,
les champs redondants comme `server_issue_number` seront supprimés au profit
de `result_issue_ref`.

#### Preuve parent-enfant

`lineage_proof` est une observation structurée, pas une déclaration
auto-certifiée. Elle contient :

- `schema = missipy.github.issue_lineage_proof.v1` ;
- `verified_at`, horodatage UTC de la vérification ;
- `source_ancestry`, liste ordonnée d'arêtes directes allant de la racine
  vers la source ; elle est vide si source et racine sont identiques ;
- `result_parent`, arête directe racine → résultat, absente tant que le
  résultat n'existe pas.

Chaque arête porte `parent_issue_ref`, `child_issue_ref`,
`verification_endpoint` et `observed_at`. La preuve est produite à partir
de l'API REST GitHub Sub-Issues : pour chaque enfant, l'appel
`GET /repos/{owner}/{repo}/issues/{issue_number}/parent` doit retourner
l'Issue parent attendue. La chaîne complète de la source est vérifiée arête
par arête ; la seule présence de la racine, de la source et du résultat dans
une liste d'Issues ne constitue jamais une preuve d'ascendance.

Le résolveur vérifie aussi l'existence et l'identité de chaque Issue dans le
dépôt attendu. Une réponse API ambiguë, une erreur d'accès, une Issue
transférée, une relation absente ou une arête qui ne correspond pas à la
chaîne annoncée rend la filiation non vérifiée : l'artefact est refusé pour
l'intake et aucune publication ou mutation GitHub ne doit être tentée. Une
relation `relates_to`, une dépendance, un lien Markdown, une appartenance à
ProjectV2, un label ou une proximité de numéros ne remplace jamais une
relation Sub-Issue.

La racine est l'ancre métier déclarée du projet. Pour la résoudre depuis une
source, le serveur remonte les parents directs jusqu'à la racine candidate,
détecte les cycles et limite la profondeur ; la chaîne doit aboutir à la
racine retenue sans saut. Le serveur ne fait confiance ni à la preuve incluse
par Copilot ni à celle d'un producteur externe : il relit les relations auprès
de GitHub avant de publier ou de persister la lignée. Pour le résultat, la
règle est plus stricte : son parent direct doit être exactement
`root_issue_ref`, même lorsque la source est une Issue enfant plus profonde.

La preuve observée est conservée dans l'enveloppe et couverte par le commit
Git qui transporte l'artefact. Cette conservation assure la traçabilité, mais
ne transforme pas le commit en preuve cryptographique de la relation GitHub :
la vérification live par le serveur reste obligatoire aux frontières de
publication et d'intake.

#### Chemins v2 et compatibilité

Les nouveaux artefacts sont rangés sous la racine, tout en séparant les
échanges provenant de sources différentes :

```text
autodoc/exchanges/issues/<root_issue_number>/cycles/<cycle_ordinal>/
  sources/<source_issue_number>/<artifact>.json
```

Le chemin et `artifact_ref` sont canoniques et calculés à partir des
références d'enveloppe validées. Le résultat ne déplace pas l'identité du
chemin : il est une référence de filiation, pas un nouveau répertoire
d'échange. Les chemins v1 restent lisibles en mode compatibilité :

```text
autodoc/exchanges/issues/<source_issue_number>/cycles/<cycle_ordinal>/<artifact>.json
```

Un artefact v1 est toujours interprété selon sa sémantique historique :
`issue_number` désigne la source. Pour l'associer à un projet racine, le
serveur doit résoudre une lignée GitHub actuelle et la comparer au snapshot
durable lorsqu'il existe ; il ne déduit jamais la racine depuis le chemin.
Les écritures nouvelles utilisent exclusivement v2. Aucun artefact historique
n'est réécrit ou déplacé automatiquement, et une lecture v1 ne vaut pas
validation d'une filiation qui n'était pas enregistrée à l'époque.

#### Règles de validation communes

1. Toutes les références doivent être syntaxiquement valides, appartenir au
   dépôt déclaré et correspondre à des Issues existantes.
2. La racine, la source et le résultat sont des rôles distincts ; source peut
   être racine, résultat ne peut pas être racine ni source.
3. La chaîne source → racine doit être complète, directe arête par arête,
   acyclique et limitée en profondeur.
4. Si le résultat est présent, son parent direct est la racine ; aucun
   rattachement sous la source ou sous une autre enfant n'est accepté.
5. Le numéro racine du chemin v2 doit correspondre à
   `root_issue_ref`, le numéro source au segment `sources/`, et le cycle,
   le rôle et le nom de fichier doivent correspondre à l'enveloppe.
6. Les digests sont SHA-256 du payload canonique ; chaque prédécesseur doit
   référencer l'artefact attendu et son digest exact dans le même dépôt,
   projet et cycle.
7. Le même couple dépôt/racine/cycle/source ne peut pas porter deux contenus
   différents pour un même rôle. Les réémissions identiques sont idempotentes ;
   les conflits sont rejetés.
8. Le watcher reste un transporteur et validateur de format. Le serveur
   résout la filiation ; l'intake contrôle la cohérence durable ; seul le
   Scheduler conserve l'admission et l'autorité d'exécution.

Le contrat Python v2, ses constructeurs et ses validateurs purs sont
implémentés. Le publisher serveur produit `server_context` v2. Le workflow
produit une orientation intermédiaire depuis ce contexte et dépose un candidat
de transport non autoritatif dans `autodoc/exchange-candidates/`. Le watcher
le transmet au processeur serveur ; le publisher d'orientation recharge le
`server_context` canonique, compare référence et digest, relit la filiation
GitHub en direct et reconstruit l'enveloppe `copilot_orientation` v2 avant
publication append-only. Le candidat ne contient aucune preuve de filiation
faisant autorité. Le plan détaillé, l'arbitrage serveur et l'intake v2 restent
à réaliser dans des tranches séparées.

### 0.3 Chaîne Copilot : implémenté et cible

Le contrat v2 définit maintenant les rôles distincts
`server_context`, `copilot_orientation`, `copilot_detailed_plan` et
`server_adjudication`, reliés par des prédécesseurs et des digests. Le
validateur de chaîne historique v1 continue de vérifier la séquence
`copilot_initial` / `server_response` / `copilot_refined` ; il ne valide
pas à lui seul la nouvelle chaîne v2. Le rôle historique
`copilot_server_plan` reste accepté par le chemin v1 de compatibilité, mais
n'est pas un substitut à l'orientation, au plan détaillé et à l'arbitrage v2.

Le processeur collecte des `ServerComponentStateSnapshot` via la demande de
contexte adressée au Scheduler et construit une
`ServerScientificFramingAssessment`. Le publisher serveur publie maintenant
ces données dans l'artefact Git append-only `server-context.json`, avec
identité racine/source, preuve de filiation, cycle et digest. Les snapshots
restent une entrée temporaire du publisher, mais le contexte résultant est
conservé comme artefact v2 versionné.

Le workflow `autodoc-copilot-orientation.yml` se déclenche sur le push du
`server_context` v2 canonique. Il utilise Python 3.14, extrait l'Issue racine,
l'Issue source et le cycle depuis le chemin Git, récupère le contexte exact et
exécute `run_autodoc_copilot_orientation.py`. Le producteur écrit un candidat
distinct du chemin canonique. Le workflow commit ce candidat dans Git ; il ne
publie aucun artefact v2 canonique. Le watcher le détecte et le transmet au
processeur serveur, qui vérifie le contexte et la filiation live avant
publication canonique. Le modèle du workflow est conservé dans
`templates/github/projects-repository/.github/workflows/` et sa copie active
est installée dans `newicody/projects`. La production du plan détaillé demeure
à réaliser.

L'intake valide le `copilot_server_plan`, le persiste comme proposition
durable et le transmet au Scheduler par `SCHEDULER_ROUTE_REQUEST` avec
`proposal_only=true` et `execution_authorized=false`. C'est une frontière
de sécurité à conserver : le watcher transporte et valide les artefacts,
l'intake établit leur provenance et leur persistance, mais seul le Scheduler
décide de l'admission et de l'exécution. Aucun plan Copilot brut ne doit
devenir une commande.

La chaîne cible complète et son état d'avancement sont les suivants :

1. Le Scheduler et les composants interrogés fournissent un contexte réel,
   typé, horodaté, borné et accompagné de provenance. Les valeurs inconnues
   restent inconnues ; une capacité déclarée ou un logiciel détecté ne vaut
   pas disponibilité opérationnelle.
2. Le serveur publie un artefact immuable `server-context.json`, lié au
   dépôt, à la racine, à l'Issue source, au cycle et au digest du contexte.
3. Copilot propose une **orientation de recherche** : formulation du
   problème, axe directeur, représentation de la solution recherchée et
   forme attendue (architecture, composants, interactions, livrables et
   critères). Cette réponse reste à un niveau intermédiaire, sans détailler
   l'exécution.
4. Copilot produit ensuite un **plan détaillé** fondé sur la même version du
   contexte et sur le digest de l'orientation : méthodes, outils candidats,
   laboratoires, dépendances, étapes, budgets et validations.
5. Le serveur effectue un **arbitrage indépendant** : contrats, versions,
   compatibilités, disponibilité opérationnelle et faisabilité des ressources.
   Il peut rejeter, corriger, recomposer ou substituer une méthode, et publie
   les motifs ainsi que les références de preuve.
6. Seule la proposition arbitrée est soumise au Scheduler. Le Scheduler
   conserve l'admission, la priorité, le graphe, les réservations, le
   lancement, l'annulation et la continuation.

Chaque artefact doit être append-only, versionné, lié par digest à ses
prédécesseurs et porter les identités racine/source/résultat ainsi que le
cycle. Les chemins Git cibles sont ancrés sur l'Issue racine ; les références
à l'Issue enfant de travail restent explicites dans l'enveloppe et dans les
métadonnées de provenance. Une migration doit conserver la lecture des
artefacts historiques sous leur chemin source actuel.

## 1. Modèle conceptuel : ne pas confondre les responsabilités

| Objet | Responsabilité | Autorité |
|---|---|---|
| Recherche / commande durable | Objectif, contraintes, révision, budget global, provenance | PostgreSQL |
| Graphe de tâches | Étapes, dépendances, barrières, branches et ordre admissible | Scheduler |
| Tâche | Unité de travail bornée et typée | Scheduler |
| Tentative | Exécution concrète d'un handler pour une tâche | Scheduler |
| Laboratoire | Composition de capacités, composants exécutants, providers, contrats, contraintes et ressources adaptée à une recherche | Construction métier par le SDF ; admission, cycle de vie et exécution sous Scheduler B |
| Spécialiste | Capacité métier portable : analyse, calcul, synthèse, conception, etc. | Handler spécialisé |
| Visite | Invocation bornée d'un spécialiste dans un laboratoire | Scheduler |
| Fournisseur / backend | Adaptation vers une bibliothèque, une application locale ou un service distant | Frontière d'intégration du laboratoire |
| Logiciel scientifique | Outil effectif appelé par un fournisseur : FreeCAD, KiCad, solveur, modèle, etc. | Runtime externe, jamais le Scheduler |

Une même recherche peut mobiliser plusieurs laboratoires et un spécialiste peut être compatible avec plusieurs laboratoires. Le transfert d'un spécialiste ou d'une demande conserve les références de recherche, conversation, visite parente, contexte, évidences et route de retour.

### 1.1 Modèle commun des spécialistes et rôle du SDF

Un spécialiste est un ResearchScientist portable. Son identité, ses aptitudes, ses connaissances et son expérience ne sont pas la propriété d'un laboratoire. Une LaboratoryVisitRequest représente une intervention bornée dans un laboratoire donné ; elle lie la mission, le contexte, les preuves et les contraintes locales sans déplacer l'identité du scientifique. La qualification reste spécifique au triplet scientifique / laboratoire / tâche et au contexte évalué. Elle ne vaut pas autorisation d'exécution.

Le modèle commun réutilisé par tous les spécialistes comprend :
- ResearchScientist pour l'identité durable ;
- ResearchScientistCapability, ResearchScientistComponentAptitude, ResearchScientistKnowledge et ResearchScientistExperience pour les capacités, aptitudes, connaissances et expériences sourcées ;
- ResearchScientistQualificationRequest et ResearchScientistQualificationAssessment pour la qualification à la demande ;
- LaboratoryVisitRequest pour une intervention locale ;
- SpecialistTaskPlan pour les propositions de travail structurées ;
- SpecialistLaboratoryMessageV2 et les contrats de transfert pour les échanges et la coopération ;
- ResearchSpecialistSchedulerGraphProjection pour convertir les plans en un seul graphe du Scheduler.

Le SDF est le premier spécialiste construit sur ce modèle. **Il construit lui-même les laboratoires adaptés à chaque recherche.** À partir du work package vérifié, du contexte et des preuves, il identifie les capacités nécessaires puis assemble des laboratoires de recherche propres au projet : composants exécutants standard, providers/logiciels réellement disponibles, contrats I/O, budgets, contraintes, dépendances et spécialistes susceptibles de contribuer. Il consulte les capacités et avis réellement joignables, compare les évaluations, produit plusieurs variantes si nécessaire et améliore le plan par exploration récursive bornée.

Cette construction de laboratoire relève du raisonnement et de la composition métier du SDF. Elle ne transfère pas au SDF l'autorité d'instancier les proxies, d'admettre des tâches, de réserver des ressources ou de lancer des logiciels : les composants/providers restent des composants MissiPy distincts, enregistrés et pilotés par Scheduler B. La Gare ne construit pas ces laboratoires ; elle compose les spécialistes racines avec leurs composants standard possédés. L'échange Copilot fournit un contexte consultatif utile, mais son orientation ne constitue pas à elle seule une autorisation d'exécution ni une commande SDF.

Le SDF peut solliciter plusieurs modèles d'IA, des méthodes scientifiques, des outils logiciels, des recherches arborescentes, des simulations Monte-Carlo et des optimisations multiobjectifs. Le choix de méthode dépend du problème et du budget explicite ; aucun modèle ou logiciel n'est supposé installé ni disponible sans vérification. Les évaluations conservent leurs dimensions, preuves, provenance, méthode, date, confiance et incertitudes. Les scores ne sont pas fusionnés en une valeur opaque et un avis généré ne se présente pas comme une validation expérimentale.

Le plan consolidé contient les variantes considérées, la solution retenue ou les alternatives non dominées, les lots de travail, leurs dépendances, les laboratoires et spécialistes candidats, les capacités et qualifications à vérifier, les ressources/budgets estimés, les livrables, les critères de réussite, les risques et les inconnues. Ce plan reste consultatif : le SDF ne réserve pas de ressources, ne crée pas de tâche exécutable et ne lance aucun logiciel.

Le SDF intervient uniquement au début du processus. Il n'est pas un superviseur permanent et ne doit pas être ajouté à chaque boucle de résultats. Les autres spécialistes reprennent le modèle commun de coopération, consultation et évaluation, mais leur mission est propre à leur domaine et leur intervention dépend des tâches et décisions du Scheduler.

**État du premier incrément SDF :** les contrats de candidat, d'évaluation multidimensionnelle, de consultation, de budget et de rapport sont présents dans `contracts.sdf_specialist`. Le moteur `experts.sdf_research_specialist` réalise une exploration bornée, conserve les consultations et évaluations et calcule une frontière de Pareto sans score agrégé opaque. Son `SDFResearchGateway` est encore un port : l'adaptateur cellulaire réel vers les laboratoires, spécialistes et modèles, la réception du plan Copilot dans la composition B, la persistance du rapport et la projection durable des plans restent à raccorder. Ce premier incrément n'est donc pas encore un parcours SDF opérationnel.

L'exploration récursive SDF avant admission est distincte de la boucle probabiliste de recherche alimentée par les résultats réels. Cette dernière continue après le départ du SDF via ResearchProbabilityAssessment, ResearchPortfolioPolicy et SchedulerTaskAdmissionPlanner ; Scheduler B demeure l'unique autorité d'admission, de réservation, de lancement et de continuation.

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

### 2.1 Composants de laboratoire déclarés dans Scheduler B — 0289

Neuf instances de `ConfiguredLaboratoryComponent` sont maintenant construites
dans la composition canonique B et enregistrées derrière `ComponentProxy` :
mécanique analytique, physique, dessin technique, mathématiques, production
de rendu, dessin/illustration, vidéo, schémas et musique.

La classe commune lit un profil ConfigObj sous `config/laboratories/*.ini`,
expose les capacités déclarées et sonde les exécutables ou modules Python
configurés. Elle répond aux demandes cellulaires ciblées
(`laboratory.context.request`, `laboratory.capabilities.request` et
`laboratory.software.request`) par le chemin ComponentProxy/EventBus existant.
Elle ne crée ni bus, ni registre, ni Scheduler et ne lance aucun logiciel.

L'état `declared` signifie que le laboratoire est configuré, pas que ses
logiciels sont installés ni que son provider métier est prêt. Chaque sonde
distingue présence et absence ; les erreurs de configuration rendent seulement
le laboratoire concerné indisponible. `execution_backend=not_configured`
indique explicitement que les providers de production restent à raccorder aux
handlers et au cycle de tâches Scheduler existants.


Revue des règles de programmation pour cette tranche :

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: la classe suit le contrat Component existant, passe par ComponentProxy, utilise l'EventBus canonique via la boîte de réception cellulaire et ne crée aucune autorité de cycle de vie ou d'exécution. ConfigObj reste confiné au chargement de configuration du composant.
```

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
- **`local_process`** : application native, GUI automatisée ou solveur long/vulnérable. Son exécution est portée par un composant d'exécution local géré par le Scheduler, qui peut être déclaré comme composant enfant du composant métier demandeur (par exemple LocalProcessComponent sous GitExchangeComponent). Ce composant réutilisable n'est pas créé à chaque commande et ne constitue ni un ProcessManager ni un ordonnanceur parallèle. La commande reste une opération/tentative corrélée au demandeur et autorisée par le Scheduler ; le composant enfant possède le processus et son cycle de vie. Il lance avec arguments séparés (pas de shell implicite), environnement filtré, répertoire de travail dédié, budget hérité/éventuellement resserré, sorties bornées et fermeture/récolte garanties.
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

Pour un processus externe, annuler la coroutine Python ne prouve pas que le processus est arrêté. Le composant d'exécution qui possède le processus doit arrêter le processus exact, attendre sa terminaison et récolter son code de retour. Il doit gérer explicitement ses descendants/process groups, les délais de grâce et le nettoyage après timeout ou arrêt du serveur. Aucun `pkill` par nom de programme ni arrêt global d'un logiciel partagé n'est acceptable. Le Scheduler contrôle l'admission et l'annulation de l'opération ; le composant d'exécution assure le nettoyage concret de ce qu'il possède. Les références task/attempt servent à la corrélation et au suivi, pas à créer un cgroup par tentative.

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

Le dépôt contient aussi un chemin de révision de contexte plus avancé : `context_revision_sql_authority_0287.py` porte les objets/révisions et leurs relations en SQL ; `context_revision_task_impact_0287.py` calcule un plan d'impact pur et sélectif ; `context_revision_scheduler_execution_0287.py` exécute un plan explicitement autorisé via des ports injectés, émet `LABORATORY_CONTEXT_UPDATE` par le Scheduler vers les laboratoires concernés et publie `CONTEXT_IMPACT_EXECUTION_RESULT` sur EventBus. Ce n'est donc pas une fonctionnalité à réinventer. La limite restante est le raccordement de ces ports au store réel des tâches et à la composition/Dispatcher actifs : le port de mutation livré dans ce module est une implémentation mémoire de référence pour tests, et l'audit n'a pas établi une liaison PostgreSQL de production pour toutes les tâches de recherche. Les checkpoints effectifs des solveurs externes et leur arrêt de processus restent également à raccorder.

**Priorité de raccordement — rafraîchissement continu pendant les calculs.** Le chemin de révision existant devient une dépendance préalable au raccordement général des laboratoires et spécialistes. Les composants producteurs signalent les changements significatifs par les événements cellulaires existants, avec références, révisions et corrélation ; ils n'émettent pas chaque échantillon ni chaque événement brut. Le Scheduler relie ces changements aux tâches/tentatives concernées, évalue leur matérialité et autorise les mutations de contexte. Les solveurs exposent des checkpoints ou des frontières de lots déterministes, avec graines, paramètres, plage d'échantillons et version de modèle. Le contexte utilisé par un lot reste stable ; les mises à jour sont intégrées à une frontière sûre, ou provoquent une branche/reprise/redémarrage si les hypothèses changent matériellement. La réception d'une notification ne vaut pas mutation automatique. Les résultats antérieurs restent traçables et ne sont réutilisés que si leurs références, digests et hypothèses restent compatibles.

La première intégration doit donc relier le chemin de révision/impact aux états et liaisons de tâches réellement persistés, puis au Dispatcher et aux handlers actifs. Elle doit également fournir au solveur un moyen de déposer un checkpoint et de reprendre avec une nouvelle révision. Le port mémoire de référence et les tests unitaires existants ne constituent pas une preuve de ce raccordement de production.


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
| Neuf composants génériques de laboratoire déclarés dans Scheduler B | Présents ; profils ConfigObj et sondes logicielles ajoutés en 0289 |
| Vérification des exécutables et modules par laboratoire | Sondes génériques ConfigObj présentes ; exécution et versions restent à approfondir |
| Adaptateur générique de processus local et nettoyage des descendants | Non établi |
| Annulation coroutine par signal Scheduler | Présente |
| Arrêt garanti des solveurs/processus externes à l'annulation | Non établi |
| Révision SQL de contexte et calcul d'impact sélectif | Modules dédiés présents ; politique pure et exécuteur autorisé présents |
| Notification Scheduler des laboratoires après changement de contexte | `LABORATORY_CONTEXT_UPDATE` dans l'adaptateur d'exécution ; composition réelle à vérifier |
| Rapport d'exécution du changement de contexte sur EventBus | `CONTEXT_IMPACT_EXECUTION_RESULT` présent |
| Liaison production du port de mutation aux tâches SQL du Scheduler | Non démontrée ; le port mémoire est une référence de test |
| Actualisation générique d'une recherche en cours et invalidation sélective | Contrats et exécuteur présents ; raccordement de production à terminer |
| Procédures interactives avec pause/checkpoint/reprise | États et contrats partiels ; parcours générique à valider |
| Raccordement du nouvel artefact Copilot au handler métier de recherche | En attente |

La phase 1 ne cherche pas à rendre les neuf catalogues opérationnels. Le SDF construit le laboratoire adapté à la requête ; un seul provider réel est ensuite retenu après vérification sur l'hôte et raccordé au spécialiste et à Scheduler B. Chaque composant/profil configuré reste une déclaration tant que l'installation, les entrées/sorties, le cycle de vie, l'annulation, la clôture et la preuve d'exécution ne sont pas démontrés. La phase 2 étend les compositions et providers un par un, selon les besoins du service minimum et sans créer de gestionnaire ou d'orchestrateur parallèle. Aucun solveur n'est lancé au démarrage.

## 8. Recherche exploratoire, portefeuille de solveurs et parallélisme

Une recherche est un projet scientifique piloté par le Scheduler, pas une succession de commandes isolées. La proposition Copilot issue du second artefact/commit de cadrage devient une proposition de projet : objectif, hypothèses, variables, critères, familles de méthodes, budget, données et plan d'expériences. Elle n'est ni un ordre d'exécution ni une autorisation.

### 8.1 Portefeuille parallèle de méthodes

Le Scheduler doit pouvoir faire exécuter en parallèle plusieurs méthodes compatibles, y compris plusieurs solveurs qui traitent le même problème. Cette redondance est intentionnelle lorsqu'elle permet de comparer qualité et validité des solutions, temps jusqu'à la première solution et convergence, robustesse aux conditions initiales et aux graines, stabilité numérique, sensibilité, incertitude et consommation de ressources.

La comparaison exige un même jeu d'instances, des critères d'arrêt comparables et une provenance exacte. Le Scheduler crée des tâches/tentatives distinctes par backend, version, paramètres et graine. Il peut lancer des familles algorithmiques différentes (exactes, heuristiques, stochastiques, bayésiennes, évolutionnaires, contraintes, simulation). Il ne faut pas faire tourner aveuglément tous les logiciels : l'admission applique compatibilité, coût, licences, disponibilité, budgets et intérêt scientifique. La stratégie par défaut est un portefeuille diversifié, avec un sous-ensemble de solveurs redondants pour mesurer les écarts.

Les sorties non optimales, infaisables, interrompues, dominées ou moins performantes sont conservées comme résultats de recherche, avec leur statut exact. Une solution non optimale renseigne sur la frontière de Pareto, la convergence, les limites, les régions explorées et les échecs de méthode. Aucune promotion en meilleure solution ne supprime les autres résultats.

### 8.2 Mesures d'exécution et statistiques scientifiques

Chaque tentative doit produire des mesures corrélées et typées, au minimum : experiment_ref, run_ref, attempt_ref, solver_ref, nom/version du backend et version du modèle ; jeu de données, digest d'entrée, paramètres, hypothèses, graine et intervalle d'échantillonnage ; nombre d'échantillons demandés, exécutés, valides, rejetés, intéressants, dominés et restant à traiter ; volume (octets, lignes/points, dimensions), taux d'échantillonnage et fréquence de mise à jour ; métrique objectif, unités, contraintes, statut de faisabilité, gap, résidu, erreur, tolérance et critère de convergence ; durée murale/CPU, mémoire max, utilisation accélérateur, débit, progression et motif d'arrêt ; références de checkpoints, résultats et artefacts, digests et provenance.

Les valeurs inconnues restent inconnues, jamais remplacées par zéro. Les métriques non applicables sont distinguées des mesures absentes. Une statistique agrégée indique sa population, sa fenêtre temporelle, sa méthode d'agrégation et ses données sources.

### 8.3 Conservation SQL, rappel Qdrant et inférence OpenVINO

- PostgreSQL est la source durable des projets, révisions, expériences, tâches, tentatives, transitions, mesures agrégées, résultats candidats, checkpoints, événements de décision et références d'artefacts. Les écritures sont transactionnelles, versionnées et idempotentes.
- Qdrant sert à retrouver résultats, hypothèses, documents, méthodes et expériences similaires par représentation vectorielle. Il ne remplace pas PostgreSQL et ne stocke pas seul les mesures numériques ni les tableaux Monte-Carlo. Ses projections sont reconstructibles.
- Les profils OpenVINO / E5 dédiés à chaque spécialiste encodent les textes utiles (objectifs, hypothèses, descriptions de résultats, erreurs, observations, publications) pour le rappel sémantique. Qdrant organise les vecteurs par espace strictement compatible et versionné, et filtre par spécialiste/profil. Les embeddings ne sont ni les résultats bruts ni une autorité de classement scientifique ; les mémoires restent isolées par défaut.
- Les gros tableaux, tenseurs, nuages de points et séries restent des artefacts binaires typés, adressés par digest et référence. Les transferts inter-composants utilisent les blocs memfd.
- Les résultats et statistiques restent consultables après la fin d'une tentative. Une nouvelle révision ne détruit pas les anciennes observations.

### 8.4 VisPy et représentation de l'état de recherche

VisPy doit représenter l'évolution d'une recherche sans recevoir chaque échantillon comme un événement individuel. Le producteur conserve les données brutes et les statistiques ; il expose des vues/agrégats bornés et des références vers les blocs complets.

Représentations attendues : population totale, échantillons évalués/valides/rejetés/intéressants/retenus/dominés ; nuage de points des candidats avec axes/unités, couches par solver/run et couleurs par statut ; courbes objectif/convergence, histogrammes, distributions, intervalles de confiance et frontières de Pareto ; densité spatiale, zones explorées/non explorées et progression temporelle ; comparaison simultanée des solveurs et historique des changements de contexte.

Les vues temps réel sont des projections dérivées, échantillonnées/décimées avec un budget explicite. Elles ne remplacent jamais les données brutes persistées. Un composant ne publie pas chaque échantillon : il conserve localement, met à jour ses statistiques, puis transmet explicitement des lots ou instantanés bornés. EventBus transporte notification, métadonnées et références ; memfd transporte les données. Le destinataire acquitte explicitement les blocs acceptés.

### 8.5 Événements de recherche et changement de contexte

EventBus peut signaler une découverte, une nouvelle meilleure valeur, une convergence, une contradiction, une perte de faisabilité, un seuil statistique, une disponibilité modifiée ou un checkpoint prêt. Ces événements ne sont pas publiés à chaque itération.

Le Scheduler consomme ces signaux comme des faits corrélés et décide : continuer, ajuster un budget, lancer une méthode concurrente, créer une branche, demander une revue, mettre en pause ou annuler une tentative devenue obsolète. Le laboratoire ne décide pas de son propre remplacement et ne modifie pas le graphe.

Le changement de contexte crée une révision immuable. Chaque tentative déclare sa politique : snapshot, notify_only, checkpoint_rebase, restart_on_material_change, fork_on_material_change ou ignore_noncritical. Le Scheduler invalide sélectivement les tâches affectées ; les branches indépendantes continuent. Les résultats précédents restent attachés à leur contexte d'origine.

### 8.6 Liaison des projets de laboratoire aux tâches et tentatives Scheduler

Les composants de laboratoire portent le projet, ses révisions, hypothèses, méthodes, jeux de données et propositions d'expériences. Ils échangent des propositions et résultats par les contrats de laboratoire existants, EventBus et les proxies communs. Le projet peut être préparé par Copilot, mais Copilot et le laboratoire ne lancent pas directement les solveurs et ne changent pas le graphe d'exécution.

Le Scheduler demeure l'unique propriétaire du cycle exécutable :

1. recevoir une proposition de projet/révision et ses hypothèses ;
2. vérifier sa provenance, son contexte, les capacités et la disponibilité des composants/solveurs ;
3. projeter chaque unité de travail en tâche Scheduler et construire les dépendances, barrières et branches du graphe ;
4. créer des tâches distinctes pour les méthodes/solveurs concurrents lorsque la comparaison est utile ;
5. appliquer SchedulerTaskAdmissionPlanner, profils/réservations de ressources, budgets, délais, équité et fenêtres d'admission ;
6. créer les tentatives, les exécuter par HandlerCatalog/Dispatcher/HandlerExecutionService, puis persister leurs issues ;
7. agréger les preuves et demander au Scheduler une nouvelle décision de continuation, branchement, priorité, pause ou annulation.

Les briques existantes sont à réutiliser : SchedulerTask/SchedulerTaskAttempt, SchedulerTaskGraph, SchedulerTaskAdmissionPlanner, SchedulerResourceProfile/Reservation, SchedulerHandlerCatalog, SchedulerHandlerExecutionService et SchedulerCanonicalBoundedCycle. Le modèle de tâche contient déjà context_refs et evidence_refs, ainsi que les identités de commande, tâche et tentatives. Il ne contient pas encore de lien métier typé direct vers projet, révision, laboratoire, hypothèse et expérience. La nouvelle liaison explicite ResearchTaskBinding relie ces identités sans dupliquer ni remplacer le modèle de tâche ou le graphe.

ResearchTaskBinding réutilise work_package_ref, ticket_revision_id et origin_frame_id du CorrelatedResearchWorkPackage, puis laboratory_ref, visit_ref et specialist_ref de LaboratoryVisitRequest. Il relie ces identités à l'hypothèse, l'expérience, la tâche Scheduler, le solveur et le profil de ressources. Au stade planifié, attempt_ref peut être absent ; après création par le Scheduler, une nouvelle liaison immuable référence l'identifiant exact de la tentative. Ses propriétés scheduler_context_refs et scheduler_evidence_refs alimentent les champs déjà existants de SchedulerTask.plan ; la SQL authority de lancement persiste ces références dans scheduler_task_context_refs et scheduler_task_evidence_refs, que la continuation PostgreSQL relit ensuite. Chaque solveur d'un portefeuille est lié à une tâche distincte ; les répétitions d'une même méthode peuvent être des tentatives distinctes selon le modèle de comparaison, mais elles ne doivent pas partager artificiellement leur identité.

### 8.7 Recherche probabiliste et arbitrage exploration/exploitation

ResearchProbabilityAssessment ajoute une observation probabiliste corrélée au projet, à sa révision, à l'hypothèse, à l'expérience, à la tâche et éventuellement à une tentative. Elle conserve :
- probabilité a priori et a posteriori ;
- intervalle crédible et niveau de couverture annoncé ;
- méthode d'inférence et référence de calibration ;
- nombre et références des résultats/évidences sources (obligatoires si evidence_count est positif) ;
- incertitude, nouveauté et contribution à la diversité ;
- utilité attendue et coût de ressources estimé.

Une probabilité n'est interprétable qu'avec sa calibration, sa population, son contexte et ses sources. Un portefeuille exige une référence de calibration commune, une couverture d'intervalle commune, un contrat d'utilité commun et une unité de coût commune ; des estimations produites par des méthodes différentes ne sont pas comparées comme si elles partageaient automatiquement la même échelle. Les observations ne fixent pas directement effective_priority et ne décident pas de l'admission : le Scheduler combine les éléments avec faisabilité, contraintes, qualité des données, coût, disponibilité et équité.

La politique doit équilibrer :
- exploitation : renforcer les branches dont les résultats et la valeur attendue sont prometteurs ;
- exploration : conserver des hypothèses incertaines, peu probables ou nouvelles lorsqu'elles ont une utilité potentielle ou une valeur de diversité ;
- comparaison : maintenir des méthodes redondantes quand leur confrontation améliore la confiance ou révèle une faiblesse ;
- équité : préserver un plancher de ressources/visites pour les pistes indépendantes et éviter la famine ;
- arrêt/reprise : suspendre ou arrêter explicitement une branche, conserver ses résultats et checkpoints, et permettre une reprise si le contexte le justifie.

La marge CPU/mémoire/I/O disponible peut augmenter le budget exploratoire, mais uniquement après protection de la réserve hôte/Scheduler et application des budgets logiques par admission. Les cgroups appliquent ensuite les enveloppes physiques ; ils ne calculent pas la probabilité, ne choisissent pas les hypothèses et ne remplacent pas le Task Graph.

### 8.8 Première tranche de code et raccordement restant

src/contracts/research_planning.py introduit les contrats immuables ResearchTaskBinding et ResearchProbabilityAssessment, avec validation des références typées, probabilités bornées, intervalles crédibles, coûts, dates UTC et provenance. src/contracts/research_experiment.py demeure le contrat d'exécution des runs, lots binaires, métriques et issues, déjà lié aux références scheduler-task: et scheduler-attempt:.

Cette tranche fournit déjà la projection des références de liaison et de preuve dans context_refs/evidence_refs, champs de tâche que la SQL authority de lancement persiste et que la continuation recharge. Elle ne modifie pas encore le calcul du graphe, la politique d'admission, la persistance dédiée des évaluations probabilistes ni le parcours d'exécution des solveurs. Le raccordement suivant doit réutiliser les contrats canoniques du work package/visite, la transaction Scheduler existante et le pipeline spécialisé sans second graphe ou moteur ; il reste à établir la liaison durable de l'évaluation probabiliste à la tâche/tentative et à brancher sa politique sur l'admission/continuation. Les projections advisory/capability-growth des laboratoires restent des producteurs de propositions et d'observations.


### 8.9 Politique de portefeuille branchée sur l'admission

ResearchPortfolioPolicy reçoit les évaluations probabilistes d'un même work package et d'une même révision, ainsi que la fraction de capacité logique disponible fournie par le Scheduler. Elle calcule deux signaux séparés : exploitation (utilité attendue rapportée au coût estimé) et exploration (incertitude, nouveauté, contribution à la diversité et nouveauté associée aux hypothèses de faible probabilité). Les signaux sont normalisés séparément avant pondération ; cela évite qu'une valeur d'utilité brute domine mécaniquement toutes les hypothèses exploratoires. Le poids exploratoire minimal conserve un signal lorsque la machine est occupée ; la marge disponible augmente son influence.

Le résultat est une recommandation déterministe, bornée et corrélée à task_ref et assessment_ref. apply_research_recommendation l'applique à un SchedulerTaskAdmissionCandidate existant avec le portfolio_plan_ref. Celui-ci transmet research_priority_adjustment, research_assessment_ref et research_portfolio_plan_ref ; SchedulerTaskAdmissionPlanner ajoute l'ajustement à la priorité calculée par la politique d'équité/échéance, puis conserve son tri, ses vérifications de budget, ses contrôles de disponibilité et ses réservations. SchedulerTaskAdmissionDecision conserve les deux références de provenance dans son digest. Le Scheduler reste l'autorité de la décision.

Cette étape ajuste le classement, elle ne garantit pas encore un pourcentage des ressources physiques ou logiques pour l'exploration. Une telle garantie devra être exprimée dans le plan d'admission à partir des quantités et unités réelles des SchedulerResourceProfile, en tenant compte des ressources consommées par les solveurs concurrents. Il ne faut pas confondre poids de priorité, nombre de tâches admises et fraction CPU/mémoire/I/O.

Les laboratoires doivent ensuite produire et calibrer les assessments à partir de leurs observations et des résultats conservés. Les sources de preuve doivent être ajoutées aux evidence_refs de la tâche afin que la SQL authority existante les conserve ; les résultats d'exécution restent liés aux task_ref/attempt_ref par ResearchSolverRun et ResearchSampleBatch. La politique ne publie pas un événement par échantillon et ne modifie pas le graphe : les changements de continuation/branche sont des décisions Scheduler.


### 8.10 Plans multi-spécialistes et multi-laboratoires vers le graphe canonique

Les spécialistes produisent des SpecialistTaskPlan contenant des tâches typées, leurs contrats, leurs capacités, leurs preuves et leurs dépendances. Les communications entre spécialistes/laboratoires restent portées par SpecialistLaboratoryMessageV2, les conversations, les visites et les contrats de transfert. Une réponse ou une proposition de suivi n'est jamais un lancement autonome.

research_specialist_scheduler_graph_0287.py projette plusieurs plans spécialistes appartenant à un même work package vers le SchedulerTaskGraph canonique. Il convertit chaque specialist-task-ref en scheduler-task-ref déterministe, conserve les références du work package, du laboratoire, du plan, de la mission, du spécialiste, de la conversation, du retour, des contextes, des preuves et des artefacts. Les dépendances locales deviennent des SchedulerTaskDependency ; des dépendances entre plans peuvent relier deux spécialistes/laboratoires lorsque leur échange a établi la relation nécessaire.

La conversion d'un task_type vers une capacité exécutable exige des tables explicites specialist-task-type → capability Scheduler et contract_version. Cette capacité/version est ensuite résolue par HandlerCatalog et doit correspondre à un handler réellement enregistré et compatible. La projection ne déduit pas arbitrairement un handler du backend descriptif et ne crée pas de capacité. Le nombre de tentatives est fourni par une politique bornée par type ou par défaut.

requested_parallelism reste une préférence déclarée par le spécialiste, pas un ordre de lancer autant de tâches simultanément. Le graphe expose les tâches indépendantes comme candidates ; SchedulerTaskAdmissionPlanner décide lesquelles sont admises selon les budgets, la capacité et les réservations. Les tâches dépendantes restent bloquées jusqu'à satisfaction de leurs dépendances. L'exécution et la persistance empruntent la préparation de lancement, HandlerCatalog/Dispatcher, les transactions SQL et la continuation déjà existants.

La projection dispose maintenant d'un adaptateur de registre
`register_research_specialist_scheduler_graph`. Il reçoit le graphe typé et
le port `put_initial_graph` du store de continuation PostgreSQL déjà injecté,
puis vérifie le readback durable : même commande, même Scheduler, même digest
et révision initiale égale à 1. Il ne crée ni connexion ni store, n'admet aucune
tâche et ne lance aucun handler. L'idempotence SQL reste celle du store de
continuation existant.

Cette fermeture du contrat projection → port durable est testée avec un store
injecté, y compris le rejet d'un readback divergent. Elle ne signifie pas encore
que le fournisseur de plans spécialistes est automatiquement appelé par le
parcours de commande GitHub en production : le prochain raccordement doit
identifier le point de composition qui réhydrate les plans validés, résout
leurs capacités dans le HandlerCatalog actif, puis appelle cet adaptateur avant
la continuation canonique.

Le graphe projeté ne remplace pas les échanges inter-laboratoires et ne réalise aucune admission, écriture SQL ou exécution. Une fois les tâches reliées à leurs visites réelles, ResearchTaskBinding lie la tâche et la tentative au work package, à la visite, au laboratoire, au spécialiste, à l'hypothèse, à l'expérience, au solveur et au profil de ressources. Les preuves et références de contexte utilisent les colonnes normalisées déjà présentes dans l'autorité SQL des tâches.

## 9. Premier projet de recherche : rôle de Copilot

Le flux cible est : artefact initial, contexte serveur vérifié dans l'Issue enfant,
orientation de recherche Copilot, plan détaillé Copilot, arbitrage serveur, puis
proposition arbitrée soumise au Scheduler. L'orientation doit expliciter l'axe
de recherche, la représentation de la solution visée et sa forme attendue
(architecture, composants, interactions et livrables). Le plan détaillé
développe ensuite les méthodes, outils, laboratoires, dépendances, budgets et
critères de validation. Le serveur vérifie indépendamment les propositions et
peut les corriger ou les remplacer ; le Scheduler conserve seul l'autorité
d'admission et d'exécution.

Le prompt d'orientation demande une formulation du problème, plusieurs pistes
pertinentes si nécessaire, la forme de solution envisageable, les inconnues et
les critères permettant de choisir un axe. Le second prompt demande ensuite
un portefeuille de solveurs et méthodes open source, des exécutions parallèles
redondantes lorsque la comparaison est utile, leur justification et leurs
budgets, la conservation de tous les résultats optimaux et non optimaux, les
statistiques d'échantillonnage, une stratégie PostgreSQL/Qdrant/OpenVINO-E5,
des vues VisPy, les événements significatifs EventBus et les règles de
réorientation Scheduler.

Copilot ne doit pas imposer une liste exhaustive de logiciels à chaque projet, inventer leur installation ni autoriser l'exécution. Il propose des candidats ; le catalogue et les vérifications de disponibilité déterminent ensuite les backends utilisables.

## 10. Allocation hiérarchique et adaptative des ressources

### 10.1 Hiérarchie des budgets

L'allocation matérielle et les cgroups suivent une hiérarchie de composants : MissiPy → laboratoire/composant parent → composant enfant. **Le cgroup est attaché au composant, jamais à une tâche, une tentative ou à chacun de ses processus descendants.** Tous les processus descendants d'un composant appartiennent à son enveloppe et en héritent. Un composant enfant possède son propre rattachement dans la hiérarchie, placé sous celui de son parent ; ses processus descendants héritent à leur tour de cette enveloppe enfant.

Les fractions sont relatives au parent et le Scheduler calcule explicitement les budgets effectifs. Ainsi, si un composant parent est limité à 50 % de la capacité de référence, tous ses descendants restent nécessairement dans cette enveloppe de 50 %. Si un composant enfant reçoit 10 % du budget effectif de ce parent, son plafond effectif est de 5 % de la référence initiale. La propagation découle de la hiérarchie des cgroups ; le calcul des allocations locales et effectives reste une responsabilité du Scheduler. Les quotas cgroups imbriqués ne calculent pas à eux seuls les fractions métier.

Les tâches, tentatives, opérations et processus sont des unités logiques d'observation et de corrélation. KernelTelemetry peut relier leurs PID/PPID et événements à une opération/attempt_ref ; ces références ne créent pas de sous-cgroups. Le Scheduler peut agir sur le composant et demander l'arrêt ciblé d'une opération par son chemin d'exécution contrôlé, sans prétendre lui appliquer un quota cgroup indépendant.

### 10.2 Sémantique des contrôleurs

- cpu.max borne la bande passante CPU ; cpu.weight répartit la priorité relative lorsque les groupes se disputent le CPU. Un poids n'est pas une garantie de pourcentage.
- memory.high signale une pression et pousse à la récupération ; memory.max est une limite dure avec risque OOM. Les budgets sont exprimés en octets et calculés à partir du parent, avec réserves et politique OOM explicites.
- io.weight règle une priorité relative lorsque le contrôleur/périphérique le permet ; io.max impose des limites BPS/IOPS par périphérique.
- pids.max limite le nombre de processus. cpuset reste optionnel et ne doit pas être activé sans besoin mesuré.
- Détection, lecture, écriture et délégation des contrôleurs sont vérifiées séparément. En mode non délégué ou incomplet, l'adaptateur expose une capacité indisponible/observation seule, sans simuler l'application d'une limite.

### 10.3 Allocation adaptative et équité scientifique

Le Scheduler distingue allocation de référence, budget temporaire, plafond effectif hérité, consommation mesurée et marge disponible. Il peut prêter temporairement la capacité non utilisée à un autre laboratoire, sans changer les allocations de référence. La réserve hôte/Scheduler reste protégée.

Les décisions combinent faisabilité, direction du score, confiance, incertitude, nouveauté, diversité des méthodes, coût et rendement scientifique par unité de ressource. Un résultat très prometteur peut renforcer sa branche ; les branches indépendantes conservent un budget minimal ou un statut reprenable. Lorsque la machine dispose d'une marge CPU, mémoire et I/O durable, le Scheduler peut augmenter l'exploration de pistes peu probables, sans confondre faible probabilité et faible valeur scientifique.

Les ajustements sont bornés, progressifs et soumis à hystérésis et à un délai minimal entre changements. Lorsque la charge remonte, le Scheduler réduit d'abord les budgets temporaires et redistribués ; il ne détruit pas les résultats. Les événements EventBus restent significatifs (découverte, convergence, changement de pression, checkpoint, décision d'allocation), jamais un événement par échantillon.

### 10.4 Frontières d'exécution et état réel

Le Scheduler est l'unique autorité d'allocation et de modification des budgets. Les composants déclarent besoins/capacités et exposent leurs mesures ; un adaptateur cgroups v2 raccordé au chemin d'exécution existant applique les décisions. Il ne constitue pas un nouveau manager. Aucun composant, laboratoire, proxy ou handler ne modifie directement les cgroups.

L'unité de régulation est le composant et son enveloppe d'exécution. Plusieurs objets Component/ComponentProxy co-localisés dans le processus Scheduler ne peuvent pas recevoir des quotas indépendants pour leur propre code Python. Un composant sans processus propre peut néanmoins porter un groupe parent qui contient les groupes de ses composants enfants et les processus qu'ils exécutent. Les processus externes possédés par un composant doivent être placés dans son enveloppe cgroup ; une isolation de la consommation CPU de son propre code exige une frontière de processus réelle. La composition actuelle de Scheduler B enregistre les proxies dans un registre plat et ne matérialise pas encore cette hiérarchie d'enveloppes. Le binding et le lancement des processus concernés devront être adaptés sans introduire un Scheduler ou un gestionnaire de processus parallèle. Lorsque le composant dispose d'un processus d'exécution propre, son cgroup contient ce processus et tous ses descendants. Un composant co-localisé dans le processus Scheduler peut porter un groupe parent pour les exécutions déléguées, mais son propre code Python reste comptabilisé dans le cgroup du processus Scheduler ; une réduction de son enveloppe contraint tous les processus placés dans son sous-arbre. Un composant enfant peut disposer d'un cgroup enfant et d'une allocation plus restrictive, jamais supérieure au plafond effectif hérité. Il peut aussi partager, par contrat explicite, des attributs de contexte, d'identité fonctionnelle, de priorité ou de politique de son ascendant, sans fusionner leurs identités ni leurs cycles de vie.

Les opérations/tentatives et les processus sont corrélés aux composants pour l'observation : KernelTelemetry suit notamment fork/exec/exit et les liens PID/PPID ; les mesures peuvent être ventilées par arbre de processus et reliées à une tentative. Cette attribution ne change pas l'unité cgroup. L'arrêt d'une opération précise passe par le composant qui possède son processus et par le mécanisme d'annulation/fermeture contrôlé ; une limite cgroup indépendante par tentative n'est pas prévue.

Un composant local_process peut donc être un composant enfant réutilisable du composant métier demandeur. Exemple : LocalProcessComponent sous GitExchangeComponent. Le Scheduler autorise et corrèle la demande ; le composant enfant exécute et possède les processus ; les restrictions de ressources du parent se propagent à l'enfant. Il ne faut ni créer un composant par commande, ni placer toutes les commandes dans un exécuteur générique sans lien hiérarchique avec leur demandeur.

État audité au 2026-12-16 : Scheduler B possède admission et dispatch ; LinuxHardwareCollector observe l'état matériel global ; KernelTelemetry observe les événements de processus bpftrace ; aucun de ces deux collecteurs ne contrôle les cgroups. La composition et les mécanismes de mesure ne prouvent pas encore l'application opérationnelle de cgroups par composant, la propagation hiérarchique ni le nettoyage complet des processus externes. L'intégration cgroups reste à développer et à tester.

## 11. Règle verrouillée — hiérarchie des composants et héritage des ressources

Cette règle complète et corrige toute formulation antérieure qui plaçait une tentative ou un processus descendant comme niveau d'attachement cgroup.

1. **Unité de régulation :** le cgroup est attaché à un composant. Un composant peut être parent ou enfant d'un autre composant dans la composition Scheduler.
2. **Héritage :** les processus descendants d'un composant héritent de son cgroup. Les composants enfants sont placés sous le cgroup de leur parent et ne peuvent pas dépasser son plafond effectif.
3. **Réduction propagée :** réduire un composant à 50 % réduit à 50 % au plus l'enveloppe disponible à toute sa descendance. Les fractions des enfants sont calculées sur le budget effectif du parent ; un enfant à 10 % d'un parent à 50 % reçoit 5 % de la référence.
4. **Attributs héritables :** identité fonctionnelle de rattachement, références de projet/laboratoire, corrélation, priorité, contraintes et politiques peuvent être héritées ou partagées explicitement. L'identité propre, le cycle de vie, les mesures et la responsabilité d'exécution du composant enfant restent distincts.
5. **Unités d'observation :** tâches, tentatives, opérations et PID/PPID sont suivis et corrélés ; ils ne reçoivent pas de cgroup dédié. Une action ciblée sur une opération passe par le propriétaire du processus et son mécanisme de fermeture.
6. **Autorité :** seul Scheduler B calcule, réserve, ajuste et libère les budgets. L'adaptateur cgroups applique les décisions ; KernelTelemetry observe et corrèle, sans agir sur les quotas ou arrêter les processus.
7. **Compatibilité :** tout composant qui suppose un cgroup par tentative, un processus détaché de son ascendant, une absence d'héritage ou une exécution externe non corrélée doit être adapté avant d'être déclaré compatible.
8. **Frontières cellulaires :** les demandes entre composants passent par les contrats cellulaires/EventBus et le Scheduler. Les gros contenus utilisent les DataHandle/memfd existants. Aucun appel direct entre composants ni nouveau bus, manager, ProcessManager ou Scheduler n'est introduit.

Le composant local_process est une capacité portée par un composant d'exécution local réutilisable, qui peut être déclaré enfant du composant demandeur. Il ne s'agit pas d'un composant créé pour chaque commande.

### État d'implémentation — frontière local_process sous GitExchange

La hiérarchie de composants est intégrée au Registry canonique de Scheduler B.
La composition OpenRC déclare `component:local-process` comme enfant
réutilisable de `component:git-exchange`. Aucun processus n'est lancé à
l'initialisation. Le composant enfant reçoit les demandes par
`CELL_MESSAGE`, avec corrélation EventBus et enveloppe JSON/memfd existante.
L'identité appelante est ajoutée par le proxy depuis
`current_execution_frame()` et vérifiée contre le placement parent/enfant ;
elle n'est jamais acceptée depuis le payload.

Le contrat `LocalProcessRequest` autorise actuellement deux opérations
distinctes : `github.graphql` et `github.api.read`. La lecture REST doit
rester dans le dépôt configuré et ne peut fournir ni méthode HTTP, ni
exécutable, ni shell, ni argv, ni environnement arbitraire. Le composant
filtre l'environnement GitHub, borne stdout/stderr et la durée, suit le
processus actif par corrélation, puis termine et récolte le processus en cas
de timeout, annulation ou arrêt.

GitExchange utilise désormais ce chemin pour les requêtes GraphQL de filiation
et ProjectV2 ainsi que pour les lectures REST du watcher (commit, arbre Git,
contenu d'artefact). Le watcher conserve un runner injectable comme seam de
test, mais la composition installée lui fournit le callback cellulaire.

**Non migré :** le processor conserve une lecture REST d'enrichissement passif
du titre d'Issue et lance encore des scripts locaux pour publier certains
artefacts/issues GitHub ; le reconciler ProjectV2 conserve des appels
d'écriture via son runner. Ces chemins doivent être inventoriés et migrés vers
des opérations métier explicitement allowlistées, sans endpoint d'écriture
générique ni exécution de chemin fourni par l'appelant.

**Limites OS :** `cgroup_placement_verified=False` reste explicite. Le
composant enfant possède logiquement les processus lancés, mais la composition
Python actuelle co-localise les objets ComponentProxy dans le processus
Scheduler ; le placement cgroup effectif et l'héritage du budget ne sont pas
encore démontrés. Le transport memfd intra-processus ne prouve pas le transfert
SCM_RIGHTS entre processus distincts.

### Contrat de placement hiérarchique — première tranche livrée

Le contrat pur contracts.component_hierarchy matérialise maintenant la
topologie sans modifier le cycle de vie du Scheduler :

- ComponentPlacement associe une référence component: à zéro ou un parent
  component: et à une liste explicite de clés de contexte héritables ;
- ComponentHierarchy valide les références uniques, l'existence des parents
  et l'absence de cycles, y compris dans les sous-arbres déconnectés ;
- une hiérarchie peut contenir plusieurs racines ; chaque composant déclaré
  n'a qu'un seul parent, car le parent est un champ singulier ;
- seules les clés project_ref, laboratory_ref, correlation_ref,
  priority et policy_refs sont actuellement autorisées à l'héritage ;
- le contrat ne transporte pas les valeurs, n'effectue aucune fusion
  d'identité et ne crée ni cgroup, ni tâche, ni processus.

Le contrat et ses tests sont livrés dans
src/contracts/component_hierarchy.py et
tests/contracts/test_component_hierarchy.py.

**État : contrat livré, runtime non raccordé.** La composition OpenRC
enregistre toujours une liste plate de proxies ; elle ne consomme pas encore
ce contrat. La prochaine tranche doit déterminer le point d'intégration
minimal dans la composition Scheduler B et y déclarer GitExchange puis
local_process, sans introduire de registre hiérarchique parallèle. Le
protocole cellulaire et la propriété effective des processus restent à
développer. Le passage memfd entre processus distincts reste à démontrer.

## Addendum — hiérarchie intégrée au Registry canonique

Le contrat `ComponentPlacement` / `ComponentHierarchy` est maintenant
consommé par le `kernel.registry.Registry` existant. Le Registry conserve
une seule entrée runtime par référence de composant : le `ComponentProxy`
et son placement hiérarchique sont enregistrés et validés ensemble. La
propriété `Registry.hierarchy` expose une vue contractuelle reconstruite
depuis ces placements ; elle ne constitue ni un second registre de proxies,
ni une autorité de cycle de vie.

Chaque appel historique `register(name, proxy)` conserve son comportement
et déclare implicitement une racine. Un enfant doit être enregistré après
son parent avec `parent_component_ref` et, si nécessaire,
`inherited_attributes`. Une hiérarchie invalide est rejetée avant toute
mutation du Registry. Les remplacements sont également revalidés afin
d'empêcher l'introduction d'un cycle.

Cette intégration ne signifie pas que les composants disposent déjà de
frontières de processus ou de cgroups indépendants. La composition OpenRC
actuelle enregistre encore les proxies dans le processus Python du Scheduler.
Le composant `local_process` n'est pas encore déclaré ni raccordé ; il
restera la prochaine étape pour donner une propriété de cycle de vie réelle
aux commandes externes de GitExchange. Aucun quota par tâche, tentative ou
PID n'est introduit.


### Opérations GitHub exécutées par LocalProcess

La lecture REST passive du titre d'Issue et la mise à jour du corps d'Issue du reconciler ProjectV2 utilisent désormais `component:local-process` via `CELL_MESSAGE`. L'écriture est strictement dédiée au corps d'une Issue identifiée par un numéro positif dans le dépôt configuré ; elle n'accepte ni méthode, ni URL, ni chemin arbitraire. Les publishers d'artefacts et les scripts de publication restent distincts et ne sont pas déclarés migrés.


## Règle de composition cellulaire des services de données et d'inférence

Dans la composition canonique Scheduler B, PostgreSQL, Qdrant et OpenVINO/E5 sont raccordés par les interfaces cellulaires existantes. Scheduler orchestre l'adressage, l'admission et le cycle de vie ; EventBus/CELL_MESSAGE porte les commandes, références, corrélations et accusés de réception ; DataHandle/memfd transporte les données nécessaires (contenus et artefacts SQL, vecteurs/payloads Qdrant, entrées et sorties d'inférence). Le fait qu'un service ou runtime fonctionne dans un processus externe ne le sort pas de ce chemin d'intégration. Les composants consommateurs ne contournent pas ce raccord par des connexions directes ou des dépendances injectées. La composition effective, la propriété et la libération des handles, ainsi que les chemins d'erreur et d'annulation doivent être testés ; la seule présence d'un adapter ne constitue pas une preuve de raccordement.

La factorisation des composants est menée par familles de comportements réellement communes. Elle vise un nombre minimal d'objets et de sérialisations, sans imposer un contrat universel : les composants partagent un noyau lorsqu'il est utile et conservent leurs contrats spécialisés lorsque leurs sémantiques diffèrent. Les contrats canoniques typés/versionnés sont sérialisés aux frontières cellulaires ; les contenus volumineux sont référencés par DataHandle/memfd plutôt que recopiés dans des enveloppes intermédiaires.


## État actuel du raccordement des laboratoires — référence 0296

Le plan de câblage
[entrée/sortie de bout en bout](AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md)
reste la référence technique du parcours détaillé ; l'ordre de livraison est défini par [le plan de mise en service fonctionnelle et d'extension](FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md). Les règles 0294 et 0295
ajoutent une entrée humaine autoritative : Git Exchange relit l'Issue source,
vérifie son identité et son digest, extrait les champs obligatoires du
template, puis persiste le paquet Love et le corps CAS via le composant
PostgreSQL cellulaire. La notification au Scheduler est une proposition
référencée, non exécutable. Ni Copilot ni un laboratoire ne peuvent créer ou
admettre eux-mêmes une tâche.

Les dix handlers Love et leur runner transactionnel existent, mais le
raccordement de production n'est pas complet. Le lecteur READY et la sélection
fairness sont présents ; les dix timeouts, dix retry policies, neuf profils
de ressources avec exigences concrètes, charges de budget et providers réels
restent à résoudre. En conséquence, `handler_admission.enabled=false` et
`execution_components` reste vide. Les neuf laboratoires déclarés dans
`components.ini` ne sont pas des profils de ressources Scheduler et ne
fournissent pas par eux-mêmes les providers d'exécution.

Pour chaque capacité de laboratoire, la suite devra identifier un provider
concret, les entrées/sorties typées, les effets durables, l'idempotence, le
closer et la preuve de fin correspondant à sa frontière. Les proxies Python
co-localisés ne deviennent pas des processus isolés par simple déclaration.
L'identité Linux du Scheduler couvre les tentatives `in_process` seulement ;
les éventuelles frontières `local_process` et `remote_service` doivent
apporter leurs propres preuves. La disponibilité d'un logiciel dans un probe
de `components.ini` ne prouve ni son installation ni son intégration.

Aucune nouvelle couche de gestion de laboratoire n'est prévue : le Scheduler
B reste l'unique autorité et les laboratoires restent des capacités invoquées
par ses handlers.


## Précision de câblage SDF — audit 0297 du 20 décembre 2026

Le rapport SDF est pré-admission. Le runner transactionnel READY ne peut recevoir qu'une tâche déjà choisie, admise et réservée ; il n'est pas le point d'invocation du SDF. L'audit n'a pas identifié de hook pré-admission dans la composition Scheduler B. La commande d'entrée attendue est une `GitHubResearchSchedulerCommand` typée et autorisée, reliée au work package, au contexte et aux preuves persistés. L'événement `SCHEDULER_RESEARCH_PROPOSAL` reste consultatif et ne crée aucune tâche.

Les contrats `SpecialistLaboratoryMessageV2` sont des enveloppes réutilisables, pas des routes d'exécution démontrées. Les bindings de visite par Dispatcher et `Request.reply` ne remplacent pas le chemin de lancement/fermeture SQL. Les primitives génériques du composant PostgreSQL et de `PostgreSqlCellClient` sont réutilisables, mais la sérialisation, le point de commit versionné, la gestion des écritures partielles et le checkpoint de l'exploration doivent être conçus pour SDF. Le détail est dans [l'audit de câblage SDF](../history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md).

### Précision sur le modèle SDF

Le dépôt possède une membrane générique `LLMSpecialistAdapter`, mais aucun `LLMSpecialistExecutor` de production identifié ; son test utilise un faux exécuteur. Le runtime OpenVINO réel traite des tenseurs bruts, tandis que le seul profil configuré est E5 pour l'embedding. Aucun composant testé ne fournit encore le scoring multidimensionnel ou la génération de variantes SDF. L'échange Copilot déjà opérationnel reste consultatif et non autoritaire ; il n'est pas détourné en gateway SDF.

### Câblage des plans SDF vers le premier graphe

Les plans SDF contiennent déjà des `SpecialistTaskPlan`, compatibles avec le projecteur générique Scheduler. Il faut encore relier chaque plan à son laboratoire, à une capability/version et à un handler actif ayant les contrats I/O attendus. Le SDF peut fournir plusieurs candidats Pareto ; seul Scheduler B choisit explicitement ce qui devient le graphe.

Le tick OpenRC revendique d'abord la commande ; le cycle canonique charge ensuite un graphe déjà durable. Le SDF doit donc s'exécuter entre ces deux opérations. Le store de continuation possède déjà le mécanisme DB-API d'inscription initiale, mais cette opération doit être exposée par le composant/client cellulaire existant avant d'être appelée depuis le runtime.

### Cibles cellulaires consultables par SDF

Les neuf laboratoires configurés exposent seulement contexte, capacités déclarées et probes logiciels ; ils ne sont pas des backends de visite. Les deux composants spécialistes réellement exécutables sont spécifiques au domaine Love et exigent une admission Scheduler préalable. Les contrats de messages spécialiste v2 ne créent pas de route à eux seuls. Les métadonnées peuvent éclairer le SDF, mais elles ne remplacent pas une consultation experte avec provenance et preuve.


### Contrats de durabilité et reprise du spécialiste SDF — A4–A5

Le contrat SDF et son résultat ne sont pas encore sérialisables/réhydratables de bout en bout ; seul le plan spécialiste imbriqué dispose déjà de son codec canonique réutilisable. Le rapport horodaté ne fournit pas une identité de rejeu stable. Il faut relier tout cycle SDF à la commande Scheduler autorisée, au work package vérifié et au digest exact de l'entrée.

Les opérations SQL/CAS génériques du composant PostgreSQL cellulaire sont réutilisables. Les objets et artifacts sont écrits séparément ; le manifeste de révision ne peut être créé qu'après leur présence. Les relations attachées à une révision sont ajoutées séparément. Le consommateur doit donc comparer le bundle relu, ses memberships et toutes les relations exigées, puis vérifier les octets artifacts relus par memfd.

Le moteur SDF ne persiste pas son front d'exploration. Un checkpoint doit retenir les candidats en attente et traités, les preuves, les consommations du budget et les reçus d'opérations. Les consultations, évaluations et propositions de variantes ne peuvent être reprises sans idempotence stable côté destinataire. Ce travail reste à implémenter ; aucun provider ni couche parallèle n'est introduit par cet audit.

## 10. Décision verrouillée — responsabilité de construction des laboratoires

Le SDF construit les laboratoires de recherche adaptés à chaque work package.
Il assemble une composition métier à partir des capacités, composants,
providers et logiciels existants, en conservant les contrats I/O, budgets,
contraintes, dépendances et références de provenance. Cette composition est
produite dans le graphe de travail vivant du SDF et accompagne ses plans.

La Gare ne construit pas les laboratoires : elle reste le réceptacle des
spécialistes racines et de leurs composants standard possédés. Les composants
qui participent à un laboratoire gardent chacun leur identité, leur
`ComponentProxy` et leur cycle de vie sous Scheduler B. Le SDF les sollicite
uniquement via `CELL_MESSAGE` et DataHandle/memfd ; il ne devient ni
ordonnanceur, ni registry, ni gestionnaire de processus.

**État courant :** les neuf composants génériques restent des catalogues
de capacités/probes (`not_connected`, `execution_backend=not_configured`).
Le SDF sait maintenant construire des blueprints métier pré-admission dans
son graphe vivant depuis les catalogues et les contextes cellulaires live de
ses deux exécutants Love. Cette construction ne vaut ni provider disponible,
ni binding Scheduler. Les blueprints conservent les plans/tâches canoniques,
leurs dépendances et leurs données métier ; ils restent bloqués tant que le
mapping HandlerCatalog et les profils de ressources ne sont pas résolus.

## 11. État de la lecture cellulaire par le SDF — 21 décembre 2026

Le composant racine SDF dispose maintenant d'une méthode de découverte du
catalogue des neuf laboratoires via `ComponentCellAccess`. Pour chaque
composant, il envoie `laboratory.context.request` par `CELL_MESSAGE` et
valide la réponse reçue : identité du composant et du laboratoire, schéma,
autorité Scheduler, capacités déclarées, sondes logicielles, compteurs,
état de configuration et digest. Les erreurs ou réponses manquantes restent
visibles dans `failed_component_refs`; les blocs de données inattendus sont
libérés et la réponse est marquée invalide.

Le snapshot est conservé dans le contexte de travail vivant du SDF pour
l'invocation courante. Il ne crée ni registry de providers ni état d'admission.
Les sondes sont des indices d'installation uniquement : même si un logiciel
est détecté, le catalogue garde `execution_eligibility=not_proven` tant que
le provider/handler et son contrat I/O ne sont pas raccordés. Aucun
`ResearchSpecialistPlanBinding` n'est créé par cette tranche.

La prochaine étape porte maintenant sur la résolution explicite de
`task_type_ref` vers `capability_ref` et version de contrat du
HandlerCatalog actif, puis sur les profils de ressources Scheduler. Aucun
`ResearchSpecialistPlanBinding` n'est créé sans ces preuves ; une capacité
sans provider ou mapping exact laisse le plan bloqué.

## 12. Blueprints SDF de laboratoires pré-admission — 21 décembre 2026

Le composant racine SDF lit les contextes de ses deux enfants Love via
`component.context.request` et `ComponentCellAccess`. Les réponses doivent
confirmer le ComponentProxy `RUNNING`, l'identité du composant, le propriétaire
`specialist:sdf`, les capacités, le laboratoire d'exécution et l'autorité
Scheduler. Cette opération lit le contexte ; elle ne déclenche aucune visite.
Le snapshot des exécutants est conservé séparément du catalogue des neuf
laboratoires génériques.

À partir du candidat SDF, des deux inventaires et du descripteur racine Gare,
`build_sdf_research_laboratory_blueprint_snapshot()` produit un blueprint
par plan et une entrée par tâche. Les objets canoniques
`SpecialistTaskPlan` et `SpecialistTaskRequest` sont conservés plutôt que
reconstruits dans un modèle parallèle ; leurs dépendances, contrats I/O,
contraintes, critères, références de contexte et d'évidence, artefacts
d'entrée, clé d'idempotence et binding déclaratif éventuel restent intacts.

Le rapprochement de capability est strictement exact. Pour les deux
exécutants Love, le descripteur Gare, les contrats I/O groupés et le contexte
cellulaire de l'enfant doivent concorder. Pour les neuf composants génériques,
une capability exacte ne constitue qu'un laboratoire candidat : les états
`not_connected` / `execution_backend=not_configured` et l'absence de contrats
I/O interdisent de sélectionner un provider.

Tous les blueprints restent `blocked`. Le mapping
`task_type_ref` → `capability_ref` / version du HandlerCatalog actif et le
profil de ressources Scheduler ne sont pas encore résolus. Un plan qui
nécessiterait plusieurs laboratoires doit être explicitement divisé ; il ne
peut pas être ramené à un seul binding. Cette tranche ne crée ni
`ResearchSpecialistPlanBinding`, ni graphe Scheduler, ni visite, ni admission.

## 13. Bibliothèque indépendante — composant d'enrichissement permanent

La Bibliothèque est un composant standard autonome, indépendant des laboratoires. Elle n'est ni un simple outil ponctuel de scraping ni un stock passif :

- elle enrichit et entretient en permanence ses propres registres ;
- elle effectue les recherches documentaires, collecte/scraping et mises à jour autorisées ;
- elle peut conserver des volumes importants de connaissances, contenus et artefacts avec références, versions, digests et provenance ;
- elle répond aux requêtes des spécialistes/composants par le BusEvent canonique et les messages `CELL_MESSAGE` ;
- elle peut fournir de nouvelles informations qui influencent le contexte d'une inférence en cours via les mécanismes de révision et d'impact déjà présents.

La Bibliothèque ne modifie pas silencieusement le contexte d'un lot engagé. Une information nouvelle est datée, versionnée, tracée, puis intégrée à une frontière sûre du calcul ou utilisée pour bifurquer/reprendre un parcours. Les contenus volumineux empruntent les références et transports de données existants ; PostgreSQL reste l'autorité durable, Qdrant une projection reconstructible, E5 le mécanisme d'embedding lorsque pertinent.

La Bibliothèque n'appartient ni au magasin Relay, ni à Kiosk, ni à Metro Opera, et n'est pas une sous-partie d'un laboratoire. Elle n'est pas créée dans cette livraison d'initialisation du SDF ; son développement et son raccordement interviennent dans une phase ultérieure, indépendamment de la construction des laboratoires exécutants.
