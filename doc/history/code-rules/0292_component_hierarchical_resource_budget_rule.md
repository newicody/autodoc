# Règle 0292 — Budgets relatifs hérités par la hiérarchie des composants

1. La hiérarchie est celle de `ComponentHierarchy` et `Registry.hierarchy`; ne pas créer un second registre ou un gestionnaire de hiérarchie.
2. Chaque `ComponentPlacement` porte des parts relatives CPU, mémoire, I/O et PID dans l'intervalle strict (0, 1]. Une part absente vaut 1.0.
3. Le budget effectif d'un composant est le produit des parts de tous ses ancêtres depuis la racine MissiPy jusqu'au composant. Le Scheduler l'expose par `effective_component_resource_budget(component_ref)` pour les décisions de politique ; un enfant ne peut jamais dépasser son plafond hérité.
4. Le contrat calcule des parts effectives relatives à la référence ; il ne prétend pas appliquer des quotas système.
5. Les proxies Python co-localisés dans le PID Scheduler ne reçoivent pas de cgroup indépendant. Le placement cgroup actuel doit viser une vraie frontière de processus, notamment les sous-processus dont LocalProcess possède le cycle de vie.
6. LocalProcess a un unique parent de placement. Les appelants supplémentaires sont une ACL ; leurs restrictions plus fortes appartiennent à l'admission/allocation Scheduler, sans quotas OS indépendants non démontrés.
7. L'application cgroups v2 exige contrôleurs délégués, permissions, écriture/lecture des fichiers cpu.max, memory.max, io.max et pids.max, ainsi que vérification de l'appartenance effective du processus. Le diagnostic `tools/audit_local_process_cgroup_v2.py` est strictement en lecture seule et vérifie aussi la contrainte no-internal-process avant toute création de sous-groupe.
8. Aucun cgroup par tâche, tentative ou PID n'est créé. La télémétrie et les budgets calculés ne sont jamais présentés comme une preuve de limitation effective.
9. Les tests doivent couvrir les parts valides, le rejet des valeurs invalides, le calcul multi-niveau, le round-trip, l'intégration au registre canonique et la lecture du budget effectif par le Scheduler.
10. Un lookup Scheduler d'une référence inconnue lève `KeyError` avant de construire `Registry.hierarchy`; l'invariant de hiérarchie non vide reste inchangé.
