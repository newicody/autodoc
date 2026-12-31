# Modèle commun des composants Laboratoire et Spécialiste

## Objet

Ce document fixe le modèle de développement commun des composants Laboratoire et Spécialiste. Il s'appuie sur les contrats et mécanismes déjà présents ; il ne crée ni framework parallèle, ni proxy, ni bus, ni registre, ni Scheduler supplémentaire.

Le but est d'unifier le cycle de vie, les frontières cellulaires, l'accès aux données et les preuves d'exécution, sans fusionner les responsabilités métier.

## Sources de référence auditées

- `doc/history/code-rules/code_rule.md` : composant coopératif, hooks `initialize()`, `tick()`, `context()`, messages cellulaires optionnels, ComponentProxy obligatoire, Scheduler comme autorité.
- `src/contracts/component.py` : contrat de composant du noyau.
- `src/runtime/component_proxy_base.py` : membrane proxy, `ComponentCellAccess`, `ComponentDataBlockAccess`, inbox EventBus et propriété des blocs memfd.
- `src/runtime/cell_message_memfd.py` : acquisition et duplication des blocs associés à un CELL_MESSAGE.
- `src/runtime/memfd_data_block.py` : création, scellement, lecture, duplication et fermeture des blocs.
- `src/runtime/memfd_fd_transport.py` : transfert interprocessus corrélé par AF_UNIX/SOCK_SEQPACKET et SCM_RIGHTS.
- `src/context/configured_laboratory_component_0289.py` : composant Laboratoire concret conforme au contrat Component.
- `src/context/native_love_laboratory_first_specialist_0287.py` et `native_love_laboratory_second_specialist_0287.py` : moteurs métier/providers Love réutilisés par les composants spécialistes cellulaires `LoveConceptAffectSpecialistComponent` et `LoveRelationalDynamicsSpecialistComponent`.
- `src/context/native_love_laboratory_scheduler_binding_0287.py` et `native_love_laboratory_collaboration_scheduler_binding_0287.py` : raccords au Scheduler existant.
- `src/context/specialist_laboratory_message_v2_0287.py` : échanges typés, corrélation, idempotence, artefacts et continuation.
- `src/experts/sdf_research_specialist.py` : algorithme métier SDF non encore raccordé au composant runtime ; sa refactorisation a retiré `SDFResearchGateway` et expose des callbacks d'opérations fournis par le composant propriétaire. Le raccordement cellulaire de ces callbacks et leur persistance/readback restent à terminer.

## Constat d'audit 5.0

| Surface | État observé | Conséquence |
|---|---|---|
| Laboratoires configurés 0289 | Implémentent directement `Component`, les hooks communs et `on_cell_message()`. | Référence de cycle de vie à conserver. |
| Spécialistes Love | Deux classes `Component` dédiées existent et sont composées dans Scheduler B ; elles réutilisent les moteurs/providers métier Love. | Les frontières runtime cellulaires sont présentes ; leurs `ComponentModelSpec` versionnés restent à déclarer. |
| Échanges spécialiste/laboratoire | Contrats v2 avec identité, conversation, visite, corrélation, idempotence, artefacts et références. | À conserver comme protocole métier ; il ne remplace pas le transport EventBus/memfd. |
| Scheduler | Les bindings réutilisent le Scheduler et ses handlers. | Aucun spécialiste ni laboratoire ne crée son propre ordonnanceur ou n'admet sa propre tâche. |
| Accès cellulaire | `ComponentCellAccess.request_cell()` et `data_blocks` existent déjà via le proxy. | Tout nouveau raccord doit utiliser cette façade, pas un port direct injecté d'un autre composant. |
| Données volumineuses | `DataHandle` référence les blocs ; le proxy possède les blocs locaux ; le consommateur acquiert une duplication indépendante. | Reprendre exactement cette propriété et cette durée de vie. |
| Transfert interprocessus | `send_memfd_fds()` / `recv_memfd_fds()` existent et exigent un canal AF_UNIX/SOCK_SEQPACKET. | Pas de nouveau protocole FD ; le contrôle et la corrélation restent liés au message cellulaire. |
| Inférence et solveurs | La déclaration/probe d'un logiciel ne prouve pas qu'un backend est configuré ou exécuté. | Les contextes doivent distinguer capacité déclarée, disponibilité détectée, backend configuré et exécution prouvée. |

## Audit comparatif des classes spécialistes cellulaires existantes

L'audit porte maintenant sur les classes réellement présentes dans le runtime,
et non sur les seuls providers métier historiques.

| Représentation | Classe / modèle constaté | Contrat structurel disponible |
|---|---|---|
| SDF de Gare | `SDFResearchSpecialistComponent`, avec `SDF_COMPONENT_MODEL` | Seul modèle spécialiste examiné qui déclare actuellement un `ComponentModelSpec` versionné. Il utilise `COMPONENT_META_ROOT_SPEC`, expose ses capacités et profils de cycle de vie/communication, puis reçoit l'accès cellulaire du proxy par `bind_cell_access()`. Le rôle métier du SDF reste celui de spécialiste de Gare. |
| Spécialiste Love concept/affect | `LoveConceptAffectSpecialistComponent` | Sous-classe concrète de `Component`, avec `bind_data_blocks_access()`, `initialize()`, `tick()`, `context()` et `on_cell_message()`. Aucun `__component_model_spec__` n'est déclaré dans cette classe. |
| Spécialiste Love relationnel | `LoveRelationalDynamicsSpecialistComponent` | Même membrane générale `Component` et mêmes hooks cellulaires que le spécialiste Love concept/affect. Aucun `__component_model_spec__` n'est déclaré dans cette classe. |
| Exécuteur E5 dédié | `SpecialistE5EmbeddingComponent`, avec `SPECIALIST_E5_COMPONENT_MODEL` | Modèle versionné fondé sur la métaclasse racine, mais sa mission est l'embedding/exécution. Il ne constitue pas un troisième spécialiste à inclure dans la famille. |
| Providers Love natifs | `NativeLoveLaboratoryProvider` et `NativeLoveCollaborativeLaboratoryProvider` | Objets providers métier utilisés par les composants et le binding du laboratoire ; ils ne dérivent pas de `Component` et ne sont donc pas des modèles de composants spécialistes. |

### Invariants effectivement communs

Les deux classes Love partagent une partie de leur forme runtime : héritage de
`Component`, liaison de l'accès memfd fourni par le proxy, hooks coopératifs,
réception d'un `CELL_MESSAGE` adressé par le Scheduler, validation des
références d'admission, vérification du digest du bloc d'entrée, émission d'un
résultat référencé par `DataHandle` et libération du bloc reçu.

Ces éléments ne démontrent pas une métaclasse spécialisée :

- les hooks `Component` et la validation de classe relèvent déjà du contrat et
  de la métaclasse racine communs à tous les composants ;
- `CELL_MESSAGE`, `ComponentProxy`, `DataHandle` et memfd sont des moyens
  runtime transversaux, pas des propriétés propres aux spécialistes ;
- le schéma de contexte commun `missipy.specialist.component_context.v1`
  décrit un état observable ; il ne constitue pas un `ComponentPropertySpec`
  versionné ni un contrat d'héritage de modèle.

### Différences métier qui empêchent encore une factorisation de modèle

Les deux composants Love ne reçoivent pas le même contrat d'entrée. Le
spécialiste concept/affect reçoit le texte d'étude dans un bloc
`missipy.love.study.text.v1`, référencé par
`subject_text_handle_id`. Le spécialiste relationnel reçoit un bloc JSON
`missipy.love.relational_dynamics.input_data.v1`, qui contient le texte et
le résultat vérifié de la première visite. Il valide en plus la filiation de
visite et l'identité du spécialiste précédent avant d'exécuter sa continuation.

Le SDF suit encore un autre parcours : intake, vérification de provenance et
invocation de recherche pré-admission, avec accès cellulaire à plusieurs
services. Son modèle versionné ne déclare pas de propriétés communes aux deux
composants Love, et ceux-ci ne déclarent actuellement aucun modèle versionné
permettant une comparaison fiable des propriétés, contrats I/O ou règles
d'héritage.

Il existe donc une membrane runtime commune, mais aucune preuve actuelle d'un
ensemble de propriétés de modèle propres aux spécialistes, identiques par
sémantique et soumises aux mêmes règles de validation et de propagation. Le
fait que les deux composants Love partagent des hooks ou des opérations de
transport ne suffit pas à transformer ces responsabilités génériques en
propriétés d'une métaclasse `Specialist`.

### Décision après comparaison des classes concrètes

- Conserver `ComponentMeta` comme métaclasse racine des trois composants
  spécialistes examinés ; ne pas créer `SpecialistMeta`.
- Conserver `SDF_COMPONENT_MODEL` sur `COMPONENT_META_ROOT_SPEC`.
- Ne pas créer de lien d'héritage de modèle entre Gare et SDF : l'appartenance
  du SDF à Gare est une relation métier/de composition du laboratoire, pas une
  dérivation de métaclasse ni une relation parent-enfant runtime.
- Avant de réexaminer la factorisation, déclarer les `ComponentModelSpec`
  manquants des deux composants Love avec leurs seules capacités et leurs
  contrats réellement établis. La comparaison devra ensuite porter sur les
  propriétés, contrats I/O et règles de propagation effectivement identiques,
  et non sur les seuls noms ou hooks communs.

Cette étape ne modifie aucun comportement runtime et ne transforme aucun
provider Love en composant.

## Modèle de développement unifié cible

Un Laboratoire et un Spécialiste qui doivent participer au runtime comme composants sont construits selon la même membrane du noyau :

1. Identité stable et version de contrat explicite.
2. Implémentation de `Component` avec `initialize()`, `tick()` coopératif et `context()`.
3. Réception des messages par `on_cell_message(event)` derrière le `ComponentProxy` existant.
4. Liaison des accès via `bind_cell_access(ComponentCellAccess)` et, si nécessaire, `bind_data_blocks_access(ComponentDataBlockAccess)`.
5. Contrats métier immuables, typés et versionnés ; politiques et budgets explicites.
6. Résultats avec références, provenance, statut, erreurs et preuves ; aucune autorité implicite.
7. Arrêt, annulation et libération des ressources dans le cycle de vie du composant/proxy.

Le modèle commun porte le cycle de vie et le transport. Les spécialisations restent distinctes :

- **Laboratoire** : décrit un environnement d'exécution, ses outils, versions, prérequis, capacités, ressources et résultats de solveur. Il exécute uniquement une tâche admise et adressée par le Scheduler.
- **Spécialiste** : porte une mission scientifique, des aptitudes, méthodes, expériences, profils E5 et une logique d'analyse. Il formule des propositions et résultats ; il ne s'auto-admet pas et ne lance pas un laboratoire.
- **ResearchScientist** : reste l'identité portable, les aptitudes, qualifications et expériences. Ce n'est ni un composant supplémentaire ni un registre parallèle.
- **Visite / conversation spécialiste-laboratoire** : reste le contrat métier de collaboration. Les messages v2 sont transportés par CELL_MESSAGE ; les références d'artefacts restent légères et leurs octets passent par DataHandle/memfd.

Un spécialiste peut être hébergé par un composant spécialisé ou participer à une visite d'un laboratoire selon la composition réelle. Dans les deux cas, toute frontière entre composants est une requête cellulaire adressée et corrélée. Un appel de fonction interne à un même composant reste autorisé ; un appel direct à la méthode d'un autre composant ne l'est pas.


## Distinction des niveaux génératifs et runtime

Pour le modèle Laboratoire/Spécialiste, les termes suivants désignent des
niveaux différents et ne doivent pas être utilisés comme synonymes :

- **Métaclasse** : mécanisme de construction et de validation des classes
  Component. `ComponentMetaFactoryMeta` amorce les métaclasses autorisées ;
  `ComponentMeta` est la métaclasse racine actuelle. Une métaclasse ne possède
  ni instance runtime, ni cycle de vie, ni proxy, ni mission métier.
- **Métacomposant** : famille sémantique de modèles dont les propriétés et
  contrats communs ont été démontrés. `Specialist` est actuellement une
  famille candidate ; ce nom ne prouve pas à lui seul qu'une métaclasse
  spécialisée existe ou doit être créée.
- **Modèle spécialisé** : spécification déclarative versionnée rattachée à une
  famille validée. La filiation de modèles n'impose ni héritage Python, ni
  hiérarchie runtime, ni possession d'instance.
- **Classe concrète** : classe Python construite ou validée par une métaclasse
  Component. Elle porte le comportement de la catégorie d'instance.
- **Instance Component** : objet runtime hébergé par le Scheduler B et encadré
  par son ComponentProxy.

En conséquence, le SDF est un spécialiste de Gare au niveau métier. Son
composant runtime n'est pas sa métaclasse ; son algorithme
`SDFResearchSpecialist` n'est pas non plus une classe de métaclasse. Le modèle
`SDF_COMPONENT_MODEL` continue d'utiliser `COMPONENT_META_ROOT_SPEC` tant
qu'une matrice de propriétés et de contrats ne justifie pas une métaclasse
`Specialist` dérivée. Il ne faut ni créer `SpecialistMeta` par convention de
nommage, ni « dériver le SDF » pour représenter son appartenance à Gare.

### Capacités d'inférence et responsabilité des spécialistes

Les modèles et leurs runtimes sont des capacités techniques consommées par un spécialiste ; ils ne deviennent ni des spécialistes, ni des laboratoires, ni des identités scientifiques.

Il faut distinguer strictement :

- **OpenVINO Runtime** : technologie qui charge, compile et exécute des modèles compatibles sur les périphériques disponibles.
- **OpenVINO GenAI** : API/runtime de génération de séquences, avec ses propres pipelines et paramètres de génération. Ce n'est pas un modèle.
- **multilingual-e5-small** : modèle d'embeddings. Il transforme des textes tokenisés en représentations vectorielles ; il ne génère ni raisonnement ni propositions.
- **Modèle génératif LLM** : modèle d'instruction exécuté par OpenVINO GenAI, distinct du modèle E5 et de son espace vectoriel.
- **Pipeline E5** : composition du tokenizer, des préfixes query/passage, de l'inférence OpenVINO, du pooling, de la normalisation et des validations de dimension.
- **Profil E5 spécialiste** : association métier entre une identité spécialiste, un rôle mémoire et un espace vectoriel versionné. Ce profil ne constitue ni une instance de composant, ni un moteur, ni un magasin de données.

La cible E5 est un composant standard dédié à chaque spécialiste qui utilise l'embedding. Il possède son identité, son `ComponentProxy`, sa configuration, son cycle de vie et ses profils/mémoires ; un profil reste un contrat de données, pas un composant autonome. Les poids physiques peuvent être identiques sur disque lorsque leur compatibilité complète est vérifiée, sans mutualiser les instances, profils, autorisations ou mémoires entre spécialistes. Le composant réutilise `MultilingualE5SmallPipelineFactory`, `OpenVINOEmbeddingPipeline` et les adapters E5 déjà présents ; il reçoit les demandes par `CELL_MESSAGE` et transporte les textes/vecteurs par DataHandle/memfd.

Qdrant reste un composant de service global partagé dans la composition canonique Scheduler B, avec binding qdrant-client réel et authorizer PostgreSQL. Il n'est ni instancié par spécialiste ni utilisé directement comme bibliothèque depuis le SDF. Le composant doit servir les espaces vectoriels compatibles et versionnés ; son binding actuel mono-`embedding_space_ref` doit être étendu sans créer un composant Qdrant par profil. Les `LLMAccessComponent` restent globaux, un par modèle génératif activé. Cette architecture cible ne doit pas être décrite comme raccordée avant preuve OpenRC, ComponentProxy, CELL_MESSAGE et memfd.

Le spécialiste conserve la responsabilité métier : il choisit le profil E5 autorisé pour son besoin, transmet les références du contexte de travail exact, interprète le rappel, puis valide les propositions générées contre ses contrats, preuves et contraintes. Le composant d'inférence ne possède pas sa mémoire scientifique, ne choisit pas son contexte projet, ne crée pas de tâche et ne décide pas de la validité scientifique. Son état persistant se limite aux références/versionnements nécessaires à la reconstruction ; les modèles chargés, tokenizers, pipelines et handles natifs sont réinjectés au démarrage.

Aucun composant spécialiste ne possède de Gateway, y compris comme port métier interne. Le SDF est un Component standard et utilise directement les interfaces cellulaires communes mises à sa disposition par son ComponentProxy, en particulier ComponentCellAccess, ainsi que les clients cellulaires standards déjà existants. La refactorisation de `SDFResearchSpecialist` a retiré `SDFResearchGateway` : l'algorithme reçoit maintenant les callbacks d'opérations et le writer de checkpoints depuis son composant propriétaire. Ces callbacks ne sont toutefois pas encore raccordés au parcours runtime du composant SDF ; leur implémentation doit réutiliser ComponentCellAccess et les clients cellulaires existants, sans protocole spécialisé.

## Règles d'accès memfd à appliquer sans variante

### Même processus / EventBus

1. Le producteur crée le bloc avec l'accès `ComponentDataBlockAccess.create()` ou `create_from_chunks()`.
2. Il joint le `DataHandle` à `Event.data_handles` et envoie le message par `ComponentCellAccess.request_cell()` ou le chemin EventBus existant.
3. Le proxy destinataire reçoit les références et les blocs associés selon le mécanisme existant.
4. Le consommateur utilise `CellMessageMemfdConsumer.acquire()` lorsqu'une acquisition indépendante est requise ; il ne recherche pas de bloc par URI et ne crée pas de registre.
5. Le consommateur ferme ses duplications ou transfère explicitement leur propriété avec `detach_blocks()`.
6. Le producteur conserve la propriété initiale jusqu'à la libération explicite ; les ACK, erreurs, délais et annulations suivent le contrat du message et le cycle de vie du proxy.

### Entre processus

Le plan de contrôle est d'abord adressé et corrélé sur le chemin cellulaire autorisé. Le transfert des descripteurs réutilise exclusivement `send_memfd_fds()` et `recv_memfd_fds()` sur un socket AF_UNIX/SOCK_SEQPACKET autorisé. Le récepteur valide l'identifiant d'événement, les DataHandle, le nombre de descripteurs et prend la propriété des FD reçus. Toute erreur ferme les FD partiellement acquis. Aucun transfert anonyme ou non corrélé n'est admis.

### Interdictions

- Ne pas sérialiser le corps volumineux ou un vecteur dans le payload JSON EventBus.
- Ne pas rouvrir un DataHandle par URI, ni rechercher des blocs dans un registre inventé.
- Ne pas partager le même FD propriétaire entre deux composants sans duplication.
- Ne pas libérer le bloc producteur avant l'acquittement et la fin de la durée de vie convenue.
- Ne pas ajouter de proxy, bus, queue, manager, registry ou transport memfd parallèle.
- Ne pas considérer les filtres Qdrant comme une autorisation ; la vérification d'accès reste côté composant/SQL.

## Séquence de migration

1. Garder `Component`, `ComponentProxyBase`, `ComponentCellAccess` et `ComponentDataBlockAccess` comme unique socle.
2. Extraire des providers spécialistes les responsabilités de composant uniquement lorsque cela apporte une frontière runtime réelle ; ne pas envelopper artificiellement chaque fonction métier.
3. Faire recevoir aux spécialistes leurs demandes via CELL_MESSAGE et DataHandle, sans appel direct du laboratoire vers le spécialiste.
4. Faire transiter les consultations SDF par le même contrat de demande/réponse cellulaire.
5. Aligner les contextes, résultats, erreurs, annulations, budgets et preuves sur les mêmes exigences.
6. Migrer ensuite les raccords PostgreSQL, E5 et Qdrant en conservant SQL comme autorité et les projections Qdrant comme reconstructibles.

## Revue des Code Rules

- `code_rule_review: done`
- `code_rule_update_required: false`
- `code_rule_reason: les règles existantes couvrent déjà le cycle Component/ComponentProxy, l'interdiction des appels directs, le chemin Scheduler et la réutilisation des mécanismes existants ; cette tranche les applique sans introduire de nouvelle technique.`
- `live_path_status: transition`
- `live_path_uses_real_backend: n/a`
- `context_contract_version: n/a`
- `context_contract_changed: false`
- `search_commands_bounded: n/a`

## Limites de cette tranche

Cet audit documentaire ne prouve pas encore que chaque raccord actuel respecte le modèle cible, ni qu'un spécialiste autonome est déjà composé comme composant. Les migrations runtime, les tests de frontière et le chemin vivant Scheduler B restent à réaliser. Aucune capacité de laboratoire ou d'inférence n'est déclarée opérationnelle par ce document.


## Audit runtime approfondi — premier raccord spécialiste

L'inspection du code confirme le patron concret à réutiliser pour un composant autonome :
`src/context/love_postgresql_authority_component_0287.py`. Il étend `Component`,
possède ses ressources pendant son cycle de vie, implémente `initialize()`,
`tick()`, `on_cell_message()`, `context()` et `finalize()`, reçoit
`ComponentDataBlockAccess` via `bind_data_blocks_access()` et renvoie les
résultats volumineux par `CellMessageResponse`. Le test
`tests/context/test_love_postgresql_authority_component_0287.py` vérifie son
hébergement par le `ComponentProxy` et son enregistrement par
`build_autonomous_scheduler()`. C'est le patron de composant de référence,
pas une classe à recopier avec un nouveau proxy.

Le raccord memfd existant expose déjà précisément les opérations nécessaires :

- `ComponentDataBlockAccess.create()`, `create_from_chunks()`,
  `iter_chunks()`, `get()`, `reference()`, `read()`, `duplicate()`
  et `release()`.
- `ComponentCellAccess.request_cell()` construit une requête cellulaire
  corrélée ; `ComponentProxyBase.request_cell()` place l'enveloppe JSON dans
  un bloc memfd distinct des blocs métier et gère timeout, annulation et
  nettoyage de la livraison.
- `ComponentProxy.decode_cell_message()` acquiert les blocs reçus et décode
  l'enveloppe ; `CellMessageMemfdConsumer.acquire()` permet une duplication
  indépendante lorsque le consommateur doit posséder sa propre durée de vie.
- `CellMessageResponse` permet au composant de renvoyer une enveloppe légère
  avec un ou plusieurs DataHandle de résultat.

### Écart précis à fermer

Le chemin natif Love R10/R11 reste un prototype de visite exécuté dans le
handler Scheduler :

`NativeLoveLaboratoryVisitRequestHandler.handle()` appelle
`execute_native_love_laboratory_visit()`, puis
`NativeLoveLaboratoryProvider.execute()`. Ce provider résout directement
l'étude et la tâche par `LoveLaboratoryInputResolver`, puis exécute la logique
du spécialiste dans le même processus. Le chemin prouve une analyse locale
dépendante du contenu et son admission par le Scheduler existant ; il ne prouve
pas encore une frontière autonome de composant spécialiste ni un échange
spécialiste/laboratoire par CELL_MESSAGE/memfd.

Il ne faut donc pas déclarer les spécialistes Love déjà migrés vers le modèle
unifié. Le fournisseur R10/R11 est à conserver comme implémentation métier et
comme test de non-régression, mais son invocation directe doit devenir une
transition explicitement bornée, puis être remplacée par une requête cellulaire
adressée au composant spécialiste.

### Première validation proxy du laboratoire configuré

Le test
`tests/context/test_configured_laboratory_component_proxy_0289.py` ajoute
maintenant un appel réel au composant Laboratoire via deux `ComponentProxy`
enregistrés dans un Scheduler, et non par appel direct à
`on_cell_message()`. Le composant demande son contexte par
`ComponentCellAccess.request_cell()`. Le proxy transporte l'enveloppe JSON
de la requête et de la réponse dans des blocs memfd, puis décode l'enveloppe
et libère son bloc JSON avant de rendre l'événement au demandeur. Le résultat
de contexte est assez petit pour rester dans cette enveloppe : après décodage,
`response.data_handles == ()` est donc attendu. Aucun bloc binaire métier
supplémentaire n'est créé dans ce scénario et aucune libération manuelle d'un
DataHandle de réponse n'est nécessaire.

Ce test valide le raccord cellulaire du laboratoire configuré et le nettoyage
du transport d'enveloppe ; il ne valide pas l'exécution d'un solveur et ne
ferme pas la migration des spécialistes. Le champ
`execution_backend=not_configured` reste attendu.

### Prochaine migration runtime

1. Extraire la responsabilité d'exécution spécialiste du provider laboratoire
   sans réécrire l'algorithme métier.
2. Héberger cette capacité derrière un composant `Component` enregistré par
   le Scheduler B et son `ComponentProxy` existant.
3. Faire porter l'appel par le contrat cellulaire existant : références de
   tâche, spécialiste, visite et corrélation dans l'enveloppe ; texte, pièces
   et autres corps volumineux dans DataHandle/memfd.
4. Utiliser les opérations existantes de `ComponentCellAccess` et
   `ComponentDataBlockAccess`. Le destinataire valide les DataHandle et leur
   digest, traite le contenu, puis répond par CELL_MESSAGE et, si nécessaire,
   un résultat memfd.
5. Le laboratoire ne conserve pas de référence d'objet Python vers le
   spécialiste et n'appelle aucune de ses méthodes. Le Scheduler reste
   l'autorité d'admission et de dispatch.
6. Reprendre le même patron pour le second spécialiste Love, puis pour SDF
   et les futurs spécialistes, sans créer une hiérarchie parallèle de managers.

La première migration ne doit pas introduire un nouveau transport ni un nouveau
contrat de données si les contrats de tâche, visite, artefact et DataHandle
peuvent être réutilisés. Il faut d'abord déterminer le mapping exact entre
`SpecialistTaskRequest`, `LoveStudyRequest`, les artefacts persistés SQL et
les blocs memfd ; ne pas réintroduire le résolveur mémoire de test dans le
chemin installé.

### Première tranche de réhydratation des contrats

Le module `src/context/specialist_laboratory_request_codec_0289.py`
réhydrate les contrats existants `LaboratoryVisitRequest`,
`LoveStudyRequest` et `SpecialistTaskRequest` depuis leurs mappings JSON.
Il reconstruit également les budgets, références d'artefacts et bindings
d'exécution imbriqués. Chaque objet repasse par son constructeur de contrat :
les schémas, références, limites et invariants métier sont donc revérifiés à
la frontière au lieu de faire confiance au dictionnaire reçu.

Le test
`tests/context/test_specialist_laboratory_request_codec_0289.py` couvre les
trois allers-retours mapping → contrat et le rejet de mappings malformés.

Cette tranche est volontairement un codec de transport, pas un résolveur :
elle ne transforme pas une référence SQL en contenu, ne décide pas qu'une
visite est autorisée et n'exécute aucune tâche. Le texte d'étude doit être
transporté dans un DataHandle/memfd distinct du mapping de contrôle, puis
réinjecté avant la reconstruction du `LoveStudyRequest`. Le handler existant
et son résolveur ne sont pas encore remplacés ; la prochaine tranche doit
fournir le demandeur SQL cellulaire autorisé et le composant spécialiste
autonome avant de migrer le dispatch.

### Extraction du moteur spécialiste sans résolveur

Le moteur Love dispose maintenant d'une entrée typée sans résolveur :
`execute_native_love_laboratory_inputs(request, study, task)`. Elle valide
la visite, les références croisées, les capacités et le résultat, puis appelle
le même algorithme métier lexical existant. Le provider historique délègue
désormais à cette fonction après résolution de ses entrées.

Cette séparation permet au futur composant spécialiste de consommer les
contrats déjà réhydratés par le chemin PostgreSQL cellulaire, sans construire
un `InMemoryLoveLaboratoryInputResolver` en production et sans injecter un
provider/exécuteur. La fonction ne résout aucune référence SQL, n'admet aucune
tâche et ne remplace pas l'autorité Scheduler. Le dispatch historique R10
reste inchangé jusqu'à validation du chemin autonome.

Le test
`tests/context/test_native_love_laboratory_first_specialist_0287_r7_r10.py`
couvre l'appel sans résolveur et le rejet d'une tâche ne correspondant pas à
la visite. Il s'ajoute aux tests existants du provider, sans prétendre que le
composant autonome est déjà raccordé.

### Statut de l'audit

- `code_rule_review: done`
- `code_rule_update_required: false`
- `code_rule_reason: le contrat Component, le ComponentProxy, le transport CELL_MESSAGE/memfd et les règles d'absence d'appel direct couvrent déjà le besoin ; la migration doit les réutiliser.`
- `live_path_status: transition`
- `live_path_uses_real_backend: false`
- `specialist_component_runtime: not_yet_migrated`
- `native_love_direct_provider_invocation: transition_to_remove`
- `memfd_transport_reuse: confirmed`
- `new_external_dependency: none`



### Deuxième composant spécialiste autonome — continuation relationnelle

Le composant `LoveRelationalDynamicsSpecialistComponent` est enregistré dans
la composition canonique de Scheduler B à côté du premier spécialiste. Il
réutilise le moteur collaboratif r11 ; aucun second provider/registry/Scheduler
ou stockage parallèle n'est créé.

Le Scheduler transmet la visite et la tâche de continuation préparées par
`prepare_second_specialist_collaboration()`, l'étude sans texte inline,
et un bloc memfd JSON métier contenant le texte et le résultat de la première
visite. En production, la réhydratation de ce résultat depuis l'autorité durable
et l'admission de la continuation doivent précéder le dispatch ; le test de
parcours actuel relaie le résultat en mémoire et ne prouve pas ce readback.
Le composant vérifie le digest du bloc,
reconstruit `LaboratoryVisitResult`, vérifie le parentage de visite et
recalcule l'analyse et l'artefact source déterministe. Le resolver en mémoire
est strictement local à l'appel ; il n'est pas une autorité durable et n'est
pas transmis entre composants.

Le provider exécute uniquement le spécialiste relationnel adressé, puis le
composant renvoie un résultat memfd. Il ne prépare ni n'admet la continuation,
n'écrit pas SQL/Qdrant et ne lance pas la synthèse globale. La création de la
tâche Scheduler, sa réservation/admission atomique et la persistance SQL du
résultat restent du ressort des mécanismes canoniques qui doivent encore être
raccordés au cycle vivant.

Le test
`tests/context/test_love_relational_dynamics_specialist_component_0290.py`
exerce les deux composants enregistrés par Scheduler B via les requêtes
cellulaires, avec résultat de première visite relayé en mémoire et continuation
préparée entre les deux frontières. Cette preuve de transport et de traitement
ne prouve pas encore l'admission SQL/CAS ni le readback PostgreSQL de production.

### Premier composant spécialiste autonome — frontière de traitement livrée

Le composant `LoveConceptAffectSpecialistComponent` est maintenant défini dans
`src/context/love_concept_affect_specialist_component_0289.py`. Il reprend
le contrat `Component` et la membrane `ComponentProxy` existante ; il ne
crée ni proxy, ni Scheduler, ni bus, ni résolveur, ni connexion SQL.

La commande CELL_MESSAGE transporte les mappings typés de visite, étude et
tâche, ainsi que l'identifiant du bloc texte. Le texte d'étude est un unique
DataHandle métier séparé, avec schéma, taille et digest contrôlés par le
mécanisme memfd existant. Le composant lit le bloc avec
`ComponentDataBlockAccess.read()`, reconstruit les contrats par le codec
0289, exécute `execute_native_love_laboratory_inputs()`, crée le résultat
avec `ComponentDataBlockAccess.create()` et répond par
`CellMessageResponse`. Les blocs d'entrée reçus sont libérés dans le
`finally` ; le bloc résultat reste détenu par le proxy selon son cycle de
vie habituel.

Le composant ne résout aucune référence SQL et ne donne aucun droit
d'exécution. Il suppose que l'appelant a déjà obtenu les données depuis les
autorités appropriées et que le Scheduler a admis la visite. Son compteur
et son contexte déclarent explicitement le backend lexical local et
`openvino_used=false`. La frontière composant est maintenant composée dans Scheduler B pour les
deux spécialistes. Le handler/provider historique R10/R11 reste utilisable
dans les chemins de laboratoire qui ne sont pas encore migrés ; la preuve
cellulaire ne prétend pas remplacer les écritures et readbacks SQL.

Le test
`tests/context/test_love_concept_affect_specialist_component_0289.py`
vérifie l'exécution du composant sur des contrats réhydratés, la séparation du
texte et du mapping, le DataHandle de sortie et la libération de l'entrée.
C'est un test de frontière métier avec accès memfd simulé, pas un test de
transport proxy ni un test Scheduler. Le transport réel reste couvert par les
tests existants de `ComponentProxy`, `ComponentCellAccess` et
`MemfdFdTransport` ; il n'est pas nécessaire de construire un Scheduler
de test supplémentaire.

### Reste à raccorder avant migration du chemin vivant

- Un demandeur/composant autorisé doit lire et réhydrater visite, étude,
  tâche et texte depuis PostgreSQL par la cellule d'autorité, puis adresser
  ce spécialiste par `ComponentCellAccess.request_cell()`.
- Le composant doit être ajouté à la composition existante de Scheduler B
  et exposé à son proxy habituel ; aucun second Scheduler ne sera créé.
- Le handler de visite doit déléguer au composant par le chemin cellulaire,
  en conservant admission, corrélation, idempotence, annulation et retour
  du résultat. Le provider en mémoire restera uniquement jusqu'à validation
  de cette migration.
- La réponse doit être rehydratée et persistée par l'autorité SQL selon les
  contrats existants ; le composant spécialiste ne devient pas propriétaire
  de la persistance.

Statut : `specialist_component_boundary=implemented_and_composed`,
`specialist_component_transport=scheduler_cell_message_memfd_test_added`,
`native_love_direct_provider_invocation=legacy_path_still_present`.
Le raccord d'admission durable, le readback des contrats métier depuis SQL
et la persistance du résultat restent non validés.


**Intégrité memfd du spécialiste :** avant tout décodage ou traitement, le composant vérifie la taille annoncée et recalcule le SHA-256 du contenu lu pour le comparer au digest du DataHandle. Un écart provoque le rejet et la libération du bloc d'entrée.


Le digest des DataHandle memfd suit le format canonique `sha256:<64 caractères hexadécimaux>` produit par `MemfdDataBlock`. Les composants consommateurs doivent comparer ce format complet, et les tests de frontière doivent utiliser les DataHandle produits par ce contrat plutôt qu'un digest hexadécimal simplifié.


### Distinction entre persistance Scheduler et contrat métier

L'audit du store de continuation PostgreSQL confirme que son
`load_snapshot()` reconstruit les `SchedulerTask` du graphe, avec leurs
références, dépendances, états et tentatives. Il ne reconstruit pas un
`SpecialistTaskRequest`. Le `task_ref` est une identité de tâche Scheduler,
pas une sérialisation implicite du contrat métier envoyé au spécialiste.

De même, le writer SQL Love actuellement inspecté persiste les résultats
d'analyse des spécialistes, leurs artefacts et leur révision de contexte.
Il ne prouve pas la persistance de la demande `LoveStudyRequest` initiale.
Le composant PostgreSQL expose des lectures génériques d'objets, de révisions,
de bundles et d'artefacts, mais aucune opération spécialisée de lecture du
contrat `SpecialistTaskRequest` n'est déclarée dans son dispatch actuel.

La migration doit donc retrouver les producteurs existants des demandes
Git Exchange/Copilot et les références de contexte effectivement produites.
Elle ne doit ni assimiler `SchedulerTask` à `SpecialistTaskRequest`, ni
inventer une nouvelle table ou une opération SQL avant d'avoir établi que
l'entrée métier n'est pas déjà portée par les objets/artefacts du contexte.
Si un manque de persistance est confirmé, il sera raccordé au modèle de
contexte PostgreSQL existant, avec provenance, révision et droits explicites.

Le demandeur autorisé effectuera ensuite la réhydratation via
`PostgreSqlCellClient` sur `ComponentCellAccess`. Il transmettra les
contrats de contrôle dans CELL_MESSAGE et les contenus volumineux dans les
DataHandle/memfd existants. L'allowlist d'opérations PostgreSQL ne remplace
pas le contrôle d'autorisation du runtime cellulaire.


### Traçage des producteurs et état réel de la persistance

Le chemin de production Love inspecté construit encore ses contrats métier en
mémoire :

1. `GitExchangeServerPlanProjectCellularIntake` persiste un
   `ResearchProjectSnapshot` contenant la filiation Issue, les références
   et digests des artefacts Git, la proposition Copilot et l'approbation.
   Ce snapshot n'est pas le contrat d'étude destiné au spécialiste.
2. `build_correlated_research_work_package()` assemble la demande GitHub
   autoritative et les pièces dans un work package typé, sans IO ni
   persistance.
3. `build_github_research_love_first_visit_surface()` crée
   `LoveStudyRequest`, `SpecialistTaskRequest` et
   `LaboratoryVisitRequest`. Le texte d'étude est repris du corps de la
   requête autoritative dans le work package.
4. `_register_or_reuse_handler()` place l'étude et la tâche dans le
   `GitHubResearchLoveRuntimeResolver` en mémoire ; le provider les résout
   ensuite directement. Cette injection mémoire est le chemin de transition
   à retirer après raccord cellulaire durable.
5. `project_specialist_plans_to_scheduler_graph()` transforme les tâches
   métier en `SchedulerTask`. Le mapping de projection garde la
   correspondance des références, et le Scheduler reçoit des références de
   contexte/preuves, mais pas le mapping complet du
   `SpecialistTaskRequest`.
6. Le store de continuation persiste/reconstruit les tâches et états
   Scheduler. Le store de commandes GitHub persiste la référence du work
   package et ses références contextuelles, pas son corps ni le contrat
   `LoveStudyRequest`.

Le binding canonique d'une tâche ready peut réhydrater le manifest
scientifique hiérarchique depuis PostgreSQL et demander le contexte du
laboratoire par CELL_MESSAGE. Il ne reconstitue pas les contrats Love
`LoveStudyRequest` et `SpecialistTaskRequest` : le contexte hiérarchique,
le contrat métier spécialiste et l'état Scheduler ne doivent pas être
confondus.

**Résultat de l'audit :** aucune écriture durable complète des contrats
d'entrée Love n'a été trouvée dans les producteurs/stores inspectés. Leur
présence dans le résolveur mémoire n'est pas une preuve de persistance.

### Raccord durable à réaliser

Réutiliser le modèle de contexte PostgreSQL déjà en place :
`ContextAuthorityObject` pour les work packages/contrats immuables,
`ContextRevision` pour leur filiation et leurs versions, et les artefacts
CAS/DataHandle pour le corps volumineux. Les écritures doivent être
idempotentes, liées à la provenance GitHub et au digest de la source, avec
readback SQL avant toute admission/dispatch. Les références exactes doivent
être propagées dans le graphe Scheduler et dans ses context_refs/evidence_refs.

Le composant demandeur autorisé relira ensuite les objets/révisions et
récupérera le texte d'étude sous forme de DataHandle via les opérations
PostgreSQL cellulaires existantes. Il validera schéma, digest, provenance,
version et droits avant d'envoyer le contrat léger par CELL_MESSAGE et le
texte par memfd au composant spécialiste. Le spécialiste n'obtient jamais
de connexion SQL ni de résolveur mémoire.

Aucune nouvelle table, opération SQL spécialisée, file, registry ou couche
de stockage n'est justifiée à ce stade. Si l'écriture du contrat d'entrée
est absente, elle doit s'appuyer sur les objets/révisions/artefacts génériques
existants. Le graphe Scheduler reste l'autorité d'exécution ; il ne devient
pas le stockage du contrat métier.


### Fabrique du fournisseur de première visite : frontière vérifiée

La composition installée ne construit pas elle-même les données de la
première visite. Le chemin exact est :

1. La fabrique explicitement configurée par
   `AUTODOC_GITHUB_RESEARCH_EXTERNALLY_MANAGED_DURABLE_COMPONENT_FACTORY`
   retourne un bundle `GitHubResearchLoveExternallyManagedDurableComponents`.
2. Ce bundle contient le `first_visit_input_provider`.
3. La composition OpenRC transmet ce fournisseur au bootstrap des handlers
   du Scheduler B.
4. `GitHubResearchLovePrepareFirstVisitHandler` appelle
   `load(command, execution_context)`, valide le work package retourné,
   puis construit la surface de visite.

Le protocole du fournisseur ne décrit que la méthode `load()` et le type
`GitHubResearchLoveFirstVisitInput`. Il ne porte aucun contrat attestant
que les entrées sont relues depuis PostgreSQL ou que les références, digests,
droits et versions ont été vérifiés. Les tests de composition actuellement
présents injectent des fournisseurs factices ; ils ne constituent pas une
preuve de la fabrique déployée.

La référence `module:function` de la fabrique est fournie par la
configuration d'installation. Son implémentation effective n'a pas été
retrouvée dans les sources du dépôt examinées. Il faut donc retrouver cette
configuration et son module sur l'installation avant de modifier le chemin
vivant. Ne pas remplacer cette inconnue par un résolveur mémoire ou un
provider de démonstration.

La cible reste un unique fournisseur injecté dans le bundle existant. Il
réutilise les ports et connexions déjà possédés par la fondation pour la
persistance/relecture générique, puis le composant demandeur utilise
`PostgreSqlCellClient` via `ComponentCellAccess` pour la lecture cellulaire.
Il vérifie le contenu et l'autorisation avant de transmettre les contrats
légers au spécialiste par CELL_MESSAGE et le corps par DataHandle/memfd.
Aucun client SQL, connexion, résolveur ou appel de méthode métier n'est
transmis entre spécialistes et laboratoires.

Tant que le module de fabrique installé n'est pas identifié et audité, le
statut reste `provider_implementation_unverified` et
`live_specialist_dispatch=not_migrated`. Les tests des interfaces seules ne
permettent pas de relever ce statut.

## Gare — laboratoire de développement et catalogue logiciel

La Gare est un laboratoire à part entière, au même titre que les autres
laboratoires configurés. Son profil et son catalogue de logiciels sont
déclarés dans `config/components.ini`, sous `[laboratories][gare]`.
Elle utilise le modèle génératif commun des laboratoires et sa spécialisation
versionnée `model:missipy.laboratory.gare`. Elle constitue le laboratoire de
développement du SDF et du reste du projet ; elle n'est pas une composition de
composants spécialistes.

Le SDF n'est pas membre de Gare et son descripteur ne déclare pas de
`SpecialistLaboratoryBinding` permanent vers `laboratory:gare`. Le modèle,
les propriétés et les variables du spécialiste sont indépendants du modèle et
des propriétés du laboratoire. Le SDF peut communiquer avec Gare et les autres
laboratoires au moyen des contrats de visite et de messagerie existants. Les
références de laboratoire sont alors limitées à l'échange concerné (visite,
conversation, provenance ou route de retour), et ne deviennent pas des
propriétés permanentes du spécialiste.

Le démarrage du Scheduler ne conditionne donc pas l'enregistrement du SDF à
la présence, à l'activation ou aux capacités déclarées de Gare. La disponibilité
d'un laboratoire et l'autorisation d'une visite sont vérifiées dans le contexte
de la demande effective ; une sonde logicielle INI ne prouve pas qu'un provider
d'exécution ou une visite soit disponible.

Le composant racine SDF, les exécutants Love, le composant E5 dédié au SDF,
Git Exchange, Poubelle et les autres services restent des composants MissiPy
indépendants. Chacun conserve sa propre identité, son `ComponentProxy` et son
cycle de vie sous Scheduler B. Gare ne les instancie pas et ne possède pas
leurs proxies. La dataclass historique `SpecialistGare` reste un assemblage
de fabrique ; elle ne représente pas le laboratoire Gare lui-même.

Le SDF conserve sa responsabilité scientifique : il sollicite les laboratoires
adaptés à chaque recherche selon leurs contrats, capacités et disponibilités.
Cette utilisation ne lui donne pas autorité sur leur construction runtime,
l'admission ou l'exécution. Aucun provider n'est lancé avant admission par
Scheduler B.

La capacité E5 reste portée par un composant standard dédié au spécialiste
consommateur. Ses profils métier restent des contrats et non des composants
indépendants. Les modèles génératifs conservent leurs composants d'accès LLM
globaux. Qdrant demeure le composant de service global partagé, raccordé par
une frontière cellulaire et une autorisation PostgreSQL relue.


## Association du spécialiste à son composant E5 dédié

Le modèle génératif du composant SDF reste déclaré dans `src/context/sdf_component_models.py` sous `model:missipy.specialist.sdf@1`. Le composant E5 dédié utilise le modèle logiciel standard `model:missipy.executor.specialist-e5@1`, indépendant du modèle SDF et sans parent SDF.

La référence stable du composant E5 du SDF est déclarée dans `config/components.ini`, sous `[specialists][sdf].e5_component_ref`. La fabrique reconstruit l'instance `SpecialistE5EmbeddingComponent` avec cette référence à chaque démarrage. L'identité logique reste ainsi stable tandis que l'objet Python et son unique `ComponentProxy` sont recréés.

Chaque spécialiste utilisant E5 reçoit sa propre instance E5, sa propre référence `component_ref`, son propre état et son propre proxy. Les instances utilisent toutes la même classe concrète et le même `ComponentModelSpec` standard E5, mais ne partagent pas leur runtime ou leur cycle de vie. Le lien spécialiste–E5 est une association fonctionnelle/configuration, pas une filiation générative, une relation parent/enfant dans `ComponentHierarchy` ou une possession du cycle de vie. Les échanges continuent d'utiliser les contrats cellulaires existants, CELL_MESSAGE et DataHandle/memfd.

## Audit des propriétés communes de Specialist — décision

### Périmètre et critères

La question auditée est précise : les composants qui portent une mission de
spécialiste partagent-ils des propriétés de modèle et des contrats structurels
dont le sens, le type, la portée, la validation et la règle d'héritage sont
identiques, au point de justifier une métaclasse dérivée de `ComponentMeta` ?

La comparaison distingue les modèles `Component`, les capacités métier et
les providers historiques. Une responsabilité scientifique commune n'est pas
à elle seule une propriété de classe. Un mécanisme universel du runtime n'est
pas à lui seul un contrat propre aux spécialistes.

### Matrice des éléments observés

| Élément candidat | SDF | Love concept/affect | Love dynamique relationnelle | E5 dédié | Conclusion |
|---|---|---|---|---|---|
| Classe runtime | `SDFResearchSpecialistComponent(Component)` | `LoveConceptAffectSpecialistComponent(Component)` | `LoveRelationalDynamicsSpecialistComponent(Component)` | `SpecialistE5EmbeddingComponent(Component)` | Trois composants spécialistes runtime existent ; E5 est un exécuteur standard |
| Modèle génératif déclaré | `SDF_COMPONENT_MODEL` via `__component_model_spec__` | Aucun `__component_model_spec__` dans la classe | Aucun `__component_model_spec__` dans la classe | `SPECIALIST_E5_COMPONENT_MODEL` | Un seul des trois spécialistes runtime possède aujourd'hui un `ComponentModelSpec` propre |
| Finalité/capacités | Intake, analyse scientifique initiale, mémoire et orchestration d'exécutants | Extraction de preuves, concepts, affects, synthèse locale | Dynamique relationnelle et validation de l'analyse source | Embedding multilingue | Sémantiques différentes ; E5 ne doit pas être rangé dans Specialist |
| Entrées et sorties | Intake/invocation Poubelle, orientation Copilot, résultats d'analyse et preuves | Visite/étude/tâche ; texte source en DataHandle ; résultat de visite | Visite/étude/tâche et résultat précédent dans un bloc JSON DataHandle ; résultat de continuation | Requête d'embedding et vecteur | Enveloppes et schémas spécifiques ; pas de contrat I/O Specialist commun démontré |
| Admission | Analyse initiale après intake accepté et readbacks ; pas d'approbation humaine supplémentaire ; Scheduler B garde l'admission des tâches suivantes | Refuse les visites sans source Scheduler et références de réservation/tâche admises | Même exigence d'admission Scheduler pour la continuation | Exécution d'un service d'embedding sous les règles du runtime | Les étapes métier ne partagent pas un même contrat d'admission Specialist |
| Frontière d'accès | `bind_cell_access(ComponentCellAccess)`, avec clients cellulaires et accès DataHandle | `bind_data_blocks_access(ComponentDataBlockAccess)` | `bind_data_blocks_access(ComponentDataBlockAccess)` | Accès cellulaire dédié aux demandes d'embedding | Les deux composants Love partagent une façade DataBlock ; le SDF expose un accès cellulaire plus large |
| Cycle de vie | `initialize()`, `tick()`, `context()`, messages cellulaires | Même famille de hooks `Component` | Même famille de hooks `Component` | Cycle de vie Component | Contrat universel de `Component`, pas une propriété distinctive de Specialist |
| Lien au laboratoire | Le SDF est le spécialiste de Gare, son laboratoire | Les deux visites sont rattachées à `LOVE_STUDIES_LABORATORY_REF` | Idem, avec parentage de visite | E5 est associé au spécialiste consommateur, pas à un laboratoire comme spécialiste | Relations métier/configuration différentes ; ne pas les rendre héritables |
| État et persistance | État d'analyse et reçus durables par clients cellulaires SQL ; mémoire selon services configurés | Compteurs runtime ; le composant n'écrit pas lui-même la persistance durable | Compteurs runtime ; le composant n'écrit pas lui-même la persistance durable | État d'exécution technique et profil E5 | La persistance n'est pas un invariant commun ; l'autorité reste dans les composants/services responsables |

### Décision

**La métaclasse spécialisée `SpecialistMeta` n'est pas justifiée par les
éléments présents dans le dépôt à cette date.** La matrice ne révèle pas de
propriété spécialisée dont la définition, le type, la portée, la validation
et la résolution d'héritage seraient à la fois communes au SDF et aux autres
spécialistes observés. Les invariants établis — identité de modèle, capacités,
contrats I/O, communication, cycle de vie et provenance — sont déjà portés
par `ComponentModelSpec`, ses contrats et les mécanismes universels du
runtime.

En conséquence :

- `SDF_COMPONENT_MODEL` conserve `COMPONENT_META_ROOT_SPEC` ;
- le modèle E5 dédié reste lui aussi rattaché à la métaclasse racine et demeure
  un modèle d'exécuteur indépendant ;
- aucun `SpecialistMeta`, modèle parent Specialist artificiel ou classe de
  base runtime spécialiste n'est ajouté ;
- les contrats métier SDF et Love restent spécifiques tant qu'une sémantique
  commune n'est pas démontrée ;
- le rôle du SDF comme spécialiste de Gare reste une relation métier de
  composition, pas une dérivation de métaclasse ni une hiérarchie runtime.

Cette décision ne ferme pas la possibilité d'une métaclasse spécialisée
ultérieure. Elle fixe les preuves nécessaires avant de la créer : au moins
deux modèles spécialistes Component réellement comparables, une matrice de
propriétés communes avec types et portées identiques, des contrats I/O ou
d'invocation communs, des règles d'héritage explicites et des tests positifs
et négatifs démontrant que la métaclasse refuse les divergences. Une facette
déclarative suffit si le besoin est transversal et ne définit pas une famille
de modèles.

### Sources de l'audit

- `src/contracts/component_meta.py` : amorçage et validation des métaclasses ;
  `ComponentMeta` vérifie le modèle déclaré et son lien parent.
- `src/contracts/component_model.py` : champs universels de
  `ComponentModelSpec`, propriétés typées, contrats I/O et règles de
  résolution d'héritage.
- `src/context/sdf_component_models.py` : modèles SDF et E5 tous deux
  rattachés à `COMPONENT_META_ROOT_SPEC`, avec capacités et finalités distinctes.
- `src/context/sdf_research_specialist_component_0301.py` : composant runtime
  SDF et contrats cellulaires propres à son intake/analyse.
- `src/context/native_love_laboratory_first_specialist_0287.py` et
  `src/context/native_love_laboratory_second_specialist_0287.py` : providers
  métier spécialistes et contrats de visite/collaboration ; ils ne démontrent
  pas une famille uniforme de classes Component spécialistes.
- `src/context/configured_laboratory_component_0289.py` : référence du
  composant Laboratoire et de son cycle de vie.
- `doc/history/code-rules/code_rule.md`, sections 0 à 3 : distinction des
  niveaux génératifs, rôle borné des métaclasses et exigence de preuve d'une
  sémantique commune.

Cet audit est documentaire et porte sur les implémentations actuellement
présentes ; il ne prétend pas que les providers Love historiques sont déjà
migrés en composants runtime spécialistes.

### Actualisation runtime et générative — audit au 31 décembre 2026

L'inventaire des classes et des tests de la branche montre que les spécialistes
Love ne sont plus seulement des providers exécutés dans un handler de visite.
Deux composants spécialistes dédiés existent désormais :

- `LoveConceptAffectSpecialistComponent`, défini dans
  `src/context/love_concept_affect_specialist_component_0289.py` ;
- `LoveRelationalDynamicsSpecialistComponent`, défini dans
  `src/context/love_relational_dynamics_specialist_component_0290.py`.

Les deux héritent de `contracts.component.Component`. Le test
`tests/context/test_love_relational_dynamics_specialist_component_0290.py`
récupère les deux instances dans le Registry construit par
`build_autonomous_scheduler()`, attend leur état RUNNING et les sollicite
par `scheduler.request_cell()`. Il couvre donc un chemin cellulaire des deux
composants sous Scheduler B, et pas seulement un appel direct de méthode.

Leur structure commune effectivement observée est limitée : hooks
`initialize()`, `tick()`, `context()`, traitement `on_cell_message()`,
liaison de `ComponentDataBlockAccess`, compteurs d'exécution, validation de
l'admission Scheduler et échange de résultats via DataHandle. Cette structure
reste toutefois soit le contrat universel de `Component`, soit le patron
technique de ces deux composants Love. Elle n'est pas encore partagée avec le
SDF au même niveau : le SDF reçoit `ComponentCellAccess`, réalise l'intake
initial après les readbacks Poubelle et déclenche son analyse pré-admission ;
les deux composants Love exigent une visite explicitement admise par Scheduler
avant leur traitement. Leurs données d'entrée et leurs contrats de résultat
sont également différents.

Surtout, la représentation runtime ne doit pas être confondue avec la
déclaration générative :

- `SDFResearchSpecialistComponent` déclare
  `__component_model_spec__ = SDF_COMPONENT_MODEL`.
- Les classes Love concept/affect et Love dynamique relationnelle n'ont pas
  encore de `__component_model_spec__`. Leur absence reste permise par
  `ComponentMeta` pendant la migration progressive ; elle signifie que leurs
  modèles versionnés ne sont pas encore formalisés, pas que les composants
  runtime n'existent pas.
- `SpecialistE5EmbeddingComponent` déclare un modèle, mais ce modèle est celui
  d'un exécuteur d'embedding standard. Son lien à un spécialiste ne le transforme
  pas en spécialiste et il ne sert pas de preuve supplémentaire pour la famille
  Specialist.

### Décision actualisée

La présence de trois composants runtime spécialistes confirme qu'il existe
plusieurs implémentations concrètes de ce rôle. Elle ne suffit toujours pas à
justifier `SpecialistMeta` : un seul de ces trois composants possède aujourd'hui
un modèle génératif explicite, et les similitudes runtime des trois se ramènent
principalement au contrat racine `Component`. Les deux composants Love partagent
un protocole d'admission et une façade DataBlock plus proches entre eux, mais
le SDF suit une frontière et une étape métier distinctes. Les missions, entrées,
sorties, liens au laboratoire et responsabilités de persistance ne constituent
pas un contrat structurel uniforme à hériter.

La décision reste donc :

1. Conserver `COMPONENT_META_ROOT_SPEC` pour le SDF et les composants Love.
2. Ne créer ni `SpecialistMeta`, ni parent de modèle Specialist artificiel, ni
   classe de base runtime commune pour simplement factoriser les hooks déjà
   fournis par `Component`.
3. Formaliser séparément les `ComponentModelSpec` des deux composants Love,
   avec leurs capacités, profils de communication/cycle de vie, contrats I/O
   réellement prouvés et provenance. Cette étape doit conserver la
   `ComponentMeta` racine et ne doit pas préjuger d'une spécialisation.
4. Réexaminer une métacomposante Specialist uniquement après cette
   modélisation, si elle fait apparaître des propriétés spécialisées dont le
   sens, le type, la portée, la validation et la règle d'héritage sont identiques
   dans au moins deux modèles et distinctes du contrat universel Component.

Cette actualisation remplace les constats de transition antérieurs qui
indiquaient que les spécialistes Love n'étaient pas encore hébergés comme
composants. Elle ne déclare pas terminés les readbacks SQL/CAS de production,
ni la persistance durable des résultats Love, ni un backend OpenVINO pour ces
deux composants : leurs propres contextes/tests signalent le backend lexical
local et l'absence d'écriture durable effectuée par ces composants.


## Consultation scientifique pré-admission distincte d'une visite

Une consultation pré-admission peut effectuer une analyse consultative
explicitement bornée sans lancer de tâche de laboratoire. Le premier provider
raccordé est celui des mathématiques : la configuration déclare
`sympy-symbolic-v1`, qui simplifie uniquement les expressions transmises
avec le préfixe `sympy.simplify:` et la grammaire arithmétique sûre définie
par la règle SDF 0297, point 121. Le résultat et son digest sont conservés dans
le résultat d'opération SDF déjà persisté. Il reste `partial` et
`execution_eligibility=not_proven`. Ce provider consultatif n'active pas le
backend d'exécution du laboratoire et ne remplace jamais une visite admise
par Scheduler B.
