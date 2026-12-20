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
16. Les quatre fichiers globaux ConfigObj sont chargés dans le `main()`
    Python par `load_application_configuration()` : `components.ini`,
    `scheduler.ini`, `language_models.ini` et `paths.ini`. Le contexte
    applicatif unique est transmis à `build_autonomous_scheduler()` ; la
    fabrique runtime reçoit également ce contexte et les paramètres typés du
    Scheduler. Aucun composant ne lit individuellement un fichier INI.
    `components.ini` contient les neuf profils migrés depuis
    `config/laboratories/*.ini`. `language_models.ini` décrit le profil E5
    sans recopier ses chemins. `paths.ini` ne contient que les chemins
    opérationnels déjà établis ; les chemins de modèles restent dans
    `.var/config/love_installed_runtime.ini`. Ce fichier privé est conservé
    à son emplacement et inchangé. OpenRC ne lit aucun INI et ne dépend pas
    de ConfigObj. Les secrets restent hors des fichiers globaux.
17. Le backoff initial est exponentiel, déterministe (2, 4, 8, 16 secondes,
    puis croissance jusqu'au plafond configuré). La limite de tentatives reste
    celle du budget durable de chaque tâche ; le fichier ne remplace pas ce
    budget.

18. Les dix handlers du bootstrap Love ont chacun une référence timeout et
    retry explicite ; neuf profils de ressources sont distincts, dont un
    partagé par les deux spécialistes. Une référence globale ne peut pas
    remplacer une référence de handler sans correspondance explicite qui
    conserve exactement le `policy_ref` exigé par le ticket de lancement.
19. Un profil de laboratoire n'est pas un `SchedulerResourceProfile`.
    L'admission exige des exigences explicites (`resource_ref`, quantité,
    exclusivité), un timeout par tentative et une charge de budget par
    catégorie de tâche. Aucune de ces valeurs ne doit être inventée à partir
    d'un nom de handler ou d'une fixture.
20. `max_admissions_per_cycle` est distinct de `max_task_steps` et doit
    atteindre le `SchedulerTaskAdmissionPlanner` du cycle Scheduler B.
    Une admission `DEFERRED` ne doit pas être relancée sans changement
    d'inventaire, de budget ou de fenêtre.
21. La compatibilité sync/async d'un protocole de lecteur ne prouve pas
    l'existence d'un lecteur cellulaire concret. `execution_components`
    reste vide jusqu'à ce que le lecteur et les dix providers soient réellement
    composés et testés.


22. La configuration `[handler_admission][enabled]` doit être explicite.
    Tant que les politiques timeout/retry des handlers, les profils de
    ressources, les charges de budget et le lecteur READY PostgreSQL ne sont
    pas intégralement résolus et composés, la valeur reste `false` et le
    chargeur runtime refuse `true`. Aucun flag ne peut contourner ce contrôle.

23. Le manifeste d'admission Love est dérivé des dix descripteurs
    `SchedulerHandler` concrets ; il ne recopie aucune politique runtime et
    ne fournit aucune valeur timeout, retry, ressource ou budget. Il vérifie
    dix références handler distinctes, dix références timeout distinctes,
    dix références retry distinctes et neuf profils distincts. Le seul profil
    partagé est celui des deux spécialistes. Toute modification du catalogue
    doit faire évoluer ce contrôle avant qu'une configuration puisse être
    considérée complète.

24. Le résolveur d'admission est dérivé du manifeste des descripteurs concrets.
    Il exige exactement les dix handlers et les neuf profils de ressources,
    vérifie l'égalité des références timeout/retry/profil, refuse les champs
    absents ou inconnus et retourne une vue immuable. Chaque entrée handler
    porte un timeout explicite, une politique retry typée, son profil et sa
    charge de budget explicite. Un profil partagé est déclaré une seule fois.
    Aucune valeur opérationnelle par défaut ni la politique retry globale ne
    peut compléter une entrée manquante. Les valeurs d'essai restent dans les
    tests ; le résolveur ne connecte aucun service et n'active pas le cycle.

25. Le lecteur READY PostgreSQL cellulaire consomme uniquement
    `PostgreSqlCellClient.load_task_admission_inputs()`. Il corrèle le snapshot,
    la commande signée, la tâche READY, le binding du catalogue et les références
    exactes du manifeste. Il construit en mémoire les budgets typés et utilise
    `SchedulerTaskAdmissionPlanner` sans SQL direct ni mutation. Le budget
    maximum lu de SQL doit correspondre au budget signé de la commande ; la
    transaction SQL de lancement reste seule autorisée à charger le budget,
    réserver les ressources et passer la tâche à `RUNNING`. Une décision
    `DEFERRED` ou `REJECTED` ne peut jamais atteindre le runner. Tant que le
    cycle ne sait pas ignorer les tâches différées et appliquer
    `max_admissions_per_cycle`, le lecteur ne doit pas être composé dans le
    runtime actif et le verrou reste désactivé.

26. Pour un arbitrage, résoudre en mémoire tous les bindings READY puis appeler
    une seule fois `load_task_admission_inputs()` pour l'ensemble des candidates.
    Ne jamais relire budget ou inventaire par tâche candidate. Le snapshot SQL
    reste frais à chaque arbitrage ; seul le commit atomique peut consommer le
    budget ou réserver les ressources.
