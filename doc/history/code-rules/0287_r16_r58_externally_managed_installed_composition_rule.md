# Règle 0287 r16 r58 — composition installée externally-managed

1. La composition utilise exactement le Scheduler canonique unique injecté.
2. OpenRC possède le processus, pas les décisions métier.
3. PostgreSQL reste l'autorité durable ; aucune file JSONL ne peut le remplacer.
4. Aucun stockage interne JSON ne porte les commandes ou le graphe Scheduler.
5. Qdrant reste projection/rappel et OpenVINO reste un port d'embedding injecté.
6. Le runtime doit cataloguer exactement les dix handlers existants.
7. Le cycle borné doit recevoir ses stores et son step runner explicitement.
8. Aucune PriorityQueue, aucun Dispatcher, aucun EventBus et aucun second
   Scheduler ne doivent être construits dans cette composition.
9. Le mode `externally-managed` est obligatoire et toute divergence échoue fermée.
10. Les fermetures de backends sont possédées par le bundle OpenRC en ordre inverse.
11. L'observateur Cell Lens est un abonné passif au seul EventBus canonique ; il ne collecte pas de matériel et ne republie aucune cellule.
12. La composition n'instancie pas de collecteur matériel parallèle et ne greffe aucun attribut opérationnel dynamique au Scheduler.
13. Les producteurs conservent leurs observations localement ; les lots matériels et eBPF ne sont sélectionnés et transmis que sur requête explicite, avec acquittement explicite.
14. Dans la composition installée, `scheduler.ini` est la source de `max_admissions_per_cycle` ; la valeur traverse explicitement `SchedulerRuntimeSettings`, `OpenRcSchedulerServiceSettings` et `SchedulerCanonicalCycleBound`. La valeur autorisée reste strictement `1` ; ne pas s'appuyer sur la valeur par défaut du contrat de borne.
15. Le pont Cell Lens reçoit explicitement depuis `paths.ini` les chemins distincts `cell_lens_journal` et `cell_lens_transport_journal`. Les deux chemins relatifs sont ancrés sur `repository_root` ; aucun nom de journal de transport n'est déduit implicitement.
