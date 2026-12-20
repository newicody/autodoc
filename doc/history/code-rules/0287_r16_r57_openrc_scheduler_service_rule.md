# Règle 0287 r16 r57 — service OpenRC du Scheduler canonique

1. OpenRC possède uniquement le processus, le PID, le démarrage, l'arrêt et le
   redémarrage.
2. Le service réutilise exactement un Scheduler canonique injecté et ne crée
   aucun second Scheduler, Dispatcher ou EventBus.
3. La boucle appelle uniquement le runtime `externally-managed` déjà composé,
   avec une borne explicite de tâches par tick.
4. PostgreSQL reste l'autorité durable. Aucun stockage interne JSON et aucune
   file JSONL ne servent de queue, de graphe ou d'état canonique.
5. ControlFS et `/dev/shm` restent un plan rapide ; Qdrant reste projection et
   rappel.
6. La fabrique de backends est explicite sous forme `module:function`. Aucun
   backend réel n'est chargé implicitement par le noyau.
7. SIGTERM et SIGINT demandent un arrêt coopératif. Le service appelle
   `Scheduler.shutdown()` puis rejoint la tâche `Scheduler.run()` avant la
   fermeture des backends.
8. Les valeurs de secret restent vides dans les INI versionnés ; les secrets
   actifs sont fournis par les mécanismes locaux prévus. OpenRC ne charge
   aucun fichier d'environnement applicatif.
9. VisPy, PassiveSupervisor et EventBus restent observation-only.
10. Le PID file de service et son répertoire restent root-owned ; le compte Scheduler ne peut ni remplacer le fichier ni contrôler le PID cible de l'arrêt root. Les répertoires de journaux et d'état utilisés par le Scheduler sont distincts et peuvent lui appartenir.
11. Tout chemin relatif lu depuis `paths.ini` et utilisé par la composition
    canonique est ancré sur `paths.repository_root`, jamais sur
    `config_root.parent` ; les chemins absolus restent inchangés.

code_rule_review: done
code_rule_update_required: true
code_rule_reason: nouvelle frontière de propriété de processus OpenRC, sans modification du noyau Scheduler.
