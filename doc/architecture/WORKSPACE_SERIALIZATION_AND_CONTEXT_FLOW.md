# Espace de travail, sérialisation et circulation des contextes

## 1. Décision d'architecture verrouillée

Le runtime distingue trois plans qui coopèrent sans se confondre :

1. **Espace de travail vivant (Python)** : graphe d'instances et d'objets enfants, contexte de travail hydraté, données intermédiaires, consultations, évaluations et résultats en cours. Les objets internes à un même composant peuvent collaborer directement dans les limites de sa propriété.
2. **Durabilité opérationnelle et reprise (PostgreSQL)** : autorité Scheduler B, commandes, graphes de tâches, admissions, budgets consommés, réservations, tentatives, reçus d'effets externes, checkpoints cohérents et résultats qui doivent survivre. PostgreSQL n'est pas le journal de chaque mutation Python.
3. **Capitalisation scientifique et projet** : expériences et connaissances sélectionnées/validées du scientifique, artefacts conservés, révisions du contexte de projet et projections Qdrant/E5 reconstructibles.

Règle normative : **un objet n'est pas persisté parce qu'il existe ; il l'est parce que son information doit survivre, être partagée, auditée, publiée ou permettre une reprise correcte.**

Aucun Scheduler, EventBus, Dispatcher, queue, registry, manager, store, worker SQL, connexion PostgreSQL ou protocole de transport parallèle n'est créé. Les composants communiquent par les frontières cellulaires existantes ; EventBus transporte contrôle/corrélation/ACK, DataHandle/memfd transporte les contenus volumineux. Scheduler B reste l'unique autorité d'admission et d'exécution.

## 2. Identités et instances

Ne jamais confondre :

- **définition/type** : classe ou capacité versionnée, fournie par le code et la composition ;
- **identité scientifique** : par exemple `research-scientist:sdf`, portable entre laboratoires ;
- **instance d'intervention** : participation concrète de cette identité dans une mission, une visite ou un espace de travail ;
- **instance de composant** : composant MissiPy composé et possédé par le runtime ;
- **objet enfant** : valeur ou ressource créée pendant le traitement ;
- **exécution Scheduler** : tâche, lancement et tentative effectivement admis.

Une identité de spécialiste peut avoir plusieurs instances d'intervention simultanées ou successives, éventuellement dans plusieurs laboratoires. Une instance d'intervention ne remplace ni ne possède l'identité scientifique. La visite rattache une mission à un laboratoire ; elle ne transfère pas la mémoire scientifique.

Chaque instance qui doit être distinguée dans une reprise reçoit une référence déterministe liée au traitement et à son rôle. Les objets purement internes peuvent rester des nœuds privés du snapshot et ne nécessitent pas chacun une référence SQL. Les références ne doivent jamais être dérivées de `id(obj)`, d'une adresse mémoire ou d'un PID réutilisable.

## 3. Contexte : cinq vues séparées

1. **Contexte projet** : objectifs, hypothèses, campagnes/expériences, méthodes, données, résultats et révisions durables.
2. **Contexte de travail** : snapshot cohérent sélectionné pour une mission, avec révision source, références, preuves, contraintes et artefacts utiles.
3. **Mémoire scientifique** : capacités, aptitudes, expériences et connaissances du scientifique ; distinguer observations provisoires, expériences acquises et connaissances validées.
4. **Contexte de communication** : conversation, messages, corrélation, destinataires, séquences, réponses et artefacts échangés.
5. **Contexte d'exécution** : graphe vivant Python, instances et objets enfants, buffers, états intermédiaires, dépendances et ressources du traitement.

Ces contextes se référencent. Ils ne sont pas fusionnés dans une seule structure mutable. Un lot de calcul conserve son snapshot d'entrée ; une nouvelle révision ne l'altère pas silencieusement. L'intégration d'un changement s'effectue à une frontière sûre, selon la politique de contexte et une décision Scheduler.


### Articulation des cinq contextes

- Le **contexte projet** conserve l'identité source et les révisions durables. Pour le parcours GitExchange, le `work_package_ref` vérifié est l'identité de travail du projet entrant ; ne pas créer une seconde identité projet concurrente pour la même Issue.
- Le **contexte de travail** est le snapshot exact fourni à une intervention : révision, références sélectionnées, preuves, contraintes et artefacts. Un rappel sémantique peut proposer des références supplémentaires, mais il ne modifie pas silencieusement ce snapshot.
- La **mémoire scientifique** est portée par l'identité portable `ResearchScientist` : capacités, aptitudes, expériences et connaissances avec leurs statuts et preuves. Elle n'est ni le contexte du projet ni le contexte temporaire d'une tâche.
- Le **contexte de communication** conserve les conversations, séquences, corrélations, routes de retour, réponses et références d'artefacts. `SpecialistLaboratoryMessageV2` en fixe le contrat métier ; CELL_MESSAGE/memfd en assurent le transport.
- Le **contexte d'exécution** reste le graphe vivant Python des spécialistes, composants et objets enfants, données intermédiaires et ressources du traitement. Seuls les éléments nécessaires à une reprise cohérente entrent dans un checkpoint.

Le rappel E5 est une opération de sélection de références, non une fusion de mémoires. Il utilise un `SpecialistE5Profile` appartenant au spécialiste concerné et respecte la portée demandée. Qdrant renvoie des références candidates ; le contenu, le statut, les révisions, les relations et les preuves sont ensuite réhydratés et vérifiés depuis PostgreSQL avant leur ajout au paquet de contexte destiné au LLM. Les scores de profils vectoriels incompatibles ne sont pas comparés directement.

Les références du spécialiste, de son instance d'intervention, de sa visite, de son profil E5 et du modèle génératif sont distinctes. Elles peuvent être liées dans le snapshot et les reçus, mais ne sont pas interchangeables. Le contexte transmis à un modèle est une vue bornée et traçable du contexte de travail ; le modèle ne reçoit pas l'autorité de modifier les cinq contextes.


Il faut aussi conserver la distinction contractuelle entre le descripteur portable
`PortableSpecialistDescriptor.specialist_ref` (référence `specialist:`) et
l'identité scientifique `ResearchScientist.scientist_ref` (référence
`research-scientist:`). Le contrat `SpecialistE5Profile` porte actuellement
`specialist_ref`, tandis que les capacités, aptitudes, expériences et
connaissances durables sont rattachées à `scientist_ref`. Lorsqu'une mission
utilise les deux, leur association doit être fournie et vérifiée explicitement
dans ses bindings/contexte ; une égalité de suffixe ou de nom ne prouve pas
leur identité. Ils ne sont pas non plus des références de composants
`component:` ni des identités d'instances d'intervention.

### Composition des enfants et espaces mémoire E5

Le graphe d'exécution d'un spécialiste est un **arbre de possession**, auquel
se superpose un réseau de communications cellulaires. Les références
`component:` et `ComponentHierarchy` décrivent les instances runtime et
leur parenté ; les identités `specialist:`, `research-scientist:`, les
profils E5 et les espaces mémoire restent des contrats distincts.

Lorsqu'un spécialiste est composé comme composant runtime, sa racine porte
l'instance d'intervention et ses enfants visibles correspondent aux
responsabilités qui justifient un état, un cycle de vie ou une frontière
cellulaire. Pour le parcours sémantique, cela peut inclure :

- un enfant d'accès E5, qui adresse l'InferenceCell pour encoder une requête
  ou un passage ;
- un enfant de rappel, qui adresse Qdrant dans une portée mémoire explicite ;
- un enfant d'hydratation, qui adresse l'autorité PostgreSQL ;
- un enfant de consultation LLM, qui adresse l'opération générative distincte.

Ces enfants sont des instances d'intervention et ne sont pas des copies des
services. Les moteurs E5/LLM, le composant d'inférence, le service Qdrant et
l'autorité PostgreSQL restent partagés selon leur composition réelle. Un
profil E5 ou un rôle mémoire ne devient pas automatiquement un composant.

`SpecialistMemorySpace` est la frontière logique de propriété et de portée
des souvenirs ; il référence des profils E5 et définit `personal`,
`project` ou `shared`. Un espace personnel exige son
`owner_specialist_ref`. Un espace projet exige un `project_ref`, des
membres spécialistes et des références de politique. Un espace partagé
exige également des membres et une politique explicites. L'association
optionnelle à `ResearchScientist.scientist_ref` doit être fournie et
vérifiée explicitement : le suffixe des références n'établit jamais leur
équivalence.

Un espace mémoire logique peut référencer plusieurs profils dont les
`E5EmbeddingSpace` sont différents. Chaque profil détermine séparément la
collection Qdrant compatible par son identité vectorielle complète. Les
points Qdrant gardent `memory_space_ref`, `memory_scope`,
`profile_ref`, `specialist_ref`, `memory_type`, `embedding_space_ref`
et, lorsque pertinent, `project_ref`. Une collection ne mélange que des
vecteurs réellement compatibles.

Au rappel, les filtres exacts comprennent l'espace, la portée, le rôle
mémoire et l'espace vectoriel ; le projet est ajouté pour une portée projet
ou pour un espace personnel explicitement rattaché à un projet, et le
spécialiste propriétaire pour une portée personnelle. Les filtres
`match.any` limitent les points aux `profile_refs` déclarés et, pour les
espaces projet/partagés, aux spécialistes membres. Les points gardent leurs
références `profile_ref` et `specialist_ref` individuelles pour la
provenance. Cela permet à un membre d'un espace commun de retrouver les
souvenirs des autres membres sans rendre les mémoires personnelles visibles.

Les filtres Qdrant ne sont pas une autorisation : les déclarations de
propriété, de membres et de politiques du contexte EventBus sont vérifiées
par `SpecialistMemoryScopeAuthorizer`; les objets sont ensuite réhydratés
depuis PostgreSQL.

#### Chemin réel d'une recherche E5

| Étape | Message cellulaire | Bloc DataHandle/memfd | Destinataire |
|---|---|---|---|
| Encodage requête | `embedding.query`, profil et corrélation | Texte UTF-8 préfixé `query:` par le pipeline E5 | InferenceCell / OpenVINO Runtime |
| Retour E5 | Réponse corrélée | Vecteur normalisé, dimension et provenance | Enfant E5 du spécialiste |
| Rappel | `vector.search`, portée et filtres | Vecteur E5 | Composant Qdrant |
| Retour Qdrant | Réponse corrélée | Références candidates, scores et métadonnées | Enfant de rappel |
| Hydratation | `memory.hydrate_verify` | Références candidates | Autorité PostgreSQL |
| Retour SQL | Réponse corrélée | Contenus, statuts, relations et preuves vérifiés | Enfant d'hydratation |
| Génération | `generation.complete`, modèle et corrélation | Prompt et contexte vérifié | InferenceCell / OpenVINO GenAI |
| Retour LLM | Réponse corrélée | Texte ou résultat structuré et provenance | Enfant LLM puis spécialiste |

Le message EventBus transporte la commande, le destinataire, la corrélation,
les métadonnées et les références `DataHandle`. Le bloc memfd transporte le
corps de données correspondant ; le contenu n'est pas recopié dans
l'enveloppe JSON. Les réponses et leurs blocs sont reçus et libérés selon les
règles de propriété, duplication, ACK, annulation et fermeture de
`ComponentProxyBase`. Le transfert interprocessus SCM_RIGHTS n'est utilisé
que si la frontière réelle devient interprocessus.

Les `DataHandle`, descripteurs memfd, proxies, EventBus, clients, modèles
chargés, tokenizers, pipelines, sockets, verrous et tâches asyncio sont des
ressources d'exécution : ils sont recréés ou réinjectés après reprise, jamais
sérialisés dans un checkpoint. Le checkpoint conserve les identités, les
références, les résultats métier et l'état cohérent nécessaires à la
reconstruction.

État réel de cette tranche : le contrat `SpecialistMemorySpace`,
ses métadonnées de portée et son `authorization_context_for(profile)`,
les filtres exacts de `QdrantRecallQuery`, leur application dans le client
Qdrant et leur composition avec `sql_authority_ref` sont implémentés.
`SpecialistMemoryQdrantComponent` encapsule le binding Qdrant existant et
traite `recall`/`project` par `CELL_MESSAGE` et DataHandle/memfd.
`SpecialistMemoryQdrantCellClient` est l'adaptateur appelant utilisable par
un enfant spécialiste : il met le vecteur float32 dans le memfd et place
l'identité de l'espace, le profil et les déclarations propriétaire/membres/
politiques dans les métadonnées de contrôle. Le service peut être enregistré
optionnellement par `build_autonomous_scheduler()` dans la Registry
canonique ; il n'est pas activé dans la configuration par défaut.

Le composant Qdrant exige un `SpecialistMemoryScopeAuthorizer` injecté.
L'implémentation métier `PostgreSqlSpecialistMemoryScopeAuthorizer` existe
maintenant : elle relit la définition et les profils via le
`PostgreSqlCellClient` et `ComponentCellAccess`, puis vérifie l'identité réelle
du composant et son ascendant dans `Registry`/`ComponentHierarchy`. Les
déclarations portées par `CELL_MESSAGE` sont comparées aux objets SQL relus ;
elles ne constituent pas une preuve d'autorisation. La cellule Qdrant attend
la décision asynchrone avant d'appeler l'exécuteur. Les filtres Qdrant ne sont
jamais une autorisation.

La persistance SQL du `SpecialistMemorySpace` et de ses profils E5 est aussi
implémentée par `put_specialist_memory_space()` et
`get_specialist_memory_space()`, en réutilisant les objets et révisions
génériques existants. L'écriture est immuable, contrôlée par l'identité du
composant appelant et relue avec vérification des memberships, schémas et
digests. Seule la portée `personal` est autorisée dans cette tranche ; les
portées `project` et `shared` restent fermées jusqu'à la phase 2. Aucune
table, connexion ou autorité SQL parallèle n'est ajoutée.

Les tests couvrent le contrat, les filtres exacts et `match.any` Qdrant,
le service avec exécuteur simulé, le vérificateur de portée avec Registry
simulé et l'aller-retour de deux `ComponentProxy` avec DataHandle/memfd.
Ces tests ne prouvent pas à eux seuls le binding Qdrant réel et l'arbre
parent/enfant SDF dans la composition OpenRC. La collection et le binding
d'une instance du service restent limités à un `embedding_space_ref`
compatible.

**Limite actuelle :** l'espace personnel et son autoriseur sont implémentés
dans le code, mais ils ne sont pas encore composés comme capacité mémoire
effectivement utilisée par le spécialiste SDF dans le Scheduler B installé.
L'InferenceCell E5/LLM, l'appel E5 depuis l'enfant SDF réel, la projection /
rappel Qdrant, l'hydratation des candidats depuis PostgreSQL et leur
vérification dans le run SDF, puis le cycle de reprise complet restent à
raccorder et à valider.

## 4. Invocation et livrables

Une invocation de spécialiste est une participation située, portée par les contrats de mission/visite ou de tâche spécialiste. Elle reçoit un contexte explicite, des références de preuves et d'artefacts, des contraintes et un contrat de sortie.

Le spécialiste peut :
- analyser et produire des observations/résultats typés ;
- consulter un autre spécialiste ou une capacité de laboratoire via un échange cellulaire autorisé ;
- proposer des tâches, dépendances, variantes ou enrichissements ;
- fournir des artefacts et leurs digests/provenances.

Il ne peut pas s'auto-admettre, lancer des tâches, créer un Scheduler ou modifier seul le contexte projet canonique. Un `SpecialistTaskPlan` est une proposition structurée ; Scheduler B le projette, l'arbitre et décide du graphe exécutable.

Les sorties sont classées avant persistance :
- temporaire : reste dans l'espace de travail ;
- résultat de tâche/visite : conservé avec provenance et clôture ;
- artefact volumineux : CAS ou stockage adressé par digest, référencé par descripteur ;
- expérience scientifique : ajout append-only à l'identité du scientifique ;
- connaissance : candidate puis validée/réfutée/supplantée selon preuve ;
- enrichissement projet : nouvelle révision uniquement après validation explicite.

## 5. Sérialisation et réhydratation

### 5.1 Ce qui doit être sérialisable

Les spécialistes qui interviennent dans un laboratoire doivent pouvoir être reconstruits avec :
- leur identité scientifique stable ;
- leur identité d'instance d'intervention, leur mission, visite et laboratoire ;
- le type/version de spécialiste et les paramètres métier nécessaires à sa reconstruction ;
- le contexte de travail exact (révision et références, ou snapshot explicite si le contenu a changé) ;
- les preuves, artefacts, conversation et état de progression utile ;
- les enfants nécessaires à la reprise, leurs liens et l'ordre significatif ;
- les reçus d'opérations externes et clés d'idempotence ;
- le point de reprise et la version du codec/algorithme.

Les composants doivent également exposer un état réhydratable limité à leurs données métier/configuration versionnées, identité stable et progression utile. Leur état cellulaire et cycle de vie restent gouvernés par le runtime et les contrats de composant.

### 5.2 Ce qui ne doit pas être sérialisé comme état Python brut

Ne pas persister :
- l'objet Python lui-même, son adresse mémoire, `id()`, ses closures ou son graphe arbitraire de références ;
- les sockets, locks, tâches asyncio, EventBus, ComponentProxy, connexions PostgreSQL, handles de fichiers ou descripteurs memfd ouverts ;
- les instances de modèles, sessions d'inférence, processus externes ou handles natifs comme s'ils étaient réutilisables après redémarrage ;
- les secrets et paramètres privés non nécessaires à l'identité métier.

Ces ressources sont recréées/réinjectées par les composants et factories existants. Le snapshot contient des références symboliques et l'état métier nécessaire ; la réhydratation vérifie la disponibilité réelle des capacités avant de reprendre.

### 5.3 Format et frontière de snapshot

Réutiliser en priorité les `to_mapping()/from_mapping()`, codecs versionnés et contrats déjà présents. Pour les objets qui n'ont pas encore de codec, ajouter des codecs explicites et stricts, avec validation de schéma, canonicalisation JSON et digest. Ne pas introduire un sérialiseur générique de tout objet Python.

Le snapshot est une enveloppe versionnée du traitement : identité du run, séquence, révision de contexte, racine du graphe, état des nœuds nécessaires, ordre des collections, références de contenu externe, reçus, budgets et checkpoint précédent. Les contenus binaires passent par le CAS/memfd existant. Les données lourdes ne sont pas copiées dans les mappings SQL si elles disposent déjà d'un stockage adressé par digest.

Un checkpoint est cohérent à une frontière sûre : les appels externes en vol doivent être représentés par un reçu `prepared` ou `ambiguous` et réconciliés avant tout rejeu ; les appels acquittés doivent porter leurs références, digests et consommations. Aucun effet externe ne doit être rejoué aveuglément.

## 6. PostgreSQL : rôle minimal mais suffisant

PostgreSQL reste nécessaire au-delà du simple redémarrage du processus : il porte les autorités Scheduler B et les décisions qui ne peuvent être reconstruites depuis la RAM.

Pour un espace de travail scientifique, le chemin privilégié est :
1. un identifiant racine déterministe du traitement ;
2. des checkpoints immuables et ordonnés ;
3. une révision manifeste/membership comme marqueur durable ;
4. un digest canonique et un readback exact ;
5. des reçus d'effets externes aux frontières qui l'exigent ;
6. une référence CAS pour les gros contenus ;
7. un résultat final et sa provenance lorsque le traitement est clôturé.

Les objets enfants purement internes peuvent être inclus dans le snapshot racine. Il n'est pas requis d'enregistrer un objet SQL, une relation SQL ou une révision pour chaque nœud Python. La granularité de persistance est déterminée par les besoins de reprise, d'audit et de partage, non par la granularité du graphe mémoire.

Réutiliser le composant PostgreSQL, son unique connexion, `PostgreSqlCellClient`, `CELL_MESSAGE` et les opérations génériques existantes. Ne créer aucune table, autorité, connexion ou store parallèle sans preuve d'un besoin transactionnel non couvert.

## 7. État de l'existant : réutiliser avant d'ajouter

| Domaine | Éléments existants | État à ne pas surestimer |
|---|---|---|
| Identité scientifique | `ResearchScientist`, codecs/mappings, persistance des capacités, aptitudes, expériences et connaissances | Ce n'est pas une instance de spécialiste par visite |
| Invocation | `LaboratoryVisitRequest`, `SpecialistTaskRequest`, résultats de visite/tâche | Ne prouve pas à lui seul un provider de production |
| Plans | `SpecialistTaskPlan`, dépendances et codecs de mapping | Proposition, pas exécution |
| Communication | `SpecialistLaboratoryMessageV2`, conversations, artefacts et références | Le contrat n'établit pas à lui seul une route/consumer SDF actif |
| Contextes | révisions, change sets, bindings et impact de tâche | Le raccordement à toutes les tâches/checkpoints runtime reste à démontrer |
| Composants/laboratoires | configuration, identité de composant, cycle de vie cellulaire et proxies | Métadonnées de laboratoire ne sont pas état d'instance sérialisé |
| SDF | codecs A4, identité/reçus/checkpoints A5, persistance/readback SQL A6, boucle reprenable et réconciliation des reçus A7, loader intake SQL/CAS et provenance A8 | moteur pur reprenable mais pas encore composé dans le Scheduler B ; loader A8 pas encore invoqué par `run_tick()`, gateway cellulaire réel et destinataires non démontrés |
| Scheduler | commande, graphe, lancement, tentatives, réservations, reprise | Autorité opérationnelle durable, ne pas la déplacer dans le snapshot scientifique |



### Actualisation de l'état SDF — 21 décembre 2026

Le checkpoint ne se limite plus à une primitive A6 : `SDFResearchSpecialist.analyze()`
restaure maintenant l'ordre du front, les candidats, évaluations, consultations,
reçus et compteurs depuis un checkpoint A7 relu ; les appels ambigus exigent
une réconciliation durable avant rejeu. A8 fournit un intake dont la demande
humaine et les preuves source sont relues via PostgreSQL/CAS et DataHandle/memfd.

La limite est désormais le handoff dans le runtime. Le tick revendique une
commande SQL avant d'appeler `SchedulerCanonicalBoundedCycle.run()`; le hook
SDF doit se placer entre ces opérations. Le corps CAS doit rester dans la
cellule qui porte `ComponentCellAccess`, sans être copié dans le message
Scheduler JSON-only. Le SDF doit recevoir les références et l'identité
vérifiées, ainsi que son checkpoint et son writer, via la composition
cellulaire existante.

Le projecteur de plans spécialistes vers le graphe Scheduler et le
garde-fou `require_unique_sdf_pareto_candidate()` sont des éléments purs
réutilisables. Le writer du projecteur est maintenant asynchrone.
L'enregistrement initial est exposé par
`PostgreSqlCellClient.put_initial_graph()`, via l'opération
`scheduler.continuation.graph.initial.put` du composant PostgreSQL existant.
Cette opération fait appeler le store DB-API privé par son propriétaire et
retourne le snapshot relu ; ni connexion ni store brut ne sont transmis au
runtime. Le tick n'appelle cependant toujours pas ce writer ni le SDF. Les
bindings explicites vers un laboratoire, un provider et des handlers actifs,
puis la reprise d'un même traitement après interruption, restent à réaliser
et à prouver.

Des contrats possèdent déjà des `to_mapping()` et des codecs de réhydratation. Cela ne signifie pas que toutes les instances runtime de spécialistes ou de composants sont sérialisables. L'audit doit inventorier les codecs par type, vérifier les aller-retours et identifier les dépendances runtime à réinjecter.

## 8. Place de la sérialisation dans les deux phases

La sérialisation de l'espace de travail est un moyen de rendre le service
reprenable ; elle n'est pas une fin autonome qui doit retarder la première
requête complète. Le plan prioritaire est
[FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md](FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md).
Les travaux de ce document se répartissent comme suit.

### Phase 1 — Snapshot et reprise du parcours minimum

- Auditer les codecs et factories uniquement pour le spécialiste, le
  laboratoire, le provider et les composants retenus dans le service minimum.
- Définir l'identité d'intervention distincte de `specialist_ref`,
  `scientist_ref`, `laboratory_ref` et `task_ref`.
- Définir une enveloppe racine versionnée : identité du run, contexte source,
  références de composants/capacités, état métier utile, résultats retenus,
  reçus, budgets consommés et checkpoint précédent.
- Réutiliser les `to_mapping()/from_mapping()`, codecs, factories et mappings
  existants. Ajouter uniquement les codecs stricts qui manquent sur ce parcours.
- Restaurer le contexte exact et l'instance d'intervention. Réinjecter
  gateways, proxies, EventBus, clients, modèles et ressources runtime ; ne pas
  sérialiser ces objets bruts.
- Utiliser le client PostgreSQL cellulaire existant, les checkpoints immuables
  et le readback exact. Ne pas enregistrer chaque enfant interne en SQL.
- Tester une interruption et une reprise du parcours minimum, avec
  réconciliation des reçus ambigus avant rejeu.
- **Sortie :** une requête de référence dont le travail utile est restaurable
  sans double effet externe.

### Phase 2 — Généralisation multi-spécialistes et multi-laboratoires

- Étendre l'audit à toutes les familles de spécialistes, composants,
  laboratoires, messages, contextes, artefacts et résultats effectivement activés.
- Tester plusieurs instances de la même identité scientifique dans des visites
  et laboratoires distincts.
- Restaurer graphes enfants, liens partagés, dépendances, ordres significatifs
  et contextes multiples lorsque les cas métier le requièrent.
- Raccorder consultations croisées, transferts, changements de contexte,
  agrégation des livrables et capitalisation scientifique/projet.
- Étendre snapshots et codecs sans construire de sérialiseur universel et sans
  persister systématiquement chaque objet Python.
- **Sortie :** une mission multi-spécialistes/multi-laboratoires traçable,
  partageable et reprenable.

Les ressources natives, processus, connexions, EventBus, sockets, modèles
chargés et handles memfd restent toujours réinjectés ou recréés par leurs
propriétaires runtime. Les règles de cohérence, d'idempotence, de réconciliation
et de provenance s'appliquent aux deux phases.

## 9. Critères d'acceptation globaux

- Plusieurs instances d'une même identité scientifique peuvent intervenir sans collision dans des visites/contextes différents.
- Un spécialiste et les composants qu'il utilise peuvent être sérialisés puis reconstruits sans sérialiser code, closures, sockets, modèles ou handles natifs.
- Le contexte exact et sa révision sont retrouvés ; aucune mise à jour silencieuse d'un snapshot en cours.
- Les messages, réponses, livrables et preuves conservent corrélation, ordre et provenance.
- Les enfants nécessaires sont restaurés dans le bon ordre et les relations validées ; les objets purement internes n'exigent pas chacun une ligne SQL.
- Le checkpoint est cohérent, immuable, relu et rejouable ; les effets externes ambigus sont réconciliés avant reprise.
- Scheduler B reste l'unique autorité d'admission/exécution ; PostgreSQL reste son autorité durable.
- Les expériences/connaissances/projets ne sont enrichis qu'à partir des résultats retenus.
- Aucun provider, budget, timeout, retry, profil ressource ou cadence de checkpoint n'est inventé.

## 10. Références de code et de conception

- `src/contracts/research_scientist.py` et `src/context/research_scientist_durable_0287.py`
- `src/context/specialist_multitask_model_0287.py`
- contrats et codecs `LaboratoryVisitRequest`, `SpecialistLaboratoryMessageV2`, conversations et artefacts
- `src/contracts/sdf_specialist_recovery.py` et `src/contracts/sdf_specialist_recovery_codec.py`
- `src/context/postgresql_cell_client_0287.py`
- `src/context/context_revision_sql_authority_0287.py`
- `src/context/context_revision_task_impact_0287.py` et `context_revision_scheduler_execution_0287.py`
- `doc/architecture/AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md`
- `doc/history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md`
- `doc/ROADMAP.md`
