# Plan de développement du spécialiste SDF — 0297

## 1. Objet et périmètre

Ce plan transforme l'inventaire d'architecture 0296 en séquence de développement concrète pour terminer le premier spécialiste scientifique SDF, identifié par `research-scientist:sdf` et `specialist:sdf`.

Le périmètre courant est strictement limité à ce spécialiste et à ses raccordements nécessaires. Les neuf autres handlers du catalogue décrivent le pipeline cible ; ils ne sont pas à créer dans cette tranche. L'échange Copilot de contexte plateforme est déjà fonctionnel et doit être préservé, avec ses workflows et artefacts réels.

Le SDF instruit une proposition, explore et compare des plans, consulte des capacités existantes et remet un rapport scientifique traçable au Scheduler B. Il ne crée pas lui-même de tâches exécutables, n'admet rien, ne lance aucun travail de laboratoire et ne publie rien sur GitHub.

## 2. État de départ constaté dans les sources

L'audit source détaillé est maintenu dans [SDF_SPECIALIST_WIRING_AUDIT_0297.md](../history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md). Il confirme que le moteur et les contrats sont présents, mais qu'aucun gateway concret SDF n'est trouvé, que les laboratoires génériques restent déclaratifs et que Scheduler B ne compose pas SDF.

### 2.1 Déjà présent

- `src/contracts/sdf_specialist.py` définit les contrats immuables de candidats, scores multidimensionnels, évaluations, consultations, budgets de recherche et rapports.
- `src/experts/sdf_research_specialist.py` implémente la boucle d'exploration bornée, la validation des réponses de passerelle, les compteurs d'utilisation et la frontière de Pareto.
- Le spécialiste reçoit une identité durable `ResearchScientist` et impose `research-scientist:sdf`.
- Le spécialiste dépend du protocole `SDFResearchGateway`, injecté ; il ne possède ni transport, ni registre, ni Scheduler, ni persistance.
- `build_autonomous_scheduler()` construit Scheduler B, EventBus, Registry et les composants déclarés ; dans la composition relue, SDF n'est pas encore construit ni enregistré.
- `config/components.ini` déclare les laboratoires et leurs logiciels/probes. Une déclaration de capacité ou la présence d'un exécutable ne constitue pas un backend de laboratoire opérationnel.
- La composition OpenRC et le provider runtime existant réutilisent des ports déjà composés. Le provider manuel ne reconstruit pas un Scheduler ni des composants.
- La configuration conserve `execution_components =` vide. Cette valeur est volontaire tant que les providers métier réels ne sont pas identifiés et validés.
- Le transport Copilot existant utilise `autodoc-controlled-research.yml`, `autodoc-copilot-orientation.yml`, `server-context.json` et `copilot-orientation.json`, puis le polling Git Exchange. Cet échange est consultatif et ne vaut pas autorisation d'exécution.

### 2.2 Non démontré / bloquant

L'audit précis distingue les mécanismes génériques déjà disponibles des raccordements SDF absents. Les composants déclaratifs des laboratoires annoncent explicitement `load.status=not_connected` et `execution_backend=not_configured`. Les providers natifs identifiés sont spécialisés Love et ne satisfont pas le protocole SDF.

- Aucun `SDFResearchGateway` de production n'a été identifié dans les fichiers de composition inspectés ; le protocole abstrait seul ne permet pas de consulter les laboratoires ou modèles.
- Aucun raccord SDF n'apparaît dans le corps inspecté de `build_autonomous_scheduler()`.
- Le chemin exact entre une proposition Copilot/intake, le contexte scientifique et la construction du `SDFPlanCandidate` doit être établi sur les contrats et sources d'intake actifs.
- Le port durable exact pour candidats, consultations, évaluations et rapports SDF doit être recherché dans l'autorité PostgreSQL et les contrats de recherche déjà existants avant d'ajouter quoi que ce soit.
- Les modèles déclarés ne sont pas interchangeables : OpenVINO/E5 est l'embedder de recherche vectorielle, pas automatiquement le modèle génératif/évaluateur du SDF.
- Les laboratoires déclarés ne prouvent ni backend configuré, ni logiciel disponible, ni capacité de calcul réellement exécutable.
- Le mode d'invocation SDF dans la séquence d'autorisation doit être explicité : étape d'instruction pré-admission pilotée par Scheduler B ou tâche Scheduler explicitement admise. Aucune invocation autonome hors autorité Scheduler ne doit être introduite.
- Les valeurs métier des budgets SDF, délais, retry, ressources et charges ne doivent pas être inventées.

## 3. Architecture cible du seul chemin SDF

```text
Issue humaine / cycle GitHub
  → échange Copilot existant (server-context.json → copilot-orientation.json)
  → Git Exchange et intake serveur vérifié
  → proposition durable / références et contexte
  → décision d'autorisation pilotée par Scheduler B
  → adaptation vers SDFPlanCandidate + SDFSearchBudget
  → SDFResearchSpecialist
      ↔ SDFResearchGateway réel
          ↔ capacités spécialistes/laboratoires via proxies cellulaires
          ↔ modèle d'évaluation/variation réellement configuré
          ↔ recherche documentaire/vectorielle si justifiée
  → SDFSearchReport + candidats/évaluations/consultations sourcés
  → persistance et readback PostgreSQL par le composant/client cellulaire existant
  → résultat remis au Scheduler B
  → Scheduler B décide de la suite : qualification, graphe, admission
```

Le chemin de données volumineuses utilise les mécanismes existants `DataHandle`/memfd ; EventBus transporte le contrôle, les références, la corrélation et les accusés. PostgreSQL reste l'autorité durable. Qdrant est une projection/recherche reconstructible, jamais la source de vérité.

Il est interdit d'ajouter un Scheduler, EventBus, Dispatcher, queue, registry, manager, connexion PostgreSQL, store ou worker SQL parallèle. Les composants Go ne sont retenus que si une capacité Go existante et précisément identifiée apporte un port requis ; aucun sous-système Go hypothétique ne doit être créé.

## 4. Séquence de développement et critères de sortie

### Étape 0 — Réparer la validation documentaire 0296

- Aligner le token du test 0296 sur la formulation réellement présente dans le plan.
- Exécuter Ruff et le test 0296.
- Ne pas confondre cette correction documentaire avec une validation du runtime SDF.

**Sortie :** test documentaire 0296 vert chez l'utilisateur.

### Étape A — Audit complet du SDF et de ses dépendances

Sans modifier le runtime :

1. retrouver les tests SDF existants et établir leur couverture réelle ;
2. relire intégralement les contrats SDF, le moteur, les règles de code SDF et les contrats `ResearchScientist` / `SpecialistTaskPlan` ;
3. lire le chemin d'intake qui produit la proposition et les références Copilot réelles ;
4. suivre la composition OpenRC de bout en bout jusqu'à `build_autonomous_scheduler()`, au catalogue de handlers et aux ports enregistrés ;
5. inventorier les APIs cellulaires existantes pour appeler un composant, transmettre un DataHandle et corréler une réponse ;
6. inventorier les composants laboratoire et spécialistes réellement construits, leurs protocoles et leurs preuves de disponibilité ;
7. identifier le modèle d'évaluation/variation réellement configuré ; distinguer explicitement génération, scoring, embedding E5 et recherche Qdrant ;
8. suivre les capacités SQL de persistance/relecture des objets de recherche et des scientifiques.

Livrable obligatoire : matrice `SDF → port → composant concret → protocole cellulaire → entrée/sortie → persistance → preuve → statut`. Chaque ligne est marquée présent, raccordé, testé ou ouvert.

**Sortie :** aucune hypothèse de provider ; toutes les dépendances SDF sont reliées à des sources et fichiers précis.

### Étape B — Verrouiller le contrat d'entrée et la décision d'invocation

- Définir comment les références de proposition, Issue racine/source, contexte, contraintes et preuves sont transformées en candidat racine SDF.
- Définir le lien durable entre proposition, work package, scientifique SDF, candidat initial et cycle.
- Choisir et documenter le point exact où Scheduler B autorise l'instruction SDF. Si cela nécessite une admission, respecter le mécanisme existant et ses politiques ; ne pas contourner `handler_admission.enabled=false`.
- Définir le refus explicite des propositions invalides, non filées, non approuvées ou sans contexte suffisant.
- Ne pas traiter une orientation Copilot comme une approbation.

**Sortie :** entrée typée reproductible et invocation sous contrôle exclusif de Scheduler B.

### Étape C — Implémenter la passerelle cellulaire SDF réelle

- Implémenter le protocole `SDFResearchGateway` à partir des composants/proxies existants identifiés à l'étape A.
- `consult()` interroge uniquement les spécialistes/laboratoires disponibles et autorisés ; chaque réponse doit identifier sa source, sa méthode, ses contraintes et ses preuves.
- `assess()` utilise le modèle réel retenu et retourne des scores par dimension, direction, confiance, méthode et preuves.
- `propose_variants()` produit des candidats liés au parent et à la même proposition source.
- Respecter les budgets d'appels et les limites transmises ; interrompre en mode fermé en cas de dépassement, d'absence de backend ou de réponse non vérifiable.
- Utiliser EventBus pour le contrôle/corrélation/ACK et DataHandle/memfd pour les contenus volumineux ; aucun appel direct composant-à-composant.
- Ne pas utiliser E5 comme substitut à un modèle de raisonnement.

**Sortie :** une passerelle concrète, testable avec composants réels, sans faux backend ni réponse simulée en production.

### Étape D — Persistance, idempotence et reprise

- Réutiliser d'abord les contrats et tables de recherche/scientifique existants après audit ; n'ajouter un schéma que si l'absence est démontrée.
- Persister le candidat, les consultations, évaluations, scores, rapport et leurs références/digests de façon append-only.
- Établir la clé d'idempotence du cycle SDF et le comportement de rejeu exact.
- Relire les objets depuis PostgreSQL par le même composant et le même `PostgreSqlCellClient`.
- Garantir qu'une interruption ne transforme pas un résultat incomplet en rapport final et ne libère aucune ressource sans preuve.
- Ne pas persister Qdrant comme autorité ; toute projection doit pouvoir être reconstruite depuis SQL.

**Sortie :** rapport SDF durable, relisible et idempotent après redémarrage/rejeu.

### Étape E — Raccordement à Scheduler B et au catalogue

- Déterminer depuis les sources si le SDF est un spécialiste invoqué par un handler existant ou s'il requiert un descriptor/handler dédié ; ne pas décider sur la seule base du nom.
- Enregistrer le raccord dans la composition canonique de `build_autonomous_scheduler()`, pas dans un Scheduler secondaire ni dans la composition tool-bounded.
- Fournir uniquement les ports nécessaires au SDF et réutiliser le Registry/HandlerCatalog existant.
- Le résultat SDF est un avis et un plan de travail ; Scheduler B garde la décision de créer le graphe, de promouvoir READY, d'admettre et de lancer.
- Aucun des neuf autres handlers ne devient un composant par effet de bord de ce raccordement.

**Sortie :** une invocation SDF traçable dans la composition canonique, avec autorité Scheduler inchangée.

### Étape F — Validation fonctionnelle et défaillances

Couvrir au minimum :

- proposition correcte, proposition refusée et filiation invalide ;
- budget épuisé à chaque dimension ;
- absence d'un laboratoire, d'un spécialiste ou du modèle ;
- réponse cellulaire tardive, dupliquée, mal corrélée ou mal formée ;
- candidats dupliqués, parent incorrect et source Copilot modifiée ;
- scores incompatibles, preuves absentes et frontière de Pareto ;
- interruption avant persistance, après persistance et avant readback ;
- rejeu idempotent sans double consultation ou double écriture ;
- reprise avec état SQL relu et ressources non libérées à tort.

**Sortie :** tests unitaires, contrats, cellules, PostgreSQL réel et test de cycle SDF intégrés. Les tests isolés ne valent pas preuve runtime installé.

### Étape G — Validation OpenRC installée

- Vérifier le service OpenRC réel sur `bareaux`, le PID Scheduler et son cgroup.
- Exécuter une demande SDF autorisée depuis l'entrée réelle jusqu'au rapport relu depuis PostgreSQL.
- Vérifier corrélation, reçus, preuves, budgets consommés, projections éventuelles et absence de publication implicite.
- Arrêter le service, vérifier la fermeture propre et rejouer le cycle pour démontrer l'idempotence.
- Conserver les preuves d'exploitation et actualiser la roadmap.

**Sortie :** un cycle SDF complet démontré sur le runtime installé. Le point 5 global ne sera clos que lorsque ses autres critères globaux seront également prouvés.

## 5. Matrice d'acceptation du spécialiste

| Frontière | Preuve exigée |
|---|---|
| Entrée | proposition relue, lignée/digest validés, contexte et candidat racine corrélés |
| Autorisation | décision Scheduler B explicite ; aucune autorisation Copilot implicite |
| Gateway | consultations et évaluations réelles, sources/méthodes/preuves traçables |
| Bornage | budgets candidats/profondeur/modèles/outils/consultations strictement respectés |
| Sortie | rapport, évaluations, consultations et frontière de Pareto cohérents |
| Durabilité | reçu SQL terminal, readback exact et rejeu idempotent |
| Composition | ports réels dans le Scheduler B canonique ; aucune autorité parallèle |
| Exploitation | cycle réel OpenRC, preuve PID/cgroup et reprise après interruption |

## 6. Fichiers et sources de référence

- `src/contracts/sdf_specialist.py`
- `src/experts/sdf_research_specialist.py`
- `src/context/autonomous_scheduler_openrc_service_0289.py`
- `src/context/configured_laboratory_component_0289.py`
- `src/context/love_installed_runtime_factory_0287.py`
- `src/context/love_manual_installed_runtime_provider_0287.py`
- `src/context/love_tool_bounded_installed_runtime_composer_0287.py`
- `src/context/postgresql_cell_client_0287.py`
- `config/components.ini`, `config/scheduler.ini`, `config/language_models.ini`
- `doc/architecture/KERNEL_AND_SCHEDULER.md`
- `doc/architecture/LABORATORIES_AND_RESEARCH_EXECUTION.md`
- `doc/architecture/AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md`
- `doc/history/code-rules/0296_end_to_end_runtime_wiring_rule.md`

## 7. Conditions de reprise du développement runtime

Le développement runtime ne reprend qu'après clôture de l'étape A et validation de la matrice des dépendances SDF. Aucun provider ne doit être écrit avant d'avoir identifié son composant cible, son protocole d'appel réel, le modèle utilisé, le chemin SQL de persistance et la preuve de clôture attendue.

Les valeurs métier manquantes sont demandées/validées explicitement. Les paramètres de test ne deviennent jamais des paramètres de production par copie. `handler_admission.enabled=false` reste inchangé tant que les critères globaux d'admission ne sont pas satisfaits.
