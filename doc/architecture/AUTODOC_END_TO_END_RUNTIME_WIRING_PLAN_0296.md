# Plan directeur de câblage runtime de bout en bout — 0296

## Objet et règle de lecture

L'ordre prioritaire de livraison est fixé par
[FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md](FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md) :
phase 1, une requête complète basique sur un seul spécialiste/laboratoire réel
avec LLM/E5 ; phase 2, extension des capacités. Le présent document conserve
la description détaillée des frontières et preuves du parcours complet ; ses
phases techniques ne constituent pas une séquence de livraison concurrente.


Ce document fixe le plan de raccordement fonctionnel complet de MissiPy, depuis une demande humaine GitHub jusqu'à la restitution vérifiée du résultat, sa persistance et sa reprise. Il est fondé sur les sources de la branche `docs/unification-027x`, les architectures actuelles, la roadmap et les règles 0290 à 0295.

Les statuts sont stricts :

- **Présent** : le code existe et son contrat est identifiable.
- **Raccordé** : le chemin appelle effectivement l'élément dans la composition visée.
- **Testé** : un test couvre le chemin indiqué.
- **Validé en exploitation** : une preuve a été produite sur le runtime installé.
- **Ouvert** : une dépendance ou une preuve manque.

La présence d'une classe, d'un port, d'une factory, d'un test isolé ou d'une configuration déclarative ne permet jamais de changer un statut en raccordé ou validé.

## 1. Architecture non négociable

1. `build_autonomous_scheduler()` et Scheduler B constituent l'unique autorité d'admission, de priorité, de sélection, de lancement, de continuation et de clôture des tâches.
2. EventBus est le transport cellulaire canonique intégré au Scheduler. Il transporte les messages et références, mais ne décide ni de l'admission ni de l'exécution.
3. `ComponentProxy`, `CELL_MESSAGE`, `DataHandle` et memfd assurent les échanges cellulaires existants. Les enveloppes de contrôle restent compactes ; les contenus volumineux voyagent dans des blocs séparés référencés par DataHandle.
4. PostgreSQL est l'autorité durable. Un seul composant PostgreSQL possède le binding, la connexion et les transactions. Les clients utilisent le même `PostgreSqlCellClient` et le chemin cellulaire. Les opérations SQL synchrones restent dans le worker déjà possédé par ce composant.
5. Le graphe, les tâches, les commandes, les budgets consommés, les réservations, les tentatives, les reçus, les résultats et les preuves de reprise sont durables dans l'autorité PostgreSQL existante.
6. Qdrant est une projection/recherche reconstructible ; PostgreSQL reste la source de vérité. OpenVINO/E5 est la capacité d'embedding déclarée, pas une autorité de contenu.
7. Les laboratoires et spécialistes sont des capacités appelées par les handlers. Ils ne créent ni tâche exécutable, ni admission, ni queue, ni Scheduler, ni bus, ni registre ou gestionnaire parallèle.
8. Aucun nouveau Scheduler, EventBus, Dispatcher, worker SQL, connexion PostgreSQL, store, manager ou protocole de transport général n'est introduit pour combler un raccord manquant.
9. Les cinq INI canoniques restent `components.ini`, `love_installed_runtime.ini`, `scheduler.ini`, `language_models.ini` et `paths.ini`. Aucun retour de `config.ini` ou de l'ancien `.var/config/`. Les secrets restent externes.
10. Les décisions de timeout, retry, ressources et charges de budget sont des données métier à valider ; elles ne sont jamais déduites d'un nom de handler ou d'une fixture.

### Décision transversale — espace de travail et durabilité

Le modèle de travail détaillé est défini dans [WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md](WORKSPACE_SERIALIZATION_AND_CONTEXT_FLOW.md) et repris dans la roadmap. Le graphe d'instances Python, spécialistes, composants et objets enfants reste l'espace d'exécution vivant. Les contrats métier sérialisables portent l'état utile ; les ressources runtime (proxies, EventBus, clients, connexions, modèles, sockets, handles natifs) sont réinjectées par les compositions/factories existantes après réhydratation.

PostgreSQL ne reçoit pas une écriture pour chaque instance ou mutation. Il conserve l'autorité Scheduler B, les transitions opérationnelles, les reçus d'effets externes, les checkpoints cohérents nécessaires à la reprise et les résultats/provenances durables. Un snapshot racine peut contenir plusieurs nœuds enfants ; une identité SQL distincte n'est exigée pour un enfant que si son partage, sa provenance, son audit ou sa reprise indépendante le justifie. Les artefacts volumineux utilisent le CAS/DataHandle/memfd existant.

Les contextes projet, travail, scientifique, communication et exécution restent distincts. Un snapshot de travail est immuable pendant son lot ; une nouvelle révision est intégrée à une frontière sûre selon la politique de contexte et une décision Scheduler B. Les résultats temporaires ne deviennent pas automatiquement expériences, connaissances validées ou révisions projet.

Cette décision remplace toute lecture du point 5 qui conduirait à persister systématiquement chaque candidat ou sous-objet. Elle ne modifie pas l'autorité SQL de Scheduler ni les critères de reprise déjà établis.

## 2. Parcours entrée → sortie

```text
Issue GitHub humaine / demande de recherche
  → workflow GitHub Actions et artefacts append-only
  → Git Exchange watcher / transport de candidat
  → serveur : relecture Issue humaine + vérification dépôt/filiation/digest
  → vérification de l'orientation Copilot hint-only et de sa filiation
  → choix humain : conserver l'Issue initiale comme autorité
      OU accepter une Issue/révision distincte si la reformulation la remplace
  → intake Love typé et immuable ; PostgreSQL/CAS + DataHandle/memfd + readback
  → proposition SCHEDULER_RESEARCH_PROPOSAL (références, non exécutable)
  → commande de recherche Scheduler typée et autorisée, revendiquée en SQL
  → hook SDF pré-admission dans run_tick(), avant cycle.run()
  → graphe candidat projeté et enregistré par le store de continuation existant
  → promotion READY / continuation SQL
  → sélection admission sur l'ensemble READY
  → commit atomique lancement + budget + réservation
  → handler résolu dans le catalogue
  → provider réel / laboratoire / spécialiste / outil
  → résultat typé + preuve de fermeture
  → commit terminal SQL et libération conditionnelle
  → projection Qdrant/E5 si la connaissance est validée
  → synthèse et livrable final durable SQL
  → approbation humaine de publication
  → mutation GitHub autorisée + relecture distante exacte
  → preuve SQL de publication et fermeture du cycle
  → réponse/artefact Git de sortie et rapport opérationnel séparé
```

Le parcours a deux frontières humaines explicites : l'autorisation de transformer une proposition en travail exécutable selon la politique de recherche, puis la confirmation de la publication distante. Une proposition Copilot ou Git Exchange ne vaut jamais approbation.

## 3. État effectif et écarts bloquants

### 3.1 Entrée GitHub et intake

**Présent / testé dans son périmètre :**
- Identité projet Issue-first : `repository + root_issue_ref`; ProjectV2 est facultatif.
- Le transport Git Exchange et les contrats de lignée distinguent racine, source et résultat.
- La règle 0294 exige la relecture de l'Issue source exacte et la comparaison de `request_artifact_ref`.
- La règle 0295 définit le parsing de `.github/ISSUE_TEMPLATE/research.yml`, les champs humains obligatoires et la construction du paquet Love typé.
- Le corps de l'Issue est séparé des métadonnées et persisté par le CAS existant ; les objets/révisions sont persistés par l'autorité PostgreSQL cellulaire.
- Le receiver publie une proposition `SCHEDULER_RESEARCH_PROPOSAL` avec références durables et flags consultatifs ; il ne crée ni tâche ni visite exécutable.

**À démontrer dans une composition installée unique :**
- le chemin effectif du watcher jusqu'au receiver, avec les artefacts réels ;
- la continuité des références racine/source/résultat et la preuve de filiation live ;
- le readback CAS, digest et taille à l'entrée ;
- la réception de la proposition par le Scheduler B et son rattachement au mécanisme d'approbation/qualification autorisé.

### 3.1 bis Échange Copilot de contexte plateforme et raffinement

**Échange fonctionnel déjà existant :** le dépôt `newicody/projects` porte le cycle GitHub qui transmet à Copilot le contexte de la plateforme pour préparer une orientation de refactorisation. Les workflows concernés sont `autodoc-controlled-research.yml` et `autodoc-copilot-orientation.yml`. Le serveur publie l'état/contextualisation de plateforme dans `server-context.json`; le workflow Copilot consomme cet artefact et publie `copilot-orientation.json`. Git Exchange surveille le dépôt `newicody/projects@master` et sait détecter/acheminer cet artefact vers l'intake serveur. Ce mécanisme n'est pas à reconstruire ni à remplacer par des noms d'artefacts supposés.

Cet échange fournit à Copilot un état factuel de MissiPy pour raisonner sur la refactorisation. Il reste consultatif : son résultat ne vaut ni approbation humaine, ni création de tâches, ni admission. Scheduler B conserve seul l'autorité de qualification, de création du graphe, d'admission et d'exécution.

**Point de vigilance historique, et non absence du mécanisme :** certains anciens artefacts `server-context.json` (notamment le cas examiné autour de l'Issue #79) portaient `result_issue_ref: null`. L'intake les rejetait parce qu'ils ne prouvaient pas la filiation vers une Issue serveur-réponse ; les corrections `8c14844` et `bdf9057` ont traité la mise en quarantaine des artefacts invalides et les erreurs GitHub temporaires. Ce cas de données historiques invalides ne signifie pas que l'échange Copilot était inexistant ou globalement non fonctionnel.

Il faut distinguer ce cycle fonctionnel du chemin séparé de plan serveur (`GitExchangeServerPlanProjectIntake` / `on_server_plan_context`). La présence de ce chemin ne doit pas conduire à substituer `server-response.json` et `copilot-refined.json` aux artefacts réellement utilisés par le cycle d'orientation. Si le plan serveur est requis pour une évolution ultérieure, son raccordement à la composition OpenRC et à Scheduler B doit être évalué séparément, sans casser le cycle d'orientation existant.

La matrice de référence de l'échange déjà fonctionnel est donc `Issue/demande → server-context.json → copilot-orientation.json → Git Exchange → intake serveur`. Les contrôles de filiation, digest et rejeu portent sur les artefacts réels de ce cycle. Aucune publication Git ne déclenche à elle seule une admission ou une exécution.

### 3.2 Admission et graphe Scheduler

**Présent / testé dans son périmètre :**
- commandes, claim/reprise, graphes, transitions, continuation et promotion READY durables ;
- lecteur PostgreSQL asynchrone qui reconstruit les candidats depuis le snapshot et le catalogue ;
- calcul fairness sur l'ensemble READY et limite d'une admission par cycle ;
- le commit SQL de lancement applique atomiquement budget et réservation ;
- `retry_not_before` est durable et bloque la promotion avant échéance.

**Bloquant :**
- `handler_admission.enabled=false` reste obligatoire ;
- `max_admissions_per_cycle=1` est conservé ;
- dix références timeout, dix références retry et neuf références de profil sont déclarées par les handlers, mais les valeurs opérationnelles ne sont pas résolues dans les cinq INI ;
- les exigences concrètes `resource_ref / amount / exclusive` et les charges Scheduler/spécialiste par catégorie ne sont pas validées ;
- une tâche `READY` signifie que ses dépendances sont satisfaites, pas qu'elle est admise.

La résolution pure du manifeste/policy resolver ne fournit pas les valeurs métier manquantes. Ne pas recopier les nombres des tests.

### 3.3 Exécution et providers

Le runner transactionnel, le catalogue des dix handlers, le lancement SQL, le commit terminal, le scan des tentatives orphelines et la preuve d'identité du processus Scheduler pour les tentatives `in_process` sont présents et testés dans leur périmètre.

La factory installée attend des ports déjà composés et enregistrés ; elle ne construit pas les providers métier. La configuration du service Love conserve `execution_components` vide.

**Périmètre de réalisation courant : terminer le spécialiste SDF uniquement.** Le catalogue expose dix handlers pour décrire le pipeline cible, mais cela ne constitue ni une demande ni une autorisation de créer dix composants ou dix providers maintenant. Les neuf autres capacités restent hors du périmètre d'implémentation courant ; elles ne doivent pas être matérialisées par des adaptateurs factices, ni utilisées pour élargir la tranche SDF. L'audit doit seulement identifier les dépendances réellement nécessaires au spécialiste SDF, réutiliser les composants déjà présents et prouver son chemin entrée → sortie → persistance → clôture.

La frontière `in_process` ne prouve pas l'exécution d'un processus enfant. Les frontières `local_process` et `remote_service` ne doivent pas recevoir artificiellement l'identité du Scheduler : elles nécessitent leurs propres preuves de fermeture provider si elles sont réellement activées.



### 3.5 Handoff SDF pré-admission et graphe initial — état au 21 décembre 2026

Le point d'intégration est maintenant établi dans les sources : le
`GitHubResearchLoveExternallyManagedRuntime.run_tick()` vérifie le Scheduler,
revendique/reprend une commande via `claim_or_resume_active()`, puis appelle
`cycle.run()`. Le cycle canonique commence par charger le snapshot durable.
Le handoff SDF doit se placer après le claim et avant cet appel. Il ne faut pas
déplacer l'analyse SDF dans le runner READY, qui intervient après sélection et
admission, ni dans le handler mémoire `SCHEDULER_RESEARCH_PROPOSAL`.

Le composant qui porte le plan de données doit relire
`load_github_research_love_intake_cellular()` avec son
`ComponentCellAccess` et son `PostgreSqlCellClient` configuré pour les flux
DataHandle/memfd. Le client Scheduler JSON-only ne transporte pas le contenu
CAS. Les références et corrélations compactes circulent par
`CELL_MESSAGE`; le texte et les artefacts CAS restent sur la voie memfd.
L'identité SDF, le dernier checkpoint relu, le writer et le gateway réel sont
composés à ce niveau.

Le dépôt possède déjà le projecteur
`project_specialist_plans_to_scheduler_graph()` et
`register_research_specialist_scheduler_graph()`. Le store DB-API détenu
dans le composant PostgreSQL possède `put_initial_graph()`, mais cette méthode
n'est pas exposée au client cellulaire dans le contrat R16-R68 et ne peut pas
être appelée directement par le runtime.

La tranche courante ajoute l'opération allowlistée
`scheduler.continuation.graph.initial.put`, schéma
`missipy.scheduler.continuation_graph_initial_put.v1`, au composant
PostgreSQL existant, ainsi que `PostgreSqlCellClient.put_initial_graph()`.
Le composant appelle son store privé sur la connexion déjà détenue puis
retourne le snapshot relu. Le projecteur utilise maintenant un writer
asynchrone et vérifie le readback exact. Aucun store brut ni accès DB-API n'est
transmis au runtime et aucune connexion/autorité parallèle n'est créée.
Cette nouvelle frontière dispose de tests unitaires de transport et de
readback, qui restent à exécuter localement.

Il ne possède pas encore de liaison de production entre le rapport SDF et ce
projecteur. Le mapping plan → laboratoire réel et type de tâche →
capability/version/provider doit être explicite, puis vérifié contre le
`SchedulerHandlerCatalog` et les contrats I/O exacts. La nouvelle fonction
`require_unique_sdf_pareto_candidate()` refuse les candidats qui ne
correspondent pas exactement au rapport, à la proposition et au work package,
ainsi qu'une frontière Pareto contenant plusieurs candidats ; elle n'est
pas encore appelée par le runtime.

Après l'appel futur à l'opération cellulaire et le readback exact du graphe,
le cycle canonique reprendra la décision sur READY, l'admission, la réservation
et l'exécution. Aucune tâche n'est créée ou admise par SDF. Le détail normatif est dans la
[règle 0300 — handoff SDF pré-admission](../history/code-rules/0300_sdf_preadmission_scheduler_graph_handoff_rule.md)
et l'état source détaillé dans l'[audit SDF 0297](../history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md).

**Limites au 21 décembre :** le hook n'est pas encore implémenté dans
`run_tick()`; l'intake A8 n'y est pas invoqué ; aucun gateway cellulaire SDF,
LLM executor qualifié ou provider de consultation/laboratoire de production
n'est démontré. Le projecteur et le garde-fou Pareto sont des éléments source
réutilisables, pas une preuve de cycle raccordé. `handler_admission.enabled=false`
reste inchangé jusqu'à validation des vrais providers et politiques.

### 3.4 Sorties, projection et publication

Les unités de persistance d'analyse, projection Qdrant, rappel hybride, synthèse, livrable SQL, plan de publication, publication distante et clôture existent. Leur présence n'établit pas que tous les ports sont fournis dans la composition de production.

Il faut démontrer un même identifiant de cycle et une même lignée de références de bout en bout : résultat handler → reçu SQL → projection éventuelle → livrable → plan/digest → confirmation humaine → mutation GitHub → relecture distante exacte → preuve SQL de fermeture.

La publication distante ne doit jamais être déclenchée par l'intake ou par une simple fin de calcul. Le rapport opérationnel périodique reste un flux distinct du livrable de la requête.

### 3.5 Exploitation Linux

Le runbook OpenRC/cgroups et l'identité Linux `(boot_id, pid, start_time_ticks)` sont documentés. Les tests de la tranche d'identité ont été validés localement : 123 tests passés le 20 décembre 2026.

Cette validation ne prouve pas le démarrage installé OpenRC, l'appartenance réelle du PID Scheduler au cgroup, l'exécution d'un enfant LocalProcess dans sa feuille, ni le nettoyage après arrêt. Ces preuves restent à produire sur `bareaux`.

## 4. Plan de réalisation ordonné

### Phase A — Réconciliation documentaire et inventaire (avant toute nouvelle implémentation)

- Relire les constructeurs réels, la composition OpenRC, les factories, le circuit Copilot/Git Exchange, le spécialiste SDF et les ports réellement consommés.
- Maintenir une matrice ciblée `entrée/sortie → composant → source → contrat → preuve → statut`, en séparant le pipeline cible des capacités effectivement développées.
- Corriger les pages d'architecture contradictoires, notamment toute référence résiduelle à `config.ini`.
- Distinguer composition tool-bounded de commande, composition serveur OpenRC et runtime installé ; aucune ne doit construire une seconde autorité Scheduler.
- Sortie de phase : échange Copilot et dépendances SDF audités ; aucun changement de runtime.

### Phase B — Fermer l'entrée autoritative

- Exécuter un parcours avec une Issue humaine réelle et un jeu d'artefacts v2 réel.
- Vérifier l'Issue source et sa lignée à nouveau côté serveur ; rejeter toute divergence de digest ou de filiation.
- Persister le paquet et le corps CAS dans PostgreSQL via le même client cellulaire.
- Lire les références depuis le SQL/CAS et vérifier le reçu de proposition EventBus.
- Définir précisément la source d'approbation humaine qui autorise la qualification ; ne pas assimiler `approval_state=proposed` à une approbation.
- Critère : proposition reçue, durable et réhydratable, sans tâche ni exécution non autorisée.

### Phase C — Construire le travail canonique

- Raccorder la proposition acceptée au mécanisme Scheduler B qui crée la commande et le graphe à partir des objets Love persistés.
- Vérifier l'identité `repository + root_issue_ref`, la révision parent, le contexte scientifique et les références de chaque tâche.
- Vérifier les dépendances, les barrières de continuation et les règles de promotion READY.
- Critère : le graphe est relu depuis PostgreSQL et aucune tâche n'est créée par un composant métier.

### Phase D — Résoudre les politiques d'admission réelles

- Recenser exactement les dix handlers, dix timeouts, dix retry policies et neuf profils existants depuis les descriptors.
- Obtenir les valeurs opérationnelles validées pour les délais, les retry, les exigences de ressources et les charges de budget.
- Les inscrire dans les fichiers canoniques appropriés, puis valider exhaustivité, unicité et correspondance stricte des références.
- Ne pas activer `handler_admission.enabled` tant que les valeurs et leur validation ne sont pas complètes.
- Tester plusieurs READY simultanées, fairness, ressources indisponibles, retry avant/après échéance, conflit de version, admission différée et plafond à un lancement.

### Phase E — Espace de travail, sérialisation et reprise des spécialistes

- Suivre les étapes A à G du plan dédié avant de généraliser l'invocation des spécialistes.
- Auditer les mappings/codecs existants et les factories ; distinguer identité scientifique, instance d'intervention, instance de composant et exécution Scheduler.
- Définir un snapshot racine versionné qui contient l'état métier utile, le contexte exact, les enfants nécessaires, les références d'artefacts et les reçus ; réinjecter les ressources runtime à la réhydratation.
- Tester plusieurs instances d'une même identité scientifique dans des laboratoires/contextes distincts et les composants partagés, sans sérialiser les objets Python bruts.
- Raccorder le graphe vivant aux checkpoints immuables existants ; ne persister les enfants individuellement que si partage, audit, provenance ou reprise indépendante le justifie.
- Critère : un espace de travail peut être reconstruit après interruption depuis son checkpoint sans double effet externe ni perte du contexte cohérent.

### Phase F — Terminer et raccorder le spécialiste SDF

- Délimiter le contrat réel du spécialiste SDF : demande reçue, contexte et données nécessaires, capacités appelées, résultat typé, références/digests, persistance et clôture.
- Identifier uniquement les ports et composants déjà présents qui sont indispensables à ce spécialiste ; ne pas créer les neuf autres composants du pipeline.
- Construire/raccorder le spécialiste dans la composition Scheduler B existante, sans seconde autorité, connexion, queue, registry ou boucle.
- Faire utiliser au moteur les codecs/checkpoints A5/A6 et restaurer son front/budget/reçus depuis le dernier checkpoint validé.
- Ne renseigner que les entrées de composition réellement nécessaires au spécialiste SDF ; ne pas activer globalement l'admission ni remplir artificiellement `execution_components`.
- Critère : le spécialiste SDF fonctionne de bout en bout avec preuve de résultat durable et de clôture. Les autres handlers restent des capacités du pipeline cible, hors réalisation courante.

### Phase F — Prouver chaque frontière d'exécution

- `in_process` : identité du Scheduler persistée au lancement, preuve noyau après redémarrage, états ACTIVE/UNKNOWN/CLOSED ; UNKNOWN conserve les réservations.
- `local_process` : seulement si un handler l'utilise réellement, preuve durable du provider, fermeture du groupe possédé, vérification cgroups v2 et absence de libération prématurée.
- `remote_service` : seulement si réellement utilisé, identité de requête distante, reçu terminal et preuve de fermeture propre au provider.
- Ne pas appliquer l'identité du Scheduler comme preuve d'un processus externe.
- Critère : crash injecté avant/après lancement et clôture, sans double exécution, double libération ou faux CLOSED.

### Phase G — Raccorder les sorties métier et les projections

- Pour chaque provider, vérifier que le résultat typé et sa provenance sont persistés par la transaction terminale existante.
- Vérifier les projections Qdrant/E5 à partir des seules références SQL validées, leur rejeu et leur réconciliation.
- Réhydrater le rappel depuis SQL et vérifier les références/digests avant synthèse.
- Vérifier le livrable final SQL et le plan de publication, sans mutation GitHub prématurée.
- Critère : résultat relisible après redémarrage, projection reconstructible et livrable corrélé au même cycle.

### Phase H — Publication et fermeture du cycle

- Exiger une approbation opérateur explicite liée au digest exact du plan.
- Exécuter les mutations GitHub via les ports autorisés déjà composés.
- Relire l'Issue et ProjectV2 après mutation ; vérifier le contenu exact et la lignée.
- Écrire la preuve de publication et fermer le cycle dans la transaction SQL existante.
- Tester crash après mutation distante et avant preuve SQL : le rejeu doit réconcilier sans doublon.
- Critère : aucun cycle CLOSED sans relecture distante et preuve SQL concordantes.

### Phase I — Validation runtime installé

- Appliquer le runbook PostgreSQL/OpenRC/cgroups avec le compte réel du service ; runtime normal sans DDL.
- Vérifier service PostgreSQL, configuration privée, identité Scheduler, cgroup, PID et ressources.
- Exécuter un cycle de bout en bout avec identifiants corrélés ; vérifier les journaux, les reçus SQL, les projections et le résultat Git.
- Arrêter proprement le service et vérifier la fermeture des processus et la vacuité de l'arbre cgroup.
- Critère : preuve d'exploitation reproductible, pas seulement tests unitaires.

## 5. Porte d'acceptation globale

Un parcours est déclaré fonctionnel uniquement si un même cycle fournit toutes les preuves suivantes :

1. Issue humaine source et filiation vérifiées, artefacts et digests cohérents ;
2. intake SQL/CAS relu après persistance et proposition reçue par Scheduler B ;
3. approbation explicite et commande/graphe durables ;
4. sélection READY et décision d'admission correspondant aux politiques résolues ;
5. lancement atomique avec budget/réservation et provider réel identifié ;
6. exécution et fermeture prouvées selon la frontière réelle ;
7. résultat terminal SQL relu, sans double commit ni libération prématurée ;
8. projections et rappel réconciliables depuis SQL ;
9. livrable final lié au même cycle ;
10. approbation de publication, mutation distante, relecture exacte et fermeture SQL ;
11. reprise après crash démontrée ;
12. preuve runtime OpenRC/cgroups et nettoyage.

L'acceptation ne peut pas être remplacée par une somme de tests unitaires non corrélés. Chaque phase conserve ses propres preuves et les relie par des références et digests durables.

## 6. Sources de référence

- `doc/ROADMAP.md`
- `doc/architecture/KERNEL_AND_SCHEDULER.md`
- `doc/architecture/LABORATORIES_AND_RESEARCH_EXECUTION.md`
- `doc/history/architecture/GITHUB_RESEARCH_LOVE_ADMISSION_REHYDRATION_AUDIT_R16_R67.md`
- `doc/history/architecture/GITHUB_RESEARCH_LOVE_POSTGRESQL_CELLULAR_SCHEDULER_TRANSACTIONS_0287_R16_R68.md`
- `doc/history/architecture/GITHUB_RESEARCH_LOVE_COMPLETE_CLOSED_LOOP_0287.md`
- `doc/history/architecture/POINT5_OPENRC_CGROUP_VERIFICATION_0287.md`
- règles 0290 à 0296 et `linux_process_identity_rule.md` ;
- contrats et artefacts d'échange Copilot/Git Exchange, workflows du dépôt `newicody/projects` et sources `GitExchangeServerPlanProjectIntake`.


## 7. Carte des sources relues pour préparer la reprise

Cette carte identifie les implémentations à suivre lors de la prochaine revue
de raccordement. Elle ne transforme pas leur présence en preuve de composition
ou d'exploitation.

| Segment | Sources de référence |
|---|---|
| Composition Scheduler B / OpenRC | `src/context/autonomous_scheduler_openrc_service_0289.py`, `src/context/github_research_love_openrc_scheduler_service_0287.py`, `src/kernel/scheduler.py` |
| Entrée Git Exchange / Issue | `src/context/git_exchange_server_plan_project_cellular_intake_0289.py`, `src/context/github_research_love_intake_persistence_0287.py`, `src/context/git_exchange_component_0289.py` |
| Commande, proposition et admission | `src/context/github_research_scheduler_command_0287.py`, `src/context/scheduler_handler_admission_manifest_0287.py`, `src/context/scheduler_handler_admission_policy_resolver_0287.py`, `src/kernel/scheduler_task_admission.py` |
| Graphe et continuation | `src/kernel/scheduler_task_graph.py`, `src/kernel/scheduler_canonical_continuation.py`, `src/context/github_research_love_canonical_ready_task_binding_0287.py` |
| Lancement, exécution et clôture | `src/kernel/scheduler_task_launch_preparation.py`, `src/kernel/scheduler_handler_execution.py`, `src/context/github_research_love_transactional_step_runner_0287.py`, `src/context/github_research_love_grouped_publication_closure_0287.py` |
| Autorité SQL cellulaire | `src/context/love_postgresql_authority_component_0287.py`, `src/context/love_postgresql_authority_binding_0287.py`, `src/context/postgresql_cell_client_0287.py` |
| Composition runtime Love | `src/context/love_installed_runtime_factory_0287.py`, `src/context/love_manual_installed_runtime_provider_0287.py`, `src/context/love_tool_bounded_installed_runtime_composer_0287.py` |
| Configuration canonique | `config/components.ini`, `config/love_installed_runtime.ini`, `config/scheduler.ini`, `config/language_models.ini`, `config/paths.ini` |

La prochaine revue de code doit parcourir les fonctions de construction et les
injections effectives, pas seulement les noms de fichiers : notamment le corps
de `build_autonomous_scheduler()`, le bootstrap OpenRC installé, le
raccordement du receiver de proposition, le constructeur du graphe, la
construction des dix handlers et la valeur effective de
`github_research_love_service.factories.execution_components`. Les ports
d'entrée/sortie du spécialiste SDF doivent être suivis jusqu'à leur
consommateur et leur reçu durable. Les dix handlers décrivent le pipeline cible ;
ils ne constituent pas une commande de créer dix composants.
