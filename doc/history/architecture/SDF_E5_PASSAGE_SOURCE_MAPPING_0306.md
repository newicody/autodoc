# Cartographie des passages mémoire SDF vers E5 — 0306

## Statut et constat sur la branche

Cette cartographie décrit les sources métier possibles des six profils mémoire du SDF et distingue les profils documentés des contenus réellement indexés. La première tranche active porte uniquement sur le profil personnel `problems` issu de l'objectif humain de l'intake.

Le constat ci-dessous est historique et correspond au commit `40ada1526d8aaa11b4860239c610bd1f9216fc05` :

- `SDFResearchSpecialistComponent.provision_personal_memory_space()` interroge le pair E5 pour obtenir son identité runtime, puis crée ou relit l'espace personnel et ses six profils dans PostgreSQL.
- `embed_specialist_memory_text()` sait relire un espace accepté, vérifier le propriétaire et le profil, puis transmettre au client E5 le texte que son appelant lui fournit. Cette méthode ne construit pas le texte métier.
- Le chemin `on_cell_message()` vérifie l'intake, construit le candidat racine, provisionne la mémoire, découvre les catalogues, puis persiste le blocage `sdf_gateway_not_composed`. Il ne lance pas encore le moteur SDF et n'appelle pas `embed_specialist_memory_text()`.
- Le composant SDF ne compose pas encore le client cellulaire Qdrant de mémoire et n'effectue donc pas de projection de passages issue de cet intake.

Le handshake `runtime_identity` n'est pas une indexation : il transmet l'opération et les métadonnées d'identité du pipeline, pas le corps de la demande à encoder. Les tests live E5 qui exercent `query` et `passage` valident le transport et l'inférence avec leurs textes de test ; ils ne prouvent pas que les textes métier de Git Exchange sont indexés.

## Règles communes d'un passage

1. E5 reçoit une chaîne UTF-8. Les objets SDF, mappings JSON, références SQL et métadonnées ne sont pas eux-mêmes des passages.
2. Un passage doit représenter un contenu métier cohérent et réhydraté depuis sa source autoritaire. Une référence seule, un digest ou une liste de références n'apporte pas le contenu à vectoriser.
3. Le client ajoute le préfixe adapté via `E5Text` : `passage:` pour un contenu mémoire, `query:` pour une recherche. L'appelant déclare le même rôle ; un préfixe explicite contradictoire est refusé. Ne pas préfixer deux fois le texte.
4. Chaque passage doit garder une référence de source stable, une référence d'objet SQL, une provenance vérifiable et le profil mémoire exact. Le texte brut et le vecteur ne doivent pas être recopiés dans les métadonnées JSON du `CELL_MESSAGE`.
5. Le profil courant impose 128 tokens maximum. La limite de transport de 256 KiB n'est pas une politique de découpage documentaire. Une politique de segmentation, de digest par segment et de reconstruction de provenance reste à définir avant d'indexer de longs documents.
6. La validation SQL et l'autorisation cellulaire précèdent l'embedding et la projection. Une sortie proposée, une orientation Copilot ou un objet non accepté ne devient pas une connaissance validée du seul fait qu'elle a été vectorisée.

## Sources admissibles par profil

| Profil | Contenu à encoder | Sources métier existantes | Conditions et limites |
|---|---|---|---|
| `problems` | Formulation du problème, objectif humain, critères de réussite, contraintes et questions non résolues. | Issue humaine autoritative relue ; `parsed_request.objective`, `success_criteria`, `constraints`, `context_level` ; objectif et contraintes des `SpecialistTaskRequest` ; problèmes explicitement conservés par une analyse acceptée. | C'est le profil dont les sources initiales sont déjà présentes dans l'intake. Il faut néanmoins créer/relire l'objet mémoire SQL accepté avant l'embedding. Le hint Copilot (orientation consultative issue de l'artefact) ne doit pas être incorporé comme autorité. |
| `concepts` | Définitions, vocabulaire métier, taxonomies et relations nommées. | Objets ou artefacts scientifiques acceptés qui définissent explicitement ces notions. | Aucun objet conceptuel SDF dédié n'est défini dans `sdf_specialist.py`. Le `rationale` d'un candidat ou l'objectif d'une tâche ne suffit pas à fabriquer une définition. Les sources doivent être identifiées et réhydratées. |
| `methods` | Méthodes, protocoles, procédures, stratégies, outils et conditions d'application. | Descripteur ou contenu autoritatif résolu à partir de `SDFConsultation.method_ref`, et définitions de méthodes effectivement référencées par les tâches. | `method_ref`, `capability`, `task_type_ref` et les références de contrats sont des identifiants, pas des descriptions. Ne pas vectoriser ces seuls identifiants. Il faut relire le contenu descriptif associé. |
| `evidence` | Observations, extraits de sources, résultats probants, contradictions et limites. | Contenus réhydratés depuis les références de `SDFMetricScore.evidence_refs`, `SDFCandidateAssessment.evidence_refs`, `SDFConsultation.evidence_refs` et `SpecialistTaskResult.evidence_refs`, ainsi que les artefacts vérifiés. | Les références de preuve seules ne sont pas du texte probant. Conserver source, emplacement/extrait, digest et filiation ; ne pas paraphraser une preuve sans conserver le lien vers l'original. |
| `evaluation` | Évaluations comparables et multidimensionnelles, incertitudes, risques, limites et justifications. | `SDFCandidateAssessment.summary` et ses `SDFMetricScore` : `dimension_ref`, `value`, `direction`, `confidence`, `assessor_ref`, `method_ref`, `assessed_at`, `evidence_refs`, `rationale`. | Conserver les dimensions et leur direction séparément. Ne pas réduire plusieurs scores à un score agrégé, ne pas supprimer la confiance, la méthode ou les preuves. Les évaluations doivent être persistées et acceptées avant projection. |
| `experiences` | Travaux terminés, réussites, échecs, résultats partiels et leçons réutilisables. | `SpecialistTaskResult` : `status`, `human_representation`, contenu métier utile de `machine_payload`, `artifact_refs`, `evidence_refs` et `provenance_refs`. | Une proposition de plan, un candidat pré-admission ou une tâche non exécutée n'est pas une expérience. N'inclure que les résultats terminaux persistés, relus et assortis de leur statut et de leur provenance. |

Les catégories suivent les rôles définis dans `SPECIALIST_SEMANTIC_MEMORY.md`. Cette table précise leur correspondance avec les contrats SDF ; elle n'ajoute pas six magasins ni six composants.

## Ordre de disponibilité dans le cycle SDF

- **Intake validé** : les champs de la demande humaine permettent de préparer une entrée `problems`. La première tranche runtime actuelle construit et persiste le passage depuis `intake.study.objective`, puis l'encode réellement via E5. Sa projection Qdrant dépend de la composition explicite du composant partagé et de l'autorisation d'écriture installée.
- **Candidat et plans** : `SDFPlanCandidate.rationale` et les `SpecialistTaskPlan` apportent du contexte de proposition. Ils restent des candidats de recherche pré-admission ; ils ne doivent pas être promus automatiquement en mémoire d'expérience ou en connaissance acceptée.
- **Consultations et évaluations** : les recommandations, contraintes, méthodes, scores et références de preuves alimenteront `methods`, `problems`, `evidence` et `evaluation` après validation et persistance de leurs contenus sources.
- **Résultats de tâches** : les `SpecialistTaskResult` terminaux pourront alimenter `experiences`, puis éventuellement fournir des concepts, méthodes ou preuves qualifiés.
- **Concepts** : ils ne deviennent indexables que lorsqu'un résultat ou artefact autoritatif porte réellement une définition, une taxonomie ou une relation conceptuelle.

## Passage de la mémoire à Qdrant

Le parcours attendu réutilise les frontières existantes :

1. Lire l'objet et son contenu acceptés depuis PostgreSQL par `PostgreSqlCellClient`.
2. Construire un texte de passage depuis le contenu métier, avec sa référence source et son type mémoire ; ne pas encoder un identifiant seul.
3. Encoder via `SDFResearchSpecialistComponent.embed_specialist_memory_text()` et le composant E5 dédié au SDF.
4. Projeter le vecteur via `SpecialistMemoryQdrantCellClient.project()` et le composant Qdrant partagé. Les arguments de projection comprennent le point, la référence d'embedding, la source, la référence SQL, l'espace mémoire et le profil.
5. Conserver le reçu et l'état de projection sous l'autorité PostgreSQL. Qdrant ne retourne que des références candidates ; le contenu restitué est réhydraté et autorisé depuis SQL.

Il ne faut pas injecter le client Qdrant ou le runtime E5 dans le SDF, appeler un composant directement en Python, ni introduire un magasin ou un transport parallèle.

## Première tranche — passage `problems`

La première tranche runtime construit un seul passage depuis `intake.study.objective`, après vérification qu'il est identique à l'objectif du `SpecialistTaskRequest` relu. Ce champ a déjà été recoupé avec l'objectif humain de l'Issue autoritative dans le chemin d'intake SDF.

Le passage conserve le texte de l'objectif, son digest, le profil `problems`, la référence de l'intake, la révision d'intake, la demande autoritative et l'artefact sujet. L'objet SQL immuable est écrit en premier. Après l'embedding, une révision acceptée qui a la révision d'intake pour parent commit le passage et l'identité E5 (requête, profil, espace vectoriel, empreintes et dimension) ; le readback vérifie l'objet et la révision ensemble. Le texte envoyé à E5 est exactement l'objectif, avec le rôle `passage` ajouté par `E5Text`. Le corps complet de l'Issue, le titre, les identifiants, les critères non réhydratés et l'orientation Copilot ne sont pas concaténés au passage.

L'embedding réel est produit par `embed_specialist_memory_text()` au travers du composant E5 dédié. Le reçu d'embedding et son identité technique sont consignés dans les métadonnées de la révision finale ; les valeurs vectorielles ne sont pas écrites dans PostgreSQL.

Lorsque le composant Qdrant partagé est explicitement fourni à `build_autonomous_scheduler(specialist_memory_qdrant_component=...)`, la Gare active le client cellulaire Qdrant du SDF sans lui injecter le composant ni son binding. En mode named-vector, le binding cible directement la collection physique canonique `qdrant.physical_collection` attestée par le runtime installé ; l'alias `qdrant.collection_alias` reste différé et n'est ni créé ni activé par ce parcours. Le SDF projette le vecteur E5 via `SpecialistMemoryQdrantCellClient.project()`, par `CELL_MESSAGE` et memfd. La projection utilise des références déterministes de point et de projection, dérivées du suffixe SHA-256 du `passage_ref`, la source SQL (`sql:<passage_ref>`), l'espace personnel et le profil exacts. Les références du contexte, de la révision et de la projection sont recalculées depuis ce suffixe et ne sont pas ajoutées aux métadonnées de l'objet source : un rejeu conserve ainsi l'identité immuable des passages déjà persistés. Après l'accusé de réception Qdrant, SDF écrit `VectorProjectionMetadata` dans PostgreSQL, la relit, puis vérifie le bundle de révision. PostgreSQL conserve uniquement les références, digests et identité du modèle/profil ; aucune valeur vectorielle n'est persistée en SQL.

La projection Qdrant est postérieure au commit SQL de l'objet et de la révision acceptés. Une indisponibilité, un refus d'autorisation ou un échec du contrôle d'effet Qdrant laisse le passage accepté dans PostgreSQL et produit un reçu de projection non vérifié ; aucun droit d'écriture n'est contourné et aucune admission Scheduler n'en découle. Le statut `embedded` signifie donc que E5 a réussi ; `projected` n'est déclaré que lorsque l'écriture Qdrant et son readback SQL ont été vérifiés.

Le recall `recall_specialist_memory_passages()` utilise un embedding E5 avec le rôle `query`, puis demande à Qdrant uniquement des références candidates. SDF relit chaque objet et son bundle de révision dans PostgreSQL, revérifie le digest du corps, la portée personnelle, le propriétaire SDF, le profil, l'état accepté, la membership active et l'identité de la projection SQL avant de restituer le texte. Les candidats étrangers, périmés, incomplets ou divergents sont rejetés ; Qdrant ne fournit jamais le contenu faisant autorité.

Le test live Git Exchange/SDF/PostgreSQL conserve son mode de base avec `AUTODOC_RUN_POSTGRESQL_INTEGRATION=1`. Le même test exerce en plus le chemin Qdrant réel lorsque `AUTODOC_RUN_QDRANT_INTEGRATION=1` et que la configuration installée autorise explicitement à la fois la recherche et l'écriture Qdrant. Il vérifie alors la composition du composant partagé dans Scheduler B, la projection réelle, la métadonnée SQL et le recall réhydraté. Si l'un des deux effets n'est pas activé, cette variante est ignorée plutôt que de contourner la politique.

Les profils `evidence` et `evaluation` pourront suivre lorsque le gateway produira des consultations et assessments persistés. `methods` et `concepts` nécessitent les descripteurs/contenus sources résolus. `experiences` attend des résultats de tâches effectivement terminées.

Le passage `problems` issu de l'objectif humain est le premier contenu métier envoyé au runtime E5 après son readback SQL. Le gateway SDF reste bloqué et aucun intake n'est admis. La mémoire personnelle ne sera considérée comme opérationnelle que lorsque la composition Qdrant, la projection réelle, le recall autorisé et la réhydratation SQL auront tous été validés sur le runtime installé.
