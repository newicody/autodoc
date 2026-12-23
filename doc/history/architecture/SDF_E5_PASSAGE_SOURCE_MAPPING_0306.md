# Cartographie des passages mémoire SDF vers E5 — 0306

## Statut et constat sur la branche

Cette cartographie décrit les sources métier possibles des six profils mémoire du SDF. Elle ne prétend pas que ces contenus sont déjà vectorisés.

Au commit `40ada1526d8aaa11b4860239c610bd1f9216fc05` :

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

- **Intake validé** : les champs de la demande humaine permettent de préparer une entrée `problems`. Les références et le texte source sont disponibles, mais aucun passage n'est aujourd'hui construit ni persisté pour E5.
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

L'embedding réel est produit par `embed_specialist_memory_text()` au travers du composant E5 dédié. Le reçu d'embedding et son identité technique sont consignés dans les métadonnées de la révision finale ; les valeurs vectorielles ne sont pas écrites dans PostgreSQL. Cette première tranche ne projette pas encore dans Qdrant : le service Qdrant partagé doit être explicitement composé dans Scheduler B avant l'appel à `SpecialistMemoryQdrantCellClient`.

Le test live Git Exchange/SDF/PostgreSQL doit vérifier l'objet, la révision et le readback SQL, puis le rôle `passage` et l'identité E5 réelle. Une unité ultérieure vérifiera la projection Qdrant réelle et le recall avec réhydratation SQL.

Les profils `evidence` et `evaluation` pourront suivre lorsque le gateway produira des consultations et assessments persistés. `methods` et `concepts` nécessitent les descripteurs/contenus sources résolus. `experiences` attend des résultats de tâches effectivement terminées.

Le passage `problems` issu de l'objectif humain est désormais le premier contenu métier envoyé au runtime E5 après son readback SQL. Le gateway SDF reste bloqué et aucun intake n'est admis. La mémoire personnelle ne sera considérée comme opérationnelle qu'après la projection Qdrant réelle, le recall autorisé et la réhydratation du contenu depuis SQL.
