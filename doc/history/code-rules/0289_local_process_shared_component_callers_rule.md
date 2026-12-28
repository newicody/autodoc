# Règle 0289 — LocalProcess comme service cellulaire partagé

1. `LocalProcessComponent` est un composant standard indépendant qui possède les sous-processus locaux allowlistés. Ce service cellulaire est partagé entre plusieurs composants, qui l'appellent via `ComponentCellAccess.request_cell()`.
2. `parent_component_ref` décrit le placement hiérarchique et les budgets hérités ; il ne constitue pas à lui seul la liste des appelants autorisés.
3. Dans la composition GitHub-intake actuelle, Poubelle (`component:poubelle`) est le parent hiérarchique de LocalProcess et son consommateur principal. GitExchange est un appelant additionnel explicitement autorisé (`component:git-exchange`).
4. Le parent hiérarchique est automatiquement considéré comme appelant autorisé ; tous les appelants supplémentaires doivent être déclarés dans `allowed_caller_component_refs`. La hiérarchie ne remplace jamais cette allowlist.
5. Le proxy appelant doit être dans son contexte d'exécution et estampiller `caller_component_ref` et `caller_execution_ref`. Le composant cible vérifie que la source de l'événement correspond à l'identité déclarée et à un appelant autorisé.
6. Les appels passent par le chemin cellulaire Scheduler/PolicyEngine/Dispatcher/EventBus existant ; aucune invocation directe d'un autre composant, aucun bus et aucun registre parallèles ne sont ajoutés.
7. L'accès multi-appelants ne permet jamais de fournir un exécutable, un shell, un répertoire de travail ou un `argv` arbitraire. Chaque opération reste décrite par `LocalProcessRequest` et explicitement allowlistée.
