# Audit de conformité de l'architecture des composants — 0308

## Statut et base d'analyse

- Dépôt : newicody/autodoc.
- Branche : docs/unification-027x.
- Base source de l'audit initial : HEAD 030c39ca408e056fa0fb28c8450d27378aac555a.
- Première correction publiée : db4ed1b8dbfd5bb3305d053ec8d0435feda60243.
- Cette révision documente la tranche suivante de corrections cellulaires.
- Portée : évolutions récentes autour de la Gare, du SDF et des composants ajoutés ou raccordés à leur voisinage.
- Cet audit distingue les contrats déjà présents, les écarts confirmés et les corrections effectivement publiées. Il ne prétend pas que les tests ont été exécutés localement.

## Conclusion générale

Le noyau commun de MissiPy n'a pas besoin d'un second modèle. Le contrat Component,
ComponentProxyBase, ComponentProxy, ComponentCellAccess, ComponentDataBlockAccess,
Registry, ComponentHierarchy, EventBus, DataHandle/memfd et Scheduler B sont déjà
présents. La dérive vient de raccordements récents qui ont réintroduit des liens
de propriété ou d'accès spécifiques, d'un ancien algorithme SDF avec un port
Gateway particulier, et de sous-objets Git Exchange qui recevaient directement
le Scheduler au lieu de la façade du composant.

La correction doit donc se faire en réutilisant ces frontières canoniques dans les
composants concernés. Aucun nouveau Scheduler, EventBus, Dispatcher, Registry,
manager, worker, queue, Gateway ou runtime n'est justifié.

## Modèle de référence confirmé dans le code

### Cycle de vie

- contracts/component.py définit le contrat métier Component : initialize(), tick()
  coopératif et context(), avec finalize() facultatif.
- runtime/component_proxy_base.py fournit la frontière commune et les façades
  ComponentCellAccess et ComponentDataBlockAccess.
- runtime/component.py fournit ComponentProxy, qui porte la membrane entre
  le composant réel et le noyau.
- kernel/registry.py enregistre les proxies et leurs ComponentPlacement dans
  le même Registry canonique.
- kernel/scheduler.py démarre et arrête les proxies du Registry et reste l'autorité
  de politique, admission, réservation, dispatch et cycle de vie.

### Communication : deux chemins complémentaires, pas deux architectures

Les contrats doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md et le code confirment
la séparation suivante :

1. Une requête de service de composant passe par
   ComponentCellAccess.request_cell() / ComponentProxyBase.request_cell() :
   PolicyEngine décide, puis EventBus transporte la requête CELL_MESSAGE et la
   réponse corrélée. Cette requête ne devient pas automatiquement une tâche
   Scheduler et ne passe donc pas par PriorityQueue/Dispatcher.
2. Un événement qui exige admission, ordre, handler ou dispatch passe par
   `ComponentCellAccess.emit_event()` / `ComponentProxyBase.emit_event()`,
   puis Scheduler.emit() : PolicyEngine, PriorityQueue, Scheduler.run(),
   Dispatcher, puis EventBus. La façade délègue au proxy sans réécrire la source :
   les champs source et metadata restent validés par le contrat propre à
   l'événement. La vérification d'identité du composant est appliquée à
   publish_observation(), pas à une émission Scheduler normale.

Les observations passives disposent d'une méthode distincte
`ComponentCellAccess.publish_observation()`, limitée aux `OPERATIONAL_REPORT`
observables et aux `CELL_MESSAGE` adressés à `observer:cell-lens`, sans
Request ni DataHandle, avec identité source vérifiée. Cette distinction est
intentionnelle. Il ne faut ni mettre artificiellement tous les échanges de
service dans la queue, ni permettre aux composants de contourner le contrôle
de politique.

### Données

Les enveloppes et métadonnées de contrôle utilisent Event/CELL_MESSAGE.
Les références de contenus utilisent DataHandle ; les octets voyagent dans les
blocs memfd déjà gérés par les proxies et EventBus. Les composants n'ont pas à
introduire un second stockage temporaire ou une sérialisation des octets dans le
payload JSON.

### Ressources et cgroups

- contracts/component_hierarchy.py décrit ComponentPlacement,
  ComponentResourceBudget et ComponentHierarchy.
- Registry porte la hiérarchie avec les proxies ; Scheduler calcule les budgets
  relatifs effectifs.
- La règle code_rule.md précise que les quotas cgroup s'appliquent aux composants,
  pas aux tâches ou tentatives, et que deux objets Python dans le même processus
  Scheduler ne peuvent pas recevoir de quotas OS indépendants.
- Le cgroup de LocalProcess constitue une frontière de processus vérifiable.
  La présence d'un budget relatif dans Registry n'est pas une preuve d'application
  cgroup pour chaque composant.

## Écarts et corrections

| Domaine | Constat source | État après cette tranche |
|---|---|---|
| SDF runtime | SDFResearchSpecialistComponent est déjà un Component standard avec binding cellulaire et clients LLM/E5/Qdrant. Le champ gateway et le blocker sdf_gateway_not_composed rendaient le modèle spécifique. | Le champ et le blocker Gateway sont retirés du composant. Le statut devient research_analysis=sdf_analysis_not_connected. L'analyse n'est toujours pas raccordée. |
| Algorithme SDF | src/experts/sdf_research_specialist.py contient encore SDFResearchGateway, injecté dans SDFResearchSpecialist.analyze(). Aucun appel de cet algorithme depuis SDFResearchSpecialistComponent n'a été retrouvé. | Non corrigé dans cette tranche : le protocole et l'algorithme hérités sont explicitement marqués non conformes et doivent être refactorisés avant activation. |
| Gare / Love | La Gare composait déjà SDF et les deux composants Love comme des peers standards, mais les contextes Love et la règle 0291 les disaient possédés par le SDF. Le résolveur Scheduler exigeait ce lien artificiel. | Les contextes Love n'émettent plus capability_owner_ref=specialist:sdf. Le descripteur emploie declaring_specialist_ref pour identifier le spécialiste déclarant, et le résolveur contrôle l'identité, l'état et les capacités propres de l'exécutant. |
| PostgreSQL dans Git Exchange | GitExchangeServerPlanProjectIntakePublisher possédait déjà ComponentCellAccess, mais deux chemins construisaient PostgreSqlCellClient(self.scheduler). Le mode Scheduler ne fournit pas la façade data_blocks requise pour les readbacks CAS/memfd. | Les deux clients utilisent désormais self.cell_access ; le chemin legacy échoue explicitement si la façade cellulaire n'est pas liée. |
| Git Exchange / Scheduler | GitExchangeComponent, GitExchangeServerProcessor, les receivers et le reconciler recevaient directement un Scheduler ; le processor accédait aussi à EventBus, telemetry et queue. | Corrigé dans cette tranche : les collaborateurs ne reçoivent plus le Scheduler. Ils sont liés à la façade ComponentCellAccess du composant ; les requêtes de service utilisent request_cell, les événements à dispatcher emit_event, et les observations passives publish_observation. Le snapshot synthétique component:scheduler a été retiré plutôt que de lire directement telemetry/queue. Les chemins v1 concernés et leurs tests sont également réalignés. |
| Relay / Kiosk / Metro Opera | Le chemin build_autonomous_scheduler(), build_specialist_gare() et config/components.ini audité ne fait pas apparaître leur composition. | Écart restant à vérifier avec les fabriques et contrats historiques existants ; ne pas recréer leurs composants dans SDF. |
| Instanciation dynamique | Scheduler.run() démarre les proxies déjà enregistrés dans le Registry. Aucun chemin complet d'ajout dynamique d'un proxy en cours d'exécution n'a été retrouvé. | Un spécialiste peut préparer/instancier un Component standard dans une composition, mais ne peut pas s'enregistrer lui-même à chaud ni créer son proxy ou son gestionnaire de cycle de vie. Si le besoin dynamique est confirmé, l'extension doit se faire dans le Scheduler/Gare canoniques. |
| cgroups | Le modèle de placement et budget existe ; l'isolation OS indépendante suppose de véritables frontières de processus. | Ne pas annoncer un cgroup par objet Python. Vérifier séparément les frontières de processus réelles et les quotas effectifs OpenRC. |


## Deuxième tranche — frontière cellulaire Git Exchange

Le second lot de correction retire le Scheduler des constructeurs et des attributs
des collaborateurs Git Exchange concernés : GitExchangeComponent,
GitExchangeServerProcessor, GitExchangeServerPlanProjectIntakePublisher,
GitExchangeProjectV2StatusReconciler et les receivers server-plan/refined. Les
versions v1 encore présentes sont également reliées à ComponentCellAccess.

La façade commune ComponentCellAccess expose maintenant :
- emit_event(), qui utilise le proxy propriétaire et le chemin normal
  Scheduler/PolicyEngine/PriorityQueue/Dispatcher/EventBus ;
- publish_observation(), qui n'accepte ni Request ni DataHandle, vérifie
  l'identité source, limite CELL_MESSAGE à observer:cell-lens et réserve
  OPERATIONAL_REPORT à l'observation EventBus.

GitExchangeServerProcessor n'accède plus directement aux compteurs Scheduler,
à sa queue ou à son EventBus. Son CONTEXT_REQUEST est émis par emit_event().
Les observations portent l'identité réelle component:git-exchange ; la source
logique Copilot/server est conservée séparément dans origin_ref. Le snapshot
synthétique component:scheduler a été supprimé, car aucune interface cellulaire
de télémétrie Scheduler n'était fournie par le modèle existant.

Les tests ciblés correspondants ont été adaptés et un test de conformité de
ComponentCellAccess a été ajouté. Leur exécution reste à faire sur bareaux.

La règle 0297 a également été corrigée : les anciens points Gateway (5, 18,
49, 68, 70, 74, 77, 79, 82, 86 et 101) sont réécrits ou explicitement
supersédés par la règle 117. Le protocole hérité reste présent dans le helper
algorithmique, mais n'est plus prescrit ni raccordé.

## Règles de composition à appliquer

1. Chaque runtime Component, spécialiste compris, est une instance standard derrière
   son ComponentProxy. Aucun composant ne reçoit un traitement privilégié.
2. Un spécialiste peut composer ou instancier des Components standards pour les
   besoins de ses laboratoires. Cela ne lui donne pas la propriété de leurs proxies,
   du Registry, du cycle de vie, de l'admission ou des ressources OS.
3. La Gare compose les instances destinées au runtime ; Scheduler B les enregistre
   et pilote leur cycle de vie.
4. Le spécialiste déclare les capacités qu'il requiert. Le composant qui les fournit
   garde son identité et ses propres capacités. Une déclaration du consommateur
   n'est pas une propriété de l'exécutant.
5. Les communications utilisent le chemin CELL_MESSAGE/EventBus/DataHandle/memfd
   commun. Les opérations qui exigent un handler passent par Scheduler.emit().
6. Les budgets et cgroups restent attachés aux composants et sont gérés par
   Scheduler B ; aucune isolation cgroup fictive par objet Python.
7. Aucun SDFResearchGateway ou autre port Gateway spécifique à un spécialiste.
   L'analyse SDF doit être intégrée dans le composant SDF standard au moyen des
   interfaces cellulaires déjà disponibles.

## Ordre de correction restant

### Priorité 1 — terminer la conformité SDF

Retirer la dépendance SDFResearchGateway du code algorithmique hérité. Reconcevoir
l'algorithme comme traitement métier du composant SDF, en utilisant ComponentCellAccess
et les clients cellulaires standards. Ne pas appeler les composants Love pour des
consultations pré-admission : leurs opérations d'exécution restent soumises à
l'admission/réservation Scheduler. Ne pas simuler de capacités ou de résultats qui
n'ont pas de destinataire et de contrat réels.

### Priorité 2 — vérifier la conformité complète du chemin Git Exchange

Le couplage Scheduler direct a été retiré des composants et collaborateurs Git
Exchange concernés. Il reste à vérifier les callsites historiques et les tests
d'intégration du flux v1/v2 sur la branche locale. Les requêtes de service restent
sur request_cell, les événements qui exigent dispatch sur emit_event, et les
observations passives sur publish_observation. Ne pas fusionner ces chemins et
ne pas reintroduire un accès direct au Scheduler dans un sous-objet.

### Priorité 3 — réconcilier la Gare et les composants standard

Retrouver les fabriques, contrats et identités déjà prévus pour Relay, Kiosk et Metro
Opera. Vérifier leur enregistrement par le bootstrap Scheduler B et leurs contextes
live avant que le SDF ne les adresse.

### Priorité 4 — clarifier la création de composants et les ressources

Établir le chemin canonique pour remettre à Scheduler B toute instance standard
construite par un spécialiste. Ne pas autoriser d'enregistrement direct depuis un
spécialiste. Vérifier les cgroups seulement sur de vraies frontières de processus,
avec les quotas réellement appliqués et les tests OpenRC correspondants.

## Tests ciblés à exécuter après pull

- tests/context/test_autonomous_scheduler_openrc_service_0289.py
- tests/context/test_git_exchange_server_plan_project_cellular_intake_0289.py
- tests/context/test_git_exchange_server_processor.py
- tests/context/test_git_exchange_component_0289.py
- tests/context/test_github_project_v2_status_reconciler_0289.py
- tests/context/test_git_exchange_server_plan_artifact_receiver.py
- tests/context/test_git_exchange_server_plan_project_intake_0287.py
- tests/context/test_git_exchange_refined_research_processor.py
- tests/context/test_git_exchange_copilot_orientation_intake.py
- tests/runtime/test_component_proxy.py
- tests/context/test_sdf_intake_invocation_0301.py
- tests/rules/test_autonomous_love_specialist_chain_0291_rule.py
- tests/rules/test_sdf_specialist_development_rule_0297.py
- tests/context/test_love_concept_affect_specialist_component_0289.py
- tests/context/test_love_relational_dynamics_specialist_component_0290.py
- tests des contrats Registry/ComponentHierarchy et budgets Scheduler
- tests d'intégration cgroups/OpenRC sur le processus LocalProcess

La publication distante ne remplace pas l'exécution locale. Aucun test Ruff ou
pytest n'a été exécuté dans le contexte de cette publication ; la liste
ci-dessus est le lot de validation à lancer sur bareaux.


## Mise à jour — Poubelle, GitHub intake et Gare (décembre 2026)

La responsabilité runtime de l'intake GitHub est déplacée de GitExchange vers
Poubelle. Poubelle (`component:poubelle`) est un composant standard indépendant,
pair du SDF dans la Gare. Le bootstrap Scheduler B compose et enregistre chaque
composant derrière son propre `ComponentProxy` ; aucun des deux composants ne
possède le cycle de vie de l'autre.

Le flux cellulaire est :

1. GitExchange surveille le dépôt et vérifie les artefacts d'échange ; il
   transmet le candidat au SDF par `request_cell()`.
2. Le SDF décide de solliciter l'intake et transmet les références, digests,
   contexte et paramètres à Poubelle par `request_cell()`.
3. Poubelle effectue les opérations GitHub REST/GraphQL, vérifie la filiation
   native des Issues, collecte et valide les éléments, persiste les révisions
   via PostgreSQL/CAS et effectue leur readback.
4. Poubelle retourne au SDF un reçu corrélé. Le résultat reste `proposed` ;
   aucune invocation SDF, admission ou exécution scientifique n'est déclenchée.

GitExchange ne détient plus le resolver GraphQL des Issues, le reconciler
ProjectV2 ni le processor d'intake. Les paramètres ProjectV2 sont déplacés
de la section `git_exchange` vers `poubelle` dans `config/components.ini`.

LocalProcess reste un composant standard indépendant. Sa composition runtime
déclare Poubelle comme parent hiérarchique et GitExchange comme appelant
additionnel explicitement autorisé. Le parent décrit la hiérarchie et les
budgets ; il ne remplace jamais l'allowlist.

Le circuit humain n'est pas encore complet : la vérification et l'enregistrement
de la décision `approved`, liée au digest, au cycle et à la révision exacts,
restent à implémenter avant toute invocation scientifique. Les schémas SQL/CAS
`github-research-intake` et les références historiques Love restent inchangés
pour préserver la compatibilité des données. L'analyse SDF demeure
`not_connected`. Relay, Kiosk et Metro Opera restent à retrouver dans les
fabriques et la composition existantes avant leur raccordement.

Les tests ciblés de composition, de transport et de règles ont été ajoutés ou
adaptés pour ce nouveau flux. Leur validation locale par Ruff et pytest reste
à effectuer sur bareaux après récupération du commit.
