# Règle — identité d'incarnation des processus Linux

1. Une identité de processus est le triplet immuable `boot_id`, `pid` et `start_time_ticks` (champ 22 de `/proc/<pid>/stat`). Un PID seul ne permet pas de distinguer la réutilisation d'un numéro.
2. La capture refuse un processus déjà sorti ou zombie. Le parseur procfs doit tolérer une parenthèse fermante dans le nom du processus.
3. Une incarnation est considérée terminée uniquement si le boot ID a changé, si le noyau expose un état zombie/sorti, si le même PID désigne une autre valeur `start_time_ticks`, ou si l'entrée procfs est absente et que `kill(pid, 0)` retourne `ESRCH`.
4. Une erreur de lecture procfs, un boot ID indisponible, une restriction de permission ou toute réponse noyau ambiguë produit `None` (inconnu), jamais une preuve de disparition. L'inconnu ne libère aucune réservation.
5. Le modèle typé vit dans le noyau et les fonctions d'observation dans le runtime. ControlProxy et la reprise Scheduler réutilisent cette même primitive ; aucune seconde identité, table de sessions, heartbeat ou ProcessManager n'est créé.
6. Le reçu de lancement Scheduler conserve l'identité uniquement pour les handlers `in_process`. Les frontières `local_process` et `remote_service` doivent être prouvées par leurs propriétaires respectifs.
7. Un reçu historique sans identité conserve son digest et son `transaction_ref` antérieurs. Le digest n'ajoute boot ID/PID/`starttime` que lorsqu'une identité complète est présente ; une identité partielle est refusée.
