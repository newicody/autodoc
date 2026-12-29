# Mémoire sémantique spécialisée — E5, PostgreSQL et Qdrant

## Décision d'architecture

Chaque spécialiste qui utilise l'embedding possède son propre composant E5 standard, avec identité, configuration, autorisations, cycle de vie et mémoire dédiés. Ce composant porte les profils E5 nécessaires au spécialiste ; un profil E5 reste une capacité/contrat de données liée à un rôle de mémoire ou de recherche, pas un composant autonome. Aucun composant E5 global n'est mutualisé entre spécialistes. Les poids physiques peuvent être réutilisés sur disque seulement si leur identité et leur compatibilité sont strictement vérifiées, sans partager les instances ni les mémoires.

Un profil E5 est une capacité d'encodage sémantique dédiée à une fonction de mémoire ou de recherche. Il ne constitue ni une mémoire durable, ni un moteur de raisonnement, ni une autorité scientifique.

Cette décision remplace la cible historique d'un composant E5 sémantique unique partagé par tous les laboratoires et spécialistes. Elle ne modifie pas les autorités ni le réseau d'exécution :

- **Scheduler B** reste l'unique autorité d'admission, de réservation, de sélection de handler, de lancement, de continuation et d'annulation.
- **EventBus**, appartenant au Scheduler, reste le transport cellulaire canonique. Aucun bus ni orchestrateur supplémentaire n'est créé.
- **memfd et DataHandle** transportent les enveloppes CELL_MESSAGE et les blocs volumineux selon les contrats existants.
- **PostgreSQL** conserve les objets, contenus, identités, révisions, relations, preuves, validations, qualifications, expériences et provenance.
- **Qdrant** conserve uniquement une projection vectorielle reconstructible et fournit le rappel de candidats.
- **OpenVINO Runtime** exécute les modèles E5 compatibles. Le pipeline d'embedding applique tokenisation, préfixes, pooling et normalisation.
- **Les LLM** analysent, classent, synthétisent et proposent. Ils ne valident pas seuls les preuves et ne confèrent aucune autorisation d'exécution.

## 1. Les profils E5 d'un spécialiste

Les profils suivants sont des rôles sémantiques proposés pour organiser la mémoire. Ils ne sont pas six composants autonomes supplémentaires : ils sont des profils/capacités rattachés au composant E5 dédié au spécialiste, et à l'identité/cycle de vie de ce spécialiste.

| Profil | Contenu indexé | Usage principal |
|---|---|---|
| concepts | concepts, vocabulaire métier, définitions, taxonomies, relations nommées | retrouver les notions et leurs formulations |
| methods | méthodes, protocoles, procédures, outils, stratégies et conditions d'application | retrouver une méthode adaptée à une situation |
| evidence | observations, sources, résultats, preuves, contradictions et limites | retrouver les éléments probants et leurs sources |
| experiences | travaux terminés, réussites, échecs, résultats partiels et leçons | réutiliser l'expérience avec sa provenance |
| problems | questions, hypothèses, contraintes, objectifs et cas non résolus | rapprocher un problème de cas antérieurs |
| evaluation | critères, évaluations, incertitudes, risques, limites et justifications | retrouver les évaluations comparables sans réduire leur multidimensionnalité |

Un spécialiste peut posséder plusieurs profils et plusieurs instances E5 pour un même rôle si une séparation de modèle, de version, de domaine ou de cycle de vie le justifie. Le nombre de profils n'est pas une obligation de charger tous les modèles simultanément : chargement, déchargement, quotas et concurrence restent pilotés par la composition du runtime et les capacités disponibles.

La mémoire de travail d'une tâche peut rester temporaire et bornée. Elle ne devient pas un septième magasin durable : les éléments à conserver sont persistés par PostgreSQL selon les contrats métier, puis projetés vers Qdrant.

### Espaces mémoire personnels et communs

Le contrat `SpecialistMemorySpace` (`missipy.specialist.memory_space.v1`)
décrit une **frontière logique de propriété et de portée**. Il ne représente
ni un modèle E5, ni un runtime OpenVINO, ni une collection Qdrant, ni un
stockage PostgreSQL, ni un composant autonome.

Trois portées sont distinguées :

- **`personal`** : espace personnel appartenant à un
  `owner_specialist_ref`. Les profils qui y sont attachés doivent appartenir
  à ce spécialiste. Un `owner_scientist_ref` peut être associé uniquement
  lorsqu'un binding explicite et vérifié relie l'identité scientifique à
  l'identité spécialiste ; aucune équivalence de suffixe n'est admise.
- **`project`** : mémoire commune d'un projet, identifiée par
  `project_ref` (pour un échange GitHub entrant, conserver le
  `work_package_ref` vérifié comme identité du projet de travail). Les
  spécialistes membres et les références de politique d'accès sont explicites.
- **`shared`** : mémoire commune hors d'un projet unique. Elle déclare ses
  spécialistes membres et les références de politique qui encadrent son accès.

Le contrat expose ces références via `profile_refs`,
`member_specialist_refs` et `access_policy_refs`. Elles définissent les
profils attachés, les membres déclarés et les politiques à résoudre ; elles
ne constituent pas à elles seules une autorisation effective.

Un espace mémoire référence un ou plusieurs `SpecialistE5Profile`. Chaque
profil garde son propre `E5EmbeddingSpace` complet. Par conséquent, **un
espace mémoire logique peut être projeté dans plusieurs collections Qdrant** :
la collection physique est sélectionnée par l'identité vectorielle exacte du
profil, pas par le propriétaire de la mémoire. Deux profils incompatibles ne
partagent jamais une collection simplement parce que leur dimension est égale,
et leurs scores bruts ne sont pas fusionnés comme s'ils étaient calibrés.

Chaque point Qdrant conserve au minimum `memory_space_ref`,
`memory_scope`, `profile_ref`, `specialist_ref`, `memory_type` et
`embedding_space_ref`, avec `project_ref` lorsque pertinent. Ces champs
décrivent la provenance du point. Les filtres de rappel sont calculés
différemment selon la portée :

- **Personnel** : égalité sur l'espace, la portée, le rôle mémoire,
  l'espace vectoriel compatible et le spécialiste propriétaire ; égalité
  supplémentaire sur le projet si cet espace personnel est explicitement
  rattaché à un projet ; appartenance à la liste des profils déclarés.
- **Projet** : égalité sur l'espace, la portée, le projet, le rôle mémoire
  et l'espace vectoriel ; appartenance à la liste des profils déclarés et à la
  liste des spécialistes membres.
- **Partagé** : égalité sur l'espace, la portée, le rôle mémoire et l'espace
  vectoriel ; appartenance à la liste des profils et des spécialistes membres.

Les filtres d'appartenance utilisent le mécanisme Qdrant `match.any`.
Les champs `profile_ref` et `specialist_ref` restent conservés sur chaque
point pour la provenance, même lorsqu'ils sont filtrés par appartenance plutôt
que par égalité. Ainsi, un membre peut retrouver les souvenirs déposés par
les autres membres du même espace, sans mélanger les rôles mémoire ou les
espaces vectoriels incompatibles.

**Ces filtres ne constituent pas une frontière d'autorisation** : le
`SpecialistMemoryScopeAuthorizer` vérifie le composant appelant, l'identité,
les membres et les politiques durables ; PostgreSQL réhydrate ensuite le
contenu, le statut, les relations et les preuves avant restitution.

L'espace mémoire ne devient pas propriétaire du modèle ou du runtime :

- le profil E5 désigne la capacité d'encodage autorisée ;
- OpenVINO Runtime exécute le pipeline E5 exact ;
- le composant Qdrant recherche les projections compatibles ;
- PostgreSQL reste l'autorité sur les objets mémoire et leur provenance.

### Composition cellulaire du spécialiste et échanges des blocs

Le spécialiste ne possède pas ses exécutants dans `ComponentHierarchy`. Il
s'appuie sur des composants indépendants, chacun avec son identité et son
`ComponentProxy` sous le Scheduler B canonique : son E5 dédié, les services
Qdrant et PostgreSQL partagés, ainsi que les composants LLM activés. Les
références de ces composants sont des associations fonctionnelles/configuration,
pas des placements parent/enfant. Les espaces mémoire et les profils restent
des contrats de données ; ils ne deviennent pas des composants.

Le parcours d'encodage et de rappel suit les échanges cellulaires existants :

1. Le spécialiste envoie un `CELL_MESSAGE` `embedding.query` à son composant
   E5 dédié. Le message porte l'opération, le profil, la corrélation et un
   `DataHandle` qui référence le memfd contenant le texte UTF-8.
2. Le composant E5 exécute le pipeline multilingual-e5-small via OpenVINO
   Runtime et retourne un `DataHandle` vers le bloc du vecteur, avec sa
   dimension et l'identité de l'espace vectoriel.
3. Le client cellulaire Qdrant du spécialiste adresse le composant Qdrant
   partagé avec le vecteur dans un memfd et les références légères de portée :
   `memory_space_ref`, `profile_ref`, spécialiste, rôle mémoire et filtres de
   projet/membres autorisés.
4. Qdrant retourne les références candidates et leurs scores dans le contexte
   de leur profil. Les références et lots volumineux sont transmis par
   `DataHandle`/memfd, pas recopiés dans l'enveloppe JSON.
5. L'enfant SQL transmet les références candidates au composant PostgreSQL ;
   celui-ci retourne les objets réhydratés et leurs preuves par le chemin
   cellulaire. La politique et la cohérence des relations sont vérifiées avant
   que le contexte soit présenté au LLM.
6. L'enfant LLM transmet le prompt et le contexte vérifié à l'InferenceCell ;
   le modèle génératif est distinct d'E5 et retourne son résultat par un bloc
   corrélé.

`EventBus/CELL_MESSAGE` porte contrôle, routage, corrélation et références
`DataHandle`. memfd transporte les corps texte, vecteurs, lots de candidats,
documents ou résultats. Les règles existantes de duplication, propriété,
ACK, fermeture et annulation restent applicables. Un appel entre deux
composants ne devient jamais un appel Python direct au motif qu'ils sont
enfants du même spécialiste.

## 2. Spécialistes connus et missions

### Spécialistes Love déjà déclarés

- specialist:love-concept-and-affect-analyst : extraction d'évidences textuelles, analyse de concepts et cartographie des affects. Capacités déclarées : love.evidence_extraction, love.concept_analysis, love.affect_mapping et analysis.local_synthesis.
- specialist:love-relational-dynamics-analyst : analyse des dynamiques relationnelles, notamment réciprocité, communication, engagement, limites, asymétries, conflits, distance et confiance.

Le premier spécialiste possède un backend natif réel mais lexical, stdlib_lexical_v1, dépendant du contenu fourni. Ce backend n'utilise pas OpenVINO et ne doit pas être décrit comme un modèle E5 ou un LLM. Les profils E5 décrits ici constituent son évolution sémantique future, pas une capacité déjà raccordée.

Les deux spécialistes restent des capacités métier distinctes du laboratoire Love et de ses handlers. Le modèle générique ResearchScientist conserve l'identité portable, les aptitudes, les expériences et les connaissances ; il ne remplace pas les spécialistes métier.

### SDF — cadrage scientifique initial

specialist:sdf / research-scientist:sdf explore une proposition initiale : cadrage, hypothèses, consultations, variantes bornées, évaluation multidimensionnelle et options de Pareto. SDF est un spécialiste de recherche initial, pas un superviseur permanent des itérations.

Son moteur actuel utilise un SDFResearchGateway injecté. La présence de ce moteur pur ne prouve pas qu'un LLM ou un runtime OpenVINO GenAI est composé et actif. SDF pourra solliciter ses profils E5 pour retrouver concepts, méthodes, preuves, expériences, problèmes et évaluations pertinents ; il ne lance pas directement les modèles, laboratoires ou spécialistes.

**Actualisation du raccord au 21 décembre 2026 :** le moteur pur dispose
maintenant de checkpoints/reprise A7 et le loader d'intake A8 vérifie la
provenance PostgreSQL/CAS. Le runtime revendique encore la commande avant
d'appeler `cycle.run()` sans invoquer le SDF ; le handoff doit se placer après
le claim et avant le chargement du graphe Scheduler. Le projecteur de plans
spécialistes vers `SchedulerTaskGraph` existe, mais aucun caller SDF n'est
composé dans le runtime installé. Le garde-fou de candidat Pareto unique
refuse les sélections ambiguës. La composition réelle des composants indépendants E5/Qdrant/
PostgreSQL, le gateway cellulaire, le LLM qualifié et le provider laboratoire
restent ouverts : la mémoire personnelle n'est pas encore une capacité SDF
démontrée de bout en bout sur OpenRC.

### Familles de spécialistes envisagées

Les familles suivantes sont des orientations de conception, pas des spécialistes déclarés ou des capacités opérationnelles : mathématiques, physique, mécanique, CAO/dessin technique, simulation numérique, logiciel/algorithmes, musique/acoustique, image/vidéo/rendu et synthèse scientifique. Les laboratoires et solveurs restent des environnements d'exécution, pas des spécialistes.

## 3. Identité, indépendance et compatibilité des espaces vectoriels

L'identité contractuelle est portée par `src/contracts/specialist_e5_profile.py` :

- `E5EmbeddingSpace` (`missipy.inference.e5_embedding_space.v1`) décrit l'espace vectoriel complet et ses révisions immuables.
- `SpecialistE5Profile` (`missipy.specialist.e5_profile.v1`) relie une instance E5, un spécialiste, un rôle mémoire et un espace vectoriel.
- `SpecialistE5ProfileSet` (`missipy.specialist.e5_profile_set.v1`) regroupe les profils d'un seul spécialiste et vérifie leur propriété ainsi que l'unicité de leurs références.
- Dans les contrats actuels, `SpecialistE5Profile.specialist_ref` désigne le descripteur portable `specialist:`. Il ne doit pas être confondu avec `ResearchScientist.scientist_ref` (`research-scientist:`), qui porte aptitudes, expériences et connaissances. Lorsqu'un parcours associe les deux, le lien doit être explicite et vérifié ; les références ne sont pas interchangeables et ne sont pas des `component:`.
- `embedding_spaces_compatible` refuse le partage d'un index si la référence ou l'une des propriétés de compatibilité diffère.

L'identité d'un profil E5 est versionnée et distincte de l'identité du spécialiste. Elle décrit au minimum :

- spécialiste propriétaire et référence stable du profil ;
- rôle sémantique et périmètre métier ;
- modèle, révision des poids et tokenizer ;
- version du pipeline, pooling, dimension et normalisation ;
- politique de préfixe (query: pour les requêtes, passage: pour les passages avec multilingual-e5) ;
- backend OpenVINO, paramètres de chargement, limites de ressources et provenance.

L'isolation des spécialistes concerne les instances/profils, leurs mémoires, leurs autorisations et leurs cycles d'évolution. Elle n'implique pas que deux vecteurs soient mathématiquement incomparables lorsque deux profils utilisent exactement le même espace : modèle, poids, tokenizer, prétraitement, pooling, dimension et normalisation doivent tous être identiques pour considérer leurs vecteurs compatibles.

En conséquence, Qdrant organise les collections par **espace vectoriel compatible et versionné**, et non par simple nom de spécialiste. Les points conservent obligatoirement les références du spécialiste et du profil ; les filtres isolent les mémoires. Si un profil utilise des poids spécialisés, un tokenizer, un pooling ou une dimension différents, il appartient à un autre espace et doit utiliser une collection/projection distincte. Une égalité de dimension seule ne prouve jamais la compatibilité.

Les profils ne partagent pas leurs mémoires par défaut. Une recherche fédérée est une opération explicite : elle interroge les profils autorisés avec leur propre E5, conserve les scores dans leur contexte de modèle, réhydrate les candidats depuis SQL et fusionne les références/résultats qualifiés. Les scores bruts de modèles différents ne sont pas comparés comme s'ils étaient calibrés sur une échelle commune. Une synthèse LLM peut rapprocher les éléments après réhydratation, sans transformer cette synthèse en validation.

## 4. Responsabilités de Qdrant

Qdrant sert à :

1. retrouver des passages ou objets textuels sémantiquement proches ;
2. rappeler des concepts, méthodes, preuves, expériences, problèmes et évaluations à partir du profil E5 concerné ;
3. fournir des candidats pour la préparation d'une tâche ou d'une consultation ;
4. soutenir, sur autorisation explicite, une recherche inter-spécialistes ou une mémoire collective qualifiée ;
5. permettre la reconstruction et la réconciliation des projections depuis les références SQL.

Qdrant ne devient pas :

- une base de documents ou une copie de la hiérarchie PostgreSQL ;
- une base de graphe ou le registre des spécialistes ;
- une autorité de vérité, de preuve, de qualification ou de validation ;
- un moteur d'orchestration, une file de tâches ou un gestionnaire de mémoire ;
- un espace de mélange automatique des mémoires privées des spécialistes.

Chaque point conserve des métadonnées suffisantes pour retrouver sa source : sql_ref, scientist_ref, specialist_ref, memory_profile_ref, memory_type, project_ref, laboratory_ref, portée/visibilité, model_id, embedding_version, content_hash et provenance. Le contenu autoritatif est relu depuis PostgreSQL. Les filtres Qdrant optimisent le rappel ; ils ne constituent pas à eux seuls une frontière de sécurité. L'autorisation est vérifiée par les composants et les contrats SQL avant restitution du contenu.

Les contenus provisoires peuvent être indexés uniquement dans un périmètre explicitement qualifié, isolé et borné. Leur présence dans Qdrant ne les promeut jamais au statut de connaissance validée. Les vecteurs sont supprimables et reconstructibles ; PostgreSQL reste la référence.

## 5. Cycle d'une mémoire

1. Un spécialiste produit un résultat métier, une observation, une expérience ou une proposition avec ses références et sa provenance.
2. Le contenu et son statut sont persistés par les opérations PostgreSQL cellulaires. Les données volumineuses transitent par memfd/DataHandle.
3. Une demande de projection est corrélée sur le chemin EventBus canonique. Le Scheduler décide/admet le travail de projection selon les contrats et ressources.
4. Le profil E5 correspondant encode le texte sélectionné avec sa version exacte.
5. Le vecteur et ses métadonnées sont transmis au composant Qdrant par le réseau cellulaire ; le corps volumineux n'est pas recopié dans l'enveloppe JSON.
6. Qdrant renvoie un reçu et des références. L'état de projection et les erreurs/reprises sont conservés sous autorité PostgreSQL.
7. Lors d'une recherche, le profil E5 encode la requête ; Qdrant renvoie des candidats ; le contenu et le statut sont réhydratés depuis PostgreSQL et vérifiés avant utilisation.

La projection doit être idempotente, reprenable et réconciliable après panne. Aucune transaction distribuée PostgreSQL/Qdrant n'est supposée. La cohérence est obtenue par références, état durable de projection, reçus, rejeu et reconstruction.

## 6. Contribution des LLM à l'évolution des spécialistes et des E5

Un LLM peut assister l'évolution en proposant :

- le classement de nouvelles expériences et connaissances dans les profils ;
- des concepts, méthodes et relations candidates ;
- des résumés reliés à leurs sources ;
- des cas de test de recherche, paires positives, négatifs difficiles et exemples contrastifs ;
- des diagnostics de dérive, lacunes de couverture et ambiguïtés.

Ces propositions doivent conserver les sources, le modèle génératif, sa version, le prompt/protocole, les limites et le statut de validation. Un LLM ne valide pas seul une preuve et ne modifie pas directement les poids d'un E5 en production.

L'entraînement ou l'ajustement d'un E5 est une étape distincte : corpus autorisé et dédupliqué, paires positives/négatives, jeux d'évaluation indépendants, métriques par profil, comparaison au modèle de référence, versionnement des poids et du pipeline, validation puis déploiement réversible. L'enrichissement de la mémoire n'est pas un entraînement de modèle.

Le profil génératif LLM reste distinct du profil d'embedding E5. OpenVINO GenAI et son backend ne sont considérés actifs qu'après détection/configuration et preuve de composition réelle.

### Invariant obligatoire de raccordement cellulaire

Aucun spécialiste, profil E5, composant PostgreSQL ou composant Qdrant ne communique par appel direct de méthode à un autre composant. Tout raccord inter-composants emprunte le transport cellulaire existant :

- **EventBus / CELL_MESSAGE** transporte l'identité de la commande, le destinataire, les références typées, la corrélation, les métadonnées de contrôle et les accusés de réception.
- **memfd / DataHandle** transporte les corps de données : contenus, lots, vecteurs, résultats volumineux et artefacts. Les enveloppes EventBus ne recopient pas ces corps.
- **EventBus + memfd** associe les deux plans lorsqu'une opération a besoin d'une commande corrélée et d'un contenu hors enveloppe.
- **Transfert memfd hors EventBus** est permis uniquement via le transport de descripteurs existant et un canal autorisé/corrélé (par exemple AF_UNIX/SOCK_SEQPACKET avec SCM_RIGHTS). Il ne constitue pas un raccourci d'accès direct entre composants.

Le chemin intra-composant peut appeler ses propres fonctions et adapters. En revanche, la frontière entre deux composants doit toujours être explicite, adressée et corrélée. Les références et reçus restent légers ; les données sont lues via les DataHandle. Chaque transfert définit le propriétaire du descripteur, les règles de duplication, la durée de vie, l'ACK, la libération et le comportement en cas d'erreur ou d'annulation.

Le Scheduler B demeure l'autorité d'admission et d'exécution ; il n'est ni un bus de données alternatif ni un moyen de contourner le transport cellulaire.

**État actualisé du raccord Qdrant cellulaire :** `SpecialistMemoryQdrantComponent`
est maintenant un composant de service partagé qui encapsule un binding Qdrant
scopé existant pendant son cycle de vie. Il reçoit `recall` et `project`
par `CELL_MESSAGE`, lit le vecteur float32 depuis un `DataHandle`/memfd,
applique les filtres exacts de portée via l'exécuteur Qdrant, puis retourne
les références candidates ou le reçu de projection dans un nouveau bloc
memfd. `SpecialistMemoryQdrantCellClient` est l'adaptateur côté enfant :
il utilise le `ComponentCellAccess` injecté par le proxy, vérifie le digest
et le schéma du résultat, puis libère ses blocs d'entrée et de sortie.

Le composant exige un `SpecialistMemoryScopeAuthorizer` injecté et
refuse le démarrage sans ce vérificateur. Le client transmet dans les
métadonnées de contrôle (`CELL_MESSAGE`), jamais dans le vecteur memfd,
le contexte de propriété et le profil visé. Ces valeurs sont des déclarations
à vérifier, pas un jeton d'autorisation. Le vérificateur concret
`PostgreSqlSpecialistMemoryScopeAuthorizer` est maintenant implémenté :
le proxy Qdrant lui injecte son `ComponentCellAccess`, il relit l'espace et
ses profils via le `PostgreSqlCellClient` existant, puis vérifie que le
composant appelant est enregistré et descend d'un composant portant
l'identité `specialist_ref` propriétaire dans `ComponentHierarchy`. Tant
qu'aucun binding explicite et vérifié entre `specialist_ref` et
`owner_scientist_ref` n'existe, le vérificateur refuse ce dernier champ ;
aucune équivalence de suffixe entre `specialist:` et
`research-scientist:` n'est admise. Les
métadonnées `CELL_MESSAGE` sont comparées aux objets SQL relus ; elles ne
font pas autorité. Le `PolicyEngine` générique du kernel vérifie seulement la
destination cellulaire enregistrée et ne suffit pas à cette décision. Les
filtres Qdrant ne sont jamais une autorisation. **Seule la portée personnelle
est actuellement autorisée par le vérificateur ; les portées projet et
partagée sont refusées jusqu'à la phase 2. Le code n'est pas encore composé
avec le binding Qdrant réel et l'arbre d'enfants SDF dans le service OpenRC :
la mémoire personnelle ne doit donc pas être annoncée comme opérationnelle
de bout en bout sur l'installation.** Les contenus restent
ensuite à réhydrater et vérifier sous autorité PostgreSQL. L'exécuteur ajoute
également le filtre `sql_authority_ref` imposé par son wrapper d'autorité SQL.

La composition canonique `build_autonomous_scheduler()` accepte désormais
ce composant comme paramètre optionnel et l'enregistre dans la Registry
existante. Il n'est ni créé ni activé automatiquement : aucun changement
de configuration ni démarrage de service Qdrant n'est effectué par cette
tranche. Le binding actuel cible un `embedding_space_ref` et une collection
compatibles par instance de service ; l'aiguillage de plusieurs espaces
vectoriels incompatibles dans un même service reste à étendre sans créer un
composant par profil.

`SpecialistMemorySpace.authorization_context_for(profile)` prépare les
déclarations de portée que le client place dans les métadonnées EventBus.
La cellule Qdrant vérifie leur structure puis attend le vérificateur métier
asynchrone avant d'appeler l'exécuteur. `PostgreSqlSpecialistMemoryScopeAuthorizer`
relit la définition et les profils depuis PostgreSQL via le
`PostgreSqlCellClient` existant, compare les déclarations à ce readback et
vérifie l'ascendance réelle du composant appelant dans le
`Registry`/`ComponentHierarchy`. Les tests de transport conservent un
autoriseur simulé ; des tests séparés couvrent le vérificateur métier avec un
lecteur SQL et des proxies de Registry simulés. Ils ne prouvent pas à eux
seuls une politique installée sur le service réel.

**Ce que cette tranche ne prétend pas encore démontrer :** le
`PostgreSqlCellClient` expose maintenant `put_specialist_memory_space()` et
`get_specialist_memory_space()`. L'écriture réutilise les objets et révisions
SQL génériques, exige un appelant situé sous le spécialiste propriétaire,
refuse les associations `owner_scientist_ref` non vérifiées et relit le
bundle complet avant de retourner un reçu. Le vérificateur personnel
`PostgreSqlSpecialistMemoryScopeAuthorizer` relit ces objets SQL et vérifie
l'ascendance du composant appelant. Ces tests unitaires utilisent cependant
un double SQL ou un lecteur SQL injecté et un Registry simulé ; ils ne
prouvent pas le service PostgreSQL installé. Un test opt-in
`AUTODOC_RUN_POSTGRESQL_INTEGRATION=1` exerce maintenant la persistance sur
ce service et doit encore être exécuté.

Le binding Qdrant réel, la composition de ce vérificateur dans le composant
Qdrant installé et l'enregistrement de l'arbre d'enfants spécialistes dans
le Scheduler B restent à raccorder. L'InferenceCell E5/LLM, l'appel E5 réel
depuis l'enfant spécialiste et la composition runtime SDF ne sont pas encore
raccordés ensemble. Les tests Qdrant utilisent un exécuteur simulé ; ils
valident le transport cellulaire, pas un serveur Qdrant réel. Les bindings
0283 seuls restent des usages contrôlés locaux ; c'est le nouveau composant,
son client et le test ComponentProxy/memfd qui établissent la frontière
Qdrant cellulaire.


### Séparation des couches d'inférence

La hiérarchie à respecter est la suivante :

1. **OpenVINO Runtime** est la technologie d'exécution des modèles compatibles.
2. **OpenVINO GenAI** fournit l'API spécialisée de génération ; elle n'est pas un modèle.
3. **multilingual-e5-small** est un modèle d'embeddings exécuté par le Runtime OpenVINO au sein du pipeline E5.
4. **Le modèle génératif LLM** est un autre modèle, exécuté par OpenVINO GenAI, avec ses paramètres et sa configuration propres.
5. **Le pipeline E5** ajoute tokenizer, préfixes `query:`/`passage:`, préparation des tenseurs, pooling, normalisation et contrôles au modèle d'embeddings.
6. **`SpecialistE5Profile`** rattache une capacité d'embedding à une identité spécialiste et à un rôle de mémoire (`concepts`, `methods`, `evidence`, `experiences`, `problems` ou `evaluation`). Il ne représente ni le runtime, ni le modèle génératif, ni le stockage de mémoire.

Le profil génératif LLM est donc distinct de chaque profil E5 spécialiste. Un appel de génération ne remplace jamais l'encodage E5 ; un rappel E5 ne constitue jamais une génération. `RealOpenVINORuntime` et OpenVINO GenAI ont des interfaces d'exécution différentes et doivent conserver leurs adaptateurs respectifs, même lorsqu'ils sont hébergés par une même capacité technique.

La cible E5 est un composant standard dédié par spécialiste consommateur,
enregistré comme composant indépendant derrière son propre `ComponentProxy`.
Il n'est pas un enfant runtime du spécialiste et ne partage pas son cycle de
vie. Sa référence `component_ref` stable est déclarée sous
`[specialists][<specialist>].e5_component_ref` dans
`config/components.ini`. L'objet Python et son proxy sont reconstruits au
démarrage depuis cette identité. Toutes les instances dédiées réutilisent le
même `ComponentModelSpec` standard E5, mais chacune conserve son propre
runtime, son état et ses profils ; il ne s'agit ni d'un singleton E5 global
ni d'un composant par profil de mémoire. Les modèles génératifs restent
exposés par les `LLMAccessComponent` globaux, un par modèle activé. Qdrant
reste un composant de service global partagé. Ces responsabilités restent
distinctes et communiquent par `CELL_MESSAGE`/DataHandle/memfd.

Les profils E5 restent la propriété logique de chaque spécialiste, même si plusieurs profils utilisent exactement le même espace vectoriel et peuvent réutiliser les mêmes poids ou ressources compilées. Le partage d'une ressource d'exécution identique ne partage pas les mémoires : `specialist_ref`, `profile_ref`, `memory_type`, `project_ref`, la portée et la provenance restent explicites dans les points Qdrant et sont contrôlés après réhydratation SQL. Une collection Qdrant peut être partagée seulement lorsque l'identité complète de l'espace vectoriel est compatible ; les filtres par spécialiste/profil ne remplacent jamais les vérifications d'autorisation.

Le spécialiste fournit le contexte de travail et les références autorisées à rechercher. La capacité d'inférence n'en devient pas propriétaire. Le LLM produit des propositions, résumés ou évaluations candidates ; le spécialiste et les contrats métier vérifient leurs références, leur filiation, leurs preuves et leur statut. Aucune sortie LLM ne valide seule une connaissance, ne modifie les poids E5, ne change le contexte projet canonique ou ne déclenche une admission Scheduler.

## 7. Ordre de réalisation

La mémoire sémantique est livrée d'abord dans le service minimum, puis étendue.
Le plan directeur est
[FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md](FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md).

### Phase 1 — Un parcours LLM/E5 réel et limité

1. Implémenter dans le composant racine SDF le port interne
   `SDFResearchGateway` au moyen de clients cellulaires réels. Ce protocole
   reste une interface du moteur pur, jamais un composant ou un service.
   Raccorder le LLMAccessComponent global au moyen d'un exécuteur qualifié ;
   Copilot demeure consultatif.
2. Composer un composant E5 standard dédié au spécialiste SDF, avec ses
   profils et mémoire propres, en réutilisant le pipeline OpenVINO
   multilingual-e5-small et les adapters existants. Ne pas créer un E5 global
   ni un composant par profil.
3. Démontrer l'encodage query/passage, les préfixes, pooling, normalisation,
   dimension et identité exacte de l'espace vectoriel.
4. Raccorder le rappel Qdrant au réseau cellulaire, puis réhydrater et vérifier
   les contenus depuis PostgreSQL.
5. Persister les sources avant projection, vérifier readback, reçus,
   idempotence et reprise.
6. Utiliser les éléments rappelés dans une requête SDF complète et conserver
   références et provenances dans le plan et le livrable.

Cette phase n'impose ni six profils chargés simultanément, ni entraînement de
poids E5. Elle doit prouver un profil réellement utile dans le parcours de
référence. Le profil génératif LLM reste distinct du profil E5 d'embedding.

### Phase 2 — Profils, mémoire et évolution étendus

1. Déployer progressivement les profils concepts, méthodes, preuves,
   expériences, problèmes et évaluations nécessaires à chaque spécialiste.
2. Ajouter la recherche fédérée entre profils explicitement autorisés et
   vectoriellement compatibles.
3. Renforcer reconstruction/réconciliation des projections Qdrant et les jeux
   de validation indépendants par profil.
4. Conserver les propositions LLM de nouvelles connaissances, méthodes,
   expériences et jeux d'évaluation avec provenance et statut de validation.
5. Séparer enrichissement de mémoire, validation scientifique et
   entraînement/adaptation des poids E5.
6. N'autoriser un changement de poids qu'après corpus autorisé, métriques
   indépendantes, comparaison au modèle de référence, versionnement complet
   et déploiement réversible.

Chaque avancée reste validée sur Scheduler B. Un adapter, un profil configuré
ou un test de readiness ne prouve pas qu'un modèle réel est chargé et utilisé
dans le service.

## 8. Persistance SQL et autorisation personnelle — état d'implémentation

La règle de code associée est [0298 — Persistance SQL et autorisation des mémoires spécialisées](../history/code-rules/0298_specialist_semantic_memory_sql_authorization_rule.md).

Le client cellulaire PostgreSQL expose maintenant
`put_specialist_memory_space()` et `get_specialist_memory_space()`. Ils
réutilisent exclusivement les opérations génériques existantes
`context.object.put`, `context.revision.put`,
`context.revision.get` et `context.revision.bundle.read` :

- la définition `SpecialistMemorySpace` et chaque mapping complet
  `SpecialistE5Profile` sont conservés comme objets SQL immuables ;
- l'écriture de cette première tranche est limitée à la portée
  `personal` et permise uniquement à un composant lui-même ou descendant du
  spécialiste propriétaire, vérifié via le `Registry`/`ComponentHierarchy` ;
  ce contrôle est appliqué dans `LovePostgreSqlAuthorityComponent` à la
  réception des `context.object.put` et `context.revision.put`, en utilisant
  la source réelle du `CELL_MESSAGE` ; le client conserve le même contrôle
  en défense en profondeur ; les portées `project` et `shared` restent à la
  phase 2 ; le client et l'autorité refusent également toute association
  `owner_scientist_ref` qui n'est pas explicitement vérifiée ;
- une révision-manifeste regroupe l'espace, ses profils, leur provenance et
  leur statut de validation ;
- les objets sont écrits avant la révision ; la révision est le marqueur de
  commit du lot, pas une transaction atomique qui englobe ces écritures ;
  l'autorité PostgreSQL relit les objets mémoire déjà écrits et contrôle que
  la révision engage exactement cet espace, ses profils, son propriétaire et
  sa provenance avant d'accepter le manifeste ;
- la lecture relit la révision et son bundle, puis vérifie les références,
  memberships, schémas, corps JSON canoniques, tailles, digests, identités E5
  et provenance avant de reconstruire les contrats ;
- une référence réutilisée avec un contenu ou une provenance différente est
  une collision immuable. Une nouvelle définition doit employer un nouveau
  `memory_space_ref`.

Aucune table, connexion, autorité, queue ou store spécifique aux espaces
mémoire n'est ajouté. PostgreSQL conserve les définitions et profils ; Qdrant
ne conserve que les projections et références de rappel.

`PostgreSqlSpecialistMemoryScopeAuthorizer` est le vérificateur de portée du
service Qdrant. Le proxy Qdrant lui injecte son `ComponentCellAccess` :
l'auteuriseur utilise ce transport pour relire la définition dans PostgreSQL
avec le `PostgreSqlCellClient` existant et consulte la topologie du
`Registry`/ `ComponentHierarchy`. Il vérifie que le composant source de la
requête est enregistré et que lui-même ou l'un de ses ancêtres porte
l'identité `specialist_ref` propriétaire. Les métadonnées de portée et
d'identité du message sont comparées à la définition SQL relue ; elles ne sont
jamais traitées comme un jeton d'autorisation.

Le contrôle s'exécute avant l'appel à l'exécuteur Qdrant. Le composant attend
également les auteurs d'autorisation asynchrones. Un échec de lecture SQL,
une source absente de la hiérarchie, un propriétaire différent ou des
métadonnées divergentes ne permettent pas le rappel ou la projection.

**Limite fonctionnelle actuelle :** seule la portée `personal` est autorisée
par ce vérificateur de service minimum. Les espaces `project` et `shared`
restent refusés jusqu'à l'extension de phase 2 et à l'implémentation de leurs
politiques durables et de leur contrôle d'appartenance. Le contrat de données
peut les décrire sans que le runtime les autorise.

**Limite de preuve actuelle :** les tests unitaires de persistance utilisent
un faux client d'autorité SQL en mémoire ; les tests d'autorisation utilisent
un lecteur SQL injecté et un `Registry` de test ; le test Qdrant couvre
l'attente d'un auteur asynchrone. Le module
`tests/context/test_love_postgresql_live_cell_integration_0287.py` contient
plusieurs vérifications opt-in sur le PostgreSQL installé. Le test
`test_live_sdf_personal_memory_provisioning_via_openrc_scheduler_b` exerce
directement le provisioning depuis l'instance SDF réellement enregistrée dans
le Scheduler B canonique : handshake d'identité E5, écritures/readback SQL,
six profils, puis embeddings `query:` et `passage:` calculées par le client
E5 cellulaire avec DataHandles/memfd, identités de profil, dimension 384 et
normalisation L2 vérifiées.

`test_live_git_exchange_intake_provisions_sdf_memory_via_scheduler_b`
complète cette preuve en appelant l'entrée réelle
`GitExchangeComponent._handle_copilot_orientation_artifact`. Le publisher
réel persiste l'Issue humaine, l'intake Love et l'invocation SDF, puis envoie
le `CELL_MESSAGE` au SDF enregistré dans le même Scheduler B ; SDF provisionne
son espace personnel via son E5 dédié et relit les six profils dans PostgreSQL.
Les proxies, EventBus, écritures/readback SQL, contrôle d'identité et handoff
SDF/E5 sont réels. Seules la résolution GitHub de la hiérarchie Issue et la
lecture de l'Issue source sont remplacées par des fixtures déterministes ; le
polling du dépôt et les appels GitHub live ne sont donc pas couverts par ce
test. L'espace mémoire étant versionné par identité E5 et immuable, les
intakes ultérieurs relisent sa provenance de première création sans la
remplacer ; la provenance de chaque invocation courante reste portée par sa
propre révision enfant SDF, elle aussi relue depuis PostgreSQL. Le test vérifie
ces deux lignées séparément. Il vérifie également que le SDF reste bloqué sur
`sdf_gateway_not_composed`, sans démarrer d'analyse ni recevoir d'admission
Scheduler.

Ces tests nécessitent le PostgreSQL installé et les artefacts locaux
OpenVINO/tokenizer configurés ; ils sont activés avec
`AUTODOC_RUN_POSTGRESQL_INTEGRATION=1`. Tant que le composant Qdrant, son
binding réel et l'arbre de spécialistes ne sont pas validés dans le service
OpenRC, il ne faut pas annoncer la mémoire personnelle comme active de bout en
bout sur `bareaux`.

## 9. Observation des trajets de mémoire spécialisée

La vue Cell Lens réutilise le journal EventBus existant pour rendre lisible
l'association entre une cellule d'embedding E5 et les blocs transportés vers
Qdrant. Lorsque l'appelant transmet à l'adaptateur E5 la projection publique
`SpecialistMemorySpace.point_metadata_for(profile)`, l'état E5 publie
uniquement cette identité : référence d'espace, portée, profil, spécialiste,
rôle mémoire, espace vectoriel et références de projet/scientifique
éventuelles. Il porte le `query_ref` utilisé pour l'opération de recherche.

Le client cellulaire Qdrant propage cette même référence de requête et les
mêmes champs d'identité sur le message de transport. Les champs sont des
étiquettes de traçabilité, jamais une preuve d'autorisation ; le composant
Qdrant vérifie encore le contexte d'accès contre PostgreSQL et la hiérarchie
réelle des composants. Le `correlation_id` EventBus reste indépendant et
continue à corréler demande et réponse.

Le journal décrit chaque DataHandle par son identifiant, son type de stockage,
son schéma de contenu et sa zone. On peut ainsi reconnaître le bloc de vecteur
float32 qui entre dans Qdrant puis le bloc de références qui en revient. La
vue ne conserve ni texte brut, ni vecteur, ni URI/hash memfd, ni contexte
d'autorisation complet. Les cellules E5 et les échanges Qdrant se retrouvent
par `query_ref`, tandis que les flèches de transport restent exclusivement
fondées sur les événements réellement observés.

**Limite actuelle :** `LoveOpenVinoE5AsyncQueryEmbedder` appelle le pipeline
E5 asynchrone en mémoire dans le processus appelant. Seul le vecteur qui est
ensuite adressé au composant Qdrant traverse actuellement un DataHandle/memfd.
Le texte UTF-8 vers OpenVINO ne doit pas être représenté comme un transport
memfd tant qu'une capacité d'inférence cellulaire réelle ne l'a pas pris en
charge. L'adaptateur permet d'associer la cellule E5 à l'espace mémoire, mais
le raccordement de bout en bout doit encore être fait par le composant
spécialiste appelant et, à terme, par la capacité d'inférence cellulaire unique.

## 10. Décision verrouillée — E5 individuel, Qdrant partagé, SDF demandeur des laboratoires

Chaque spécialiste qui utilise E5 possède un composant E5 standard dédié,
avec identité, configuration, profils, mémoire, autorisations et cycle de vie
propres. Les profils E5 restent des contrats de données rattachés à ce
composant et au spécialiste ; ils ne sont ni des composants autonomes par
rôle, ni un moyen de mutualiser les mémoires. Le SDF aura son propre
composant E5 indépendant, référencé par
`[specialists][sdf].e5_component_ref` dans `config/components.ini`. Les autres
spécialistes disposeront chacun de leur propre référence et de leur propre
instance E5 selon leurs besoins. Les poids physiques peuvent être identiques sur disque lorsque
l'identité complète de l'espace vectoriel le permet, sans mutualisation des
instances.

Qdrant est le composant de service partagé global. Le binding réel
qdrant-client et `PostgreSqlSpecialistMemoryScopeAuthorizer` doivent être
composés dans OpenRC. Le composant doit router les espaces vectoriels
compatibles/versionnés dans ses collections ; l'actuel binding mono-espace
doit évoluer dans ce même composant. Les clients restent cellulaires et
PostgreSQL demeure l'autorité de réhydratation et d'autorisation.

Le SDF élabore les blueprints de recherche, découvre les laboratoires
déclarés et les sollicite selon leurs capacités et contrats. Il n'instancie
ni ne possède les composants laboratoire ou leurs providers. Scheduler B
garde le contrôle exclusif de leurs composants exécutants, de l'admission et
du lancement. Le protocole `SDFResearchGateway` reste un port interne au
moteur pur, implémenté dans le composant racine SDF.
