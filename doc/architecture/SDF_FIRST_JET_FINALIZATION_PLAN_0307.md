# Plan de finalisation du premier jet SDF — 0307

## Statut et base d'audit

- Date de révision : 28 décembre 2026.
- Dépôt : `newicody/autodoc`.
- Branche auditée : `docs/unification-027x`.
- HEAD de référence : `35a3bfe3ad482572f0bc3aceb0f07c3502985577`.
- Périmètre : premier parcours SDF utile, avec le minimum de composants et de logiciels réellement nécessaires.
- Ce document transforme les décisions de la révision « Go SDF » du 22 décembre en ordre de finalisation vérifiable. Il ne crée ni architecture parallèle ni nouveau composant par anticipation.

## 1. Décision de séquencement

La fin de `doc/ROADMAP.md`, section « Go SDF — actualisation du périmètre et ordre de livraison — 22 décembre 2026 », est la référence la plus récente pour la tranche SDF immédiate.

Elle précise que le SDF développe la solution issue de l'intake humain et de l'orientation Copilot, en exploitant les composants, outils, spécialistes et connaissances réellement disponibles. Le SDF formule des propositions et construit des plans/blueprints ; Scheduler B reste l'unique autorité du graphe exécutable, de l'admission, des réservations, du lancement et de l'exécution.

Cette révision place dans l'ordre :
1. l'utilisation cellulaire des composants indépendants Relay, Kiosk et Metro Opera ;
2. le LLM global, avec sorties structurées et qualification honnête ;
3. la mémoire personnelle E5 du SDF et son rappel SQL réhydraté via Qdrant ;
4. le vrai `SDFResearchGateway` interne au composant SDF, l'analyse, les variantes, les reçus et les checkpoints ;
5. l'exploitation de la proposition Copilot comme orientation consultative, confrontée aux capacités et preuves réelles ;
6. la remise du plan à Scheduler B après résolution exacte des capabilities, versions, contrats I/O et profils de ressources.

La construction effective d'un laboratoire exécutable et de ses providers, ainsi que la Bibliothèque, sont explicitement reportées à une phase ultérieure. Le premier jet ne doit donc pas intégrer une large collection de logiciels ni prétendre que les neuf laboratoires déclarés disposent déjà d'un backend.

### Réconciliation documentaire requise

Le plan `doc/architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md` décrit encore la phase fonctionnelle minimale comme exigeant immédiatement un spécialiste métier, un laboratoire et un provider réel, un livrable exécutable et une publication autorisée. Cette définition reste pertinente comme objectif d'achèvement opérationnel complet, mais elle ne reflète pas le nouvel ordre « Go SDF » pour la tranche immédiate.

Le plan `doc/architecture/SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md` et plusieurs états de `doc/ROADMAP.md` sont également antérieurs au raccord SDF actuel. Ils doivent être relus et réconciliés lorsque les étapes correspondantes seront finalisées, sans effacer les critères de clôture du parcours complet.

La distinction à conserver est donc :
- **Premier jet SDF** : intake vérifié → raisonnement SDF réel → mémoire utilisée → plans/blueprints sourcés → graphe Scheduler B préparé et remis à son autorité, avec admission uniquement lorsque les bindings et politiques sont effectivement valides.
- **Clôture d'exécution complète** : ajout ultérieur du minimum d'un provider/laboratoire réel, exécution métier admise, résultat terminal, livrable vérifié et publication explicitement autorisée.

Une admission réelle ne doit jamais être simulée. La règle 0300 maintient `handler_admission.enabled=false` tant que les providers et les politiques timeout/retry/ressources/budgets requis ne sont pas explicitement validés.

## 2. État de départ constaté au HEAD 35a3bfe3

### Acquis confirmés

| Capacité | État au HEAD audité |
|---|---|
| Scheduler B canonique | Composition centrale et enregistrement des composants derrière leurs ComponentProxy. |
| Gare | Compose la racine SDF avec ses composants standards indépendants. |
| Intake Git Exchange | Vérification de l'Issue humaine, de la filiation, de la provenance Copilot hint-only, persistance du work package et envoi cellulaire au SDF. |
| Invocation SDF | Identité immuable, enfant de révision SQL, statut append-only et readback. |
| E5 SDF | Composant dédié, identité de profil et encodage réel du passage humain via CELL_MESSAGE/memfd. |
| Qdrant | Composant partagé, authorizer PostgreSQL, projection et rappel ; la collection physique provisionnée est ciblée en mode named-vector. |
| Mémoire personnelle | Le contenu reste autoritaire dans PostgreSQL ; Qdrant fournit des candidats et la réhydratation SQL contrôle le contenu. |
| Catalogue des laboratoires | Les neuf composants de catalogue sont interrogés par CELL_MESSAGE ; les snapshots sont conservés dans le contexte vivant du SDF. |
| Blueprints | Le SDF produit des blueprints pré-admission, sans les déclarer exécutables. |
| Modèle de recherche SDF | `SDFResearchSpecialist.analyze()`, contrats de budget, Pareto, idempotence des opérations et reprise par checkpoints existent comme moteur pur. |
| Projection de graphe | Garde-fou Pareto, projecteur, bindings explicites et opération PostgreSQL cellulaire d'écriture/readback du graphe initial existent. |
| LLM | `LLMAccessComponent` et son client cellulaire sont composés dans Scheduler B. Le modèle Qwen3 configuré est expérimental. |

### Preuves locales communiquées par l'utilisateur

Sur le checkout `bareaux` après pull de `35a3bfe3` :
- Ruff ciblé sur le service Scheduler, son test de composition et la règle SDF : réussi.
- Tests ciblés de composition Qdrant nommé et règle SDF : 2 réussis.
- Intégration PostgreSQL sans projection Qdrant : 1 réussie.
- Intégration PostgreSQL avec projection/rappel Qdrant : 1 réussie.

Les deux avertissements SWIG rapportés sont des `DeprecationWarning`. Ces résultats valident l'ingestion, l'embedding, la projection/rappel et la réhydratation SQL testés ; ils ne valident pas encore l'analyse SDF en direct ni l'admission/exécution d'un graphe de développement.

### Blocages précis dans les sources

1. **Le moteur SDF n'est pas lancé.** `SDFResearchSpecialistComponent.on_cell_message()` vérifie l'intake, construit le candidat racine, provisionne la mémoire, écrit le passage E5, découvre les catalogues et construit les blueprints, puis persiste `blocked: sdf_gateway_not_composed`. Il n'instancie pas `SDFResearchSpecialist`, n'appelle pas `analyze()` et ne fournit aucun `SDFResearchGateway` réel.

2. **Le client LLM existe, mais il n'est pas utilisé par le moteur.** `generate_with_llm()` adresse le composant LLM par CELL_MESSAGE et vérifie la provenance/qualification, mais aucun gateway ne l'appelle. `config/language_models.ini` déclare Qwen3 en `experimental`, avec une révision locale non épinglée. Les sorties ne doivent pas être considérées comme qualifiées ni comme preuves ; l'autorisation expérimentale doit rester explicite et les résultats structurés doivent être validés par contrat.

3. **La mémoire est ingérée, mais son usage par l'analyse reste à prouver.** Le test d'intégration confirme le passage personnel et le parcours Qdrant/SQL. Le gateway doit maintenant appeler le rappel avec un rôle query, utiliser les contenus réhydratés depuis PostgreSQL et joindre leurs références/provenances au contexte d'analyse. Il ne doit jamais utiliser le texte ou le score Qdrant comme autorité.

4. **Relay, Kiosk et Metro Opera ne sont pas traçables dans la composition source auditée.** Leurs classes, références canoniques, fabriques, sections `config/components.ini` et clients/contrats cellulaires ne sont pas visibles dans l'arbre de la branche ni dans `build_autonomous_scheduler()`. Le catalogue de la branche ne permet donc pas encore de les adresser. Cela n'autorise pas à les reconstruire depuis SDF : leurs vraies sources et leurs contrats indépendants doivent être retrouvés avant de composer des clients SDF.

5. **Les consultations pré-admission sont absentes.** Les catalogues de capacités ne sont pas des avis de spécialistes. Les deux exécutants Love requièrent un statut d'admission et une réservation Scheduler pour leurs visites ; ils ne peuvent pas être détournés comme consultations pré-admission du gateway.

6. **Les blueprints restent volontairement bloqués.** `sdf_research_laboratory_blueprint.py` produit des associations candidates, puis pose les bloqueurs `scheduler_handler_catalog_mapping_unresolved`, `scheduler_resource_profile_not_resolved`, `scheduler_admission_required` et `provider_execution_not_proven`. Il ne crée ni binding ni graphe.

7. **Le catalogue Scheduler actif n'est pas un catalogue générique de tâches SDF.** `HANDLER_TYPES` contient les dix handlers du pipeline GitHub Research Love. Le projecteur exige un mapping explicite `task_type_ref → command_type + capability_ref + contract_version` et des contrats I/O exactement compatibles. Aucun mapping SDF générique n'est démontré. Il ne faut ni ajouter un onzième handler à l'invariant Love ni réutiliser un handler métier incompatible.

8. **L'admission globale est désactivée.** `config/scheduler.ini` conserve `handler_admission.enabled=false`. Le résolveur exige les dix configurations handler et les neuf profils de ressources explicitement définis. Aucun chiffre de timeout, retry, ressource ou charge ne doit être inventé pour ouvrir le chemin.

9. **L'intake applicatif est aujourd'hui spécialisé Love.** `accept_orientation()` construit un `LoveStudyRequest` et une tâche `task-type:love.concept_analysis` / `love.concept_analysis`. Cet adaptateur ne représente pas encore un intake générique de petit développement logiciel. Il faut préserver son parcours Love existant et fournir le contrat/adaptateur correspondant à un intake de développement, sans transformer le texte humain ni l'autorité Copilot.

10. **LocalProcess n'est pas un exécuteur de développement générique.** Son contrat limite les opérations à des commandes GitHub explicitement allowlistées ; il n'accepte ni exécutable ni argv arbitraire. Il ne doit pas être détourné pour lancer les outils de développement.

## 3. Invariants de conception et de mise en œuvre

- Un seul Scheduler B, un seul EventBus, un seul Dispatcher et le Registry canonique.
- Tous les composants utilisés sont indépendants et enregistrés par Scheduler B derrière leur propre ComponentProxy.
- SDF est le spécialiste racine. Il possède le raisonnement métier et construit ses blueprints ; il ne possède ni Relay, ni Kiosk, ni Metro Opera, ni E5, ni Qdrant, ni Git Exchange.
- `SDFResearchGateway` est un port fonctionnel interne injecté au moteur pur ; jamais un nouveau composant ou service runtime.
- Les interactions inter-composants utilisent les clients cellulaires existants. Les données volumineuses passent par DataHandle/memfd, pas dans des payloads JSON.
- Kiosk conserve un catalogue immuable/versionné ; une mise à jour crée une nouvelle version au lieu de muter l'historique.
- Les paramètres appris appartiennent à la mémoire/apprentissage des spécialistes, pas aux INI.
- E5 reste dédié au SDF ; Qdrant reste partagé ; PostgreSQL reste l'autorité durable.
- Aucune consultation fictive, aucun provider supposé depuis une probe, aucun résultat LLM accepté sans validation.
- Pas de bibliothèque, pas de déploiement des neuf laboratoires, pas d'intégration en masse de logiciels dans ce premier jet.
- Ne pas modifier le cycle de vie des composants indépendants ni les instancier dans SDF.
- Ne pas contourner les règles d'admission ou promouvoir une capacité expérimentale en production.

## 4. Plan de finalisation ordonné

### Étape 0 — Fermer les écarts de référence

**But :** rendre adressables les composants prévus par « Go SDF » sans en créer de doublons.

Travail :
- retrouver dans les sources effectivement utilisées par l'installation les références, contrats, fabriques et routes cellulaires de Relay, Kiosk et Metro Opera ;
- vérifier leur enregistrement indépendant par la composition canonique de Scheduler B ;
- vérifier les capacités réelles de chacun à partir de leur contexte cellulaire et non de leur seule déclaration ;
- si ces implémentations ne sont pas présentes dans le dépôt audité, arrêter l'intégration à cette frontière et établir leur source/version à intégrer ; ne pas inventer leurs contrats ni leur cycle de vie ;
- actualiser les docs de composition pour que les références canoniques soient retrouvables.

**Acceptation :** les trois références canoniques sont reliées à leurs vraies implémentations, chacune possède son proxy Scheduler B, et SDF peut les adresser par leurs contrats cellulaires sans les posséder.

### Étape 1 — Rendre le LLM réellement utilisable par SDF

Travail :
- utiliser le client LLM déjà composé depuis le futur gateway SDF ;
- construire un prompt borné à partir de l'intake humain, de son contexte accepté, de la proposition Copilot hint-only et des preuves disponibles ;
- imposer une réponse structurée correspondant aux contrats SDF : consultations/évaluation/candidats, hypothèses, limites, références et budgets ;
- valider strictement la structure, les types, les références et les digests avant de construire les objets SDF ;
- conserver la qualification `experimental` de Qwen3 ; autoriser explicitement ce mode contrôlé sans écrire `production_qualified=true` ni requalifier le modèle ;
- séparer génération, validation scientifique et autorité d'admission.

**Acceptation :** un test cellulaire réel prouve un appel SDF → LLMAccess → modèle, le retour DataHandle/memfd, les métadonnées de modèle/révision/qualification et le rejet d'une sortie structurée invalide. Le modèle reste expérimental.

### Étape 2 — Faire utiliser la mémoire E5 personnelle par l'analyse

Travail :
- appeler `recall_specialist_memory_passages()` depuis le contexte du gateway, avec l'identité et le profil `problems` du SDF ;
- inclure uniquement les passages réhydratés et vérifiés depuis PostgreSQL, leurs références et leur provenance dans le contexte du LLM ;
- conserver la séparation `query:` / `passage:` ;
- relier le rappel au work package exact et refuser les mémoires d'un autre propriétaire/espace ;
- garder les résultats et le contexte d'analyse vivants en mémoire ; ne persister que les checkpoints, reçus et résultats durables nécessaires.

**Acceptation :** le test montre qu'un passage antérieur personnel du SDF est retrouvé, relu depuis SQL et effectivement présent dans le contexte envoyé au gateway/LLM ; un contenu Qdrant sans objet SQL valide est rejeté.

### Étape 3 — Implémenter le vrai gateway dans le composant racine SDF

Travail :
- implémenter `recipient_ref`, `find_receipt`, `consult`, `assess` et `propose_variants` dans une classe interne/adaptateur du composant SDF ;
- router les consultations uniquement vers des services/capacités réellement disponibles et autorisés avant admission, identifiés à l'étape 0 ;
- ne jamais transformer une entrée du catalogue Kiosk ou un probe logiciel en consultation experte ;
- ne jamais appeler les exécutants Love comme consultations pré-admission ;
- générer des idempotency keys et digests stables, rechercher les reçus avant répétition et persister les reçus d'effets dans l'autorité PostgreSQL existante ;
- brancher le writer de checkpoints existant et la sélection du dernier checkpoint sur le client PostgreSQL cellulaire ;
- construire le moteur pur `SDFResearchSpecialist` avec son identité `ResearchScientist`, son gateway interne et un `SDFSearchBudget` explicitement fourni ;
- appeler `analyze()` depuis le traitement d'intake validé, sans admission préalable et sans boucle ou ordonnanceur parallèle ;
- persister/readback le rapport final et l'état d'invocation ; exposer des statuts réels dans `context()` au lieu des constantes `not_started/not_configured`.

**Acceptation :** un intake réel passe de `requested` à `started`, exécute consult/assess/propose_variants par les vrais clients cellulaires, utilise le checkpoint PostgreSQL, produit un rapport SDF vérifié et peut reprendre après interruption sans répéter un effet externe déjà acquitté.

### Étape 4 — Transformer le résultat SDF en proposition de graphe Scheduler B

Travail :
- exiger un candidat Pareto unique avec `require_unique_sdf_pareto_candidate()` ; une frontière multiple reste bloquée sans sélection explicite ;
- préserver les `SpecialistTaskPlan` et `SpecialistTaskRequest` sources ;
- construire chaque `ResearchSpecialistPlanBinding` avec le laboratoire réellement associé et les preuves correspondantes ;
- résoudre chaque tâche avec une clé explicite `command_type + capability_ref + contract_version` du HandlerCatalog actif et vérifier les contrats I/O exacts ;
- résoudre les profils de ressources et politiques réelles, sans défaut implicite ni valeurs inventées ;
- réutiliser `project_specialist_plans_to_scheduler_graph()` et `register_research_specialist_scheduler_graph()` ;
- écrire le graphe par `PostgreSqlCellClient.put_initial_graph()`, via le composant PostgreSQL et l'opération CELL_MESSAGE existante ; effectuer le readback exact avant toute continuation ;
- garder Scheduler B comme seul propriétaire de la décision d'admission.

**Acceptation :** une proposition SDF issue du rapport est projetée dans un graphe Scheduler B, persistée puis relue à l'identique. Aucun graphe n'est créé si le candidat, les bindings, les contrats ou les profils sont ambigus/incomplets.

**Barrière d'admission :** le flag `handler_admission.enabled=false` ne peut être modifié que lorsque les handlers effectivement nécessaires et leurs politiques sont validés selon la règle 0300. Le premier jet ne doit pas activer les dix handlers Love ni inventer un mapping SDF pour les réutiliser.

### Étape 5 — Fermer le premier jet SDF

Sur le même intake, le test intégré doit prouver :
1. l'autorité humaine et la provenance Copilot hint-only ;
2. la persistance/readback PostgreSQL/CAS et l'identité d'invocation ;
3. l'appel LLM réel, avec qualification explicite ;
4. l'utilisation réelle de la mémoire E5 personnelle et le rappel Qdrant → SQL ;
5. l'analyse SDF avec reçus idempotents, checkpoints et readback ;
6. le rapport, le candidat unique et les blueprints sourcés ;
7. le graphe Scheduler B persisté/readback ;
8. la décision Scheduler concernant l'admission, y compris un refus explicite si une politique reste non résolue ;
9. le rejeu de la même invocation sans duplication de résultats ou d'effets externes ;
10. l'observation du service OpenRC réel et du cycle de vie des composants.

La clôture du premier jet ne prétend pas qu'un laboratoire générique ou les neuf providers sont opérationnels. Cette limite doit rester visible dans les blueprints et les reçus.

## 5. Étape ultérieure : exécution d'un petit développement réel

Après clôture du premier jet SDF :
- choisir un seul développement pilote à partir d'un intake humain concret ;
- laisser le SDF identifier le minimum de spécialistes, de composants, de logiciels et de contexte nécessaires ;
- sélectionner un seul environnement/laboratoire et un provider seulement après vérification de leur disponibilité réelle ;
- ne développer que l'adaptation nécessaire à ce logiciel, en conservant son API, ses formats et son fonctionnement natifs ;
- faire admettre et exécuter les tâches par Scheduler B ;
- produire un résultat terminal vérifié, un livrable durable et une publication uniquement après autorisation explicite.

Cette étape ne justifie pas d'intégrer tout le catalogue logiciel ni de construire la Bibliothèque en avance.

## 6. Ordre de travail immédiat

La prochaine modification de code ne doit pas ajouter un faux gateway ou un faux provider. Elle doit d'abord fermer l'étape 0 : établir les véritables références et contrats cellulaires de Relay, Kiosk et Metro Opera dans la composition indépendante. En parallèle, la première unité SDF du gateway pourra être préparée uniquement sur les ports dont l'existence est prouvée.

Après cet inventaire, l'implémentation progresse dans l'ordre des étapes 1 à 4. Chaque étape ajoute un chemin réel et testable ; aucune n'annonce comme actif un élément qui demeure bloqué ou expérimental.
