# Règle 0287 r16 r60 — liaison des composants OpenRC

1. Scheduler B est le Scheduler canonique unique du processus. Recevoir
   cette instance déjà construite par le lanceur ; ne jamais en construire une autre.
2. Ouvrir exactement une fondation installée r16-r59 autour de ce Scheduler.
3. Vérifier que le Scheduler de la fondation est l'objet injecté et que son
   Dispatcher/EventBus restent ceux du noyau canonique.
4. Construire les fournisseurs durables uniquement autour de cette fondation.
5. Exiger la même révision PostgreSQL et la même collection Qdrant configurée.
6. Exiger la dimension OpenVINO E5 de 384.
7. Ne créer aucun backend, Dispatcher, EventBus, queue, Registry, thread ou
   processus parallèle.
8. PostgreSQL reste l'autorité durable ; Qdrant reste projection et rappel.
9. Aucune file JSONL et aucun stockage interne JSON ne sont autorisés.
10. Fermer la fondation en ordre inverse lors d'un échec de composition.
11. OpenRC possède le processus, pas les décisions métier du Scheduler.
12. VisPy et PassiveSupervisor restent observation-only.

code_rule_review: done
code_rule_update_required: true
code_rule_reason: la fondation est désormais assemblée autour du Scheduler B injecté ; les ressources cellulaires Qdrant/OpenVINO restent à intégrer en 5.4.
