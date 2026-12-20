# Règle 0297 — Développement et raccordement du spécialiste SDF

1. Le périmètre courant est le spécialiste `research-scientist:sdf` / `specialist:sdf` uniquement. Les neuf autres handlers restent hors périmètre.
2. Préserver le cycle Copilot fonctionnel : `autodoc-controlled-research.yml`, `autodoc-copilot-orientation.yml`, `server-context.json`, `copilot-orientation.json` et polling Git Exchange. Ne pas le reconstruire ni renommer ses artefacts.
3. SDF instruit, consulte, compare et rapporte. Il ne crée pas de tâche exécutable, n'admet, ne lance et ne publie rien.
4. Scheduler B construit et possède l'unique autorité d'invocation, d'admission, de graphe, de priorité, de lancement et de clôture.
5. Le contrat `SDFResearchGateway` abstrait ne prouve pas l'existence d'une implémentation de production. Une passerelle concrète doit être identifiée et testée avant raccordement.
6. Les consultations passent par les composants/proxies cellulaires existants. EventBus transporte contrôle/corrélation/ACK ; DataHandle/memfd transporte les contenus volumineux.
7. Ne pas créer de Scheduler, EventBus, Dispatcher, queue, registry, manager, worker SQL, connexion PostgreSQL, store ou transport parallèle.
8. PostgreSQL reste l'autorité durable et utilise le composant, le binding, la connexion et le `PostgreSqlCellClient` existants.
9. Avant tout nouveau schéma, rechercher les contrats et tables de recherche/scientifique existants. Toute persistance SDF doit être append-only, idempotente et relue depuis SQL.
10. OpenVINO/E5 sert à l'embedding ; il ne doit pas être présenté comme un modèle génératif ou évaluateur sans preuve d'un modèle distinct configuré.
11. Une déclaration de laboratoire, un probe logiciel ou un composant activé ne prouve pas un backend disponible ou raccordé.
12. Les budgets SDF, délais, retry, ressources et charges sont des valeurs métier à valider ; ne jamais les inventer ou recopier depuis les fixtures.
13. Le point exact d'invocation SDF doit être explicite et sous contrôle Scheduler B. Aucun contournement de `handler_admission.enabled=false`.
14. Un résultat n'est terminé qu'après persistance SQL, reçu terminal et readback exact ; le rejeu doit être idempotent.
15. Qdrant est une projection reconstructible, jamais l'autorité du résultat SDF.
16. Avant toute implémentation runtime, terminer l'inventaire des sources, ports, providers, modèles, persistance et preuves de clôture.
17. Distinguer présent, raccordé, testé et validé en exploitation. Aucun statut supérieur n'est inféré d'une classe, d'une configuration ou d'un test isolé.

18. Le protocole `SDFResearchGateway` n'est pas une implémentation ; aucun gateway de production n'est déclaré tant qu'une classe concrète et ses routes cellulaires ne sont pas identifiées.
19. Les `ConfiguredLaboratoryComponent` ne sont que déclaratifs : `load.status=not_connected` et `execution_backend=not_configured` ne peuvent être présentés comme une capacité d'exécution.
20. Les providers natifs Love et le pipeline groupé Love ne sont pas des providers SDF ; ne pas les réutiliser hors de leurs contrats et domaines.
21. `language_models.ini` déclare E5 pour l'embedding ; E5 ne peut être considéré comme modèle d'évaluation ou de génération SDF. `LLMSpecialistAdapter` et `OpenVINOModelProfile(task=generation)` restent des membranes/profils tant qu'un exécuteur de production et le décodage requis ne sont pas raccordés.
22. Les objets SDF n'ont pas encore de sérialisation canonique ni de fonctions métier persist/load/readback ; les primitives génériques SQL ne suffisent pas à déclarer le rapport durable.
23. Le raccordement doit utiliser le Scheduler B et les composants/proxies cellulaires existants ; le runtime tool-bounded de `love_installed_runtime_factory` n'est pas un substitut à la composition OpenRC.
24. Aucun développement runtime SDF ne commence avant validation des entrées/provenances, cibles cellulaires, modèle d'évaluation/variation et contrat de persistance/rejeu.

25. Le contrat SDF est pré-admission. Le runner transactionnel READY ne peut être utilisé qu'après sélection, admission et réservation ; le point d'appel SDF doit être un hook pré-admission appartenant à Scheduler B.
26. `SCHEDULER_RESEARCH_PROPOSAL` reste une proposition non exécutable conservée par le Scheduler ; ne jamais en dériver directement un candidat ou une tâche. L'entrée SDF provient d'une commande `GitHubResearchSchedulerCommand` typée et autorisée, corrélée au work package, au contexte et aux preuves relus.
27. Les bindings historiques `LABORATORY_VISIT_REQUEST` via `Scheduler.emit()`/Dispatcher et `Request.reply` ne remplacent pas le runner transactionnel durable Scheduler B.
28. `SpecialistLaboratoryMessageV2` est un contrat de données ; aucune route SDF n'est considérée présente sans composant destinataire, consommateur réel, protocole accepté et preuve de réponse corrélée.
29. Réutiliser les opérations PostgreSQL génériques `context.object`, `context.relation`, `context.revision` et `context.artifact` avant tout nouveau schéma. Les objets/artefacts sont écrits séparément ; le commit de révision regroupe révision, parents et memberships, mais ne rend pas atomique l'ensemble du cycle SDF ni le CAS. Définir un readback et un rejeu qui détectent les écritures partielles.
30. Le bootstrap groupé existant exige exactement dix handlers. Ne pas y ajouter un onzième handler pour SDF ; respecter son rôle distinct de spécialiste pré-admission.
31. `SDFResearchSpecialist.analyze()` conserve ses candidats, consultations et évaluations en mémoire. Aucun checkpoint durable ni reprise persistante du front d'exploration n'est présent ; cette garantie doit être conçue et testée.
32. Les `SpecialistTaskPlan` et tâches spécialistes disposent déjà de mappings ; les dataclasses SDF ne disposent pas encore d'une sérialisation canonique complète. Ne pas confondre sérialisation imbriquée existante et persistance SDF.

33. `LLMSpecialistAdapter` est une membrane qui requiert un `LLMSpecialistExecutor` injecté ; les tests avec `FakeLLMExecutor` ne prouvent aucun backend de production. `RealOpenVINORuntime` accepte des entrées brutes et ne remplace ni tokenizer, ni décodage de génération textuelle, ni évaluateur SDF.
