# Règle 0295 — Intake Love typé depuis une demande GitHub humaine

1. La demande source est relue via l'opération REST allowlistée de LocalProcess ; son `request_artifact_ref` doit encore correspondre exactement au dépôt, numéro, horodatage, titre normalisé et corps de l'Issue initiale.
2. Le parser respecte `.github/ISSUE_TEMPLATE/research.yml` : `Question ou objectif`, `Résultat attendu` et `Niveau de contexte` sont obligatoires ; `Paramètres et précisions` est facultatif ; le niveau vaut `Complet`, `Condensé` ou `Minimal`.
3. `LoveStudyRequest.objective`, `success_criteria` et `constraints` sont dérivés exclusivement de l'Issue humaine. Le contenu Copilot reste une pièce consultative distincte et ne remplace pas les champs de la demande.
4. Le parent Love vient de `ManualInstalledRuntimeSettings.base_revision_ref`, déjà chargé et semé par le runtime installé. Il doit être retrouvé comme révision acceptée dans PostgreSQL ; aucune racine codée en dur ou créée par intake.
5. Construire les contrats `LoveStudyRequest`, `SpecialistTaskRequest` initiale et `LaboratoryVisitRequest` avec références déterministes et idempotentes. La tâche exige une soumission Scheduler et n'embarque aucune décision Scheduler.
6. Persister par `GitHubResearchLoveIntakePersistence` existant : CAS pour le texte, objet/révision PostgreSQL pour les mappings sans texte, DataHandle/memfd pour les octets, readbacks de référence, digest et taille. Un rejeu identique retrouve la même révision.
7. Le receiver publie uniquement les références durables par `SCHEDULER_RESEARCH_PROPOSAL`. La proposition demeure `proposal_only=true`, `execution_authorized=false`, `approval_state=proposed`.
8. Aucun handler, spécialiste, laboratoire, provider ou visite n'est lancé à ce stade. Une approbation humaine explicite et une admission atomique Scheduler restent nécessaires.
9. Aucun nouveau store, registre, bus, manager, Scheduler ou protocole de transport n'est introduit.
