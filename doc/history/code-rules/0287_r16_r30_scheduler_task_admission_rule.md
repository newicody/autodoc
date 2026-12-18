# Règle r16-r30 — admission pure des tâches Scheduler

1. Le planificateur ne modifie jamais SchedulerTask, un budget, un inventaire ou
   une ressource réelle.
2. Le budget global de commande borne au minimum les étapes Scheduler, les
   visites de spécialistes et la durée totale.
3. Le budget de tâche doit être corrélé à `task_ref` et porter exactement le
   même `max_attempts` que la tâche.
4. Le profil de ressources est résolu avant l’admission depuis le descripteur du
   handler ; r16-r30 ne crée aucun registre global implicite.
5. La priorité effective est calculée par politique explicite. Le vieillissement
   empêche la famine sans dépasser la priorité maximale autorisée.
6. Le backoff est entier, déterministe et borné. Aucun hasard ou horloge cachée
   n’est consulté.
7. Une admission produit seulement une réservation proposée et digestée. Elle
   n’ouvre ni SQL, Qdrant, OpenVINO, `/dev/shm`, ControlProxy ou laboratoire.
8. Le Scheduler vivant applique seul le plan, réalise les transitions et
   persiste les effets via les ports autorisés.
9. Aucun JSON ou JSONL interne n’est une autorité. JSON reste réservé aux
   frontières externes telles que GitHub.
10. EventBus, PassiveSupervisor et VisPy observent les décisions sans les
    influencer.


11. Le snapshot SQL `SchedulerTaskAdmissionSqlSnapshot` est une lecture
    descriptive des budgets de commande déjà persistés et de l'inventaire réel.
    Elle exige une commande claimée par le Scheduler demandeur, borne
    l'inventaire à 256 ressources et ne crée ni budget, ni réservation, ni
    candidate, ni plan.
12. Le snapshot SQL ne résout pas les politiques timeout/retry/équité ni les
    exigences d'un profil de ressources. Ces valeurs doivent provenir d'un
    contrat ou d'une configuration explicitement autorisée ; aucune fixture de
    test ni valeur par défaut implicite ne peut devenir une politique runtime.
13. La lecture se fait via le composant PostgreSQL existant sur
    `CELL_MESSAGE`. Elle ne transmet jamais la connexion DB-API au Scheduler
    et n'ajoute ni table candidate/plan, ni store, ni connexion SQL.

14. Le moteur initial `SchedulerResourceEngine` vérifie uniquement les profils
    déclarés contre l'inventaire courant (ressource présente, capacité non
    réservée suffisante). Il ne calcule aucun score prédictif et ne transforme
    jamais une absence d'inventaire en capacité disponible.
15. Le planificateur d'admission réutilise ce moteur avant de proposer une
    réservation. Le commit transactionnel SQL reste l'autorité effective de
    réservation et de passage à `RUNNING`.
16. `config/scheduler.ini` est lu via ConfigObj par le `main()` de l'application
    Python, avant la composition du Scheduler. Le même `main()` charge
    `config/components.ini` et transmet les sections des neuf laboratoires à
    `build_autonomous_scheduler()`. Aucun composant ne lit individuellement
    un fichier INI. Les anciens profils `config/laboratories/*.ini` ont été
    retirés après migration. `.var/config/love_installed_runtime.ini` reste
    une configuration privée distincte, inchangée et hors des quatre fichiers
    globaux. Le chargement de `language_models.ini` et `paths.ini` reste à
    réaliser. Le script de supervision OpenRC ne lit aucun INI et ne dépend
    pas de ConfigObj. La fabrique runtime installée doit accepter
    `scheduler_settings` et réutiliser ces politiques dans le cycle existant.
    Les secrets restent hors des fichiers globaux.
17. Le backoff initial est exponentiel, déterministe (2, 4, 8, 16 secondes,
    puis croissance jusqu'au plafond configuré). La limite de tentatives reste
    celle du budget durable de chaque tâche ; le fichier ne remplace pas ce
    budget.
