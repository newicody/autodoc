# Règle 0302 — Accès cellulaire aux modèles LLM

1. Chaque modèle LLM activé possède exactement un composant d'accès global, identifié par une référence de composant stable et enregistré comme racine dans le Registry canonique de Scheduler B. Il n'est pas enfant du spécialiste qui l'utilise.
2. Le composant d'accès porte le runtime du modèle, un `InferenceAdapter` et le `BackendRegistry` existants. Un composant par modèle permet un cycle de vie, un état, une politique d'appel et une qualification propres à ce modèle ; aucun registry, manager ou pool supplémentaire n'est ajouté.
3. Les paramètres du modèle proviennent de `config/language_models.ini`, ses chemins de `config/paths.ini`. Aucun chemin local, modèle, device ou profil n'est codé en dur dans le spécialiste ou dans Scheduler.
4. Le composant reçoit uniquement des `CELL_MESSAGE` provenant de son allowlist explicite. Le texte du prompt transite par `DataHandle`/memfd avec schéma, taille et digest vérifiés ; le contexte JSON ne contient que des métadonnées structurées.
5. Le résultat de génération est retourné comme texte UTF-8 dans un DataHandle distinct. La réponse contient les références, digests, modèle, backend et métadonnées de qualification. Le composant ne persiste pas le résultat et ne modifie aucun objet PostgreSQL.
6. Le SDF garde un client cellulaire vers les composants LLM configurés. Il ne possède ni leur runtime, ni leur registre de backend, ni leurs ressources OpenVINO ; il adresse le composant par `ComponentCellAccess.request_cell()`.
7. Le LLM est un fournisseur de génération, jamais une autorité de preuve, de validation, d'identité spécialiste ou d'admission. Le SDF valide le résultat et ses références avant de l'utiliser.
8. Un modèle `experimental` peut être sollicité uniquement par un appel explicitement autorisé comme expérimental. Il ne peut pas être traité comme `production_qualified`. La qualification ne découle ni d'un chargement réussi ni d'une réponse générée.
9. OpenVINO GenAI est un backend possible, non une dépendance du noyau. D'autres backends pourront implémenter la même frontière sans modifier le SDF, Scheduler ou EventBus.
10. Ne créer ni EventBus, Scheduler, Dispatcher, transport, service d'inférence parallèle ou accès direct inter-composants. Tous les composants restent enregistrés derrière les ComponentProxy du Scheduler B.

La règle couvre la couche d'accès au modèle ; le gateway scientifique SDF, ses prompts métier, l'évaluation structurée, les budgets et les reçus durables sont spécifiés séparément dans le plan SDF.
