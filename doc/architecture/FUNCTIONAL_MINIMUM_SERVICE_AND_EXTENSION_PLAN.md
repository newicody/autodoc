# Plan de mise en service fonctionnelle et d'extension

## Objectif directeur

Le développement suit deux phases de livraison, dans cet ordre :

1. **Phase 1 — Finalisation fonctionnelle :** obtenir rapidement un service minimum réellement opérationnel, capable de traiter une requête simple de bout en bout et de restituer un livrable vérifié.
2. **Phase 2 — Extension fonctionnelle :** prendre ce service validé comme socle pour élargir composants, laboratoires, spécialistes, modèles, capacités de recherche, statistiques et politiques de ressources.

La première phase n'est ni une démonstration isolée ni un prototype qui contourne l'architecture. C'est une tranche verticale volontairement limitée en périmètre, qui utilise les autorités, transports, contrats et composants retenus pour l'architecture cible. La réduction porte sur le nombre de capacités réellement activées, jamais sur les garanties de provenance, d'autorisation, d'idempotence, de persistance ou de clôture.

La seconde phase ne recommence pas le socle : elle étend les mécanismes validés en phase 1 par ajouts incrémentaux et mesurés.

## Définition d'une requête complète basique

Une requête est considérée complète lorsque le parcours réel suivant a fonctionné :

```text
demande humaine GitHub
  → lecture et validation de la filiation et du contenu source
  → intake typé et contexte de travail durable
  → cadrage SDF avec LLM réel et rappel sémantique E5
  → proposition structurée de tâches et de capacités
  → décision et admission par Scheduler B
  → exécution par un spécialiste et un provider de laboratoire réels
  → résultat typé, preuves, provenance et clôture durable
  → livrable final vérifié
  → publication Git après autorisation explicite
```

Le parcours minimal utilise une requête, un work package, un chemin SDF, un backend génératif LLM réel, le pipeline OpenVINO/multilingual-e5-small et au moins un profil E5 utile, un spécialiste métier, un laboratoire et une capacité d'exécution concrets, un graphe Scheduler B minimal, PostgreSQL comme autorité durable et Qdrant comme projection/rappel reconstructible.

Le choix du spécialiste, du laboratoire et du provider de la première tranche intervient après l'audit des composants et de l'installation. Les neuf laboratoires déclarés ne sont pas activés en bloc : une déclaration ou une sonde ne constitue pas un provider d'exécution. Le SDF reste le spécialiste de cadrage pré-admission ; le spécialiste métier de la visite en laboratoire est l'unique intervenant métier supplémentaire de cette première tranche.

## Chaîne d'entrée Git, Copilot et validation humaine

La collecte collaborative précède le cadrage SDF et conserve des responsabilités
distinctes :

1. L'Issue GitHub humaine est la demande source faisant autorité. Le premier avis
   Copilot est une indication non autoritaire attachée à cette demande.
2. Git Exchange reçoit les artefacts par polling du dépôt. Le serveur lit le
   contexte du Scheduler et des composants, puis publie un `server-context`
   vérifiable et l'Issue de retour serveur.
3. Copilot relit ce contexte structuré et publie une orientation liée au
   `server-context` exact. Cette orientation reste une proposition consultative.
4. MissiPy vérifie les schémas, les digests, la filiation des Issues et la
   correspondance avec la demande humaine. Il conserve l'orientation comme hint
   et ne remplace jamais le corps de la demande humaine par son texte.
   Le builder de `authoritative_request` et le lecteur serveur retirent de façon
   identique la seule projection ProjectV2 `missipy:project-activity:v1` avant
   le calcul et la vérification du digest ; toute modification humaine reste bloquante.
5. La demande humaine initiale peut rester l'autorité après le retour du serveur
   et l'orientation Copilot : dans ce cas, aucune nouvelle Issue n'est requise.
   Si l'opérateur décide que la reformulation Copilot doit remplacer la demande
   initiale, cette reformulation doit être matérialisée par une nouvelle Issue
   ou révision de demande GitHub distincte, avec son propre artefact, digest et
   lien de filiation, puis explicitement acceptée par l'humain. L'artefact
   d'orientation Copilot ne vaut jamais cette acceptation.
6. GitExchange transmet la requête d'intake à Poubelle. Poubelle persiste la
   demande humaine exacte, ses références, l'orientation liée et le contexte
   durable dans PostgreSQL/CAS, puis effectue le readback. Elle émet ensuite
   l'invocation durable au SDF, qui reçoit un intake vérifié ; aucune
   approbation humaine supplémentaire n'est requise pour l'analyse initiale
   pré-admission. Scheduler B conserve seul l'autorité d'admission et
   d'exécution.

Deux identités de proposition sont conservées sans conversion entre contrats :
le work package corrélé v2, fondé sur le premier avis `github-advisory`, et le
work package d'orientation post-contexte, fondé sur les artefacts Git
`copilot-orientation` et `server-context`. Les deux produisent un
`source_proposal_ref` déterministe, mais leurs champs, digests et schémas ne
sont pas interchangeables.

**État du raccord :** le work package d'orientation v1, sa provenance et son
readback SQL/CAS sont implémentés. L'orientation est encore `proposal_only`.
La demande initiale peut être conservée sans nouvelle Issue ; le parcours
d'acceptation d'une nouvelle Issue ne s'applique que lorsque l'humain choisit
de remplacer la demande initiale par la reformulation. Ce second parcours
n'est pas automatisé. Le retour serveur (par exemple l'Issue #95 associée à
l'Issue humaine #90 dans `newicody/projects`) est une réponse serveur et ne
constitue pas une acceptation humaine.

## État de départ à respecter

| Domaine | Éléments déjà présents | Travail réel restant |
|---|---|---|
| Scheduler B | admission, graphe, lancement, tentatives, réservations, continuation et reprise génériques | terminer et prouver le parcours d'une tâche métier réelle dans la composition canonique |
| Entrée GitHub / Git Exchange / Copilot | demande humaine initiale, premier avis consultatif, collecte `server-context`, Issue de retour serveur, orientation Copilot hint-only, filiation, work package distinct A8 et readback SQL/CAS | raccorder le snapshot relu au claim Scheduler B ; ne créer une nouvelle Issue et demander une acceptation explicite que si l'humain choisit de remplacer la demande initiale par la reformulation |
| SDF | moteur borné et reprenable A7 ; work packages A8 avec `source_proposal_ref` et loader SQL/CAS par `ComponentCellAccess` ; projecteur de plans spécialistes existant ; garde-fou Pareto unique ajouté dans `research_specialist_scheduler_graph_0287.py` | raccorder après claim et avant `cycle.run()` le readback d'intake, l'identité/checkpoint et le gateway cellulaire réel ; qualifier le LLM ; fournir les consultations réelles ; sélectionner un candidat Pareto non ambigu ; lier explicitement ses plans à des laboratoires/providers/capacités, projeter et enregistrer le graphe puis prouver le readback |
| LLM | `LLMSpecialistAdapter`, contrats de prompt/résultat et backend OpenVINO GenAI local chargé/testé | composer un `LLMSpecialistExecutor` de production et qualifier la qualité des sorties structurées ; Qwen3-1.7B testé localement n'est pas encore qualifié pour le cadrage SDF |
| E5 / OpenVINO | pipeline multilingual-e5-small, dimension 384, adaptateurs et contrats de profils spécialisés | prouver le chargement effectif, l'usage par le spécialiste retenu et le chemin cellulaire complet |
| Qdrant / PostgreSQL | stockage SQL/CAS, révisions, cellule Qdrant CELL_MESSAGE/memfd, filtres de portée, persistance/readback `SpecialistMemorySpace` et autoriseur personnel fondé sur la hiérarchie | composer le binding Qdrant réel et l'autoriseur dans l'arbre SDF, utiliser E5 depuis l'enfant réel, réhydrater/vérifier les candidats SQL et prouver projection/rappel/readback/reprise avec les services installés |
| Laboratoires | neuf laboratoires configurés ; composants spécialistes Love et contrats de visite existants | choisir une capacité réelle, valider son provider, ses E/S, son cycle de vie, son idempotence et sa preuve de fin |
| Espace de travail | contrats métier/codecs ; checkpoint et reprise de boucle SDF A7 ; work package v2/v1 et loader A8 avec tests ciblés unitaires | injecter le checkpoint relu et le writer dans le SDF de production ; restaurer le work context et le graphe métier retenu ; prouver la reprise OpenRC et l'absence de double effet sur provider réel |
| Hiérarchie des composants | `ComponentHierarchy`, `ComponentPlacement`, `ComponentResourceBudget` | intégration runtime à la Registry/ComponentProxy et preuve d'application |
| Collaboration multi-laboratoires | agrégation, provenance, déduplication, contradictions et pondération opérateur en contrats/modules | orchestration réelle de plusieurs laboratoires et intégration des décisions dans un parcours durable |

### Mise à jour après validation locale du premier moteur génératif

Le 20 décembre 2026, l'installation `bareaux` a validé séparément le pipeline
E5 réel et une première génération OpenVINO GenAI locale :

- OpenVINO `2026.2.1` et OpenVINO GenAI `2026.2.1.0` sont présents ; CPU et
  GPU Intel sont détectés.
- Le dépôt `OpenVINO/Qwen3-1.7B-int4-ov` a été téléchargé localement dans
  `/home/eric/model/openvino/Qwen3-1.7B-int4-ov`. Le modèle se charge sur CPU
  et produit une sortie ; cette preuve valide le chargement et l'appel GenAI,
  pas la qualité métier du modèle.
- Les essais de dialogue ont produit une sortie `<think>` en anglais et une
  interprétation erronée d'une question technique française, y compris avec
  `enable_thinking=False`. Ce modèle est donc un candidat expérimental, pas
  un modèle SDF qualifié.
- Le modèle BF16 Qwen3-Coder-Next local représente environ 159,4 Go logiques ;
  Optimum Intel 2.0.0 installé ne déclare pas Qwen3Next dans son sous-module
  OpenVINO. Aucun export de ce modèle n'est autorisé par cette étape.
- Le pipeline E5 multilingual-e5-small reste validé indépendamment ; il ne
  partage ni profil, ni tâche, ni sémantique de sortie avec la génération.

Le backend GenAI ajouté dans cette tranche est paresseux et lié à un seul
profil. Plusieurs profils seront sélectionnables via le `BackendRegistry`
existant ; aucun registre, manager ou chargement global de modèles n'est
ajouté. Un seul modèle est résident par instance de backend, et sa fermeture
libère les références au pipeline. Le chemin de génération conserve la sortie
brute et ses métadonnées ; le parseur métier SDF devra valider séparément le
résultat structuré, les références de preuve et la provenance. Une sortie
`<think>` n'est jamais implicitement une réponse métier valide.

### Conclusions de l'audit source initial

Les constats suivants bornent la suite ; ils évitent de réintroduire des chemins parallèles :

- `LLMSpecialistAdapter` définit une membrane et un protocole `LLMSpecialistExecutor` injecté. Aucun exécuteur génératif de production n'a été identifié dans le dépôt ; le catalogue `language_models.ini` ne déclare actuellement que multilingual-e5-small pour l'embedding.
- `RealOpenVINORuntime` exécute un modèle OpenVINO à partir d'entrées tensorielles brutes ; il ne constitue pas un backend GenAI de génération de texte.
- `MultilingualE5SmallPipelineFactory` sait assembler le vrai pipeline E5 avec `TransformersAutoTokenizer` et `RealOpenVINORuntime`. Le test `tests/integration/test_openvino_e5_local.py` est le contrôle local réel, explicitement activable avec `MISSIPY_RUN_OPENVINO_LOCAL=1`.
- `LoveOpenVinoE5AsyncQueryEmbedder` adapte un pipeline préconstruit ; il ne le charge pas et ne prouve pas sa composition cellulaire dans Scheduler B.
- Le compositeur historique tool-bounded assemble E5/Qdrant, mais construit son propre Scheduler. Il ne peut pas être repris tel quel dans le service canonique ; seul le pipeline E5 réutilisable doit être intégré au chemin cellulaire de Scheduler B.
- Les composants spécialistes Love existants exécutent aujourd'hui `stdlib_lexical_v1`, déclarent `openvino_used=false` et exigent une tâche déjà admise avec réservation Scheduler. Ils ne constituent donc ni le gateway SDF pré-admission ni une preuve d'usage E5.
- `config/components.ini` laisse `execution_components` vide pour la composition durable du service Love. Les neuf laboratoires génériques restent des déclarations et des sondes, pas des providers de visite.
- `requirements.txt` ne rend pas OpenVINO ni Transformers obligatoires ; leur disponibilité réelle est une preuve d'installation, distincte de la présence du pipeline dans le code.

**Conséquence de mise en œuvre :** réutiliser le builder E5 et ses contrats, mais raccorder son cycle de vie au composant/runtime canonique existant. Le backend LLM et le premier provider de laboratoire doivent être identifiés et validés séparément avant leur implémentation ; aucun serveur, modèle, package, provider ou runtime n'est supposé installé sur la seule base d'un nom de configuration.

Les références techniques détaillées sont conservées dans :
- [Espace de travail, sérialisation et circulation des contextes](WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md) ;
- [Mémoire sémantique spécialisée — E5, PostgreSQL et Qdrant](SPECIALIST_SEMANTIC_MEMORY.md) ;
- [Laboratoires spécialisés et exécution des recherches](LABORATORIES_AND_RESEARCH_EXECUTION.md) ;
- [Plan de câblage runtime de bout en bout](AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md) ;
- [Plan de développement du spécialiste SDF](SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md) ;
- [Audit de câblage du spécialiste SDF](../history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md).

Les suffixes de certains noms de ces sources sont conservés comme références historiques ; ils ne constituent pas la nomenclature des phases de livraison.

## État de reprise et estimation Phase 1 — 21 décembre 2026

> **Portée historique :** le relevé ci-dessous conserve les constats du
> 21 décembre 2026. Ses formulations initiales sur un handoff dans
> `run_tick()` sont remplacées par l'état opérationnel actualisé dans ce
> relevé : l'entrée SDF démarre par l'invocation cellulaire Poubelle → SDF
> prévue par la règle 0300, tandis que le runtime externally-managed A ne doit
> pas être superposé à Scheduler B.


L'audit croisé des sources, plans, règles 0295–0299, composition OpenRC,
Scheduler B, intake A8, moteur SDF et projecteur de graphe conduit au statut
suivant :

- **Confirmé dans son périmètre :** l'échange Issue/Copilot/server-context,
  la vérification de filiation et le stockage/readback de l'intake A8 ; le moteur
  SDF pur, ses codecs/checkpoints/reprise ; les opérations cellulaires de
  consultation, LLM et persistance des reçus d'analyse ; la mémoire personnelle
  E5/Qdrant réhydratée par SQL ; le projecteur pur vers `SchedulerTaskGraph`,
  le garde-fou Pareto et l'écriture/readback du graphe initial par le composant
  PostgreSQL existant.
- **Test utilisateur confirmé historiquement :** après le commit
  `c763ee15`, six tests ciblant le readback orientation/intake et la règle
  SDF 0297 avaient été confirmés. Cette validation ne vaut pas validation des
  raccords ajoutés depuis.
- **Clarification de processus :** la règle 0300, notamment son point 18 qui
  remplace les formulations antérieures, fixe le déclenchement actif
  GitExchange → SDF → Poubelle → SDF. L'intake et l'invocation sont persistés
  et relus avant le message cellulaire Poubelle → SDF. Aucun claim, tick ou
  `run_tick()` du runtime externally-managed n'est le déclencheur de l'analyse
  initiale.
- **Encore non raccordé à l'exécution Scheduler B :** le SDF actif reconstruit
  le candidat depuis l'Issue humaine, traite l'orientation Copilot comme un
  simple indice, découvre les catalogues et exécutants, produit des blueprints
  pré-admission, exécute l'analyse LLM puis, lorsque les conditions configurées
  le permettent, `SDFResearchSpecialist.analyze()` avec reçus d'opérations et
  checkpoints durables. Les deux exécutants natifs Love existent déjà comme
  composants indépendants de la Gare ; leurs identités, capacités et backends
  sont observés par le SDF. Ils n'acceptent toutefois que les commandes
  cellulaires émises par `scheduler:main` avec tâche admise, réservation et
  contrat I/O/DataHandle correspondant. Le SDF ne transmet pas encore de plan
  exécutable à B. Les blueprints restent bloqués faute du mapping explicite
  `task_type_ref` → `command_type + capability_ref + contract_version`,
  du binding exact au HandlerCatalog actif et du profil de ressources.
- **À prouver :** un binding HandlerCatalog compatible avec les types/contrats
  produits par les plans SDF, puis l'admission, l'exécution cellulaire des
  composants concernés sous Scheduler B, la continuation READY sur le graphe,
  le livrable final durable, la publication autorisée et le cycle OpenRC complet.

Le point d'entrée actif est le chemin cellulaire défini par la règle 0300 :
GitExchange transmet le candidat au SDF ; le SDF décide de demander à Poubelle
la validation et la persistance de l'intake ; après readback exact de
l'invocation, Poubelle adresse le SDF par `CELL_MESSAGE`. Le SDF relit les
références, digests et le texte de l'Issue humaine, puis effectue son analyse.
Ce trajet ne doit pas être déplacé dans le tick d'un runtime A.

Le SDF possède son `ComponentCellAccess` et consulte les catalogues par le
chemin cellulaire ; les opérations LLM, consultations et résultats d'analyse
s'appuient sur les clients et l'autorité PostgreSQL existants. La mémoire E5
personnelle est distincte de l'inférence générative ; Qdrant fournit des
références de rappel et SQL réhydrate les contenus. Les checkpoints SDF
restaurent le run lié à l'intake et à sa révision exacte.

Le projecteur de plans et `PostgreSqlCellClient.put_initial_graph()` existent,
mais ne peuvent pas rendre exécutable un blueprint bloqué. Le HandlerCatalog B
actif contient les dix handlers historiques Love, non des handlers SDF ; le
mapping de commande/capacité/version, le provider concret et le profil de
ressources ne sont pas encore établis pour une tâche SDF. Le flag
`handler_admission.enabled=false` reste donc cohérent. Il ne faut ni inventer
un handler, ni réutiliser un handler Love incompatible, ni appeler directement
le store DB-API PostgreSQL.

Les mentions historiques du chemin `claim_or_resume_active()` /
`SchedulerCanonicalBoundedCycle.run()` décrivent le runtime
externally-managed antérieur. Le contrat d'adaptabilité interdit de superposer
ce `run_tick()` à `Scheduler.run()`. Les transactions et la continuation qui
seront réutilisées doivent être portées par le Scheduler B canonique, les
proxies existants et le composant PostgreSQL cellulaire.

### Estimation d'effort restant

Estimation de travail d'ingénierie, pas une date de livraison : **14 à 22
jours-personne**, répartis en six tranches qui pourront se chevaucher
partiellement :

| Tranche | Travail restant | Estimation |
|---|---|---:|
| 1. Handoff des plans SDF vers B | établir le mapping métier réel tâche/commande/capacité/version/contrats/provider/profil, puis raccorder au Scheduler B la projection pure et l'écriture/readback du graphe par le client PostgreSQL cellulaire ; ne pas réutiliser le tick externe A | 2–3 j |
| 2. Qualification LLM et analyse SDF | qualifier par des tests métier le modèle génératif actuellement expérimental, consolider la provenance/readback et vérifier la robustesse des opérations LLM cellulaires déjà utilisées par l'analyse initiale et `analyze()` | 3–5 j |
| 3. E5 et mémoire personnelle | composer les enfants E5/Qdrant/SQL réels, utiliser le profil E5 et l'espace personnel, vérifier autorisations et réhydratation | 2–4 j |
| 4. Plans et graphe Scheduler | mapping explicite des plans vers un laboratoire/provider réel, validation HandlerCatalog, choix Pareto non ambigu, projection et readback initial | 2–3 j |
| 5. Exécution et livrable | un spécialiste métier, un provider/laboratoire réel, reçus, annulation/clôture, résultat et artefact final durables, publication Git autorisée | 3–5 j |
| 6. Validation installée | tests de panne/reprise, PostgreSQL, Qdrant/E5, Cell Lens, OpenRC/cgroup et cycle complet de référence | 2–3 j |

Le risque principal porte sur la découverte et la qualification d'un provider
laboratoire réellement exploitable et sur la qualité du backend génératif.
Si aucun provider installé ne convient ou si le modèle LLM doit être remplacé,
l'effort peut dépasser cette fourchette. La Phase 1 ne sera close qu'après une
requête réelle traversant toutes ses frontières sur `bareaux`, pas à la
présence de classes ou à la réussite de tests unitaires isolés.

La règle de reprise est [0300 — handoff SDF pré-admission et construction du
graphe Scheduler B](../history/code-rules/0300_sdf_preadmission_scheduler_graph_handoff_rule.md).

## Phase 1 — Finalisation fonctionnelle du service minimum

### 1.1 Consolider les solutions déjà trouvées

- Reprendre les audits et implémentations déjà présents et tracer, pour chaque frontière, ce qui est seulement déclaré, codé, raccordé, testé et validé sur l'installation.
- Formaliser les solutions retenues : autorité unique Scheduler B, EventBus cellulaire, DataHandle/memfd, PostgreSQL unique, Qdrant reconstructible, séparation LLM/E5, contexte de travail et checkpoint racine.
- Aligner documents actifs, roadmap, Code Rules et tests de règles sur les décisions réellement verrouillées.
- Conserver les composants, providers, codecs et transports existants lorsqu'ils répondent déjà au besoin.
- Supprimer uniquement les accès directs ou chemins historiques qui bloquent le parcours vertical retenu, après preuve de leur remplacement.
- Produire une matrice courte des dépendances du service minimum et de leurs preuves d'acceptation.

**Sortie :** architecture de livraison cohérente, chemin cible unique et liste vérifiée des raccords bloquants. Cet audit reste borné au service minimum ; il ne devient pas un préalable général à toutes les extensions.

### 1.2 Terminer le moteur de cadrage et de raisonnement SDF, LLM et E5

- Raccorder le moteur SDF à des capacités réelles et autorisées.
- Fournir un `LLMSpecialistExecutor` réel au travers de la membrane existante ; ne pas utiliser Copilot comme gateway métier et ne pas confondre un faux exécuteur de test avec la production.
- Utiliser le LLM pour analyser, consulter, comparer et proposer des variantes structurées, en conservant modèle, version, protocole, contexte et provenance.
- Utiliser E5 pour l'encodage et le rappel sémantique, pas comme moteur génératif ni comme autorité de validation.
- Composer au minimum un profil E5 adapté au spécialiste retenu, avec espace vectoriel versionné, tokenizer, préfixes, pooling, dimension et normalisation cohérents.
- Créer et utiliser pour ce spécialiste un `SpecialistMemorySpace` de portée
  `personal`, propriétaire explicite `specialist_ref`, attaché à son ou ses
  profils E5. Le profil reste la capacité d'encodage ; l'espace est la
  frontière logique de propriété et de portée.
- Persister et relire l'identité de cet espace personnel, son propriétaire,
  ses références de profils E5, sa portée et sa révision via le composant
  d'autorité PostgreSQL et le `PostgreSqlCellClient` existants. Qdrant ne
  conserve que la projection ; aucune seconde connexion SQL ni aucun store
  parallèle n'est créé.
- Matérialiser sous chaque spécialiste les composants standard qui portent
  ses responsabilités propres. Pour E5, chaque spécialiste consommateur
  possède son composant E5 dédié, ses profils/configuration/mémoire et son
  cycle de vie ; les profils sont des contrats, pas des composants par rôle.
  Garder PostgreSQL et Qdrant comme composants de service globaux partagés ;
  Qdrant reçoit un binding qdrant-client réel et l'authorizer PostgreSQL.
  Chaque modèle génératif activé possède son LLMAccessComponent global et le
  spécialiste conserve ses clients cellulaires vers ces services. Réutiliser
  ComponentHierarchy, ComponentProxy et les accès cellulaires existants ;
  ne pas dupliquer les composants de service partagés.
- Pour chaque appel, transporter la commande et la corrélation dans
  `CELL_MESSAGE`, le corps texte/vecteur/candidats/contexte par
  `DataHandle`/memfd, et tracer producteur, destinataire, profil, espace
  mémoire et handle. Qdrant retourne des références candidates ; PostgreSQL
  réhydrate et vérifie avant la génération LLM.
- Fournir au service Qdrant un `SpecialistMemoryScopeAuthorizer` réel qui
  vérifie l'identité du composant appelant dans `ComponentHierarchy`, le
  propriétaire personnel ou les membres du projet/espace commun et les
  politiques durables. Le contexte transmis en métadonnées EventBus est une
  déclaration à contrôler, jamais une preuve d'autorisation ; l'absence de
  vérificateur doit maintenir le service fermé.
- Relier ce profil au pipeline OpenVINO réel, à Qdrant pour le rappel, puis à PostgreSQL pour réhydrater et vérifier les sources. Réutiliser `MultilingualE5SmallPipelineFactory` et son test d'intégration local ; ne pas réutiliser le compositeur tool-bounded qui crée un Scheduler distinct.
- Terminer les évaluations multidimensionnelles SDF, les critères explicites, les budgets, l'ordre du front, les reçus idempotents, la sélection Pareto et le rapport typé.
- Le composant SDF actif appelle maintenant `SDFResearchSpecialist.analyze()` depuis l'invocation cellulaire Poubelle → SDF lorsque l'analyse initiale a été relue et que le budget configuré est disponible. Le writer, la restauration du dernier checkpoint et la réconciliation des reçus passent par `PostgreSqlCellClient`. Ces checkpoints décrivent le run de recherche SDF lié à l'intake ; ils ne sont pas les checkpoints d'une `SchedulerTaskAttempt`. Lorsque les plans SDF seront admis et lancés, leur frontière de reprise devra être corrélée aux tâches/tentatives canoniques B sans fusionner les deux identités ni modifier le contexte d'un lot engagé.
- Garder le résultat SDF consultatif : Scheduler B seul transforme une proposition acceptée en graphe de tâches, décide de l'admission et lance l'exécution.

Le socle logiciel de persistance et de vérification personnelle est
maintenant matérialisé par les méthodes `put_specialist_memory_space()` et
`get_specialist_memory_space()` du `PostgreSqlCellClient`, ainsi que par
`PostgreSqlSpecialistMemoryScopeAuthorizer`. Les écritures réutilisent les
objets/révisions SQL génériques et leur readback vérifie les profils E5 et
leurs digests. Le vérificateur consulte l'ascendance réelle du composant
appelant dans `ComponentHierarchy`; il refuse encore les portées projet et
partagée. Aucun `owner_scientist_ref` n'est autorisé tant qu'un binding
explicite et vérifié avec `owner_specialist_ref` n'est pas disponible ; les
deux types d'identité ne sont jamais rapprochés par suffixe. L'écriture SQL de cette tranche est limitée à la portée
`personal` et exige que le composant écrivain soit le spécialiste propriétaire
ou un de ses descendants réels dans le `ComponentHierarchy`. Les portées
`project` et `shared` restent à la phase 2.
Cette tranche de code n'est pas encore une preuve de PostgreSQL
réel ni de composition OpenRC : le test d'intégration opt-in, le binding
Qdrant réel et l'arbre d'enfants SDF restent à valider/raccorder.
La règle de mise en œuvre est [0298 — persistance SQL et autorisation des mémoires spécialisées](../history/code-rules/0298_specialist_semantic_memory_sql_authorization_rule.md).

La première mise en service n'exige pas tous les profils E5 ni l'entraînement de poids spécialisés. Elle exige au moins un usage E5 réel et mesuré, cohérent avec le spécialiste et la requête retenus. Le profil génératif LLM reste distinct du profil E5 d'embedding.


Le raccord d'inférence respecte la hiérarchie technique et métier :
OpenVINO Runtime exécute les modèles E5 compatibles ; OpenVINO GenAI fournit
l'API de génération du modèle LLM ; multilingual-e5-small reste un modèle
d'embeddings, et non un moteur ou un profil génératif. `RealOpenVINORuntime`
et le runtime GenAI conservent leurs interfaces spécifiques. La cible est une
frontière cellulaire d'inférence intégrée à la composition Scheduler B, avec
des opérations séparées d'embedding et de génération, le `BackendRegistry`
existant et le chargement paresseux des modèles. Aucun composant par modèle,
par profil E5 ou par fonction métier n'est créé. Le raccord réel par
`ComponentProxy`, CELL_MESSAGE et DataHandle/memfd doit être prouvé ; la
présence d'un backend local ou d'une factory ne suffit pas.

Le profil E5 minimum est rattaché à l'identité du spécialiste qui l'utilise
et à son rôle mémoire. Il conserve l'identité complète de l'espace vectoriel
(modèle et révision, tokenizer et révision, prétraitement, pooling, dimension,
normalisation, préfixes et métrique). Les mémoires des spécialistes restent
distinctes, même lorsque des profils réutilisent des poids identiques et un
espace vectoriel compatible. Le profil génératif LLM reste une configuration
séparée, avec ses propres modèle, révision, paramètres et provenance.

Le raccord SDF respecte son contrat asynchrone : `SDFResearchGateway`
est un port interne du moteur pur, implémenté par le composant racine SDF
avec ses clients cellulaires. Ce n'est pas un service ou composant Gateway.
Aucun appel direct inter-composants ni boucle asyncio imbriquée n'est admis.
Le SDF construit les laboratoires propres à la recherche en assemblant les
composants/providers disponibles, contrats I/O et budgets ; il relie ses plans
à leurs `laboratory_ref` et `ResearchSpecialistPlanBinding`. Scheduler B
vérifie les bindings/handlers, décide le graphe et l'admission. La génération
peut proposer des candidats structurés ; le spécialiste valide références et
filiation avant de produire un résultat SDF. Le LLM ne devient ni identité,
ni autorité de mémoire, ni autorité d'admission.

Le parcours conserve les cinq vues de contexte séparées : projet, travail,
mémoire scientifique, communication et exécution. Le work package vérifié
porte l'identité du traitement entrant ; le snapshot de travail fige sa
révision et les références utilisées. Le rappel E5 sélectionne des références
dans la mémoire du spécialiste ; Qdrant ne fournit que des candidats et
PostgreSQL réhydrate/vérifie leur contenu avant présentation au LLM. Les
objets vivants restent en mémoire ; le checkpoint persiste uniquement l'état
métier cohérent et les références nécessaires à la reprise.

**Sortie :** proposition SDF issue d'un vrai parcours LLM/E5, sourcée, bornée, relue et utilisable par Scheduler B.

### 1.3 Faire fonctionner une seule capacité spécialiste/laboratoire

- Auditer les providers déjà installés et les composants spécialistes disponibles.
- Retenir le premier couple spécialiste/laboratoire réellement exploitable pour une tâche simple.
- Si aucun provider existant ne convient, réaliser uniquement le provider concret nécessaire à cette tâche, dans la composition et les interfaces existantes.
- Vérifier contrats d'entrée/sortie, contexte, références de visite, dépendances runtime réinjectées et retour du résultat.
- Assurer annulation, clôture, idempotence et preuve de fin correspondant à la frontière effective.
- Utiliser le transport cellulaire existant entre composants ; pas d'appel direct caché, de provider factice ni de résolveur métier partagé en mémoire pour simuler la production.

Le SDF construit le laboratoire de recherche ; ses composants/providers restent des composants standard sous Scheduler B. Le laboratoire n'est pas un orchestrateur. Le SDF n'admet ni ne lance ses propres tâches.

**Sortie :** visite réelle d'un spécialiste dans un laboratoire, appelée par une tâche Scheduler B et restituant un résultat vérifié.

### 1.4 Relier le parcours durable et l'espace de travail minimal

- Relier commande GitHub autorisée et work package vérifié au cadrage SDF.
- Faire porter à Scheduler B le graphe minimal, la sélection, l'admission, la réservation, le lancement, la clôture et la continuation.
- Garder le même composant PostgreSQL, sa connexion possédée et le même `PostgreSqlCellClient`.
- Définir un snapshot racine limité au contexte et à l'état métier indispensables à la reprise de cette requête.
- Sérialiser identité de l'intervention, spécialiste, laboratoire, contexte exact, enfants nécessaires, résultats intermédiaires retenus et reçus d'effets externes.
- Reconstruire les objets par les codecs/factories existants et réinjecter EventBus, proxies, clients, modèles et ressources runtime ; ne jamais sérialiser ces ressources Python brutes.
- Ne créer une identité durable enfant ou une écriture SQL distincte que si partage, audit, provenance ou reprise indépendante le justifie.
- Relire et vérifier checkpoints, révisions, artefacts et résultats avant reprise ou restitution.

Le but de phase 1 n'est pas un sérialiseur récursif universel. Il est de restaurer correctement le seul graphe de travail nécessaire à une requête basique.

**Sortie :** requête dont le travail utile et les effets confirmés peuvent être retrouvés après interruption, sans rejouer aveuglément une opération externe.

### 1.5 Produire et restituer le livrable

- Construire le livrable final depuis les résultats et preuves relus.
- Conserver les références du projet, de la tâche, du spécialiste, de la visite, du laboratoire et des sources.
- Persister le résultat et les artefacts durables avec digests et provenance.
- Préparer la publication GitHub comme une mutation distincte et contrôlée.
- Exiger l'autorisation explicite avant toute publication ou mise à jour distante.
- Relire la publication et enregistrer sa preuve avant la clôture définitive.

Aucune publication automatique à chaque résultat, aucune promotion implicite d'une observation en connaissance validée et aucun enrichissement silencieux du projet ne sont introduits.

**Sortie :** livrable final vérifié, restituable et publiable sur autorisation.

### 1.6 Porte d'acceptation de la phase 1

La phase 1 est terminée seulement si une même demande simple traverse réellement toutes les frontières ci-dessus sur le runtime installé :

1. Issue humaine et artefacts d'entrée correctement reliés, validés et relus.
2. Work package durable, provenance et contexte exact vérifiés.
3. Cadrage SDF exécuté avec un LLM réel et au moins un profil E5 réellement chargé et utilisé.
4. Un espace mémoire personnel E5 explicite est utilisé : le vecteur est transmis à Qdrant par DataHandle/memfd, les candidats sont réhydratés et vérifiés depuis PostgreSQL, et les provenances sont démontrées.
5. L'identité de l'espace personnel, son propriétaire et ses profils E5 sont persistés puis relus via l'autorité PostgreSQL, avec leur révision et leurs références de provenance.
6. Le vérificateur d'accès personnel est actif : un enfant du spécialiste propriétaire peut consulter son espace, un autre spécialiste est refusé, et les refus sont prouvés. Les portées projet/commune restent une extension phase 2.
7. Choix de tâches et admission réalisés uniquement par Scheduler B.
8. Une tâche exécutée par un provider spécialiste/laboratoire réel, avec reçu de fin et réservation clôturée correctement.
9. Checkpoint relu et reprise testée sur le périmètre retenu, sans double effet externe.
10. Résultat et artefact final persistés, relus et liés à leur provenance.
11. Restitution Git contrôlée par une autorisation explicite et clôture durable vérifiée.
12. Tests unitaires, contrats, cellules et PostgreSQL réel réussis ; cycle OpenRC installé observé sur `bareaux`.

Un test de readiness, un faux backend, une classe présente, une configuration déclarative ou un test unitaire isolé ne suffisent pas à franchir cette porte.

**Périmètre volontairement limité :** un seul flux métier, un spécialiste effectivement invoqué, un laboratoire, un provider, un profil E5 nécessaire et les composants d'infrastructure strictement requis. Les neuf laboratoires déclarés ne sont pas tous activés. `handler_admission.enabled=false` reste en place tant que la capacité réelle et les paramètres validés ne permettent pas une activation ciblée ; `execution_components` ne reçoit jamais d'adaptateur factice. Aucun timeout, retry, profil de ressources ou coût n'est inventé.

## Phase 2 — Extension fonctionnelle du socle

La phase 2 commence après la porte d'acceptation de la phase 1. Chaque extension est ajoutée au parcours fonctionnel existant, avec son provider réel, ses contrats, ses tests et sa preuve de fonctionnement.

### 2.1 Généraliser les spécialistes, instances et espaces de travail

- Reconstruire plusieurs instances d'une même identité scientifique dans des visites et laboratoires différents.
- Sérialiser/réhydrater les composants et spécialistes qui participent réellement à ces graphes.
- Gérer relations entre objets enfants, partage explicite, ordre, cycles interdits et références durables nécessaires.
- Définir les arbres de possession spécialiste/enfants avec
  `ComponentHierarchy`, et les distinguer du graphe des messages cellulaires :
  un enfant appartient à un parent mais peut adresser tout service autorisé.
- Rendre observables les flux exacts : données UTF-8 vers E5, vecteurs E5 vers
  Qdrant, références candidates puis contenus vérifiés depuis PostgreSQL,
  prompt/contexte vers le LLM et réponse vers le spécialiste. Les corps
  transitent par memfd ; le contrôle et la corrélation par EventBus.
- Enrichir codecs/factories sans créer de sérialiseur universel ni persister chaque objet Python.
- Faire circuler plusieurs contextes projet, de travail, scientifique, communication et exécution sans les fusionner.
- Raccorder consultations croisées, transferts, changements de contexte, checkpoints et reprises aux frontières sûres.
- Étendre Cell Lens pour relier l'état E5 et les messages Qdrant par le même
  `query_ref`, et exposer pour chaque DataHandle son stockage, son schéma de
  contenu et sa zone. Distinguer ce lien sémantique du `correlation_id`
  EventBus et ne dessiner que les transports réellement observés.

### 2.2 Intégrer l'arbre hiérarchique et la pondération des composants

Réutiliser `ComponentHierarchy`, `ComponentPlacement` et
`ComponentResourceBudget`, puis prouver leur intégration à la Registry et au
cycle de vie des `ComponentProxy`.

- Arbre parent/enfant canonique, attributs explicitement héritables et références de rattachement.
- Héritage des parts relatives CPU, mémoire, I/O et PIDs calculées le long de l'ascendance.
- Cohérence entre hiérarchie logique, placement runtime et limites effectivement appliquées.
- Articulation avec cgroups v2 lorsque le composant et sa frontière d'exécution les rendent applicables.
- Preuves de mesure et d'application : une pondération contractuelle ne prouve pas une limite OS effectivement appliquée.

Le contrat de placement et ses parts relatives ne créent pas un cgroup par tâche, tentative ou PID. La composition runtime et les preuves système restent des critères distincts.

### 2.3 Ajouter les statistiques par composant et les pondérations fondées sur l'observation

Construire progressivement la vue statistique des composants et des EventCells à partir des états et observations publiés par les composants propriétaires : activité, disponibilité, fraîcheur, utilisation mesurée, capacités, demandes, interactions, résultats, qualité des réponses et erreurs. Délais et coûts ne sont ajoutés que lorsqu'ils sont réellement mesurés et définis.

Les pondérations dérivées conservent méthode, période, provenance, incertitude et domaine de validité. Elles éclairent sélection et allocation ; elles ne deviennent pas une autorité cachée et ne remplacent pas les politiques explicites du Scheduler.

Ne pas confondre ces statistiques avec les parts relatives de `ComponentResourceBudget`, ni avec la pondération scientifique des preuves.

### 2.4 Étendre les composants et les laboratoires

- Ajouter les composants nécessaires selon les besoins observés du service.
- Sélectionner les prochains laboratoires parmi les capacités réellement installées et pertinentes.
- Fournir chaque provider avec entrées/sorties typées, prérequis, dépendances, cycle de vie, annulation, clôture, idempotence et preuve.
- Raccorder un laboratoire à la composition Scheduler B et aux transports cellulaires existants avant de le déclarer opérationnel.
- Tester chaque logiciel/backend sur l'hôte réel ; une sonde de disponibilité ne vaut pas une exécution.
- Permettre progressivement des collaborations multi-spécialistes et multi-laboratoires.

Les neuf laboratoires configurés constituent un catalogue de capacités déclarées, pas une obligation de les activer tous ni une preuve de disponibilité. Chaque ajout est une tranche indépendante qui ne doit pas déstabiliser le parcours minimum.

### 2.5 Étendre la mémoire sémantique et l'évolution LLM/E5

- Ajouter les profils E5 nécessaires aux rôles de mémoire concepts, méthodes, preuves, expériences, problèmes et évaluations.
- Étendre `SpecialistMemorySpace` aux portées `project` et `shared`,
  avec membres spécialistes et références de politique explicites ; aucun
  partage de mémoire personnelle n'est implicite.
- Autoriser un espace mémoire logique à référencer plusieurs profils E5.
  Chaque profil conserve son propre espace vectoriel complet et projette dans
  la collection Qdrant compatible correspondante ; ne jamais comparer ni
  agréger directement les scores de profils incompatibles.
- Matérialiser les filtres Qdrant à partir de `memory_space_ref`,
  `profile_ref`, `specialist_ref`, `memory_type`, `embedding_space_ref`
  et, lorsque pertinent, `project_ref`. Les filtres accélèrent le rappel ;
  les autorisations sont revérifiées et les contenus relus dans PostgreSQL.
- Autoriser la recherche fédérée uniquement entre profils explicitement autorisés et vectoriellement compatibles.
- Reconstruire les projections Qdrant depuis les sources PostgreSQL et traiter les reçus/reprises de projection.
- Relier visuellement le profil E5 et l'espace mémoire personnel/projet/partagé
  aux projections Qdrant, sans journaliser les payloads, textes, vecteurs,
  URI/hash memfd ou contextes d'autorisation.
- Étendre les jeux de validation E5, la comparaison des versions et la détection de dérive.
- Conserver les propositions LLM avec modèles, versions, prompts, protocoles, sources et statuts de validation.
- Séparer l'enrichissement des mémoires, la validation des connaissances et l'entraînement/adaptation des poids E5.
- Ne déployer une évolution de poids qu'après corpus autorisé, tests indépendants, comparaison au modèle de référence, versionnement et retour arrière possible.

### 2.6 Développer la recherche collaborative et probabiliste

- Agréger les preuves multi-laboratoires avec provenance et déduplication.
- Détecter les contradictions, conserver les alternatives et appliquer la pondération scientifique décidée par l'opérateur.
- Comparer les évaluations uniquement lorsqu'elles sont calibrées et comparables.
- Étendre portefeuilles de méthodes, exploration/exploitation, variantes Pareto et recherches Monte-Carlo.
- Prendre en compte nouvelles observations et changements de contexte par lots et checkpoints reproductibles.
- Conserver solutions non optimales, échecs et résultats interrompus comme expériences qualifiées, sans promotion automatique.

### 2.7 Étendre les frontières d'exécution et la robustesse

- Ajouter les frontières `local_process` ou `remote_service` uniquement lorsqu'un provider réel les exige.
- Valider propriété des processus, identités de tentative, preuves de fin et libération atomique des ressources.
- Terminer le transfert interprocessus de descripteurs seulement si cette frontière est réellement utilisée, avec SCM_RIGHTS, corrélation, ACK et libération vérifiés.
- Renforcer tests de panne, reprise, concurrence, projection, fermeture, annulation et réconciliation.
- Étendre validation OpenRC/cgroups à chaque nouvelle frontière réellement composée.

## Distinctions de pondération à préserver

1. **Ressources de l'arbre des composants :** parts relatives CPU/mémoire/I/O/PIDs héritées le long de `ComponentHierarchy`.
2. **Statistiques et pondérations opérationnelles composants/EventCells :** signaux calculés à partir d'observations mesurées, avec méthode et fraîcheur explicites.
3. **Pondération scientifique des évidences multi-laboratoires :** décision métier explicite de l'opérateur, avec contradictions et poids canoniques ; elle ne pondère ni les composants ni leurs ressources.

Aucun de ces mécanismes ne remplace les décisions d'admission du Scheduler B.

## Invariants pendant les deux phases

- Un seul Scheduler : Scheduler B construit par `build_autonomous_scheduler()`.
- EventBus reste la partie transport cellulaire du Scheduler, pas un ordonnanceur secondaire.
- PostgreSQL est l'autorité durable et conserve sa connexion unique dans le composant existant.
- Qdrant reste une projection/récupération reconstructible ; les sources autoritatives sont relues et validées depuis PostgreSQL.
- Les communications inter-composants utilisent les contrats et transports cellulaires existants ; les gros contenus passent par DataHandle/memfd selon le besoin.
- Les composants et spécialistes n'admettent, ne lancent ni ne clôturent leurs propres tâches.
- Les contextes restent séparés ; les états temporaires ne sont pas promus sans validation explicite.
- Aucun provider fictif, store, manager, registre, bus, queue, worker SQL, connexion, couche de sérialisation ou autorité parallèle n'est ajouté.
- Les valeurs métier inconnues (timeouts, retry, profils, coûts, budgets, cadence) sont établies par audit et validation, jamais inventées.
- Toute avancée est documentée et assortie de tests de règles lorsque la règle est stabilisée.

## Porte de passage vers la phase 2

La phase 2 ne commence pas par l'activation simultanée de nombreux laboratoires. Elle commence quand la phase 1 a produit une requête complète basique reproductible, observable, persistée, relue et restituée. Le premier ajout de phase 2 doit démontrer qu'un nouveau composant ou laboratoire peut être intégré sans modifier les autorités ni casser ce parcours de référence.
