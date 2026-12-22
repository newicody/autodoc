# Audit de disponibilité de l'analyse initiale LLM du SDF — 0304

Date : 22 décembre 2026  
Branche : `docs/unification-027x`

## Conclusion

L'instance LLM configurée et son transport cellulaire sont déjà
composés comme composant racine indépendant du SDF. Chaque modèle activé
possède sa propre instance, enregistrée par Scheduler B sur l'EventBus partagé ;
le Scheduler construit actuellement une seule instance, car un seul modèle génératif est activé. Le
SDF est le premier spécialiste consommateur et l'adresse par CELL_MESSAGE ; il
ne possède pas le composant LLM. En revanche, la première analyse d'intake ne
l'appelle pas encore. La configuration opérationnelle, le contrat de sortie
et la preuve durable du résultat doivent être définis avant l'activation.

## Éléments présents

- `build_autonomous_scheduler()` compose une instance `LLMAccessComponent` par modèle génératif activé depuis `config/language_models.ini`. Chaque instance possède un seul runtime, son `BackendRegistry` et son `InferenceAdapter`.
- Chaque instance reçoit l'allowlist dérivée des spécialistes racines réellement décrits par la Gare ; tous peuvent l'appeler via `CELL_MESSAGE`. Le SDF est le premier consommateur.
- `SDFResearchSpecialistComponent.bind_cell_access()` construit un client cellulaire léger par modèle et cible la `component_ref` correspondante ; il ne possède ni composant LLM ni runtime.
- `SDFResearchSpecialistComponent.generate_with_llm()` utilise ce client sur `CELL_MESSAGE` et vérifie la qualification, le statut de production et la révision du modèle.
- Le garde-fou refuse par défaut un modèle qui n'est pas `qualified` ; l'appelant doit explicitement autoriser un modèle expérimental.
- `LLMAccessCellClient.generate()` transporte le prompt et le résultat par DataHandle/memfd et vérifie l'identité, la corrélation, la taille et les digests.
- Le modèle actuellement déclaré est `model:qwen3-1.7b-int4-ov`, qualification `experimental`, révision locale non épinglée et plafond de génération configuré à 512 tokens.

## Éléments absents ou non raccordés

- `on_cell_message()` vérifie l'intake, reconstruit le candidat racine, lit les catalogues et construit les blueprints, puis persiste `blocked / sdf_gateway_not_composed`. Il ne l'appelle pas encore : il n'appelle pas `generate_with_llm()`.
- Aucun contrat de sortie propre à l'interprétation initiale ne valide encore un objet structuré (compréhension, propositions Copilot, inconnues, hypothèses, axes, questions et prochaines étapes).
- `config/language_models.ini` ne fournit pas de délai d'appel SDF. Le client cellulaire exige pourtant un `timeout` explicite. Aucun délai ne doit être repris arbitrairement du polling Git Exchange ou du Scheduler.
- Aucun budget d'appels LLM propre à cette première interprétation n'est défini. `max_new_tokens` borne la taille de génération, pas le nombre d'appels ni le budget de recherche SDF.
- Le composant LLM retourne un résultat corrélé via memfd, mais ne publie pas de reçu durable d'opération réconciliable après redémarrage.
- La persistance d'intake SDF conserve l'objet de requête et l'historique append-only des statuts. Elle ne persiste pas encore un résultat d'interprétation avec son modèle, sa qualification, son digest de prompt, son digest de sortie et son readback.
- Une interruption après génération mais avant persistance rend le résultat ambigu. Le système ne doit pas régénérer silencieusement et compter l'opération deux fois.

## Séquence requise avant activation

1. Déclarer explicitement le modèle SDF, son opt-in expérimental, le délai de requête et le plafond d'appels correspondant à la première interprétation. L'absence d'une valeur garde l'appel désactivé ; aucun défaut métier n'est ajouté.
2. Définir un contrat JSON strict et versionné pour l'interprétation. Les références connues doivent être distinguées des suggestions non vérifiées ; le LLM ne peut fabriquer ni preuve, ni disponibilité, ni autorisation.
3. Enregistrer durablement l'intention d'appel avant génération, puis persister le résultat typé et sa provenance dans le contexte PostgreSQL existant, avec readback exact.
4. Si l'appel a été commencé mais que le résultat durable est absent, bloquer la reprise comme ambiguë au lieu de rappeler automatiquement le modèle.
5. Conserver le rapport d'interprétation comme proposition pré-admission. Ne pas le confondre avec `SDFResearchSpecialist.analyze()`, dont le gateway, les reçus providers et le budget de recherche restent des prérequis distincts.

## Décisions préservées

- Le LLM est un outil de proposition, jamais une autorité de preuve.
- Le modèle Qwen demeure expérimental tant qu'il n'est pas qualifié.
- E5 reste un embedder et n'est pas substitué au LLM.
- Aucun composant, Scheduler, gateway runtime, bus, worker ou store parallèle n'est créé.
- Scheduler B reste seul maître de l'admission et de l'exécution.
- Les laboratoires exécutables et la Bibliothèque indépendante restent hors de cette première tranche.
