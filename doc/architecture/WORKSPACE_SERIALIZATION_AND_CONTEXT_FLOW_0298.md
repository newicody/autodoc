# Espace de travail, sérialisation et circulation des contextes — 0298

## 1. Décision d'architecture verrouillée

Le runtime distingue trois plans qui coopèrent sans se confondre :

1. **Espace de travail vivant (Python)** : graphe d'instances et d'objets enfants, contexte de travail hydraté, données intermédiaires, consultations, évaluations et résultats en cours. Les objets internes à un même composant peuvent collaborer directement dans les limites de sa propriété.
2. **Durabilité opérationnelle et reprise (PostgreSQL)** : autorité Scheduler B, commandes, graphes de tâches, admissions, budgets consommés, réservations, tentatives, reçus d'effets externes, checkpoints cohérents et résultats qui doivent survivre. PostgreSQL n'est pas le journal de chaque mutation Python.
3. **Capitalisation scientifique et projet** : expériences et connaissances sélectionnées/validées du scientifique, artefacts conservés, révisions du contexte de projet et projections Qdrant/E5 reconstructibles.

Règle normative : **un objet n'est pas persisté parce qu'il existe ; il l'est parce que son information doit survivre, être partagée, auditée, publiée ou permettre une reprise correcte.**

Aucun Scheduler, EventBus, Dispatcher, queue, registry, manager, store, worker SQL, connexion PostgreSQL ou protocole de transport parallèle n'est créé. Les composants communiquent par les frontières cellulaires existantes ; EventBus transporte contrôle/corrélation/ACK, DataHandle/memfd transporte les contenus volumineux. Scheduler B reste l'unique autorité d'admission et d'exécution.

## 2. Identités et instances

Ne jamais confondre :

- **définition/type** : classe ou capacité versionnée, fournie par le code et la composition ;
- **identité scientifique** : par exemple `research-scientist:sdf`, portable entre laboratoires ;
- **instance d'intervention** : participation concrète de cette identité dans une mission, une visite ou un espace de travail ;
- **instance de composant** : composant MissiPy composé et possédé par le runtime ;
- **objet enfant** : valeur ou ressource créée pendant le traitement ;
- **exécution Scheduler** : tâche, lancement et tentative effectivement admis.

Une identité de spécialiste peut avoir plusieurs instances d'intervention simultanées ou successives, éventuellement dans plusieurs laboratoires. Une instance d'intervention ne remplace ni ne possède l'identité scientifique. La visite rattache une mission à un laboratoire ; elle ne transfère pas la mémoire scientifique.

Chaque instance qui doit être distinguée dans une reprise reçoit une référence déterministe liée au traitement et à son rôle. Les objets purement internes peuvent rester des nœuds privés du snapshot et ne nécessitent pas chacun une référence SQL. Les références ne doivent jamais être dérivées de `id(obj)`, d'une adresse mémoire ou d'un PID réutilisable.

## 3. Contexte : cinq vues séparées

1. **Contexte projet** : objectifs, hypothèses, campagnes/expériences, méthodes, données, résultats et révisions durables.
2. **Contexte de travail** : snapshot cohérent sélectionné pour une mission, avec révision source, références, preuves, contraintes et artefacts utiles.
3. **Mémoire scientifique** : capacités, aptitudes, expériences et connaissances du scientifique ; distinguer observations provisoires, expériences acquises et connaissances validées.
4. **Contexte de communication** : conversation, messages, corrélation, destinataires, séquences, réponses et artefacts échangés.
5. **Contexte d'exécution** : graphe vivant Python, instances et objets enfants, buffers, états intermédiaires, dépendances et ressources du traitement.

Ces contextes se référencent. Ils ne sont pas fusionnés dans une seule structure mutable. Un lot de calcul conserve son snapshot d'entrée ; une nouvelle révision ne l'altère pas silencieusement. L'intégration d'un changement s'effectue à une frontière sûre, selon la politique de contexte et une décision Scheduler.

## 4. Invocation et livrables

Une invocation de spécialiste est une participation située, portée par les contrats de mission/visite ou de tâche spécialiste. Elle reçoit un contexte explicite, des références de preuves et d'artefacts, des contraintes et un contrat de sortie.

Le spécialiste peut :
- analyser et produire des observations/résultats typés ;
- consulter un autre spécialiste ou une capacité de laboratoire via un échange cellulaire autorisé ;
- proposer des tâches, dépendances, variantes ou enrichissements ;
- fournir des artefacts et leurs digests/provenances.

Il ne peut pas s'auto-admettre, lancer des tâches, créer un Scheduler ou modifier seul le contexte projet canonique. Un `SpecialistTaskPlan` est une proposition structurée ; Scheduler B le projette, l'arbitre et décide du graphe exécutable.

Les sorties sont classées avant persistance :
- temporaire : reste dans l'espace de travail ;
- résultat de tâche/visite : conservé avec provenance et clôture ;
- artefact volumineux : CAS ou stockage adressé par digest, référencé par descripteur ;
- expérience scientifique : ajout append-only à l'identité du scientifique ;
- connaissance : candidate puis validée/réfutée/supplantée selon preuve ;
- enrichissement projet : nouvelle révision uniquement après validation explicite.

## 5. Sérialisation et réhydratation

### 5.1 Ce qui doit être sérialisable

Les spécialistes qui interviennent dans un laboratoire doivent pouvoir être reconstruits avec :
- leur identité scientifique stable ;
- leur identité d'instance d'intervention, leur mission, visite et laboratoire ;
- le type/version de spécialiste et les paramètres métier nécessaires à sa reconstruction ;
- le contexte de travail exact (révision et références, ou snapshot explicite si le contenu a changé) ;
- les preuves, artefacts, conversation et état de progression utile ;
- les enfants nécessaires à la reprise, leurs liens et l'ordre significatif ;
- les reçus d'opérations externes et clés d'idempotence ;
- le point de reprise et la version du codec/algorithme.

Les composants doivent également exposer un état réhydratable limité à leurs données métier/configuration versionnées, identité stable et progression utile. Leur état cellulaire et cycle de vie restent gouvernés par le runtime et les contrats de composant.

### 5.2 Ce qui ne doit pas être sérialisé comme état Python brut

Ne pas persister :
- l'objet Python lui-même, son adresse mémoire, `id()`, ses closures ou son graphe arbitraire de références ;
- les sockets, locks, tâches asyncio, EventBus, ComponentProxy, connexions PostgreSQL, handles de fichiers ou descripteurs memfd ouverts ;
- les instances de modèles, sessions d'inférence, processus externes ou handles natifs comme s'ils étaient réutilisables après redémarrage ;
- les secrets et paramètres privés non nécessaires à l'identité métier.

Ces ressources sont recréées/réinjectées par les composants et factories existants. Le snapshot contient des références symboliques et l'état métier nécessaire ; la réhydratation vérifie la disponibilité réelle des capacités avant de reprendre.

### 5.3 Format et frontière de snapshot

Réutiliser en priorité les `to_mapping()/from_mapping()`, codecs versionnés et contrats déjà présents. Pour les objets qui n'ont pas encore de codec, ajouter des codecs explicites et stricts, avec validation de schéma, canonicalisation JSON et digest. Ne pas introduire un sérialiseur générique de tout objet Python.

Le snapshot est une enveloppe versionnée du traitement : identité du run, séquence, révision de contexte, racine du graphe, état des nœuds nécessaires, ordre des collections, références de contenu externe, reçus, budgets et checkpoint précédent. Les contenus binaires passent par le CAS/memfd existant. Les données lourdes ne sont pas copiées dans les mappings SQL si elles disposent déjà d'un stockage adressé par digest.

Un checkpoint est cohérent à une frontière sûre : les appels externes en vol doivent être représentés par un reçu `prepared` ou `ambiguous` et réconciliés avant tout rejeu ; les appels acquittés doivent porter leurs références, digests et consommations. Aucun effet externe ne doit être rejoué aveuglément.

## 6. PostgreSQL : rôle minimal mais suffisant

PostgreSQL reste nécessaire au-delà du simple redémarrage du processus : il porte les autorités Scheduler B et les décisions qui ne peuvent être reconstruites depuis la RAM.

Pour un espace de travail scientifique, le chemin privilégié est :
1. un identifiant racine déterministe du traitement ;
2. des checkpoints immuables et ordonnés ;
3. une révision manifeste/membership comme marqueur durable ;
4. un digest canonique et un readback exact ;
5. des reçus d'effets externes aux frontières qui l'exigent ;
6. une référence CAS pour les gros contenus ;
7. un résultat final et sa provenance lorsque le traitement est clôturé.

Les objets enfants purement internes peuvent être inclus dans le snapshot racine. Il n'est pas requis d'enregistrer un objet SQL, une relation SQL ou une révision pour chaque nœud Python. La granularité de persistance est déterminée par les besoins de reprise, d'audit et de partage, non par la granularité du graphe mémoire.

Réutiliser le composant PostgreSQL, son unique connexion, `PostgreSqlCellClient`, `CELL_MESSAGE` et les opérations génériques existantes. Ne créer aucune table, autorité, connexion ou store parallèle sans preuve d'un besoin transactionnel non couvert.

## 7. État de l'existant : réutiliser avant d'ajouter

| Domaine | Éléments existants | État à ne pas surestimer |
|---|---|---|
| Identité scientifique | `ResearchScientist`, codecs/mappings, persistance des capacités, aptitudes, expériences et connaissances | Ce n'est pas une instance de spécialiste par visite |
| Invocation | `LaboratoryVisitRequest`, `SpecialistTaskRequest`, résultats de visite/tâche | Ne prouve pas à lui seul un provider de production |
| Plans | `SpecialistTaskPlan`, dépendances et codecs de mapping | Proposition, pas exécution |
| Communication | `SpecialistLaboratoryMessageV2`, conversations, artefacts et références | Le contrat n'établit pas à lui seul une route/consumer SDF actif |
| Contextes | révisions, change sets, bindings et impact de tâche | Le raccordement à toutes les tâches/checkpoints runtime reste à démontrer |
| Composants/laboratoires | configuration, identité de composant, cycle de vie cellulaire et proxies | Métadonnées de laboratoire ne sont pas état d'instance sérialisé |
| SDF | codecs A4, identité/reçus/checkpoints A5, primitives SQL A6 | A6 reste à valider localement/live ; le moteur n'utilise pas encore le checkpoint |
| Scheduler | commande, graphe, lancement, tentatives, réservations, reprise | Autorité opérationnelle durable, ne pas la déplacer dans le snapshot scientifique |

Des contrats possèdent déjà des `to_mapping()` et des codecs de réhydratation. Cela ne signifie pas que toutes les instances runtime de spécialistes ou de composants sont sérialisables. L'audit doit inventorier les codecs par type, vérifier les aller-retours et identifier les dépendances runtime à réinjecter.

## 8. Étapes de réalisation et portes de sortie

### 0298-A — Audit des codecs et des factories (sans changement runtime)

- Inventorier tous les contrats de spécialiste, visite, tâche, plan, message, conversation, contexte, composant, laboratoire, résultat et artefact.
- Pour chaque type, relever `to_mapping`, `from_mapping`, schema/version, tests round-trip et persistance existante.
- Identifier les objets runtime réellement instanciés par les factories/compositions et les dépendances non sérialisables (gateway, executor, proxy, modèle, ressources).
- Tracer un cycle réel : identité scientifique → instance de visite → contexte → spécialiste/composants utilisés → livrables → enrichissement scientifique/projet.
- Sortie : matrice présence/raccordement/tests ; liste minimale des codecs manquants, sans inventer d'instance générique avant preuve.

### 0298-B — Définir le snapshot de l'espace de travail

- Définir l'enveloppe versionnée du run et ses références stables.
- Définir l'identité d'une instance d'intervention distincte de `specialist_ref`, `scientist_ref`, `laboratory_ref` et `task_ref`.
- Définir la représentation des nœuds enfants : inclusion dans le snapshot par défaut ; références propres seulement quand partage, reprise indépendante ou provenance l'exige.
- Définir les références de composants/capacités et leur rebind par les factories existantes.
- Définir la capture du contexte projet/travail et les règles de fraîcheur/immutabilité.
- Sortie : contrats et codecs versionnés, déterministes, stricts et round-trip, sans persistance SQL supplémentaire.

### 0298-C — Raccorder la sérialisation des spécialistes et composants

- Adapter les contrats et mappings existants au lieu de créer une hiérarchie parallèle.
- Sérialiser l'identité, l'état métier utile, la mission/visite, le contexte et les références d'artefacts.
- Réhydrater via les factories/compositions et composants déjà déclarés ; réinjecter gateways, proxies, EventBus, clients et backends actifs.
- Refuser une reprise si le type/version ou une capacité indispensable n'est pas disponible ; ne jamais substituer un faux provider.
- Tester plusieurs instances du même spécialiste dans des visites/laboratoires distincts, et le même composant utilisé par plusieurs nœuds.
- Sortie : round-trip instance → snapshot → nouvelle instance équivalente, sans conserver les objets Python originaux.

### 0298-D — Raccorder le graphe de travail et les flux de contexte

- Construire/hydrater le graphe Python racine, enfants et relations utiles.
- Tester partage d'un même enfant par plusieurs parents si le contrat l'autorise, détection de cycles et ordre stable.
- Raccorder hydratation du contexte, consultations/messages, livrables, notifications de changement et intégration à un checkpoint.
- Conserver les snapshots d'entrée immuables et intégrer les nouvelles révisions uniquement aux frontières sûres décidées par Scheduler B.
- Distinguer résultat temporaire, résultat durable, expérience, connaissance candidate/validée et révision projet.
- Sortie : circulation de données et communication démontrées dans une mission multi-spécialistes/multi-laboratoires.

### 0298-E — Réduire les écritures PostgreSQL au strict nécessaire

- Définir les frontières de checkpoint en fonction du coût de reprise et des effets externes, sans inventer de cadence ou de timeout.
- Inclure dans un checkpoint les états Python utiles et références CAS, pas les handles natifs.
- Persister avant/après les effets externes selon leur sémantique et réconcilier les reçus ambigus.
- Utiliser les primitives génériques et le client cellulaire PostgreSQL existants ; le manifeste/revision reste le marqueur de commit.
- Tester interruption avant/pendant/après écriture, lecture exacte, rejeu identique, collision immuable et restauration d'un graphe enfant.
- Sortie : reprise sans double effet, double libération ni perte de résultat confirmé.

### 0298-F — Raccorder le moteur SDF

- Faire utiliser au moteur les codecs, l'identité de run et les checkpoints A5/A6.
- Remplacer la dépendance au seul front en mémoire par une boucle capable de reprendre depuis le dernier checkpoint validé.
- Reprendre l'ordre exact du front, les budgets consommés, les consultations/évaluations et les reçus gateway.
- Réconcilier tout appel ambigu avant de poursuivre ; interdire les consultations dupliquées.
- Ne pas appeler `analyze()` dans la composition tant que le gateway cellulaire réel et le hook pré-admission Scheduler B ne sont pas raccordés.
- Sortie : SDF interruptible/reprenable avec preuve SQL/readback.

### 0298-G — Capitalisation et validation bout-en-bout

- Relier les livrables au projet et à l'instance d'intervention qui les a produits.
- Ajouter les expériences au scientifique de manière append-only ; promouvoir une connaissance seulement avec validation/provenance.
- Créer une nouvelle révision projet uniquement pour un enrichissement retenu.
- Reconstituer les projections Qdrant/E5 à partir des sources SQL validées.
- Valider les tests unitaires/contrats, cellules, PostgreSQL live et cycle OpenRC installé, y compris panne et reprise.
- Sortie : un cycle multi-spécialistes/multi-laboratoires traçable, reprenable et capitalisant uniquement les résultats retenus.

## 9. Critères d'acceptation globaux

- Plusieurs instances d'une même identité scientifique peuvent intervenir sans collision dans des visites/contextes différents.
- Un spécialiste et les composants qu'il utilise peuvent être sérialisés puis reconstruits sans sérialiser code, closures, sockets, modèles ou handles natifs.
- Le contexte exact et sa révision sont retrouvés ; aucune mise à jour silencieuse d'un snapshot en cours.
- Les messages, réponses, livrables et preuves conservent corrélation, ordre et provenance.
- Les enfants nécessaires sont restaurés dans le bon ordre et les relations validées ; les objets purement internes n'exigent pas chacun une ligne SQL.
- Le checkpoint est cohérent, immuable, relu et rejouable ; les effets externes ambigus sont réconciliés avant reprise.
- Scheduler B reste l'unique autorité d'admission/exécution ; PostgreSQL reste son autorité durable.
- Les expériences/connaissances/projets ne sont enrichis qu'à partir des résultats retenus.
- Aucun provider, budget, timeout, retry, profil ressource ou cadence de checkpoint n'est inventé.

## 10. Références de code et de conception

- `src/contracts/research_scientist.py` et `src/context/research_scientist_durable_0287.py`
- `src/context/specialist_multitask_model_0287.py`
- contrats et codecs `LaboratoryVisitRequest`, `SpecialistLaboratoryMessageV2`, conversations et artefacts
- `src/contracts/sdf_specialist_recovery.py` et `src/contracts/sdf_specialist_recovery_codec.py`
- `src/context/postgresql_cell_client_0287.py`
- `src/context/context_revision_sql_authority_0287.py`
- `src/context/context_revision_task_impact_0287.py` et `context_revision_scheduler_execution_0287.py`
- `doc/architecture/AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md`
- `doc/history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md`
- `doc/ROADMAP.md`
