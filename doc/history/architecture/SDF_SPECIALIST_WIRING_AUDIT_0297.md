# Audit de câblage du spécialiste SDF — 0297

## 1. Périmètre et méthode

Audit statique des sources et tests de la branche `docs/unification-027x`, après validation locale des tests documentaires 0296/0297. Aucun code runtime n'a été modifié et aucun test runtime n'est déclaré exécuté dans cet audit.

Sources principales relues :
- `src/contracts/sdf_specialist.py`
- `src/experts/sdf_research_specialist.py`
- `tests/test_sdf_research_specialist.py`
- `src/context/autonomous_scheduler_openrc_service_0289.py`
- `src/context/configured_laboratory_component_0289.py`
- `src/context/specialist_laboratory_message_v2_0287.py`
- `src/context/specialist_laboratory_request_codec_0289.py`
- `src/context/native_love_laboratory_first_specialist_0287.py`
- `src/context/native_love_laboratory_second_specialist_0287.py`
- `src/context/native_love_laboratory_scheduler_binding_0287.py`
- `src/context/native_love_laboratory_collaboration_scheduler_binding_0287.py`
- `src/context/github_research_love_grouped_specialist_pipeline_0287.py`
- `src/context/research_scientist_durable_0287.py`
- `src/context/love_postgresql_authority_component_0287.py`
- `src/context/postgresql_cell_client_0287.py`
- `src/context/love_installed_runtime_factory_0287.py`
- `config/components.ini`
- `config/love_installed_runtime.ini`
- `config/scheduler.ini`
- `config/language_models.ini`

## 2. Conclusion synthétique

Le moteur SDF est **présent et testé unitairement**, mais il n'est **ni composé dans Scheduler B, ni raccordé à une passerelle réelle, ni durablement enregistré comme cycle SDF**.

Le blocage n'est pas l'absence de toute infrastructure cellulaire ou SQL : MissiPy dispose déjà de contrats de messages spécialiste/laboratoire, d'un codec, de composants natifs spécialisés, de `ComponentProxy`/EventBus, d'un client PostgreSQL cellulaire et d'une autorité SQL générique. Le manque est l'adaptation spécifique et vérifiable qui relie ces mécanismes au contrat `SDFResearchGateway`, sans les dupliquer.

## 3. Matrice source → port → preuve

| Frontière SDF | Code réellement présent | État observé | Manque précis |
|---|---|---|---|
| Contrats candidats | `contracts/sdf_specialist.py` : `SDFPlanCandidate`, `SDFCandidateAssessment`, `SDFConsultation`, `SDFSearchBudget`, `SDFSearchReport` | Présent | Pas de sérialisation canonique complète `to_mapping/from_mapping` pour ces objets |
| Boucle de recherche | `experts/sdf_research_specialist.py` : `SDFResearchSpecialist.analyze()`, Pareto, contrôles de budget | Présent | Aucun appel depuis le service Scheduler B canonique |
| Gateway | `SDFResearchGateway` est un `Protocol` avec `consult/assess/propose_variants` | Contrat seulement | Aucune implémentation concrète trouvée dans l'arbre source |
| Tests SDF | `tests/test_sdf_research_specialist.py` | Trois tests unitaires ; gateway local de test `_Gateway` | Aucun test d'adaptation cellulaire, de composition Scheduler, de persistance ou de cycle réel |
| Entrée de recherche | Le candidat porte `source_proposal_ref`, `work_package_ref`, `context_refs`, `evidence_refs` | Contrat présent | Aucun adaptateur audité ne transforme l'intake/proposition vérifiée en candidat racine SDF |
| Scheduler B | `build_autonomous_scheduler()` construit EventBus, Dispatcher, Registry, Scheduler, deux composants spécialistes Love et les neuf laboratoires configurés | Composition canonique présente | Aucun spécialiste SDF, handler SDF ou gateway SDF n'est construit/enregistré par cette fonction |
| Laboratoires déclarés | `ConfiguredLaboratoryComponent` charge capacités et probes logiciels | Métadonnées et détection présentes | Son contexte expose `load.status=not_connected`, `execution_backend=not_configured`; il répond au contexte/capacités/logiciels, pas à une visite exécutable |
| Fournisseurs natifs | Providers natifs Love première/deuxième spécialité et bindings Scheduler existants | Implémentations concrètes pour Love | Ils sont spécifiques au domaine Love et à leurs contrats ; aucun n'implémente `SDFResearchGateway` |
| Messages cellulaires | `SpecialistLaboratoryMessageV2`, conversations, artefacts et codec de réhydratation | Mécanismes réutilisables présents | Aucun codec/enveloppe SDF qui mappe les trois opérations gateway vers ces messages et vérifie leur provenance |
| Modèle | `language_models.ini` déclare `multilingual-e5-small`, tâche `embedding`, 384 dimensions ; runtime installé utilise OpenVINO/E5 | Embedding réel configuré | Aucun modèle génératif/évaluateur SDF déclaré dans ce catalogue ; E5 ne fournit pas `assess` ou `propose_variants` |
| Identité scientifique | `ResearchScientist` et `research_scientist_durable_0287.py` | Identité, capacités, aptitudes, expérience et connaissances persistables | Aucune extension SDF dédiée aux candidats, évaluations, consultations et rapports |
| Persistance SDF | Autorité PostgreSQL expose objets, révisions, relations et artefacts ; `PostgreSqlCellClient.execute()` existe | Primitives génériques présentes | Pas de sérialiseur, de fonction SDF persist/load, de reçu métier SDF ni de vérification de rejeu propre au rapport |
| Projection/recherche | Qdrant/OpenVINO/E5 sont raccordés dans le runtime Love installé pour d'autres flux | Infrastructure existante hors SDF | Pas de projection SDF identifiée ; elle n'est pas requise pour rendre le rapport SQL durable |
| Catalogue handlers | Pipeline Love groupé construit son propre `SchedulerHandlerCatalog` et quatre handlers Love | Pattern existant et limité à ce flux | Ce bootstrap n'est pas appelé par `build_autonomous_scheduler()` et ne déclare aucun handler SDF |
| Runtime installé | `love_installed_runtime_factory.build_runtime()` compose des ports importés pour les actions installées | Factory de ports existante | Ce runtime tool-bounded n'est pas la composition OpenRC Scheduler B ; ne pas y accrocher SDF comme raccourci |

## 4. Architecture de raccordement à retenir

Le gateway SDF devra être un adaptateur de contrats, pas un nouveau sous-système :

1. recevoir le candidat et les limites fournis au spécialiste par le flux autorisé ;
2. convertir les consultations en messages spécialiste/laboratoire v2 sur les routes cellulaires existantes ;
3. convertir les réponses vérifiées en `SDFConsultation` avec source, méthode, contraintes et références d'évidence ;
4. appeler un backend d'évaluation/variation réellement configuré et attesté ; l'absence de ce backend doit arrêter le cycle ;
5. appliquer les limites restantes avant chaque opération, puis retourner des objets typés au moteur SDF ;
6. sérialiser le rapport et ses objets dans l'autorité de contexte PostgreSQL existante via `PostgreSqlCellClient` ;
7. relire les mêmes références et vérifier digests, filiation, reçus et rejeu avant de remettre le résultat à Scheduler B.

Les opérations cellulaires doivent réutiliser le Scheduler, EventBus, ComponentProxy, DataHandle/memfd et les ACK existants. Aucun appel direct entre composants, nouveau bus, nouvelle queue ou connexion PostgreSQL n'est acceptable.

## 5. Questions techniques à résoudre avant le premier patch runtime

1. **Point d'entrée :** quelle opération Scheduler B déjà autorisée déclenche l'analyse SDF et fournit le contexte validé ? Ne pas déduire ce point du seul nom `source_proposal_ref`.
2. **Cibles de consultation :** quels spécialistes natifs réellement enregistrés sont éligibles à la consultation SDF, et quelles capacités précises sont exposées par leurs messages ?
3. **Laboratoires exécutables :** quels providers réels existent au-delà des composants déclaratifs ? Les probes logiciels ne suffisent pas.
4. **Évaluation et variation :** quel modèle ou moteur concret effectue le scoring et la génération de variantes ? E5 est exclu de ce rôle par sa tâche déclarée `embedding`.
5. **Budgets :** quelles valeurs validées couvrent candidats, profondeur, appels modèle, outils et consultations ? Les fixtures de tests ne sont pas des valeurs de production.
6. **Persistance :** quelles clés stables et relations append-only relient proposition, work package, candidat parent/enfant, assessment, consultation et rapport ? Définir le reçu et la stratégie d'idempotence.
7. **Admission :** SDF est-il une étape d'instruction pré-admission pilotée par Scheduler B ou une tâche explicitement admise ? La décision doit être matérialisée par l'autorité existante ; aucune admission implicite.

## 6. Ordre de réalisation

- A1 — figer les contrats d'entrée et la provenance du candidat racine ;
- A2 — établir l'inventaire exact des spécialistes/proxies réellement joignables et des messages qu'ils acceptent ;
- A3 — identifier/valider le backend d'évaluation et de variation ;
- A4 — définir sérialisation, persistance SQL, reçu, readback et rejeu ;
- A5 — écrire les tests de contrat du gateway avec ports cellulaires simulés au niveau test uniquement ;
- A6 — implémenter le gateway sur les composants réels identifiés, sans fallback fictif ;
- A7 — composer SDF dans Scheduler B au point d'invocation décidé ;
- A8 — démontrer un cycle bout en bout avec PostgreSQL réel, preuves de cellules et reprise.

Aucun patch runtime ne commence tant que A1 à A4 ne sont pas documentées et validées.

## 7. Statut

- Moteur SDF et contrats : **présents**.
- Test unitaire SDF : **présent**.
- Gateway de production : **absent de l'arbre source audité**.
- Composition SDF dans Scheduler B : **absente**.
- Exécution des laboratoires génériques : **non raccordée** par les composants configurés.
- Persistence/readback métier SDF : **absente**, primitives SQL génériques disponibles.
- Cycle SDF OpenRC : **non démontré**.
- Échange Copilot de contexte plateforme : **fonctionnel et préservé**, hors reconstruction.
