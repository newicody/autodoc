# Règle 0287 — validation installée du point 5 OpenRC/cgroups v2

1. La configuration applicative canonique est chargée par Python depuis les cinq fichiers `config/components.ini`, `config/love_installed_runtime.ini`, `config/scheduler.ini`, `config/language_models.ini` et `config/paths.ini`. OpenRC ne lit aucun de ces fichiers.
2. Les paramètres PostgreSQL du runtime installé restent dans la section racine `[postgresql]` de `config/love_installed_runtime.ini`. Le secret local ne doit jamais être commité ; aucun `config.ini` ni ancien fichier `.var/config/love_installed_runtime.ini` n'est attendu.
3. Le service OpenRC root-owned conserve l'autorité de création et de nettoyage de l'arbre réservé `/sys/fs/cgroup/missipy.autodoc`. Les seules feuilles sont `scheduler` et `local-process` ; le Scheduler ne reçoit pas les droits de modification des contrôleurs ni des limites.
4. L'audit `tools/audit_local_process_cgroup_v2.py` est read-only, utilise les chemins centraux de `paths.ini` et doit être exécuté sous l'identité non-root du Scheduler avec le PID réel passé par `--pid`.
5. Le placement LocalProcess n'est prouvé que par un processus réellement lancé par le composant pendant une opération autorisée. Un processus arbitraire ou une simple présence du répertoire cgroup ne constitue pas une preuve.
6. L'arrêt OpenRC doit démontrer la disparition de l'arbre réservé : `cgroup.kill` si nécessaire, attente de `populated=0`, puis retrait des feuilles et du parent. Une anomalie bloque le nettoyage ; aucun effacement manuel d'un cgroup peuplé.
7. Aucun quota absolu CPU/mémoire/I/O/PIDs n'est inventé. Aucun cgroup par tâche, tentative, opération ou PID n'est créé.
8. Cette validation système ne clôt pas à elle seule le point 5 global : admission READY, fabrique installée, persistance/réhydratation, reprise et transport interprocessus restent des critères séparés.
9. Toute migration additive du schéma PostgreSQL (notamment les colonnes d'identité du Scheduler) est exécutée explicitement par `tools/install_postgresql_schema_0287.py` avant le démarrage du runtime. L'ouverture normale vérifie le schéma mais ne réalise aucun DDL.
