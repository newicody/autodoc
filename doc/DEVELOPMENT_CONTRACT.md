# Document directeur de reprise — développement Autodoc / MissiPy

> **Statut :** A2 et consolidations B–F terminés ; G4.3.3-A à D et E-1 à E-4 clôturés ; E-5 mesuré, E-6 cartographié ; E-7 à E-10 clôturés ; E-11 à E-23 corrigés sur branche, validation locale globale attendue  
> **Référence de travail consolidée :** ce document ; les règles historiques sont intégrées par synthèse et traçabilité  
> **Source d'origine :** `doc/history/code-rules/code_rule.md` et ses évolutions pertinentes  
> **Branche :** `docs/unification-027x`  
> **HEAD documentaire de référence précédent :** `da71bfeb63379f24da6b58a69b52a3649bc8a3ba`  
> **Mise à jour :** 2026-12-09

Ce document est le **document directeur de reprise** : il rassemble les décisions
actuelles, les invariants de développement, l'état des audits, les preuves, les
priorités et les critères de passage jusqu'au plan de correction.

`code_rule.md` est intégré ici par extraction et synthèse des principes utiles ;
il reste conservé comme source historique et provenance, mais il n'est plus
nécessaire de le relire intégralement à chaque reprise. Les règles spécialisées
ne sont rouvertes que lorsqu'une étape, un test ou une surface de code les rend
pertinentes. Ce document est mis à jour au fil des étapes et doit refléter l'état
réellement vérifié du dépôt.

## 1. Autorité des références et doctrine consolidée

1. Le présent document porte la synthèse opérationnelle courante et les décisions
   validées par le mainteneur. Il guide la reprise, l'audit et la préparation des
   corrections.
2. `doc/history/code-rules/code_rule.md` constitue la source d'origine des règles
   générales et de leurs addenda. Ses principes applicables sont repris dans les
   invariants ci-dessous et dans la matrice ; le fichier est conservé pour la
   provenance et les détails qui doivent être vérifiés ponctuellement.
3. Les règles numérotées, alignements de phase, contrats et documents
   architecturaux sont des sources complémentaires. Ils ne sont consultés que
   dans le périmètre utile à l'étape en cours ou lorsqu'une contradiction apparaît.
4. Une décision explicite et plus récente du mainteneur remplace, dans sa portée,
   une formulation historique incompatible. La filiation est conservée ; la
   formulation remplacée n'est pas réappliquée.
5. Le code et les tests sont des preuves à examiner, pas une autorisation de
   reproduire une incohérence. Un test ancien peut lui-même être obsolète.
6. En cas de conflit non arbitré qui affecte le travail courant, suspendre cette
   partie et demander une décision ; ne pas rouvrir les sujets déjà tranchés.

## 2. Objectif de la remise en conformité

Établir puis restaurer la cohérence entre :

- les règles de programmation ;
- les contrats et l'architecture du micro-kernel ;
- l'instanciation, l'enregistrement et le cycle de vie des composants ;
- le modèle objet Python, les propriétés, les attributs, les descripteurs et
  les mécanismes d'instrumentation ;
- le typage, le style, la testabilité et les tests de règles ;
- les implémentations réelles et les diagrammes/documentations correspondants.

L'objectif n'est pas d'ajouter systématiquement `__getattribute__`,
`__getattr__` ou `__setattr__` à toutes les classes. Chaque mécanisme doit être
utilisé uniquement au point de contrôle prévu et pour une responsabilité
explicitement justifiée par les règles et l'architecture.

Aucune correction de code n'est autorisée tant que l'audit et le plan ordonné
n'ont pas été établis et validés.

## 3. Invariants de travail

### 3.1 Architecture

- Le Scheduler reste l'unique autorité d'orchestration.
- Ne pas introduire de manager, orchestrateur, registre, dispatcher, bus ou
  protocole parallèle lorsqu'un mécanisme existant peut être réutilisé.
- Auditer les surfaces existantes avant de concevoir une extension ; adapter
  l'existant avant d'ajouter du nouveau.
- OpenRC démarre le service principal ; il ne devient pas un gestionnaire
  permanent du cycle de vie des composants.
- EventBus est le transport cellulaire canonique des messages ciblés/diffusés,
  des réponses corrélées et des événements observables sur le même bus.
  Il n'assure ni admission, ni priorité, ni sélection des handlers, ni
  orchestration ou exécution : ces autorités restent au Scheduler.
- Cell Lens et le superviseur restent des consommateurs passifs : ils ne
  commandent pas et ne modifient pas le runtime.
- Toute règle historique présentant EventBus dans son ensemble comme
  « principalement observationnel » ou « observation-only » est obsolète
  pour décrire le contrat actuel ; conserver sa provenance sans la réappliquer.
- Les décisions de persistance, de projection et de backend restent soumises aux
  frontières déjà définies par le projet.

### 3.2 Modèle objet et instrumentation

- Les hooks Python (`__new__`, `__init__`, `__getattribute__`, `__getattr__`,
  `__setattr__`, `__call__`, `__iter__`, `__enter__`, `__exit__`) sont des
  mécanismes d'infrastructure, jamais des lieux de logique métier.
- Leur présence, leur absence et leur emplacement doivent être justifiés par
  l'analyse des responsabilités et des flux réels.
- Les propriétés et descripteurs doivent être examinés comme des mécanismes
  distincts des hooks génériques.
- Un descripteur métier de spécialiste n'est pas, par son seul nom, un
  descripteur Python implémentant `__get__`, `__set__` ou `__delete__`.
- Ne pas ajouter de hooks génériques à toutes les classes par réflexe.
- L'instanciation, la découverte, l'enregistrement et le démarrage des
  composants doivent être traités comme des responsabilités distinctes et
  comparés aux règles de propriété du Scheduler.

### 3.3 Style et typage

- Python 3.14 ; bibliothèque standard prioritaire.
- Typage statique exhaustif, sans `Any` ou `object` de convenance lorsque le
  contrat réel peut être exprimé précisément.
- Données immuables exprimées avec les formes prévues par les règles, notamment
  `dataclass(frozen=True, slots=True)` lorsque pertinent.
- Préférer composition, contrats explicites, politiques typées et structures
  testables/rejouables.
- Ne pas introduire de dépendance externe sans justification et annonce
  explicites.
- Les conventions de style et de typage doivent être auditées sur le code réel
  et les contrôles réellement configurés ; ne pas supposer qu'un outil de
  vérification est actif sans preuve.

### 3.4 Validation et livraison

- Les règles stabilisées doivent être couvertes par des tests dans
  `tests/rules` lorsque cela est possible.
- Une correction doit être couverte par des tests ciblés et les tests de règles
  pertinents.
- Les tests ne sont déclarés exécutés que si leur exécution a réellement eu
  lieu et que leur résultat est disponible.
- Aucun commit de correction avant validation convenue.
- Les modifications proposées par l'assistant suivent le format de patch
  versionné `patch/<patch-id>/{patch.diff, README.md, metadata.json}` et le
  mécanisme local prévu par le dépôt.
- Une seule unité de patch cohérente à la fois ; pas de changement hors périmètre.

## 4. Procédure obligatoire à chaque nouvelle requête

Pour chaque nouvelle demande de travail :

1. Relire la présente section de reprise, les invariants et la prochaine unité.
2. Vérifier la branche, le HEAD réel et les changements intervenus depuis la
   dernière progression enregistrée.
3. Reprendre les décisions déjà acquises sans les remettre en débat ; rouvrir une
   règle source uniquement si la tâche courante révèle une ambiguïté précise.
4. Définir le périmètre, les fichiers concernés, les dépendances, les risques et
   les critères d'acceptation.
5. Pour toute décision architecturale non déjà validée, présenter le choix et
   attendre l'accord du mainteneur.
6. Réaliser uniquement l'étape validée, puis consigner les preuves, résultats,
   blocages et la prochaine unité.

## 5. État initial vérifié

### 5.1 Référence de dépôt

- Branche distante examinée : `docs/unification-027x`.
- HEAD observé : `80f849fa2bab3611e4aa605a7443685358346a25`.
- Le commit HEAD examiné concerne un ajustement de positionnement du texte dans
  le panneau d'inspection VisPy ; il ne constitue pas une preuve de conformité
  du modèle objet.
- `doc/DEVELOPMENT_CONTRACT.md` n'existait pas dans l'arborescence consultée au
  moment de la création de cette première version.

### 5.2 Constats de code déjà vérifiés

| Surface | Constat observé | Statut |
|---|---|---|
| `src/runtime/component.py` | `ComponentProxy` encapsule le composant réel et gère le cycle de vie, les événements coopératifs, les réponses, le contexte et les messages cellulaires. Aucun mécanisme général visible de délégation/interception des attributs (`__getattribute__`, `__getattr__`, `__setattr__`) dans cette classe. | À confronter au contrat historique et aux autres points d'instrumentation |
| `src/contracts/component.py` | Contrat abstrait exposant `initialize()`, `tick()` et `context()`. | Vérifié ; conformité globale non déterminée |
| `src/runtime/loader.py` | Importe les modules experts, récupère leur attribut `component` et conserve les objets qui sont des `Component`. | Vérifié ; la fabrique et la propriété de l'instanciation restent à auditer |
| `src/experts/dummy.py` | Construit `DummyExpert()` au niveau du module et expose l'instance sous `component`. | Vérifié pour cet expert uniquement |
| `src/kernel/launcher.py` | Charge les composants, crée les `ComponentProxy`, les enregistre puis appelle leur démarrage. | Vérifié ; à confronter aux règles de propriété du cycle de vie |
| `src/kernel/scheduler.py` | Possède la queue, le dispatcher, l'EventBus, le registre, le moteur de contexte et les décisions d'admission/dispatch. | Vérifié partiellement ; audit de composition à poursuivre |
| `tests/runtime/test_component_proxy.py` | Couvre le round-trip `yield/asend`, les événements inconnus, les erreurs, les requêtes de contexte et les messages cellulaires. Les tests consultés ne couvrent pas l'interception générique d'attributs ni le contrat de fabrique/instanciation. | Couverture partielle identifiée |

### 5.3 Règles de contexte et points encore à vérifier

- `code_rule.md` décrit les hooks d'introspection comme infrastructure de contrôle
  et d'observabilité, et indique que chaque composant est exposé au système via
  `ComponentProxy`.
- Les règles historiques `0254` à `0258` indiquent que le Scheduler possède
  les composants runtime et leur cycle de vie, tandis que le Launcher reste
  limité au bootstrap. Le rôle observé de `Launcher.boot()` doit être confronté
  à ces règles et à toute décision ultérieure.
- Les formulations historiques qui qualifient globalement EventBus de canal
  « observation-only » sont remplacées par l'arbitrage du mainteneur du
  2026-12-07. Elles sont conservées comme historique, sans rouvrir ce point.
- Le patch `0287-r7-r9-love-study-contracts-specialist-descriptors` porte sur
  des descripteurs métier de spécialistes ; il ne démontre pas à lui seul
  l'usage du protocole descriptor Python.
- `pytest.ini` définit `testpaths = tests` et `pythonpath = src`.
- L'inventaire de l'arborescence consultée n'a pas fait apparaître de
  configuration dédiée à mypy, Pyright ou Ruff. Les contrôles de typage/style
  éventuellement implémentés dans les tests ou outils doivent encore être
  identifiés.

Ces constats sont provisoires et ne constituent pas encore un verdict complet
sur la conformité de l'ensemble du dépôt.

## 5.4 Audit des possibilités de délégation et décisions (A2)

L'objectif est d'identifier, sur l'ensemble du dépôt, les tâches qui peuvent
être confiées à des bibliothèques ou applications existantes pour gagner en
maturité, performance ou temps de développement, sans déléguer les
responsabilités propres au modèle MissiPy. L'analyse n'est pas limitée à la
sérialisation ni aux seuls accesseurs Python : elle couvre les mécanismes du
modèle objet, les contrats, l'architecture, les outils de développement, les
frontières d'IO et les fonctions transverses. `code_rule.md`, les documents
d'architecture et les règles historiques applicables orientent l'évaluation ;
les décisions récentes explicitement validées les complètent ou signalent les
points à réconcilier. Les arbitrages ci-dessous résultent des échanges avec
l'utilisateur.

### Décisions retenues

| Surface | Décision | Motif et limites |
|---|---|---|
| Dépendances Python | Conserver le fichier simple `dependency.txt` et la méthode actuelle. | Suffisant pour le projet à ce stade. Pas de migration vers uv, Poetry ou un gestionnaire supplémentaire. Vérifier l'emplacement et l'état versionné du fichier lors de l'audit des dépendances : l'arbre Git distant examiné ne montre actuellement que `config/requirements-qdrant-client-0271.txt`, pas de `dependency.txt` à la racine. |
| Qualité du code | Retenir Ruff et Pyright. | Ruff pour lint/format ; Pyright en mode strict pour le typage. Leur configuration doit être alignée sur Python 3.14 et le modèle MissiPy. |
| GitHub | Conserver GitHub CLI et les adaptateurs actuels. | Pas de migration vers un client Python spécialisé à ce stade. |
| Analyse de graphes | Ne pas adopter Gephi ni Cytoscape à ce stade. | L'analyse graphique n'est pas une responsabilité du runtime. Les graphes documentaires et les outils d'analyse hors runtime ne justifient pas, en l'état, une nouvelle dépendance. |
| Télémétrie | Ne pas adopter OpenTelemetry à ce stade. | Le volume et les besoins actuels ne le justifient pas. Privilégier les interfaces Linux natives pour les informations système : `/proc`, `/sys`, cgroups v2, PSI et outils noyau/perf lorsque pertinents. KernelTelemetry et les cellules restent les abstractions MissiPy. |
| Modèle objet et accès aux propriétés/attributs | Auditer d'abord les mécanismes Python natifs et leur usage réel ; aucune bibliothèque de remplacement n'est décidée. | L'étude couvre les méthodes d'accès et de contrôle des attributs/propriétés (`__getattribute__`, `__getattr__`, `__setattr__`, `__delattr__`), les accesseurs/mutateurs `@property`, les descripteurs (`__get__`, `__set__`, `__delete__`), les hooks de cycle de vie, les proxys, les métaclasses, les fabriques et les mécanismes de délégation. Il faut déterminer où chaque mécanisme est requis par `code_rule.md`, où il existe déjà et où il est superflu. Ne pas généraliser un hook à toutes les classes et ne pas supprimer un mécanisme ciblé sans analyse de sa responsabilité. |
| Sérialisation JSON/JSONL | Conserver la bibliothèque standard et les projections explicites existantes. | Les accesseurs/propriétés peuvent fournir les valeurs exposées ; ils ne sérialisent pas automatiquement l'objet. La projection stable doit rester explicite (par exemple `to_json_dict()`), puis être encodée avec `json.dumps()`. Aucun ajout de msgspec/orjson sans besoin ou benchmark démontré. |
| Validation et structures de données | Conserver d'abord les contrats et validations actuels ; évaluer les bibliothèques seulement contre un besoin précis. | `jsonschema` ne sera utile que si un contrat externe doit être publié/consommé comme JSON Schema. `msgspec` doit être comparé aux dataclasses, aux validations explicites et aux mécanismes natifs existants sur les aspects réellement concernés : construction, validation, accès aux champs/propriétés, immuabilité, encodage/décodage et performance. Il ne sera retenu que si un avantage fonctionnel ou mesuré est établi sans affaiblir l'instrumentation ni les contrats. |
| Cell Lens | Conserver l'étude de l'implémentation actuelle ; pas de remplacement décidé. | Une comparaison ciblée VTK/PyVista peut être envisagée uniquement si elle répond à un problème concret de rendu ou d'interaction que VisPy ne résout pas. Aucune migration préventive. |

### Stratégie de contrôle du modèle de développement

Les contrôles doivent transformer les règles de programmation en contraintes
vérifiables, en réutilisant les outils Python et les tests déjà présents. Aucun
framework parallèle de règles ne doit être introduit.

Le dispositif cible comporte quatre couches complémentaires :

1. **Ruff — qualité syntaxique et conventions** : formatage, lint, imports,
   erreurs Python usuelles et simplifications sûres. La configuration doit
   cibler Python 3.14, activer explicitement les familles de règles retenues et
   éviter les exclusions globales. Le formatage doit être vérifiable en mode
   contrôle, sans réécriture silencieuse dans une validation.
2. **Pyright — contrat statique des types** : mode strict, annotations
   explicites, retours déterminés, contrôle des Optional, génériques,
   protocoles, types inconnus et usage de Any. Les exceptions doivent être
   locales, motivées et bornées. Le périmètre et les éventuels écarts existants
   doivent être établis par une première mesure ; le dépôt ne doit pas être
   déclaré « strict conforme » avant une exécution réelle.
3. **Tests AST et contrats — doctrine MissiPy** : conserver les tests
   architecturaux ciblés et compléter les contrôles génériques existants. Ils
   vérifient les invariants que Ruff et Pyright ne peuvent pas déduire :
   dépendances autorisées, frontières d'import, hooks, propriété du Scheduler,
   communication cellulaire, contrats immuables, effets de bord et structure
   des commandes/politiques/résultats.
4. **Tests d'exécution — comportement effectif** : tests unitaires,
   intégration, déterminisme/rejeu et chemin vivant lorsqu'une capacité est
   déclarée intégrée. Les tests statiques ne remplacent jamais ces preuves.

#### État réel constaté au HEAD 5d92606

- Aucun fichier de configuration Ruff, Pyright ou mypy n'a été trouvé à la
  racine (pyproject.toml, ruff.toml, pyrightconfig.json absents).
- Le dépôt ne contient pas de workflow GitHub Actions dans
  .github/workflows/ : seul un README y est présent. Il n'existe donc pas
  encore de preuve d'exécution automatique de ces contrôles en CI.
- pytest.ini configure uniquement la découverte des tests et pythonpath = src.
- tests/rules/ contient 501 fichiers de règles au HEAD observé. Ce nombre
  désigne les fichiers de tests de règles, pas 501 contrôles AST génériques :
  une grande partie est liée à des phases, rapports, frontières et contrats
  particuliers.
- tests/rules/test_code_rule_compliance.py est actuellement le contrôle AST
  transversal identifié. Il vérifie quatre invariants : imports externes
  autorisés, dataclasses de contrats gelées, imports interdits du Scheduler et
  isolement de l'import OpenVINO. Il ne vérifie pas encore de façon générale
  les hooks Python, propriétés/descripteurs, appels directs entre composants,
  immuabilité profonde, délégation ou cycle de vie.
- Les tests de règles spécialisés apportent déjà des contrôles ciblés sur
  ControlProxy/Scheduler/Handler, les frontières de composants et les
  engagements de phase. Ils doivent être classés par invariant avant d'ajouter
  de nouveaux tests afin d'éviter les doublons.
- dependency.txt n'est pas présent dans l'arbre versionné examiné ; le seul
  manifeste de dépendances repéré est
  config/requirements-qdrant-client-0271.txt. Conserver la décision d'utiliser
  dependency.txt, mais résoudre son emplacement réel avant d'intégrer
  Ruff/Pyright à ce mécanisme.

#### Périmètre de configuration proposé

- **Ruff** : utiliser Ruff à la fois pour check et format --check.
  Activer au minimum les contrôles d'erreurs Python, imports et conventions de
  modernisation sûres ; sélectionner les règles de complexité/simplification
  après confrontation à code_rule.md. Les règles de style qui ne sont pas
  prescrites par le projet ne doivent pas devenir des contraintes arbitraires.
  Pas de double formateur ni de second trieur d'import.
- **Pyright** : viser typeCheckingMode = strict et Python 3.14. Auditer src,
  tests et tools séparément pour connaître les écarts et les stubs manquants.
  Le code nouveau ou modifié doit respecter le strict dès son introduction ;
  la mise en conformité de l'existant peut être progressive, par périmètre
  documenté, sans désactiver globalement les diagnostics.
- **Portée des contrôles** : les mêmes règles doivent s'appliquer au code de
  production et aux outils de développement lorsqu'ils sont concernés par
  code_rule.md. Les scripts historiques ou générés ne doivent pas recevoir
  d'exemption générale ; chaque exclusion doit être motivée par un fichier ou
  un motif précis.
- **Exécution** : une fois dependency.txt localisé et les outils retenus
  intégrés, prévoir un point d'entrée de vérification unique et reproductible
  qui lance Ruff, Pyright, les tests de règles et les tests pertinents. Le
  point d'entrée ne doit pas devenir un nouvel orchestrateur runtime. La CI
  pourra reprendre exactement les mêmes contrôles après décision sur le
  workflow ; aucun workflow n'est ajouté dans A2.

#### Invariants MissiPy à rendre vérifiables

Les contrôles AST/contrats existants doivent être cartographiés puis complétés,
seulement là où une règle stabilisée n'est pas déjà couverte :

- frontières d'import entre contrats, noyau, runtime, composants, spécialistes
  et adaptateurs ; liste blanche des dépendances externes aux seules membranes
  déclarées ;
- Scheduler comme autorité unique d'orchestration et de cycle de vie runtime,
  sans dépendance métier/backend ni chemin de contournement ;
- distinction entre déclaration, construction/instanciation, enregistrement,
  attachement au Scheduler et activation d'un composant ;
- interactions entre composants via les cellules/événements et les chemins
  canoniques établis, sans appel direct interdit ;
- hooks Python utilisés comme instrumentation, contrôle ou mécanisme
  d'infrastructure uniquement, jamais comme lieu de logique métier ;
- usage raisonné des accesseurs/mutateurs, propriétés, descripteurs, proxys et
  mécanismes de délégation, selon le rôle défini par les règles ;
- contrats de données immuables là où cela est requis, avec vérification des
  conteneurs imbriqués lorsque la garantie attendue est profonde ;
- Command, Policy, use-case, Handler et Result séparés lorsque la règle
  applicable le prescrit ; validation des données à la frontière concernée ;
- effets de bord et dépendances système confinés aux adaptateurs déclarés ;
- bornes de ressources explicites pour les commandes d'exploration ;
- chemin vivant avec backend réel pour toute capacité déclarée intégrée.

Les tests AST doivent analyser la structure Python (decorators, fonctions,
appels, imports, classes et assignments), pas simplement chercher des chaînes
dans le texte source lorsque l'invariant peut être exprimé structurellement.
Ils doivent également comporter des fixtures positives et négatives afin de
prouver qu'ils acceptent les formes autorisées et rejettent les violations.
Ils ne doivent pas devenir une analyse statique maison concurrente de Ruff ou
Pyright.

Ne pas demander à Ruff ou Pyright de décider de la propriété du cycle de vie,
de l'autorité du Scheduler ou de la sémantique cellulaire/EventBus : ces règles
requièrent des tests architecturaux et des tests de contrat. La doctrine
cellulaire actuelle du mainteneur prévaut sur les formulations historiques
« EventBus observation-only » lorsqu'elles sont en contradiction ; cette
réconciliation documentaire sera explicitée dans l'étape C.

### Critères d'adoption de bibliothèques supplémentaires

Aucune nouvelle bibliothèque n'est ajoutée par anticipation. Toute
candidature doit être évaluée sur la tâche exacte qu'elle prendrait en charge,
et non sur son seul domaine marketing. La comparaison doit préciser le
mécanisme actuel, le besoin non satisfait, le coût de migration, la maturité,
les performances si elles sont pertinentes, les possibilités de typage et de
test, ainsi que les effets sur l'instrumentation, les accesseurs, les contrats,
le déterminisme, la rejouabilité et les frontières d'architecture. Les
mécanismes natifs Python doivent être considérés comme une solution à part
entière lorsqu'ils répondent déjà au besoin.


### Décision validée — mécanismes avancés d'accès aux attributs (2026-12-06)

Le mainteneur valide l'orientation suivante pour l'audit du modèle objet Python.
Cette décision porte sur les mécanismes avancés d'accès et de contrôle des
attributs ; elle ne constitue pas une obligation d'ajouter ces mécanismes aux
classes existantes.

- `@property` est un outil facultatif, pas une règle générale. Il convient
  lorsqu'une valeur stable, peu coûteuse et sans effet de bord doit être
  présentée comme un attribut, notamment pour préserver une interface publique
  ou exposer une valeur dérivée. Une méthode reste préférable pour une action,
  un calcul coûteux, paramétré ou dont l'exécution doit être explicite.
- Un setter n'est justifié que si la modification fait partie du contrat public
  et doit faire respecter un invariant. Il ne faut pas créer artificiellement
  des getters/setters pour chaque attribut ; une interface Pythonique explicite
  est privilégiée.
- Les descripteurs Python (`__get__`, `__set__`, `__delete__`) sont à
  examiner en priorité lorsqu'un même comportement d'accès doit être réutilisé
  de manière cohérente entre plusieurs classes. Ne pas confondre ces
  descripteurs avec les « descriptors » métier des spécialistes.
- `__getattr__` peut assurer une délégation ou une résolution de repli ciblée
  pour un attribut absent ; il ne doit pas masquer arbitrairement les erreurs
  d'attribut ou les défauts de l'objet délégué.
- `__getattribute__` et `__setattr__` sont des interceptions générales.
  Leur usage doit rester rare, localisé aux besoins d'infrastructure,
  d'instrumentation, de proxy ou de protection explicitement établis, et ne
  doit pas héberger de logique métier cachée.
- `__slots__` peut contraindre la structure des instances et limiter les
  attributs dynamiques lorsque le modèle d'objet le justifie. Ce n'est ni un
  mécanisme de sécurité ni une garantie d'immuabilité ; compatibilité,
  héritage et besoins d'extension doivent être examinés.
- `__init_subclass__` peut être étudié pour contrôler les extensions et
  sous-classes lorsque cela répond à un contrat réel. Les métaclasses restent
  une option de dernier recours, seulement si les mécanismes plus simples ne
  suffisent pas.
- Les annotations des accesseurs, descripteurs et hooks doivent être précises
  et vérifiables par Pyright. Les tests AST/contrats doivent vérifier des
  invariants justifiés (frontières, délégation autorisée, absence de logique
  métier dans les hooks, etc.) et non imposer mécaniquement `@property` ou un
  hook à chaque classe.
- Une propriété en lecture seule ne garantit pas l'immuabilité profonde de la
  valeur retournée ; les contrats de données doivent continuer à traiter
  explicitement les conteneurs et objets imbriqués.

L'audit devra déterminer, à partir des usages réels du dépôt, où ces mécanismes
sont utiles, redondants, absents à dessein ou employés de manière risquée. Il
portera notamment sur `ComponentProxy`, les contrats/contextes, les composants
et les surfaces du Scheduler, sans présumer qu'une extension est nécessaire.

Cette orientation complète `code_rule.md` sans le remplacer. La règle
historique d'instrumentation native reste applicable : les hooks servent aux
responsabilités d'infrastructure et de contrôle qu'elle énumère, jamais à la
logique métier. Une éventuelle proposition de modification de `code_rule.md`
sera faite après confrontation détaillée à ses règles et aux usages observés.

## 6. Plan de reprise, d'analyse et de remise en conformité

Ce plan doit relier explicitement trois choses : les règles de développement,
l'état réel du code et les moyens de contrôle qui permettront de vérifier les
corrections. Il ne s'agit ni de recopier `code_rule.md`, ni de lancer
immédiatement des outils sur tout le dépôt sans comprendre leurs résultats.

Le parcours attendu est :

```text
références normatives
-> inventaire et arbitrage des règles
-> audit du code et des tests
-> matrice de conformité vérifiable
-> plan de correction ordonné
-> contrôles automatisés (Ruff, Pyright, tests de règles, pytest)
-> corrections progressives et non-régression
```

Le plan distingue les règles normatives, les décisions architecturales récentes,
les règles de phase encore applicables et les anciennes exigences devenues
obsolètes. Une directive ne devient pas automatiquement actuelle parce qu'elle
figure dans un document historique. Toute mise à l'écart doit toutefois être
justifiée et traçable.

### 6.1 Livrable transversal — matrice synthétique des règles mobilisées

La matrice de traçabilité est un livrable progressif : elle rassemble les règles
qui ont effectivement influencé les audits et les décisions, puis s'enrichit
lorsqu'une nouvelle étape révèle une exigence supplémentaire. Elle n'impose pas
un dépouillement exhaustif de tous les documents historiques.

Elle intègre :
- les principes généraux de `code_rule.md` et ses addenda, sous forme de règles
  synthétiques et applicables dans ce contrat ;
- les règles spécialisées déjà rencontrées dans les étapes d'audit et les tests ;
- les décisions du mainteneur qui précisent, confirment ou remplacent une règle ;
- les exigences non automatisables, avec leur mode de revue et leur critère
  d'acceptation.

Une source historique supplémentaire n'est ouverte que si elle est nécessaire
pour comprendre un échec, vérifier un contrat, établir une filiation ou arbitrer
une contradiction. Le travail porte d'abord sur le code et les tests déjà
sélectionnés par les étapes A2–F.

Chaque entrée de la matrice doit comporter, au minimum :

| Champ | Contenu attendu |
|---|---|
| Identifiant | ID stable, unique et référençable |
| Source | Fichier, section, règle ou décision d'origine |
| Directive | Sens normatif conservé, sans reformulation qui en change la portée |
| Applicabilité | Active, conditionnelle, historique, remplacée, contradictoire ou à arbitrer |
| Surfaces | Modules, classes, fonctions, contrats, outils et documents concernés |
| Preuve | Fichiers et comportements observés ; commit ou décision si pertinent |
| État | Conforme, non conforme, partiel, non vérifié ou non applicable |
| Contrôle existant | Test, règle AST, Ruff, Pyright ou revue qui apporte une preuve |
| Lacune | Contrôle manquant, trop faible, obsolète ou contradictoire |
| Suite | Correction ou arbitrage requis, dépendances et critère d'acceptation |

Les statuts ne doivent jamais confondre « règle couverte par un test » et
« implémentation conforme » : le test lui-même peut être obsolète ou trop étroit.
Les preuves doivent être assez précises pour retrouver le code et le contrôle
concernés. Une règle non automatisable reste dans la matrice avec une méthode
de revue explicite.

La matrice doit notamment couvrir les familles suivantes :
- architecture du micro-kernel, autorité du Scheduler, EventBus et communication
  cellulaire, frontières d'import et dépendances ;
- contrats des composants, commandes, politiques, handlers, résultats et
  chemins d'exécution vivants ;
- structures de données, dataclasses, immuabilité superficielle et profonde,
  validation des entrées, sérialisation et bornes de ressources ;
- générateurs, coroutines et itérateurs : `yield`, `yield from`,
  `send`, `asend`, propagation des exceptions, fermeture,
  annulation et reprise ;
- modèle objet : propriétés, accesseurs/mutateurs, descripteurs Python, hooks
  (`__new__`, `__init__`, `__getattribute__`,
  `__getattr__`, `__setattr__`, etc.), métaclasses, proxys,
  fabriques, délégation et instrumentation ;
- typage statique, génériques, Protocol, Optional, Any, retours, annotations
  et compatibilité Python 3.14 ;
- style, imports, gestion des erreurs, effets de bord, journalisation,
  déterminisme, testabilité et rejouabilité ;
- cycle de vie, propriété des ressources, IO, adaptateurs, persistance,
  dépendances externes, outils CLI et hygiène Git/documentaire.


### 6.1.1 Périmètre documentaire — règles, évolutions et contrats spécialisés

Cette cartographie est un **repère de provenance**, pas une liste de lecture
obligatoire. Elle indique où retrouver une règle lorsqu'un audit existant ou
futur en a besoin. Les volumes ci-dessous sont un relevé de l'arborescence
`docs/unification-027x` effectué le 2026-12-07 ; ils décrivent des fichiers,
pas un nombre de règles atomiques. Il n'est pas demandé de relire ces corpus
intégralement.

| Corpus | Volume observé | Traitement dans l'audit |
|---|---:|---|
| `doc/history/code-rules/` | 255 fichiers Markdown | Source d'origine des règles générales, des variantes, addenda et alignements de phases ; consultation ciblée selon les besoins de l'audit. |
| `doc/architecture/` | 9 fichiers Markdown, plus le sous-répertoire `current/` | Références architecturales courantes : invariants, autorités, frontières, contrats et limites d'implémentation. |
| `doc/architecture/current/` | 6 diagrammes DOT | Représentation courante à confronter aux textes et au code ; un diagramme est une preuve ou une vue, pas automatiquement une règle autonome. |
| `doc/history/architecture/` | 507 fichiers Markdown et 103 diagrammes DOT | Historique des décisions, contrats spécialisés, audits, plans, prototypes et états de réalisation. Extraire les directives et leur filiation, sans rendre toutes les propositions historiques actives. |
| `doc/history/contracts/` | 8 fichiers Markdown | Contrats versionnés spécialisés, notamment cellules, snapshots, journaux, SSE et ingestion d'observations. |
| `doc/history/server/` | 3 fichiers Markdown | Contrats de serveur et interfaces locales de lecture/observation. |
| `doc/history/maintenance/` | 17 fichiers Markdown parmi 22 fichiers | Règles de maintenance documentaire, de génération, de migration et de contrôle ; déterminer leur portée normative. |
| `doc/history/changelog/` et `doc/history/changelogs/` | 28 et 148 fichiers Markdown | Sources de chronologie et de preuve de changement. Elles servent à dater, relier et vérifier les décisions, mais ne créent pas à elles seules une règle active. |
| `doc/history/manifests/` | 415 fichiers au total | Index et manifestes de livrables/patchs ; utiliser comme références de provenance et de périmètre, pas comme règles par défaut. |
| `doc/runbooks/` et `doc/operator/` | 9 et 2 fichiers Markdown | Procédures opérationnelles et exigences d'exploitation ; extraire les contraintes de développement et de sécurité qui s'appliquent au code. |
| `doc/history/reports/` | 2 fichiers Markdown | Rapports de réalisation et d'acceptation ; preuves historiques, pas prescriptions automatiques. |

Les autres sous-répertoires et formats ne sont pas à parcourir de manière
systématique. Ils ne sont consultés que si une étape en cours en dépend ou si
une preuve précise manque. Les documents déjà utilisés dans les étapes
précédentes restent référencés ici pour éviter de refaire leur analyse.

#### Première classification vérifiée du corpus code-rules

Le listing distant complet permet de répartir les 255 fichiers sans
chevauchement :

| Famille de fichiers | Nombre | Nature à examiner |
|---|---:|---|
| Règles numérotées `0130_…` à `0272_…` hors série 0287 | 152 | Suppléments de règles, audits de surface, contrats de chemin vivant, intégrations, décisions et critères d'acceptation. |
| Série `0287…` | 41 | Évolution détaillée du modèle Scheduler/handlers/tasks, des bindings et de la composition d'exécution. |
| Alignements `PHASE6_…` | 17 | Traductions de règles et preuves des travaux de phase 6. |
| Alignements `PHASE7_…` | 21 | Traductions de règles et preuves des travaux de phase 7. |
| Alignements `PART8_…` à `PART12_…` | 22 | Contrats et alignements Cell Lens, snapshots, SSE, journal, recorder, ingestion et démonstrations. |
| Références thématiques | 2 | `code_rule.md` et `CELL_LENS_OBSERVATION_RULES.md`. |
| **Total** | **255** | Décompte exact des fichiers du répertoire au relevé du 2026-12-07. |

Le fichier `code_rule.md` contient quatre addenda identifiés dans le texte :
Phase 4.12-r2, Phase 6-r1, Phase 6-r2 et Phase 6-r3. Ils sont intégrés dans
le document principal et ne doivent pas être confondus avec quatre fichiers
indépendants. Les addenda ajoutent notamment les contrats CLI/Command/Policy/
Result et les tests de règles, l'intégration progressive du spécialiste, les
bornes de ressources et l'hygiène des patchs/Git/documentation.

Les 152 règles numérotées ne sont pas 152 principes abstraits : plusieurs
décrivent une étape précise d'audit, de smoke test, de préparation, de
promotion ou d'acceptation. La matrice doit extraire leurs invariants durables,
mais conserver aussi leur statut de livrable/étape lorsqu'une prescription
n'est valable que pour un patch ou une phase donnée. Les variantes d'identifiant
(par exemple `0141`, `0171`, `0221`, `0271` et `0272`) restent des
entrées distinctes jusqu'à ce que leur filiation soit démontrée.

#### Arbitrage C — doctrine EventBus retenue le 2026-12-07

L'arbitrage du mainteneur est explicite et clôt ce point de contradiction :

- **Doctrine actuelle :** EventBus est le transport cellulaire canonique des
  messages ciblés et diffusés, des réponses corrélées et des événements
  observables. Transport et observation utilisent le même bus.
- **Limite d'autorité :** EventBus n'est ni ordonnanceur ni autorité d'admission,
  de priorité, de sélection des handlers ou d'exécution. Ces responsabilités
  restent au Scheduler.
- **Passivité des consommateurs :** Cell Lens et le superviseur observent et
  projettent les événements sans commander ni modifier le runtime.
- **Doctrine abandonnée :** l'affirmation générale selon laquelle EventBus
  serait « principalement observationnel » ou « observation-only » est
  obsolète et ne doit plus être appliquée au bus dans son ensemble.

Les formulations historiques sont conservées comme traces de l'évolution
documentaire. Elles doivent être interprétées à leur portée historique ou
réécrites lorsqu'elles prétendent décrire le contrat actuel du bus. La
passivité du superviseur et de Cell Lens reste en revanche une règle active,
distincte des capacités de transport d'EventBus.

Les premiers documents examinés révèlent une évolution réelle de la doctrine
EventBus. Elle ne doit pas être réduite à une simple différence de vocabulaire :

| Sources | Formulation observée | Traitement provisoire |
|---|---|---|
| `code_rule.md` (vision initiale) | Aucun composant n'appelle directement un autre ; interactions via événements interprétés par le Scheduler ; EventBus décrit comme chemin d'observation. | La restriction d'appels directs et l'autorité Scheduler restent applicables ; la description observationnelle générale d'EventBus est remplacée par l'arbitrage C du 2026-12-07. |
| Règles `0220` à `0226`, `0254` à `0258`, `0265` à `0266` et architecture historique `GLOBAL_ARCHITECTURE_CURRENT_0292.md` | EventBus et superviseur sont décrits principalement comme chemin de faits/observation ; certaines règles disent explicitement « observation-only ». | Doctrine générale EventBus obsolète ; conserver comme trace historique. La passivité du superviseur/visualiseur demeure active et ne décrit pas les capacités du bus. |
| `doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md` | EventBus canonique in-process : messages ciblés/diffusés, inbox composants, requêtes/réponses corrélées ; le même bus est aussi surface d'observation. Il ne fait ni admission, ni priorité, ni ordonnanceur. | Doctrine actuelle confirmée par l'arbitrage du mainteneur du 2026-12-07. |
| `doc/architecture/CELLULAR_AUTOMATON.md` et `KERNEL_AND_SCHEDULER.md` | Les composants échangent des messages cellulaires via EventBus ; le Scheduler conserve l'autorité sur admission, transitions et orchestration ; Cell Lens reste une projection passive. | Cohérent avec le transport cellulaire actuel : communication de composants ne signifie pas orchestration déléguée. |

Le conflit doit être décomposé en trois propositions indépendantes :

1. **Autorité d'orchestration** : reste exclusivement au Scheduler ; EventBus
   n'admet, ne priorise, ne sélectionne ni n'exécute le travail.
2. **Communication cellulaire** : le contrat courant autorise des messages
   ciblés/diffusés et des réponses corrélées entre composants via le même
   EventBus ; ce n'est pas un appel direct Python ni un second Scheduler.
3. **Observation** : le superviseur, le journal et Cell Lens consomment les
   événements sans mutation ni commande du runtime. Leur passivité ne limite
   pas le rôle de transport du bus lui-même.

Les règles historiques qui disent « EventBus observation-only » ne sont plus
applicables comme description globale du bus. Elles sont classées
« remplacées » sur ce point précis. Les prescriptions de passivité du
superviseur et de Cell Lens restent « actives » lorsqu'elles portent sur ces
consommateurs. Les autres directives contenues dans ces mêmes fichiers
conservent leur propre statut et doivent être évaluées séparément.

Autres points déjà repérés :
- `0254_scheduler_owned_runtime_component_lifecycle_rule.md` affirme
  explicitement « EventBus remains observation-only » : cette proposition est
  remplacée par l'arbitrage du 2026-12-07. L'attribution du cycle de vie au
  Scheduler reste une directive distincte à vérifier sur le flux réel.
- `0287_r16_r27_scheduler_handler_catalog_rule.md` distingue le registre
  d'instances actives `ComponentProxy` du catalogue immuable de handlers
  construit explicitement au bootstrap ; aucune fusion de ces deux rôles ne
  doit être faite dans la matrice.
- `CELL_LENS_OBSERVATION_RULES.md` prescrit une visualisation passive et
  interdit d'utiliser EventBus comme canal de commande de l'interface. Cette
  règle de passivité du consommateur est compatible avec un EventBus de
  transport cellulaire, sous réserve de préserver la frontière.
- Les alignements PART10/PART11 examinés décrivent des contrats SSE et une
  ingestion locale d'observations enregistrées ; leurs marqueurs
  `code_rule_update_required: false` sont des décisions d'alignement propres
  à ces patches, pas une dispense générale de revue de règles.

Ce premier lot est une lecture ciblée de documents représentatifs, pas un
engagement à dépouiller les 255 fichiers. Les conclusions sont limitées aux
règles examinées et aux principes généraux explicitement intégrés au contrat.

#### Classification obligatoire des sources

Chaque document candidat reçoit un rôle documentaire, distinct du statut de
chaque règle qu'il contient :

- **Normatif général** : règle de programmation ou principe transversal ;
- **Normatif architectural** : autorité, frontière, invariant de composition ou
  contrainte de communication ;
- **Contrat spécialisé** : exigence d'une API, d'un composant, d'un format ou
  d'un flux déterminé ;
- **Décision / arbitrage** : choix explicite, portée, date et éventuel
  remplacement ;
- **Alignement de phase** : traduction des règles pour une unité de travail,
  avec preuves et écarts ;
- **Preuve / rapport / changelog** : constat de réalisation, test, audit ou
  changement ; ce contenu ne devient pas automatiquement prescriptif ;
- **Manifest / index / diagramme** : repère de provenance, inventaire ou vue
  qui doit être corroboré par le contrat et l'implémentation.

Une même source peut contenir plusieurs rôles. L'extraction se fait au niveau
de la directive ou de la décision, pas seulement au niveau du fichier.

#### Filiation et résolution des évolutions

Pour chaque directive extraite, la matrice relie, lorsqu'ils existent :

1. la règle d'origine dans `code_rule.md` ou un fichier de règle numéroté ;
2. ses précisions, amendements ou alignements de phase ;
3. les décisions architecturales successives qui la confirment, la restreignent
   ou la remplacent ;
4. le contrat courant qui exprime aujourd'hui l'invariant ;
5. les surfaces de code et tests qui l'implémentent ou la vérifient.

Les formulations historiques ne sont pas supprimées. Elles sont classées
`active`, `conditionnelle`, `remplacée`, `historique`,
`contradictoire`, `à arbitrer` ou `non applicable`, avec la référence qui
justifie ce statut. Une évolution doit avoir une date ou une provenance
identifiable ; l'ordre numérique des fichiers ne suffit pas à établir à lui
seul une autorité.

#### Familles architecturales spécialisées à extraire

L'audit doit notamment isoler les règles propres à :

- l'autorité unique du Scheduler, admission, priorité, dispatch et exécution ;
- EventBus canonique, messages ciblés/diffusés, corrélation, observation et
  limites de livraison ;
- automate cellulaire, propriété des états, immuabilité, provenance et
  projections passives ;
- contrats des composants, ComponentProxy, registre d'instances, catalogue de
  handlers, métaclasses et cycle de vie ;
- séparation bootstrap / runtime, responsabilités du Launcher et limites
  d'OpenRC ;
- SQL/PostgreSQL comme autorité durable, Qdrant comme projection/rappel,
  OpenVINO/E5 comme passerelle d'embeddings ;
- DataHandle, memfd, mémoire partagée, routes locales, vannes d'accès et
  frontières inter-processus ;
- laboratoires, spécialistes, capacités portables et interdiction de créer des
  autorités d'exécution concurrentes ;
- observation matérielle, processus, télémétrie, Cell Lens, SSE et VisPy en
  lecture seule ;
- workflow GitHub/Copilot : conseil, intake, publication, autorisations et
  séparation des autorités externes et locales.

Ces familles sont des axes d'extraction, pas une déclaration que toutes leurs
anciennes variantes restent applicables. Les règles courantes doivent être
reconstruites à partir des contrats actifs, des décisions mainteneur et des
preuves de code.

#### Méthode de traçabilité proportionnée

A2 ne lance pas un audit documentaire exhaustif. Il poursuit les familles de
code et de tests déjà identifiées, tranche les échecs par catégorie et rattache
les conclusions aux règles pertinentes déjà connues. Une lecture ciblée d'une
source historique est justifiée uniquement par un besoin démontré : assertion
d'un test, contrat d'API, comportement d'un composant, évolution architecturale
ou contradiction précise.

Pour chaque règle réellement mobilisée, conserver une trace courte : source,
formulation synthétique, statut, surface de code, test/preuve, lacune éventuelle
et suite. Une source consultée peut être classée comme règle active,
conditionnelle, remplacée, historique, preuve seulement ou hors périmètre.
L'objectif est une traçabilité suffisante pour décider et corriger, pas le
recensement administratif de chaque fichier de `doc/`.

### 6.2 Rôle des outils de contrôle

Les décisions d'outillage déjà retenues sont conservées : Ruff et Pyright sont
les outils de qualité et de typage à intégrer. Elles ne constituent toutefois
pas une preuve que les outils sont déjà configurés ou exécutés.

| Contrôle | Responsabilité | Limite |
|---|---|---|
| Ruff | Lint, imports, erreurs usuelles, modernisation sûre et formatage vérifiable | Ne tranche pas les invariants propres à MissiPy ni la justesse métier |
| Pyright | Vérification statique des annotations, contrats, génériques, Optional, Protocol et types inconnus ; cible stricte | Ne prouve ni le comportement runtime ni les frontières architecturales à lui seul |
| Tests AST/contrats | Invariants structurels et architecturaux propres au projet | Ne doivent pas réimplémenter Ruff ou Pyright |
| Pytest | Comportement, intégration, déterminisme, replay et chemins vivants | Un test vert n'établit pas à lui seul la conformité de toutes les règles |
| Revue documentée | Décisions d'architecture, applicabilité historique et règles non automatisables | Doit fournir une justification et des critères contrôlables |

État vérifié au HEAD distant `49fa3090c2cfd0abaf51b7125901f917a4ed0fe0` :
- `pyproject.toml` est absent à la racine ; aucun `ruff.toml`,
  `ruff.ini` ou `pyrightconfig.json` n'a été trouvé dans
  l'arborescence racine examinée ;
- `.github/workflows/` ne contient que son README : aucun workflow de
  CI ne prouve actuellement l'exécution de Ruff, Pyright ou pytest ;
- `pytest.ini` reste le point de configuration pytest identifié ;
- `dependency.txt` n'est pas présent à la racine ; le manifeste
  Qdrant actuellement visible est `config/requirements-qdrant-client-0271.txt` ;
- Ruff et Pyright sont donc des choix validés à intégrer, pas des contrôles
  déjà opérationnels. Les commandes et versions réellement disponibles dans
  l'environnement local restent à vérifier lors de l'établissement de la
  baseline.

La mise en place se fera sans précipiter une migration globale :
1. inventorier les configurations, versions, dépendances et commandes
   réellement présentes ;
2. établir une baseline séparée pour `src/`, `tests/` et
   `tools/`, en distinguant erreurs existantes, faux positifs,
   stubs manquants et règles applicables ;
3. définir la configuration Ruff à partir des directives effectives, avec
   `check` et `format --check` reproductibles, sans
   double formateur ni exclusions générales ;
4. définir Pyright avec Python 3.14 et la cible `typeCheckingMode = strict`,
   mesurer les écarts par périmètre et documenter les exceptions locales ;
5. exiger le respect des contrôles retenus pour tout code nouveau ou modifié,
   puis résorber progressivement la dette existante par unités cohérentes ;
6. fournir un point d'entrée de vérification local unique et documenté, qui
   réutilise Ruff, Pyright et pytest sans devenir un orchestrateur du runtime ;
7. envisager ensuite la CI comme exécution reproductible de ces mêmes contrôles,
   après validation du périmètre et des coûts.

Aucune configuration ni dépendance d'outillage n'est ajoutée pendant la phase
d'audit sans validation du plan G.

### 6.3 Étapes de reprise

| Étape | Travail attendu | État au 2026-12-07 | Livrable et critère de sortie |
|---|---|---|---|
| A — Références et état initial | Identifier dépôt, branche, HEAD, sources normatives, architecture, configurations et chemins runtime. | Réalisée pour le périmètre initial ; HEAD recalé à plusieurs reprises. | État de référence daté, reproductible et traçable. |
| A2 — Audit transversal du code et des tests | Confronter les 23 échecs aux traces, contrats et implémentations actuelles ; distinguer défauts confirmés, tests historiques et divergences non reproductibles faute de SHA. | Qualification documentaire des 23 symptômes et des causes communes réalisée ; clôture d'exécution non acquise car le rapport initial ne contient pas de SHA et les tests n'ont pas été relancés sur HEAD identifié. | Matrice consolidée des 23 cas, défauts confirmés reliés à leurs surfaces, réserves de preuve explicites ; reproduction ciblée sur un SHA local avant clôture formelle et passage G. |
| B — Reconstitution historique | Reconstituer l'évolution du modèle objet, ComponentProxy, loader, Launcher, Scheduler, Registry, EventBus et propriété du cycle de vie. | Partiellement documentée au fil d'A2 ; synthèse consolidée à produire. | Chronologie sourcée séparant intention initiale, décisions mainteneur, règles remplacées et code courant. |
| C — Réconciliation normative | Arbitrer chaque règle et contradiction entre `code_rule.md`, règles de phase, architecture et décisions récentes. | Arbitrage EventBus clôturé le 2026-12-07 ; réconciliation normative globale toujours ouverte. | Matrice normative validée : règle active, conditionnelle, remplacée, historique, contradictoire ou non applicable, avec justification. |
| D — Inventaire du modèle objet et des flux | Auditer structures, générateurs/coroutines, `yield`, `yield from`, `send`, `asend`, attributs, propriétés, descripteurs, hooks, métaclasses, proxys, fabriques et délégation. | Plusieurs surfaces auditées ; inventaire exhaustif non clôturé. | Carte par classe/module des mécanismes présents/absents, de leur responsabilité, des règles liées et des écarts. |
| E — Contrats, typage et qualité automatisée | Auditer annotations, structures, immuabilité, validation, imports, style, tests AST, configuration Ruff/Pyright et possibilités de contrôle. | En cours ; des défauts de contrats/validation sont consignés ; outils retenus mais non configurés au HEAD vérifié. | Baselines Ruff/Pyright par périmètre, matrice des règles contrôlables, lacunes de tests et proposition de configuration/commandes reproductibles. |
| F — Instanciation, cycle de vie et exécution | Vérifier découverte, construction, injection, enregistrement, attachement, démarrage/arrêt, supervision, ownership Scheduler/OpenRC et chemins vivants. | Partiellement audité ; plusieurs compositions et défauts consignés. | Flux de possession et d'exécution démontré pour chaque composition active, relié aux règles et tests correspondants. |
| G — Plan global de correction et d'outillage | Regrouper les écarts confirmés, ordonner par dépendance/risque, définir patchs, contrôles, tests, critères d'acceptation et stratégie de migration ; soumettre au mainteneur. | Non clôturé ; dépend de la consolidation A2 et B–F. | Plan priorisé et validé, comprenant configuration Ruff/Pyright, contrôles de règles, dette existante, séquence de correction et stratégie CI éventuelle. |
| H — Mise à jour coordonnée | Corriger une unité cohérente à la fois ; appliquer les règles, exécuter les contrôles ciblés et globaux convenus, mettre à jour tests et documentation. | La remise en conformité globale n'a pas commencé selon ce plan ; les vagues antérieures restent des preuves locales à réévaluer. | Chaque unité satisfait ses règles applicables, Ruff/Pyright sur son périmètre, tests pertinents et non-régression ; dette restante explicitement suivie. |

### 6.4 Conditions de passage et de clôture

- A2 ne se clôture pas sur la seule base de tests verts : les familles d'échecs
  du périmètre d'audit doivent être classées et les règles qui les gouvernent
  doivent être tracées. Il n'est pas requis de dépouiller tous les documents
  historiques ni toutes les variantes de règles.
- C doit arbitrer les conflits normatifs avant qu'une règle contradictoire soit
  utilisée comme exigence de correction. L'arbitrage EventBus du 2026-12-07
  est acquis : transport cellulaire et observation sur le même bus, Scheduler
  seul détenteur de l'autorité d'orchestration/admission, Cell Lens et
  superviseur passifs.
- D–F enrichissent la même matrice ; ils ne créent pas des inventaires isolés
  qui perdraient le lien avec les directives sources.
- E ne peut annoncer Ruff ou Pyright « actifs » qu'après configuration versionnée
  et exécution réelle. Une baseline d'erreurs n'est pas une validation.
- La cible Pyright stricte s'applique immédiatement au code nouveau ou modifié
  une fois le contrôle intégré ; la dette historique est traitée par périmètres
  documentés, sans neutralisation globale des diagnostics.
- Ruff doit être vérifié en mode contrôle ; aucune validation ne doit réécrire
  silencieusement le dépôt.
- Les contrôles AST/contrats restent réservés aux invariants MissiPy non couverts
  par Ruff/Pyright. Ils doivent avoir des cas positifs et négatifs.
- Les tests de comportement restent indispensables, notamment pour le cycle de
  vie, l'annulation, les flux `yield/asend`, le transport cellulaire,
  les effets de bord et les chemins vivants.
- B à F peuvent avancer en parallèle lorsque les preuves se recoupent, mais
  leurs conclusions et la matrice de règles doivent être consolidées avant G.
- Aucun manager, orchestrateur, registre, bus ou protocole parallèle ne doit
  être introduit pour simplifier les corrections.
- Toute preuve doit préciser s'il s'agit d'une inspection statique, d'un test
  réellement exécuté, d'un résultat rapporté par le mainteneur ou d'une
  hypothèse.
- Aucune correction de code ni changement de configuration d'outillage n'est
  engagé avant validation de G par le mainteneur.

## 7. Journal de progression

### 2026-12-06 — Initialisation

- Référence normative principale confirmée avec le mainteneur.
- Branche et HEAD distant relevés.
- Premiers fichiers de contrat, runtime, loader, launcher, scheduler et tests
  examinés.
- Première tension relevée entre les règles historiques de propriété du cycle
  de vie et le rôle actuellement visible du Launcher.
- Audit historique, inventaire exhaustif du modèle objet et audit de typage/style
  encore ouverts.
- Aucun verdict global de conformité prononcé.

### 2026-12-07 — Recalage du document de reprise

- Le plan directeur A–H a été réécrit comme plan opérationnel de reprise,
  avec état courant et critères de sortie par étape.
- A2 reste ouvert ; les résultats de la suite complète rapportés par le
  mainteneur sont distingués des inspections statiques et des tests réellement
  exécutés par un intervenant.
- La prochaine tranche est la classification context/observability restante,
  puis tools et visualization, avant la consolidation de la matrice A2.
- Les étapes B–F doivent produire une synthèse historique, normative, objet,
  typage/contrats et cycle de vie avant l'établissement du plan G.
- Le document ne réduit plus le travail à la transcription de
  `code_rule.md` : cette référence nourrit l'analyse, tandis que ce document
  conserve l'état, les preuves, les décisions, l'ordre de travail et les
  critères permettant d'aboutir aux corrections coordonnées.
- Aucun code ni test n'a été modifié ou exécuté pendant cette actualisation
  documentaire.


### 2026-12-07 — Intégration des règles et des contrôles qualité au plan

- Le plan A–H a été réorganisé pour faire de la traçabilité des règles un
  livrable transversal obligatoire, de A2 jusqu'à H.
- La matrice relie les principes généraux intégrés et les règles spécialisées
  effectivement mobilisées aux surfaces de code, preuves, contrôles, lacunes
  et critères d'acceptation.
- Les décisions Ruff et Pyright sont reprises dans le déroulé : baseline par
  périmètre, configuration fondée sur les règles, cible Pyright stricte,
  contrôle Ruff sans réécriture, point d'entrée local reproductible, puis
  éventuelle intégration CI.
- L'état distant a été vérifié au HEAD `49fa3090c2cfd0abaf51b7125901f917a4ed0fe0` :
  aucun fichier de configuration Ruff/Pyright à la racine et aucun workflow
  CI actif identifié ; aucune exécution de ces outils n'est revendiquée.
- Aucun code, test ni configuration d'outillage n'a été modifié. Cette
  actualisation porte uniquement sur le document de reprise.



### 2026-12-07 — Première classification du corpus de règles

- Le listing complet de `doc/history/code-rules/` a été réparti en six
  familles disjointes : 152 règles numérotées hors 0287, 41 fichiers 0287,
  17 alignements Phase 6, 21 Phase 7, 22 PART8–PART12 et 2 références
  thématiques ; total vérifié : 255 fichiers.
- Les quatre addenda incorporés à `code_rule.md` ont été identifiés :
  Phase 4.12-r2, Phase 6-r1, Phase 6-r2 et Phase 6-r3.
- Dix sources représentatives ont été lues, puis confrontées aux contrats
  architecturaux courants et à plusieurs règles historiques EventBus.
- L'arbitrage du mainteneur a confirmé la doctrine EventBus actuelle :
  transport cellulaire ciblé/diffusé, réponses corrélées et observation sur
  le même bus ; EventBus n'est ni ordonnanceur ni autorité d'admission ;
  Cell Lens et le superviseur restent passifs. La doctrine générale
  « EventBus principalement observationnel » est abandonnée et classée
  remplacée sur ce point.
- La propriété du cycle de vie Scheduler, le registre des ComponentProxy et
  le catalogue immuable de handlers sont maintenus comme responsabilités
  distinctes à vérifier.
- Ce lot constitue une classification initiale et un échantillonnage ciblé ;
  les 255 fichiers ne sont pas tous dépouillés et aucune règle n'est encore
  déclarée globalement arbitrée.
- Aucun code ni test n'a été modifié ou exécuté.

### 2026-12-07 — Cartographie documentaire comme index de provenance

- Mise à jour documentaire enregistrée dans le commit
  `c2eee07e657baca0ae0c1b7359cbe33b551ada67` ; le HEAD distant a été relu
  après écriture et correspond à ce commit.

- Le périmètre de la matrice a été étendu au-delà de `code_rule.md` et du
  seul répertoire `history/code-rules`.
- Relevé distant de `doc/history/code-rules/` : 255 fichiers Markdown,
  comprenant règles numérotées, variantes et alignements de phases.
- Relevé de `doc/history/architecture/` : 507 fichiers Markdown et
  103 diagrammes DOT ; `doc/architecture/` contient 9 références Markdown
  et `doc/architecture/current/` 6 diagrammes DOT.
- Corpus spécialisés relevés : 8 contrats, 3 documents server, 17 documents
  Markdown de maintenance, 28 changelogs historiques, 148 changelogs
  supplémentaires, 415 manifestes/fichiers associés, 9 runbooks et 2 documents
  opérateur. Ces volumes sont des nombres de fichiers, pas des nombres de règles.
- La section 6.1.1 définit désormais la classification des sources, la
  filiation des directives, les familles architecturales spécialisées et le
  critère de complétude documentaire.
- Les changelogs, manifestes, rapports et diagrammes sont distingués des
  prescriptions : ils servent à établir provenance et preuves, sans être
  automatiquement promus au rang de règles actives.
- Le relevé est un premier inventaire de l'arborescence ; les sous-répertoires
  secondaires et les documents hors corpus principal restent à examiner.
- Aucun code, test ni configuration d'outillage n'a été modifié ou exécuté.


### 2026-12-07 — A2 context/observability : SSE, ingestion et handoff du recorder

Inspection statique ciblée de `cell_snapshot_sse.py`,
`cell_recorded_observation_ingest.py`, `cell_recorder_handoff.py` et de
leurs tests associés, avec consultation des alignements PART10.1 et PART11.1.

- **SSE / PART10.1 :** le convertisseur produit un flux texte renderer-neutral
  à partir du journal local. Aucun serveur, socket, abonnement vivant, chemin
  de commande ou mutation du Scheduler/EventBus n'est introduit. Cette
  frontière correspond à l'alignement spécialisé (`code_rule_review: done`,
  `code_rule_update_required: false`). Écart de validation repéré :
  `format_sse_event()` rejette LF mais pas CR dans `event_name` et
  `event_id`, alors que CR est également un séparateur de ligne SSE. Les
  tests couvrent LF, pas CR.
- **Ingestion enregistrée / PART11.1 :** la source est un fichier local
  d'observations et la destination un journal de snapshots ; le chemin reste
  hors rendu, réseau, API externe et commande runtime. L'alignement spécialisé
  confirme cette portée locale. Défaut potentiel de perte de données confirmé
  par inspection : `ingest_recorded_observation_events_to_cell_journal()`
  sauvegarde le nouvel offset même si l'écriture du journal retourne un
  résultat en erreur ou incomplet. Une reprise peut donc sauter des événements
  qui n'ont pas été persistés.
- **Handoff du recorder :** le chemin de compatibilité relit les événements,
  dérive les snapshots puis vérifie leur relecture. En mode best-effort, les
  erreurs de parsing sont accumulées dans `read_recorded_cell_observation_events()`
  mais jamais retournées ; les erreurs d'ouverture sont également absorbées.
  Le résultat final peut ainsi annoncer `ok = true` malgré des lignes invalides
  ou une source illisible. Le test d'entrée invalide vérifie les compteurs,
  mais pas le statut `ok` ni la conservation des diagnostics.
- **Qualification :** ces constats sont des écarts d'implémentation/validation
  à confirmer par les tests ciblés ; ils ne révèlent pas de contradiction avec
  la doctrine EventBus/Scheduler ni avec les alignements PART10.1/PART11.1.
  Aucun besoin de rouvrir le corpus général de règles n'a été identifié.
- **Preuve et limite :** inspection statique des sources et tests sur la branche
  distante `docs/unification-027x`, HEAD observé
  `1573406f5ce4b2ff7a5f5d3c78f3e87d6c0715f3`. Aucun test n'a été exécuté
  pendant cette inspection ; aucun code ni test n'a été modifié.




### 2026-12-07 — A2 context/observability : indépendance et cycle de vie des abonnements

Inspection statique de `KernelTelemetry`, du `EventRecorder`, de
`CellLensLinuxRuntimeObserver`, du pont `EventBusCellLensLiveBridge`,
des collecteurs Linux et des tests associés.

- **Indépendance de KernelTelemetry :** la communication cellulaire ne dépend
  pas de ce composant. Les tests de requête/réponse EventBus et du pont Cell
  Lens construisent un EventBus sans injecter KernelTelemetry ; le Scheduler
  reçoit la télémétrie comme dépendance optionnelle. KernelTelemetry publie son
  propre état cellulaire sur le bus canonique, sans être le médiateur des
  échanges entre composants. Cette séparation est cohérente avec la doctrine
  du mainteneur.
- **Producteurs matériels et processus :** le collecteur matériel publie des
  cellules CPU/mémoire et marque explicitement la capacité Scheduler comme
  inconnue/non inférée. Le collecteur de processus n'émet aucune cellule en
  l'absence de déclaration explicite d'association ; il n'infère pas un
  composant depuis le nom ou le PID seul. Ces limites correspondent au modèle
  Cell Lens attendu.
- **Observateur Linux et pont Cell Lens :** les deux s'abonnent au même EventBus,
  filtrent leurs propres publications pour éviter une boucle de collecte et
  se désabonnent avant l'arrêt de leur tâche. Le code permet une nouvelle
  souscription après arrêt ; toutefois, les tests consultés couvrent surtout
  un cycle start/stop simple, pas une séquence stop/restart ni l'absence
  d'événements reçus pendant l'arrêt.
- **Défaut de cycle de vie du recorder :** `EventRecorder` s'abonne dans son
  constructeur, mais `stop()` annule uniquement sa tâche et ne désabonne
  jamais sa file de l'EventBus. Après l'arrêt, chaque publication continue
  donc à alimenter une file que plus aucune tâche ne vide. L'accumulation est
  sans borne et un redémarrage reprend une file potentiellement ancienne.
  Les tests vérifient la capture et l'arrêt, mais pas la libération de
  l'abonnement. Écart de cycle de vie confirmé par inspection statique.
- **Qualification normative :** aucune dépendance cachée de la communication
  à KernelTelemetry n'a été trouvée. Le défaut EventRecorder concerne la
  libération d'une souscription d'observation ; il ne remet pas en cause le
  rôle de transport cellulaire de l'EventBus. La revue reste ciblée sur les
  règles et contrats réellement concernés, sans réouvrir le corpus général.
- **Preuves et limites :** inspection des sources et tests présents sur la
  branche `docs/unification-027x`, HEAD
  `bd4a70195baf9a27d11085d68096071470d04dbd`. Aucun test n'a été exécuté
  pendant cette tranche et aucun code n'a été modifié.

### 2026-12-07 — A2 tools : contrats d'acceptation et provenance des surfacesInspection statique ciblée de `accept_controlled_sql_qdrant_projection.py`,`accept_controlled_context_recall_integration.py`, du post-audit`accept_controlled_dev_routeproxy_smoke_post_execution.py` et de leurs
contrats/tests associés.

- **Frontière d'exécution :** les outils 0212 et 0215 lisent un plan, vérifient
  ses invariants et écrivent un artefact d'acceptation. Ils ne réalisent pas
  de lecture/écriture SQL, de requête/écriture Qdrant, d'exécution Scheduler,
  de manipulation RouteProxy/ControlProxy ni d'appel réseau. Les champs
  `execution_allowed_by_0212/0215` signifient donc un déverrouillage de
  l'acceptation contrôlée de phase, pas l'autorisation d'exécuter les opérations
  backend explicitement interdites ; cette distinction doit rester visible
  dans les rapports et leur interprétation.
- **Autorité SQL / projection Qdrant :** les contrats maintiennent SQL comme
  autorité durable, Qdrant comme projection/rappel et `sql_ref` comme clé de
  réhydratation. Aucun backend, bus, scheduler, handler ou chemin d'inférence
  parallèle n'est introduit par ces outils.
- **Validation des surfaces sélectionnées :** `_surface_mapping()` convertit
  `use_before_new_code` avec `bool(...)` avant validation. Une valeur
  mal typée mais truthy (par exemple une chaîne non vide) devient donc
  `True` et peut passer le contrôle strict ultérieur. La validation perd
  l'information sur le type réellement fourni par le plan.
- **Confinement des chemins :** `_audit_selected_surfaces()` refuse les chemins
  absolus et les segments `..`, mais vérifie ensuite seulement
  `(root / path).exists()`. Un chemin relatif traversant un lien symbolique
  vers l'extérieur du dépôt n'est pas rejeté par cette vérification. Il s'agit
  d'une lacune de confinement/provenance à confirmer et à traiter dans le plan
  de correction, pas d'une preuve d'exploitation ou d'un échec de test.
- **Qualification :** ces constats portent sur la robustesse des outils
  d'acceptation et la fiabilité des métadonnées de provenance. Ils ne
  justifient ni un nouveau composant runtime ni une modification de la
  doctrine Scheduler/EventBus. Les sept échecs tools rapportés par le
  mainteneur ne peuvent pas encore être associés individuellement à ces
  constats sans leurs noms et traces exactes.
- **Preuve et limite :** inspection statique des sources et tests présents sur
  `docs/unification-027x`, HEAD vérifié
  `1762400e30285b56d0b328b5542064f1bd0e9e0c`. Aucun test n'a été exécuté
  pendant cette tranche ; aucun code ni test n'a été modifié.



### 2026-12-07 — A2 visualization : projection, santé et placement Cell Lens

Inspection statique de `cell_lens_health.py`, `cell_lens_projection.py`,
`cell_lens_layout.py` et des tests de projection, cycle de vie, santé,
placement et géométrie VisPy.

- **Frontière renderer-neutral :** la projection transforme `CellSnapshot`
  et `CellState` en `CellRenderPoint` sans importer VisPy. Les états
  cellulaires observés conservent leurs identifiants, activité, charge,
  fraîcheur, provenance, capacités, besoins et interactions. Les calculs de
  placement et de santé restent des lectures ; ils ne commandent pas le
  Scheduler et n'ajoutent pas de relation active.
- **Cycle de vie :** les vocabulaires connus des producteurs sont normalisés
  vers les états visuels ; un statut inconnu reste `observed` au lieu d'être
  deviné comme actif ou terminal. Les tests couvrent les principaux alias,
  y compris les phases des handlers Scheduler.
- **Santé :** `estimate_cell_health()` vérifie qu'une durée attendue est
  positive, mais ne rejette pas explicitement les valeurs non finies ni les
  booléens avant conversion. Une durée `NaN` ou infinie peut donc produire
  un score/statut sans signification plutôt qu'une erreur de contrat. Les
  tests consultés couvrent les durées usuelles et personnalisées, pas ces
  valeurs limites.
- **Sélection du dernier état :** `latest_snapshot_by_cell()` remplace chaque
  entrée par la suivante dans l'itérable ; il ne compare pas `observed_at`.
  La notion de « latest » dépend donc de l'ordre d'entrée. Les tests vérifient
  un historique déjà ordonné, sans expliciter cette précondition ni tester
  un historique désordonné.
- **Placement et groupes :** les cellules observées sont regroupées par
  identité de composant, puis réparties en trois groupes d'affichage :
  composants du Scheduler, processus/applications et ressources matérielles.
  Les identités de processus/ressources historiques sont normalisées vers
  leurs collecteurs ; les liens processus-composant restent des relations
  explicites et ne transfèrent pas la propriété de la cellule. Les positions
  sont déterministes et indépendantes de l'arrivée d'autres composants.
- **Déclaration sans cellule :** `cluster_cell_points()` ne peut produire
  une zone qu'à partir de points observés. L'affichage des composants
  simplement déclarés doit donc rester assuré par la voie distincte des
  déclarations architecturales ; il ne faut pas le déduire de cette projection
  ni fabriquer un `CellState` pour les rendre visibles.
- **Qualification :** la séparation entre projection, placement et rendu
  correspond à la frontière passive attendue. Les écarts identifiés concernent
  la validation des paramètres de santé et l'hypothèse implicite d'ordre des
  historiques ; ils ne justifient pas de déplacer une responsabilité dans le
  Scheduler ou d'ajouter un service de visualisation.
- **Preuve et limite :** inspection statique des sources et tests présents sur
  `docs/unification-027x`, HEAD vérifié avant cette tranche
  `1329416529993ad7d23a0d283361fa34dc92fda3`. Aucun test n'a été exécuté
  pendant cette inspection ; aucun code ni test n'a été modifié.




### 2026-12-07 — Consolidation intermédiaire A2 et recalage du HEAD

- Les trois familles hors règles ont maintenant une inspection statique
  consignée : context/observability, tools et visualization. Cette étape ne
  classe pas encore les 23 échecs individuels faute de leurs noms et traces.
- Les constats transversaux actuellement documentés portent sur les contrats
  d'observation et leur immuabilité/validation, la fiabilité des offsets et
  diagnostics, le cycle de vie des abonnements EventBus, la validation et le
  confinement des outils d'acceptation, ainsi que les paramètres de santé et
  l'ordre des historiques Cell Lens.
- La doctrine architecturale reste inchangée : Scheduler seul détient
  l'autorité d'orchestration/admission ; EventBus transporte les messages
  cellulaires ciblés/diffusés, les réponses corrélées et les événements
  observables ; Cell Lens et le superviseur restent passifs.
- Le HEAD de référence avant cette actualisation était
  `24cfd46c3c64ab0e07994ff23447473fcb145ceb`. Cette mise à jour du document
  directeur est enregistrée dans le commit `3b6be0245556dee20fca8724ddc34ee2b1cab5af`
  (blob `d35ebff6f5124b9632ef813e92379271c9d850f0`).
- Aucun test n'a été exécuté et aucun code n'a été modifié. La prochaine
  activité peut consolider B–F en parallèle, mais A2 ne sera clos qu'après
  classification des échecs rapportés et vérifications comportementales
  ciblées.

## 8. Prochaine étape — état de reprise au 2026-12-07

### État consolidé

- Branche de référence : `docs/unification-027x`.
- HEAD documentaire vérifié avant cette actualisation : `2c84ea41e7f4cad91c881f3800c4de84509737bb`.
  Le rapport pytest joint ne contient pas de SHA Git ; il ne permet donc pas
  d'associer avec certitude cette exécution à un commit précis.
- Le présent document reste le fil conducteur de l'audit et de la remise en
  conformité. La cartographie de `doc/` est un index de provenance, non un
  programme de lecture exhaustive.
- `code_rule.md` est intégré par synthèse ; les règles spécialisées sont
  rouvertes seulement lorsqu'un test, un contrat ou un défaut le nécessite.
- Ruff et Pyright sont retenus mais ne sont pas configurés ni intégrés à une CI
  dans les fichiers vérifiés ; aucune exécution de ces outils n'est revendiquée.
- Les consolidations préparatoires B, C, D, E et F sont réalisées. F conserve
  ses réserves sur le déploiement local effectif et les chemins d'échec.
- A2 a franchi une étape importante : les traces détaillées des 23 échecs hors
  `tests/rules` ont été fournies et les 23 identifiants ont été extraits.
  Le rapport joint indique Python 3.14.7, pytest 9.1.1, 1 983 tests collectés,
  23 échecs, 1 960 réussites et 42,73 s. Ces chiffres appartiennent à cette
  exécution ciblée (les quatre répertoires), et remplacent pour ce lot le
  relevé global antérieur de 3 740 réussites / 909 échecs / 1 ignoré, qui
  concernait une autre exécution plus large.
- La répartition exacte du lot est : 6 échecs dans `tests/context/`,
  3 dans `tests/observability/`, 7 dans `tests/tools/` et 7 dans
  `tests/visualization/`. Aucune défaillance n'est attribuée à
  `tests/rules/` dans ce lot ciblé.

### 2026-12-07 — A2 : confrontation des 23 échecs aux traces

**1. Context — 6 échecs**

| Test | Trace observée | Qualification initiale |
|---|---|---|
| `test_active_0289_cell_lens_uses_scheduler_event_bus_and_stops_cleanly` | Le test tente de lire `transport.jsonl`, qui n'existe pas. | Le journal de transport vide n'est pas matérialisé dans ce scénario. Vérifier si le contrat exige un fichier vide ou si le test doit accepter l'absence de transport observé. |
| `test_composition_builds_one_service_with_ten_handlers` | Le runtime expose deux observateurs passifs : `EventBusCellLensLiveBridge` et `CellLensLinuxRuntimeObserver`, alors que le test en attend un. | Divergence entre composition actuelle et cardinalité attendue par le test ; décider si les deux observateurs sont requis dans cette composition ou si l'un est superflu. Ne pas assimiler cette assertion à un problème d'autorité d'orchestration. |
| `test_composition_bridge_observes_cellular_messages_on_the_scheduler_bus` | Le journal `cells.jsonl` est créé, mais le fichier associé `cell-transport.jsonl` manque après publication d'un `CELL_MESSAGE`. | Le flux cellule est observé, mais le journal de transport attendu n'est pas produit dans ce scénario ; vérifier le contrat de projection transport et le type d'événement effectivement publié. |
| `test_handler_lifecycle_sink_streams_cells_on_canonical_event_bus` | `KeyError: zone_id` dans `activity.cell_lens`. | Le test attend une métadonnée de zone absente de la cellule publiée. Écart de contrat entre producteur et test ; vérifier si cette métadonnée appartient au contrat cellulaire ou seulement à la projection d'affichage. |
| `test_adapter_publishes_running_and_completed_cells_on_injected_event_bus` | `KeyError: zone_id` pour la cellule E5. | Même famille : test attend une zone dans les métadonnées publiées ; contrat producteur/projection à réconcilier. |
| `test_projection_publishes_qdrant_activity_on_injected_event_bus` | `KeyError: zone_id` pour la cellule Qdrant. | Même famille : test attend une zone dans les métadonnées publiées ; contrat producteur/projection à réconcilier. |

**2. Observability — 3 échecs**

| Test | Trace observée | Qualification initiale |
|---|---|---|
| `test_linux_hardware_collector_exposes_cpu_and_memory_cell_states` | Les types `hardware.cpu` et `hardware.memory` sont présents, mais tous les `component_id` ne correspondent pas à `collector.COMPONENT_ID`. | Incohérence d'identité dans le contrat des cellules matérielles ou assertion trop stricte ; inspecter les valeurs exactes avant arbitrage. |
| `test_scheduler_starts_and_stops_both_cellular_producers` | `Scheduler.__init__()` rejette le paramètre `operational_interval`. | Le test utilise une signature qui n'est pas celle du Scheduler courant ; déterminer si le test est ancien ou si le constructeur a perdu un paramètre requis. |
| `test_scheduler_cellular_producers_reach_cell_lens_journal` | Même `TypeError` sur `operational_interval`. | Même cause commune que le test précédent ; ne pas compter comme un défaut indépendant. |

**3. Tools — 7 échecs**

| Test | Trace observée | Qualification initiale |
|---|---|---|
| `test_valid_copilot_response_builds_non_authoritative_artifact` | Le processus retourne 0, mais le fichier `advisory.json` attendu n'existe pas. | Décalage entre succès du CLI et artefact attendu par le test, ou chemin de sortie non pris en compte ; vérifier le contrat des variables d'environnement et du mode optionnel. |
| `test_jsonl_cli_response_builds_advisory_artifact` | Le CLI termine en erreur : `invalid_response:ValueError` sur une réponse JSONL `assistant.message`. | Défaut probable d'extraction/validation du format JSONL fourni ; cause directe de l'absence d'artefact dans ce scénario. |
| `test_scripts_build_three_separate_artifacts` | L'artefact `copilot_advisory.json` manque ; stderr indique `invalid_response:ValueError`. | Échec en cascade du traitement Copilot : ne pas traiter le `FileNotFoundError` final comme une troisième cause racine indépendante du rejet de réponse. |
| `test_transport_geometry_only_draws_observed_component_endpoints` | La géométrie contient aussi un segment vers une destination inconnue, avec des coordonnées calculées hors des points observés. | Défaut comportemental : une destination non observée ne doit pas produire d'extrémité de transport. |
| `test_relationship_geometry_uses_only_explicit_visible_references` | La fonction retourne une géométrie vide malgré des références explicites vers une ressource et un composant visibles. | Défaut comportemental de résolution/rendu des relations explicites ; confronter les types de relation et les clés utilisées. |
| `test_process_satellites_require_explicit_component_binding` | `NameError: _unit_hash is not defined`. | Référence à un helper absent ; défaut direct d'implémentation. |
| `test_kernel_node_is_connected_to_its_real_scheduler_components` | Aucune relation de dépendance n'est produite entre le nœud Scheduler et les composants déclarés. | Défaut ou contrat incomplet de la projection des dépendances architecturales ; distinguer ces liens déclaratifs des tunnels de transport actifs. |

**4. Visualization — 7 échecs**

| Test | Trace observée | Qualification initiale |
|---|---|---|
| `test_unbound_process_cells_share_the_process_collector_zone` | Les cellules processus sont groupées dans `applications`, mais leur `component_id` n'est pas normalisé vers `component:linux-process-collector:bareaux`. | Écart de normalisation/identité entre le test et la projection actuelle ; vérifier la doctrine d'identité des processus non liés avant correction. |
| `test_all_observed_cells_are_classified_into_the_three_architecture_groups` | La clé attendue `component:linux-process-collector:bareaux` est absente des groupes. | Même famille de normalisation du collecteur de processus ; cause liée au test précédent. |
| `test_declared_architecture_dependencies_do_not_become_active_tunnels` | Import impossible de `SCHEDULER_RUNTIME_COMPONENT_SPECS` depuis `kernel.scheduler`. | Blocage d'import commun : la constante attendue par l'outil VisPy n'est pas exposée par le module courant. |
| `test_passive_observer_is_not_a_transport_recipient` | Même import impossible. | Même cause commune. |
| `test_only_explicit_process_component_bindings_are_drawn_as_relations` | Même import impossible. | Même cause commune. |
| `test_github_exchange_uses_the_same_observed_transport_geometry` | Même import impossible. | Même cause commune. |
| `test_cell_message_broadcast_draws_only_to_observed_component_cells` | Même import impossible. | Même cause commune. |

**Causes communes et dépendances entre échecs**

- Les cinq échecs `tests/visualization/test_cell_lens_vispy_geometry.py`
  sont bloqués par un seul import absent de `SCHEDULER_RUNTIME_COMPONENT_SPECS`.
- Les deux échecs Scheduler/observability partagent le paramètre
  `operational_interval` rejeté par le constructeur courant.
- Les deux échecs de regroupement des processus partagent la question de
  normalisation vers l'identité du collecteur.
- Les échecs de géométrie relationnelle/transport et les tests d'architecture
  VisPy touchent des projections distinctes ; ne pas les fusionner sans
  inspection supplémentaire.
- Le test de workflow dual-artifact échoue en aval du rejet de réponse Copilot
  observé dans le test 0279.
- Les erreurs de fichier de transport absent ne démontrent pas à elles seules
  une perte de messages : dans un scénario le journal peut être vide, dans
  l'autre il est attendu après un message cellulaire. Les deux contrats
  doivent être vérifiés séparément.

**Portée de la preuve**

Le rapport correspond à une exécution fournie par le mainteneur ; l'assistant
n'a pas exécuté pytest. Les traces prouvent les symptômes et les assertions
qui échouent, mais ne permettent pas toujours de décider si le test est
obsolète ou si le code a régressé. En particulier, les assertions historiques
sur `zone_id`, la cardinalité des observateurs, les identités de processus et
`operational_interval` doivent être confrontées aux contrats actuels avant
toute modification.

### Vérification ciblée — EventRecorder

Inspection du code versionné `src/observability/recorder.py`, du contrat
`src/kernel/event_bus.py` et de
`tests/observability/test_event_recorder.py` :

- `EventRecorder.__init__()` appelle `event_bus.subscribe(None)` et conserve
  la file dans `self._queue`.
- `EventBus.unsubscribe(queue, event_type=None)` existe déjà et retire
  précisément cette file des observateurs généraux.
- `EventRecorder.stop()` annule et joint uniquement sa tâche de lecture ;
  il n'appelle jamais `EventBus.unsubscribe()`.
- Après l'arrêt, la file reste donc abonnée au bus. Les publications
  continuent à l'alimenter sans consommateur ; la file peut croître sans borne.
- `start()` réutilise la même file. Un redémarrage reprend alors une file
  potentiellement ancienne au lieu de repartir d'un abonnement propre.
- Les trois tests actuels couvrent capture, plafonnement et round-trip Scheduler,
  mais aucun ne vérifie le désabonnement, l'absence de réception après arrêt,
  ni stop/restart.

**Qualification : défaut de cycle de vie confirmé par inspection directe du
code**, indépendant des 23 symptômes du lot pytest. La correction devra
réutiliser l'API `EventBus.unsubscribe()` existante ; aucun nouveau mécanisme
ou bus n'est nécessaire. Ajouter des tests ciblés pour vérifier qu'après
`stop()` la file ne reçoit plus de nouveaux événements et que le redémarrage
ne rejoue pas d'anciens messages. Aucun code ni test n'a été modifié ici.

### Prochaine unité de travail

1. **A2 — vérifications ciblées :**
   - traiter le défaut `EventRecorder` confirmé ci-dessus dans le plan G :
     désabonnement effectif à l'arrêt et test stop/restart ;
   - examiner le contrat de matérialisation du journal transport vide et le
     cas où un `CELL_MESSAGE` doit créer une ligne de transport ;
   - réconcilier la présence de `zone_id` dans les cellules publiées avec la
     séparation entre identité cellulaire et groupes de projection Cell Lens ;
   - vérifier l'identité des cellules du collecteur matériel et la signature
     courante de `Scheduler` ;
   - vérifier le contrat de réponse Copilot JSONL et le chemin d'artefact ;
   - qualifier les défauts géométriques VisPy et l'import de la constante
     d'architecture ;
   - trancher si les tests incompatibles avec la doctrine actuelle doivent être
     actualisés, sans affaiblir les contrats actifs.
2. **A2 — clôture :** seulement après ces vérifications, consigner pour chaque
   échec la décision « défaut code », « test à actualiser », « contrat à
   clarifier » ou « environnement/dépendance », avec preuves ciblées. Les
   tests stop/restart et le désabonnement EventRecorder restent prioritaires.
3. **G — plan global :** attendre la clôture A2 ; aucune correction de code,
   test ou configuration d'outillage n'est autorisée avant validation du plan
   ordonné par le mainteneur.
### Discipline de reprise

À chaque nouvelle requête, vérifier le HEAD et les changements distants, relire
la prochaine unité et les décisions déjà consignées, puis actualiser cette
section après le travail réellement effectué. Ne pas recommencer une tranche
sans raison, ne pas annoncer un outil ou un test comme exécuté sans résultat
disponible et ne pas engager de correction hors du plan validé.


### 2026-12-07 — Réorganisation du document directeur de reprise

- Le document est désormais la référence opérationnelle de reprise : il intègre
  par synthèse les principes généraux de `code_rule.md`, les décisions acquises,
  les états d'audit et la prochaine unité de travail.
- La relecture systématique de `code_rule.md` et le dépouillement exhaustif des
  255 fichiers de règles et des autres corpus historiques sont explicitement
  écartés. Les sources spécialisées ne seront rouvertes qu'en cas de besoin
  concret lié à un test, un contrat, un défaut ou un arbitrage.
- La cartographie documentaire est conservée comme index de provenance ; la
  matrice suit les règles effectivement mobilisées, pas chaque document.
- L'arbitrage EventBus du mainteneur est acquis et ne doit plus être présenté
  comme un point ouvert : transport cellulaire et observation sur le même bus,
  sans autorité d'admission ni d'ordonnancement pour EventBus ; Cell Lens et
  superviseur passifs.
- Mise à jour documentaire uniquement ; aucun code, test ou outil n'a été
  modifié ni exécuté.


### 2026-12-07 — B : première reconstitution historique des responsabilités du noyau

Sources rapprochées : historique Git des surfaces initiales, documents
d'architecture 0222/0243/0244/0254–0258/0268, règles 0254–0258 et
0287 r16-r27/r16-r57-r16-r60, puis implémentations actuellement versionnées
de `ComponentProxy`, `Loader`, `Launcher`, `Scheduler`, `Registry`
et `EventBus`.

#### Chronologie documentaire reconstituée

1. **0222 — Scheduler en amont, supervision passive en aval :** le Scheduler
   est déjà posé comme autorité d'orchestration et EventBus comme surface
   canonique de remontée des faits vers la supervision. La formulation
   « observation-only » d'EventBus appartient à cette doctrine historique ;
   elle est remplacée pour le contrat actuel par la décision mainteneur du
   2026-12-07 : messages cellulaires ciblés/diffusés, réponses corrélées et
   observation sur le même bus, sans admission ni ordonnanceur secondaire.
2. **0243–0244 — séparation processus/runtime :** OpenRC supervise le processus
   et le lanceur prépare le Scheduler. Le Scheduler reste l'autorité runtime ;
   le lanceur doit devenir une surface minimale de bootstrap, pas un deuxième
   moteur de cycle de vie.
3. **0254 — pivot explicite vers la propriété Scheduler :** le Scheduler doit
   posséder les composants runtime et leur cycle de vie (validation,
   instanciation, démarrage, santé et arrêt). OpenRC reste propriétaire du
   processus ; le lanceur est limité au bootstrap.
4. **0255–0256 — audit avant adaptation :** les surfaces existantes doivent
   être inventoriées puis réutilisées. Ces étapes interdisent d'ajouter un
   RuntimeManager, un orchestrateur ou un bus parallèle.
5. **0257–0258 — registre puis attachement :** le registre de composants
   runtime est construit à partir de la cartographie existante ; son
   attachement au bootstrap Scheduler est distinct de l'instanciation et du
   démarrage. La règle 0258 précise qu'elle n'implémente pas ces opérations
   et ne modifie pas `Scheduler.run()`.
6. **0287 r16-r27 — séparation des catalogues :** `kernel.Registry` reste
   réservé aux instances actives de `ComponentProxy`. Le catalogue de
   handlers est une valeur de composition immuable, construite explicitement
   au bootstrap ; il ne crée ni instances ni effets de bord.
7. **0287 r16-r57 à r16-r60 — composition installée :** OpenRC possède le
   processus et les ressources externes ; une composition réutilise un seul
   Scheduler canonique injecté et ne construit pas de Scheduler, Dispatcher
   ou EventBus parallèle. Le noyau possède les objets runtime Autodoc, pas les
   démons PostgreSQL, Qdrant ou OpenVINO.

#### Répartition réellement observée dans le code versionné

| Surface | Responsabilité effectivement portée | Limite ou distinction |
|---|---|---|
| `runtime.Loader.load_components()` | Parcourt `src/experts/*.py`, importe les modules et récupère leur attribut `component` s'il s'agit d'un `Component`. | Il découvre et collecte des objets déjà exposés par les modules ; il ne construit pas lui-même les proxies ni le Scheduler. |
| Experts | Exemple vérifié : `src/experts/dummy.py` expose une instance `component` construite au niveau module. | L'import déclenche donc la construction de cette instance experte ; ce n'est pas une fabrique contrôlée par le Scheduler. |
| `ComponentProxy` | Encapsule le composant concret ; initialise, démarre et arrête sa boucle coopérative ; transforme les événements émis en demandes au Scheduler ; fournit le contexte et traite la boîte de réception cellulaire ciblée. | Il porte aujourd'hui une part substantielle du cycle de vie local du composant. Aucun hook générique de délégation d'attributs n'est visible dans la classe consultée. |
| `kernel.Registry` | Stocke une association identité → `ComponentProxy` et expose une copie de la map. | Il ne crée, ne valide, ne démarre ni n'arrête les proxies. Il est distinct du catalogue immuable de handlers. |
| `Launcher` | Construit les objets du noyau, le Scheduler et les dépendances ; charge les composants, construit les proxies, les enregistre, démarre le recorder et la tâche Scheduler, puis appelle `proxy.start()` et `proxy.stop()`. | Son comportement actuel dépasse le bootstrap-only exigé par 0254–0258 : il pilote directement le cycle de vie des proxies. |
| `Scheduler` | Possède la politique d'admission, la file, le dispatch, le contexte et les décisions d'exécution des événements ; `emit()` admet ou refuse et `run()` dépile puis dispatche. | Dans l'implémentation consultée, il reçoit le registre mais ne prend pas en charge l'instanciation, le démarrage ou l'arrêt des `ComponentProxy`. |
| `EventBus` | Transporte les `CELL_MESSAGE` ciblés/diffusés vers les boîtes de réception, expose les publications aux observateurs, et fournit requêtes/réponses corrélées et transfert memfd local. | Il ne décide ni admission, ni priorité, ni sélection de handler, ni orchestration. |

#### Écart architectural à conserver ouvert

Le contrat historique 0254–0258 attribue au Scheduler la propriété du cycle
de vie runtime et limite le Launcher au bootstrap. Le code actuellement
versionné conserve au Launcher une responsabilité active de démarrage et
d'arrêt que ce contrat réserve au Scheduler : le Launcher construit les
proxies et appelle leurs méthodes `start()` et `stop()`. `ComponentProxy`
exécute le cycle de vie local, tandis que le Scheduler reste responsable de
l'admission et du dispatch.

Cet écart est établi par lecture des sources, mais sa qualification finale
nécessite de rapprocher les rapports 0254–0258 et les compositions installées
plus récentes du code réellement utilisé par le service OpenRC. Il ne faut ni
le masquer en affirmant que le Scheduler possède déjà tout le cycle de vie,
ni corriger le code pendant B. Il constitue un point prioritaire pour la
suite de B puis F (possession et cycle de vie).

Autre distinction à maintenir : `ComponentProxy` est le proxy d'une instance
runtime active ; `SchedulerHandlerCatalog` décrit des capacités/handlers
immuables. Ils ne doivent pas être fusionnés dans `kernel.Registry`.

#### Preuves et limites

- Historique Git des six surfaces initiales consulté : les premiers commits
  de `component.py`, `loader.py`, `launcher.py`, `scheduler.py`,
  `registry.py` et `event_bus.py` datent du 2026-06-29 ; les sources
  actuellement examinées sont celles de la branche `docs/unification-027x`.
- Documents et règles historiques consultés de façon ciblée, sans dépouillement
  exhaustif du corpus.
- Inspection statique uniquement : aucun test n'a été exécuté et aucun code
  n'a été modifié.
- Cette première tranche B ne clôt pas la reconstitution : il reste à
  confronter les rapports de phases 0254–0258/0268–0269 et les compositions
  0287 effectivement installées, puis à vérifier les transitions successives
  du modèle `ComponentProxy` et la portée exacte du registre runtime.


### 2026-12-07 — B : complément, évolution vers le runtime typé Scheduler

#### Deux modèles runtime à ne pas fusionner

La lecture des compositions 0287 et du noyau 0289 précise la première tranche B :

1. **Modèle historique `ComponentProxy`** : `Loader` importe les modules experts et récupère leurs instances `component`; `Launcher` enveloppe chacune dans un proxy, remplit `kernel.Registry`, puis appelle directement `start()` et `stop()`. Le proxy possède la boîte de réception cellulaire, le démarrage/arrêt du composant concret et sa boucle coopérative. Le Scheduler reçoit ces proxies via le registre pour le contexte et les décisions d'admission, mais n'en possède pas le cycle de vie dans cette composition.
2. **Modèle de handlers typés 0287** : les capacités sont décrites par `SchedulerHandlerCatalog`, construit explicitement et rendu immuable. La clé de résolution est le triplet exact `command_type + capability_ref + contract_version`; le catalogue associe une classe de handler et son descripteur, sans auto-enregistrement à l'import, instanciation implicite ni cycle de vie. Les fabriques et le cycle d'instance des handlers sont des surfaces distinctes, rattachées au Scheduler.
3. **Runtime installé externally-managed** : les compositions 0287 réutilisent une fondation backend déjà construite et injectée. Les liaisons durables vérifient la réutilisation des mêmes ressources et interdisent de construire un Scheduler, Dispatcher, EventBus ou backend concurrent. Le service OpenRC reçoit le Scheduler canonique et possède le cycle de vie du processus/service ; il ne devient pas un gestionnaire générique des composants métier.
4. **Noyau autonome 0289** : `build_autonomous_scheduler()` compose explicitement EventBus, Dispatcher, PriorityQueue, Registry et Scheduler ; `AutonomousSchedulerOpenRcService` lance, arrête et rejoint la tâche du Scheduler injecté. Cette composition ne charge pas les experts `ComponentProxy`, n'instancie pas de runtime métier externe et ne lance pas de polling opérationnel en arrière-plan.

#### Répartition clarifiée

| Élément | Rôle démontré | Ce qu'il ne faut pas lui attribuer |
|---|---|---|
| `ComponentProxy` | Adaptateur runtime des composants experts historiques ; boucle coopérative, inbox cellulaire, contexte, événements de cycle de vie. | Autorité d'admission ou ordonnanceur. |
| `Loader` | Découverte/import des modules experts et collecte de leurs objets `Component`. | Composition du Scheduler ou propriété du cycle de vie global. |
| `Launcher` historique | Composition du noyau et pilotage direct des proxies. | Bootstrap-only déjà réalisé : le code consulté appelle encore `proxy.start/stop`. |
| `Scheduler` | Admission, politique, file, sélection/dispatch des handlers, orchestration et continuation. | Gestionnaire des démons externes PostgreSQL, Qdrant, OpenVINO ou OpenRC. |
| `Registry` | Map des `ComponentProxy` actifs dans le modèle historique. | Catalogue des handlers ; ces deux mécanismes ont des identités et contrats différents. |
| `SchedulerHandlerCatalog` | Index statique, immuable et explicite des bindings de handlers. | Registre mutable d'instances, fabrique ou ordonnanceur. |
| Service OpenRC | Possession du processus et cycle de vie du Scheduler canonique injecté. | Autorité de politique/admission ou gestionnaire permanent de composants métier. |
| `EventBus` | Transport cellulaire ciblé/diffusé, requêtes/réponses corrélées et observation indépendante sur le même bus. | Admission, priorité, sélection ou dispatch. |

#### Documents historiques à lire avec leur portée

`doc/history/architecture/CURRENT_ARCHITECTURE_STATE_0154.md` conserve une ligne de tableau qui décrit EventBus comme « observation » et reprend une chaîne 0265–0266 observation-only. Cette formulation est une photographie historique de l'ancien prototype, non la doctrine courante. Elle est remplacée par `doc/architecture/KERNEL_AND_SCHEDULER.md`, `doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md` et la décision mainteneur du 2026-12-07. Ne pas recopier cette ligne dans les contrats actuels.

De même, les documents 0254–0258 décrivent une cible de propriété Scheduler et une série d'étapes de registre/attachement ; ils ne prouvent pas à eux seuls que l'ancien `Launcher`/`ComponentProxy` a été entièrement migré. Les implémentations 0287–0289 constituent des compositions plus récentes, mais leurs périmètres diffèrent : handlers typés et runtime externe injecté d'un côté, noyau autonome minimal de l'autre. Il n'existe donc pas un unique cycle de vie interchangeable pour toutes les familles d'objets.

#### Conclusion provisoire B

- La doctrine d'autorité est cohérente : Scheduler décide et orchestre ; EventBus transporte ; les observateurs restent passifs ; OpenRC possède le processus.
- Le dépôt contient plusieurs générations de composition. La présence de `ComponentProxy` et de `Launcher` n'invalide pas les compositions plus récentes, mais interdit d'affirmer que toutes les surfaces ont déjà convergé vers le modèle Scheduler-owned.
- Le point de passage à vérifier en F est la possession effective de chaque objet par composition : experts/proxies historiques, handlers typés, runtime métier externally-managed, ressources backend injectées et service OpenRC.
- Aucun nouveau gestionnaire, registre global ou bus parallèle n'est justifié par cette reconstitution.

Inspection statique ciblée des sources et documents nommés ci-dessus ; aucun test exécuté et aucun code/configuration modifié.
### 2026-12-07 — B : portée réelle des phases 0254–0258 et 0268–0269

#### 0254–0258 : construction d'un modèle déclaratif, pas migration du runtime

Les rapports de phase et les implémentations permettent de préciser la portée de cette séquence :

- **0254** construit un objet descriptif `SchedulerOwnedRuntimeLifecycle`, six spécifications de composants et un validateur. Le module déclare explicitement qu'il n'importe pas de fabriques, n'instancie ni ne démarre de composants, n'appelle pas `Scheduler.run()` et ne publie pas d'événements. Il valide une doctrine de propriété, pas son exécution. Sa valeur `eventbus_observation_only` appartient à la doctrine historique remplacée.
- **0255** est un audit de réutilisation en lecture seule. Son rapport de test décrit les validations attendues, mais ne constitue pas à lui seul une preuve que les composants ont été raccordés au Scheduler ni même que toutes les surfaces ont été intégrées.
- **0256** transforme la recherche en carte de sources filtrée (`src/`, `tools/`, `tests/`). Le résultat identifie des candidats réutilisables ; la sélection de fichiers ne prouve ni leur compatibilité runtime ni leur possession effective.
- **0257** transforme cette carte en registre déclaratif de six surfaces. Le code indique `instantiates_components=False` et `creates_runtime_manager=False`. Les chemins canoniques comprennent aussi des outils CLI de smoke : leur présence dans le registre ne les transforme pas en objets runtime possédés par Scheduler.
- **0258** attache le payload du registre à un objet Scheduler existant et conserve des index de composants, capacités, dépendances et étapes de cycle de vie. Le rapport et la règle interdisent explicitement instanciation, démarrage et modification de `Scheduler.run()`. L'attachement de métadonnées n'implémente donc pas le cycle `validate → instantiate → start → health → stop` annoncé par 0254.

Conclusion : 0254–0258 ont formalisé une cible, audité et sélectionné des surfaces, puis attaché une description à Scheduler. Ils n'ont pas, dans cette séquence, transféré l'instanciation et le démarrage des composants depuis le Launcher historique vers le Scheduler. Toute affirmation de migration réalisée doit être prouvée par une composition ultérieure qui exécute effectivement ce cycle.

#### 0268–0269 : readiness OpenRC et smoke opérateur, pas preuve d'un runtime Scheduler-owned

- **0268** lit quatre rapports et inspecte les métadonnées d'un fichier SQLite ; il génère un rapport de readiness et un script OpenRC sous forme de texte. Le code du CLI n'installe, n'active ni ne démarre le service. Les neuf tests ciblés consignés dans son rapport valident la construction de cette enveloppe, pas un démarrage OpenRC réel.
- **0269** compose les outils 0260–0268 dans un plan déterministe et, en mode `--execute`, les lance comme sous-processus depuis son adaptateur CLI. Le rapport de phase indique dix tests ciblés réussis. Il précise également que cette composition n'appelle pas `rc-service`/`rc-update` et ne modifie pas `Scheduler.run()`.
- Le mode d'exécution de 0269 exige une décision opérateur et une sélection explicite du mode Qdrant démo ou réel. Le chemin documenté de smoke peut utiliser le Qdrant démo ; cela ne prouve pas une composition de production entièrement connectée au backend réel.

Il faut donc distinguer trois niveaux de preuve : **modèle déclaratif** (0254–0258), **readiness/rendering** (0268), **composition de validations par sous-processus** (0269). Aucun de ces niveaux ne suffit seul à établir que le Scheduler canonique instancie, démarre, surveille et arrête les six composants du registre.

#### Conséquence pour la suite B–F

- B peut établir la chronologie normative et les frontières promises, mais doit conserver comme non démontrée la migration effective du cycle de vie historique `Launcher`/`ComponentProxy` vers Scheduler.
- D doit séparer les registres de description/source map des objets réellement instanciés, et distinguer les composants runtime des outils de validation CLI.
- F devra rechercher une composition d'exécution qui possède effectivement chaque objet, et vérifier les transitions start/stop, l'échec partiel, le redémarrage et la libération des ressources. Les seuls rapports 0254–0258/0268–0269 ne peuvent servir de preuve pour ces comportements.
- Les résultats `9 passed` (0268) et `10 passed` (0269) sont ceux consignés dans leurs rapports historiques de construction ; ils ne sont ni une exécution actuelle ni une validation complète du dépôt.

Inspection statique des modèles, règles, rapports de phase et adaptateurs CLI ; aucun test exécuté et aucun code/configuration modifié.

### 2026-12-07 — B : transition effective 0269 → 0287 → 0289

#### 1. 0287 r16-r27 : catalogue des handlers, pas migration des proxies

La lecture de `src/kernel/scheduler_handler_catalog.py`, de la règle
`0287_r16_r27_scheduler_handler_catalog_rule.md` et de son test de règle
confirme une séparation stricte :

- `SchedulerHandlerCatalog` est construit explicitement à partir de classes
  concrètes `SchedulerHandler` ; ses index sont protégés par
  `MappingProxyType` et l'objet est scellé après construction.
- La résolution exige la clé exacte
  `command_type + capability_ref + contract_version`. Les doublons et
  références divergentes sont refusés.
- Le catalogue n'instancie aucun handler, ne lance aucun Scheduler, n'appelle
  aucun Dispatcher, n'ouvre aucune ressource et ne publie aucun événement.
- La règle réserve explicitement `kernel.Registry` aux instances actives de
  `ComponentProxy`. Elle interdit de transformer le catalogue en registre
  global ou en `HandlerManager`.

Ce jalon complète le modèle Scheduler pour les commandes typées et les
capacités exécutables. Il ne transfère pas le cycle de vie des experts
historiques : `ComponentProxy`, `Loader` et `Launcher` restent des
surfaces distinctes dans le code examiné.

#### 2. 0287 r16-r57/r58/r59/r60/r61/r62/r63 : composition métier installée

La séquence 0287 r16-r57 à r16-r63 est d'une autre nature que le noyau
autonome 0289 :

- **r16-r57 — propriétaire OpenRC** : le service reçoit un Scheduler
  canonique et un runtime applicatif déjà composé. Il démarre/arrête le runtime,
  lance `Scheduler.run()`, exécute des ticks bornés et assure l'arrêt/jointure
  coopératifs. Il ne construit ni Scheduler, Dispatcher, EventBus ni backend.
- **r16-r58 — composition installée** : un bundle process-local fournit le
  Scheduler, le store de commandes, la continuation, les fournisseurs de
  réhydratation, les dix handlers, les observations et les fermetures de
  ressources. La composition assemble le cycle borné et le service OpenRC.
  Elle refuse une configuration `tool-bounded`, un Scheduler divergent, un
  catalogue différent des dix handlers attendus ou une fabrique absente.
- **r16-r59 — fondation backend** : elle possède le Scheduler canonique et
  les ressources installées PostgreSQL, Qdrant et OpenVINO/E5, avec les
  fermetures associées. Les adapters suivants doivent réutiliser cette
  fondation, et non ouvrir des backends concurrents.
- **r16-r60 — liaison composants/ports** : la fabrique durable reçoit la
  fondation existante ; la liaison vérifie notamment l'identité Scheduler,
  la révision PostgreSQL, la collection Qdrant et la dimension 384. En cas
  d'absence de fabrique ou de divergence, elle ferme la fondation et échoue.
- **r16-r61 à r16-r63 — ports et composants durables** : les fabriques
  fournissent les stores et fournisseurs typés autour du port PostgreSQL
  partagé et du cœur d'exécution existant. La composition vérifie la
  réutilisation des objets et expose le bundle de composants requis ; elle
  ne crée pas un Scheduler ni une autorité durable parallèle.

La fonction
`compose_github_research_love_externally_managed_service()` reçoit ce bundle,
construit le bootstrap des dix handlers, le step runner, le cycle durable et
le runtime applicatif, puis crée le service r16-r57 autour du Scheduler déjà
fourni. Le bus proposé aux adapters est celui déjà exposé par ce Scheduler.
Les observateurs Cell Lens sont raccordés à ce bus existant et restent passifs.

La frontière d'installation demeure explicite : la fonction
`build_github_research_love_openrc_service_bundle()` charge une fabrique
configurée par environnement. La présence du code et des tests de liaison ne
prouve pas à elle seule que la fabrique de production est configurée et
déployée dans chaque environnement. La composition échoue fermé si elle
manque.

#### 3. 0289 : noyau autonome minimal, composition distincte

`build_autonomous_scheduler()` construit explicitement un Scheduler avec
EventBus, Dispatcher, PriorityQueue, Registry et collecteur matériel.
`AutonomousSchedulerOpenRcService` reçoit ce Scheduler, démarre sa tâche,
attend l'arrêt demandé, appelle `shutdown()` et joint la tâche.

Le test de service 0289 vérifie notamment le démarrage sans services gérés,
l'arrêt propre, l'absence de runtime applicatif géré et l'absence de polling
opérationnel/cellulaire en arrière-plan. L'entrée CLI
`tools/run_autonomous_scheduler_openrc_0289.py` compose en parallèle ce
service avec Cell Lens passif et le watcher d'artefacts Git ; ces tâches
annexes ne deviennent pas des autorités d'orchestration et ne sont pas
possédées par la classe de cycle de vie du Scheduler.

Cette composition est donc un noyau autonome de service, pas le runtime
métier externally-managed de 0287 et pas une migration des composants experts
historiques. Elle ne charge pas `Loader`, ne construit pas les
`ComponentProxy` et ne réalise pas le cycle de vie des experts.

#### 4. Conclusion historique affinée

La transition réellement démontrée est une **coexistence de trois modèles
distincts**, et non un remplacement linéaire :

1. **Experts historiques** : `Loader → ComponentProxy → Registry`, avec
   `Launcher` qui pilote encore directement `start()`/`stop()`.
2. **Runtime applicatif installé 0287** : un Scheduler canonique et ses
   ressources sont fournis par la fondation ; des fabriques injectent les
   ports métier ; la composition construit handlers, runtime borné et service
   OpenRC. Cette voie matérialise une composition Scheduler-centered pour
   cette application, sans démontrer que tous les experts historiques ont été
   migrés.
3. **Noyau autonome 0289** : un Scheduler minimal est construit au bootstrap
   du service, puis possédé par le service OpenRC ; aucun runtime métier
   externally-managed ni proxy expert n'est chargé.

Le point à vérifier en F n'est donc pas « quel nouveau Launcher remplace
l'ancien ? », mais **quelle entrée de service est réellement activée dans
l'installation, quelle fabrique elle charge, et quels objets cette fabrique
transmet au Scheduler canonique**. Pour chaque famille, il faudra établir
l'identité et la propriété effectives, le démarrage/arrêt, l'échec partiel,
le redémarrage et la fermeture des ressources.

Cette tranche B est étayée par lecture statique des modules, règles,
architectures et tests cités ; aucun test n'a été exécuté et aucun code
applicatif n'a été modifié.


#### 5. Entrées OpenRC versionnées : état d'installation réellement démontré

La comparaison des runners et templates OpenRC affine le statut opérationnel
des deux compositions :

- Le runner 0287
  `tools/run_github_research_love_openrc_scheduler_0287.py` exige une
  fabrique `module:function` retournant un
  `GitHubResearchLoveOpenRcServiceBundle`, ainsi qu'un fichier de
  configuration runtime existant. Le template OpenRC exige lui aussi une
  valeur non vide pour `AUTODOC_GITHUB_RESEARCH_OPENRC_SERVICE_FACTORY`.
- Le fichier versionné
  `templates/openrc/conf.d/autodoc-github-research-scheduler` laisse cette
  fabrique vide. L'exemple
  `config/github_research_love_externally_managed_components.example.env`
  propose bien la fabrique de composition r16-r58 et la liaison r16-r60,
  mais laisse également vide
  `AUTODOC_GITHUB_RESEARCH_EXTERNALLY_MANAGED_DURABLE_PORT_FACTORY`,
  en indiquant que les adapters PostgreSQL et les fournisseurs des dix
  handlers restent à raccorder.
- La composition 0287 échoue donc volontairement fermé dans l'état de
  configuration versionné par défaut : son architecture et ses tests de
  contrat existent, mais le dépôt ne fournit pas dans cet exemple une
  fabrique durable de production entièrement configurée. Il ne faut pas
  présenter le runtime 0287 comme activable sans configuration/fabriques
  concrètes hors dépôt.
- À l'inverse, le template
  `templates/openrc/autodoc-scheduler-core` appelle directement
  `tools/run_autonomous_scheduler_openrc_0289.py`. Ce runner construit le
  Scheduler autonome via `build_autonomous_scheduler()`, puis raccorde
  séparément Cell Lens et le watcher Git. Le template ne demande ni fabrique
  applicative ni configuration PostgreSQL/Qdrant/OpenVINO ; il ne dépend que
  de `localmount`.

**Conclusion d'installation :** parmi ces deux entrées, la seule dont le
chemin de lancement est directement complet dans les fichiers versionnés est
le service autonome 0289. La voie 0287 décrit une composition métier plus
riche et correctement bornée, mais reste conditionnée à des fabriques et
paramètres installés explicitement. Cette constatation ne prouve pas quel
service est actuellement activé sur la machine de l'opérateur : cela relève
de l'état local OpenRC, non du dépôt distant.

Cette précision ne change pas la conclusion de coexistence des modèles ; elle
distingue la composition démontrée par le code, la configuration d'exemple
versionnée et l'activation réelle sur une installation.


#### 6. 0287 r16-r24 → r16-r49 : le Scheduler acquiert un cycle de tâches, pas le cycle de vie des composants historiques

La lecture croisée des modules, règles et architectures de r16-r24 à r16-r49
permet de préciser ce qui est réellement nouveau dans 0287.

**Commande durable et admission**

- **r16-r24/r24-r1** remplace le chemin canonique JSONL par une commande
  `GitHubResearchSchedulerCommand` immuable et corrélée. Le handoff fichier
  subsiste uniquement pour compatibilité historique explicite.
- **r16-r25** stocke le graphe de commande normalisé dans PostgreSQL ; les
  objets sont reconstruits en classes typées. Le rejeu strict est idempotent.
- **r16-r26**, avec la restauration r16-r48/r49-r1, fait réclamer atomiquement
  une commande pending par le Scheduler canonique déjà actif. Le store ne
  choisit pas de Scheduler et ne le démarre pas.
- **r16-r27** résout un contrat de handler exact dans le catalogue immuable.

**Tâches et exécution**

- **r16-r28** définit les tâches, tentatives, résultats, échecs et transitions
  typés. Une tâche est une unité exécutable d'une commande, pas un composant
  résident.
- **r16-r29** définit le graphe, les dépendances, barrières, branches et plans
  purs de readiness.
- **r16-r30** calcule les admissions, budgets, échéances, priorités effectives,
  ressources proposées et reprises. Le calcul seul n'applique aucune décision.
- **r16-r31** applique l'admission dans une transaction durable et produit un
  ticket de lancement. Il ne crée ni n'exécute le handler.
- **r16-r32** crée une instance concrète depuis ce ticket commité, puis
  l'arme avec un contexte et une deadline. La fabrique est injectée et
  explicite ; les notices CREATED/STARTED ne sont émises qu'après les faits
  correspondants.
- **r16-r33** exécute une fois le handler de la tentative, sous deadline et
  annulation, classe les issues, projette le résultat, tente toujours la
  fermeture et produit un résultat typé. La persistance terminale appartient
  à la transaction suivante.
- **r16-r33-r1** fournit la frontière transactionnelle de commit de l'issue.
- **r16-r34/r35** relit PostgreSQL, reconstruit le graphe, promeut les
  dépendances et exécute un tick borné en réutilisant le step runner. Le
  Scheduler choisit la tâche suivante ; les handlers ne créent pas leurs
  successeurs.

Ce chemin constitue une capacité effective de cycle de vie **des instances de
handlers** : création, armement, exécution, fermeture, commit de l'issue.
Chaque instance correspond à une tentative et n'est pas le composant expert
résident de l'ancien modèle `ComponentProxy`.

**Bootstrap, propriété et raccordement**

- **r16-r36/r38** compose explicitement le graphe de recherche et le bootstrap
  des handlers, en réutilisant le Scheduler et les contrats existants.
- **r16-r42** sépare le propriétaire d'un Scheduler `tool-bounded` du
  propriétaire `externally-managed`. Le premier peut lancer puis arrêter le
  même Scheduler injecté uniquement s'il était arrêté ; le second ne peut
  jamais le démarrer ou l'arrêter depuis l'adaptateur d'outil.
- **r16-r43** raccorde une demande de route autorisée au ControlProxy existant
  via Dispatcher/Scheduler existants. L'adaptateur ne décide ni admission,
  ni sécurité, ni priorité et ne crée aucun runtime de remplacement.
- **r16-r48/r49** ajoute le runtime applicatif externe : claim d'une commande
  PostgreSQL, cycle borné, dix handlers du bootstrap, commits métier, puis
  projection des notices temporelles. Les notices sont aussi publiées en
  cellules `CELL_MESSAGE` sur l'EventBus canonique ; leur stockage
  observationnel ne réécrit pas le résultat métier.
- **r16-r57/r58** place ce runtime derrière son service OpenRC et sa
  composition installée, comme décrit plus haut.

**Limite essentielle de cette évolution**

Le Scheduler a donc bien acquis une autorité d'admission et d'exécution sur un
graphe durable de tâches et sur les instances de handlers correspondantes.
Cela ne démontre pas qu'il instancie, démarre, surveille ou arrête les
composants métier historiques `ComponentProxy`. Les fabriques de handlers
créent des objets d'exécution temporaires par tentative ; elles ne sont pas
les fabriques de composants résidents des phases 0254-0258.

Le raccordement ControlProxy r16-r43 est une intégration ciblée d'une capacité
de route dans le Scheduler existant, non une migration générale du cycle de
vie des composants. De même, le runtime 0287 r16-r48/r49 est une composition
applicative dédiée au flux de recherche GitHub, non la preuve d'une
convergence de toutes les surfaces métier historiques.

**Conclusion B mise à jour :** il existe une évolution réelle et substantielle
du Scheduler entre 0269 et 0287 : un modèle de commande durable, un graphe de
tâches, l'admission, l'exécution bornée des handlers et la continuation
PostgreSQL. Cette évolution coexiste avec le noyau autonome 0289 et avec les
anciens chemins `Loader/ComponentProxy/Launcher`. La migration du cycle de
vie des composants résidents reste à démontrer séparément.

Cette tranche est fondée sur l'inspection statique des sources, règles,
architectures et tests existants ; les tests n'ont pas été réexécutés.

#### 7. Sous-séquence 0287 r7-r15 : runtime CLI tool-bounded, distinct de l'OpenRC r16-r57

La chronologie 0287 comporte aussi une composition antérieure du laboratoire
« amour » qu'il ne faut pas confondre avec la composition installée r16-r58 :

- **r7-r15-r3-r1/r2** introduit une fabrique de runtime installé et une
  configuration manuelle des backends. Le provider vérifie/retourne des ports
  canoniques déjà composés ; il ne crée pas les services backend.
- **r7-r15-r3-r3** définit une lease process-local pour les ressources
  construites dans le processus CLI. Les hooks de fermeture sont exécutés en
  ordre inverse de l'acquisition. En mode `externally-managed`, la CLI emprunte
  les ports sans effet de cycle de vie Scheduler ; en mode `tool-bounded`,
  elle démarre et arrête le Scheduler injecté, puis ferme les ressources de la
  lease.
- **r7-r15-r3-r5** est un audit de réutilisation : il identifie les adaptateurs
  PostgreSQL, E5 et Qdrant encore manquants à cette étape. Il interdit un
  second Scheduler ou un gestionnaire de laboratoire.
- **r7-r15-r3-r14** décrit un smoke local complet avec deux spécialistes,
  projection SQL/E5/Qdrant, rappel et prévisualisation de publication. La
  publication distante n'est pas activée par cette composition.
- **r7-r15-r3-r15** fournit le composer concret `tool-bounded` : il construit
  exactement une pile Scheduler canonique dans le processus CLI, avec
  EventBus, Dispatcher, PriorityQueue et Registry, ouvre les ressources
  installées, et retourne une lease qui possède les fermetures backend. Le
  runner CLI est propriétaire du démarrage/arrêt de ce Scheduler pendant
  l'invocation.

Cette branche r7-r15 correspond donc à un **runtime d'outil borné à une
invocation**, non à un service OpenRC persistant. Elle construit une pile
Scheduler unique locale au processus, mais ne démontre pas le transfert du
cycle de vie des composants experts historiques vers Scheduler.

La branche r16-r57/r58 prend une autre voie : elle reçoit un Scheduler déjà
possédé par la composition installée et laisse OpenRC posséder son processus
et son cycle de vie. Le mode `tool-bounded` et le mode
`externally-managed` sont des contrats de propriété alternatifs, pas deux
Scheduler simultanés dans un même runtime.

Le provider manuel r7-r15 conserve un emplacement process-local pour enregistrer
les ports canoniques ; il ne s'agit pas du `kernel.Registry` de
`ComponentProxy` ni du `SchedulerHandlerCatalog`. Cette différence
d'identité et de portée devra être conservée dans l'inventaire D, sans
assimiler tous les objets nommés « registry » ou « provider » à une autorité
d'orchestration.

**Chronologie B consolidée :** 0287 a d'abord fourni un runtime CLI borné
pour les compositions live locales, puis un modèle de commandes/tâches
durables et une voie OpenRC externally-managed dédiée à la recherche GitHub.
0289 reste le noyau autonome distinct. Aucune de ces étapes ne suffit à
démontrer la migration générale des composants résidents historiques.

## C — Réconciliation normative (première consolidation)

**Périmètre.** Cette étape confronte les exigences historiques qui touchent
l'autorité Scheduler, le registre runtime, le catalogue des handlers, les
adaptateurs de commande et les services OpenRC aux comportements et décisions
déjà établis dans B. Elle ne constitue pas une validation complète du code :
les conclusions de comportement s'appuient sur les inspections statiques
documentées et les contrats/tests présents, pas sur une nouvelle exécution.

### C.1 Matrice de réconciliation

| Source / exigence | Portée exacte | Preuve actuelle | Statut normatif |
|---|---|---|---|
| 0254 — Scheduler propriétaire du cycle de vie des composants runtime | Cible générale : bootstrap par launcher, instanciation et gestion des composants résidents par Scheduler ; aucun orchestrateur parallèle | Le modèle historique Loader/ComponentProxy/Launcher subsiste ; 0257–0258 ne font qu'attacher des métadonnées ; 0287 acquiert un cycle d'exécution des handlers de tâches, non celui des proxies résidents ; 0289 démarre un noyau sans composants métier | **Non démontré comme migration générale**. La cible reste pertinente, mais ne doit pas être déclarée réalisée sur la seule base des tâches 0287 |
| 0255–0256 — réutilisation et cartographie des surfaces | Audit et sélection des composants existants, sans création d'un runtime parallèle | B a identifié plusieurs compositions et leurs responsabilités distinctes | **Aligné comme méthode d'audit** ; ne constitue pas une preuve d'instanciation ou de possession effective |
| 0257 — registre descriptif des composants | Déclaration/sélection des surfaces ; interdit instanciation et exécution dans cette étape | Registre de six surfaces, explicitement descriptif ; aucune création/démarrage | **Aligné dans sa portée**. Ne pas le confondre avec un registre d'instances vivantes |
| 0258 — attachement au bootstrap Scheduler | Attachement des métadonnées validées ; pas d'instanciation, de démarrage, ni de modification de Scheduler.run ; pas de démarrage des démons backend | Attachement du payload au Scheduler existant, sans implémenter validate → instantiate → start → health → stop | **Aligné dans sa portée**, mais insuffisant pour satisfaire seul la cible 0254 |
| 0287 r16-r27 — SchedulerHandlerCatalog | Catalogue immuable de classes de handlers et résolution exacte | Construction explicite, index scellés, clé command_type + capability_ref + contract_version ; aucun effet de bord | **Aligné**. Le catalogue n'est ni un runtime manager ni un registre de composants |
| 0287 r16-r28 à r16-r35 — cycle de tâche | Admission durable, création et exécution d'une instance de handler par tentative, fermeture et commit | Cycle borné Scheduler avec état durable PostgreSQL et handlers temporaires | **Aligné pour les tâches/handlers** ; ne prouve pas le cycle de vie des composants résidents |
| 0287 r16-r42 — propriété tool-bounded / externally-managed | En mode tool-bounded, l'adaptateur possède temporairement le Scheduler injecté arrêté ; en externally-managed, il ne démarre ni n'arrête le Scheduler | Deux contrats de propriété alternatifs, sans second Scheduler | **Aligné et distinct**. Ce n'est pas une contradiction avec le service OpenRC |
| 0287 r16-r43 — adaptateur ControlProxy | Raccordement d'une commande de route déjà autorisée au ControlProxy via Scheduler/Dispatcher canoniques ; aucune décision d'admission/sécurité/priorité dans l'adaptateur | Intégration ciblée, sans création de runtime ni transfert général du cycle de vie | **Aligné localement** ; ne démontre pas la migration des composants métier |
| 0287 r16-r48/r49 — runtime applicatif durable | Claim PostgreSQL, cycle de tâches borné, handlers catalogués et notices publiées sur EventBus canonique | Composition applicative dédiée, Scheduler déjà actif, persistance métier distincte des observations | **Aligné pour cette application** ; convergence globale non démontrée |
| 0287 r16-r57/r58 — service OpenRC installé | OpenRC possède le processus et l'arrêt ; la composition réutilise le Scheduler canonique et les ressources injectées | Service externally-managed, bundle process-local, arrêt coopératif et fermeture ordonnée ; fabrique durable de production laissée à configurer dans l'exemple versionné | **Aligné architecturalement ; déploiement conditionnel**. La présence du code ne prouve pas l'activation réelle ni la configuration locale |
| 0289 — noyau autonome | Construction explicite d'un Scheduler minimal au bootstrap, service OpenRC propriétaire de sa tâche | Runner et template versionnés directement complets pour le noyau autonome ; pas de runtime métier ni de proxies historiques | **Aligné pour le noyau autonome** ; voie distincte de 0287 externally-managed |

### C.2 Réconciliation des termes et des registres

Les noms voisins ne désignent pas la même autorité et ne doivent pas être
fusionnés dans l'inventaire D :

- `kernel.Registry` : registre historique des instances actives
  `ComponentProxy`.
- `SchedulerHandlerCatalog` : catalogue immuable de classes de handlers,
  construit explicitement ; il résout un contrat, mais ne possède pas leur
  cycle d'exécution.
- Le registre 0257 : payload déclaratif de surfaces runtime, sans
  instanciation ni exécution.
- Le provider manuel du runtime CLI 0287 r7-r15 : emplacement process-local
  pour réutiliser des ports canoniques déjà composés ; il ne remplace aucun
  des trois objets précédents.

De même, un handler créé pour une tentative de tâche n'est pas un composant
résident. Une tâche durable, un handler temporaire, un composant métier
résident, un Scheduler et un processus de service ont des identités et des
cycles de vie distincts.

### C.3 Contradictions historiques résolues et limites restantes

1. **EventBus.** Les formulations 0254–0258 et certains contrats 0287 qui
   décrivaient EventBus comme observation-only sont remplacées, pour le
   contrat global actuel, par la décision du mainteneur du 2026-12-07 :
   messages ciblés et diffusés, réponses corrélées et observation partagent le
   même bus canonique. EventBus n'assure ni admission, ni priorité, ni
   sélection de handlers, ni scheduling, ni exécution. Cell Lens et le
   superviseur restent passifs. Il n'y a donc pas de conflit à rouvrir ; les
   formulations historiques sont conservées uniquement pour leur provenance.
2. **Cycle de vie.** Le cycle de vie des handlers 0287 n'annule pas et ne
   satisfait pas automatiquement la cible de propriété des composants
   résidents 0254. La migration Loader/ComponentProxy/Launcher reste à
   démontrer par une composition runtime réelle.
3. **Propriété du Scheduler.** Les modes tool-bounded et externally-managed
   sont des contrats alternatifs adaptés à deux frontières différentes :
   invocation CLI bornée et service persistant. Le noyau autonome 0289 est une
   troisième composition minimale. Leur coexistence n'implique pas plusieurs
   Scheduler concurrents dans une même composition.
4. **OpenRC.** OpenRC possède le processus et son démarrage/arrêt/redémarrage ;
   il ne prend pas les décisions métier et ne devient pas un gestionnaire
   permanent des composants. Les ressources backend sont injectées et fermées
   par la composition qui en détient la lease ou le bundle.
5. **Installation.** Le chemin 0289 est directement représenté par les
   fichiers versionnés. Le chemin applicatif 0287 reste conditionné à des
   fabriques/configurations explicites. L'état local réel d'activation OpenRC
   n'est pas déductible du dépôt distant.

### C.4 Conséquences pour les étapes suivantes

- **D — modèle objet et flux :** séparer explicitement composants résidents,
  proxies, handlers temporaires, commandes/tâches durables, catalogues,
  registres descriptifs, providers de ports, Scheduler et service OpenRC.
- **E — contrats et qualité :** vérifier les contrats d'identité, d'immuabilité,
  de résolution exacte, de corrélation, de fermeture et de frontière
  transactionnelle sans dupliquer les tests déjà spécialisés.
- **F — instanciation et cycle de vie :** identifier l'entrée réellement
  activée, la fabrique chargée, les objets transmis au Scheduler canonique,
  puis vérifier les démarrages, arrêts, échecs partiels, redémarrages et
  fermetures. La migration 0254 ne pourra être déclarée accomplie qu'avec ces
  preuves sur les composants résidents.
- **A2 reste ouvert :** les 23 échecs hors tests/rules doivent toujours être
  confrontés à leurs traces individuelles. Cette réconciliation normative ne
  les classe pas et ne clôt pas l'audit transversal.

**Bilan C (première consolidation) :** les règles de registre, de catalogue,
d'adaptateur et de service sont cohérentes dès lors que leur portée est
respectée. Les principaux faux conflits proviennent de l'assimilation de
plusieurs registres ou cycles de vie. La cible 0254 demeure le seul point
architectural majeur non démontré : le transfert effectif du cycle de vie des
composants résidents vers Scheduler. Aucun code applicatif ni test n'a été
modifié ou exécuté pendant cette étape.


## D — Inventaire du modèle objet et des flux (première consolidation)

**Méthode.** Inventaire ciblé des implémentations canoniques actuellement
présentes dans `src/kernel/`, `src/runtime/` et les compositions 0287–0289.
Il distingue la nature des objets, leur autorité, leur durée de vie et les
frontières de transport. Il ne prétend pas décrire l'état d'un processus déjà
installé ou actif sur la machine.

### D.1 Objets du noyau et composition historique

| Objet | Nature / identité | Responsabilité effective | Possession et durée de vie |
|---|---|---|---|
| `Component` concret (`experts/*.py`) | Composant métier résident | Initialise ses dépendances, expose contexte et boucle coopérative `tick()`, peut traiter `on_cell_message()` | Instance chargée par le Loader ; durée de vie du runtime historique |
| `Loader.load_components()` | Chargeur/bootstrap | Importe les modules experts et récupère leur attribut `component` s'il respecte le contrat | Ne possède pas le cycle d'exécution après chargement |
| `ComponentProxy` | Adaptateur runtime d'un composant concret | Isole le composant, possède inbox cellulaire, initialise le composant, exécute sa boucle `tick()`, traduit événements en demandes Scheduler et expose contexte/statistiques | Construit par Launcher ; démarre et arrête le composant concret dans la composition historique |
| `kernel.Registry` | Index des proxies actifs | Associe nom de composant à `ComponentProxy` ; fournit les proxies au contexte et aux décisions de politique | Créé au bootstrap ; ne construit pas les proxies |
| `Launcher` | Composition historique du kernel | Construit EventBus, Dispatcher, PriorityQueue, Registry, Scheduler et services associés ; charge, proxyfie, enregistre, démarre et arrête les composants | Possède le bootstrap et, historiquement, le cycle de vie des proxies |
| `Scheduler` | Autorité d'orchestration du kernel | Applique politique d'admission, place les événements dans PriorityQueue, dépile, publie, délègue au Dispatcher, gère contexte et arrêt | Boucle coopérative du processus ; ne construit pas les composants experts dans cette composition |
| `Dispatcher` | Routeur d'événements | Associe un type d'événement à un handler et invoque celui-ci | Objet composé par Launcher ou bootstrap autonome ; pas autorité d'admission |
| `PriorityQueue` | File d'ordonnancement | Conserve les événements admis selon leur priorité | Composant du Scheduler ; ne décide pas des politiques |
| `LifecycleManager` | Registre de handlers de cycle de vie | Enregistre les handlers LOAD/START/STOP/ERROR dans Dispatcher | Composition historique ; ne doit pas être confondu avec le cycle de vie des composants |
| `KernelTelemetry` / `EventRecorder` | Composants d'information et d'observation | Mesures d'exécution et capture d'événements | Ne deviennent pas autorités d'orchestration ; le défaut EventRecorder de désabonnement reste suivi en A2 |

La composition historique observée dans `Launcher.boot()` est :

```text
Launcher
  ├─ construit EventBus / Dispatcher / PriorityQueue / Registry / Scheduler
  ├─ Loader → Component concret
  ├─ Component concret → ComponentProxy
  ├─ Registry[name] = ComponentProxy
  ├─ démarre Scheduler.run()
  └─ démarre chaque ComponentProxy → initialize() → tick()
```

Cette implémentation confirme la séparation entre le Scheduler qui ordonne
les événements et le Launcher historique qui démarre/arrête les proxies.
Elle ne satisfait donc pas, à elle seule, la cible de transfert général du
cycle de vie 0254.

### D.2 Transport cellulaire canonique

`EventBus` porte deux surfaces sur la même infrastructure :

- **Observation :** abonnements génériques par type d'événement ou tous
  événements ; `publish()` remet une copie aux observateurs.
- **Transport cellulaire :** abonnements nommés par identité de composant ;
  seuls les événements `CELL_MESSAGE` sont remis aux cellules destinataires.
  Une destination ciblée reçoit le message ; `*`, `all` ou `broadcast`
  diffuse aux cellules abonnées sauf la source.
- **Réponse corrélée :** un message peut porter un `Request` ; le composant
  destinataire répond par `EventBus.reply()`, qui conserve la corrélation.
  Une requête cellulaire sans handler Dispatcher attend la réponse du
  destinataire, ou expire.
- **Blocs volumineux :** un `CELL_MESSAGE` peut transporter des références
  `DataHandle` et des duplications locales de blocs memfd par destinataire.
  Le bus conserve les références FD jusqu'à attachement ou annulation, puis
  ferme ses propres duplications. Ce chemin est un transport de données
  volumineuses, pas le transport ordinaire de chaque événement.

Flux logique :

```text
Producteur / ComponentProxy / Scheduler
                 │
                 ▼
          EventBus.publish
             ┌───┴────────────┐
             ▼                ▼
      Observateurs       Cellule ciblée
      passifs            ou diffusion
                              │
                              ▼
                       on_cell_message()
                              │
                              ▼
                       EventBus.reply()
                       (corrélation)
```

Le Scheduler conserve l'admission, la sélection de priorité, le dépilage et
l'appel au Dispatcher. EventBus ne fait aucune de ces opérations. Les
observateurs Cell Lens et superviseur ne commandent pas le runtime. Les
publications de cellules d'état restent sur ce même bus : aucun canal
d'observation concurrent n'est requis.

### D.3 Objets des tâches durables 0287

| Objet | Nature | Fonction / frontière |
|---|---|---|
| `SchedulerCommand` et variantes typées | Commande durable racine | Porte référence, schéma, date, priorité et, selon variante, preuve d'autorisation/corrélation/budget |
| `SchedulerTask` | Unité de travail durable | Porte état, dépendances, références de commande, capacité, budget et politique de tentative |
| `SchedulerTaskDependency` | Arête typée du graphe | Exprime une dépendance et sa condition de satisfaction ; ne déclenche pas l'exécution |
| `SchedulerTaskTransition` / tentative | Historique d'état | Rend les transitions et tentatives explicites, versionnées et vérifiables |
| Graphe durable / snapshot de continuation | Vue reconstruite | Relit l'état persistant PostgreSQL pour fournir le graphe au Scheduler |
| Admission / launch transaction | Frontière de décision et de commit | Le Scheduler décide l'admission ; la transaction durable applique l'admission et produit le ticket de lancement |
| `SchedulerHandlerCatalog` | Catalogue statique immuable | Résout exactement classe de commande, capacité et version de contrat ; ne crée pas d'instance |
| `SchedulerHandlerFactory` / lifecycle service | Fabrique et cycle d'instance temporaire | Crée et arme le handler correspondant à une tentative |
| `SchedulerHandlerExecutionService` | Exécuteur borné | Exécute sous deadline/annulation, classe le résultat, ferme l'instance et produit l'outcome |
| Transaction de completion | Frontière terminale durable | Commit le résultat/état terminal après exécution |
| Step runner applicatif 0287 | Adaptateur de pipeline | Reçoit un snapshot et une tâche déjà sélectionnée ; orchestre les services typés de lancement, cycle handler, exécution et commit sans sélectionner lui-même la prochaine tâche |

Flux d'une tâche :

```text
PostgreSQL (commandes + graphe + états)
          │ réhydratation
          ▼
Scheduler canonique
  ├─ sélection / admission / claim atomique
  ├─ résolution exacte via SchedulerHandlerCatalog
  ├─ transaction de lancement
  ├─ fabrique → instance temporaire de handler
  ├─ exécution bornée / outcome / fermeture
  └─ transaction terminale → PostgreSQL
```

Une tâche peut survivre à un redémarrage parce que son état est durable.
Une instance de handler correspond à une tentative d'exécution et est fermée
à la fin de celle-ci. Ni la tâche ni le handler temporaire ne sont un
composant résident du kernel.

PostgreSQL demeure l'autorité durable. Qdrant est projection/rappel ; le port
OpenVINO/E5 produit les embeddings. Le provider manuel CLI renvoie les ports
canoniques déjà composés et validés ; il ne crée ni Scheduler, ni backend, ni
autorité durable.

### D.4 Trois frontières de possession du Scheduler

| Composition | Qui construit le Scheduler ? | Qui possède son cycle de vie ? | Portée |
|---|---|---|---|
| Historique Launcher | Launcher | Launcher démarre et arrête Scheduler et proxies | Kernel historique avec composants experts |
| 0287 `tool-bounded` | Fabrique de composition CLI construit une pile canonique unique | Adaptateur outil démarre/arrête exactement le Scheduler injecté s'il était arrêté, puis rejoint sa tâche | Invocation locale bornée ; ferme ensuite la lease de ressources |
| 0287 `externally-managed` | Fondation/fabrique applicative fournit Scheduler et ports | Service OpenRC démarre/arrête Scheduler injecté ; bundle ferme les backends après arrêt | Runtime applicatif durable spécialisé |
| 0289 autonome | `build_autonomous_scheduler()` construit EventBus, Dispatcher, PriorityQueue, Registry et Scheduler | `AutonomousSchedulerOpenRcService` démarre/arrête et rejoint la tâche Scheduler | Noyau minimal, sans runtime métier ni services gérés requis |
Dans la voie 0287 externally-managed, le service démarre le runtime applicatifcomposé, puis la tâche Scheduler ; les ticks bornés sont délégués au runtime
déjà préparé. À l'arrêt, il demande l'arrêt du Scheduler, rejoint sa tâche,puis arrête le runtime ; le bundle ferme les backends en ordre inverse.
Dans 0289, le service ne démarre aucun runtime métier et le noyau autonomepeut fonctionner sans PostgreSQL, Qdrant ou OpenVINO.
### D.5 Objets qui ne doivent pas être confondus

- Un **composant résident** possède une identité métier et peut avoir une
  boucle coopérative et une inbox cellulaire.
- Un **ComponentProxy** est l'enveloppe d'isolation/lifecycle du composant
  historique ; ce n'est pas le handler d'une tâche.
- Un **handler Scheduler** est une classe cataloguée, instanciée pour une
  tentative de tâche puis fermée.
- Une **commande** décrit le travail demandé ; une **tâche** est une unité
  exécutable durable dans un graphe ; une **tentative** est une exécution
  concrète.
- Un **registre** peut indexer des proxies actifs ; un **catalogue** résout
  des classes/contrats ; un **registre déclaratif** décrit des surfaces ; un
  **provider** retourne des ports déjà composés. Le mot seul ne détermine
  jamais l'autorité.
- Le **Scheduler** décide et orchestre ; **Dispatcher** route ; **EventBus**
  transporte et expose ; **PriorityQueue** ordonne les événements admis ;
  **OpenRC** possède le processus.
- **Cell Lens** projette des observations. Ses groupes d'affichage (composants
  Scheduler, processus/apps, ressources matérielles) ne sont pas trois
  runtimes indépendants et ne prouvent pas à eux seuls des liens actifs.

### D.6 Lacunes de preuve et suite

1. La composition Launcher historique est directement visible dans le code ;
   elle prouve que le cycle de vie des proxies est encore porté par Launcher
   dans cette voie.
2. Les contrats et services 0287 prouvent le cycle des tâches et handlers,
   pas le transfert du cycle de vie des composants résidents.
3. Les sources 0287 et 0289 décrivent des compositions différentes. La
   présence d'un runner ou d'un template ne prouve pas lequel est activé
   localement, ni quelle fabrique est effectivement chargée.
4. L'inventaire déclaratif 0257 et son attachement 0258 ne créent pas des
   instances. L'affichage « déclaré / instancié / en fonctionnement » doit
   conserver trois preuves distinctes ; une déclaration ne doit jamais être
   convertie en état vivant supposé.
5. Les flux processus/matériel vers Cell Lens sont des observations de
   producteurs/collecteurs ; ils ne sont pas automatiquement des tunnels
   d'exécution Scheduler. Les liens de transport EventBus doivent être
   distingués des relations de dépendance déclarées et des échanges memfd.
6. La fermeture complète des ressources et le comportement en échec partiel
   restent à vérifier dans F sur les chemins de lancement réellement utilisés.
7. Le défaut de désabonnement EventRecorder reste une lacune A2 indépendante
   du transport cellulaire de EventBus.

**Bilan D (première consolidation) :** le modèle objet et les flux peuvent
être décrits sans introduire de nouvelle autorité. Le noyau historique,
le pipeline de tâches 0287 et le service autonome 0289 ont des frontières de
possession différentes. Le transfert général des composants résidents vers
Scheduler n'est pas démontré ; l'état d'installation réel reste une question
de F. Aucun code applicatif ni test n'a été modifié ou exécuté pendant cette
étape.


## E — Contrats, typage et qualité automatisée (première consolidation)

**Périmètre et méthode.** Inspection statique ciblée des contrats d'événements
et de données, du transport EventBus, du catalogue et du cycle de vie des
handlers 0287, du modèle/graphe de tâches, des tests associés et des fichiers
de configuration de qualité. Cette étape vérifie la forme des contrats et
leurs validations visibles ; elle ne constitue ni une exécution de Pyright ou
Ruff, ni une nouvelle exécution de pytest.

### E.1 Matrice des contrats structurants

| Surface | Invariants effectivement encodés | Preuves de test repérées | Limites / suite |
|---|---|---|---|
| `Event` / `Request` | `Event` est une dataclass gelée ; les références `DataHandle` sont normalisées en tuple et leur type est vérifié ; `Request` porte un canal Future optionnel et un délai | `tests/kernel/test_event_and_dispatcher.py` couvre les événements et le dispatch ; les contrats de transport sont également exercés par les tests cellulaires | Le gel est superficiel : `payload` est `Any`, `metadata` est un Mapping générique non copié/figé dans `__post_init__`, et le Future rend `Request` intrinsèquement lié à la boucle/processus. Ce sont des frontières à documenter, pas une preuve que les objets transportés sont profondément immuables |
| `DataHandle` | Dataclass gelée ; schéma, identifiants, stockage, URI, taille, hash et TTL contrôlés ; conversion explicite depuis/vers Mapping | `tests/contracts/test_data_handle.py` | `created_at` vérifie seulement la présence de `T` et le suffixe `Z`, pas la validité calendaire complète. Les types de stockage et de champs restent des chaînes validées à l'exécution ; le Mapping d'entrée utilise `Any` à la frontière de désérialisation |
| `EventBus` | Abonnements d'observation distincts des inbox cellulaires ; ciblage/diffusion des `CELL_MESSAGE` ; réponses corrélées ; duplications memfd par destinataire et fermeture/annulation des références possédées par le bus | `tests/kernel/test_event_and_dispatcher.py` et tests cellulaires ciblés déjà identifiés dans A2 | `acquire_data_blocks()` n'annonce pas de type de retour ; `request()` expose un payload `object` alors que le contrat Event utilise `Any`. Le contrat reste typé de façon inégale aux frontières dynamiques ; vérifier les cas d'échec/annulation et la libération FD dans les tests spécialisés |
| `SchedulerHandlerCatalog` / `HandlerDescriptor` | Clés exactes classe de commande + capacité + version ; références contrôlées ; classes concrètes uniquement ; doublons refusés ; index en `MappingProxyType` et catalogue scellé | Tests de catalogue et de pipeline handler 0287 ; la résolution est également utilisée dans `test_scheduler_handler_instance_lifecycle_0287_r16_r32.py` | Le catalogue est un contrat statique de classes, non un contrôle d'exécution ou un registre d'instances. Des types `Any` subsistent dans les types génériques/les classes déclarées pour représenter l'effacement des paramètres à la frontière catalogue |
| Fabrique / cycle de vie handler | Fabrique injectée par protocole ; type réel et identité du descripteur contrôlés ; ticket doit être durablement commité et tâche RUNNING ; dates et digests vérifiés ; notices informatives best-effort séparées de la décision Scheduler | `tests/kernel/test_scheduler_handler_instance_lifecycle_0287_r16_r32.py` : création, démarrage sans exécution, panne du sink informative, mauvais type, deadline expirée | Le test confirme que création/démarrage n'exécutent pas la capacité métier. Il ne prouve pas à lui seul la fermeture finale du handler ; celle-ci appartient à la tranche d'exécution et à F |
| Modèle de tâche / graphe | Dataclasses gelées ; états et transitions autorisés ; références typées ; versions/digests ; dépendances, barrières et branches vérifiées ; cycles et références absentes rejetés ; readiness déterministe | `tests/kernel/test_scheduler_task_graph_0287_r16_r29.py`, `test_scheduler_task_model_0287_r16_r28.py`, tests admission/lancement/exécution | Le graphe possède son propre validateur UTC minimal qui vérifie seulement une chaîne contenant `T` et finissant par `Z`. À confronter à un parseur UTC strict commun ; les tests consultés établissent les règles métier principales, mais ne constituent pas une preuve exhaustive de validation de chaque champ |

### E.2 Typage statique : état réel du dépôt

La vérification de la branche `docs/unification-027x` au HEAD
`f454f04f231fc813ffa07bad7df5127c1c0c9366` confirme :

- `pytest.ini` configure `testpaths = tests`, `pythonpath = src` et le
  marqueur `integration`.
- Aucun `pyproject.toml`, `ruff.toml` ou `pyrightconfig.json` n'est
  présent à la racine sous ces noms ; les lectures GitHub retournent
  `NOT_FOUND`.
- Aucun workflow `.github/workflows/ci.yml` n'est présent à ce chemin.
  L'inspection antérieure du répertoire `.github/workflows/` n'avait trouvé
  aucun workflow CI, seulement son README.
- La décision mainteneur de retenir Ruff et Pyright en mode strict demeure
  une cible de qualité, pas un contrôle actuellement démontré comme installé,
  configuré ou exécuté. Il ne faut donc pas qualifier le dépôt de « Pyright
  strict conforme » ni de « Ruff propre » sur la seule base des annotations
  et des tests.
- Les tests AST de `tests/rules/test_code_rule_compliance.py` vérifient
  actuellement quatre invariants transversaux identifiés : imports externes
  autorisés, dataclasses de contrats gelées, imports interdits du Scheduler
  et isolement de l'import OpenVINO. Ils ne remplacent pas un analyseur de
  types et ne contrôlent pas de façon générale l'immuabilité profonde, les
  retours annotés, les usages de `Any`, les hooks Python ou tous les
  protocoles.

### E.3 Qualification des limites de typage et validation

1. **Immuabilité déclarée / immuabilité profonde.** `frozen=True` interdit
   la réaffectation des champs, mais ne rend pas automatiquement immuables les
   objets référencés. Les contrats `Event` (`payload`, `metadata`,
   Future de réponse) illustrent cette frontière. La règle AST qui impose
   des dataclasses gelées est utile, mais elle ne prouve pas l'immutabilité
   transitive.
2. **Types dynamiques aux frontières.** `Any` apparaît dans le contrat
   historique `Event` et dans les mappings de désérialisation ; `object`
   apparaît comme type opaque de payload dans des APIs plus récentes. Ces
   choix ne doivent pas être uniformément supprimés : il faut distinguer
   frontière de transport opaque, données non fiables à valider et logique
   métier qui doit rester précisément typée. Pyright strict permettra de
   mesurer les fuites réelles, une fois configuré et exécuté.
3. **Validation temporelle.** Plusieurs contrats vérifient un format UTC
   minimal par inspection de chaîne ; d'autres chemins, notamment le cycle
   de vie des handlers, utilisent un parseur. Cette différence est une
   lacune de cohérence à examiner, pas une preuve que les horodatages
   actuellement persistés sont invalides.
4. **Catalogue / instance / exécution.** Le catalogue valide la résolution
   d'une classe ; la fabrique valide l'objet créé ; le lifecycle service
   prouve la création puis l'armement ; l'exécuteur porte l'appel métier et
   la fermeture. Les tests doivent conserver ces frontières distinctes et
   ne pas inférer l'exécution à partir d'une notice STARTED.
5. **Tests AST et analyseurs.** Les tests de règles encodent la doctrine
   architecturale que les outils génériques ne peuvent pas déduire. Ruff,
   Pyright et les tests d'exécution sont complémentaires ; aucun ne remplace
   les autres.

### E.4 Conclusion et suite

**Bilan E (première consolidation) :** les contrats 0287 de catalogue,
lancement, modèle de tâche et graphe disposent de validations explicites et
de tests spécialisés lisibles. Les contrats historiques `Event` et
`DataHandle` conservent des frontières dynamiques et une immuabilité
superficielle ; les validations UTC ne sont pas homogènes. La qualité
automatisée reste incomplète au niveau dépôt : pytest est configuré, mais
Ruff/Pyright et leur exécution CI ne sont pas établis par les fichiers
vérifiés. Aucun résultat de lint ou de typage n'est donc revendiqué.

**Statut du plan :**
- **A2 — en cours de qualification comportementale :** les traces des 23
  échecs hors `tests/rules` ont été reçues et classées le 2026-12-07.
  Les causes communes et les écarts de contrat sont maintenant identifiés ;
  les vérifications ciblées et la décision sur les tests historiquement
  incompatibles restent à terminer.
- **B, C, D, E et F — consolidations préparatoires réalisées.** F conserve
  ses limites de preuve sur le déploiement local et les chemins d'échec.
- **G — non engagé :** attendre la clôture comportementale A2 avant de
  présenter au mainteneur le plan global ordonné de correction et d'outillage.

Cette étape repose sur des inspections statiques ciblées des sources,Cette étape repose sur des inspections statiques ciblées des sources,
configurations et tests versionnés. Aucun code applicatif, test ou
configuration d'outillage n'a été modifié ou exécuté.


## F — Instanciation, cycle de vie et exécution (première consolidation)

**Périmètre et méthode.** Inspection statique des compositions historiques
`Loader/Launcher/ComponentProxy`, du noyau autonome 0289, du service
applicatif 0287 externally-managed, de ses fabriques et de ses tests de
cycle de vie. La présence d'un template OpenRC est distinguée de l'activation
effective d'un service sur une machine.

### F.1 Composition historique : Loader, Launcher et ComponentProxy

Le chemin observé est concret et directement exécutable dans le code :

1. `load_components()` importe chaque module expert et récupère son attribut
   de module `component` lorsqu'il satisfait le contrat `Component`.
2. `Launcher.boot()` construit les `ComponentProxy`, les inscrit dans
   `kernel.Registry`, puis démarre `EventRecorder` et la tâche
   `Scheduler.run()`.
3. Le Launcher appelle ensuite `start()` sur chaque proxy.
4. À la fin du chemin normal ou lors d'une sortie par exception, le bloc
   `finally` appelle `stop()` sur les proxies et arrête EventRecorder ;
   si la tâche Scheduler n'est pas terminée, elle est annulée.

Le cycle de vie des composants résidents demeure donc porté par Launcher et
ComponentProxy dans cette composition. Le Scheduler reçoit les événements
et applique ses décisions ; il ne construit pas les experts et ne possède
pas leur cycle de vie dans ce chemin.

`ComponentProxy.start()` souscrit l'inbox cellulaire, lance sa tâche de
réception, émet LOAD, initialise le composant concret, puis lance la boucle
`tick()` et émet START. Un échec d'initialisation est local au composant :
l'état devient ERROR, un événement ERROR est émis et l'inbox reste disponible
pour les requêtes de contexte jusqu'à l'arrêt. `stop()` annule la boucle,
désabonne l'inbox et émet STOP une seule fois.

**Limite de cycle :** `start()` retourne immédiatement si `_started` est
déjà vrai ; `_stopped` n'est pas réinitialisé par `start()`. Une même
instance de proxy n'offre donc pas de contrat stop → restart. Le redémarrage
du processus OpenRC, qui reconstruit le processus, ne prouve pas un
redémarrage d'une instance ComponentProxy en place.

Tests présents dans `tests/runtime/test_component_proxy.py` :
round-trip tick, événement inconnu, erreur d'exécution, requête de contexte
corrélée, échec d'initialisation local et diffusion cellulaire. Aucun des six
tests repérés ne couvre un cycle stop/restart du même proxy, ni un second
`Launcher.boot()` sur la même instance.

### F.2 Noyau autonome 0289

La fabrique `build_autonomous_scheduler()` construit explicitement une pile
canonique unique : EventBus, Dispatcher, PriorityQueue, Registry, collecteur
matériel et Scheduler. `AutonomousSchedulerOpenRcService` reçoit ce Scheduler,
refuse un Scheduler déjà actif, lance `Scheduler.run()`, attend le signal
d'arrêt, appelle `shutdown()`, joint la tâche et vérifie que le Scheduler
n'est plus actif.

Le runner `tools/run_autonomous_scheduler_openrc_0289.py` compose cette
frontière avec :
- le service de cycle de vie du Scheduler ;
- Cell Lens passif, branché au même EventBus ;
- le watcher Git et ses processeurs d'artefacts, lancés comme tâches sœurs
  dans le runner, hors de la classe propriétaire du cycle Scheduler.

Le `finally` du runner demande l'arrêt, arrête Cell Lens, annule et joint le
watcher s'il est encore actif, puis attend la tâche du service. Le template
`templates/openrc/autodoc-scheduler-core` lance directement ce runner,
définit `command_user=eric` et ne demande que `localmount`.

Tests repérés dans
`tests/context/test_autonomous_scheduler_openrc_service_0289.py` :
démarrage sans services gérés et arrêt propre, rejet d'un Scheduler non
canonique, absence de polling opérationnel/cellulaire arrière-plan. Ils
couvrent le chemin nominal et des frontières de composition, mais pas les
échecs internes de `Scheduler.run()`, de `shutdown()` ou l'échec de jointure.

Cette voie est directement représentée par le template versionné ; cela ne
prouve pas que le service est activé ou actuellement en fonctionnement sur
l'installation locale.

### F.3 Runtime applicatif 0287 externally-managed

La chaîne de composition statique est la suivante :

1. La fondation installée construit une seule pile Scheduler/Dispatcher et
   ouvre les ressources PostgreSQL, Qdrant et OpenVINO/E5 ; elle conserve les
   callbacks de fermeture des ressources.
2. La fabrique de liaison reçoit cette fondation, charge la fabrique de ports
   durables configurée et vérifie l'alignement Scheduler, révision PostgreSQL,
   collection Qdrant et dimension E5/Qdrant 384. En cas d'erreur à cette
   étape, elle ferme la fondation en ordre inverse.
3. La composition applicative vérifie le mode `externally-managed`, l'identité
   du Scheduler, construit le bootstrap des dix handlers, les services de
   continuation et le runtime applicatif, puis crée le service OpenRC autour
   du Scheduler déjà fourni.
4. Le service démarre le runtime applicatif, lance le Scheduler injecté,
   exécute des ticks bornés, puis, dans son `finally`, arrête le Scheduler,
   joint sa tâche et arrête le runtime. Le bundle ferme ensuite les ressources
   backend en ordre inverse.

La séparation de possession est donc réelle dans le code : la fondation
possède les ressources backend ; le service OpenRC possède le processus et
le Scheduler injecté ; le runtime applicatif exécute les cycles bornés ; le
bundle porte les callbacks de fermeture.

**Défauts/lacunes de fermeture confirmés par inspection statique :**

- Dans `tools/run_github_research_love_openrc_scheduler_0287.py`,
  `_run()` appelle `bundle.close()` seulement après le retour normal de
  `bundle.service.run()` (ou après le chemin `--check`). Aucun `finally`
  ne protège cette fermeture. Si le service lève une exception après la
  construction du bundle, les callbacks PostgreSQL/Qdrant ne sont pas
  appelés par ce runner avant sa sortie.
- Dans `GitHubResearchLoveOpenRcSchedulerService.run()`,
  `runtime.start()` est exécuté avant le bloc `try/finally` qui protège le
  Scheduler et `runtime.stop()`. Une erreur de démarrage du runtime contourne
  donc cette fermeture locale.
- Dans `compose_github_research_love_externally_managed_service()`, après
  réception du bundle de composants et de ses callbacks, plusieurs étapes
  peuvent encore échouer (configuration du rapport, bootstrap, initialisation
  du store d'observation, fabrique du step runner, construction du service).
  Cette fonction ne possède pas de bloc de rollback qui ferme les callbacks
  des composants en cas d'échec à ces étapes. La fermeture de fondation
  démontrée dans la fabrique r16-r60 couvre ses propres erreurs d'alignement,
  pas toutes les erreurs ultérieures de composition.

Ces constats sont des défauts de chemin d'échec visibles dans le flux de
contrôle ; ils n'affirment pas qu'une fuite s'est produite sur une installation
réelle. Le chemin nominal ferme bien les ressources. Les correctifs devront
être planifiés dans G et validés avant toute modification applicative.

### F.4 Tests de cycle de vie 0287 et limites de preuve

Les tests présents couvrent :
- `tests/context/test_github_research_love_openrc_scheduler_service_0287_r16_r57.py` :
  propriété d'un Scheduler unique, refus d'un Scheduler déjà actif et
  encadrement du cycle runtime.start/stop sur le chemin nominal ;
- `tests/context/test_github_research_love_externally_managed_component_binding_0287_r16_r60.py` :
  réutilisation de la fondation, fermeture en ordre inverse lors d'une erreur
  d'alignement et échec fermé si la fabrique durable est absente ;
- `tests/context/test_github_research_love_externally_managed_installed_composition_0287_r16_r58.py` :
  composition des dix handlers, réutilisation du bus canonique, refus du
  mode tool-bounded et rejet d'une identité Scheduler divergente.

Les tests de service r16-r57 ne couvrent pas les exceptions de
`runtime.start()`, `run_tick()`, `scheduler.shutdown()` ou
`runtime.stop()`, ni la fermeture du bundle par le runner lorsque le service
échoue. Les tests de composition r16-r58 ne couvrent pas toutes les erreurs
intermédiaires après réception du bundle de ressources. Les tests r16-r60
prouvent le rollback de la fondation sur les erreurs propres à cette fabrique,
pas le rollback de toute la composition qui suit.

### F.5 État de déploiement et conclusion

- Le template 0289 est directement raccordé à son runner et ne demande pas
  de fabrique applicative métier.
- Le template de configuration 0287 laisse
  `AUTODOC_GITHUB_RESEARCH_OPENRC_SERVICE_FACTORY` vide.
- L'exemple de configuration 0287 renseigne la fabrique de composition et la
  fabrique de liaison des composants, mais laisse
  `AUTODOC_GITHUB_RESEARCH_EXTERNALLY_MANAGED_DURABLE_PORT_FACTORY` vide.
  La voie 0287 échoue donc volontairement fermé avec la configuration
  versionnée par défaut ; elle n'est pas une installation de production
  complète sans raccord local supplémentaire.
- Aucun fichier du dépôt distant ne permet de connaître le service réellement
  activé, la configuration privée chargée ou le processus actuellement actif
  sur la machine.

**Bilan F (première consolidation) :** trois frontières de possession
coexistent. La voie historique laisse Launcher posséder les proxies ; 0289
possède le Scheduler autonome et délègue les tâches annexes au runner ; 0287
possède un Scheduler déjà composé, le runtime applicatif et les fermetures
backend via des objets distincts. La migration générale 0254 des composants
résidents vers Scheduler reste non démontrée. Deux chemins de fermeture 0287
et les erreurs intermédiaires de composition doivent être ajoutés au plan
G. Le redémarrage d'un processus OpenRC ne doit pas être confondu avec le
redémarrage d'une instance ComponentProxy.

**Statut du plan :**
- **A2 — en cours de qualification comportementale :** rapport des 23 échecs
  reçu et classé ; vérifications ciblées restantes avant clôture.
- **B, C, D et E — consolidations préparatoires réalisées.**
- **F — première consolidation réalisée ;** la preuve de déploiement local
  et la validation complète des chemins d'échec restent à obtenir.
- **G — non engagé :** attendre la clôture A2 avant de présenter le plan
  global de correction et d'outillage au mainteneur.

Cette étape repose sur des inspections statiques ciblées des sources,Cette étape repose sur des inspections statiques ciblées des sources,
templates et tests versionnés. Aucun code applicatif, test ou fichier
d'installation n'a été modifié ou exécuté.


### A2 — Vérification ciblée des métadonnées cellulaires et des producteurs (2026-12-07)

Inspection statique des contrats et producteurs actuels sur le HEAD
`6da5d60aa8096ee1bd19b9f867a524abe7e18150`. Aucun test n'a été exécuté et
aucun code applicatif ou test n'a été modifié.

#### Métadonnée `zone_id`

- `src/contracts/cell.py` définit `CellState` avec les champs
  `cell_id`, `component_id`, `activity_type`, `observed_at`, les mappings
  descriptifs, capacités, besoins, interactions, fraîcheur, provenance,
  `task_id`, `source_class`, version et schéma. Il ne définit aucun champ
  `zone_id` et n'impose pas de clé `zone_id` dans les mappings.
- `src/inference/handlers.py` publie bien une cellule d'inférence sur
  l'EventBus canonique et renseigne `activity.cell_lens.zone_id = inference`
  ainsi qu'un libellé de zone. Il s'agit de métadonnées de présentation
  incluses dans `activity`, non d'un champ du contrat cellulaire.
- `src/context/love_qdrant_live_analysis_projection_0287.py` publie aussi
  son `CellState` sur l'EventBus canonique, mais ses métadonnées
  `activity.cell_lens` contiennent le nom du composant sans `zone_id`.
- La présence de `zone_id` est donc hétérogène selon les producteurs et
  n'est pas garantie par `CellState`. Les échecs qui attendent cette clé
  ne prouvent pas à eux seuls une violation du contrat cellulaire. Ils
  révèlent au minimum une attente de projection/affichage qui n'est pas
  formalisée dans le contrat commun. Il reste à examiner le producteur
  précis du test de cycle de vie handler et à décider si la zone est
  obligatoire pour cette projection, facultative ou dérivée par Cell Lens.
  Ne pas ajouter un champ obligatoire au contrat global par déduction.

#### Identité du collecteur matériel

- `src/observability/linux_hardware_collector.py` déclare la constante
  `COMPONENT_ID = component:linux-hardware-collector`.
- Les cellules CPU et mémoire construites par `to_cell_states()` publient
  cependant un identifiant qualifié par hôte :
  `component:linux-hardware-collector:<host>`. Cela permet de distinguer
  les instances d'observation matérielle de plusieurs hôtes.
- Le test `tests/observability/test_cellular_producers.py::test_linux_hardware_collector_exposes_cpu_and_memory_cell_states`
  compare actuellement les identifiants publiés à la constante non qualifiée.
  Un autre test du même fichier vérifie explicitement la forme qualifiée
  `component:linux-hardware-collector:bareaux`, ainsi que la stabilité des
  cellules et les références de ressources.
- Le désaccord est donc interne à la suite de tests : le test générique
  attend la constante de classe, tandis que le test d'identité stable valide
  l'identité par hôte effectivement construite. La correction doit préserver
  une identité de composant non ambiguë et aligner l'assertion générique ;
  aucun changement de code n'est décidé à ce stade.

#### Argument `operational_interval` et producteurs Scheduler

- Le constructeur actuel de `src/kernel/scheduler.py` accepte
  `context_interval`, `policy_engine`, `telemetry` et
  `hardware_collector`, mais pas `operational_interval`.
- Le test
  `tests/observability/test_cellular_producers.py::test_scheduler_starts_and_stops_both_cellular_producers`
  et le test qui vérifie leur arrivée au journal passent cet argument et
  attendent que Scheduler démarre puis arrête deux producteurs périodiques.
- Le code Scheduler consulté ne montre pas de contrat `operational_interval`
  ni de démarrage de ces deux tâches périodiques dans son constructeur/run.
  Le constructeur rejette donc l'argument avant que le scénario puisse
  exercer les publications attendues.
- Ces tests décrivent un modèle de producteurs périodiques possédés par
  Scheduler qui n'est pas représenté par l'API actuellement examinée.
  Il faut confronter leur intention aux décisions actuelles : KernelTelemetry
  est un composant comme les autres et publie sur le bus canonique ; le
  collecteur matériel reste un producteur distinct ; aucune tâche
  périodique ni propriété Scheduler ne doit être ajoutée simplement pour
  satisfaire un ancien test. Vérifier si la composition courante démarre
  ces producteurs ailleurs et si le test cible une composition antérieure.

#### Qualification provisoire et suite A2

1. `zone_id` : métadonnée d'affichage non garantie par `CellState` ;
   vérifier le contrat local du producteur handler et la projection Cell Lens.
2. Identité Linux : divergence d'assertions entre deux tests ; préserver
   l'identité qualifiée par hôte tant qu'une décision contraire n'est pas
   établie.
3. `operational_interval` : interface de test incompatible avec le
   constructeur Scheduler actuel ; rechercher la composition réelle des
   producteurs avant toute conclusion sur leur cycle de vie.
4. Ne modifier ni tests ni code avant G et validation du plan de correction.

Cette tranche est une inspection statique des sources et tests versionnés ;
elle ne constitue pas une exécution pytest ni une validation du comportement
sur la machine locale.


#### Confirmation du contrat de projection Cell Lens — complément A2

Une seconde lecture ciblée confirme que l'absence de `zone_id` ne se limite pas à `CellState` :

- `src/context/cell_snapshot.py` ne définit aucun champ `zone_id`. Le snapshot expose notamment les identifiants de cellule, tâche et composant, l'état de cycle de vie, les mesures et les métadonnées descriptives.
- `src/context/cell_observation_event.py` ne transporte pas non plus de zone et construit un `CellSnapshot` sans cette information.
- `src/context/event_bus_cell_lens_live_bridge_0284.py` distingue les publications `CELL_MESSAGE` portant un `CellState` du trafic EventBus. Il conserve les cellules dans le journal de snapshots et les événements de transport dans le journal de transport ; il ne fabrique pas de `zone_id` pour compléter les cellules.
- `tests/context/test_event_bus_cell_lens_live_bridge_0284.py` vérifie la conservation d'un état riche (activité, charge, capacités, besoins, interactions, fraîcheur et provenance), sans exiger de zone.

**Conclusion renforcée :** `zone_id` n'appartient ni au contrat de publication `CellState`, ni au contrat d'observation `CellObservationEvent`, ni au snapshot `CellSnapshot`. Les valeurs comme `activity.cell_lens.zone_id` sont des métadonnées de présentation propres à certains producteurs. Une exigence de zone ne peut être imposée qu'à une projection locale explicitement définie ; elle ne doit pas être rétroprojetée sur tous les producteurs cellulaires. Le défaut exact du test handler reste à localiser dans son producteur/projection dédiée avant de qualifier ce test comme obsolète ou le producteur comme incomplet.

Inspection statique uniquement : aucun test exécuté, aucun code ou test modifié.


#### Producteur des notices de cycle de vie des handlers — vérification A2

L'inspection ciblée du runtime 0287 identifie le producteur réel des cellules de cycle de vie : `BufferedPersistentHandlerInformationSink`, dans `src/context/github_research_love_externally_managed_runtime_0287.py`.

- Le port `HandlerInformationSink` du noyau ne prescrit qu'une méthode `publish(HandlerLifecycleNotice)`. Le service de cycle de vie des handlers publie les phases CREATED/STARTED par ce port, en best-effort ; l'échec du sink ne doit pas annuler le lancement Scheduler.
- La composition externally-managed instancie `BufferedPersistentHandlerInformationSink` avec le Scheduler de référence et son EventBus existant. Aucun bus secondaire n'est construit.
- Pour chaque notice, le sink construit une `CellState` avec `component_id=notice.handler_ref`, `cell_id` basé sur la tâche ou le handler, `activity_type="scheduler.handler"`, phase/texte/attributs descriptifs, puis publie un `CELL_MESSAGE` diffusé sur l'EventBus canonique avec `source=notice.handler_ref`.
- La métadonnée `activity.cell_lens` du sink contient uniquement `component_name`. Elle ne contient pas `zone_id`. La cellule respecte néanmoins le contrat commun ; le pont Cell Lens peut la recevoir puisque son identité `component_id` correspond à la source de l'événement.
- La publication est asynchrone, suivie par le sink dans `_publication_tasks`; `drain_publications()` attend ces tâches avant la persistance des observations dans le tick runtime. Les erreurs de publication sont enregistrées séparément et n'annulent pas la décision métier.

**Qualification du test en échec :** le `KeyError zone_id` du test nommé `test_handler_lifecycle_sink_streams_cells_on_canonical_event_bus` correspond à une attente absente du producteur réel : le sink ne déclare qu'un nom de présentation et le contrat `CellState` n'exige aucune zone. Les autres tests de cycle de vie du handler vérifient les phases et le caractère non bloquant du sink, sans rendre `zone_id` obligatoire. En l'état des preuves, il s'agit d'une assertion de projection non alignée sur le contrat actuel, et non d'une preuve de perte de publication EventBus. La décision finale sur l'adaptation ou le remplacement de ce test sera intégrée au plan G ; aucun changement de test n'est effectué.

Le nom exact du test issu du rapport de traces n'a pas été retrouvé comme fichier/test dédié dans l'arborescence courante de la branche. Cette différence de référence doit être gardée à l'esprit : le rapport de 23 échecs n'expose pas le SHA du dépôt utilisé lors de son exécution. La qualification ci-dessus repose donc sur l'implémentation actuelle et les contrats actuels, pas sur une reproduction du test historique.

Inspection statique uniquement : aucun test exécuté, aucun code ou test modifié.


#### Producteurs E5 et Qdrant : identité, métadonnées et assertions A2

La lecture des deux tests et des deux producteurs confirme une divergence de métadonnée de présentation, mais pas de transport ni d'identité de cellule :

- `LoveOpenVinoE5AsyncQueryEmbedder` publie sur l'EventBus injecté des `CellState` avec `component_id="openvino:e5-async-query"`, `source_class="openvino"`, `activity_type="embedding"`, puis un `CELL_MESSAGE` diffusé dont la source est le même identifiant. Le test `test_love_openvino_e5_async_query_adapter_0287_r7_r15_r3_r7.py` vérifie les deux phases, le type de payload, le type d'événement et la source ; il échoue ensuite sur `activity.cell_lens.zone_id == "inference"`. Le producteur actuel ne publie que `cell_lens.component_name`.
- `LoveQdrantLiveAnalysisProjection` publie de la même façon les états `running/completed/failed` sous `component_id="qdrant:live-analysis-projection"`, `source_class="qdrant"`, `activity_type="persistence.vector-projection"`, sur l'EventBus injecté avec source identique. Le test `test_love_qdrant_live_analysis_projection_0287_r7_r15_r3_r11.py` vérifie deux messages, leurs statuts, le type `CellState` et la source ; il échoue sur `activity.cell_lens.zone_id == "vector-projection"`. Le producteur actuel ne publie lui aussi que `cell_lens.component_name`.
- Les identités sont donc cohérentes entre source EventBus et `CellState.component_id`, et les tests attestent que les messages sont bien publiés. Le défaut observé est limité à la métadonnée facultative de présentation attendue par ces deux assertions.
- Ni `CellState`, ni `CellSnapshot`, ni `CellRenderPoint` ne définissent un champ top-level `zone_id`. La métadonnée testée est imbriquée dans `activity.cell_lens` et relève du producteur/consommateur de présentation, non du contrat de transport.

**Réconciliation architecturale :** les valeurs historiques `inference` et `vector-projection` décrivent des sous-domaines fonctionnels, mais ne sont pas des groupes canoniques de la Cell Lens actuelle. La vue doit rester un graphe unique avec les trois groupes d'affichage extraits (composants Scheduler, processus/apps, ressources matérielles). E5 et la projection Qdrant sont des activités/composants observés ; elles ne justifient pas de réintroduire des zones d'architecture indépendantes ni de faire de `zone_id` une obligation universelle. Leur rattachement au groupe d'affichage doit être calculé par la projection actuelle à partir des identités/source_class et des déclarations disponibles, pas imposé aux producteurs via deux chaînes historiques.

**Qualification A2 :** les deux échecs sont des assertions de métadonnées de présentation héritées, incompatibles avec le contrat commun et la doctrine actuelle de graphe unifié. Les publications EventBus, les identités de source et les états running/completed sont cohérents selon les assertions précédentes de ces tests. À G, décider si une métadonnée facultative normalisée est encore utile pour l'interface, ou si les assertions `zone_id` doivent être remplacées par des vérifications de groupe de projection ; ne pas ajouter les anciennes valeurs comme zones runtime sans décision explicite. Aucun code ni test modifié ; aucune exécution locale revendiquée.


#### Scheduler et producteurs cellulaires : deux échecs observability liés au cycle de vie

L'inspection de `src/kernel/scheduler.py`, `src/observability/telemetry.py`, `src/observability/linux_hardware_collector.py`, `src/context/autonomous_scheduler_openrc_service_0289.py` et de `tests/observability/test_cellular_producers.py` permet de préciser les deux échecs partageant `Scheduler.__init__() got an unexpected keyword argument 'operational_interval'`.

- Le constructeur Scheduler expose `context_interval`, mais aucun `operational_interval`. L'argument est fourni par les deux tests d'intégration producteurs ; leur exécution s'arrête à la construction du Scheduler, avant toute assertion sur les publications. L'API du test et celle du runtime divergent donc.
- `KernelTelemetry.start(event_bus, interval_seconds=...)` et `LinuxHardwareCollector.start(event_bus, interval_seconds=...)` créent chacun une tâche de publication périodique ; leurs méthodes `stop()` annulent et joignent cette tâche. Les deux objets disposent ainsi d'un cycle de vie autonome et explicite.
- Le `Scheduler.run()` actuel publie son état et l'inventaire des instances runtime, puis lance uniquement son horloge de contexte. Il n'appelle ni `telemetry.start()`, ni `hardware_collector.start()`. Son `_finalize()` ne fait appel à aucun `stop()` de ces producteurs. Le service OpenRC 0289 appelle `Scheduler.run()`, puis `Scheduler.shutdown()` et joint la tâche ; il ne possède pas de démarrage/arrêt complémentaire des producteurs.
- Par conséquent, les cellules CPU/mémoire et la télémétrie périodique ne peuvent pas provenir de ces boucles dans ce chemin d'exécution. L'inventaire Scheduler peut annoncer l'instance HardwareCollector comme objet runtime, mais ne remplace pas ses deux états matériels. Les assertions des tests qui attendent trois publications (télémétrie + CPU + mémoire) et des tâches productrices arrêtées ne sont pas satisfaites par l'implémentation actuelle, indépendamment de l'argument invalide qui bloque d'abord le test.
- Le type du champ `telemetry` est `TelemetryRecorder`, protocole générique de comptabilisation, tandis que `KernelTelemetry` ajoute les capacités `start/stop` de producteur cellulaire. Une correction ne doit donc pas supposer que tout `TelemetryRecorder` expose ces méthodes : elle doit expliciter la capacité optionnelle ou injecter un producteur selon un contrat existant, sans casser les enregistreurs purement comptables. Le hardware collector est lui aussi optionnel.

**Qualification A2 : défaut d'intégration du cycle de vie, avec test/API désalignés.** Les producteurs sont implémentés individuellement mais ne sont pas possédés/démarrés/arrêtés par Scheduler dans le chemin vérifié. Le paramètre `operational_interval` du test est obsolète ou non raccordé ; sa suppression seule ne rendrait pas les tests valides. À G, il faudra décider explicitement si Scheduler prend en charge les producteurs cellulaires optionnels et leur intervalle, puis garantir démarrage, arrêt en `finally`, démarrage partiel et arrêt idempotent. Aucun nouveau gestionnaire/orchestrateur n'est justifié : le cycle de vie doit rester sous l'autorité Scheduler si cette intégration est retenue.

#### Identité du collecteur matériel : portée par hôte

Le test `test_linux_hardware_collector_exposes_cpu_and_memory_cell_states` compare chaque `state.component_id` à la constante `LinuxHardwareCollector.COMPONENT_ID`. L'implémentation retourne cependant `component:linux-hardware-collector:<host>`, en ajoutant le slug de l'hôte à la constante de base ; la source EventBus utilise ensuite cette même identité d'instance. Les cellules CPU et mémoire partagent cette identité hôte, tandis que leurs ressources physiques restent différenciées par `resource_ref`.

La comparaison du test est donc trop stricte si l'identité doit distinguer les instances par hôte ; elle ne prouve pas une incohérence entre publication et payload. Il reste à confirmer dans G le contrat canonique d'identité : type de composant constant et instance hôte qualifiée, ou identité strictement égale à la constante. Ne pas supprimer le suffixe hôte sans arbitrage, car cela fusionnerait les instances de plusieurs machines dans les projections. Aucun code ni test modifié ; aucune exécution locale revendiquée.


#### Outils Copilot : régression apparente des artefacts due à un contrat de réponse historique

La confrontation de `templates/github/scripts/run_autodoc_copilot_advisory.py` avec `tests/tools/test_github_copilot_advisory_optional_0277.py` et `tests/tools/test_github_copilot_advisory_response_extraction_0279.py` révèle une évolution de schéma non répercutée dans les anciens fixtures :

- Le script courant utilise `extract_first_opinion()` puis `parse_first_opinion()`. Le contrat courant exige exactement dix champs : `concrete_objective`, `expected_result`, `provided_constraints`, `success_criteria`, `scientific_representations`, `data_requirements`, `analysis_requirements`, `visualization_requirements`, `evidence_requirements`, `report_outline`. Les deux champs texte doivent être non vides ; les huit autres sont des tableaux de chaînes non vides ; `success_criteria`, `scientific_representations` et `report_outline` doivent être non vides.
- `test_valid_copilot_response_builds_non_authoritative_artifact` de 0277 ne fournit que quatre champs. Le script renvoie donc `invalid_response:ValueError` et supprime l'artefact de sortie, tandis que le test attend un ancien artefact V2 à quatre champs. L'absence de `advisory.json` est une conséquence du rejet, pas un défaut d'écriture après validation.
- `test_jsonl_cli_response_builds_advisory_artifact` de 0279 fournit lui aussi les mêmes quatre champs dans `assistant.message.data.content`. Le parseur courant sait parcourir les événements JSONL et leur contenu, mais le candidat extrait est rejeté par validation du schéma dix champs. L'échec ne démontre donc pas une incapacité à lire JSONL.
- Le test de 0279 `test_extracts_advisory_from_jsonl_assistant_message` exerce `extract_advisory()`, ancien parseur du schéma consultatif six champs (`summary`, `suggested_route`, `assumptions`, `questions`, `risks`, `confidence`). Le chemin CLI utilise désormais `extract_first_opinion()` ; ces deux contrats distincts ne doivent pas être confondus.
- Le script produit aujourd'hui un artefact `missipy.github.copilot_advisory.v2` non autoritaire, corrélé à la demande par `origin_frame_id`, `ticket_revision_id`, `request_artifact_ref`, digests et indicateurs `trusted=False`, `usable_as_authority=False`. Il ne s'agit plus de l'ancien artefact advisory résumé/route/confidence.

**Qualification A2 :** les deux échecs de production advisory sont des tests/fixtures obsolètes au regard du contrat d'entrée courant. La capacité d'extraction JSONL est présente dans le code ; le test CLI JSONL échoue parce que son payload est au format antérieur. Le troisième échec de génération des trois artefacts doit être traité comme une conséquence de ce même rejet si sa trace montre le même `invalid_response:ValueError`, et non comme une troisième cause indépendante. À G, mettre à jour les fixtures/tests vers le contrat dix champs et conserver une couverture distincte de l'extraction JSONL ; ne pas affaiblir le validateur courant pour accepter silencieusement les quatre champs. Aucun code ni test modifié ; aucune exécution locale revendiquée.


#### Géométrie Cell Lens et imports VisPy : confrontation des échecs tools à l'arbre actuel

La lecture actuelle de `tools/visualize_cell_population_vispy.py`, `src/kernel/scheduler.py` et `tests/visualization/test_cell_lens_vispy_geometry.py` affine la classification historique des échecs de géométrie. Le rapport pytest d'origine ne fournit pas son SHA ; il faut donc distinguer le symptôme rapporté de l'état du code consulté maintenant.

- **Import `SCHEDULER_RUNTIME_COMPONENT_SPECS` :** le symbole est présent dans `src/kernel/scheduler.py` sur la branche consultée et le visualiseur l'importe depuis ce module. Les cinq erreurs d'import rapportées ne sont donc pas reproductibles par simple inspection de l'arbre actuel. Sans SHA du lot pytest, impossible de déterminer si elles proviennent d'une version antérieure, d'un environnement d'import différent ou d'une divergence locale. Les cinq tests actuels du fichier `test_cell_lens_vispy_geometry.py` couvrent dépendances déclaratives, observateurs passifs, liaisons explicites, échanges Git et diffusion CELL_MESSAGE ; ils doivent être relancés sur un checkout identifié avant de conclure à une régression persistante.
- **Destination transport inconnue :** le code actuel de `_transport_geometry()` ne crée pas de segment vers un endpoint inconnu ; il conserve une impulsion à la source. Les destinataires d'un broadcast sont limités aux composants ayant des cellules observées. Cette logique correspond à l'invariant « aucun endpoint non observé inventé ». L'échec historique sur géométrie vers destination inconnue semble donc déjà corrigé dans l'arbre courant, sans que le rapport sans SHA permette d'identifier le commit de correction.
- **Relations explicites :** `_relationship_geometry()` ne trace que les interactions de type `virtual-process-component-binding` lorsque `virtual_only=True`. Les associations de provenance, ressources hôte et participants dispatch ne deviennent pas des relations actives. Le test actuel reflète cette distinction : aucune relation par défaut, une liaison virtuelle seulement si la cible composant est visible. L'ancien échec qui attendait une géométrie pour une ressource et un composant ne correspond pas au test actuel et ne suffit pas à justifier l'ajout de liens de provenance.
- **Helper `_unit_hash` :** `_process_satellite_geometry()` appelle `_unit_hash()`, mais aucune définition/import de ce nom n'apparaît dans le fichier actuel. Si cette fonction est appelée avec une liaison explicite, le `NameError` rapporté est confirmé par inspection statique. La fonction est cependant distincte de la géométrie de relations active actuelle ; à G, soit rétablir un helper déterministe existant/approprié si la voie satellites est conservée, soit retirer cette voie morte avec ses tests si elle a été remplacée par les relations virtuelles communes. Ne pas introduire de hash parallèle si une primitive stable existe déjà.
- **Relations du nœud Scheduler vers composants déclarés :** `_architecture_relationship_geometry()` retourne actuellement trois listes vides. Les composants déclarés sont matérialisés comme déclarations/positions, mais aucun trait ne les relie au nœud Scheduler. Cela respecte l'interdiction de transformer les dépendances statiques en tunnels de transport ; en revanche, une relation architecturale déclarative distincte pourrait être pertinente si la vue doit montrer la composition réelle du Scheduler. Le test historique doit être relu pour vérifier s'il demande un lien déclaratif ou un tunnel actif. Ne pas répondre à cette lacune en fabriquant un événement de transport.

**Qualification A2 :** un défaut statique restant est confirmé (`_unit_hash` non défini dans la voie satellites). Les anomalies transport vers endpoint inconnu et relation explicite sont déjà différentes dans le code actuel du rapport ancien ; leur état doit être revalidé par une exécution attachée à un SHA. L'import de la constante Scheduler est présent actuellement. La projection des relations déclaratives du Scheduler reste une question de représentation architecturale, pas un défaut de transport EventBus. Aucun code ni test modifié ; aucune exécution locale revendiquée.


#### Complément A2 — satellites processus et relations architecturales du Kernel

La lecture croisée de `tests/tools/test_visualize_cell_population_vispy.py`, `src/visualization/cell_lens_layout.py` et `tools/visualize_cell_population_vispy.py` permet de préciser les deux derniers défauts géométriques signalés.

- **Satellites de processus / `_unit_hash` :** le test `test_process_satellites_require_explicit_component_binding` appelle réellement `_process_satellite_geometry()`. Cette fonction référence `_unit_hash` sans l'importer ni le définir dans le visualiseur : le `NameError` est donc confirmé et directement reproductible en principe sur ce chemin. Une fonction déterministe `_unit_hash()` existe déjà dans `src/visualization/cell_lens_layout.py` et utilise SHA-256. La correction doit réutiliser cette primitive commune (ou l'extraire proprement en API partagée), plutôt que créer un deuxième algorithme de placement. La voie satellite est aujourd'hui distincte de la géométrie relationnelle virtuelle principale ; conserver sa couverture évite de laisser un chemin testé mais cassé.
- **Nœud Kernel/Scheduler et ses composants :** le test `test_kernel_node_is_connected_to_its_real_scheduler_components` attend des segments de dépendance entre `scheduler:main` et les huit unités Scheduler, ainsi que des segments de relation Dispatcher → handlers. Dans le code actuel, `_architecture_relationship_geometry()` retourne systématiquement trois listes vides : l'échec est confirmé. Les arêtes déclaratives existent néanmoins dans le panneau d'inspection (tuples `relationship_edges` et `architecture_edges`), mais elles ne sont pas projetées en géométrie visible. Il s'agit d'une incohérence entre l'inspection textuelle et le rendu des relations, pas d'un manque d'événements EventBus.
- **Qualification normative de ces arêtes :** les liens Kernel → Dispatcher/EventBus/PriorityQueue/Registry/ContextEngine/PolicyEngine/Telemetry/HardwareCollector et Dispatcher → handlers sont des relations de composition/dépendance déclaratives. Ils peuvent être rendus comme couche architecturale distincte, avec une légende et un style séparés. Ils ne doivent jamais être assimilés à des tunnels de messages, ni déduits d'un trafic non observé. Les relations d'extension ControlProxy restent également déclaratives et doivent conserver leur statut distinct de composants injectés dans le Scheduler canonique.

**Conclusion A2 pour les outils/visualisation :** `_unit_hash` manquant et omission de la géométrie des relations architecturales sont deux défauts confirmés par les sources et tests actuels. La première correction doit mutualiser le hash stable déjà disponible ; la seconde doit rétablir les arêtes déclaratives déjà documentées dans l'inspection, sans les fusionner avec les faisceaux de transport. Les anomalies de destination inconnue et l'import Scheduler restent qualifiées comme divergences entre rapport historique sans SHA et code actuel. Aucun code ni test modifié ou exécuté.


#### Complément A2 — normalisation des cellules processus dans les trois groupes

Le code actuel de `src/visualization/cell_lens_projection.py` conserve `host_ref` depuis `CellState.provenance` et le transmet à `CellRenderPoint` ; il conserve également la provenance complète. Dans `src/visualization/cell_lens_layout.py`, `_identity()` regroupe les cellules dont l'identité historique commence par `process:` sous `component:linux-process-collector:<host>`, et celles de ressources matérielles sous `component:linux-hardware-collector:<host>`. `_semantic_group()` place ensuite les processus dans `applications`, les ressources dans `hardware`, et les composants Scheduler selon leur famille/identité.

Les tests actuels `tests/visualization/test_cell_lens_layout.py` couvrent explicitement le regroupement des processus non liés, la conservation de la liaison explicite comme relation sans transfert de propriété, la classification des quatre familles représentatives dans les trois groupes et la stabilité de position. Les fixtures de normalisation fournissent `host_ref="host:bareaux"`, ce qui rend l'identité du collecteur déterministe. Le collecteur processus publie lui-même `component:linux-process-collector:<hostname>` et ne produit que les processus associés à des composants déclarés explicitement.

**Qualification A2 :** l'algorithme de normalisation et la propagation de l'identité hôte sont présents dans l'arbre actuel ; les deux échecs historiques de regroupement ne suffisent pas à établir un défaut persistant sans SHA du rapport ni reproduction sur le checkout courant. Si une reproduction actuelle échoue, vérifier en priorité que `host_ref` est présent dans la provenance réelle du snapshot, plutôt que d'inventer une identité depuis le nom du processus ou son PID. Aucun code ni test modifié ou exécuté.


### 2026-12-07 — A2 : consolidation transversale des 23 échecs et limites de preuve

Cette consolidation remplace les qualifications initiales lorsque l'inspection ultérieure du code courant a apporté une preuve plus précise. Elle ne prétend pas reproduire le rapport initial : celui-ci ne contient pas de SHA Git et aucune exécution pytest n'a été effectuée pendant cet audit documentaire.

#### 1. Context — six cas

| Cas | Qualification après inspection actuelle | Décision préparatoire pour G |
|---|---|---|
| Journal transport absent dans le test actif 0289 | Le scénario courant publie plusieurs événements opérationnels du Scheduler ; le test attend donc un journal contenant ces événements. L'absence de fichier ne peut pas être justifiée par « journal vide » si les événements attendus ont effectivement été émis. Le test courant lit aussi le journal après démarrage/arrêt. | Vérifier sur le SHA reproduit si le bridge a observé et journalisé les événements de service. L'absence de fichier en cas de zéro événement reste acceptable ; le test doit vérifier les événements attendus, pas exiger une matérialisation vide systématique. |
| Composition attend un seul observateur passif | Le test courant test_composition_builds_one_service_with_ten_handlers affirme désormais len(passive_observers) == 1 et vérifie que cet observateur est branché au même EventBus du Scheduler. La trace historique qui mentionne deux observateurs ne correspond donc pas au test/source actuellement consultés. | Traiter le symptôme comme divergence historique non reproduite dans l'arbre actuel ; confirmer par exécution au SHA du rapport ou au HEAD local. Préserver la passivité et le bus canonique partagé. |
| CELL_MESSAGE avec CellState : journal de transport absent | Défaut actuel identifié : EventBusCellLensLiveBridge._consume() exclut de l'écriture transport les CELL_MESSAGE dont le payload est CellState ou un mapping missipy.cell_state.v1. Pourtant le test courant de composition publie précisément une telle cellule sur le Scheduler EventBus et attend à la fois son snapshot dans cells.jsonl et son événement dans cell-transport.jsonl avec source/destination. La doctrine mainteneur établit que les publications cellulaires sont des messages sur le bus canonique ; leur observation transport doit donc conserver l'enveloppe d'événement en plus du contenu cellulaire. | Défaut code confirmé par confrontation test/implémentation/doctrine. La projection doit écrire les deux vues : snapshot de cellule et événement de transport. Ne pas supprimer la publication de la cellule ni créer un bus séparé. |
| Notice cycle de vie handler : zone_id | Le producteur réel publie sur le bus canonique, mais ni CellState ni le producteur n'imposent cette métadonnée. | Test d'affichage à réconcilier avec la projection unifiée ; ne pas en faire un champ obligatoire du contrat cellulaire. |
| Producteur E5 : zone_id=inference | Les états running/completed et la publication EventBus sont cohérents ; la valeur historique de zone n'est pas exigée par le contrat partagé ni par les trois groupes Cell Lens. | Actualiser l'assertion vers l'identité, les statuts et le groupe de projection ; ne pas réintroduire une zone d'architecture indépendante. |
| Projection Qdrant : zone_id=vector-projection | Même conclusion : activité observée cohérente, métadonnée de présentation héritée absente. | Même suite que E5. |

Précision de doctrine pour le journal transport : les messages ciblés/diffusés et réponses corrélées sont des événements de transport, y compris lorsqu'un CELL_MESSAGE transporte un CellState. Le snapshot décrit le contenu cellulaire ; l'enregistrement transport décrit l'enveloppe source/destination/corrélation. Ce sont deux projections complémentaires du même événement. En revanche, aucun fichier JSONL vide n'a à être créé si aucun événement n'a été observé.

#### 2. Observability — trois cas

| Cas | Qualification après inspection actuelle | Décision préparatoire pour G |
|---|---|---|
| Identité collecteur matériel | Le producteur utilise component:linux-hardware-collector:<host> et la source EventBus correspond à cette identité d'instance. Une autre assertion de test valide explicitement cette forme qualifiée ; le test générique qui compare à la constante de base est trop strict si l'identité doit distinguer les hôtes. | Aligner le test sur le contrat type + instance qualifiée ; ne pas supprimer le suffixe hôte sans arbitrage. |
| Deux tests avec operational_interval | Le Scheduler courant n'accepte pas cet argument et ne démarre/arrête pas les producteurs périodiques dans run(). Même en retirant l'argument invalide, les publications et l'arrêt des producteurs attendus ne sont pas réalisés par le chemin 0289. | Décision d'architecture requise : intégrer les producteurs cellulaires optionnels au cycle Scheduler existant, avec démarrage/arrêt sûr et intervalle explicite, ou redéfinir les tests selon le contrat réellement voulu. Aucun manager séparé. |

#### 3. Tools — sept cas

| Cas | Qualification après inspection actuelle | Décision préparatoire pour G |
|---|---|---|
| Artefact advisory absent après réponse Copilot | Fixture historique à quatre champs rejetée par le schéma courant de première opinion à dix champs ; l'artefact est absent parce que la validation échoue. | Mettre à jour fixture et test vers le schéma courant. |
| CLI JSONL assistant.message rejeté | L'extraction JSONL est présente ; le payload extrait reste au schéma historique quatre champs, incompatible avec les dix champs attendus. | Garder une couverture d'extraction JSONL distincte et actualiser le payload. |
| Trois artefacts, copilot_advisory.json absent | Échec en cascade du même rejet invalid_response:ValueError, pas une cause racine indépendante si la trace est identique. | Corriger le fixture source et conserver une assertion sur les trois sorties. |
| Transport vers destination inconnue | Le code actuel ne trace pas de segment vers un endpoint inconnu ; la logique limite les destinataires aux composants observés. | Rapport historique non reproduit par inspection actuelle ; exécution ciblée nécessaire. |
| Relation explicite visible non dessinée | Le chemin actif dessine uniquement la liaison virtuelle explicite dans le mode correspondant ; les associations de provenance/ressource ne sont pas des relations actives. L'ancien test semble attendre une autre famille de relation. | Réconcilier le type exact de relation attendu ; ne pas transformer provenance ou ressource en tunnel. |
| _unit_hash manquant | _process_satellite_geometry() appelle un symbole non défini/importé dans le visualiseur ; une primitive SHA-256 stable existe déjà dans cell_lens_layout.py. | Défaut confirmé. Réutiliser la primitive commune si la voie satellite reste supportée ; sinon retirer proprement la voie morte et son test dans le plan approuvé. |
| Relations Scheduler vers composants | Le rendu architectural retourne actuellement des listes vides alors que les relations déclaratives existent dans l'inspection. | Défaut de projection déclarative confirmé. Rendre ces arêtes avec une sémantique visuelle distincte des tunnels EventBus. |

#### 4. Visualization — sept cas

| Cas | Qualification après inspection actuelle | Décision préparatoire pour G |
|---|---|---|
| Deux tests de normalisation processus | host_ref est propagé de CellState.provenance à CellRenderPoint ; le layout normalise process: vers component:linux-process-collector:<host>. Les tests actuels fournissent explicitement host:bareaux. | Algorithme présent ; symptômes historiques non confirmés sur le code actuel. Reproduire en contrôlant la présence réelle de host_ref, sans inférer une identité depuis PID/nom. |
| Cinq tests bloqués par l'import SCHEDULER_RUNTIME_COMPONENT_SPECS | Le symbole est présent dans src/kernel/scheduler.py et importé par le visualiseur sur l'arbre actuel. | Symptôme historique non reproduit par inspection ; vérifier SHA et environnement d'import par exécution. |

#### 5. Causes communes et décompte sans double comptage

- 23 échecs initiaux restent 23 identifiants de test, répartis 6 context, 3 observability, 7 tools, 7 visualization.
- Les trois échecs Copilot forment un défaut racine de compatibilité de fixtures/schema ; les deux erreurs operational_interval forment une cause d'API et de cycle de vie commune ; les deux identités processus partagent la normalisation hôte ; les cinq erreurs d'import partagent une dépendance d'import historique.
- Le défaut transport CellState dans Context est une cause distincte de l'absence légitime d'un fichier vide : l'événement cellulaire doit être projeté dans le journal transport tout en alimentant le journal snapshots.
- EventRecorder reste un défaut supplémentaire confirmé, hors des 23 échecs : stop() ne désabonne pas la file générale de l'EventBus, alors que unsubscribe() existe. Tests manquants : absence de réception après stop et comportement stop/restart.
- Autres lacunes statiques A2 restent consignées séparément : validations immutabilité/numériques des cellules, CR dans les champs SSE, offset d'ingestion avancé malgré échec d'écriture, erreurs de lecture/handoff masquées, validation booléenne permissive des surfaces 0212/0215, confinement par symlink, valeurs non finies de santé, et ordre temporel supposé par latest_snapshot_by_cell().

#### 6. Statut de clôture A2

**Qualification documentaire des 23 symptômes : réalisée.** Les causes communes, défauts code confirmés, tests historiques à actualiser et divergences non vérifiables sont maintenant séparés. Les défauts confirmés à transmettre au plan G comprennent au minimum :

1. journalisation transport des CELL_MESSAGE porteurs de CellState ;
2. désabonnement EventRecorder à l'arrêt et test stop/restart ;
3. cycle de vie des producteurs cellulaires périodiques non raccordé au Scheduler ;
4. helper _unit_hash manquant dans la voie satellites ;
5. géométrie absente des relations architecturales déclaratives ;
6. défauts de robustesse des contrats/journaux listés dans les inspections A2 précédentes.

**Clôture d'exécution : non acquise.** Le rapport initial ne porte pas de SHA Git et les tests n'ont pas été relancés sur un checkout identifié. Les symptômes marqués « historiques/non reproduits par inspection » ne sont pas déclarés corrigés. Avant clôture formelle, demander au mainteneur un relevé HEAD + git status associé à une reproduction ciblée des familles restantes ; ne pas lancer de correction de code avant présentation et validation du plan G. Aucun code, test ou configuration n'a été modifié ou exécuté pendant cette consolidation.


### 2026-12-08 — A2 : réconciliation avec le rapport pytest complet transmis

Le fichier transmis contient le rapport d'exécution détaillé : **23 failed, 1960 passed in 43.91s**. Il ne contient toutefois ni sortie de `git rev-parse HEAD), ni `git status`. Il ne peut donc pas être rattaché à un commit précis. Cette preuve d'exécution corrige plusieurs qualifications trop optimistes de la consolidation précédente. Les conclusions ci-dessous priment sur les mentions antérieures contradictoires.

#### Corrections à la consolidation du 7 décembre

| Test / famille | Ce que montre réellement la trace | Qualification rectifiée |
|---|---|---|
| `test_active_0289_cell_lens_uses_scheduler_event_bus_and_stops_cleanly` | Le test publie un `CELL_MESSAGE` portant un `CellState`, puis attend une entrée dans le journal transport. Le fichier n'existe pas. | Le cas n'est pas un journal vide sans trafic : il confirme que le message cellulaire attendu n'est pas projeté dans le journal transport. Défaut de projection à corriger. |
| `test_composition_builds_one_service_with_ten_handlers` | Le test attend un observateur passif ; la composition en fournit deux : `EventBusCellLensLiveBridge` et `CellLensLinuxRuntimeObserver`. | Désaccord réel entre composition et contrat de cardinalité du test. Décider si les deux fonctions doivent être fusionnées ou si le test doit expliciter deux rôles passifs. Ne pas supprimer arbitrairement un observateur ni leur passivité. |
| `test_composition_bridge_observes_cellular_messages_on_the_scheduler_bus` | La cellule est écrite dans `cells.jsonl`, mais l'événement correspondant est absent de `cell-transport.jsonl`. | Confirme la perte de l'enveloppe transport pour un `CELL_MESSAGE` porteur de cellule. Le même événement doit alimenter les deux projections. |
| Handler lifecycle, E5, Qdrant | Trois assertions échouent sur l'absence de `activity.cell_lens.zone_id`, alors que les statuts, sources et payloads cellulaires ont passé les assertions précédentes. | Les tests exigent trois métadonnées de présentation absentes du contrat commun. Conserver cette distinction ; G décidera d'une métadonnée facultative de projection ou de tests fondés sur l'identité et la classification des groupes, sans rendre `zone_id` obligatoire dans `CellState`. |
| Identité collecteur matériel | Le test exige `state.component_id == collector.COMPONENT_ID`, mais les cellules sont qualifiées par hôte. | Échec reproduit ; le contrat identité-base vs identité d'instance reste à arbitrer. Une assertion distincte doit vérifier la cohérence entre `component_id` et `Event.source`. |
| Producteurs cellulaires périodiques | Les deux tests échouent avant leur scénario sur `Scheduler.__init__() got an unexpected keyword argument 'operational_interval'`. | Désalignement API/test confirmé. La trace ne prouve pas encore le comportement de démarrage/arrêt des producteurs, car le test ne dépasse pas la construction. L'inspection statique antérieure montre que Scheduler ne les démarre/arrête pas dans le chemin 0289. |
| Copilot advisory et workflow trois artefacts | Les fixtures contiennent quatre champs ; l'exécution renvoie `invalid_response:ValueError`, puis les tests échouent en cherchant l'artefact absent. | Cause commune confirmée par trace : payload de test incompatible avec le validateur courant, puis échecs en cascade. Actualiser fixtures et assertions au contrat v2, sans affaiblir la validation. |
| Transport vers endpoint inconnu | `_transport_geometry()` ajoute deux points supplémentaires pour le message à destination inconnue ; le test attend uniquement les deux endpoints observés. | Défaut comportemental confirmé par exécution : une destination non observée ne doit pas produire de segment/particule. La conclusion précédente « déjà présent dans l'arbre » est annulée. |
| Relations de processus | Le test attend deux familles de liens : association processus-ressource hôte et liaison explicite processus-composant ; `_relationship_geometry()` retourne `[]`. | Défaut de projection confirmé. G doit définir deux relations visuelles distinctes : association de ressource hôte et liaison explicite au composant. Elles ne sont pas des tunnels EventBus et ne transfèrent pas la propriété du processus. |
| Satellites de processus | L'appel à `_process_satellite_geometry()` lève `NameError: _unit_hash is not defined`. | Défaut confirmé par exécution. Réutiliser la primitive stable déjà présente dans le layout plutôt que dupliquer le hash. |
| Relations architecturales Scheduler | Le test attend des arêtes entre le Scheduler et ses composants réels ; la fonction renvoie des listes vides. | Défaut confirmé par exécution : la couche de relations déclaratives n'est pas projetée dans la géométrie. La dessiner distinctement des flux de transport observés. |
| Normalisation des processus | Les deux tests échouent : les points ne sont pas regroupés sous `component:linux-process-collector:bareaux`. Les fixtures de ces tests ne fournissent pas explicitement `host_ref`. | L'existence du chemin de normalisation conditionné par `host_ref` ne suffit pas à satisfaire ces cas. Il faut déterminer quelle source légitime fournit l'hôte dans ces observations. Ne pas inventer l'hôte à partir du PID ou du nom du processus. |
| Import `SCHEDULER_RUNTIME_COMPONENT_SPECS` | Les cinq tests de géométrie échouent pendant l'import de `tools.visualize_cell_population_vispy`, avec `ImportError: cannot import name ... from kernel.scheduler (unknown location)`. | Échec d'import reproduit dans cet environnement. La présence textuelle du symbole dans un fichier source ne prouve pas que le module importé à l'exécution l'exporte. Vérifier le paquet réellement résolu, les chemins d'import et l'export public. Aucun des cinq corps de test n'a été exécuté. |

#### Causes racines révisées

- Les deux absences de journal transport sont une même famille : les événements `CELL_MESSAGE` porteurs de `CellState` sont projetés en snapshots mais pas en événements transport.
- Les trois échecs `zone_id` sont trois assertions de métadonnées de présentation ; les cellules et leurs publications EventBus passent les assertions précédentes.
- Les deux erreurs `operational_interval` sont un blocage de construction partagé ; elles ne valident pas encore le cycle de vie producteur.
- Les trois échecs Copilot forment un rejet de schéma partagé et deux conséquences d'artefact manquant.
- Les deux échecs de normalisation processus relèvent de l'identité hôte absente des fixtures ; l'algorithme ne doit pas deviner l'hôte.
- Les cinq erreurs d'import ont une cause commune dans la résolution/export de module et masquent les assertions géométriques propres à ces tests.
- Les échecs transport endpoint inconnu, relation de processus, satellites et relations architecturales sont des défauts de géométrie distincts.

#### Portée de la preuve et état A2

Le rapport complet donne les 23 identifiants de test, les traces et le total exact. Il ne fournit pas le SHA du dépôt ni l'état Git. Il confirme que les 23 tests ont échoué dans l'environnement de l'utilisateur, mais ne permet pas de dire que l'exécution correspond au HEAD documentaire actuel. Les inspections statiques ultérieures sur la branche et ce rapport ne doivent pas être fusionnés en une affirmation de reproduction au même commit.

**A2 — qualification : consolidée avec rapport d'exécution. Clôture sur HEAD courant : en attente.** Il manque uniquement le rattachement de cette exécution à un SHA et, si elle n'est pas récente, une reproduction après mise à jour. Aucun code ni test n'a été modifié dans cette tranche.


### 2026-12-08 — A2 : approfondissement de la géométrie Cell Lens et de la résolution d'import

Cette inspection statique complémentaire porte sur la tête distante de `docs/unification-027x` après intégration du commit F `2c84ea41e7f4cad91c881f3800c4de84509737bb`. Elle affine les conclusions A2 précédentes sans modifier le code applicatif ni les tests.

#### Résolution de `kernel.scheduler`

- L'arbre du dépôt ne contient qu'un paquet `kernel`, situé sous `src/kernel/`. Aucun paquet ou module concurrent nommé `kernel` n'est versionné à la racine.
- `pytest.ini` déclare `pythonpath = src` et `tests/conftest.py` insère également `src` dans `sys.path` si le chemin n'y figure pas déjà.
- `src/kernel/scheduler.py` définit bien `SCHEDULER_RUNTIME_COMPONENT_SPECS` au niveau module. `tools/visualize_cell_population_vispy.py` l'importe directement depuis `kernel.scheduler`.
- `src/kernel/__init__.py` est vide ; le paquet ne réexporte donc pas le symbole, mais cela n'empêche pas l'import direct depuis `kernel.scheduler`.

La trace `cannot import name ... from 'kernel.scheduler' (unknown location)` ne s'explique donc ni par un symbole absent du fichier source, ni par un second paquet `kernel` dans le dépôt. Une collision d'import préchargée, un chemin `src` déjà présent mais mal priorisé, ou un module namespace injecté par l'environnement restent des hypothèses à vérifier. L'inspection distante ne permet pas de les départager : il faut reproduire l'import isolément puis pendant la collecte pytest sur le HEAD exact. Les cinq corps de tests de géométrie restent masqués tant que cet import échoue.

#### Géométrie transport : destination inconnue

Le défaut est confirmé par le flux de données, pas seulement par le commentaire du code :

1. `_transport_component_positions()` ajoute aux participants tous les endpoints non vides des événements, y compris les destinations inconnues.
2. Il attribue ensuite à chaque participant sans cellule observée une ancre synthétique via `_stable_transport_anchor()`.
3. `_transport_geometry()` retrouve donc généralement une position pour la destination inconnue et construit un segment ainsi qu'une particule vers cette ancre.
4. Le traitement « destination inconnue : impulsion à l'origine uniquement » n'est atteint que si aucune position n'existe malgré cette préparation.

Le correctif G devra distinguer les endpoints effectivement observés des simples références présentes dans une enveloppe. Une destination inconnue ne devient pas un composant observé par le seul fait qu'un message la nomme. Les broadcasts restent un cas distinct : leur fan-out ne peut viser que des cellules composant observées dans le journal.

#### Relations de processus : contrats de test à réconcilier

Le code courant sépare deux appels : `_relationship_geometry(points)` pour les relations observées et `_relationship_geometry(points, virtual_only=True)` pour les liaisons virtuelles. Dans l'implémentation actuelle, l'appel par défaut retourne toujours une liste vide ; le chemin `virtual_only` ne dessine que les interactions de type `virtual-process-component-binding`.

Les tests versionnés ne sont pas alignés sur une seule nomenclature :
- un test de `tests/tools/test_visualize_cell_population_vispy.py` attend, dans l'appel par défaut, une association `host-resource-association` et une liaison `explicit-component-process-binding` ;
- les tests plus récents de `tests/visualization/test_cell_lens_vispy_geometry.py` attendent que l'appel par défaut reste vide et que seule la liaison `virtual-process-component-binding` soit dessinée dans le canal virtuel.

Il ne faut pas traiter ces trois noms comme synonymes sans décision contractuelle. G devra préciser les familles relationnelles, leurs identifiants canoniques, leurs cibles visibles et leur canal graphique. En particulier, une association processus-ressource hôte, une liaison explicite processus-composant et une liaison virtuelle ne sont ni un tunnel EventBus ni un transfert de propriété du processus.

#### Relations d'architecture Scheduler

`_architecture_relationship_geometry()` retourne actuellement trois listes vides. Deux attentes doivent néanmoins être conservées ensemble :
- un test attend les relations du Scheduler vers ses composants réels ainsi que les relations Dispatcher vers ses handlers enregistrés ;
- un autre test exige que des dépendances abstraites isolées entre composants (ex. Dispatcher, EventBus, ControlProxy) ne deviennent pas des tunnels actifs.

Ces attentes ne sont pas nécessairement incompatibles. G devra distinguer la composition canonique explicitement portée par `scheduler:main` et les handlers effectivement déclarés, des dépendances générales ou facultatives qui ne prouvent aucun flux actif. Les relations déclaratives, si elles sont dessinées, doivent avoir un style et une sémantique différents des transports EventBus observés. Ne pas transformer toutes les dépendances en tunnels.

#### Satellites de processus

`_process_satellite_geometry()` appelle `_unit_hash()`, mais cette fonction n'est pas définie dans le module VisPy. Une primitive déterministe du même nom existe déjà dans `src/visualization/cell_lens_layout.py`. Le défaut est confirmé statiquement ; G devra réutiliser cette primitive stable ou exposer une primitive commune, sans dupliquer l'algorithme de placement.

#### Normalisation de l'identité hôte des processus

`_identity()` utilise `point.host_ref`, puis `provenance.host_ref`, puis la valeur de repli `unknown-host`. Le collecteur Linux, lui, construit un identifiant typé structuré `process:<host>:<boot_id>:<pid>:<start_ticks>`, un `component_id` qualifié par hôte et une provenance `host_ref`.

Les fixtures historiques qui conservent le format canonique du `process_ref` ou du `cell_id` mais omettent `host_ref` contiennent donc parfois déjà une identité hôte exploitable. G devra décider si ce format d'identifiant constitue une source de repli contractuelle et versionnée. Si oui, l'extraction doit parser uniquement ce format explicite ; elle ne doit jamais deviner l'hôte à partir du PID, du nom du processus ou de la machine d'exécution courante. Si le format n'est pas garanti pour les journaux concernés, le groupe `unknown-host` est la seule qualification sûre.

#### Conséquences pour A2 et G

Les conclusions géométriques doivent désormais être classées ainsi :
- destination inconnue : défaut confirmé dans la préparation des positions d'endpoints ;
- satellites : référence à une primitive absente du module, défaut confirmé ;
- relations de processus : divergence de contrat entre tests anciens et récents, arbitrage nécessaire avant correction ;
- relations Scheduler : absence d'implémentation, avec distinction à formaliser entre composition canonique et dépendances génériques ;
- identité hôte : repli actuel sûr mais insuffisant pour les fixtures à identifiant structuré ; décider si le parsing du format historique est contractuel ;
- import `kernel.scheduler` : symbole et paquet local présents, mais résolution fautive non reproduite et environnement d'import encore indéterminé.

Aucune modification de code, de test ou de configuration n'a été effectuée pendant cette inspection. A2 reste ouvert jusqu'à rattachement du rapport pytest à un SHA et vérification des familles d'échecs sur un checkout identifié. G reste soumis à validation préalable du mainteneur.


### 2026-12-08 — A2 : cycle de vie de l'abonnement EventRecorder

Inspection ciblée de `src/observability/recorder.py`, `src/kernel/event_bus.py` et `tests/observability/test_event_recorder.py` :

- `EventRecorder.__init__()` s'abonne immédiatement à l'observation générale par `event_bus.subscribe(None)` et conserve la file dans `self._queue`.
- `EventBus.unsubscribe(queue, event_type=None)` existe et retire précisément cette file des abonnés généraux.
- `EventBus.publish()` continue à écrire dans chaque file abonnée générale avant le transport cellulaire. Les files sont des `asyncio.Queue()` sans borne.
- `EventRecorder.stop()` annule et joint sa tâche de lecture, puis met `self._task` à `None`, mais ne désabonne jamais `self._queue`.

Le défaut de cycle de vie est confirmé statiquement : après `stop()`, l'EventBus conserve une référence à la file et continue d'y ajouter les événements. Sans consommateur, cette file peut croître sans borne pendant toute la durée de vie du bus. Un nouvel appel à `start()` réutilise la même file et peut donc rejouer les événements accumulés pendant l'arrêt.

Les tests existants couvrent la capture, le plafonnement des enregistrements et un round-trip Scheduler ; ils ne vérifient ni l'absence de réception après arrêt, ni l'absence de croissance de la file, ni la sémantique stop/restart. G devra choisir un contrat explicite : abonnement possédé par le recorder et désabonné à l'arrêt, puis réabonnement contrôlé au redémarrage, ou abonnement possédé jusqu'à la destruction de l'objet avec une politique de file bornée. La solution doit réutiliser `EventBus.unsubscribe`, sans ajouter de bus ou de mécanisme parallèle.

Aucun code ni test n'a été modifié. Ce défaut s'ajoute à la liste A2 des défauts de cycle de vie confirmés par inspection.


### 2026-12-08 — A2 : ordre temporel de la projection des snapshots

Inspection de `latest_snapshot_by_cell()`, de `CellState` et du writer JSONL :

- `latest_snapshot_by_cell()` remplace systématiquement l'entrée d'une cellule par le dernier enregistrement rencontré dans l'itérable. Il ne compare jamais `observed_at`.
- `CellState.__post_init__()` vérifie seulement que `observed_at` est une chaîne non vide. Il n'en valide ni le format ISO-8601, ni le fuseau, ni l'ordre temporel.
- `CellSnapshotJournalWriter.append_many()` écrit les éléments dans l'ordre reçu et ne garantit aucune monotonie temporelle entre appels ou producteurs.

La projection « latest » signifie donc aujourd'hui « dernier enregistrement dans l'ordre du journal », pas nécessairement « état ayant le timestamp observé le plus récent ». Ce comportement peut être valide si l'ordre d'arrivée est explicitement l'autorité de fraîcheur ; ce contrat n'est toutefois pas formulé par les types ni par le writer. Des publications concurrentes ou retardées peuvent produire un ordre d'écriture différent de `observed_at`.

G devra choisir et tester la sémantique :
- conserver le dernier arrivé et renommer/documenter explicitement cette notion ;
- ou sélectionner le timestamp valide le plus récent, avec une politique déterministe pour timestamps invalides, absents, naïfs ou égaux.

Ne pas comparer des chaînes temporelles arbitraires sans validation et normalisation UTC. Les snapshots historiques `CellSnapshot` et les `CellState` doivent être couverts ensemble. Aucun changement de code ou de test n'a été effectué.


### 2026-12-08 — A2 : exactitude du résultat d'écriture du journal cellulaire

Inspection de `CellSnapshotJournalWriter.append_many()` et de ses tests :

- Le chemin nominal incrémente `written` après chaque `handle.write()` et préserve l'ordre d'entrée.
- Si une exception survient pendant la boucle d'écriture, elle est capturée par le `except` externe. Le résultat de secours est construit avec `written_count=0` et `dropped_count=attempted`, sans conserver le nombre de lignes déjà écrites.
- Le test d'erreur existant passe un répertoire comme destination et vérifie uniquement l'échec total. Il ne simule pas une erreur après une ou plusieurs écritures réussies.

En cas d'erreur partielle (par exemple espace disque épuisé après une ligne), le résultat peut donc déclarer zéro écriture alors qu'un préfixe du lot est déjà présent dans le journal. Un appelant qui retente tout le lot peut dupliquer ces lignes. Une écriture interrompue au milieu d'une ligne peut aussi laisser une fin incomplète que le lecteur live ne consommera pas.

G devra définir un résultat fidèle aux écritures effectivement confirmées, distinguer échec total et partiel, et décider de la stratégie de reprise sans promettre une atomicité que l'append JSONL ne fournit pas. Ajouter un test injectant une panne après la première écriture et vérifier la cohérence entre le fichier, `written_count`, `dropped_count` et les erreurs. Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : qualification des contrats cellulaires et distinction câblage / défaut

Cette tranche vérifie `CellState`, `Event`, `DataHandle` et leurs tests contractuels. Elle corrige la qualification trop générale de certaines lacunes : plusieurs mécanismes sont déjà correctement implémentés ; d'autres sont seulement insuffisamment raccordés ou leur sémantique n'est pas encore spécifiée.

#### Contrats déjà correctement protégés

- `CellState` est une dataclass gelée et ses mappings (`activity`, `load`, `freshness`, `provenance`) ainsi que ses enregistrements `interactions` sont copiés puis gelés récursivement.
- Les valeurs des mappings sont sérialisées en JSON avec `allow_nan=False` : NaN, infinis et objets non JSON sont rejetés.
- Les séquences imbriquées sont converties en tuples et les exports `to_json_dict()` produisent des structures indépendantes de l'état interne.
- Le numéro de version de `CellState` rejette explicitement les booléens, qui sont des sous-classes de `int` en Python.
- `DataHandle` rejette également les booléens pour `size_bytes` et `ttl_seconds`, exige des entiers non négatifs/positifs selon le champ, et contrôle ses identifiants, schéma, stockage et empreinte.

Ces protections sont couvertes par des tests de copie, gel récursif, export indépendant, valeurs non finies et champs numériques. Il ne faut pas rouvrir ces mécanismes comme défauts généraux.

#### `Event` : immutabilité externe, contenu mutable

`Event` est une dataclass `frozen=True`, mais son gel ne porte que sur les attributs de premier niveau :
- `data_handles` est normalisé en tuple et les éléments sont validés comme `DataHandle` ;
- `payload` reste de type `Any` et n'est ni copié ni gelé ;
- `metadata` est annoté `Mapping`, mais aucune copie ou conversion en `MappingProxyType` n'est faite dans `__post_init__()`.

Un dictionnaire fourni comme payload ou metadata peut donc être modifié après construction, y compris après publication, et l'observateur peut voir une valeur différente de celle présente au moment de l'émission. C'est une limite concrète de l'immutabilité annoncée par la docstring, mais le contrat ne dit pas si les payloads doivent être des valeurs JSON immuables, des références d'objet internes, ou des enveloppes volontairement mutables.

Qualification : **sémantique contractuelle à décider**, pas correction automatique. G devra préserver les payloads historiques et les objets de réponse éventuels, puis décider si l'immutabilité concerne seulement l'enveloppe, les métadonnées, ou aussi le payload. Ne pas appliquer mécaniquement le gel JSON de `CellState` à tous les événements.

#### Validation temporelle : contrôles partiels et différents

- `CellState.observed_at` est seulement contrôlé comme chaîne non vide. Le contrat n'impose pas actuellement un format ISO-8601 ou un fuseau UTC.
- `DataHandle.created_at` exige une chaîne contenant `T` et se terminant par `Z`, mais ne parse pas réellement la date. Une valeur mal formée peut donc satisfaire ce contrôle de forme.
- `Event.timestamp_ns` est initialisé par `time.monotonic_ns()`, mais aucun contrôle explicite du type ou de la plage n'est fait à la construction.
- `Request.timeout` n'est pas validé : les valeurs négatives, booléennes ou non finies ne sont pas explicitement rejetées par le contrat.

Il faut distinguer le temps monotone local de `Event.timestamp_ns` du temps civil UTC de `observed_at` et `created_at`. G devra spécifier les invariants attendus pour chaque champ avant de renforcer les validations, en tenant compte des fixtures et artefacts historiques.

#### Qualification des points précédemment relevés

Pour éviter de transformer tout élément non raccordé en défaut d'implémentation, le registre A2 adopte les catégories suivantes :

- **Comportement défectueux confirmé** : une fonction raccordée ne respecte pas son propre comportement attendu ou perd une information (ex. destination inconnue matérialisée comme participant observé ; satellites qui appellent une primitive absente ; résultat d'écriture partielle inexact).
- **Raccordement manquant / non câblé** : une capacité existe, mais aucun composant ne la relie au cycle de vie ou au flux concerné (ex. producteurs périodiques disponibles mais pas démarrés/arrêtés par le Scheduler 0289 ; bridge présent mais non activé dans la composition testée). Cela ne prouve pas que le producteur ou le bridge soit lui-même défectueux.
- **Contrat ou test désaligné** : les attentes de tests et le comportement normatif ne définissent pas le même périmètre (ex. cardinalité des observateurs, noms/familles de relations de processus, métadonnées de présentation `zone_id`).
- **Hypothèse non reproduite** : inspection statique insuffisante pour attribuer une cause (ex. résolution de `kernel.scheduler` signalée par le rapport pytest).

En particulier, l'absence de démarrage automatique de `KernelTelemetry` ou de `LinuxHardwareCollector` dans le Scheduler 0289 doit rester qualifiée comme **raccordement manquant à arbitrer**, pas comme panne interne des producteurs. Leurs méthodes `start/stop` existent ; l'architecture ne doit pas introduire un manager parallèle pour les câbler. De même, la présence d'un bridge de journalisation dans le dépôt ne signifie pas qu'il est activé dans toutes les compositions ou tests.

Aucune modification de code ni de test n'a été effectuée dans cette tranche. Les décisions de contrat et de raccordement sont réservées au plan G, soumis à validation du mainteneur.


### 2026-12-08 — A2 : contrat historique CellSnapshot et événements d'observation

La comparaison avec le contrat cellulaire récent révèle des écarts ciblés entre `CellState` et les structures historiques `CellSnapshot` / `CellObservationEvent`.

#### `CellSnapshot` : gel superficiel des mappings

- La dataclass est `frozen=True`, et les champs numériques `score`, `age`, `cost` sont contrôlés comme nombres finis ; les booléens sont rejetés.
- Les âges et coûts négatifs sont rejetés.
- En revanche, `activity`, `load`, `freshness`, `provenance` et `interactions` sont seulement contrôlés comme mappings, sans copie ni gel récursif.
- Les tests vérifient l'immutabilité des attributs de premier niveau, mais pas la mutation des mappings fournis au constructeur ou des valeurs imbriquées.

La docstring « Immutable observation snapshot » est donc plus forte que la garantie réelle : les attributs sont gelés, mais leur contenu mutable peut encore changer après construction. C'est un défaut de protection contractuelle confirmé, contrairement à `CellState` qui implémente déjà le gel récursif.

#### `CellObservationEvent` : validation numérique incomplète

- La dataclass vérifie l'identité, le type d'événement et la présence de `observed_at`.
- Elle rejette les valeurs négatives de `age` et `cost`, mais ne valide pas explicitement que `score`, `age` et `cost` sont des nombres finis.
- Les comparaisons `age < 0` et `cost < 0` ne rejettent pas les NaN ; les valeurs infinies ne sont pas explicitement exclues. Les booléens peuvent également passer les comparaisons.
- `from_mapping()` convertit les champs en `float`, ce qui normalise certains types mais ne garantit pas la finitude.

Les tests vérifient le gel de la dataclass et les types d'événements, mais pas NaN, infinis, booléens ou valeurs numériques non conformes. Ce défaut ne doit pas être généralisé à `CellState` ni à `CellSnapshot`, qui ont déjà des contrôles de finitude.

#### `CellTransportEvent` : validation plus stricte, mais désérialisation coercitive

Le transport valide explicitement `timestamp_ns`, `data_handle_count`, `data_bytes`, les booléens et les identifiants de handles. Toutefois, `from_mapping()` convertit plusieurs champs avec `int(...)` avant validation, ce qui peut tronquer une valeur décimale au lieu de rejeter l'entrée originale. `issue_number` et `cycle_ordinal` vérifient le booléen et la borne minimale, mais ne contrôlent pas directement le type entier dans le constructeur. À qualifier par tests ciblés avant de changer la compatibilité des journaux existants.

#### Décisions G à préparer

- Réutiliser la stratégie de copie/gel récursif déjà éprouvée de `CellState` pour `CellSnapshot`, si l'immuabilité profonde est bien l'invariant attendu des snapshots historiques.
- Aligner `CellObservationEvent` sur les validations numériques finies de `CellSnapshot`, sans imposer de plage métier arbitraire à `score`.
- Pour `CellTransportEvent`, valider les valeurs brutes avant toute coercition et définir la compatibilité avec les anciens journaux.
- Garder séparés les contrats d'observation historiques et le message cellulaire `CellState` : leur convergence ne doit pas effacer les champs ou sémantiques propres à chacun.

Aucun code ni test n'a été modifié. Ces écarts sont des défauts de validation/protection confirmés par lecture du code ; la politique de migration et de compatibilité reste à décider en G.


### 2026-12-08 — A2 : raccordement effectif des producteurs au Scheduler 0289

Cette tranche distingue les producteurs autonomes, leur usage direct par l'observateur Cell Lens et leur éventuel démarrage périodique. Les méthodes `start/stop` d'un producteur ne prouvent pas qu'elles font partie du cycle de vie du Scheduler.

#### Scheduler et KernelTelemetry

- `Scheduler.__init__()` accepte un `TelemetryRecorder` et utilise `KernelTelemetry()` par défaut. Le Scheduler appelle effectivement ses méthodes de mesure (`record_enqueue`, `record_dequeue`, `record_dispatch_*`, `record_context_tick`, etc.) : KernelTelemetry est donc raccordé comme collecteur des métriques de queue et dispatch.
- `KernelTelemetry` possède aussi `to_cell_state()`, `publish_cell_state()` et une boucle périodique pilotée par `start(event_bus)`, avec `stop()`. Aucun appel à ces deux dernières méthodes n'apparaît dans `Scheduler.run()`, `_finalize()` ou le service OpenRC 0289. La publication cellulaire autonome de KernelTelemetry existe donc, mais elle n'est pas câblée dans ce cycle de vie.
- `Scheduler._finalize()` arrête uniquement le Scheduler et sa tâche d'horloge de contexte ; il ne tente pas d'arrêter de producteur périodique qu'il n'a pas démarré.

Qualification : **raccordement manquant / non câblé**, pas panne de KernelTelemetry. Son rôle de recorder est actif ; son rôle de producteur cellulaire périodique ne l'est pas dans la composition 0289. G devra décider si cette publication fait partie du contrat du noyau autonome ou si les états Scheduler déjà publiés suffisent. Ne pas appeler `start/stop` sur tout objet `TelemetryRecorder` sans contrat explicite : l'interface actuelle est plus générale que KernelTelemetry.

#### LinuxHardwareCollector et Cell Lens

- `build_autonomous_scheduler()` injecte explicitement un `LinuxHardwareCollector` dans le Scheduler. Le constructeur générique de Scheduler accepte toutefois `hardware_collector=None` et ne démarre pas son producteur périodique.
- `LinuxHardwareCollector` possède bien `start/stop` et publie ses états cellulaires à intervalle régulier lorsqu'on utilise ces méthodes. Le chemin 0289 ne les appelle pas.
- À la place, `AutonomousSchedulerCellLens0289` raccorde le bridge et `CellLensLinuxRuntimeObserver` au même EventBus du Scheduler. L'observateur prend un premier snapshot au démarrage, puis un nouveau snapshot après une publication d'état de composant terminée. Il appelle directement `collect()` et `to_cell_states()` ; il ne lance ni polling autonome ni contrôle de processus.
- L'observateur ignore ses propres publications processus/matériel et les états `running` des opérations OpenVINO/inference/Qdrant, afin d'éviter les scans récursifs et de privilégier le snapshot après opération. Son abonnement est retiré à l'arrêt.
- Le runner OpenRC construit le Scheduler, raccorde Cell Lens avant de démarrer le service Scheduler, puis arrête Cell Lens dans son `finally`. Le service OpenRC conserve la responsabilité du seul processus Scheduler ; Cell Lens reste un consommateur passif optionnel.

Qualification : le collecteur matériel est **effectivement utilisé par le chemin événementiel Cell Lens**, mais son publisher périodique n'est pas câblé. Ce n'est pas une panne du collecteur. L'injection explicite du matériel est une précondition du constructeur 0289 ; si elle manque, le runner journalise l'échec Cell Lens et continue le Scheduler, conformément au caractère non bloquant de l'observation.

#### Identité du producteur matériel

`LinuxHardwareCollector.COMPONENT_ID` est une identité de base non qualifiée, alors que `to_cell_states()` construit `component_id` avec le suffixe hôte (`component:linux-hardware-collector:<host>`). Le test qui exige l'égalité directe avec la constante échoue donc, tandis qu'un autre test attend la forme qualifiée. Cela ne démontre pas une erreur de collecte CPU/mémoire : c'est un **contrat d'identité / test désaligné** à arbitrer (identité de classe, identité d'instance ou identité de source). La source EventBus doit continuer à correspondre au `component_id` de la cellule.

#### Composition installée 0287

La composition installée crée deux observateurs passifs distincts : `EventBusCellLensLiveBridge` et `CellLensLinuxRuntimeObserver`. Le premier journalise les événements et les cellules ; le second échantillonne les ressources/processus. Le test qui exige exactement un observateur n'est donc pas aligné sur la composition actuelle. Il faut préserver les deux responsabilités et leur passivité ; G décidera si le contrat expose deux observateurs ou une seule unité de composition qui les possède. Aucune fusion ne doit être faite uniquement pour satisfaire une cardinalité historique.

### 2026-12-08 — A2 : ingestion et persistance des observations Cell Lens

#### Flux réellement raccordé

- `EventBus.publish()` diffuse chaque événement aux abonnés observateurs généraux, puis distribue uniquement les `CELL_MESSAGE` aux boîtes de réception ciblées ou broadcast. L'admission et l'exécution restent hors du bus.
- `EventBusCellLensLiveBridge` s'abonne au flux observateur général. Pour un `CELL_MESSAGE` dont le payload est un `CellState` (ou son mapping JSON), il écrit le snapshot dans `cells.jsonl`, mais exclut explicitement cet événement de `cell-transport.jsonl`. Pour les autres événements, il construit une observation de transport avec source, destination, corrélation, type et métadonnées disponibles.
- Cette exclusion explique les deux échecs du rapport pytest où un `CELL_MESSAGE` porteur de `CellState` crée le journal de cellules mais aucun journal transport. Ce n'est pas un défaut d'ouverture de fichier : c'est une **règle de projection explicite** qui diverge de l'attente de ces tests.
- La doctrine mainteneur demande que messages ciblés/diffusés, réponses corrélées et observation coexistent sur le même EventBus. G doit préciser si chaque publication `CELL_MESSAGE` de CellState doit aussi produire une ligne de transport (même si elle représente simultanément une donnée de cellule), ou si seules certaines catégories de messages constituent des arêtes de transport. Ne pas modifier le bus ni créer un canal parallèle pour résoudre ce désaccord.
- `CellLensLinuxRuntimeObserver` écoute les `CELL_MESSAGE` de composants, filtre les cellules processus/matériel et les états intermédiaires explicitement exclus, puis publie les snapshots processus et matériel sur le même EventBus. Le bridge reçoit ces publications cellulaires pour le journal de snapshots ; la projection transport les exclut actuellement selon la même règle.

#### Écritures et politique d'erreur

- `CellSnapshotJournalWriter` est une projection JSONL append-only, distincte de l'autorité durable PostgreSQL. Son résultat d'écriture partielle est déjà qualifié dans la section précédente : une exception après des écritures réussies peut être rapportée comme zéro ligne écrite, ce qui rend une reprise aveugle susceptible de dupliquer un préfixe.
- `CellTransportJournalWriter.append()` effectue un append direct et laisse remonter les erreurs. Le bridge les intercepte, incrémente son compteur de pertes et conserve le détail dans sa liste d'erreurs ; il ne retente pas l'événement après l'acquittement de sa file.
- Pour les snapshots, le bridge exploite le résultat best-effort du writer et accumule les erreurs/dropped counts. Ces journaux sont des projections d'observation, pas une file durable de reprise. G devra confirmer si la perte best-effort est le contrat voulu ou si un mécanisme de reprise borné est requis ; ne pas présenter cette projection comme une garantie de persistance durable.
- `read_cell_snapshot_jsonl()` expose les lignes tentées, les lignes rejetées et les erreurs ; en mode best-effort, une ligne invalide est ignorée et signalée, tandis que le mode strict échoue. Le lecteur live ne consomme que les lignes terminées par un saut de ligne et laisse une ligne finale incomplète à son offset de départ.
- `read_cell_transport_jsonl()` conserve également l'offset avant une ligne incomplète, mais une ligne complète mal formée fait remonter l'erreur au lieu de produire un résultat best-effort. Les deux lecteurs n'offrent donc pas la même politique de tolérance.

#### Handoff historique d'observations

`cell_recorder_handoff.py` est un chemin de compatibilité/dry-run distinct du bridge EventBus en direct : il lit des `CellObservationEvent`, les convertit en `CellSnapshot`, écrit le journal puis le relit. En mode non strict, `read_recorded_cell_observation_events()` accumule les erreurs de lignes dans une liste locale sans les exposer, et masque aussi les erreurs d'ouverture/lecture. Le dry-run peut alors recevoir un tuple vide sans erreur de lecture, écrire/rejouer zéro snapshot et conclure à tort que le handoff est valide. C'est un **défaut de compte rendu d'ingestion confirmé par inspection** ; il faut propager les erreurs de lecture dans le résultat, sans confondre une entrée vide valide avec une entrée illisible ou partiellement rejetée.

Aucun code ni test n'a été modifié. Les décisions de raccordement périodique, de projection transport des cellules, de reprise après erreur et de tolérance des lecteurs restent à intégrer au plan G. 

### 2026-12-08 — A2 : second rapport pytest reçu

Un second rapport utilisateur, exécuté en 40,46 s, confirme **23 échecs et 1 960 réussites**. Les 23 noms de tests en échec et les causes visibles correspondent au rapport précédent (exécuté en 43,91 s). Les traces confirment notamment :
- les deux absences de fichier transport après publication d'un `CELL_MESSAGE` portant un `CellState` ;
- l'écart de cardinalité des deux observateurs dans la composition installée ;
- les assertions `zone_id` absentes du contrat cellulaire ;
- les tests producteurs qui attendent un argument Scheduler `operational_interval` non accepté par l'API actuelle ;
- les attentes d'identité matérielle non qualifiée ;
- les trois échecs Copilot en cascade dus aux fixtures de réponse rejetées ;
- les défauts de géométrie et l'erreur d'import VisPy qui masque plusieurs corps de tests.

Le mainteneur a précisé que cette exécution de 40,46 s a été réalisée sur le commit `15d5eb167343c9f9fade2b0a4ee6577ef01a7a2c` (`docs(a2): rectifier les conclusions selon traces pytest`). Le rapport de 43,91 s transmis précédemment n'est pas automatiquement rattaché à ce même SHA ; cette précision porte sur le second rapport.

La vérification de l'historique Git établit que `15d5eb16` est l'ancêtre du HEAD documentaire `5e067007aeb2fb49421da9b300bd8972ec3ea332`. Les sept commits qui les séparent ne touchent que `doc/DEVELOPMENT_CONTRACT.md` ; aucun fichier applicatif, test ou configuration d'exécution n'a changé dans cet intervalle. Les résultats **23 failed, 1 960 passed** sont donc rattachés à un SHA précis et restent applicables au même état applicatif présent au HEAD documentaire actuel.

**A2 — preuve d'exécution rattachée : acquise pour le rapport de 40,46 s sur `15d5eb16`.** La clôture globale d'A2 reste conditionnée à l'achèvement des inspections restantes et à la préparation du plan G ; elle n'est plus bloquée par l'absence de SHA pour ce second rapport. Aucun changement de code ou de test n'a été effectué.


### 2026-12-08 — A2 : cohérence du curseur d'ingestion incrémentale

Inspection de `src/context/cell_recorded_observation_ingest.py` et de ses tests : le chemin d'ingestion historique possède un état d'offset persistant, mais la progression de cet état n'est pas transactionnellement liée à l'écriture du journal.

#### Défaut confirmé : offset validé malgré échec d'écriture best-effort

`ingest_recorded_observation_events_to_cell_journal()` lit les événements à partir de l'offset enregistré, dérive les snapshots, appelle le writer best-effort, puis sauvegarde systématiquement `read_result.next_offset`. En mode non strict, `CellSnapshotJournalWriter` peut retourner un résultat avec zéro ou quelques lignes écrites et des erreurs ; l'ingestion sauvegarde tout de même l'offset situé après les lignes source lues.

Conséquence : si l'écriture du journal échoue totalement, les événements sont considérés comme consommés et ne seront pas relus au prochain passage. En cas d'écriture partielle, le préfixe éventuellement écrit et le suffixe perdu ne sont pas distingués par le curseur source ; une simple reprise ne garantit donc ni absence de perte ni absence de doublon. Le résultat de l'ingestion expose les erreurs et compteurs, mais cette visibilité ne restaure pas les événements perdus.

Qualification : **défaut comportemental confirmé par inspection**. Le curseur doit progresser seulement selon une politique explicite liée à la persistance effective. G devra arbitrer l'atomicité ou le protocole de reprise (par exemple checkpoint après écriture confirmée, écriture idempotente ou journal intermédiaire), sans prétendre qu'un simple déplacement de l'appel de sauvegarde suffit à résoudre les écritures partielles.

#### Défaut confirmé : ligne source finale incomplète consommée

Contrairement au lecteur live des snapshots, qui conserve l'offset d'une ligne sans saut de ligne final, `read_recorded_observation_events_from_offset()` traite toute chaîne non vide retournée par `readline()` comme une ligne complète. En mode best-effort, une ligne JSON partielle est comptée comme rejetée, puis `next_offset` reste placé après elle. Si le producteur complète ensuite cette ligne, le prochain passage commence après les octets déjà rejetés : l'événement ne peut plus être reconstitué.

Qualification : **défaut de gestion des écritures append concurrentes confirmé par inspection**, sous le contrat JSONL incrémental. Le lecteur doit retenir l'offset de début tant que le séparateur de ligne n'est pas présent, comme le tail reader des snapshots. Les tests actuels couvrent l'append de lignes complètes mais pas une ligne partielle complétée lors d'un passage ultérieur.

#### Limite de détection de remplacement/troncature du fichier source

L'état persistant identifie la source uniquement par sa chaîne de chemin et son offset. Si le fichier est remplacé ou tronqué en conservant le même chemin, l'état existant n'est pas réinitialisé. Lorsque l'offset enregistré dépasse la nouvelle taille, `seek(offset)` place simplement la lecture en fin de fichier ; les nouvelles lignes situées avant cet offset ne sont pas relues. Si le nouveau fichier grandit ensuite au-delà de l'ancien offset, seule sa suffixe située après cet offset sera ingérée.

Qualification : **limite de robustesse confirmée par inspection**, dépendante de la politique de rotation/troncature de la source. Les tests vérifient le changement de chemin, pas le remplacement ou la troncature au même chemin. G doit décider si la source est contractuellement append-only et immuable en identité, ou si l'état doit aussi porter un marqueur de génération/identité et détecter une réduction de taille. Ne pas réinitialiser silencieusement l'offset sans politique évitant doublons et pertes.

#### Couverture actuelle et portée

Les tests présents couvrent l'ingestion initiale, l'absence de doublon sur une seconde lecture sans nouvel append, l'append de lignes complètes, le rejet best-effort d'une ligne mal formée et la remise à zéro lors d'un changement de chemin. Ils ne couvrent pas l'échec du writer avec progression de l'offset, l'écriture partielle, la ligne finale incomplète, ni la troncature/remplacement au même chemin.

Ces constats concernent le chemin d'ingestion historique `CellObservationEvent → CellSnapshot → journal JSONL`. Ils ne démontrent pas une défaillance de l'autorité durable PostgreSQL et ne doivent pas être extrapolés au chemin EventBus direct. Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : replay du journal de transport et files d'observation

Inspection de CellTransportJournalWriter, read_cell_transport_jsonl(), du bridge EventBus→Cell Lens et des deux points d'entrée du visualiseur VisPy (chargement initial et poll_tail()).

#### Défaut confirmé : une ligne transport invalide bloque le replay

read_cell_transport_jsonl() décode chaque ligne terminée par un saut de ligne directement avec CellTransportEvent.from_json_line(). Il ne possède ni mode best-effort, ni résultat d'erreurs/rejets, ni numéro de ligne fautive. Une ligne JSON complète invalide — y compris une ligne blanche — lève une exception et interrompt la lecture au lieu de permettre de poursuivre sur les enregistrements suivants.

Le visualiseur appelle ce lecteur en boucle au démarrage pour charger l'historique, puis dans poll_tail() à chaque rafraîchissement live. Au démarrage, l'exception remonte dans l'initialisation du visualiseur ; en live, elle interrompt le callback avant mise à jour du curseur et du graphe. Comme le curseur reste au début de la ligne fautive, les lectures suivantes rencontrent le même enregistrement et ne peuvent pas atteindre les événements valides ajoutés après lui.

Qualification : **défaut de robustesse du replay confirmé par inspection**. G doit décider une politique explicite : résultat best-effort avec offset de progression et erreurs visibles, mode strict configurable, ou arrêt signalé avec moyen de reprise/contournement. Il ne faut pas ignorer silencieusement les événements rejetés.

#### Limite confirmée : absence du fichier et journal vide sont confondus

Si le chemin n'existe pas, read_cell_transport_jsonl() retourne un tuple vide et conserve l'offset demandé. Le même résultat représente donc un journal réellement vide ou un fichier absent. Cela peut être un choix acceptable pour un journal transport optionnel créé à la première publication, mais le résultat ne permet pas de diagnostiquer une suppression ou un mauvais chemin.

Qualification : **ambiguïté de diagnostic**, pas preuve à elle seule d'une perte de données. G doit décider si l'absence du journal est un état normal de démarrage ou une erreur selon le mode d'exécution.

#### Limite confirmée : troncature ou rotation au même chemin non détectée

Le lecteur effectue seek(offset) sans comparer l'offset à la taille courante du fichier ni identifier sa génération. Si un journal déjà suivi est tronqué ou remplacé au même chemin avec une taille inférieure au curseur, la lecture repart après la nouvelle fin et retourne aucun événement ; les nouveaux octets ajoutés avant l'ancien offset ne seront pas relus. C'est le même défaut de détection de rotation que celui observé dans l'ingestion incrémentale historique, mais sur le chemin de lecture du transport.

Qualification : **limite de robustesse confirmée par inspection**, sous réserve du contrat de rotation des journaux. Le visualiseur n'implémente pas de politique de rotation/repositionnement.

#### Files EventBus : passivité sans backpressure ni borne mémoire

EventBus.subscribe() crée une asyncio.Queue() sans maxsize. Le bridge s'abonne à tous les événements, puis traite sa file séquentiellement, avec un append disque via asyncio.to_thread() pour chaque événement. Si le débit de publication dépasse durablement le débit d'écriture, la file peut croître sans borne. publish() ne subit pas de backpressure de cette file non bornée ; le bridge ne définit ni plafond, ni politique de rejet, ni compteur de profondeur/retard.

Cela ne contredit pas la passivité du bridge et ne prouve pas une perte actuelle : c'est un **risque de croissance mémoire confirmé par construction**. G devra arbitrer une capacité bornée et une politique de débordement/diagnostic compatible avec le rôle passif de l'observateur. Ne pas faire de l'observateur une autorité de contrôle ni modifier le transport cellulaire pour contourner ce problème.

#### Couverture et portée

Les tests transport couvrent le round-trip d'un événement, la conservation d'une ligne finale incomplète jusqu'à l'arrivée du saut de ligne, un CELL_MESSAGE ciblé avec métadonnées DataHandle et un rapport opérationnel Git. Ils ne couvrent pas les lignes complètes invalides ou blanches, les erreurs d'accès au fichier, la troncature/rotation pendant le tail, ni la saturation d'une file d'observation.

Le bridge exclut actuellement du journal transport les CELL_MESSAGE dont le payload est un CellState, tout en écrivant leur état dans le journal snapshots. Ce choix de projection est déjà identifié comme arbitrage G face aux traces pytest et à la doctrine du bus canonique ; cette inspection ne le requalifie pas en défaut interne du lecteur.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : corrélation des demandes cellulaires et cycle de vie des observateurs

Inspection de `src/contracts/event.py`, `src/kernel/event_bus.py`, du dispatcher, des tests de demandes/réponses et de `src/observability/recorder.py`.

#### Contrat observé : corrélation locale par Future attaché à la demande

`EventBus.request()` crée un `Future`, génère un `correlation_id` UUID, attache les deux à un `Event` et attend directement ce Future avec `asyncio.wait_for()`. `EventBus.reply()` reprend le `correlation_id`, renseigne `metadata["in_reply_to"]` avec l'identifiant de la demande, publie la réponse puis résout le Future attaché à l'objet demande.
Il n'existe pas de table centrale de corrélation ni de routage de réponses par recherche de `correlation_id` : la liaison est portée par le Future présent sur l'événement demande. Cette conception évite de faire de l'EventBus un ordonnanceur ou un gestionnaire global de requêtes. Le test Scheduler de demandes concurrentes répond volontairement dans l'ordre inverse et confirme que les Futures restent associés à leurs demandes respectives.
Qualification : **mécanisme local cohérent et couvert pour la concurrence et le retour normal**. Ne pas introduire un registre de corrélation parallèle sans besoin démontré.

#### Limite de contrat : Request.timeout n'est pas validé de façon autonome
Le dataclass `Request` accepte tout `timeout: float` sans validation. `EventBus.request()` vérifie seulement `timeout <= 0` sur son propre argument avant de créer le Future ; ce contrôle n'est pas partagé par les demandes construites directement puis émises par le Scheduler. Il ne rejette pas explicitement les booléens ni les valeurs non finies. Le timeout effectif de `EventBus.request()` est d'ailleurs appliqué à partir de son argument, tandis que `Request.timeout` est une donnée attachée à l'événement et n'est pas appliquée par `EventBus.reply()`.
Qualification : **désalignement de contrat confirmé par inspection** entre le champ `Request.timeout` et le contrôle du chemin utilitaire `EventBus.request()`. G devra décider si le timeout appartient au contrat Request (validation finie, numérique, strictement positive et usage uniforme) ou s'il n'est qu'une indication portée par certains appelants. Ne pas supposer que le Scheduler expire automatiquement toutes les demandes à partir de ce champ.

#### Limite de cycle de vie : réponse tardive après expiration
Sur le chemin `EventBus.request()`, expiration ou annulation annule le Future et annule la livraison memfd encore détenue par le bus. Si le composant répond ensuite avec l'objet demande original, `EventBus.reply()` constate que le Future est déjà résolu/annulé et lève `RuntimeError` avant de publier la réponse. Cette protection évite une seconde résolution, mais le comportement de la réponse tardive n'est pas documenté comme contrat observable et n'a pas de test dédié. Le test Scheduler existant vérifie l'expiration du Future côté appelant, pas l'arrivée ultérieure d'une réponse.

Qualification : **garde-fou présent, politique de réponse tardive non spécifiée et non testée**. G devra décider si cette réponse doit être rejetée avec diagnostic, publiée comme événement tardif sans résoudre le demandeur, ou traitée autrement. Ne pas confondre cela avec une collision de corrélation.

#### Limite : validation de la réponse attachée à l'objet demande, pas du correlation_id global

`EventBus.reply()` exige un canal Future attaché et vérifie qu'il n'est pas déjà résolu. Il construit ensuite la réponse à partir du même objet demande : destination égale à la source de la demande, même `correlation_id`, et `in_reply_to` égal à l'identifiant de demande. Il ne recherche pas une demande par correlation_id, ne compare pas une réponse entrante à une table d'attente et ne détecte pas les réutilisations de correlation_id dans des événements construits manuellement. Les identifiants générés par `EventBus.request()` sont UUID, mais `Event.correlation_id` reste facultatif et libre pour les événements construits directement.

Qualification : **limite de portée du mécanisme, pas défaut démontré du flux local actuel**. Le contrat de corrélation doit préciser que l'association est l'objet demande/Future ; si une garantie d'unicité ou de déduplication inter-composants est nécessaire, elle devra être explicitement portée par le protocole d'échange concerné, sans présumer qu'elle existe déjà dans l'EventBus.

#### EventRecorder : fuite d'abonnement confirmée, distincte de la corrélation

L'inspection de `EventRecorder` confirme que l'abonnement général est créé dans le constructeur, avant `start()`. `stop()` annule et joint la tâche de lecture, mais ne désabonne pas `self._queue` de l'EventBus. Après arrêt, les publications continuent donc à remplir la file sans consommateur ; un redémarrage réutilise cette file et peut traiter les événements accumulés pendant l'arrêt. Le plafond `max_records` limite uniquement l'historique conservé, pas la file d'entrée.

Qualification : **défaut de cycle de vie et risque de croissance mémoire confirmés par inspection**. Le mécanisme existant `EventBus.unsubscribe(queue, None)` permet de retirer cet abonnement. G devra définir le couple stop/restart (désabonnement puis réabonnement, ou autre politique explicite) et tester l'absence d'accumulation pendant l'arrêt. Ce constat recoupe le problème des files observateurs non bornées, mais identifie en plus un abonnement orphelin propre au recorder.

#### Couverture actuelle et portée

Les tests couvrent la réponse normale, le transport des DataHandle, les demandes simultanées avec réponses inversées, le maintien d'une demande Scheduler jusqu'au timeout du Future, et la capture d'événements par EventRecorder. Ils ne couvrent pas les réponses tardives après expiration, la validation de valeurs `Request.timeout`, la réutilisation de correlation_id dans des événements construits manuellement, ni le stop/restart et l'absence de réception par EventRecorder arrêté.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : cycle de vie du bridge EventBus / Cell Lens

Inspection de `src/context/event_bus_cell_lens_live_bridge_0284.py`, de ses writers JSONL, de `AutonomousSchedulerCellLens0289`, de l'EventBus canonique et des tests de bridge et d'intégration 0289.

#### Séquence normale start / flush / stop

`start()` s'abonne à la file générale de l'EventBus puis lance le consommateur asynchrone. `flush()` attend `queue.join()`. `stop()` retire d'abord l'abonnement, attend le vidage de la file, annule et joint ensuite le consommateur, puis remet tâche et file à `None`. Le retrait préalable de l'abonnement ferme la fenêtre d'arrivée de nouveaux événements pendant le drainage. Le consommateur appelle `task_done()` dans un `finally` pour chaque événement qu'il a retiré.

Qualification : **séquence nominale cohérente à l'inspection**. Le bridge est passif : il ne publie pas sur l'EventBus et n'intervient pas dans le chemin de décision Scheduler. L'intégrateur 0289 arrête l'observateur runtime avant le bridge, conformément au commentaire et au test d'intégration.

#### Reprise après arrêt et idempotence : couverture incomplète

Un appel à `start()` lorsque la tâche est active est ignoré. Après un `stop()` normal, tâche et file sont remises à `None`, donc un nouveau démarrage crée un nouvel abonnement et une nouvelle tâche. Les compteurs et la liste d'erreurs restent cumulatifs sur la durée de vie de l'objet. Les tests couvrent le démarrage, le drainage et l'arrêt nominal, mais pas un cycle start/stop/start, les appels répétés, ni les appels concurrents à stop.

Le code ne prévoit pas de chemin de récupération explicite si la tâche consommateur se termine de manière inattendue alors que sa file reste abonnée. Dans ce cas, un nouvel appel à start pourrait remplacer la référence de file sans retirer l'ancien abonnement ; ce scénario n'est pas reproduit par les tests et ne doit pas être qualifié de panne constatée.

Qualification : **hypothèse de robustesse non reproduite et couverture manquante**. G devra ajouter des tests de cycle de vie et décider du comportement si le consommateur s'arrête anormalement. Ne pas affirmer qu'un défaut survient sur le chemin nominal.

#### Arrêt et drainage : attente sans borne temporelle

`stop()` attend `queue.join()` sans délai maximal. Le consommateur traite chaque événement séquentiellement et attend les écritures synchrones déportées dans `asyncio.to_thread()`. Si une opération d'écriture reste bloquée, le drainage et donc l'arrêt restent en attente. Le retrait de l'abonnement empêche la file de continuer à grossir pendant cet arrêt, mais ne borne ni la durée du drainage ni celle d'une écriture déjà engagée.

Qualification : **limite de disponibilité confirmée par construction**, pas preuve qu'une écriture se bloque dans l'environnement courant. G devra arbitrer entre arrêt drainant sans perte, délai configurable avec diagnostic et arrêt forcé explicitement comptabilisé. Ne pas abandonner silencieusement les événements en attente.

#### Erreurs d'écriture : isolation correcte, diagnostic cumulatif non borné

L'écriture du journal transport est protégée par un `try/except` local : une erreur augmente `dropped_count` et ajoute un message à `errors`, sans empêcher la tentative d'écriture d'un éventuel `CellState` dans le journal de snapshots. Le writer de snapshots retourne un résultat best-effort avec compteurs et erreurs ; le bridge agrège ces résultats. Les erreurs ne remontent donc pas au producteur EventBus, conformément au rôle passif et au test d'échec d'écriture.

En revanche, `_errors` conserve tous les messages sans plafond ni mécanisme de purge, alors que `max_records` n'existe pas pour cette liste et ne concerne pas ce bridge. Une défaillance disque répétée peut donc faire croître la mémoire du diagnostic même si la file est drainée. Les compteurs sont cumulatifs ; `stats.ok` reste faux dès qu'une erreur ou une perte a été enregistrée.

Qualification : **isolation du producteur confirmée ; risque de croissance de la mémoire diagnostique confirmé par inspection**. G devra choisir une rétention bornée des erreurs (avec compteurs cumulatifs et éventuellement dernier message) sans masquer les pertes.

#### Écritures et compteurs

Le journal transport utilise `CellTransportJournalWriter.append()`, qui ouvre le fichier en mode append et écrit une ligne JSONL par événement. Le bridge incrémente `transport_written_count` après retour normal de cet append ; les exceptions sont comptées comme pertes. Le journal de snapshots retourne un résultat détaillé permettant de comptabiliser écritures, pertes et erreurs. Il n'y a pas de transaction atomique commune entre les deux journaux, ni de batch commun : ce sont deux projections indépendantes. Une réussite de l'un ne garantit donc pas la réussite de l'autre.

Le test de défaillance fourni provoque un échec du journal de snapshots, mais ne teste pas séparément un échec du seul journal transport, une erreur intermittente suivie d'une reprise, ni une interruption pendant l'écriture d'une ligne. Ne pas déduire une garantie de transaction ou de reprise entre les deux journaux.

#### File d'observation et intégration 0289

L'EventBus crée les files d'observation par `asyncio.Queue()` sans `maxsize`. Le bridge lit une file générale et effectue séquentiellement une écriture transport puis, si applicable, une écriture snapshot. Il n'existe ni politique d'overflow, ni mesure de profondeur/retard de file. Le drainage à l'arrêt ne limite pas la croissance pendant le fonctionnement si le débit de publication dépasse durablement le débit d'écriture. Ce risque est déjà relevé dans la section A2 sur replay et files d'observation ; cette inspection confirme le mécanisme côté consommateur sans le requalifier en perte déjà observée.

L'intégrateur `AutonomousSchedulerCellLens0289.start()` démarre le bridge avant l'observateur runtime et, en cas d'erreur, tente le nettoyage via `stop()`. Son `stop()` arrête l'observateur puis le bridge et consigne séparément les exceptions. L'intégration reste optionnelle et passive ; aucune autorité de gestion de composants n'est ajoutée.

#### Couverture constatée

Les tests couvrent le chemin nominal, la capture requête/réponse corrélée, la conservation de CellState, les métadonnées transport, un échec d'écriture snapshot qui ne remonte pas au producteur, et l'intégration Scheduler 0289. Ils ne couvrent pas start/stop/start, stop répété ou concurrent, tâche consommateur terminée anormalement, blocage d'écriture pendant flush, échec isolé du journal transport, reprise après erreur, croissance de la liste d'erreurs ou saturation de la file.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : démarrage partiel et nettoyage de l'intégration Cell Lens 0289

Inspection de `src/context/autonomous_scheduler_cell_lens_0289.py`, de `CellLensLinuxRuntimeObserver` et de `tests/context/test_autonomous_scheduler_cell_lens_0289.py`.

#### Démarrage et rollback

L'intégrateur démarre le bridge avant l'observateur. Il ne positionne `started=True` qu'après le retour des deux démarrages. Si une exception survient, elle est ajoutée à `errors`, puis `stop()` tente systématiquement d'arrêter l'observateur et le bridge dans cet ordre. Cette séquence couvre le cas où le bridge a déjà démarré mais où l'observateur échoue ensuite. Les deux arrêts sont protégés séparément : l'échec du premier n'empêche pas la tentative du second.

Le démarrage absorbe toutefois l'exception initiale au lieu de la propager. L'appelant doit consulter `started` et `errors` pour distinguer un démarrage effectif d'un démarrage avorté. Le contrat public ne rend pas cette convention explicite dans son API.

Qualification : **rollback partiel prévu par conception ; signalement du démarrage échoué à clarifier**. Aucun défaut de démarrage n'a été reproduit.

#### Nettoyage de l'observateur

`CellLensLinuxRuntimeObserver.start()` s'abonne à `CELL_MESSAGE`, crée sa tâche, puis publie le snapshot initial. Si cette publication échoue après création de la tâche, l'intégrateur appelle `stop()` : l'observateur retire l'abonnement, attend la file, annule et joint la tâche. Le chemin nominal est donc nettoyable après un démarrage partiel.

Comme pour le bridge, si la tâche consommateur est déjà terminée de façon inattendue, un nouvel appel à `start()` peut créer une nouvelle file sans retirer l'abonnement précédent. Ce scénario n'est pas couvert ni reproduit ; il reste une hypothèse de robustesse, pas un défaut constaté.

#### Diagnostics

Les listes `errors` de l'intégrateur et de l'observateur, comme `_errors` du bridge, accumulent les messages sans limite. Le risque de croissance mémoire est donc partagé par les trois couches d'observation, même lorsque les erreurs sont correctement isolées du Scheduler et des producteurs.

Qualification : **risque de rétention diagnostique non bornée confirmé par inspection**. G devra définir une politique commune ou cohérente de rétention bornée, sans effacer les compteurs cumulés ni les preuves de perte.

#### Couverture

Les tests 0289 couvrent l'activation nominale, le snapshot initial, la capture des cellules publiées sur l'EventBus Scheduler, l'arrêt propre et une requête/réponse corrélée observée par le bridge. Ils ne couvrent pas l'échec du second démarrage après démarrage du bridge, la publication initiale qui échoue, l'échec de chaque étape d'arrêt, ni le signalement observable d'un démarrage avorté.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : cohérence des écritures et reconstructibilité des journaux

Inspection de `CellSnapshotJournalWriter`, `CellTransportJournalWriter`, du bridge EventBus et de leurs tests.

#### Deux journaux, deux finalités

Le journal snapshots conserve les `CellState` publiés et les `CellSnapshot` historiques. Le journal transport ne conserve que des métadonnées d'enveloppe (identifiants, source/destination, type, corrélation, métadonnées de handles) ; il n'enregistre volontairement ni payload ni URI des handles. Les `CELL_MESSAGE` portant un `CellState` sont exclus du journal transport et conservés comme états dans le journal snapshots.

Conséquence : le journal transport ne permet pas à lui seul de reconstruire les payloads cellulaires ni le journal snapshots. La reconstruction intégrale depuis ces deux journaux n'est donc pas un contrat actuellement fourni. Ce n'est pas une perte accidentelle du lecteur : c'est une limite fonctionnelle cohérente avec la projection metadata-only, à arbitrer selon le besoin réel de replay.

#### Écritures et compteurs

Le writer snapshots écrit séquentiellement et renvoie un résultat best-effort. En cas d'exception globale, il rapporte zéro ligne écrite et toutes les entrées comme abandonnées, même si une écriture partielle a pu atteindre le fichier avant l'erreur. Le bridge comptabilise le résultat retourné ; il ne possède pas de mécanisme de reprise des entrées abandonnées.

Le writer transport effectue un append par événement et ne renvoie aucun résultat détaillé. Le bridge incrémente `transport_written_count` si l'appel append se termine sans exception. Il n'existe ni écriture transactionnelle multi-lignes, ni flush/fsync explicite, ni identifiant de lot permettant de reprendre une écriture interrompue. Une erreur après écriture partielle peut laisser une dernière ligne incomplète ; le lecteur transport attend le newline et conserve alors l'offset de début de ligne, mais le replay bloqué par ligne invalide reste le défaut déjà documenté.

Qualification : **garantie d'append nominale, pas de garantie de durabilité après crash ni de reprise transactionnelle**. Ne pas assimiler un retour sans exception à une garantie fsync.

#### Déduplication et ordre

Le bridge conserve l'identifiant EventBus `event.id` dans le journal transport, mais ni le writer ni le lecteur n'imposent son unicité et aucun index de déduplication n'est appliqué. Un redémarrage du bridge ne relit pas l'historique EventBus ; il reprend les événements reçus après son nouvel abonnement. La déduplication lors d'une reconstruction externe n'est donc pas garantie par l'implémentation.

L'ordre append reflète l'ordre de consommation de la file d'observation du bridge, pas une garantie d'ordre global entre producteurs concurrents au-delà de l'ordre déjà établi par EventBus. `timestamp_ns` est conservé comme horodatage monotone local, tandis que `observed_at` est produit au moment de la projection.

#### Couverture

Les tests vérifient l'ordre d'append nominal, les écritures best-effort en erreur, le round-trip des métadonnées de transport et la conservation des identifiants de corrélation. Ils ne couvrent pas les écritures partielles/crash, la durabilité fsync, la déduplication après replay, ni la reconstruction croisée des deux journaux.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : contrat DataHandle et durée de vie des blocs memfd

Inspection de `DataHandle`, `MemfdDataBlock`, `CellMessageMemfdConsumer` et de la remise de blocs dans `EventBus`.

#### Séparation référence / ressource

`DataHandle` est une référence immuable et transport-neutral : elle décrit stockage, URI, schéma, taille, empreinte, producteur, zone, date et TTL éventuel. Elle ne possède aucun descripteur et ne crée, ne transfère ni ne libère la ressource. Le payload EventBus transporte les références ; les objets `MemfdDataBlock` sont remis séparément au bus.

La création memfd écrit les octets, applique les seals WRITE/GROW/SHRINK/SEAL et calcule taille et SHA-256. `read_bytes()` vérifie l'empreinte ; `from_fd()` vérifie type fichier, taille et seals, mais l'empreinte n'est vérifiée qu'à la lecture. La duplication produit des descripteurs indépendants. Le consommateur vérifie l'identité complète des handles, duplique les FD, puis le bus ferme ses propres duplicatas après acquisition réussie.

Qualification : **cycle nominal cohérent et protégé par ownership explicite**. Le transfert reste process-local ; aucun passage de FD inter-processus n'est implémenté ici, conformément à la limite documentée du module.

#### Rétention des remises en attente

EventBus conserve ses duplicatas par `event.id` et destinataire jusqu'à acquisition, annulation explicite, désabonnement du composant ou fermeture du bus. Si un destinataire reçoit le message mais n'appelle jamais `acquire_data_blocks()` ni `cancel_data_delivery()`, ses duplicatas restent retenus jusqu'à l'une de ces opérations de nettoyage.

Le champ `ttl_seconds` est validé comme entier positif, mais aucune expiration automatique ne l'applique dans `EventBus` ou `MemfdDataBlock`. Ce champ est donc une métadonnée déclarative, pas une garantie de libération à échéance. De même, `created_at` vérifie seulement une forme minimale contenant `T` et terminée par `Z`.

Qualification : **rétention potentiellement non bornée confirmée pour les destinataires qui n'acquièrent/annulent jamais ; TTL non appliqué confirmé**. G devra décider d'une politique d'expiration et d'un nettoyage déterministe, en respectant les références FD indépendantes déjà acquises par les consommateurs. Ne pas fermer un FD consommateur au nom de l'expiration d'une remise appartenant au bus.

#### Cas de diffusion et timeout

La préparation memfd du bus calcule les destinataires effectivement abonnés au moment de la publication et crée une copie par destinataire. Une diffusion sans destinataire provoque un refus avant publication. Le timeout/annulation de `EventBus.request()` annule la remise pour `dest`; ce nettoyage est adapté à une destination unique. Si l'API est utilisée avec une destination de diffusion, les duplicatas créés pour les autres destinataires ne sont pas annulés par ce chemin et dépendent alors de leur acquisition, désabonnement ou de `EventBus.close()`.

Ce dernier cas est une **limite de cohérence API à arbitrer**, pas une preuve de fuite sur le chemin courant à destinataire unique. Les tests consommateurs couvrent duplication, indépendance de fermeture, références manquantes/incompatibles, IDs dupliqués et rollback d'une duplication partielle ; ils ne couvrent pas le TTL, le destinataire qui n'acquiert jamais, le timeout sur diffusion ni le nettoyage d'un bus fermé avec livraisons en attente.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : raccordement réel de memfd au Scheduler et aux composants

Inspection croisée de `Scheduler`, `runtime/component.py`, `EventBus`, des adaptateurs memfd et des tests cellulaires.

#### API EventBus disponible, mais raccordement de production absent

L'API `EventBus.publish(event, data_blocks=...)` sait remettre des blocs memfd locaux : duplication par destinataire, acquisition explicite par `acquire_data_blocks()`, annulation et fermeture. Les tests de `tests/kernel/test_event_and_dispatcher.py` exercent la remise ciblée, la diffusion à plusieurs destinataires, request/reply, timeout ciblé et nettoyage au désabonnement.

En revanche, le chemin Scheduler inspecté ne crée, ne transporte ni n'acquiert de `MemfdDataBlock`. Le Scheduler publie ses cellules d'état par `EventBus.publish(Event(...))), sans `data_blocks`. `runtime/component.py` et la composition des composants inspectée n'apportent pas d'adaptateur d'acquisition memfd. Les adaptateurs cellulaires `CellMessageMemfdConsumer` et `MemfdDataBlock` existent, mais aucun raccordement de cycle de vie producteur → publication Scheduler → acquisition composant n'a été trouvé dans ces chemins.

Qualification : **capacité locale implémentée et testée, raccordement au flux de production Scheduler/composants non câblé**. Ce n'est pas un défaut interne du transport EventBus ni une panne de Scheduler. La frontière d'utilisation reste à définir dans G : quelles opérations de composants produisent de gros blocs, à quelle entrée/sortie Scheduler ils sont attachés, et quel composant consommateur en prend possession.

#### Adaptateur route-generation distinct

`RouteGenerationMemfdConsumer` fournit un autre chemin process-local : il acquiert une référence de génération auprès de `RouteRuntimeManager`, duplique les blocs, ferme ses FD avant de libérer la référence. Ses tests couvrent fermeture, rollback si duplication échoue et IDs dupliqués. Aucun appel de cet adaptateur depuis Scheduler ou les composants généraux n'a été trouvé dans les chemins examinés. Il s'agit d'une intégration spécialisée de génération de route, pas d'un raccordement général de données cellulaires.

#### Limites précises à conserver dans G

- Le transport FD inter-processus reste absent par conception actuelle ; aucun besoin AF_UNIX ou `SCM_RIGHTS` n'est présumé.
- Le chemin request/reply testé avec memfd est ciblé. Le code accepte aussi une destination de diffusion dans la préparation des remises, mais le nettoyage timeout de `request()` annule avec la chaîne `dest` plutôt qu'avec les identités de tous les destinataires. Le timeout d'une demande diffusée n'est pas couvert ; c'est un cas limite à arbitrer, pas un échec observé.
- Le timeout ciblé est couvert ; le TTL de `DataHandle` n'est toujours pas appliqué automatiquement.
- Les tests prouvent l'API EventBus en isolation, pas son raccordement à un flux métier E5/OpenVINO/Qdrant ou à une frontière d'entrée/sortie Scheduler.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : frontières E5/OpenVINO/Qdrant et raccordement des données

Inspection croisée des pipelines E5, des handlers d'inférence, des adaptateurs
OpenVINO/Qdrant, des usages SQL 0261/0262/0272 et des exécuteurs réels.

#### Trois chemins distincts à ne pas confondre

1. **Pipeline E5 local mono-texte.** `MultilingualE5SmallPipelineFactory`
   assemble tokenizer, `InferenceAdapter`, backend OpenVINO et extraction du
   vecteur. `OpenVINOEmbeddingPipeline.embed_request()` refuse les batches
   supérieurs à un texte ; le résultat est un vecteur immuable et ses
   métadonnées. Ce pipeline appelle directement l'adapter d'inférence : sa
   propre documentation précise qu'il ne passe pas par le Scheduler, ne publie
   pas d'événement et ne connaît pas Qdrant.
2. **Chemin d'inférence EventBus existant.** `InferenceRequestHandler` reçoit
   un `Event` portant un `InferenceRequest`, appelle `InferenceAdapter`,
   puis publie `INFERENCE_RESULT` sur EventBus et des cellules d'état
   `CELL_MESSAGE`. Le runtime OpenVINO place actuellement les sorties brutes
   (`raw_outputs`) directement dans `InferenceResult.metadata`. Le résultat
   publié transporte donc l'objet de sortie en mémoire dans le payload
   d'événement ; aucun `data_blocks`, `DataHandle` ou acquisition memfd n'est
   fourni sur ce chemin. C'est un **raccordement EventBus réel**, mais pas un
   raccordement memfd.
3. **Projection SQL → E5 → Qdrant.** Les usages 0261/0262 et la composition
   0272 réhydratent un `sql_ref` via `SQLContextStore`, exécutent le pipeline
   E5 existant, vérifient le profil du vecteur puis appellent un exécuteur
   Qdrant injecté. Le chemin conserve SQL comme autorité durable ; Qdrant ne
   reçoit que le vecteur et des références/payloads de projection. Le code 0272
   indique explicitement qu'il ne modifie pas `Scheduler.run` et ne touche pas
   SHM. Le terme « Scheduler-managed » de ces usages décrit leur politique
   d'appel/contrôle ; il ne prouve pas qu'ils sont déjà dispatchés comme handler
   du Scheduler dans le runtime général.

#### Points d'intégration déjà réutilisables

- La frontière de données existe déjà : `InferenceRequest.context` et
  `InferenceRequest.metadata` transportent les entrées OpenVINO ; le runtime
  renvoie les sorties via `InferenceResult.metadata`. Le handler existant
  transporte le résultat sur EventBus. C'est le point concret à examiner pour
  attacher des blocs externes, sans créer un autre bus.
- `OpenVINOEmbeddingOutputAdapter` transforme les sorties brutes en vecteur
  Python immuable ; le pipeline E5 courant produit un vecteur de dimension
  384. Le chemin 0261 convertit ce vecteur en mapping, et 0262 le reconstruit
  en `OpenVINOEmbeddingBatch` avant projection.
- `OpenVINOEmbeddingAdapter` fournit aussi une frontière indépendante fondée
  sur des fragments SQL hydratés : politique bornée à 64 fragments et
  8 192 caractères par texte, vecteurs validés à 384 dimensions. Son exécuteur
  est injecté ; ce composant ne câble pas lui-même EventBus ou memfd.
- `QdrantProjectionAdapter` reçoit un batch de vecteurs, construit des points
  de projection et délègue `upsert_points` ou `search_vector` à un exécuteur
  injecté. `QdrantClientProjectionExecutor` est l'adaptateur SDK réel
  disponible ; il convertit les vecteurs en listes numériques pour le client
  Qdrant. Ces interfaces constituent des points de raccordement existants,
  pas une preuve d'un flux EventBus → Qdrant en production.
- Les points de projection conservent `sql_context_ref`, `source_ref` et
  `embedding_ref`. Le rappel Qdrant est donc une projection/référence ; le
  contenu durable doit être réhydraté depuis SQL.

#### Qualification memfd et taille des données

Le transport EventBus memfd examiné dans la tranche précédente pourrait être
réutilisé à la frontière Scheduler pour les sorties brutes volumineuses ou des
lots de tenseurs/vecteurs. Cependant, le pipeline E5 local actuel traite un
texte à la fois et le vecteur final de 384 valeurs est un bloc relativement
petit ; il n'est pas justifié d'imposer memfd à chaque embedding. Le chemin
d'adaptateur SQL hydraté borne déjà ses entrées, et Qdrant consomme les vecteurs
par l'interface d'exécuteur. Le choix doit donc dépendre de la taille réelle des
sorties brutes et des lots au point de passage Scheduler, pas du seul fait
qu'une donnée est numérique.

Qualification consolidée :

- **Capacités locales présentes :** exécution E5/OpenVINO, conversion en vecteur,
  projection Qdrant et exécuteur SDK sont déjà séparés par des interfaces
  réutilisables.
- **Raccordement partiel présent :** le handler d'inférence transporte des
  résultats OpenVINO via EventBus, mais les sorties brutes restent dans le
  payload Python et ne passent pas par `data_blocks`.
- **Raccordement manquant :** aucun chemin général producteur → publication
  Scheduler avec `data_blocks` → acquisition par composant consommateur n'a
  été identifié ; la composition SQL/E5/Qdrant 0261/0262/0272 n'est pas, à elle
  seule, la preuve d'une intégration dans le cycle d'exécution Scheduler.
- **Pas de défaut interne démontré :** les adaptateurs E5 et Qdrant remplissent
  leurs rôles locaux. Leur absence de branchement memfd au runtime général est
  une intégration non câblée, pas une panne de ces composants.
- **Aucun transport inter-processus ajouté ou présumé :** les points existants
  restent des appels Python et le transport memfd EventBus demeure process-local.

Les tests présents couvrent séparément pipeline/factory E5, handler
d'inférence, runtime OpenVINO, adaptateurs et exécuteurs Qdrant, ainsi que les
compositions 0261/0262 et 0272. Cette couverture démontre des frontières locales
et des compositions explicites ; elle ne démontre pas un flux métier complet
Scheduler/EventBus/memfd jusqu'à Qdrant ni une acquisition memfd par un
composant. Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : Qdrant réel, registre runtime et raccordement au cycle Scheduler

Inspection du handler d'inférence, du Launcher, du Dispatcher, des liaisons Qdrant
0283, du registre runtime 0257/0258 et des contrats de handlers du Scheduler.

#### Inférence : un chemin EventBus existant, mais un backend réel non sélectionné par défaut

- Le `Launcher` standard enregistre `InferenceRequestHandler` pour
  `INFERENCE_REQUEST`. Le Scheduler admet et dépile l'événement, puis le
  `Dispatcher` appelle le handler.
- Ce handler valide `InferenceRequest`, appelle `InferenceAdapter`, publie
  `INFERENCE_RESULT` à l'émetteur de la demande et publie des cellules
  d'activité. Le chemin de demande/résultat est donc réellement raccordé au
  Dispatcher/EventBus.
- La composition `Launcher` standard enregistre cependant
  `DummyInferenceBackend` comme backend par défaut. La présence du handler ne
  prouve ni le chargement du runtime OpenVINO réel ni l'activation d'E5 dans
  cette composition.
- Le handler publie le résultat métier dans le payload de `INFERENCE_RESULT`.
  Il ne passe aucun `data_blocks` à EventBus. Les sorties brutes éventuelles
  d'OpenVINO demeurent donc des objets Python dans les métadonnées du résultat.
- Qualification : **raccordement de l'inférence au dispatch présent** ;
  **sélection/configuration OpenVINO réelle non établie dans le Launcher
  standard** ; **transport memfd absent de ce chemin**. Aucun défaut interne
  d'InferenceAdapter n'est démontré.

#### Qdrant 0283 : exécuteur concret et opérations contrôlées, sans handler Scheduler

- `QdrantClientProjectionExecutor` est une membrane concrète autour du SDK
  `qdrant-client`. Elle réalise les upserts et recherches après vérification
  des gates d'effet et des contraintes de projection.
- `QdrantScopedExecutorFactory` réutilise cet exécuteur et l'enveloppe avec la
  portée d'autorité SQL existante. Il construit un binding temporaire ; il
  n'ajoute pas un second exécuteur.
- Les fonctions 0283 de projection et de rappel appellent explicitement les
  usages 0262/0263 avec cet exécuteur, puis ferment le binding selon la
  politique. Ce sont des points d'entrée contrôlés et réutilisables.
- Ces fonctions ne sont toutefois ni des handlers enregistrés dans le
  `Dispatcher`, ni des abonnés EventBus, ni des capacités raccordées à
  `Scheduler.run`. Leurs docstrings et leurs frontières déclarées confirment
  qu'elles n'ajoutent pas de chemin EventBus, de transport, de SHM ou de
  modification du Scheduler.
- Qualification : **exécution Qdrant réelle disponible derrière un appel
  contrôlé** ; **raccordement au dispatch et au cycle de vie Scheduler général
  non câblé**. Ce n'est pas une panne de l'exécuteur Qdrant.

#### Registre runtime 0254–0258 : description et attachement, pas exécution

- Le modèle 0254 décrit les composants attendus
  (`eventbus`, `sql_context_store`, `openvino_embedding_service`,
  `qdrant_projection_store`, etc.) et leurs dépendances.
- Le registre 0257 référence des surfaces existantes et leurs capacités. Son
  contrat précise qu'il ne les instancie pas.
- L'attachement 0258 valide le registre et peut attacher ses métadonnées à un
  objet Scheduler existant. Il annonce explicitement ne pas modifier
  `Scheduler.run`, ne pas instancier et ne pas démarrer les composants.
- Les modèles 0254/0257/0258 ne constituent donc pas encore le cycle réel
  validate → instantiate → start → health → stop. Ils préparent le raccordement
  sous l'autorité du Scheduler ; ils ne prouvent pas qu'il a été exécuté.
- Qualification : **registre déclaratif et attachement présents** ;
  **factories, instanciation et cycle de vie effectif non raccordés dans ces
  modules**. Ne pas ajouter de RuntimeManager ou d'orchestrateur parallèle :
  l'intégration éventuelle doit prolonger le Scheduler existant.

#### Désalignement contractuel à corriger lors du plan G

Les constantes et validateurs 0254 et 0258 exigent encore
`eventbus_observation_only` et rejettent un registre qui ne porte pas cette
valeur. Cette règle est incompatible avec la décision mainteneur du
2026-12-07 : EventBus transporte aussi les messages cellulaires ciblés/diffusés
et les réponses corrélées, en plus de fournir le flux d'observation ; il n'est
ni ordonnanceur ni autorité d'admission.

Il s'agit d'un **contrat/validateur désaligné avec la doctrine actuelle**, pas
d'un défaut de transport EventBus. Le plan G devra remplacer cette ancienne
qualification par la séparation correcte : transport cellulaire et
observation sur le même bus ; décisions d'admission, sélection et exécution
sous autorité Scheduler ; Cell Lens et superviseur passifs.

#### Conclusion de cette tranche

- Le chemin Scheduler → Dispatcher → InferenceRequestHandler → EventBus est
  câblé ; son backend standard est factice.
- Le chemin SQL/E5 → Qdrant réel est exécutable via les bindings contrôlés
  0283, mais n'est pas intégré au dispatch général.
- Le registre runtime 0257/0258 est déclaratif et attachable, pas un lifecycle
  opérationnel.
- Les flux E5/Qdrant et les interfaces memfd restent des briques réutilisables ;
  les raccordements manquants doivent être arbitrés dans le plan G.
- Le contrat « EventBus observation-only » de 0254/0258 est obsolète au regard
  de la doctrine mainteneur actuelle.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : raccordements GitHub Exchange, superviseur passif, SQL et E5

Inspection du registre 0257 et confrontation de ses surfaces canoniques aux
adaptateurs, outils d'exécution et à la composition réelle du service 0289.

#### GitHub Artifact Exchange : chemin de production présent, intake 0177 distinct

- Le service 0289 construit un `GitExchangeArtifactWatcher` sur le dépôt et la
  branche configurés, puis lance sa tâche à côté de la tâche de service
  Scheduler. Le watcher interroge l'arbre Git à intervalle configurable
  (30 secondes par défaut) et transmet les artefacts initiaux au
  `GitExchangeServerProcessor`, ainsi que les artefacts affinés au
  `GitExchangeRefinedArtifactReceiver`.
- Le processeur collecte les compteurs du Scheduler, les données matérielles
  disponibles et les contextes des composants enregistrés via des requêtes
  corrélées EventBus. Il publie ses états et observations sur l'EventBus
  canonique, puis produit la réponse serveur append-only. Le récepteur valide
  l'artefact affiné et soumet un `SCHEDULER_ROUTE_REQUEST` par
  `scheduler.emit()` : la décision et le dispatch restent donc au Scheduler.
- Le constructeur d'intake 0177, ainsi que son lecteur 0178 de
  `context.bus.jsonl`, sont des projections/plans purs. Ils peuvent produire
  un candidat et, si une décision de politique est fournie, une représentation
  `SchedulerRouteRequest`, mais ils ne soumettent pas eux-mêmes cette demande
  et ne sont pas le watcher de production 0289.
- Les contrats `github_project_push_frame.py` et
  `github_action_ticket_artifact.py` restent des structures de données ; ils
  ne réalisent pas l'appel GitHub. Les appels effectifs du watcher passent par
  GitHub CLI.
- Qualification : **échange GitHub actif et raccordé au service 0289** ;
  **intake 0177/0178 déclaratif et non raccordé directement au dispatch**.
  Le watcher est actuellement une tâche sœur composée dans le point d'entrée
  OpenRC, pas un composant instancié par le registre 0257 et démarré par
  `Scheduler.run()`. Cette différence de composition/lifecycle est à
  arbitrer dans G, sans supprimer le chemin de production qui fonctionne ni
  créer un second orchestrateur.

#### Superviseur passif 0220 : projection disponible, abonnement EventBus absent

- `PassiveSupervisorSink` accepte des événements déjà reçus, les normalise,
  maintient une projection cellulaire en mémoire et peut écrire un journal
  d'audit. Ses méthodes `accept_*` construisent ou acceptent les événements ;
  la classe ne possède ni abonnement EventBus, ni boucle de consommation, ni
  méthode de démarrage/arrêt.
- L'outil 0220 construit cette projection à partir de mappings ou de fichiers
  JSONL de rejeu/audit. Sa documentation distingue explicitement ce chemin du
  sink direct de production.
- Le chemin réellement abonné dans le service 0289 est celui de
  `AutonomousSchedulerCellLens0289` et de son observateur. Il ne faut pas
  confondre cet observateur Cell Lens avec le composant
  `passive_supervisor_sink` du registre.
- Qualification : **projection passive locale implémentée** ;
  **abonnement et lifecycle du sink 0220 non câblés**. Ce n'est pas un défaut
  de projection. Le raccordement éventuel doit consommer les publications du
  bus canonique, sans créer de bus ni accorder au superviseur une autorité de
  contrôle.

#### SQLContextStore : stockage réel et binding contrôlé, dispatch général absent

- `DbApiSqlContextStore` et ses variantes fournissent une surface DB-API
  concrète : insertion/mise à jour et lecture des enregistrements. Le
  `SQLContextHydrator` réhydrate des références SQL depuis une interface de
  lecture injectée. SQL demeure l'autorité durable.
- L'usage 0259 valide les capacités `sql.context.write` et
  `sql.context.rehydrate` décrites par l'attachement 0258. Il peut exécuter
  une écriture uniquement si un objet de store existant lui est injecté et si
  une décision de politique est fournie.
- Le binding 0260 découvre et construit une classe
  `DbApiSqlContextStore` existante, puis l'adapte à l'usage 0259. Il ne crée
  ni nouveau store ni connexion PostgreSQL gérée par MissiPy.
- Le smoke 0151 exerce une écriture contrôlée sur une base SQLite locale. Le
  générateur de rapport 0259, lui, ne reçoit aucun objet store et reste donc un
  dry-run ; la présence de ce CLI ne prouve pas une route SQL de production.
- Aucun handler SQL général enregistré dans le Dispatcher, abonnement EventBus
  ou factory de composant SQL démarrée par le Scheduler n'a été identifié dans
  les surfaces examinées.
- Qualification : **store DB-API, réhydratation et binding existants** ;
  **exécution contrôlée par injection disponible** ; **raccordement au dispatch
  et au cycle de vie général du Scheduler non câblé**. Ce n'est pas un défaut
  interne du store ni une absence de capacité SQL.

#### E5/OpenVINO : exécution locale réelle, service Scheduler non sélectionné

- La factory `MultilingualE5SmallPipelineFactory` assemble tokenizer,
  `RealOpenVINORuntime`, backend et pipeline E5 local. La CLI
  `tools/embed_e5.py` appelle cette factory ; son chemin `run_async` exécute
  réellement l'embedding lorsque le modèle et les dépendances locales sont
  disponibles.
- Le smoke 0138 reste en dry-run par défaut ; l'option d'exécution lance la CLI
  existante. Le contrôle 0246 valide la configuration du modèle, du tokenizer,
  du périphérique, de la dimension et des préfixes, mais il ne charge pas le
  runtime OpenVINO.
- Le pipeline E5 mono-texte reste une voie locale autonome. Le handler
  `InferenceRequestHandler` déjà examiné est un chemin EventBus/Dispatcher
  distinct ; dans la composition Launcher standard, son backend par défaut
  est factice. La présence du handler ne sélectionne donc pas la factory E5
  réelle.
- Qualification : **exécution E5/OpenVINO réelle disponible par la voie CLI
  locale** ; **contrôle de configuration disponible** ; **sélection de ce
  backend et lifecycle du service E5 dans le Scheduler général non câblés**.
  Ce n'est pas une panne de la factory ou du runtime OpenVINO.

#### Conclusion de cette tranche et portée du registre 0257

Le registre 0257 mélange dans ses six entrées des natures de surfaces
différentes : transport EventBus, consommateur de supervision, stockage durable,
service d'embedding, projection vectorielle et échange GitHub. La présence
d'une entrée et de chemins sources ne prouve donc ni une factory runtime, ni
une instanciation, ni un démarrage.

- **Déjà raccordé au service :** EventBus canonique et Cell Lens ; échange
  GitHub 0289, avec son watcher actuellement composé comme tâche sœur.
- **Capacité disponible mais raccordement à compléter :** sink superviseur
  0220 ; usage SQL 0259/0260 ; service E5/OpenVINO réel dans le dispatch
  général. Qdrant contrôlé 0283 reste qualifié dans la tranche précédente.
- **Contrats/plans qui ne sont pas des chemins d'exécution :** registre 0257,
  attachement 0258, intake GitHub 0177/0178, readiness 0246 et rapports de
  smoke à sec.
- **Aucun défaut interne nouveau confirmé** sur ces quatre surfaces. Les
  écarts constatés sont des raccordements absents ou des frontières de
  composition à arbitrer.

Le plan G devra inventorier les composants effectivement démarrés, conserver
les chemins déjà opérationnels, puis proposer les raccordements manquants
sous l'autorité du Scheduler existant. Aucun RuntimeManager, bus parallèle ou
CLI permanent par composant n'est justifié par cette inspection.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : composition réelle du Scheduler et frontière du lifecycle des handlers

Inspection croisée de `Launcher`, de la composition OpenRC 0289, de
`Scheduler.run()` et de la primitive 0287 R16/R32 de création/armement des
instances de handlers.

#### Deux racines de composition distinctes

- Le `Launcher` historique construit EventBus, Dispatcher, queue, Registry,
  `LifecycleManager`, KernelTelemetry, EventRecorder et un backend
  `DummyInferenceBackend`. Son `boot()` charge les composants déclarés par
  `load_components()`, les enveloppe dans des `ComponentProxy`, les
  enregistre, démarre le recorder puis le Scheduler, et démarre les proxies.
  Il arrête ensuite proxies, recorder et Scheduler.
- Le point d'entrée de production OpenRC 0289 ne passe pas par ce Launcher.
  `build_autonomous_scheduler()` construit directement EventBus, Dispatcher,
  queue, Registry et Scheduler, avec un `LinuxHardwareCollector` injecté.
  Il n'instancie aucun `ComponentProxy`, ne charge pas `load_components()`,
  n'ajoute pas EventRecorder et ne configure pas le handler d'inférence du
  Launcher. Le watcher GitHub et Cell Lens sont composés à côté de la tâche
  Scheduler dans le point d'entrée, avec leurs propres tâches/arrêts.
- Ces deux assemblages ne doivent pas être fusionnés conceptuellement sous le
  terme « runtime actuel » : ils représentent deux compositions différentes.
  Le chemin OpenRC 0289 est la racine de service autonome examinée pour la
  production ; le Launcher historique reste une autre voie de démarrage.

#### Scheduler.run : inventaire observé, pas lifecycle générique

- Au démarrage, `Scheduler.run()` publie un inventaire des objets réellement
  présents dans ses attributs et des handlers enregistrés au Dispatcher.
  Cette publication est une observation de la composition reçue ; elle ne
  construit pas les objets, ne résout pas leurs factories et ne démarre pas
  leurs services.
- L'inventaire publie les objets présents comme `ready`. Pour Telemetry et
  HardwareCollector, cela prouve leur présence comme objets Python, pas
  l'exécution d'une boucle productrice ou leur état de santé opérationnel.
  Le Scheduler ne démarre ni `KernelTelemetry.start()` ni
  `LinuxHardwareCollector.start()`, et son `_finalize()` ne les arrête pas.
  La collecte matérielle peut néanmoins être appelée ponctuellement par les
  chemins qui détiennent le collector.
- `Scheduler.run()` possède bien le cycle de vie de sa boucle et de son
  horloge de contexte ; il ne possède pas encore le lifecycle générique décrit
  par 0254/0257. La valeur déclarative
  `uses_scheduler_run: false` dans le modèle 0254 est cohérente avec cette
  portée, même si le texte de doctrine 0254 décrit une cible future plus large.
- Le `LifecycleManager` du Launcher historique traite les événements LOAD,
  START, STOP, ERROR et TICK pour tenir des états déclaratifs. Il n'est pas
  l'instanciateur/démarreur des six composants du registre 0257 et ne remplace
  pas le lifecycle Scheduler visé par 0254.

#### Lifecycle des handlers 0287 R16/R32 : primitive réelle, orchestration métier non intégrée

- `SchedulerHandlerInstanceLifecycleService` consomme un
  `SchedulerHandlerLaunchTicket` déjà engagé et une factory explicitement
  injectée. Il construit une instance réelle, puis peut produire une lease
  STARTED et un contexte d'exécution.
- Les notices CREATED/STARTED sont informatives et best-effort. La primitive
  n'appelle jamais `handler.execute()`, ne choisit pas le prochain handler,
  ne décide pas la priorité et ne publie pas de commande au Dispatcher ou à
  l'EventBus.
- Elle ne constitue donc pas un défaut d'exécution : sa frontière est
  volontairement limitée à la création et à l'armement. En revanche, aucun
  raccordement de cette primitive à la boucle `Scheduler.run()`, au dispatch
  courant ou à un exécuteur métier n'a été identifié dans les chemins
  d'assemblage examinés.
- Qualification : **capacité de création/armement de handler implémentée** ;
  **raccordement au cycle d'exécution général non démontré/non câblé**. Le
  Scheduler conserve l'autorité d'admission, de sélection et d'exécution ; G
  devra déterminer si cette primitive est une étape déjà adoptée par un flux
  distinct ou une frontière encore à raccorder, sans lui attribuer une
  orchestration autonome.

#### Conséquence pour l'inventaire et le plan G

Les états déclarés, instanciés et en fonctionnement doivent rester distincts.
Un objet publié `ready` par l'inventaire Scheduler est une instance observée,
pas nécessairement un service démarré. De même, un composant du registre 0257
ou une factory disponible ne devient pas automatiquement un composant actif.

Le plan G devra partir de la composition OpenRC 0289, conserver la séparation
OpenRC/processus → Scheduler → objets runtime, puis décider explicitement
quels composants existants doivent être injectés, démarrés et arrêtés par le
Scheduler. Les tâches sœurs déjà opérationnelles (Git Exchange et Cell Lens)
doivent être traitées comme des raccordements existants à préserver et à
arbitrer, pas comme des composants manquants à réinventer. Aucun nouveau
manager, orchestrateur ou bus n'est justifié.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : catalogue des handlers et arrêt du service OpenRC

Inspection du catalogue statique des handlers, du Dispatcher, du constructeur
0289 et de la frontière de service OpenRC.

#### Catalogue, enregistrement et exécution : trois niveaux distincts

- `SchedulerHandlerCatalog` valide les bindings (type de commande, capacité,
  version, référence et descripteur) et fournit une résolution immuable. Son
  contrat précise qu'il ne possède aucun lifecycle, n'instancie aucun handler
  et ne s'enregistre pas par effet d'import.
- `SchedulerHandlerInstanceLifecycleService` consomme un ticket déjà engagé
  et une factory injectée pour créer puis armer une instance. La primitive
  reste distincte de l'exécution métier ; `SchedulerHandlerExecution` est une
  frontière suivante qui consomme une lease.
- Le `Dispatcher` conserve un dictionnaire explicite
  `EventType -> Handler`. Il publie l'événement sur l'EventBus, puis appelle
  le handler déjà enregistré. Il ne consulte pas le catalogue, ne résout pas
  une capacité et ne crée pas d'instance.
- Le constructeur OpenRC 0289 appelle `Dispatcher(event_bus)`, puis construit
  le Scheduler. Celui-ci ajoute seulement ses handlers intégrés
  `CONTEXT_REQUEST` et `SCHEDULER_ROUTE_REQUEST` s'ils ne sont pas déjà
  présents. Aucun catalogue `SchedulerHandlerCatalog`, factory de handler,
  ticket de lancement ou service d'instance/exécution 0287 n'est injecté dans
  cette composition.
- L'inventaire de `Scheduler.run()` énumère donc les handlers effectivement
  présents dans `dispatcher.handlers`, pas les capacités du catalogue. Un
  handler déclaré/catalogué n'est pas pour autant enregistré ; un handler
  enregistré n'est pas la preuve qu'une instance 0287 a été construite ou
  qu'une capacité métier a été exécutée.

Qualification : **catalogue et primitives de lancement/exécution disponibles** ;
**raccordement de ces primitives à la composition OpenRC et au dispatch général
non câblé dans le chemin examiné**. Ce constat ne démontre pas une panne du
catalogue, du Dispatcher ou des primitives 0287. Le plan G devra choisir
explicitement le flux métier qui relie admission Scheduler, binding catalogué,
ticket engagé, instance, lease et exécution, sans déléguer sélection ou priorité
au catalogue ni créer un orchestrateur parallèle.

#### Arrêt OpenRC : tâches sœurs et chemin d'échec

- `AutonomousSchedulerOpenRcService.run()` crée et attend la tâche
  `Scheduler.run()`. À la demande d'arrêt, il appelle
  `scheduler.shutdown()`, attend la fin de la tâche Scheduler et produit un
  reçu d'arrêt. Le service OpenRC ne charge pas de services gérés et n'ajoute
  pas de lifecycle manager.
- Le point d'entrée compose séparément la tâche du watcher GitHub et
  l'intégrateur Cell Lens. À la sortie, il positionne le signal d'arrêt,
  arrête Cell Lens, annule et joint le watcher s'il est encore actif, puis
  attend la tâche service. La séparation des responsabilités est explicite :
  le service OpenRC possède le processus Scheduler ; watcher et Cell Lens
  restent des tâches sœurs composées par le point d'entrée.
- **Cas d'échec confirmé par inspection statique :** le service crée une tâche
  `stop_event.wait()` pour attendre en concurrence l'arrêt demandé et la fin
  de `Scheduler.run()`. Si la tâche Scheduler termine en premier sans que
  `stop_event` soit positionné, la branche d'erreur lève avant d'annuler la
  tâche d'attente. Le `finally` joint la tâche Scheduler mais ne conserve pas
  ni n'annule la tâche `stop_event.wait()`. Cette attente peut donc rester
  pendante après la sortie anormale du service. Le cas est un défaut de
  nettoyage de tâche sur chemin d'échec, pas un défaut d'orchestration nominale.
- Le point d'entrée annule explicitement le watcher mais pas la tâche service
  en cours d'exécution : il l'attend dans son `finally`. C'est cohérent avec
  l'ordre d'arrêt du service. Cell Lens est arrêtée avant le watcher, tandis
  que le service Scheduler est ensuite joint ; les erreurs de `cell_lens.stop()`
  ne sont pas isolées dans un `try/finally` local et peuvent interrompre les
  étapes de nettoyage suivantes. Ce dernier point est une fragilité de
  séquencement statiquement visible ; son impact opérationnel exact dépend des
  exceptions de stop et n'est pas qualifié comme incident reproduit.
- La méthode `run()` du service contrôle que le Scheduler devient actif,
  refuse une instance déjà active, puis vérifie après jointure qu'il est arrêté.
  Le reçu indique explicitement que les services gérés et le runtime de
  composants ne sont pas démarrés par cette frontière.

Qualification de la tranche : **défaut de nettoyage confirmé sur la tâche
d'attente d'arrêt lors d'une fin prématurée du Scheduler** ; **fragilité
conditionnelle du nettoyage global si l'arrêt Cell Lens lève** ; **composition
nominale des tâches sœurs explicitement câblée**. Aucun défaut interne des
composants Git Exchange ou Cell Lens n'est déduit de ces chemins.

#### Conséquence pour G

Le plan G devra conserver le watcher GitHub et Cell Lens comme tâches sœurs
tant qu'aucune décision explicite ne les intègre autrement au Scheduler,
rendre chaque chemin d'arrêt idempotent et garantir l'annulation/jointure de
toutes les tâches auxiliaires même si une étape de nettoyage échoue. Le
raccordement du catalogue 0287 doit rester une étape sous décision Scheduler,
avec une distinction vérifiable entre catalogue, handler enregistré, instance
créée, lease armée et exécution achevée.

Aucun code ni test n'a été modifié.


### 2026-12-08 — A2 : admission, réservation durable et continuation bornée

Inspection croisée de l'admission pure, du commit SQL de lancement, de la
continuation canonique et de son store PostgreSQL.

#### Admission : calcul pur et ordre de priorité

- `SchedulerTaskAdmissionPlanner.plan()` reçoit explicitement les candidates,
  l'inventaire de ressources, l'heure, la fenêtre maximale et les cellules
  matérielles. Il calcule un plan immuable : tri par priorité ajustée, échéance,
  ancienneté et référence ; contrôle état READY, budgets, deadline, backoff,
  fenêtre d'admission et capacité.
- Le planificateur ne modifie ni tâche, ni budget, ni inventaire SQL, ni handler.
  Une admission propose une réservation et décrémente seulement une copie
  locale des capacités pour éviter de sur-admettre dans le même plan.
- Les signaux matériels cellulaires frais peuvent ajuster la priorité ; ils ne
  changent jamais la capacité déclarée. Les cellules absentes ou périmées ne
  sont pas converties en pression nulle.
- Le calcul de priorité/fairness et le backoff sont déterministes et bornés.
  L'admission refuse les tâches terminales, les budgets épuisés et les deadlines
  dépassées ; elle diffère les tâches non prêtes, en backoff ou privées de
  ressources.

#### Commit de lancement : autorité SQL et protection contre les courses

- `SchedulerTaskLaunchPreparationService.apply()` n'accepte qu'une décision
  `ADMITTED`, vérifie la fenêtre du plan, résout le binding dans le catalogue,
  construit la tentative RUNNING et demande un commit au port transactionnel.
  Il ne crée pas encore le handler : le résultat est un ticket durable remis à
  l'étape d'instance suivante.
- `DbApiSchedulerTaskLaunchTransaction` regroupe dans une transaction SQL
  unique la revendication de commande, la consommation du budget, la
  réservation des ressources, le passage READY→RUNNING, la tentative, la
  transition et le reçu de lancement. Connexion autocommit refusée ; toute
  erreur entraîne rollback.
- Les écritures de ressources sont conditionnées par capacité, valeur réservée
  et version lues. Une photographie d'inventaire devenue obsolète échoue donc
  au commit au lieu de dépasser la capacité. Les budgets et la tâche utilisent
  aussi des contrôles de version/valeurs attendues. Le replay exact d'un reçu
  retourne le commit existant sans doubler la charge.
- La réservation durable est marquée `active` et porte `expires_at`, aligné
  sur la deadline de tentative. Dans les deux autorités examinées, la fin
  d'exécution libère la réservation dans sa transaction terminale ; le module
  de lancement ne contient pas de balayage, d'expiration automatique ni de
  libération des réservations échues sans issue terminale. Aucun autre
  mécanisme de récupération après crash n'a été établi dans cette tranche.

Qualification : **transaction de lancement atomique et contrôle anti-surbooking
câblés dans l'adaptateur SQL** ; **expiration déclarée mais récupération des
réservations orphelines non démontrée**. Ne pas conclure que le TTL est appliqué
parce que `expires_at` est persisté.

#### Continuation canonique : pipeline existant mais injecté

- `SchedulerDurableContinuationPlanner` calcule la promotion du graphe sans
  effet durable. Le store PostgreSQL relit les tâches, barrières, portes de
  branche et transitions ; sa révision est reconstruite à partir de
  l'enregistrement initial et des transactions de promotion, lancement et fin.
- `commit_promotion()` vérifie le snapshot relu, applique chaque transition
  avec comparaison d'état/version/digest, écrit le reçu de promotion dans la
  même transaction, puis recharge le graphe et vérifie son digest.
- `SchedulerCanonicalBoundedCycle` est un pipeline borné : il exige que le
  Scheduler soit déjà actif, promeut les tâches prêtes, appelle un
  `SchedulerReadyTaskStepRunner` injecté pour une tâche, recharge l'état
  durable, puis vérifie que la tâche n'est plus READY. Il s'arrête sur demande
  coopérative, absence de tâche prête ou borne atteinte.
- Ce cycle ne démarre pas son propre Scheduler et ne choisit pas lui-même le
  handler métier. Il dépend du step runner injecté pour réaliser admission,
  lancement, instance, exécution et commit terminal. Aucun raccordement de ce
  cycle borné au `Scheduler.run()` du service OpenRC 0289 n'a été identifié
  dans les compositions examinées.

#### Couverture et limites

Les tests présents couvrent l'ordre/fairness, les budgets, deadlines, backoff,
ressources insuffisantes et pression matérielle fraîche/périmée ; la
transaction de lancement couvre atomicité, replay exact, snapshot de ressource
obsolète, commande réclamée par un autre Scheduler et refus d'autocommit. La
continuation a des tests de promotion, cycle borné nominal et refus de démarrer
un Scheduler qu'elle ne possède pas. Le store PostgreSQL de continuation a un
test de registre/promotion/relecture sur une même connexion.

Ne sont pas démontrés par ces tests : récupération des réservations actives
après crash ou expiration, concurrence réelle de plusieurs connexions, reprise
d'un cycle interrompu entre lancement et exécution, ni intégration bout en bout
de ce pipeline dans le service OpenRC. Ces absences de couverture ne prouvent
pas à elles seules un défaut d'implémentation.

#### Conséquence pour G

Le plan G devra raccorder le pipeline au Scheduler existant sans lui retirer
l'admission ni l'autorité de décision. Il devra aussi décider du traitement
durable des réservations échues/orphelines (récupération idempotente et
conflits de version), et définir les points de reprise entre commit de
lancement, création/armement, exécution et commit terminal. Pas de second
ordonnanceur ni de gestionnaire autonome de ressources.

Aucun code ni test n'a été modifié.



### 2026-12-08 — A2 : exécution des handlers et commit terminal SQL

Inspection de `SchedulerHandlerExecutionService`, de son contrat de commit,
de `DbApiSchedulerHandlerExecutionTransaction` et des tests associés.

#### Exécution contrôlée en mémoire

- Le service consomme une lease déjà armée ; il ne choisit pas de handler,
  n'admet aucune tâche et ne persiste pas l'issue.
- Il calcule le temps restant à partir de la deadline UTC, lance une seule
  invocation de `handler.execute()`, puis attend soit sa fin, soit le signal
  coopératif d'annulation, soit l'expiration. Une fin observée à ou après la
  deadline est convertie en timeout.
- Le résultat doit correspondre au type déclaré par le descripteur et passer
  par un projecteur explicite avant de construire le résultat Scheduler.
  Une erreur d'exécution ou de projection est classée par la politique
  injectée ; le retry éventuel vient de cette classification et du modèle
  de tâche, pas d'une politique inventée par l'exécuteur.
- Annulation et timeout produisent des transitions terminales distinctes.
  La fermeture du handler est tentée dans tous les cas et son reçu est
  conservé séparément : un échec de fermeture ne réécrit pas le succès métier.
  Les notices de fin/fermeture sont best-effort et ne déterminent pas l'issue.
- La cancellation asyncio du service est convertie en annulation métier après
  tentative d'annulation/jointure de la tâche handler. Les erreurs du
  classificateur sont ramenées à une classification non retryable explicite.

#### Commit terminal et libération des ressources

- `DbApiSchedulerHandlerExecutionTransaction.commit_outcome()` vérifie que
  le ticket correspond au reçu SQL de lancement déjà engagé. Il regroupe dans
  une transaction la persistance du résultat, de l'échec ou de l'interruption,
  la clôture de la tentative, la transition CAS de la tâche, la transition
  d'état, la libération des quantités réservées, le passage de la réservation
  à `released`, la mise à jour de la commande possédée et l'insertion du reçu
  terminal.
- La tâche et les ressources sont protégées par état/version/valeurs attendues.
  Une réservation absente ou non active, un inventaire incohérent, un conflit
  CAS ou une commande qui n'est plus possédée annule la transaction.
  L'autocommit est refusé. Un reçu rejoué à l'identique est retourné sans
  réappliquer les mutations ; une collision de reçu est refusée.
- Le reçu terminal inclut l'identité Scheduler/commande/tâche/tentative/
  réservation, l'issue, l'état final/version et l'instant de libération.
  Il ne constitue pas à lui seul un mécanisme de reprise de handler après crash.

#### Couverture et limites

- Le test d'exécution couvre succès, échec retryable, annulation pré-demandée,
  deadline déjà expirée, résultat de mauvais type, échec de fermeture et
  échec du sink informatif. Il ne démontre pas à lui seul les courses entre
  annulation et fin simultanées, le timeout d'un handler qui ignore
  l'annulation, ni la reprise après interruption du processus.
- Le test SQL d'autorité observé couvre le commit nominal de succès, la
  libération des ressources et le rejeu exact sur la même connexion SQLite.
  Il ne couvre pas directement les variantes failure/retry-wait/cancelled/
  timed-out, les conflits CAS concurrents multi-connexions, ni le crash entre
  exécution mémoire et commit terminal.
- Le binding PostgreSQL vérifie que l'autorité terminale est construite sur
  la même connexion possédée que les autres autorités SQL et que sa fermeture
  est idempotente. Ce test de binding ne démontre pas un scénario PostgreSQL
  transactionnel de clôture réelle.
- Le commit terminal est appelé par un port injecté ; aucun raccordement de
  bout en bout entre admission, lancement, création/armement, exécution et
  commit terminal dans `Scheduler.run()` / OpenRC n'a été établi par les
  compositions examinées.

Qualification : **mécanismes d'exécution et de commit terminal implémentés** ;
**couverture transactionnelle terminale partielle** ; **raccordement au cycle
Scheduler de production non démontré**. Les lacunes de tests et de composition
ne suffisent pas à conclure à un défaut interne du service d'exécution ou de
l'autorité SQL.

#### Conséquence pour G

Le plan G devra raccorder ces frontières sous l'autorité du Scheduler existant
et définir la reprise idempotente autour de la frontière exécution mémoire /
commit terminal : si le processus tombe après l'effet métier mais avant le
commit, la politique dépendra du contrat d'idempotence du handler et ne pourra
pas être déduite du seul reçu SQL. Ajouter des tests de clôture pour chaque
issue, de rollback et de concurrence réelle avant d'affirmer la robustesse
transactionnelle complète.

Aucun code ni test n'a été modifié.



### 2026-12-08 — A2 : revendication durable des commandes Scheduler

Inspection de l'autorité SQL des commandes GitHub Research, du port de
revendication canonique et de leurs tests restaurés.

#### Revendication et concurrence

- `DbApiGitHubResearchSchedulerCommandStore.claim_next_pending()` choisit
  la commande `pending` selon priorité décroissante, date d'émission puis
  référence. Il fait passer son état à `claimed`, incrémente
  `state_version` et enregistre `claimed_by` et `claimed_at`.
- Sur PostgreSQL, la sélection utilise une CTE avec
  `FOR UPDATE OF s SKIP LOCKED`, puis un `UPDATE ... RETURNING` conditionné
  par le maintien de l'état `pending`. La transaction est commitée après
  reconstruction du graphe typé et de son état ; les erreurs déclenchent
  rollback.
- La voie qmark utilisée notamment par SQLite applique le même changement
  conditionnel et atomique au niveau de la base, mais ne comporte pas
  `SKIP LOCKED`. Le test qui vérifie ce verrouillage porte explicitement
  sur la voie PostgreSQL et utilise une connexion simulée pour inspecter le
  SQL ; il ne constitue pas un test de concurrence PostgreSQL réelle.
- `claim_next_for_running_canonical_scheduler()` exige une vue du Scheduler
  existant dont `running` vaut vrai et un store conforme au port. Il ne crée
  ni ne démarre de Scheduler. La propriété canonique du Scheduler est donc
  contrôlée avant la revendication SQL.

#### Limite de récupération

- Le schéma de commande connaît les états `pending`, `claimed`,
  `running`, `completed`, `failed` et `cancelled`. La revendication
  examinée fait uniquement `pending -> claimed`.
- Dans l'autorité de commande examinée, aucun bail de revendication,
  `claimed_until`, expiration automatique, balayage des commandes
  abandonnées ou retour idempotent `claimed -> pending` n'a été identifié.
  Le timestamp `claimed_at` est une trace de prise en charge, pas une
  preuve d'expiration ou de récupération.
- Le lancement durable déjà audité vérifie l'état et le propriétaire de
  commande attendus lorsqu'il engage la tâche. Le commit terminal met à jour
  l'état de commande avec l'issue de l'exécution. Ces étapes encadrent le
  chemin nominal, mais ne démontrent pas la récupération d'une commande
  restée `claimed` si le processus tombe avant le commit de lancement.
- Ne pas confondre cette limite avec les réservations de ressources :
  celles-ci ont leur propre `expires_at`, mais leur récupération automatique
  après crash n'est pas davantage démontrée dans les autorités examinées.

#### Couverture et qualification

Les tests présents couvrent la reconstruction du graphe de commande,
l'insertion et le rejeu exact, la collision sur une même corrélation GitHub,
l'ordre de priorité, le refus d'un Scheduler arrêté et la présence de
`SKIP LOCKED` dans le SQL PostgreSQL. Ils ne démontrent pas une course réelle
entre plusieurs connexions, le crash après claim, ni la récupération d'une
commande durablement `claimed`.

Qualification : **revendication atomique et propriété du Scheduler câblées** ;
**récupération des claims orphelins non démontrée** ; **concurrence réelle
multi-connexions non testée**. Il s'agit d'une lacune de reprise et de preuve,
pas d'un défaut d'atomicité nominale établi.

#### Conséquence pour G

Le plan G devra traiter la récupération de commande revendiquée séparément
de l'expiration des réservations et définir une règle idempotente tenant
compte du Scheduler propriétaire, de la version d'état et de l'éventuel
ticket de lancement déjà engagé. Aucun mécanisme de réattribution ne doit
être ajouté avant d'avoir établi cette frontière afin d'éviter de relancer
une commande dont le lancement durable a déjà réussi.

Aucun code ni test n'a été modifié.



### 2026-12-08 — A2 : revendication durable des commandes et reprise du propriétaire

Inspection du modèle de commande GitHub, de l'adaptateur SQL relationnel,
du port de revendication canonique et de leurs tests.

#### Persistance et revendication

- La commande typée est persistée sous forme de tables relationnelles
  normalisées : commande, autorisation, corrélation GitHub, payload de
  recherche, budgets, requête de route et références de contexte/preuves.
  Le rejeu exact de la même commande est idempotent ; une collision
  d'identité/digest est refusée et l'insertion partielle est rollbackée.
- L'état initial est `pending`. Le port
  `claim_next_for_running_canonical_scheduler()` exige une vue du Scheduler
  déjà actif, puis délègue une revendication atomique à l'autorité SQL.
  Il ne crée ni ne démarre le Scheduler.
- Sur PostgreSQL, la sélection ordonnée utilise
  `FOR UPDATE OF s SKIP LOCKED`, puis met à jour la ligne de commande
  `pending -> claimed`, incrémente sa version et persiste
  `claimed_by` / `claimed_at` dans la même instruction. Le chemin DB-API
  SQLite emploie une mise à jour conditionnelle sur l'état pending.
- L'ordre de sélection est priorité décroissante, date d'émission puis
  référence. Les tests de revendication vérifient le garde-fou Scheduler
  actif et la présence de `SKIP LOCKED` dans la requête PostgreSQL ; ils ne
  simulent pas une concurrence PostgreSQL réelle entre plusieurs connexions.

#### Frontière de reprise constatée

- L'adaptateur SQL de commande expose `put_command`, `get_command`,
  `get_state`, `claim_next_pending` et la lecture des commandes pending.
  Dans cette autorité, aucune opération de passage claimed→running,
  d'achèvement/échec/annulation de commande, de libération du claim ou de
  réattribution à un autre Scheduler n'a été identifiée.
- Le schéma accepte plusieurs états (`pending`, `claimed`, `running`,
  `completed`, `failed`, `cancelled`), mais l'existence des valeurs
  autorisées ne prouve pas l'existence des transitions qui les écrivent.  L'horodatage `claimed_at` est persisté sans deadline/lease d'ownership
  ni mécanisme de récupération d'un claim abandonné.
- Les tâches Scheduler possèdent leur propre machine d'état et leurs
  tentatives/retries ; cela ne clôt pas automatiquement l'état de la  commande GitHub parent. Il faut donc distinguer le cycle durable de
  commande de celui des tâches qui peuvent en découler.
- La fonction de revendication est un adaptateur utilisable par un Scheduler
  actif, mais son raccordement au cycle `Scheduler.run()` OpenRC et à la  continuation de recherche n'a pas été établi dans les compositions déjà
  examinées.

Qualification : **persistance et revendication atomique disponibles** ;**cycle de vie après revendication et récupération d'un propriétaire disparu
non démontrés dans l'autorité examinée** ; **raccordement au Scheduler de
production non établi**. C'est une lacune de cycle de vie/raccordement à
arbitrer, pas une preuve que la requête SQL de revendication est défectueuse.
#### Conséquence pour G

Le plan G devra décider si la commande GitHub est un agrégat durable qui doit
être clôturé avec les tâches qu'elle engendre, et définir les transitions
idempotentes correspondantes. Il devra également traiter les claims abandonnés
sans réattribuer aveuglément une commande dont un effet métier pourrait déjà
être en cours. Les contrôles doivent rester transactionnels dans l'autorité
SQL existante, sous décision du Scheduler ; aucun gestionnaire de claims
parallèle n'est justifié.

Aucun code ni test n'a été modifié.



### 2026-12-08 — A2 : passe transversale commandes, tentatives et reprises

Dernière vérification croisée du modèle de tâches, du plan d'admission,
de la transaction SQL de lancement, de la transaction terminale et des tests
associés.

#### Cohérence du cycle tâche / tentative

- Le modèle distingue les états de tâche
  `planned`, `ready`, `running`, `paused`, `retry-wait` et les états
  terminaux `completed`, `failed`, `cancelled`, `timed-out`.
  Les tentatives ont leur propre état et leur propre identité.
- Une tentative réussie clôt la tâche. Un échec ne déclenche
  `retry-wait` que si l'échec est déclaré retryable et que le budget
  `max_attempts` n'est pas épuisé ; sinon la tâche devient `failed`.
  Annulation et timeout sont des transitions terminales distinctes, pas
  des retries implicites.
- Le planificateur d'admission reste pur : il refuse une tâche terminale,
  diffère une tâche non prête, rejette l'épuisement du budget et diffère
  une reprise avant `retry_not_before`. La politique de backoff est
  déterministe, entière et plafonnée.
- La politique de retry calcule `retry_not_before`, mais l'admission reçoit
  cette date comme donnée de son candidat. Le modèle durable de tâche et la
  table SQL de tâches examinée ne portent pas de colonne dédiée à cette date.
  Les tentatives gardent leurs dates de début/fin et leur référence d'échec.
  La reconstruction du calendrier de retry après redémarrage n'est donc pas
  démontrée par les interfaces et tests examinés : il faut vérifier si le
  temps de reprise est recalculé depuis l'échec et la politique versionnée,
  ou s'il doit être persisté explicitement.

#### Cohérence commande / tâche / budget

- La transaction SQL de lancement vérifie que la commande est revendiquée
  par le Scheduler appelant, autorise les états `claimed` et `running`,
  puis passe/maintient la commande à `running` avec CAS de version.
- Dans la même transaction, elle charge le budget, consomme les unités
  prévues, réserve les ressources, fait passer la tâche `ready -> running`,
  écrit la tentative et la transition, puis le reçu de lancement. Toute
  divergence ou échec provoque rollback.
- La transaction terminale examinée clôt la tentative, transitionne la tâche,
  libère la réservation et écrit le reçu terminal atomiquement. Elle ne
  clôture pas l'agrégat de commande parent. Une commande peut donc rester
  `running` après la fin d'une tâche, ce qui est compatible avec plusieurs
  tâches par commande, mais aucun mécanisme de clôture finale de la commande
  n'a été établi.
- Les tests couvrent les transitions de modèle (succès, échec retryable,
  épuisement), le backoff nominal, les écritures de lancement atomiques,
  le rejeu exact et rollback sur snapshot ressource obsolète. Ils ne
  démontrent pas la reprise après crash d'une tentative en cours, la
  reconstruction du backoff depuis SQL, la concurrence PostgreSQL réelle,
  ni la clôture globale d'une commande multi-tâches.

#### Qualification transversale

- **Mécanismes internes présents** : politique de retry, transitions métier
  de tâche/tentative, admission bornée, claim SQL, transaction atomique de
  lancement et transaction terminale.
- **Raccordements non démontrés** : orchestration complète de ces primitives
  par le Scheduler OpenRC ; propagation du résultat terminal vers la
  commande GitHub parent ; reconstruction/reprise après crash des claims,
  tentatives et calendriers de retry.
- **Aucun défaut interne supplémentaire reproduit** dans cette passe.
  Les points non couverts restent des limites de preuve ou des décisions
  d'intégration, et ne sont pas requalifiés en pannes.

Aucun code ni test n'a été modifié.



## 2026-12-08 — Clôture de l'audit A2 et proposition de plan G

Cette section consolide les constats A2 et fixe l'ordre de reprise. Elle ne
vaut pas autorisation de modifier le code : le plan G est soumis à validation
du mainteneur avant toute correction.

### Rectification de portée — cycle de commande

La tranche « revendication durable des commandes et reprise du propriétaire »
décrivait l'interface de l'adaptateur de commande prise isolément. Sa formule
selon laquelle aucune transition claimed→running ou clôture de commande
n'existait était trop large lorsqu'on la rapporte à l'ensemble des autorités
SQL.

La passe transversale a établi que :
- l'autorité SQL de lancement vérifie le propriétaire et l'état de commande
  `claimed` ou `running`, puis fait passer/maintient la commande à
  `running` dans la transaction du lancement ;
- l'autorité SQL terminale met à jour la commande possédée lors du commit
  terminal de la tâche ;
- cela ne démontre toujours pas le cycle complet d'une commande multi-tâches,
  la règle de clôture globale, ni la récupération d'un claim abandonné avant
  lancement durable.

Il faut donc lire la limite précédente comme une absence de transitions dans
le store de revendication isolé, et non comme une absence de transitions dans
toutes les autorités SQL. La qualification consolidée est : **chemin nominal
claim → lancement → issue terminale partiellement raccordé par autorités
transactionnelles distinctes ; agrégation multi-tâches et récupération après
crash non démontrées**.

### Bilan A2

A2 a inspecté les contrats cellulaires, les flux EventBus et journaux, les
frontières memfd, les intégrations E5/OpenVINO/Qdrant, les compositions
Scheduler/OpenRC, les handlers, l'admission, les réservations, les claims,
les tentatives, les retries et les commits terminales.

Les constats sont désormais classés en quatre catégories qui ne doivent pas
être confondues :

1. **Défauts confirmés par inspection du chemin raccordé ou par échec
   reproductible dans les éléments disponibles** :
   - le replay du journal transport est interrompu par une ligne invalide ou
     empoisonnée ; une erreur de lecture peut bloquer le traitement des lignes
     suivantes ;
   - la géométrie transport Cell Lens matérialise des endpoints inconnus
     comme points/ancres synthétiques ;
   - la géométrie satellite processus appelle `_unit_hash`, symbole absent
     de ce module ;
   - l'arrêt d'`EventRecorder` ne désabonne pas sa file EventBus, laissant
     une file orpheline alimentée et réutilisée au redémarrage ;
   - le service OpenRC conserve une tâche d'attente `stop_event.wait()`
     lorsque la tâche Scheduler termine la première ;
   - le writer de snapshots peut rapporter zéro écriture et abandonner le
     lot entier après une exception globale, même si une partie du lot a déjà
     été écrite. La granularité de l'écriture partielle n'est pas rapportée.

2. **Raccordements manquants ou incomplets, sans défaut interne démontré** :
   - cycle de vie des producteurs KernelTelemetry et LinuxHardwareCollector
     dans le Scheduler (start/stop périodiques) ;
   - intégration générale des handlers catalogués et des services
     d'instance/exécution au cycle Scheduler OpenRC ;
   - pipeline borné de continuation au Scheduler de production ;
   - raccordement général des blocs memfd entre publication Scheduler et
     acquisition par les composants ; le chemin spécialisé de génération
     de route reste distinct ;
   - démarrage du vrai backend E5/OpenVINO dans la composition standard,
     SQL/E5/Qdrant dans un flux de dispatch général, et branchement du sink
     de superviseur passif ;
   - intégration de certains outils/intakes GitHub au dispatch canonique.
     Le watcher GitHub 0289 et Cell Lens restent des tâches sœurs optionnelles,
     pas des gestionnaires d'orchestration concurrents.

3. **Contrats, fixtures ou attentes de tests désalignés** :
   - exigences `eventbus_observation_only` incompatibles avec la doctrine
     mainteneur du 2026-12-07 : le même EventBus porte messages ciblés/diffusés,
     réponses corrélées et observation ; Scheduler reste l'autorité admission,
     sélection et exécution ;
   - fixtures Copilot anciennes à quatre champs face au schéma courant à
     dix champs ;
   - fixtures de normalisation processus sans `host_ref` face au contrat
     actuel d'identité hôte ;
   - assertions Cell Lens `zone_id` et relations d'architecture/processus
     qui mélangent dépendances déclaratives, composition et tunnels actifs ;
   - assertion `operational_interval` empêchant la construction du Scheduler
     avant le scénario visé ;
   - import de `SCHEDULER_RUNTIME_COMPONENT_SPECS` échouant dans
     l'environnement des tests : collision/ordre de résolution reste une
     hypothèse, non une cause établie.

4. **Limites de preuve et décisions d'architecture à prendre** :
   - concurrence réelle multi-connexions PostgreSQL et récupération des
     claims/réservations orphelins ;
   - reprise après crash entre commit de lancement, création/armement,
     exécution en mémoire et commit terminal ;
   - persistance/reconstruction de `retry_not_before` ;
   - clôture d'une commande GitHub parent pouvant produire plusieurs tâches ;
   - expiration effective des DataHandle TTL et nettoyage des remises memfd
     diffusées sans acquisition ;
   - rotation/troncature des journaux, déduplication, fsync, batch et
     reconstruction croisée snapshots/transport ;
   - courses annulation/fin, handler ignorant l'annulation, et rollback des
     issues terminales non nominales ;
   - mutabilité des métadonnées/payloads Event, validation stricte de
     `Request.timeout`, timestamps et contrats historiques
     `CellObservationEvent`/`CellTransportEvent`.

Les cinq premiers défauts listés sont des cibles de correction candidates ;
les autres points ne doivent pas être promus au rang de panne sans
reproduction ou arbitrage contractuel. Les défauts Cell Lens de géométrie
restent distincts des désalignements des tests de relations.

### Plan G proposé — ordre d'exécution

#### G0 — Préconditions et protection de la doctrine

- Geler le périmètre et conserver une seule branche de travail
  `docs/unification-027x`.
- Traduire la doctrine du 2026-12-07 en critères de revue : Scheduler seul
  ordonnanceur ; EventBus transport cellulaire et observation ; Cell Lens et
  superviseur passifs ; PostgreSQL autorité durable ; Qdrant projection ;
  pas de manager, registre, bus ou protocole parallèle.
- Pour chaque intervention, préciser si elle corrige un défaut, câble une
  capacité existante ou réaligne un contrat/test.
- Maintenir les chemins optionnels indépendants : l'indisponibilité de
  Cell Lens, GitHub Exchange ou d'un backend ne doit pas empêcher le
  démarrage du Scheduler si le contrat le prévoit.

#### G1 — Corrections localisées des défauts confirmés

1. **EventRecorder** : désabonnement effectif à l'arrêt, comportement
   stop/start idempotent et test garantissant qu'aucun message n'est ajouté
   après stop.
2. **Replay transport** : isoler les enregistrements invalides, conserver
   diagnostic et progression du curseur sans masquer les erreurs ; décider
   explicitement du traitement d'une ligne partielle et de la reprise après
   poison record.
3. **Géométrie Cell Lens** : ne créer aucun point pour un endpoint non observé ;
   ignorer ou représenter comme référence non résolue sans tunnel actif.
4. **Satellites processus** : utiliser la primitive d'identité stable déjà
   existante dans `cell_lens_layout.py`, avec tests de stabilité.
5. **Arrêt OpenRC** : annuler/join toutes les tâches auxiliaires dans un
   finally robuste ; une erreur d'arrêt d'un service optionnel ne doit pas
   empêcher le nettoyage des autres tâches.
6. **Writer snapshots** : rendre le résultat d'écriture fidèle aux lignes
   effectivement persistées et expliciter la politique de reprise d'un lot
   partiellement écrit.

Valider chaque défaut par un test de régression ciblé avant d'enchaîner ; ne
pas regrouper les six corrections dans une modification opaque.

#### G2 — Réalignement des contrats et tests

- Remplacer les hypothèses `eventbus_observation_only` par le contrat
  cellulaire décidé, dans les déclarations, validateurs et tests concernés.
- Réconcilier fixtures Copilot avec le schéma versionné courant sans affaiblir
  le validateur.
- Corriger les fixtures processus pour fournir l'identité hôte canonique ;
  n'inférer jamais l'hôte depuis PID, nom de processus ou machine locale.
- Séparer dans Cell Lens : composition déclarative, état déclaré/instancié/
  actif, relations de dépendance et tunnels de transport réellement observés.
- Corriger les fixtures/conditions `operational_interval` et diagnostiquer
  l'import VisPy dans un processus propre avant tout changement d'export.
- Ne pas réintroduire `zone_id` comme contrat CellState uniquement pour
  satisfaire un test de présentation.

#### G3 — Raccordement du cycle de vie sous Scheduler

- Partir de la composition OpenRC 0289 et intégrer les primitives existantes
  au cycle Scheduler : claim, admission, lancement, binding catalogue,
  création/armement, exécution et commit terminal.
- Faire du Scheduler le seul propriétaire des décisions et des transitions ;
  garder EventBus comme transport, jamais comme ordonnanceur.
- Définir explicitement les composants qui nécessitent start/stop, notamment
  KernelTelemetry et LinuxHardwareCollector, sans imposer ces méthodes à
  toute implémentation de TelemetryRecorder.
- Câbler les services SQL/E5/OpenVINO/Qdrant et les handlers existants par
  injection/composition ; remplacer le backend factice uniquement dans la
  composition qui doit réellement fournir l'inférence.
- Préserver GitHub watcher et Cell Lens comme services optionnels/tâches
  sœurs, avec arrêt complet et isolation des erreurs.
- Câbler le sink de superviseur seulement comme consommateur passif des
  événements/cellules.

#### G4 — Durabilité, idempotence et récupération

- Établir la politique d'idempotence de chaque handler et la frontière entre
  effet métier et commit terminal ; ne jamais promettre une exécution
  exactement une fois si un crash peut survenir entre les deux.
- Définir la reprise des tâches/tentatives RUNNING, des claims de commande
  et des réservations actives/échues, avec CAS, ownership et reçus durables.
- Définir la source de vérité de `retry_not_before` : recalcul déterministe
  depuis échec + politique versionnée, ou persistance explicite.
- Définir la clôture d'une commande parent en tenant compte de toutes ses
  tâches et de leurs résultats, sans fermer la commande au premier succès
  si d'autres tâches sont attendues.
- Définir TTL et nettoyage des DataHandle/memfd, notamment diffusion avec
  destinataire qui n'acquiert pas, sans imposer memfd aux petits vecteurs.
- Ajouter les garanties de journalisation choisies : rotation, poison record,
  déduplication, batch, flush/fsync et limites de reconstruction.

#### G5 — Validation intégrée et critères de sortie

- Tests unitaires ciblés de chaque défaut corrigé et de chaque contrat réaligné.
- Tests transactionnels SQLite pour rollback/replay, puis PostgreSQL réel
  multi-connexions pour claim, lancement, commit terminal et concurrence CAS.
- Tests de crash/reprise aux frontières claim, lancement, instance, exécution,
  commit terminal et arrêt OpenRC.
- Test d'intégration du service OpenRC prouvant le cycle complet d'une tâche
  et l'isolation des services optionnels.
- Test EventBus prouvant ciblage, diffusion, réponse corrélée et observation
  sans admission ni ordonnanceur dans le bus.
- Test Cell Lens prouvant que seuls endpoints/relations effectivement connus
  deviennent tunnels et que les trois groupes d'affichage restent des
  projections du graphe unifié.
- Relancer les suites ciblées puis la suite complète ; publier le bilan exact,
  sans assimiler absence de test à preuve de panne.

### Critères d'acceptation de G

G est terminé lorsque :
- les défauts confirmés ont chacun un test de régression et une correction
  isolée ;
- les contrats et fixtures reflètent la doctrine mainteneur sans compromis
  de façade ;
- le Scheduler OpenRC orchestre le cycle complet avec reprise idempotente
  explicitement définie ;
- les états commande/tâche/tentative/réservation restent cohérents après
  succès, échec, retry, annulation, timeout et crash simulé ;
- les composants optionnels ne bloquent ni ne remplacent l'autorité Scheduler ;
- les tests PostgreSQL concurrents et l'intégration complète valident les
  garanties annoncées.

**Statut : A2 clôturé sur le plan d'audit documentaire ; G proposé, en attente
de validation du mainteneur. Aucun code ni test n'a été modifié.**



### Prise en compte de `code_rule.md` dans G

Le document `code_rule.md` n'est ni abandonné ni réputé intégralement audité
par la clôture A2. Il reste la source historique des règles de code et de leur
provenance. `DEVELOPMENT_CONTRACT.md` en est la synthèse opérationnelle
courante, complétée par les décisions mainteneur et les constats A2 ; en cas
de divergence, une règle historique ne doit pas écraser une décision
mainteneur plus récente sans arbitrage explicite.

Avant toute correction de code, G0 inclut donc une passe de réconciliation
ciblée de `code_rule.md` :
- relever les règles encore normatives et leur portée ;
- identifier les règles déjà synthétisées dans le présent contrat, sans les
  recopier inutilement ;
- marquer les règles dépassées ou contradictoires avec les décisions
  mainteneur datées, en conservant leur provenance et leur historique ;
- repérer les règles qui ne sont pas encore couvertes par A2/G et décider
  si elles sont applicables au périmètre de reprise ;
- relier chaque règle applicable aux phases G et à des critères vérifiables.

Cette passe ne signifie pas une relecture aveugle des 255 fichiers ni une
réécriture globale de `code_rule.md`. Elle doit être exhaustive sur les
règles applicables au périmètre G, mais ciblée sur les domaines concernés.
Toute modification de `code_rule.md` sera proposée/documentée avant
d'altérer le code ; le fichier source ne sera pas remplacé par le contrat
directeur.

Le démarrage de G1 reste conditionné à cette réconciliation et à la validation
du plan G par le mainteneur.



### G — Audit transversal des générateurs et structures `yield`

Les structures utilisant `yield`, `yield from` ou un générateur asynchrone
font partie du périmètre de vérification G. Cette vérification est
transversale : elle s'applique aux composants, handlers, transports,
collecteurs, outils et tests, et pas uniquement aux défauts déjà recensés
dans A2.

L'inventaire doit couvrir :
- les fonctions génératrices synchrones (`def` avec `yield` ou
  `yield from`) ;
- les générateurs asynchrones (`async def` avec `yield`) ;
- les délégations `yield from`, itérations `for` et `async for`, ainsi que
  les adaptateurs qui transforment ou filtrent leurs flux ;
- les générateurs qui portent une ressource, une transaction, un abonnement,
  une tâche ou un contexte de durée de vie.

Pour chaque structure, vérifier selon son contrat :
- ordre, cardinalité, type et intégrité des éléments émis ;
- propagation des exceptions, valeurs de retour et erreurs de délégation ;
- comportement à l'épuisement, à l'arrêt anticipé et à la consommation
  partielle ;
- fermeture déterministe : `close()` pour les générateurs synchrones,
  `aclose()` pour les générateurs asynchrones, et exécution effective des
  blocs `finally` ;
- annulation et propagation de `CancelledError` dans les flux asynchrones,
  sans avaler une annulation ni laisser une tâche ou ressource orpheline ;
- absence de fuite, double fermeture, double consommation ou perte/duplication
  d'éléments lors d'une reprise ;
- respect des frontières de backpressure, buffers et files, sans accumuler
  indéfiniment les éléments si le contrat exige un flux borné ;
- compatibilité avec les types attendus et les contrats de cycle de vie
  Scheduler/EventBus.

La syntaxe Python correcte est `async def ...: yield ...` pour un générateur
asynchrone ; il n'existe pas de mot-clé composé `async yield`. Les
`await` et `yield` doivent être analysés dans leur contexte d'exécution.

**Politique de correction :** les structures ne seront pas réécrites
systématiquement. Une correction est requise lorsqu'un défaut est confirmé,
qu'un contrat est violé ou qu'une règle intégrée au contrat l'exige. Les
structures correctes et intentionnelles sont conservées. Les changements
seront isolés, accompagnés de tests ciblés couvrant notamment arrêt anticipé,
exception, fermeture et annulation lorsque ces scénarios sont applicables.

Cet audit est ajouté au périmètre G ; il ne constitue pas un nouveau
préalable documentaire ni une demande de relire intégralement
`code_rule.md`.



### G — Outils de conformité statique : Ruff et Pyright

Ruff et Pyright sont des instruments centraux de l'audit global de conformité,
et non de simples contrôles de finition. Ils doivent être appliqués au code
du projet dans son ensemble, avec une progression par périmètre/composant
pour rendre les écarts attribuables et corrigeables.

- **Ruff** : relever les erreurs statiques, imports et symboles inutilisés,
  défauts de sûreté détectés par les règles activées, problèmes de style et
  complexité lorsque les règles correspondantes sont configurées.
- **Pyright** : contrôler la cohérence des annotations et des types, les
  retours et paramètres, les valeurs optionnelles, les unions, les protocoles,
  les génériques et la compatibilité des interfaces entre composants.
- **Code rules** : confronter les résultats et les zones non couvertes aux
  règles du présent contrat. Un résultat Ruff/Pyright propre ne prouve pas à
  lui seul la conformité architecturale ou comportementale.
- **Structures dynamiques** : examiner explicitement les générateurs,
  `yield from`, générateurs asynchrones, décorateurs, introspection,
  frontières DB-API, EventBus et adaptateurs où les types statiques peuvent
  perdre de l'information.

#### Méthode d'audit

1. Établir l'état réel des outils : versions installées, commandes utilisées
   par le dépôt/CI, fichiers de configuration et périmètres effectivement
   analysés. Ne pas inventer une configuration ni présumer qu'un défaut
   détecté est nouveau.
2. Produire un état initial Ruff et Pyright sans correction automatique,
   conserver les résultats et les rattacher au commit audité.
3. Classer chaque constat : violation d'une règle, défaut probable,
   désalignement de typage/contrat, dette préexistante, faux positif ou
   exception justifiée. Les suppressions et exclusions doivent être
   examinées, pas acceptées par défaut.
4. Corriger progressivement par composant et par règle, sans lancer un
   autofix global qui masquerait l'origine ou modifierait massivement le
   comportement.
5. Ajouter ou ajuster les annotations et contrats à la source correcte ;
   ne pas contourner Pyright par des `Any`, casts ou suppressions sans
   justification documentée.
6. Rejouer les deux outils après chaque lot, puis globalement, et ajouter
   des tests comportementaux là où l'analyse statique ne peut prouver le
   contrat.

L'inspection des emplacements racine usuels `pyproject.toml`,
`ruff.toml`, `.ruff.toml`, `pyrightconfig.json` et `setup.cfg` sur la
branche au moment de cette mise à jour n'a trouvé aucun de ces fichiers.
Cela ne prouve pas l'absence de configuration ailleurs ni l'absence des
outils dans l'environnement : G0/G1 devra localiser les commandes, la
configuration effective et les exclusions avant d'établir le baseline.

**Critère de conformité :** les écarts Ruff/Pyright doivent être traités ou
explicitement justifiés et limités ; aucune règle ne doit être désactivée
simplement pour obtenir un rapport vert. Le but est la conformité du
développement aux règles, pas seulement un score sans erreurs.


### G0 — Baseline initial du dépôt et démarrage de l'audit global

**Référence auditée :** branche `docs/unification-027x`, commit
`9b4780efd7c400a4234d3d6c533174e18bc33fd2` (HEAD observé au démarrage
de G).

Inventaire GitHub récursif de l'arbre complet (6 839 entrées, arbre non
tronqué) :

- Aucun `pyproject.toml`, `ruff.toml`, `.ruff.toml`,
  `pyrightconfig.json`, `setup.cfg`, `tox.ini`, `mypy.ini`,
  `dependency.txt` ou fichier de requirements global n'a été trouvé aux
  emplacements recherchés dans l'arbre versionné.
- Le seul manifeste de dépendances identifié est
  `config/requirements-qdrant-client-0271.txt`.
- `pytest.ini` ne configure que `testpaths = tests`,
  `pythonpath = src` et le marqueur `integration`.
- `.github/workflows/` ne contient que son README. Celui-ci précise
  qu'aucun workflow actif ne doit être ajouté à ce dépôt ; le workflow de
  recherche contrôlée appartient au bundle du dépôt `newicody/projects`.
- La recherche GitHub de code pour `ruff` et `pyright` n'a retourné aucun
  résultat indexé. Ce résultat ne prouve ni l'absence des exécutables dans
  l'environnement local, ni l'absence de références non indexées dans les
  fichiers.

**Limite de cette première mesure :** l'inventaire distant établit l'absence
des configurations usuelles ci-dessus, mais il ne permet pas d'exécuter Ruff
ou Pyright ni de connaître les versions installées dans le venv local. Aucun
rapport de diagnostic Ruff/Pyright n'est donc déclaré disponible ou exécuté.
Le baseline exécutable devra être produit dans l'environnement de travail
local, sur ce commit exact, avant toute correction ou autofix.

**Suite G0 :** examiner les tests de conformité AST et les règles existantes,
les scripts/outils de développement et les périmètres réellement exclus ;
puis établir localement les versions et commandes Ruff/Pyright et exécuter
les diagnostics initiaux sans modification. Les constats seront classés
par règle, fichier et composant. Aucun code ni test n'est modifié à cette
étape.


### G0 — Première lecture du contrôle AST transversal

Fichier examiné : `tests/rules/test_code_rule_compliance.py`
(blob `3e89a655d44ba5a85dbc513631fc4331cd07dc36`).

L'arbre Git au commit de référence contient 501 fichiers Python dans
`tests/rules/`, 429 fichiers Python sous `src/`, 1 117 fichiers Python
sous `tests/` et 225 fichiers Python sous `tools/`.

Le contrôle AST transversal actuel contient exactement quatre tests :
1. imports externes autorisés et isolation des dépendances optionnelles ;
2. dataclasses des contrats gelées ;
3. absence d'imports de backends métier dans `kernel/scheduler.py` ;
4. isolation de l'import OpenVINO dans son module runtime dédié.

**Constat de portée, pas verdict de non-conformité :** ces quatre contrôles
sont utiles mais ne constituent pas une vérification générale des règles de
développement. Ils ne contrôlent pas transversalement les hooks et
descripteurs Python, les signatures/retours, les annotations et usages de
`Any`, les propriétés, les structures `yield`, la fermeture/annulation
des générateurs, les frontières d'effets de bord ou la propriété des cycles
de vie. Une partie de ces invariants peut être couverte par les 501 tests
spécialisés ; leur couverture doit être cartographiée avant d'ajouter des
contrôles génériques.

La prochaine passe doit donc établir une matrice règle → contrôle existant
(test AST, test spécialisé, Ruff, Pyright ou revue comportementale), en
distinguant explicitement « contrôlé », « partiellement contrôlé » et
« non contrôlé ». Ne pas conclure que les 501 fichiers garantissent à eux
seuls la couverture complète des règles.


## G1 — Baseline Ruff et Pyright

**Environnement local communiqué le 2026-12-08**
- Python : `3.14.7`
- Ruff : `0.17.6`
- Pyright : `1.1.414`

**Périmètre diagnostiqué :** `src tests tools`. Les commandes sont exécutées sans correction automatique et leurs sorties ont été transmises dans le fichier de résultats de la session.

**Ruff**
- Code retour : `1`
- Total : **2 820 diagnostics**.
- `2 162` diagnostics sont annoncés comme corrigeables avec `--fix`; parmi eux, `196` nécessiteraient `--unsafe-fixes`. Ce décompte ne constitue pas une autorisation d'autofix.
- Principales familles : `I001` imports non triés (1 199), `RUF100` directives `noqa` inutilisées (298), `UP035` imports dépréciés (266), `TRY004` vérifications de type sans erreur explicite (140), `EXE001` shebang/fichier non exécutable (122), `BLE001` exceptions trop générales (99), `F401` imports inutilisés (95), `B009` accès `getattr` à nom constant (80), `UP037` annotations entre guillemets (73), `UP022` redirection stdout/stderr (72).
- La sortie détaillée est conservée localement par l'utilisateur dans `/tmp/autodoc-ruff-baseline.txt`; le résumé statistique seul ne suffit pas à autoriser des corrections en lot.

**Pyright**
- Code retour : `1`
- Total : **1 441 erreurs**, **1 avertissement**, **0 information**.
- Familles dominantes : `reportArgumentType` (840), `reportAttributeAccessIssue` (185), `reportIndexIssue` (170), `reportCallIssue` (62), `reportOptionalMemberAccess` (44), `reportReturnType` (37), `reportOptionalSubscript` (27).
- Les plus fortes concentrations observées comprennent `tools/visualize_cell_population_vispy.py` (84), `tests/visualization/test_cell_lens_vispy_geometry.py` (68), `tests/runtime/test_bus_visualization_adapter.py` (48) et `src/kernel/scheduler_task_graph.py` (32). Ces concentrations orientent l'examen mais ne prouvent pas à elles seules la responsabilité des fichiers.

**Interprétation et garde-fous**
- Cette mesure établit une baseline d'outillage, pas un décompte de bugs fonctionnels ni de violations indépendantes : les diagnostics peuvent se recouper et certains dépendent de stubs/types tiers ou de la configuration du projet.
- Aucun `--fix`, `--unsafe-fixes`, changement de configuration Ruff/Pyright ou modification de source n'est autorisé à ce stade.
- Étape suivante : classifier les diagnostics par règle, emplacement et cause probable ; distinguer non-conformité certaine, problème de typage, configuration/stubs, dette mécanique et cas nécessitant une revue sémantique. Les règles touchant aux exceptions, aux valeurs par défaut, aux ressources et aux effets de bord sont prioritaires pour une revue de fond.


## G2 — Première classification des diagnostics

La sortie locale fournie le 2026-12-08 permet une première classification agrégée. Elle ne contient pas le fichier Ruff détaillé : seul le résumé `--statistics` est disponible. La classification Ruff ci-dessous est donc une classification par règle, pas encore par occurrence/emplacement.

### Ruff — familles et traitement

**A. Dette mécanique candidate, à traiter après validation du périmètre**
- `I001` (1 199), `RUF100` (298), `F401` (95), `UP037` (73), `RUF022` (32), `UP017` (39), `RUF010` (36), `UP012` (17), `UP035` (266).
- Ces règles ne sont pas toutes interchangeables : imports inutilisés et `noqa` peuvent révéler des dépendances optionnelles, des imports à effets de bord ou des suppressions devenues obsolètes. Les conversions de types/annotations doivent respecter la compatibilité Python et les contrats de dépendances.
- Aucun lot automatique avant inspection des occurrences et validation des imports optionnels.

**B. Sémantique, contrats et effets de bord — revue prioritaire**
- `BLE001` (99) : exceptions interceptées trop largement ; vérifier propagation, frontière de résilience et absence de masquage d'erreur.
- `TRY004` (140) : validation de type ; vérifier que la distinction type/valeur et le type d'exception correspondent au contrat d'entrée.
- `RUF009` (13), `B008` (2), `RUF012` (1) : appels ou valeurs mutables dans des valeurs par défaut ; vérifier évaluation à la définition, partage d'état et cycle de vie.
- `S110` (13) : exceptions ignorées ; vérifier si l'ignorance est intentionnelle, bornée et observable ou si elle masque une panne.
- `PLW1510` (11) : sous-processus sans contrôle explicite du statut ; vérifier si le code doit examiner le résultat et comment il traite les échecs.
- `SIM115` (6) : ouverture de fichiers sans gestionnaire de contexte ; vérifier fermeture sur succès, exception et annulation.
- `B017` (2), `F821` (2), `B018` (1) : tests trop larges, nom non défini et expression sans effet apparent ; examiner comme défauts potentiellement réels.
- `UP022` (72) : redirection stdout/stderr ; vérifier que la transformation ne change pas le flux, l'encodage, la durée de vie ou le comportement des processus.
- `EXE001` (122), `EXE002` (1) : cohérence shebang/droits ; à classer comme packaging/exécution, pas comme simple style.

**C. Simplifications et modernisations à faible priorité**
- `SIM102` (43), `SIM118` (7), `SIM103` (7), `SIM117` (6), `SIM114` (3), `SIM210` (1), `C408` (13), `PIE810` (11), `FLY002` (8), `FURB*`, `UP006`, `UP032`, `UP041`, etc.
- À reporter après les règles sémantiques. Une simplification n'est retenue que si elle préserve l'ordre d'évaluation, les exceptions, les effets de bord et la lisibilité du contrat.

### Pyright — familles et zones à examiner

Répartition par règle communiquée :
- `reportArgumentType` : 840 ;
- `reportAttributeAccessIssue` : 185 ;
- `reportIndexIssue` : 170 ;
- `reportCallIssue` : 62 ;
- `reportOptionalMemberAccess` : 44 ;
- `reportReturnType` : 37 ;
- `reportOptionalSubscript` : 27 ;
- autres règles : 76 au total.

La priorité est de remonter des erreurs d'appel/arguments vers les contrats producteurs-consommateurs, puis de distinguer :
1. divergence réelle de contrat entre deux composants ;
2. absence de garde sur une valeur optionnelle ou un index ;
3. retour manquant ou type de retour incorrect ;
4. interface/protocole incomplet ou trop large ;
5. typage incomplet d'une bibliothèque externe ou stubs inadéquats.

Concentrations du rapport : visualiseur VisPy (84 diagnostics), test de géométrie Cell Lens (68), adaptateur de visualisation EventBus (48), graphe de tâches Scheduler (32), plusieurs tests de contrats contextuels (jusqu'à 23 par fichier). Les erreurs regroupées autour d'une bibliothèque graphique ou de ses stubs ne seront pas assimilées à des défauts applicatifs sans confrontation à la version installée et aux API réellement utilisées.

### Ordre de traitement G2

1. Obtenir et conserver les diagnostics Ruff détaillés avec chemin, ligne, règle et message.
2. Examiner les 99 `BLE001`, les 13 `S110`, les défauts de valeurs par défaut (`RUF009`, `B008`, `RUF012)), puis les ressources/sous-processus.
3. Pour Pyright, établir une matrice par fichier et par règle sur les 1 441 diagnostics, en séparant `src`, `tests` et `tools`. Les cas dans `src/kernel` et les contrats Scheduler/EventBus sont examinés avant les tests et outils.
4. Associer chaque groupe à la règle pertinente de `DEVELOPMENT_CONTRACT.md`, à un contrôle existant et à une décision : conforme, non conforme, non câblé, faux positif/stub/configuration, ou à reproduire.
5. Seulement après cette classification, préparer des corrections limitées et des tests de non-régression.

**Limite de preuve :** la sortie transmise inclut le résumé Ruff et le rapport Pyright complet, mais pas le contenu de `/tmp/autodoc-ruff-baseline.txt`. Les occurrences Ruff ne sont donc pas encore localisées. Aucune conclusion de conformité au niveau d'un fichier ou d'une ligne ne peut être tirée de leurs seuls totaux.


### G2 — Occurrences Ruff détaillées reçues et première vérification

Le fichier de diagnostics Ruff transmis le 2026-12-08 a été lu intégralement : **2 820 occurrences**, réparties sur **1 282 fichiers**. Il apporte les chemins, lignes, codes de règle et messages qui manquaient à la classification agrégée précédente. La mention antérieure selon laquelle le rapport détaillé n'avait pas été fourni est donc dépassée ; la présente section la remplace.

Répartition par périmètre :
- `src/` : 997 diagnostics sur 370 fichiers ;
- `tests/` : 839 diagnostics sur 690 fichiers ;
- `tools/` : 984 diagnostics sur 222 fichiers.

Les règles les plus fréquentes restent principalement mécaniques (`I001` 1 199, `RUF100` 298, `UP035` 266), mais la sortie détaillée révèle des cas concrets qui doivent être traités séparément :

**Cas potentiellement fonctionnels confirmés par confrontation au code de la branche**
- `tools/run_local_vector_indexing_live_smoke.py:493` (`F821`) : dans `main()`, la branche `--format shell` parcourt `active_plan.commands`, alors que cette fonction vient de construire la variable `plan` et ne définit pas `active_plan`. Le symbole n'est pas défini dans cette portée. Le chemin `markdown` et le chemin `execute` ne passent pas par cette expression ; le défaut concerne précisément l'affichage shell. **Non-conformité probable/erreur réelle**, à corriger avec un test ciblé après la phase de classification.
- `tools/visualize_cell_population_vispy.py:412` (`F821`) : `_unit_hash` est appelé pour calculer l'angle et le rayon des satellites, mais aucune définition ni autre occurrence de ce nom n'existe dans le fichier examiné. Le placement des satellites liés aux processus ne peut donc pas suivre ce chemin sans erreur de nom. **Erreur réelle probable**, à confirmer par le test ciblé et l'intention géométrique avant de choisir une implémentation.

Ces deux occurrences ont été confrontées aux fichiers de la branche `docs/unification-027x`, dont le HEAD est toujours `5f1f5a1c6778488a6bbfc4780939a1175a301d9d`. Cela établit que les lignes du rapport correspondent bien à l'état Git consulté pour ces deux fichiers ; cela ne prouve pas que le rapport complet a été produit sur ce même HEAD.

**Familles sémantiques localisées**
- `BLE001` : 99 occurrences, dont 78 dans `src/`, 21 dans `tools/`, aucune dans `tests/`. Examiner chaque frontière de résilience, en particulier les chemins Scheduler, EventBus, échanges GitHub et Cell Lens ; ne pas remplacer aveuglément `Exception` par une classe arbitraire.
- `S110` : 13 occurrences, toutes dans `src/` ou `tools/` (12 dans `src/`, 1 dans `tools/`). Chaque bloc silencieux doit être qualifié : nettoyage best-effort, détection d'état facultative, ou erreur opérationnelle masquée.
- `RUF009` : 13 occurrences dans les valeurs par défaut de dataclasses. Vérifier si les objets de politique sont immuables et partagés intentionnellement ; si leur construction doit être propre à chaque instance, le défaut doit être remplacé par une fabrique.
- `B008` : 2 occurrences dans une signature de test ; vérifier si les objets construits comme valeurs par défaut sont mutables/partagés et si cela fausse l'isolation du test.
- `RUF012` : 1 attribut de classe mutable dans un test de règle ; vérifier le partage inter-instances.
- `PLW1510` : 11 appels à `subprocess.run` sans argument `check` explicite. Le résultat peut être contrôlé manuellement via `returncode` ; décider à partir du code appelant, sans ajouter `check=True` si le flux gère volontairement plusieurs échecs.
- `SIM115` : 6 ouvertures de fichiers ; vérifier fermeture et durée de vie dans les chemins d'erreur.
- `F821` : 2 occurrences, toutes deux décrites ci-dessus.
- `F841` (14) et `RUF059` (7) : variables inutilisées ou dépaquetages partiellement inutilisés. Dans le visualiseur, certaines variables peuvent signaler une géométrie calculée mais non raccordée ; elles ne sont donc pas à supprimer sans examiner le chemin de rendu.
- `EXE001` (122) et `EXE002` (1) : incohérences shebang/droits. Le classement dépend de la manière prévue d'invoquer chaque outil (appel direct ou `python fichier.py`) ; aucun changement massif de permissions n'est justifié.

**Décision de traitement**
1. Les deux `F821` sont les premiers candidats à correction, avec tests reproduisant respectivement `--format shell` et le calcul des satellites de Cell Lens.
2. Examiner ensuite les 13 `S110` et 99 `BLE001` en contexte, puis les valeurs par défaut et la gestion des ressources/sous-processus.
3. Construire la matrice Pyright par fichier et par règle, en commençant par `src/kernel` et les contrats Scheduler/EventBus comme prévu.
4. Reporter les lots de formatage/imports et les modernisations jusqu'à ce que les écarts sémantiques soient qualifiés.
5. Ne modifier ni configuration ni code pendant la poursuite de la classification ; les corrections commenceront dans une tranche distincte, avec tests ciblés et non-régression.

**Limite de preuve conservée :** le rapport fourni ne donne pas le HEAD local qui a servi à son exécution. Le HEAD de branche vérifié ci-dessus correspond aux deux fichiers inspectés, mais la concordance du rapport entier reste à confirmer avant d'utiliser ses numéros de ligne pour une correction globale.


### G2 — Revue contextuelle des exceptions silencieuses (`S110`)

Les 13 occurrences `S110` ont été localisées et confrontées au code de la branche. Elles ne justifient pas un remplacement automatique par du logging ni une suppression des blocs `try/except`.

**A. Nettoyage best-effort pendant une erreur primaire — 10 occurrences**
- fermeture des callbacks de fondation externe ;
- rollback de transactions PostgreSQL / Scheduler ;
- fermeture de ressources Qdrant et PostgreSQL lors d'une construction partiellement échouée ;
- fermeture de connexion PostgreSQL et de session Qdrant.
Dans ces chemins, l'exception de nettoyage ne doit pas masquer l'erreur primaire et le code poursuit généralement la fermeture des autres ressources. Le silence est donc explicable par la priorité donnée à l'erreur initiale. Il reste à vérifier que les callbacks suivants sont toujours exécutés et que les ressources restantes ne sont pas abandonnées. **Classement provisoire : intentionnel, conformité à confirmer sur le cycle de vie complet**, pas bug démontré.

**B. Publication aval facultative — 1 occurrence**
- `src/context/github_research_love_externally_managed_runtime_0287.py:263-264` : une exception de `downstream.publish(notice)` est ignorée sans être ajoutée à `_publication_errors`, alors que les erreurs de publication EventBus sont, elles, conservées. Le même chemin tente ensuite la publication cellulaire sur EventBus si celui-ci est configuré. Selon le rôle exact de `downstream`, cette asymétrie peut rendre une perte de publication facultative invisible. **Classement : non-câblage/observabilité à examiner**, pas encore une panne métier démontrée. La doctrine EventBus canonique interdit de traiter ce downstream comme un bus parallèle ; il faut établir s'il s'agit d'un simple observateur optionnel ou d'une dépendance requise.

**C. Tolérance aux échecs de transformation de coordonnées — 2 occurrences**
- `tools/visualize_cell_population_vispy.py:855-856` : échec de conversion des coordonnées physiques/logiques ; les candidats alternatifs restent disponibles.
- `tools/visualize_cell_population_vispy.py:3549-3550` : échec de transformation de coordonnées de scène pour le hit-testing HUD ; les coordonnées restent à `None`, ce qui désactive ce test de hit.
Ces deux blocs relèvent d'un chemin graphique de secours, non du transport cellulaire ni de l'orchestration Scheduler. **Classement provisoire : tolérance locale plausible**, à valider par les tests de géométrie et les interactions UI ; aucune raison de laisser une erreur de rendu interrompre tout le visualiseur sans examiner le fallback.

**Conclusion S110 :** aucune des 13 occurrences ne doit être corrigée mécaniquement. Les 10 nettoyages sont des candidats raisonnables à une suppression d'exception secondaire, les 2 tolérances VisPy ont un fallback identifiable, et la publication aval est le cas le plus important à clarifier car son échec n'est pas comptabilisé. Les tests devront vérifier la poursuite du nettoyage, la préservation de l'erreur primaire et la visibilité des échecs de publication utiles.


### G2 — Première revue des `BLE001` aux frontières Scheduler / EventBus / composants

La revue porte sur les occurrences `BLE001` localisées dans le rapport Ruff et confrontées au code de `docs/unification-027x`. Elle ne constitue pas encore la revue des 99 occurrences : cette tranche couvre les chemins centraux Scheduler, cycle handler, ComponentProxy et ponts d'observation.

**1. Scheduler — publication d'observations (2 occurrences dans `src/kernel/scheduler.py`)**
Les erreurs de publication des CellState d'inventaire et de dispatch sont capturées puis ajoutées à `_observation_errors`. Le Scheduler conserve son rôle d'autorité d'orchestration ; une défaillance du consommateur Cell Lens ne doit pas faire échouer le dispatch métier. Le défaut n'est pas masqué puisqu'il est conservé dans un canal d'erreurs. **Classement : intentionnel et cohérent avec le contrat passif de Cell Lens**, sous réserve que la consultation de `_observation_errors` soit couverte dans la suite de l'audit.

**2. Exécution de handler — classification, projection, fermeture et publication (5 occurrences dans `src/kernel/scheduler_handler_execution.py`)**
- Le résultat de la tâche est lu avec `Task.result()` ; les exceptions ordinaires du handler deviennent l'état `failed`, tandis que `CancelledError` est traité explicitement comme annulation.
- Les erreurs de projection/commit de completion sont converties en issue d'échec typée.
- Le classificateur, le closer et le sink de notices sont des frontières best-effort : leurs échecs sont convertis en contrats explicites (`FailureClassifierError`, reçu de fermeture non réussi, publication non réussie) au lieu d'effacer l'issue primaire.
- La cancellation est traitée séparément ; les `except Exception` ne capturent pas `asyncio.CancelledError` dans le modèle Python utilisé.
**Classement : intentionnel, avec preuve d'un résultat d'erreur structuré**. Garder la distinction entre échec du handler, échec de classification, échec de fermeture et échec de publication.

**3. Cycle d'instance handler (2 occurrences dans `src/kernel/scheduler_handler_instance_lifecycle.py`)**
L'échec de fabrique est transformé en notice de cycle de vie `FAILED`, puis propagé ; l'échec du sink de notice est retourné dans un résultat de publication typé. **Classement : intentionnel**, pas d'absorption silencieuse démontrée.

**4. ComponentProxy — isolation des composants et requêtes cellulaires**
- `initialize()` capture `Exception`, place le composant en état `ERROR` et conserve `last_error`, afin qu'un composant défaillant n'arrête pas le Scheduler ni ses pairs. **Classement : intentionnel**, cohérent avec l'isolation des composants.
- Les handlers de requête de contexte et de message cellulaire convertissent l'échec en réponse corrélée structurée (`ok: false`, code d'erreur et type). **Classement : intentionnel**, l'erreur est retournée à l'émetteur plutôt que perdue.
- **Écart réel à traiter :** `src/runtime/component.py:123` intercepte `BaseException` dans `_tick_loop`, après avoir déjà traité explicitement `asyncio.CancelledError`. Cette capture inclut aussi des signaux de contrôle hors erreurs applicatives ordinaires (notamment `KeyboardInterrupt`, `SystemExit` et `GeneratorExit`) et les transforme en état composant `ERROR`, au lieu de les laisser remonter. La règle du contrat exige la propagation de l'annulation et la bonne fermeture des générateurs ; la capture trop large contredit également la frontière d'erreurs ordinaires attendue. **Classement : non-conformité probable, correction candidate prioritaire : remplacer ce `except BaseException` par `except Exception`**, en gardant le traitement spécifique de `CancelledError` juste avant. Le `except BaseException` de `_dispatch_event` qui incrémente un compteur puis relance immédiatement l'exception n'est pas une absorption et n'est pas signalé comme défaut dans cette revue.

**5. EventBusCellLensLiveBridge et Cell Lens autonome**
- Le consommateur passif de `event_bus_cell_lens_live_bridge_0284.py` capture les erreurs de journalisation/normalisation, incrémente le compteur de pertes et conserve le détail dans `_errors`. Cela empêche un défaut de projection visuelle de perturber le producteur canonique ; l'erreur reste visible. **Classement : intentionnel**, à distinguer d'un abandon silencieux.
- `autonomous_scheduler_cell_lens_0289.py` tente les deux arrêts même si le premier échoue, et mémorise les erreurs de démarrage/arrêt. **Classement : intentionnel**, la propagation de `CancelledError` reste possible puisque seul `Exception` est intercepté.

**6. Runtime de recherche externe**
- L'écriture transactionnelle PostgreSQL intercepte l'exception pour rollback puis relance ; les erreurs de publication cellulaire et les erreurs des observateurs passifs sont enregistrées.
- L'échec de `downstream.publish()` à la ligne 263 est ignoré sans trace, contrairement à EventBus. Il reste **non classé** tant que le rôle contractuel de ce downstream optionnel n'est pas établi. Ne pas en faire un bus parallèle ni lui donner autorité sur le transport canonique.

#### G3.2 — `reportAttributeAccessIssue` (185)

Le JSON compte **185 diagnostics** sur **72 fichiers** : 134 dans les tests, 34 dans `src` et 17 dans `tools`. Les occurrences les plus fréquentes sont des accès sur `object` (87), puis des surfaces dynamiques ou insuffisamment décrites : `ExternallyManagedResearchRuntime` (8), `CanonicalSchedulerProcess` (7), `DataHandle` et `RouteMessage` (8 chacun), et les types VisPy `EmitterGroup` (6) / `BaseCamera` (5). Le classement ci-dessous porte sur les familles vérifiées dans les fichiers les plus concentrés ; les diagnostics restants ne sont pas déclarés individuellement résolus.

**1. Tests : objets opaques, fakes et surfaces concrètes (134)**

- **63 diagnostics sur `object` dans les tests** : plusieurs tests récupèrent une valeur depuis un helper, un faux composant ou un résultat dont le type déclaré est `object`, puis lisent `task`, `attempt`, `payload`, `to_mapping`, `projection`, `action`, `status`, etc. Le code de test connaît manifestement une forme métier plus précise que son annotation. **Classement : contrat de test insuffisamment typé**, sauf si le résultat peut réellement être arbitraire ; dans ce dernier cas, le test doit vérifier le type avant d'accéder aux attributs.
- Les tests de composition externe accèdent à `runtime.passive_observers`, `runtime.scheduler`, `runtime.bootstrap` et à des propriétés du Scheduler après composition. Les types exposés par les Protocols de service sont volontairement plus étroits que les objets concrets. Le test doit annoter la valeur au moyen du contrat concret ou d'une vue de test explicitement établie, sans gonfler le contrat public minimal uniquement pour permettre l'inspection de détails internes.
- Les tests de liaison PostgreSQL utilisent des fakes qui exposent `connection`, `paramstyle`, `initialized` et `close_count`, mais les variables sont annotées comme les classes de production, dont ces détails ne font pas partie de la surface publique. **Classement : fake/test et contrat de test désalignés** ; conserver les assertions de propriété de connexion, mais typer les fakes comme tels.
- Les accès `.topic` sur l'union `DataHandle | RouteMessage` dans les tests de routage ne sont valides que si les deux variantes exposent ce champ. Le diagnostic ne doit pas être contourné par une assertion de type : vérifier le contrat réel des deux variantes et tester séparément les champs communs et spécifiques.
- Les fakes de modules qui assignent `module.build` et les fakes de scheduler qui exposent des attributs supplémentaires doivent être typés comme fakes ou patchés par les API prévues par le framework de test ; une mutation dynamique de `ModuleType` n'est pas reconnue par son stub standard.

**2. Contrats de Protocol incomplets dans le code de production**

- **Scheduler et runtime externally-managed.** `CanonicalSchedulerProcess` dans `github_research_love_openrc_scheduler_service_0287.py` ne déclare que `running`, `run()` et `shutdown()`. La composition utilise pourtant `event_bus`, `hardware_collector`, `operational_interval` et `operational_publisher`, et écrit plusieurs de ces attributs sur l'objet Scheduler. De même, `ExternallyManagedResearchRuntime` ne déclare que `start()`, `stop()` et `run_tick()`, alors que la composition injecte `passive_observers` et que les tests lisent d'autres éléments concrets. **Classement : contrats de composition trop étroits / surface d'extension insuffisamment exprimée.** Ce n'est pas une raison pour créer un second Scheduler ou un nouveau manager ; il faut exprimer la capacité requise dans le contrat de composition existant, ou passer explicitement une dépendance déjà possédée plutôt que muter un objet derrière un Protocol minimal.
- **Port EventBus de l'observateur.** `_EventBusObserverPort` dans `cell_lens_linux_runtime_observer.py` déclare `subscribe()` et `unsubscribe()`, mais l'observateur appelle aussi `publish()`. Le défaut est confirmé dans le Protocol interne : sa surface ne décrit pas l'usage réel. Les deux collecteurs Linux acceptent en outre `event_bus: object` puis appellent `publish()`. **Classement : contrat interne incomplet confirmé**, à aligner sur le port EventBus canonique déjà existant, sans ajouter un nouveau bus.
- **Fournisseur d'état des composants.** `component_state_provider` est déclaré `object | None`, puis `collect_component_state_snapshots()` est invoqué après un contrôle dynamique. **Classement : injection volontairement dynamique mais insuffisamment typée** ; exprimer le petit contrat de lecture attendu ou réutiliser un Protocol existant approprié, en conservant la validation fail-closed.
- **Cycle de vie du composant.** `Component.tick` est déclaré `async def ... -> AsyncGenerator`, alors que `ComponentProxy._tick_loop` traite le résultat de `tick()` comme un itérateur asynchrone direct et appelle `__anext__()` / `asend()`. Pour une méthode async-generator, la signature doit exprimer directement `AsyncGenerator` (sans couche coroutine supplémentaire). **Classement : incohérence de contrat de programmation confirmée** ; le contrat abstrait et le proxy ne décrivent pas la même forme d'appel. À corriger avec tests de composant et de cancellation ciblés, sans toucher à la logique Scheduler.
- **Chemins du SourceCandidate store.** Les politiques acceptent `Path | str`, puis normalisent `path` en `Path` dans `__post_init__`. Pyright continue de voir le type déclaré comme union, d'où les accès `.name`, `.exists()` et `.read_text()` considérés comme accès possibles sur `str`. **Classement : décalage annotation/normalisation**, pas défaut runtime démontré. Faire porter le type interne normalisé par `Path` tout en gardant une entrée publique acceptant `str`, ou utiliser une construction typée équivalente.
- Les autres usages de `object` dans les parseurs, adaptateurs SQL/Qdrant et projections demandent une validation locale : si la donnée vient d'un JSON, SQL ou SDK, vérifier/normaliser à la frontière avant accès ; si le type est connu en amont, ne pas le dégrader en `object`.

**3. Outils et API externes**

- **VisPy — 11 diagnostics** : `BaseCamera` est le type de base, alors que le code lit des propriétés propres à une caméra concrète (`rect`, `distance`, `azimuth`, `elevation`). `EmitterGroup` expose des émetteurs d'événements dynamiques (`resize`, `mouse_press`, `mouse_wheel`, etc.) qui ne sont pas présents dans le stub consulté par Pyright. **Classement : limitation possible des stubs / type trop général**, à vérifier contre la classe concrète instanciée et la version VisPy réellement installée. Ne pas convertir tout le visualiseur en `Any`.
- **ConfigParser.optionxform — 2 diagnostics** : l'affectation d'une fonction à une méthode d'instance est une technique runtime connue pour rendre les options sensibles à la casse, mais le stub ne permet pas cette affectation. **Classement : compatibilité d'API/stub** ; une sous-classe qui redéfinit `optionxform` exprimerait mieux le contrat sans perdre le comportement.
- Les autres outils qui manipulent des objets `object` (rapports d'audit, réponses Qdrant, adaptateurs de fermeture) doivent valider la forme ou déclarer un Protocol local à la frontière précise. Ce ne sont pas des faux positifs présumés.

**Décision**

1. Corriger les deux contrats de production confirmés : le Protocol EventBus de l'observateur et la signature async-generator de `Component.tick`.
2. Revoir la composition Scheduler pour exposer explicitement les capacités qu'elle consomme, sans introduire d'autorité d'orchestration supplémentaire.
3. Corriger les annotations des chemins SourceCandidate et du fournisseur de snapshots.
4. Séparer les types de tests/fakes des types de production et vérifier les unions `DataHandle | RouteMessage`.
5. Confirmer les stubs VisPy et ConfigParser avant toute adaptation.
6. Reprendre individuellement les diagnostics `object` restants avant de les classer comme faux positifs ou défauts.

Aucun code source, test ou configuration n'a été modifié pendant cette classification. `reportAttributeAccessIssue` est **trié par familles, avec plusieurs contrats incomplets confirmés ; revue individuelle encore ouverte**.

**Décision de cette tranche**
- Un écart concret ressort : `BaseException` absorbé dans `ComponentProxy._tick_loop`.
- Les captures `Exception` des frontières Scheduler/handler/ComponentProxy/Cell Lens examinées sont majoritairement motivées, bornées et observables ; elles ne doivent pas être réduites mécaniquement.
- La correction du `BaseException` est différée à la phase de corrections G, après l'achèvement de la classification et l'ajout d'un test garantissant que les exceptions de contrôle ne sont pas transformées en erreur métier.
- La suite de G2 poursuit la revue des autres occurrences `BLE001` dans les services OpenRC, les échanges GitHub, les autorités SQL et les adaptateurs OpenVINO/Qdrant.


### G2 — Revue BLE001 : échanges GitHub, OpenRC, autorités SQL et Qdrant

Cette tranche confronte les occurrences des services GitHub/exchange, de la fermeture OpenRC, des autorités SQL Scheduler et des bindings Qdrant.

**1. Git exchange — surveillance et traitement**
- `GitExchangeArtifactWatcher.run()` capture l'échec d'un scan et appelle `on_error` si ce callback existe. Le paramètre est facultatif (`None` par défaut) : sans callback, l'échec du scan est absorbé sans trace et la boucle attend le cycle suivant. **Classement : raccordement d'observabilité potentiellement manquant**, pas encore une panne du traitement d'artefact. Il faut vérifier la composition réelle et si tous les appels injectent `on_error`. Ne pas imposer une nouvelle autorité de supervision.
- Dans `git_exchange_server_processor.py`, les échecs de publication des états/observations Cell Lens sont enregistrés ; le traitement initial publie l'état `failed` puis relance l'erreur ; l'échec de publication de la réponse Git est converti en observation d'échec ; les collectes de composants sont isolées individuellement et donnent un snapshot `error/unavailable`. **Classement : intentionnel et observable**, conforme au maintien du traitement métier indépendant du consommateur passif.
- Le dispatch de recherche externe transforme l'exception Scheduler/handler en résultat `scheduler-dispatch-failed` avec type et message d'erreur. **Classement : intentionnel**, l'erreur devient un résultat de contrat plutôt qu'un silence.

**2. Fermeture OpenRC**
- `GitHubResearchLoveOpenRcSchedulerService` parcourt tous les callbacks de fermeture dans l'ordre inverse, collecte le type des exceptions et continue les autres fermetures. **Classement : intentionnel**, la fermeture d'une ressource ne doit pas empêcher les suivantes. Le détail est volontairement assaini ; la vérification de l'exposition de cette liste d'erreurs reste à faire au niveau de l'appelant.

**3. Autorités SQL**
- Les autorités de commande, d'exécution handler, de lancement Scheduler et de continuation PostgreSQL capturent les exceptions de transaction pour effectuer un rollback, puis relancent ou convertissent en exception métier assainie. **Classement : intentionnel** : l'exception primaire reste propagée sous un contrat stable et le rollback n'est pas une seconde autorité de décision.
- La recherche de commande concurrente après conflit d'insertion capture son erreur secondaire pour ne pas masquer l'erreur primaire ; si une commande concurrente est retrouvée, le chemin rejoue le contrat d'idempotence. **Classement : intentionnel**, à condition que l'erreur primaire soit conservée lorsqu'aucun concurrent n'existe — ce que fait le chemin examiné.
- Les helpers `_rollback_quietly()` absorbent une erreur secondaire de rollback. Leur justification est la préservation de l'erreur primaire ; cela ne prouve pas que le rollback a réussi. Le statut transactionnel primaire reste donc à considérer comme échoué même si le rollback échoue.

**4. Bindings Qdrant projection / recall**
- Les erreurs d'exécution contrôlée sont converties en problèmes de rapport, puis la fermeture du binding est tentée dans `finally`. Une erreur de fermeture est elle-même ajoutée aux problèmes du rapport. **Classement : intentionnel et observable** ; ces adaptateurs ne prennent pas la place du Scheduler et ne transforment pas l'échec en succès.
- La fermeture du binding est tentée après l'échec de l'exécution, ce qui protège le cycle de vie des ressources.

**Décision de cette tranche**
- Aucun autre défaut d'absorption d'exception n'est confirmé dans les chemins Git exchange processor, OpenRC close, autorités SQL et bindings Qdrant examinés.
- Un point reste à qualifier comme **non câblé possible** : le callback `on_error` facultatif du watcher GitHub. Vérifier ses points de composition avant toute modification.
- Les captures transactionnelles, les erreurs de snapshot isolées et les rapports Qdrant sont conservés comme mécanismes intentionnels, sous réserve de tests ciblés sur propagation de l'erreur primaire, rollback et fermeture.
- La prochaine tranche examine les exceptions des fondations PostgreSQL/Qdrant externes, publications distantes, adaptateurs OpenVINO/E5, mémoire spécialiste et CLI inference.


### G2 — Revue BLE001 : fondations externes, publication distante, E5 et mémoire Qdrant

Cette tranche examine les autres frontières applicatives de `src/context` et `src/inference`.

**1. Construction des fondations PostgreSQL/Qdrant**
- L'assemblage du binding externe ferme la fondation déjà construite puis relance l'erreur primaire si la composition échoue.
- L'import de la fabrique durable optionnelle est converti en erreur de configuration typée.
- La fondation installée ferme les ressources déjà créées si une étape ultérieure échoue, puis relance l'erreur d'origine.
- Les callbacks de fermeture de la fondation sont parcourus en ordre inverse ; leurs exceptions secondaires sont ignorées pour ne pas masquer l'échec qui a déclenché le rollback de construction.
**Classement : intentionnel pour les chemins d'échec de construction**. La fermeture best-effort est cohérente, mais la preuve de fermeture effective reste distincte de l'absence d'exception propagée.

**2. Publication distante du livrable final**
Les trois captures dans `love_final_deliverable_remote_publication_0287.py` entourent les lectures préalables, les mutations GitHub/Project et la relecture de vérification. Elles retournent un résultat explicite `blocked` ou `partial` selon les mutations déjà réalisées, au lieu de déclarer un succès ou de perdre l'état partiel. **Classement : intentionnel et structuré**. Les tests doivent préserver la distinction entre aucune mutation, mutation partielle et échec de readback ; ne pas remplacer par une propagation aveugle.

**3. Adaptateurs OpenVINO/E5 et Qdrant**
- L'adaptateur asynchrone OpenVINO incrémente les compteurs d'échec, met à jour la durée/en-cours, publie un état `failed`, puis relance l'exception de calcul. L'échec de publication de l'état est conservé séparément dans `_observation_errors`. **Classement : intentionnel**, l'erreur de calcul n'est pas convertie en succès.
- La projection Qdrant suit le même principe : compteur et état d'échec, puis propagation ; les erreurs de publication cellulaire restent dans le canal d'observation. **Classement : intentionnel**.
- Les sondes de readiness Qdrant, projection/recall contrôlés et fermeture de bindings convertissent les exceptions en problèmes de rapport, puis tentent explicitement la fermeture. **Classement : intentionnel et observable** ; ces rapports doivent conserver séparément l'échec de l'opération et celui du nettoyage.

**4. Fermeture de mémoire spécialiste portable**
Les erreurs d'exécution de projection/recall sont ajoutées au rapport ; les bindings recall et projection sont fermés indépendamment dans `finally`, et les échecs de fermeture sont eux aussi ajoutés aux problèmes. **Classement : intentionnel et observable**.

**5. Ingestion d'artefacts et handlers de contexte**
- Le parseur d'ingestion dual-artifact convertit les erreurs de décodage/parsing/validation en résultat d'intake invalide. **Classement : frontière de validation plausible** ; vérifier que le résultat expose assez d'information sans divulguer de secrets.
- Le handler de contexte interroge chaque composant indépendamment et transforme les erreurs de contexte en réponse locale `ok: false`, sans faire échouer la collecte des autres composants. **Classement : intentionnel**, conforme à l'isolation des composants.
- Le handler d'inférence met à jour ses compteurs d'échec et relance l'erreur d'inférence ; l'échec de publication d'état est séparé et enregistré. **Classement : intentionnel**.

**6. CLI E5**
Les CLI embed, build/search/inspect/rank/rebuild capturent les exceptions applicatives au niveau de la frontière de commande, écrivent un message sur stderr et retournent un code non nul. **Classement : intentionnel comme frontière de processus** : elles ne doivent pas laisser une trace Python non contrôlée comme seul contrat utilisateur. La capture n'englobe pas `BaseException`, donc n'absorbe pas l'annulation ou les signaux de contrôle de même nature.

**Décision de cette tranche**
- Aucune nouvelle absorption silencieuse ou capture de contrôle `BaseException` n'est confirmée dans ces adaptateurs.
- Les exceptions sont généralement propagées, converties en résultats d'échec structurés, ou ajoutées à un rapport avec une fermeture explicite.
- La question `GitExchangeArtifactWatcher.on_error` facultative reste le seul point de raccordement potentiellement manquant identifié parmi les lots déjà examinés.
- Le défaut `ComponentProxy._tick_loop` capturant `BaseException` reste le seul écart concret de cette revue BLE001 à corriger prioritairement après ajout du test de non-régression.


### G2 — Revue BLE001 : observabilité Linux, transport memfd et outils opératoires

Cette tranche couvre les derniers chemins `src/observability`, `src/runtime` et les outils d'exploitation/smoke.

**1. Collecteurs et télémétrie Linux**
- `CellLensLinuxRuntimeObserver` propage explicitement `CancelledError`, enregistre les erreurs du consommateur et isole les collectes processus et matériel. Une collecte indisponible produit un snapshot vide pour cette source ; les autres sources peuvent continuer. **Classement : intentionnel et observable**.
- `LinuxHardwareCollector` et `KernelTelemetry` propagent explicitement l'annulation, enregistrent les erreurs de publication, puis poursuivent le cycle périodique. **Classement : intentionnel**, pas de perte silencieuse démontrée.
- Ces erreurs restent des erreurs de collecte/publication ; elles ne donnent aucune autorité de commande au collecteur ni à Cell Lens.

**2. Transport memfd**
- Lors d'un échec de duplication, les duplications déjà créées sont fermées, puis l'erreur primaire est relancée. **Classement : intentionnel**, rollback local de ressources.
- Les fermetures de blocs reçus/dupliqués tentent chaque descripteur, accumulent les erreurs et ne marquent pas le consommateur libéré/fermé tant que toutes les fermetures n'ont pas réussi. L'erreur finale conserve la première cause. **Classement : intentionnel et explicite**, cohérent avec la propriété des FD et la prévention d'une libération prématurée de génération.
- `controlproxy_pump` convertit une erreur d'action en entrée de rapport `status=error` plutôt que d'interrompre le traitement des autres actions. **Classement : intentionnel**, sous réserve que le rapport soit consulté par l'appelant.

**3. Outils de mutation, d'orchestration et d'audit**
- Les outils de mutation GitHub et de projection de capacités produisent un rapport d'exécution partielle, indiquent les opérations déjà effectuées et retournent un code d'échec. **Classement : intentionnel**, ils ne déclarent pas un succès après une mutation partielle.
- Les orchestrateurs de roadmap enregistrent l'étape en erreur, conservent le rapport d'exécution et arrêtent le lot. **Classement : intentionnel**, échec visible et localisé.
- L'audit de provenance ajoute un champ `read_error` au rapport lorsqu'une source ne peut être lue. Le smoke de construction de commande ajoute l'erreur de validation à ses problèmes. **Classement : intentionnel**.
- Le runner OpenRC traite Cell Lens comme un consommateur passif optionnel : l'échec de démarrage est journalisé et ne bloque pas le Scheduler canonique. **Classement : intentionnel**.
- Le smoke de routeproxy enregistre l'erreur de lecture du résultat et le statut non nul du sous-processus. **Classement : intentionnel**.
- Le fetch d'artefact GitHub capture l'échec d'import d'un chargeur optionnel pour permettre l'exécution sur un checkout partiel. **Classement : fallback de compatibilité explicite**, à maintenir limité à l'import facultatif.

**4. Outils Qdrant et rehydratation**
- Les runners de binding Qdrant convertissent les erreurs d'exécution en rapport structuré et tentent la fermeture du store ; un échec de fermeture est représenté par `sql_store_closed=False`. **Classement : intentionnel et observable**.
- Le smoke closed-loop convertit l'échec du cycle en rapport invalide, mais ignore l'exception secondaire de `session.close()` dans `finally`. C'est un nettoyage best-effort qui ne doit pas masquer l'erreur primaire ; cependant, l'échec de fermeture n'est pas ajouté au rapport déjà construit. **Classement : dette d'observabilité secondaire**, à décider si le contrat du smoke doit exposer le statut de fermeture.
- Le helper de réhydratation SQL tente d'importer et d'utiliser le helper Qdrant existant ; si l'import ou l'appel échoue, il retombe sur son parcours local du payload. **Classement : fallback de compatibilité plausible mais non observable** : l'appelant ne distingue pas « aucun résultat du helper » de « helper indisponible/en erreur ». Vérifier que le fallback local couvre les formes de payload attendues avant de décider s'il faut signaler cette dégradation.

**Décision de cette tranche**
- Les erreurs des collecteurs, télémétries et chemins memfd examinés sont soit propagées, soit enregistrées, soit converties en rapports structurés.
- Deux points restent à qualifier comme dette secondaire/non-câblage : visibilité de l'échec de fermeture dans le smoke closed-loop et visibilité de l'indisponibilité du helper de réhydratation.
- Aucun nouveau défaut de propagation d'annulation n'est observé dans les collecteurs et télémétries inspectés : ils traitent explicitement `CancelledError` avant `Exception`.
- Les 4 occurrences `BLE001` du visualiseur VisPy restent à examiner ensemble avec les règles de géométrie et les tests d'interaction ; elles relèvent de replis graphiques, pas de l'autorité Scheduler/EventBus.


### G2 — Clôture de la première revue des 99 BLE001

La revue des occurrences du rapport détaillé est maintenant répartie sur les périmètres suivants :
- `src/` : **78 occurrences** ;
- `tools/` : **21 occurrences** ;
- `tests/` : **0 occurrence**.

**VisPy — 4 occurrences dans `tools/visualize_cell_population_vispy.py`**
- L'échec de projection monde→canvas renvoie `None`, ce qui désactive uniquement le test de hit correspondant.
- L'échec de lecture des dimensions HiDPI conserve le candidat de coordonnées d'origine.
- L'échec de transformation de scène au clic laisse les coordonnées HUD à `None` ; le picking 3D des sphères reste indépendant.
- L'échec de transformation au survol désactive le calcul de tooltip pour ce mouvement.
**Classement : replis graphiques localisés**, pas d'impact sur le Scheduler/EventBus. Les deux derniers chemins peuvent dégrader une interaction visible ; ils restent à couvrir par les tests de géométrie/UI, mais ne justifient pas de laisser une exception de backend graphique interrompre l'application.

**Composer de runtime externe**
Les deux exceptions de fermeture Qdrant/PostgreSQL pendant l'échec de composition sont des erreurs secondaires de nettoyage ; le code continue à fermer l'autre ressource puis relance l'erreur primaire. **Classement : intentionnel**, même famille que les autres rollbacks de construction.

**Bilan de classification BLE001**
- La majorité des captures examinées sont des frontières explicites : isolation d'un composant, conversion en issue Scheduler typée, résultat d'opération partielle, rapport de smoke, fallback graphique, ou nettoyage qui préserve l'erreur primaire.
- Les erreurs des consommateurs passifs (Cell Lens, télémétrie, snapshots) sont enregistrées dans des collections d'erreurs plutôt que propagées au producteur ; c'est conforme à leur rôle passif.
- Les erreurs transactionnelles sont suivies d'un rollback et propagées/converties en erreur métier ; les erreurs secondaires de rollback ne doivent pas masquer la cause initiale.
- Deux raccordements restent à qualifier comme non câblés ou insuffisamment observables : `GitExchangeArtifactWatcher.on_error` facultatif et le fallback silencieux du helper Qdrant de réhydratation.
- Un écart de code est confirmé comme correction prioritaire : `src/runtime/component.py:123` capture `BaseException` et absorbe des signaux de contrôle hors erreurs applicatives après traitement spécifique de `CancelledError`.
- Deux dettes d'observabilité secondaires sont consignées : l'échec de fermeture de session du smoke closed-loop et les replis graphiques qui ne laissent pas de diagnostic visible. Elles ne sont pas assimilées à des bugs métier sans test montrant une dégradation fonctionnelle.

**Statut :** première classification contextuelle des 99 `BLE001` achevée. Les 99 occurrences ne sont pas 99 bugs ; elles se répartissent entre mécanismes justifiés, replis/fallbacks à vérifier, non-câblages potentiels et un écart de propagation `BaseException` à corriger. Aucune source n'a été modifiée pendant cette phase. Étape suivante : vérifier les appels de composition du watcher et du helper de réhydratation, puis passer aux familles Ruff suivantes (`TRY004`, valeurs par défaut, ressources et sous-processus) et à la matrice détaillée Pyright.


### G2 — Vérification des deux raccordements restants après BLE001

La composition réelle du watcher GitHub et le contrat du helper Qdrant de réhydratation ont été vérifiés sur `docs/unification-027x`, HEAD `93f4caa6f847b8b144fb9e8629f78eaa990bb423`.

**1. GitExchangeArtifactWatcher — callback d'erreur effectivement raccordé**

- Le constructeur garde `on_error` facultatif, et `run()` n'enregistre pas lui-même l'erreur si le callback est absent.
- Le point de composition de production `tools/run_autonomous_scheduler_openrc_0289.py` injecte explicitement `on_error`, qui journalise l'exception avec le dépôt et la branche via le logger `missipy.git_exchange`.
- Le même point de composition injecte `on_scan` pour journaliser les scans ayant détecté ou distribué des artefacts.
- **Classement révisé : callback câblé en production.** Le risque d'absence d'observabilité ne concerne que les compositions alternatives qui omettraient volontairement ce callback ; aucun défaut de câblage du runner OpenRC n'est confirmé. Pas de modification nécessaire et pas de nouveau superviseur à introduire.

**2. Réhydratation Qdrant → SQL — fallback local utilisé systématiquement pour le payload JSON**

- `tools/run_qdrant_recall_sql_rehydrate_smoke.py` charge un `Mapping[str, Any]` JSON puis passe ce mapping à `unique_sql_context_refs_from_recall()`.
- Le helper existant dans `src/inference/qdrant_projection_adapter.py` est typé pour recevoir un `QdrantRecallResult` et parcourt `recall.hits`. Un mapping JSON ne porte pas cet attribut : l'appel lève donc normalement une exception d'attribut, capturée par `_extract_with_existing_qdrant_helper()`.
- L'extraction réelle retombe alors sur `_walk_sql_refs()`, qui parcourt récursivement les mappings/listes et extrait les champs `sql_ref` et `context_ref` commençant par `sql:`, avant déduplication en ordre d'apparition.
- Le fallback n'est donc pas seulement une compatibilité rare en cas d'indisponibilité : **c'est le chemin effectif attendu pour l'entrée JSON actuelle**. Le helper objet Qdrant et l'extracteur JSON n'ont pas le même contrat d'entrée.
- **Classement : écart de contrat/documentation et dette d'observabilité, pas panne démontrée de réhydratation.** La documentation du plan annonce « helper existant quand compatible », mais le code n'effectue aucune conversion du mapping vers `QdrantRecallResult`. Il faut conserver le fallback local tant que l'entrée reste un artefact JSON ; ne pas masquer cette distinction par un nouvel adaptateur ou orchestrateur. Une correction ultérieure pourra clarifier le contrat et rendre la dégradation explicite, après vérification des formes JSON réellement produites et des tests associés.

**Décision de clôture complémentaire BLE001**
- Le point `GitExchangeArtifactWatcher.on_error` est classé « raccordé dans le runner de production ».
- Le point Qdrant est reclassé « fallback local nominal pour payload JSON ; helper objet incompatible avec cette entrée ». L'absence de diagnostic du fallback reste une dette secondaire.
- Aucun changement de source n'est réalisé pendant la classification.

**Suite de l'audit G2 :** commencer la famille Ruff `TRY004` (140 occurrences dans le relevé initial), classer les validations de type/contrats par fichier et distinguer les contrôles réellement nécessaires des erreurs de type qui devraient être exprimées par les annotations ou les contrats. Le rapport Ruff détaillé ne portant pas de SHA de checkout, toute correspondance ligne/fichier reste à confirmer contre le HEAD du dépôt avant correction.


### G2 — TRY004 : première classification des 140 occurrences

Le relevé Ruff fourni contient **140 diagnostics TRY004**, répartis sur **87 fichiers** : **85 dans src/** et **55 dans tools/**, aucun dans les tests. Le SHA du checkout ayant produit le relevé n'est pas présent dans le fichier ; les chemins ont été confrontés à la branche actuelle, mais les numéros de ligne historiques ne prouvent pas l'identité du code.

**Familles observées**

1. **Désérialisation et validation de payloads JSON (famille dominante).** Les fichiers de snapshots/cellules, journaux, contrats SourceCandidate, rapports de publication GitHub, artefacts d'échange et runners Qdrant vérifient que le résultat JSON est un objet, une liste, un mapping ou une séquence. Quand le type reçu n'est pas celui requis, TypeError correspond à la règle Ruff ; le contenu mal formé, le schéma inattendu, une valeur hors domaine ou une incohérence entre champs restent des ValueError.
2. **Contrats d'événements et de handlers typés.** Les handlers SourceCandidate, les extracteurs de résultats et les frontières de composants vérifient explicitement le type du payload. Un payload qui n'est pas l'objet de commande/résultat attendu relève de TypeError, sauf si un contrat métier documenté impose une enveloppe d'erreur différente.
3. **Validateurs de champs mixtes.** Plusieurs helpers combinent « mauvais type » et « valeur vide/invalide » dans un même prédicat, par exemple not isinstance(value, str) or not value.strip(). La correction conforme doit séparer les deux cas : TypeError pour le type, ValueError pour la chaîne vide ou la valeur interdite. Même principe pour les entiers : bool/non-entier d'un côté, valeur négative ou hors plage de l'autre.
4. **Conversions et frontières CLI.** Les erreurs de parsing/conversion doivent conserver la distinction entre type d'entrée incompatible et représentation de valeur invalide. Les frontières de processus qui choisissent explicitement RuntimeError, SystemExit ou un rapport d'erreur ne doivent pas être uniformisées mécaniquement : le contrat utilisateur et le code de retour priment sur une substitution isolée.

**Exemples vérifiés sur la branche actuelle**

- cell_snapshot.py, cell_observation_event.py, cell_snapshot_journal_reader.py et cell_recorded_observation_ingest.py : une ligne JSON décodée qui n'est pas un objet est rejetée avec ValueError ; les helpers de validation de chaînes/nombres mélangent parfois type et domaine.
- cell_transport_event.py : plusieurs validations mélangent type entier, exclusion de bool et borne non négative dans une même condition ; elles nécessitent une séparation des causes, pas un remplacement global de l'exception.
- source_candidate_store.py, les handlers SourceCandidate et les contrats de projection externes : les payloads qui ne sont pas des mappings/listes ou les résultats qui n'ont pas la classe contractuelle attendue sont des cas de type distincts des erreurs de schéma.
- sql_context_store.py et les contrats de persistance : les objets JSON et chaînes attendus sont contrôlés explicitement ; les erreurs de type peuvent être séparées des valeurs vides, formats invalides ou constantes métier incompatibles.
- Les outils de publication/fetch GitHub, de synchronisation ProjectV2 et les smokes Qdrant reprennent majoritairement le même motif sur les documents JSON importés. Les messages actuels décrivent souvent un « JSON object/array » attendu, donc le type reçu peut être signalé comme TypeError sans modifier la règle de validation du schéma.

**Classement provisoire**

- **Non-conformité probable à TRY004 :** les gardes explicites isinstance(...) qui lèvent ValueError uniquement parce que l'objet n'est pas du type attendu.
- **Correction à scinder :** les prédicats qui associent un type invalide et une valeur hors domaine ; il faut préserver les deux diagnostics et leurs messages.
- **À conserver en ValueError :** schéma/identité/rôle non pris en charge, valeur vide ou hors plage, incohérence métier, format textuel invalide et contenu sémantiquement incorrect.
- **À ne pas corriger mécaniquement :** erreurs d'interface de processus ou résultats structurés qui constituent volontairement le contrat d'un outil externe.

Cette première passe est une classification par familles et fichiers, pas encore l'autorisation de remplacer les 140 occurrences. Il faut encore confirmer chaque occurrence contre le contenu courant, identifier les tests qui vérifient les classes d'exception et décider les exceptions de contrat justifiées. **Aucune source ni aucun test n'a été modifié.**

**Suite immédiate :** terminer le contrôle occurrence par occurrence des gardes de type et de leurs tests, puis examiner les familles Ruff relatives aux valeurs par défaut mutables/appels à l'évaluation (RUF009, B008, RUF012) avant de passer aux ressources et sous-processus.


### G2 — Valeurs par défaut : RUF009, B008 et RUF012

Le relevé initial contient **13 RUF009**, **2 B008** et **1 RUF012**. Les occurrences ont été confrontées aux définitions actuelles sur la branche.

**RUF009 — appels dans les valeurs par défaut de dataclasses (13 occurrences)**
- Les occurrences se trouvent dans les contrats CLI E5/context, dans SourceCandidate GitHub export et dans les contrats E5 CLI.
- Les champs concernés utilisent des instances de politiques construites directement dans la déclaration de dataclass, par exemple E5RuntimeBridgePolicy(), E5ContextEngineIntakePolicy(), JsonReportWritePolicy(path=None) et E5ContextConsumptionPolicy().
- Les classes de commandes/politiques examinées sont déclarées frozen ; cela réduit le risque de mutation partagée, mais ne supprime pas l'évaluation unique à la définition de classe ni la non-conformité à la règle Ruff.
- **Classement : non-conformité de construction des dataclasses, correction mécanique ciblée par field(default_factory=...).** Vérifier les imports et conserver exactement les mêmes valeurs par défaut. Ne pas remplacer par des singletons de module.

**B008 — appels dans les valeurs par défaut de fonction (2 diagnostics, une signature)**
- Dans tests/context/test_love_qdrant_hybrid_query_adapter_0287_r7_r15_r3_r9.py, _executor(points=(_Point("1", 0.9, _payload()),)) évalue _Point et _payload une seule fois à l'import du module.
- _Point est une dataclass mutable et son champ payload contient un dictionnaire mutable. Le tuple par défaut est immuable en surface mais contient donc un objet et un dictionnaire partagés entre les appels qui omettent points.
- **Classement : risque réel d'état partagé entre tests.** Correction candidate : défaut None puis construction du point et du payload dans le corps de la fonction, sans altérer les appels qui fournissent explicitement points.

**RUF012 — attribut de classe mutable (1 occurrence)**
- FakeAdapter.requests dans tests/rules/test_resolve_github_research_project_target_0287_rule.py est une liste de classe utilisée intentionnellement comme journal commun des appels de toutes les instances de l'adaptateur factice. Chaque test la vide explicitement avant usage.
- **Classement : partage intentionnel, mais annotation d'intention absente.** ClassVar[list[...]] est la correction de typage/style à évaluer ; ne pas convertir en attribut d'instance, ce qui changerait le contrat du fake utilisé pour vérifier les appels.

**Décision**
- RUF009 : 13 corrections par fabrique de valeur, risque faible mais non-conformité claire.
- B008 : une correction candidate avec risque concret de partage d'état mutable dans un test.
- RUF012 : partage volontaire à exprimer par ClassVar, pas à supprimer.
- Aucune source ni aucun test n'a été modifié pendant cette classification ; les corrections seront regroupées avec les autres familles de valeurs par défaut, après établissement des tests de non-régression.

**Suite :** poursuivre l'audit des ressources et sous-processus (notamment SIM115, PLW1510, UP022), puis la matrice Pyright et les structures Python transversales avant d'établir le plan de correction.


### G2 — Ressources et sous-processus : SIM115, PLW1510 et UP022

Le relevé initial contient **6 SIM115**, **11 PLW1510** et **72 UP022**. La correspondance exacte des lignes reste soumise à la réserve de SHA manquant du rapport Ruff.

**SIM115 — gestion des fichiers (6 occurrences)**
- Trois occurrences dans des tests utilisent directement open(...).read() pour inspecter le source ; ces lectures doivent être placées dans un with afin de borner explicitement la durée de vie du fichier.
- Deux occurrences dans src/context/source_candidate_operator_bundle.py et source_candidate_operator_report_file.py concernent tempfile.NamedTemporaryFile. Le handle est déjà passé dans un bloc with avant os.replace(), puis le fichier temporaire résiduel est supprimé dans finally. **Classement : faux positif probable / ressource déjà gérée**, à confirmer avec la version Ruff et les lignes du checkout source du rapport ; ne pas réécrire ce mécanisme atomique uniquement pour faire disparaître le diagnostic.
- L'occurrence dans tools/publish_readable_copilot_advisory_v2_0287.py utilise NamedTemporaryFile, écrit le document puis appelle close() explicitement avant de transmettre son chemin à un autre outil. **Classement : correction candidate** pour exprimer la portée d'ouverture avec un gestionnaire de contexte, en conservant la fermeture avant l'appel externe et le nettoyage du fichier temporaire.

**PLW1510 — subprocess.run sans check explicite (11 occurrences)**
- Les occurrences se répartissent entre 6 outils et 5 tests.
- Dans les runners/outils observés, le résultat est inspecté (returncode, stdout/stderr) et transformé en rapport ou code de retour ; le contrat attendu est donc une collecte de résultat, pas une levée automatique de CalledProcessError.
- Les tests vérifient également explicitement le returncode des processus lancés. **Classement : rendre le choix explicite avec check=False** sur ces appels, après confirmation de chaque site ; ne pas imposer check=True qui interromprait le traitement structuré du code de retour.

**UP022 — capture des sorties subprocess (72 occurrences)**- 51 occurrences dans les tests et 21 dans les outils.
- Les 21 sites d'outils ont été confrontés à la branche actuelle : ils utilisent stdout=PIPE et stderr=PIPE séparément. Pour ces sites, capture_output=True conserve les deux flux distincts et constitue une simplification mécanique sûre, sous réserve de préserver les autres paramètres.
- Les sites tests relèvent du même motif dans le relevé ; leur migration peut être mécanique après vérification que les assertions continuent à lire stdout et stderr séparément.
- Attention : stderr=STDOUT n'est pas équivalent à capture_output=True, car le premier fusionne les flux. Les occurrences du rapport et le code actuel montrent quelques déplacements de lignes ; aucune réécriture ne doit être appliquée à un site qui fusionne volontairement stderr dans stdout. La vérification doit porter sur les arguments actuels, pas uniquement sur le numéro de ligne historique.
**Décision**
- SIM115 : 3 lectures directes de tests et 1 fichier temporaire explicitement fermé sont des corrections candidates ; 2 usages NamedTemporaryFile déjà encadrés sont à traiter comme faux positifs probables tant que le rapport exact n'est pas reproduit.
- PLW1510 : expliciter check=False lorsque l'appelant traite lui-même le code de retour ; conserver le comportement des frontières de processus.
- UP022 : utiliser capture_output=True uniquement lorsque les deux flux étaient capturés séparément ; préserver les cas de fusion stderr/stdout.
- Aucune source ni aucun test n'a été modifié. La validation locale Ruff et les tests restent à exécuter par le mainteneur sur son checkout.
**Suite :** poursuivre les familles de ressources/processus restantes et les diagnostics Pyright ; puis couvrir les structures Python transversales (yield/générateurs, exceptions, annulation, hooks, propriétés/descripteurs, typage, durée de vie et fermeture) avant d'ordonner les corrections.


### G2 — EXE001 / EXE002 : cohérence shebang et modes Git
Le relevé Ruff initial compte **122 EXE001** et **1 EXE002**. La correspondance des chemins a été vérifiée sur HEAD `9326c0fafbf6e083dfb9d5f708108889f9a77c6e` ; les 122 chemins EXE001 existent encore dans l'arbre Git courant.

**EXE001 — 122 scripts avec shebang, sans bit exécutable**
- Les 122 fichiers sont tous sous `tools/` et leur mode Git actuel est `100644` (aucun n'est suivi en `100755`). Le contrôle de l'arbre Git a porté sur les 122 chemins exacts du relevé.- Ils portent un shebang Python et correspondent à des scripts CLI/outillage, mais cela ne suffit pas à prouver que chaque script est destiné à être invoqué directement par le shell. La convention d'appel doit être vérifiée pour chaque groupe : `python tools/script.py` est une invocation valide même si le fichier n'a pas le bit exécutable.
- Exemple de frontière de production vérifiée : `contrib/openrc/init.d/autodoc` lance `tools/run_autonomous_scheduler_openrc_0289.py` en passant le chemin du script après `--` à l'interpréteur `${AUTODOC_PYTHON}` via `start-stop-daemon --exec`. Ce chemin ne dépend donc pas du bit exécutable du script Python.
- La documentation stable nomme certains outils sans établir systématiquement une convention d'appel directe (`./tools/...`) ou via l'interpréteur. Le contrat historique `code_rule.md` impose une CLI fine et typée, mais ne fixe pas de politique de permissions Unix pour les scripts.
- **Classement : incohérence Ruff confirmée, défaut d'exécution non démontré.** Aucun chmod global n'est justifié à ce stade. Il faut d'abord identifier les scripts qui sont des points d'entrée opérateur/documentés ou appelés directement depuis un shell, puis décider pour les autres si le shebang doit être conservé ou supprimé. La règle de dépôt devra être explicite et uniforme.

**EXE002 — un fichier exécutable sans shebang**
- `tools/github_projectv2_repository_owner_adapter_0287.py` est suivi en mode Git `100755`, mais son contenu est un module d'adaptation importé : il déclare `RepositoryOwnerGitHubCliFinalDeliverablePublicationAdapter` et `normalize_repository_owner_payload`, ne contient ni shebang ni bloc `if __name__ == "__main__"`.
- Aucun usage comme commande autonome n'est documenté ou démontré ; son rôle visible est celui d'un module Python importable.
- **Classement : incohérence de mode très probablement réelle.** Correction candidate : ramener le mode Git à `100644`, après vérification des éventuels usages directs hors dépôt. Il ne faut pas ajouter un shebang artificiel à un module qui n'est pas une CLI.

**Décision**
- EXE001 : conserver comme dette de cohérence de packaging à classifier par convention d'appel ; ne pas transformer automatiquement les 122 modes.
- EXE002 : candidat clair à la suppression du bit exécutable ; pas de modification pendant la phase de classification.
- Le décompte d'outils `100755` existants ne doit pas servir de règle implicite : il faut documenter quels scripts sont des points d'entrée directs et lesquels sont invoqués par Python.
- Aucun code, mode de fichier ou test n'a été modifié.

**Suite :** poursuivre l'inventaire des règles Ruff à risque de comportement (notamment B009, UP035/UP037, F401/F841, subprocess et exceptions résiduelles), puis compléter l'audit Pyright et la matrice des constructions Python. Les diagnostics ne seront corrigés qu'après classement et vérification des contrats/tests.

### G2 — B009 : accès aux attributs à nom constant (80 occurrences)

Le rapport Ruff transmis par le mainteneur contient **80 diagnostics B009**. Il ne contient pas le SHA du checkout qui a produit le relevé ; les numéros de ligne sont donc des repères du rapport, pas une preuve que les lignes correspondent exactement au HEAD actuel. Les chemins et les motifs ont été confrontés à `docs/unification-027x`. Aucun code source ni test n'a été modifié pendant cette classification.

**Familles observées**

1. **Accès directs à des champs de contrats connus — non-conformité probable.**
   - Dans `src/context/love_study_contracts_0287.py`, les helpers communs de normalisation et de projection utilisent `getattr(value, "...")` pour des champs partagés par les deux contrats d'analyse. Le nom des champs est fixe et la structure est définie localement. Le contrat est mieux exprimé par un type commun/protocole ou une union appropriée et des accès directs ; conserver `object` puis multiplier les `getattr` contourne le typage statique.
   - Dans `src/inference/e5_context_bundle.py`, `_item_from_hit()` lit les champs fixes `source`, `rank`, `id`, `score`, `source_path`, `line_range`, `chunk_index` et `excerpt`. Ces champs correspondent au résultat de recherche E5/Qdrant attendu ; les accès directs sont préférables une fois le type de hit/source correctement déclaré.
   - Dans `src/inference/qdrant_client_named_collection_admin_0287.py`, les accès aux champs fixes de configuration (`url`, `timeout_seconds`, `prefer_grpc`, `check_compatibility`, `grpc_port`) relèvent du contrat de configuration connu. Ils ne nécessitent pas de réflexion dynamique.
   - Dans `tools/run_github_actions_artifact_scan_once_live_0272.py`, la construction du snapshot et la commande du fetch lisent des champs fixes de `project`, `fetch`, `dataset` et `plan`. Les paramètres actuellement typés `object` signalent une perte de précision du contrat ; il faut typer les plans/configurations et utiliser les accès directs, plutôt que conserver `getattr` comme substitut au typage.
   - Dans `tools/run_github_project_v2_query_only_snapshot_0272.py`, les champs de pagination et de connexion du plan (`max_pages`, `graphql_url`, `owner`, `project_number`, `page_size`, `max_items`) sont eux aussi des champs contractuels fixes. Le type du plan doit être explicite avant de remplacer les accès.

2. **Résolution réellement dynamique — à conserver.**
   - `src/inference/qdrant_client_named_collection_admin_0287.py` utilise `getattr(..., name, None)` pour sélectionner un membre d'énumération Qdrant à partir d'une valeur `distance` ou `index_kind`. Le nom est calculé à l'exécution ; cette réflexion est fonctionnelle et ne relève pas du motif B009 à nom constant.
   - `tools/run_all_surfaces_passive_supervisor_smoke_0234.py` sélectionne un helper à partir de `helper_name`. Le nom est une donnée de sélection ; l'accès dynamique et le fallback `callable` font partie de la compatibilité du smoke.
   - La résolution de symboles de bibliothèque native/SDK via `getattr` sur un module chargé dynamiquement doit être examinée à la frontière concernée : si le symbole est choisi par nom ou si l'interface externe ne fournit pas de contrat statique exploitable, ne pas remplacer mécaniquement la résolution.

3. **Points Qdrant et interfaces externes — accès fixe, mais contrat à préciser.**
   - Dans `tools/run_qdrant_projection_live_smoke.py`, `qdrant_rest_point_from_projection(point: object)` lit les champs fixes `point_id`, `vector`, `payload` et `sql_context_ref`. Le point provient de la fabrique de projection existante ; il faut annoter le type de retour réel de cette fabrique et typer le paramètre, puis accéder directement aux champs. Le typage `object` ne justifie pas une réflexion permanente.
   - Les occurrences de chargement du client Qdrant depuis le module importé (`QdrantClient`) sont des noms constants. À la première lecture, elles ne montrent pas un besoin de sélection dynamique ; préférer un accès direct si le contrat du SDK et les stubs installés le permettent. Vérifier toutefois la compatibilité de la version de `qdrant-client` retenue et ne pas confondre cette question avec la sélection dynamique des membres d'énumération.

**Réserve de correspondance et classement**

- Le relevé comporte 80 occurrences, regroupées dans les familles ci-dessus ; certaines lignes du rapport ne coïncident pas avec les lignes actuelles, ce qui confirme la réserve liée à l'absence de SHA.
- **Non-conformité de typage/style probable :** champs constants de contrats locaux lus via `getattr`, surtout lorsque le paramètre est artificiellement typé `object` ou `Any`.
- **Réflexion justifiée :** nom d'attribut calculé à l'exécution, sélection d'un helper par nom, ou résolution de symbole à une frontière dynamique réellement nécessaire.
- **Correction différée :** remplacer les accès constants par des accès directs seulement après avoir précisé les Protocol/dataclasses/types des objets concernés et vérifié les stubs des dépendances externes. Aucun remplacement en masse.
- Les diagnostics B009 situés dans les familles de fichiers externes et SDK doivent être revus contre les lignes actuelles lors de la phase de correction ; le rapport seul ne suffit pas à autoriser une modification.

**Décision :** B009 est classé au niveau des familles et des principaux sites ; aucune correction source n'est autorisée à ce stade. La prochaine étape de G2 poursuit les règles Ruff restantes, puis la matrice Pyright et les constructions Python transversales. Le rapport Ruff détaillé est désormais disponible dans la conversation, mais son SHA de checkout reste absent.

### G2 — UP035 / UP037 : imports de types et annotations entre guillemets

Le relevé Ruff transmis compte **266 diagnostics UP035** répartis sur 266 fichiers et **73 diagnostics UP037** répartis sur 35 fichiers. Comme pour les autres familles, le relevé ne contient pas le SHA du checkout qui l'a produit : les lignes restent indicatives. Les fichiers représentatifs et plusieurs familles de contrats ont été confrontés à la branche `docs/unification-027x`. Aucun code source ni test n'a été modifié.

**UP035 — imports de types depuis `typing` à déplacer vers `collections.abc`**

- 265 diagnostics demandent de déplacer des interfaces abstraites (`Mapping`, `Sequence`, `Iterable`, `Iterator`, `Callable`, `MutableMapping`, `AsyncGenerator`) de `typing` vers `collections.abc`.
- Les usages observés sont des annotations de contrats, de callbacks, de flux et de collections. Ils relèvent des interfaces standard de `collections.abc`, pas des alias spécifiques de `typing`.
- Le code actuel utilise déjà des annotations modernes (unions avec `|`, génériques intégrés) ; le dépôt n'a pas de configuration déclarant une compatibilité Python antérieure à 3.10. Le déplacement est donc cohérent avec le niveau de langage réellement utilisé, sous réserve de confirmer la version minimale officiellement supportée avant correction globale.
- Un diagnostic restant vise `typing.DefaultDict` dans `src/kernel/event_bus.py`. Il ne s'agit pas d'une simple interface à déplacer : Ruff recommande le type concret `collections.defaultdict`. Vérifier le rôle exact de l'annotation et ses usages avant de remplacer l'import.
- **Classement : dette de modernisation typée, correction mécanique probable** pour les interfaces abstraites, avec vérification de la version Python minimale ; cas `DefaultDict` à traiter séparément.

**UP037 — guillemets superflus dans les annotations**

- 73 diagnostics touchent 35 fichiers, principalement des contrats de cellules, de transport, de routes, de mémoire partagée, de Qdrant et de composition runtime.
- Une partie des modules possède `from __future__ import annotations` : dans ces modules, les annotations sont déjà différées et les guillemets explicites ajoutent une couche de chaîne inutile.
- Plusieurs modules concernés n'importent pas `annotations` depuis `__future__`. Pour ceux-ci, la suppression des guillemets n'est sûre que lorsque le symbole annoté est déjà défini ou importé au point d'évaluation. Les annotations réellement anticipées doivent conserver une référence différée (ou adopter explicitement `from __future__ import annotations` si cela respecte le contrat runtime du module).
- La modification peut changer la représentation de `__annotations__` et le moment où les types sont évalués dans les modules sans annotations différées. Les consommateurs éventuels de réflexion, `typing.get_type_hints`, sérialisation ou génération de schémas doivent donc être vérifiés ; ne pas assimiler automatiquement cette règle à une simple correction de mise en forme.
- **Classement : correction locale généralement sûre**, mais conditionnée à l'ordre de définition/import et à l'absence de dépendance à la représentation runtime des annotations. Pas de suppression en masse des guillemets.

**Décision**
- UP035 : préparer le déplacement des imports abstraits vers `collections.abc`, après fixation de la version Python minimale ; isoler `DefaultDict` pour examen.
- UP037 : retirer les guillemets seulement après vérification du symbole et du comportement d'introspection dans chaque module ; conserver les références anticipées qui en ont besoin.
- Les 339 diagnostics sont classés au niveau de la règle et des motifs. La correspondance ligne par ligne reste limitée par l'absence de SHA dans le rapport.
- Aucun code source ni test n'a été modifié ; aucune correction automatique n'a été appliquée.

### G2 — F401 / F841 : imports inutilisés et variables locales non utilisées

Le rapport Ruff compte **95 diagnostics F401** (56 dans `src/`, 27 dans `tests/`, 12 dans `tools/`) et **14 diagnostics F841** (3 dans `src/`, 3 dans `tests/`, 8 dans `tools/visualize_cell_population_vispy.py`). Les chemins et motifs ont été comparés à la branche actuelle ; le rapport n'indique toujours pas le SHA du checkout d'origine. Aucun code ni test n'a été modifié.

**F401 — imports déclarés mais non référencés**

- La majorité des occurrences portent sur des imports standards ou de typage (`json`, `math`, `Path`, `Any`, `Mapping`, `Sequence`, `field`, etc.) qui ne sont pas utilisés dans le module. **Classement : imports morts probables**, à retirer après vérification de chaque fichier et de l'éventuel usage indirect par convention.
- Quelques imports de symboles métier apparaissent dans des modules de façade ou de frontière, notamment `RouteProxyPlan`, `RouteGenerationTable`, `ControlProxyPumpResult` et des types de bail. Ils peuvent être des réexports historiques implicites même si le module ne les référence pas dans son corps. **Classement : ambiguïté d'API publique** ; rechercher les imports consommateurs et, si le réexport est intentionnel, le déclarer explicitement dans `__all__` plutôt que compter sur un import inutilisé.
- Des imports de symboles métier dans des tests sont également signalés. Sans assertion ou référence, ils ne prouvent pas à eux seuls un test d'importabilité ; ils sont probablement résiduels. Si l'objectif est de vérifier l'API d'un symbole, le test doit l'exprimer par une assertion explicite.
- Les imports destinés uniquement à produire un effet de bord doivent être rares et documentés. Aucun effet de bord nécessaire n'a été établi pour les occurrences examinées.
- **Décision :** nettoyage ciblé probable, mais ne pas appliquer `--fix` en bloc avant d'avoir distingué imports morts et réexports contractuels.

**F841 — variables assignées mais jamais lues**

- `src/context/github_project_v2_en_cours_dispatch_0275_r8.py` : `changed` calcule un mapping ensuite ignoré ; la lecture est répétée dans le test de type et dans l'affectation de `changed_items`. **Classement : calcul redondant**, candidat à suppression ou à réutilisation explicite.
- `src/context/love_manual_runtime_readiness_0287.py` : `sparse_config` est préparé dans les branches dense/sparse, mais seul le statut de présence sparse est ensuite utilisé. **Classement : variable morte probable** ; vérifier séparément que le contrat de readiness n'est pas censé valider d'autres propriétés de la configuration sparse avant de supprimer l'affectation.
- `src/context/vector_indexing_job_plan.py` : `route_prefix` est construit mais les références de route sont construites séparément à partir de `route_seed`. **Classement : variable morte**, sans effet apparent sur le plan produit.
- `tools/visualize_cell_population_vispy.py` : huit affectations non lues concernent `selected_key`, deux tableaux `working_positions`, les bornes `panel_right/panel_bottom`, `marker_positions/marker_colors` et une variable `points` dans le traitement de sélection. Les géométries visibles sont construites séparément à partir des objets points. **Classement : reliquats de calcul/variables morts probables** ; la suppression doit être accompagnée d'une vérification visuelle de Cell Lens, en particulier des anneaux d'activité, du rendu des marqueurs et du hit-testing.
- Trois occurrences concernent les tests :
  - `first` reçoit le résultat du premier append dans le test de contrôle optimiste, sans assertion sur ce résultat ;
  - `changelog` lit le changelog dans un test de livrables sans vérifier son contenu ;
  - `plan` construit un plan de recall dans un test qui valide ensuite le résultat de recall, sans assertion sur le plan.
  **Classement : lacunes possibles dans les assertions**, pas seulement variables à supprimer. Vérifier si ces appels ont une valeur de couverture propre ; sinon retirer l'affectation et l'appel devenu inutile.
- **Décision :** les F841 de production sont des candidats de nettoyage, avec réserve fonctionnelle sur la validation sparse et Cell Lens. Les trois F841 de tests doivent être arbitrés comme assertions manquantes ou préparation inutile avant correction.

**Priorité**
1. Examiner les réexports F401 des façades et fixer explicitement l'API publique.
2. Corriger les F841 des tests en ajoutant les assertions manquantes lorsque le contrat le justifie.
3. Nettoyer les imports morts et calculs morts de production, puis vérifier les tests ciblés et le rendu Cell Lens.
4. Ne pas utiliser d'autofix global : l'intention d'un import ou d'un calcul ne se déduit pas uniquement de son absence de lecture locale.

Aucune correction source ou test n'a été effectuée pendant cette classification.

### G2 — I001 / RUF100 : ordre des imports et directives noqa

Le relevé Ruff compte **1 199 diagnostics I001** répartis sur 1 146 fichiers et **298 diagnostics RUF100** répartis sur 142 fichiers. Les chemins ont été confrontés à l'arbre Git actuel ; le rapport n'indique pas le SHA d'origine. Aucun code ni test n'a été modifié.

**I001 — blocs d'import non triés ou non formatés**

- Les diagnostics sont presque tous des blocs d'import Python ordinaires ; ils relèvent du tri et du formatage isort appliqués par Ruff.
- Le volume est élevé (1 146 fichiers) et ne prouve pas une non-conformité fonctionnelle. Le tri d'un bloc peut toutefois changer l'ordre d'exécution des imports, ce qui compte pour les modules à effets de bord, les imports de compatibilité et les façades qui réexportent des symboles.
- Les modules CLI qui modifient `sys.path` avant leurs imports applicatifs ont une frontière d'import volontairement tardive. Le tri doit rester à l'intérieur du bloc concerné et ne doit pas déplacer les imports au-dessus du bootstrap de chemin.
- Les `__init__.py` et façades doivent conserver les réexports et leur éventuelle séquence d'initialisation ; I001 ne justifie pas de supprimer des noms publics.
- **Classement : dette de cohérence de style à grande échelle**, probablement corrigeable par lots contrôlés après vérification des modules à imports latéraux ; pas de risque architectural démontré par le diagnostic seul.

**RUF100 — directives noqa considérées inutilisées**

- Les 298 diagnostics sont tous associés à des codes explicitement signalés comme non activés par le jeu de règles du relevé : `E402` (239), `SLF001` (37), `N802` (13), `S310` (8) et `A002` (1).
- La majorité concerne `noqa: E402` autour d'importations effectuées après le bootstrap de `sys.path` ou d'autres instructions. Le code E402 n'étant pas activé dans cette exécution Ruff, la suppression est dite « inutilisée » par rapport à ce seul jeu de règles ; cela ne signifie pas que la directive est inutile si E402 est activé dans un contrôle plus large.
- Les directives `SLF001`, `N802`, `S310` et `A002` peuvent également protéger contre des règles non sélectionnées dans le relevé. Le dépôt ne fournit pas de configuration Ruff versionnée permettant d'établir que ces règles sont définitivement hors périmètre.
- **Classement : faux positifs de sélection/configuration probables**, et non preuve de directives superflues. Il faut d'abord fixer et versionner la sélection Ruff de référence, puis recalculer RUF100 avec exactement cette sélection. Ne pas supprimer les 298 directives en bloc ; en particulier, conserver les protections E402 des imports après bootstrap tant que cette règle reste pertinente.

**Décision**
- I001 : dette de formatage/import-order ; appliquer le tri par lots limités, sans déplacer les frontières d'import ni casser les réexports.
- RUF100 : différer le nettoyage jusqu'à stabilisation de la configuration de règles ; les occurrences observées sont principalement dues à des codes non activés dans le relevé.
- Aucun autofix, déplacement d'import, suppression de `noqa` ou changement de configuration n'a été effectué.

### G2 — F821 : noms non définis

Le rapport Ruff compte **2 diagnostics F821**. Les deux sites ont été revérifiés dans les fichiers actuels de `docs/unification-027x` ; le défaut est confirmé par le code visible, indépendamment de la réserve générale sur les numéros de ligne du rapport.

1. **`tools/run_local_vector_indexing_live_smoke.py` — `active_plan` dans `main()`.**
   - `active_plan` est construit localement dans `run_local_vector_indexing_smoke()`, donc ce nom n'existe pas dans la portée de `main()`.
   - Dans le chemin de rendu `--format shell`, la boucle lit `active_plan.commands`, alors que `main()` a construit le plan local `plan`.
   - **Classement : défaut d'exécution confirmé sur le chemin shell** ; le chemin markdown utilise déjà `plan`. Correction candidate : utiliser `plan.commands` dans `main()`, puis ajouter un test ciblé du rendu shell sans exécution des commandes.
2. **`tools/visualize_cell_population_vispy.py` — `_unit_hash` dans le placement des satellites de processus.**
   - Le placement calcule `angle, radial = _unit_hash(...)`, mais le symbole n'est ni défini dans le module ni importé ; la recherche dans le fichier ne trouve aucune autre définition ou occurrence de ce helper.
   - Le chemin est utilisé pour positionner les satellites associés aux processus ; dès qu'un point atteint ce chemin, l'appel provoque un `NameError`.
   - **Classement : défaut d'exécution confirmé pour le placement concerné.** Correction candidate : réutiliser un helper déterministe existant si son contrat correspond, ou définir un calcul stable local ; ajouter un test de placement ciblé sans dépendre d'un rendu graphique complet.

**Décision**
- Ces deux cas sont des défauts de code et non des faux positifs de stubs ou de configuration.
- Les corrections sont différées jusqu'à la fin de la phase de classification ; elles devront être accompagnées de tests de régression ciblés.
- Aucun code source ni test n'a été modifié pendant cet audit.

### G2 — B017 / B018 : assertions d'exception et expressions sans effet apparent

Le rapport Ruff compte **2 diagnostics B017** et **1 diagnostic B018**. Les trois sites ont été vérifiés dans la branche actuelle.

**B017 — `pytest.raises(Exception)` trop large (2 tests)**

1. `tests/context/test_authorized_route_request_queue_dry_run_0180.py` :
   - Le test écrit un JSON mal formé puis appelle `audit_authorized_route_request_queue_dry_run()`.
   - Le module importe déjà `RouteRequestQueueDryRunAuditError`, mais l'assertion attend `Exception`.
   - **Classement : test trop permissif et import inutilisé associé.** Le test doit attendre l'exception de contrat spécifique si c'est bien celle levée pour un JSON invalide ; sinon il faut préciser le contrat réel de parsing.
2. `tests/kernel/test_scheduler_task_model_0287_r16_r28.py` :
   - Le test tente de modifier l'état d'une instance immuable de `SchedulerTask`.
   - `pytest.raises(Exception)` accepte tout défaut accidentel, pas seulement la violation d'immuabilité.
   - **Classement : test trop permissif.** Utiliser l'exception précise de l'immuabilité du modèle (notamment `dataclasses.FrozenInstanceError` si la classe est bien une dataclass gelée) et conserver l'assertion sur l'état initial.

**B018 — expression isolée dans `MemfdDataBlock.__enter__`**

- `src/runtime/memfd_data_block.py` exécute `self.fd` puis retourne `self`.
- La propriété `fd` vérifie que le descripteur n'est pas fermé et lève `MemfdDataBlockError` si `_fd < 0`. L'accès isolé déclenche donc volontairement une validation avant d'entrer dans le gestionnaire de contexte.
- **Classement : faux positif sémantique probable.** L'expression n'est pas une lecture sans effet : l'évaluation de la propriété peut lever une exception et constitue le contrôle fail-fast de `with`. Ne pas la supprimer mécaniquement. Si l'on souhaite rendre l'intention plus visible, remplacer ultérieurement par une validation explicite équivalente, avec test d'entrée dans un contexte après fermeture.

**Décision**
- B017 : corriger les deux tests pour qu'ils vérifient les exceptions contractuelles précises ; le premier doit réutiliser l'exception déjà importée si elle correspond au comportement réel.
- B018 : conserver la validation du descripteur ; ne pas appliquer l'autofix sans préserver le contrôle fail-fast.
- Aucun code source ni test n'a été modifié pendant cette classification.

### G2 — UP017 / RUF010 / RUF022 et simplifications associées

Cette tranche classe **231 diagnostics** du rapport Ruff fourni : UP017 (39), RUF010 (36), RUF022 (32), SIM102 (43), C408 (13), ISC004 (25), UP012 (17), SIM103 (7), SIM115 (6), SIM117 (6) et SIM118 (7). Les chemins et motifs ont été comparés au code de `docs/unification-027x`. Le rapport ne fournit toujours pas le SHA du checkout initial ; les lignes ne constituent donc pas une preuve de correspondance historique exacte. Aucun code ni test n'a été modifié.

**UP017 — alias `datetime.UTC` (39)**

- Les occurrences utilisent `timezone.utc` pour normaliser ou construire des horodatages UTC ; le remplacement proposé est sémantiquement équivalent.
- `datetime.UTC` n'existe qu'à partir de Python 3.11. L'environnement de diagnostic communiqué est Python 3.14.7, mais le dépôt ne déclare pas de version minimale Python vérifiable dans ses manifestes/configurations actuellement recensés.
- **Classement : modernisation conditionnée par la compatibilité runtime.** Ne pas remplacer globalement avant d'avoir fixé explicitement Python >= 3.11 comme minimum supporté. Si la compatibilité Python 3.10 doit être conservée, garder `timezone.utc`.

**RUF010 — conversion explicite dans les f-strings (36)**

- Les occurrences enveloppent des valeurs dans `str(...)` à l'intérieur d'expressions de f-string, notamment des booléens de rapports et des valeurs issues de mappings.
- La conversion `{str(value)}` et le marqueur `{value!s}` effectuent la même conversion textuelle avant le formatage standard ; les cas du rapport n'emploient pas de spécificateur de format personnalisé qui change cette équivalence.
- **Classement : correction mécanique sûre**, à appliquer sans modifier le texte produit ni retirer les conversions nécessaires à la sortie booléenne textuelle.

**RUF022 — ordre des exports `__all__` (32)**

- Les diagnostics portent sur des listes/tuples `__all__` de modules de façade et de contrats. Les noms exportés sont explicites ; le diagnostic porte sur leur ordre, pas sur un symbole manquant.
- Trier conserve l'ensemble des noms, mais modifie l'ordre observable de `__all__` et l'ordre d'insertion lors d'un `from module import *`. Plusieurs façades regroupent actuellement les exports par famille fonctionnelle.
- **Classement : dette de cohérence d'API/documentation, risque fonctionnel faible mais ordre observable.** Fixer une convention (ordre alphabétique ou regroupement métier) avant correction ; ne pas trier aveuglément les façades publiques.

**Simplifications et idiomes associés**

- **SIM102 (43)** : gardes `if` imbriquées dont le second test ne s'exécute que si le premier est vrai. La fusion avec `and` conserve le court-circuit et l'ordre d'évaluation lorsque les conditions restent dans le même ordre. Vérifier chaque cas comportant une expression à effet de bord ou une branche supplémentaire ; dette de simplification généralement sûre.
- **C408 (13)** : remplacements de `tuple()` par `()` et de `dict(keyword=value, ...)` par un littéral dictionnaire. Les diagnostics observés portent sur des tuples vides et des constructions par mots-clés. Les littéraux conservent les valeurs et l'ordre d'insertion ; correction mécanique probable, en gardant les conversions explicites de générateurs lorsqu'elles matérialisent réellement une séquence.
- **ISC004 (25)** : concaténations implicites de chaînes adjacentes dans des listes/tuples. Les parenthèses rendent la concaténation explicite sans changer la chaîne résultante ; dette de lisibilité, sans effet runtime attendu.
- **UP012 (17)** : `.encode("utf-8")` utilise l'encodage par défaut de `str.encode`, qui est UTF-8. Le retrait de l'argument est équivalent pour les chaînes Unicode ; conserver un encodage explicite reste possible si le contrat de lisibilité du format binaire le justifie.
- **SIM103 (7)** : séquences `if condition: return True; return False` remplaçables par `return condition`. La valeur booléenne est préservée ; vérifier que la branche ne réalise aucun effet de bord avant simplification.
- **SIM115 (6)** : deux occurrences de `NamedTemporaryFile` dans les fonctions d'écriture atomique utilisent déjà `with handle` pour fermer le fichier avant `os.replace` ; faux positifs du diagnostic au niveau de la forme d'acquisition. Un outil de publication ferme explicitement le fichier temporaire avant de transmettre son chemin à un adaptateur externe : conversion en gestionnaire de contexte à examiner en conservant le fait que le chemin doit rester lisible après fermeture et jusqu'à l'appel. Trois tests lisent directement un fichier source avec `open(...).read()` sans gestionnaire : défaut de cycle de vie à corriger avec `with`.
- **SIM117 (6)** : context managers imbriqués. Un `with` multi-contextes conserve l'ordre d'entrée et l'ordre inverse de sortie ; cela inclut les cas de `pytest.raises` autour d'une ressource. Simplification généralement sûre, à condition de conserver exactement l'ordre des contextes et la portée des assertions.
- **SIM118 (7)** : itérations sur `mapping.keys()` à remplacer par l'itération directe sur la mapping. Les contrats observés sont des mappings/dictionnaires ; l'ordre des clés reste identique. Correction mécanique probable après confirmation du type déclaré, sans appliquer la règle à des objets dont `.keys()` aurait un contrat spécialisé.

**Décision et ordre de correction**
1. Fixer la version Python minimale avant UP017.
2. Appliquer RUF010, ISC004 et UP012 en lots mécaniques avec vérification du diff.
3. Définir la politique d'ordre de `__all__` avant RUF022.
4. Traiter C408, SIM102, SIM103, SIM117 et SIM118 avec conservation de l'ordre et des effets de bord.
5. Pour SIM115, corriger les trois lectures de fichiers sans contexte ; examiner séparément l'outil temporaire et conserver les deux acquisitions déjà gérées par `with`.

Aucun autofix global, changement de compatibilité Python, changement d'ordre d'exports, code source ou test n'a été effectué pendant cette classification.

### G3 — Pyright : baseline détaillée et classification progressive

La baseline détaillée fournie correspond au checkout **`ddd65e152a601433d9c198c1cb269e4c9f1b4fb2`**, avec Python **3.14.7** et Pyright **1.1.414**. Le JSON contient 1 791 fichiers analysés, **1 450 erreurs**, **1 warning** et 0 information. Il expose 1 451 diagnostics dans 337 fichiers. Le précédent relevé de 1 441 erreurs / 840 `reportArgumentType` était incomplet de neuf erreurs et est remplacé par cette baseline JSON.

| Diagnostic | Occurrences |
|---|---:|
| `reportArgumentType` | 850 |
| `reportAttributeAccessIssue` | 185 |
| `reportIndexIssue` | 170 |
| `reportCallIssue` | 62 |
| `reportOptionalMemberAccess` | 44 |
| `reportReturnType` | 37 |
| `reportOptionalSubscript` | 27 |
| `reportGeneralTypeIssues` | 22 |
| `reportOperatorIssue` | 16 |
| `reportMissingImports` | 16 |
| `reportIncompatibleMethodOverride` | 13 |
| `reportAssignmentType` | 4 |
| `reportOptionalIterable` | 2 |
| `reportUndefinedVariable` | 2 |
| `reportInvalidTypeVarUse` | 1 |
| **Total** | **1 450 erreurs + 1 warning** |

La tranche `reportArgumentType` touche 209 fichiers : tests 503, `src` 261, `tools` 77 et templates 9. Ces nombres indiquent le lieu des appels signalés, pas la responsabilité finale du défaut.

**Configuration et reproductibilité**

- L'environnement de la baseline est maintenant connu, mais il reste à versionner la commande exacte, la sélection des fichiers, les chemins d'import, la configuration/stubs et les dépendances nécessaires pour reproduire le résultat.
- Ne pas réduire le compteur en excluant les tests, outils ou modules dynamiques sans décision explicite de périmètre. Ne pas ajouter de `Any`, cast aveugle, `type: ignore` ou suppression globale.
- Le warning unique est `src/kernel/scheduler_handler_execution.py:84`, `reportInvalidTypeVarUse` : `ResultT` est utilisé dans `SchedulerHandlerResultProjector` comme paramètre de sortie et Pyright indique qu'il devrait être covariant (et non contravariant). À vérifier avec la variance réelle du Protocol avant correction.

#### G3.1 — Première tranche : `reportArgumentType` (850)

Le tri du JSON et la lecture des principaux fichiers de la branche actuelle permettent de dégager les familles suivantes. Les catégories ci-dessous décrivent des motifs observés ; elles ne sont pas un classement exhaustif de chacun des 850 diagnostics et ne doivent pas être additionnées comme s'il s'agissait de causes indépendantes.

**1. Fakes et contrats de tests**

- **76 diagnostics de mismatch de signature de callable** sont dans les tests. Exemple : `tests/inference/test_e5_corpus_cli.py` injecte des builders dont le paramètre s'appelle `_config` au lieu de `config`, et qui retournent `FakeBundle` plutôt que `MultilingualE5SmallPipelineBundle`. Le protocole `E5CorpusPipelineBuilder` impose actuellement les deux. Ce n'est pas une preuve d'échec runtime ; c'est un fake qui ne respecte pas le contrat typé, ou une frontière d'injection trop concrète par rapport à la surface réellement consommée. Avant correction, choisir entre un fake fidèle au contrat complet et un Protocol d'injection plus étroit représentant précisément les opérations utilisées.
- Plusieurs tests construisent des fakes de pipeline dont `embed_text` retourne `object` au lieu de `OpenVINOEmbeddingPipelineResult`. Même décision : conserver le contrat de production strict et compléter le fake, ou introduire une interface minimale si le consommateur n'a réellement besoin que d'un sous-ensemble.
- **45 diagnostics concernent la mutabilité des attributs de Protocol** ; 38 sont dans les tests et 7 dans `src`. Les Protocols déclarent des attributs simples, donc mutables du point de vue du typage, alors que les objets fournis sont des dataclasses gelées. Le cas le plus net est `specialist_laboratory_message_contract_0284.py` : `LaboratoryVisitRequestLike`, `SpecialistDemandFrameLike` et les Protocols voisins exposent des attributs en écriture alors que les objets de test sont immuables. Si ces interfaces ne font que lire les valeurs, les déclarer en propriétés en lecture seule exprimerait le vrai contrat. Ce n'est pas à résoudre en rendant les modèles mutables.
- Les autres incompatibilités structurelles de Protocol doivent être vérifiées individuellement : certaines concernent des fakes incomplets, d'autres des signatures ou des types de retour de production. Le seul mot « Protocol » dans le message ne suffit pas à conclure à un faux positif.

**2. Frontières dynamiques et données SQL**

- Des appels à `int(...)` reçoivent des éléments typés `object` provenant de lignes SQL. Exemple : `src/context/scheduler_task_launch_sql_authority_0287.py` convertit les champs d'une ligne renvoyée par `_fetchone`. Le schéma SQL peut garantir que ces colonnes sont numériques, mais l'annotation actuelle de la ligne ne le dit pas. **Classement : contrat de frontière DB insuffisamment exprimé**, avec une conversion runtime qui peut aussi échouer si la donnée est invalide. Définir un type de ligne adapté ou un parseur de colonne qui valide et convertit explicitement ; ne pas masquer par un cast non vérifié.
- D'autres diagnostics passent des valeurs `object` à `len`, à des constructeurs numériques ou à des fonctions métier. Il faut distinguer le mapping JSON/SQL à valider, le type métier qui devrait être conservé plus tôt, et le cas où une valeur a été volontairement laissée opaque. Ces occurrences restent à classer expression par expression.

**3. Dictionnaires hétérogènes utilisés avec `**kwargs`**

- **63 diagnostics concentrés dans trois fichiers Scheduler** viennent de dictionnaires locaux construits avec des valeurs de types différents, puis dépaquetés avec `**values` :
  - `src/kernel/scheduler_task_graph.py` : 32 diagnostics sur les constructions de graphe ;
  - `src/kernel/scheduler_task_model.py` : 17 diagnostics sur la construction de tâche ;
  - `src/kernel/scheduler_task_launch_preparation.py` : 14 diagnostics sur la mutation de budget.
- Pyright infère pour chaque valeur une union de tous les types du dictionnaire, puis ne peut plus associer chaque clé à son type précis lors de `_graph_digest(**values)`, `_task_digest(**values)` et des constructeurs. Le code visible construit pourtant chaque valeur depuis un paramètre/champ déjà typé.
- **Classement : perte de corrélation clé/valeur due à la construction du mapping**, pas défaut fonctionnel établi. Préférer des appels explicites par mots-clés ou un `TypedDict` précis ; ne pas introduire de cast global. Conserver les tests de digest et d'égalité lors de la correction.

**4. Géométrie NumPy / Cell Lens**

- `tests/visualization/test_cell_lens_vispy_geometry.py` concentre 64 des 850 diagnostics. Plusieurs appels utilisent `**common` avec un dictionnaire hétérogène de champs de `CellRenderPoint` ; Pyright propage l'union de ses valeurs à chaque argument du constructeur. C'est le même motif de perte de corrélation que les dictionnaires Scheduler, dans un fake de test.
- Les diagnostics NumPy restants doivent être séparés des erreurs de construction du fake : vérifier les tableaux optionnels avant opérations, conserver les formes/dtypes attendus, et ne pas convertir une absence en tableau arbitraire sans règle géométrique.
- `tools/visualize_cell_population_vispy.py` présente aussi des diagnostics de signature graphique et de géométrie. Les types des couleurs, positions, marqueurs et objets VisPy doivent être comparés aux stubs et à l'API réellement installée ; aucune de ces erreurs n'est classée automatiquement comme limitation de stub.

**5. Invariance des conteneurs et types métier**

- Plusieurs diagnostics dans les outils proviennent de l'invariance de `list` (par exemple `list[dict[str, Any]]` transmis à `list[Mapping[str, Any]]`). Quand le consommateur ne fait que lire, `Sequence[Mapping[str, Any]]` ou `Iterable[Mapping[str, Any]]` peut exprimer un contrat covariant adapté. Ne remplacer le type qu'après vérification des mutations effectuées.
- Des valeurs `str` sont transmises à des paramètres enum/Literal, et des objets métier distincts sont interchangés (`CellRecord` / `CellSnapshot`, décisions ou états de contexte). **Classement : contrat de domaine potentiellement réel**, pas simple bruit de typage. Vérifier si une conversion explicite existe et si les invariants des deux modèles sont réellement équivalents ; ne pas élargir les types métier à `str` ou `object` pour faire taire Pyright.

**Décision de cette tranche**

- Les faux contrats de fakes, Protocols mutables, mappings hétérogènes, frontières SQL dynamiques, invariance de conteneurs et incompatibilités de modèles sont suivis séparément.
- Les 63 expansions `**kwargs` et les 64 diagnostics du test de géométrie sont des groupes de causes répétées, pas 127 défauts fonctionnels indépendants.
- Aucun code source, test ou configuration n'a été modifié pendant cette classification. Les corrections restent différées jusqu'à la fin du tri des diagnostics Pyright.
- `reportArgumentType` : **première classification par familles réalisée ; revue individuelle et autres règles encore en cours**.
- `code_rule_review: in_progress`
- `code_rule_update_required: false` — cette passe n'introduit aucune nouvelle technique ; elle précise l'application des contrats de typage existants.



#### G3.3 — Troisième tranche : `reportIndexIssue` (170)

Le rapport JSON contient **170 diagnostics** `reportIndexIssue`. Le regroupement par chemin et message donne :

- **168 diagnostics dans les tests**, répartis sur de nombreux tests de contrats et de snapshots ;
- **2 diagnostics dans un outil**, dans `tools/audit_scheduler_owned_runtime_reuse_0255.py` ;
- **0 diagnostic dans `src/`**.
- Par motif : 143 accès `__getitem__` sur `object`, 24 accès imbriqués où Pyright propage les scalaires `int` / `float` / `bool`, un accès sur `int` dans un autre test, et deux affectations par index sur `object` ou `Mapping[str, object]`.

**1. Tests de snapshots JSON et mappings volontairement opaques**

- La majorité des diagnostics dans les tests apparaissent lorsque le résultat d'une méthode `to_mapping()` ou `to_json_dict()` est annoté comme `dict[str, object]` / `Mapping[str, object]`, puis que le test indexe plusieurs niveaux (`payload["candidate"]["origin"]["kind"]`, etc.). Pyright ne peut pas déduire le schéma interne à partir de la valeur `object`.
- Exemples vérifiés : `tests/context/test_source_candidate.py` (assertions sur le snapshot JSON), `tests/observability/test_linux_hardware_collector.py` (assertions sur les champs du rapport collecté), et plusieurs tests de contrats GitHub, Qdrant, SQL et laboratoires qui inspectent les mappings sérialisés.
- **Classement : contrat de sérialisation trop opaque pour les consommateurs typés des tests**, pas défaut d'indexation runtime confirmé. Le JSON peut être valide à l'exécution, mais l'annotation ne permet pas de vérifier les accès. Préférer un `TypedDict` / type récursif JSON précis lorsque le schéma est stable, ou une fonction de validation/narrowing dans les tests. Ne pas remplacer ces annotations par `Any` et ne pas affaiblir les assertions.

**2. Cas particulier du bus de visualisation**

- `src/runtime/bus_visualization_adapter.py` définit `JsonValue` comme une union récursive de scalaires, tuples et mappings ; `ExistingBusVisualizationSnapshot.to_mapping()` retourne `dict[str, JsonValue]`.
- Dans `tests/runtime/test_bus_visualization_adapter.py`, les assertions imbriquées sur `mapping["events"][0]["event_type"]` et les composants font perdre à Pyright la corrélation entre une clé du mapping et sa valeur : après indexation, l'union inclut aussi `int`, `float` et `bool`, qui ne sont pas indexables. Les 24 diagnostics du fichier se concentrent sur ces assertions imbriquées.
- **Classement : limite du schéma récursif générique au point d'usage**, sans défaut runtime établi. Les tests peuvent vérifier les objets typés `BusEventView` / `ContextComponentView` avant la projection, ou utiliser un helper de narrowing qui valide le type attendu à chaque niveau. Conserver le format JSON de sortie et ses invariants.

**3. Accès par index dans l'outil d'audit Scheduler**

- `tools/audit_scheduler_owned_runtime_reuse_0255.py` déclare `run_audit()` avec un retour `dict[str, object]`. Pourtant, `main()` traite ensuite `payload["summary"]` comme un mapping et accède à `surface_counts`, `reuse_audit_passed` et `red_flag_count` sans validation ni contrat de type.
- Les deux diagnostics sont donc une faiblesse réelle du contrat interne de l'outil : le code connaît la structure produite, mais l'annotation publique la réduit à `object`. Le chemin `--format summary` dépend de cette structure.
- **Classement : contrat de retour interne insuffisamment typé ; défaut runtime non démontré.** Définir un `TypedDict` imbriqué pour le rapport d'audit (ou un modèle de résultat structuré) et typer `run_audit()` en conséquence. Une validation explicite serait nécessaire si le payload venait d'une source externe ; ici il est construit localement.

**4. Mutations par index dans les tests**

- `tests/context/test_specialists_laboratories_live_path_evidence_0284.py` modifie un dictionnaire de fixture après avoir pris une copie du champ sérialisé `integrated_result`. L'objet source est déclaré trop largement comme `object`, d'où le diagnostic sur l'affectation par index. Le test cherche à prouver que le résultat est un snapshot indépendant ; il faut typer/narrower le dictionnaire source sans changer la mutation testée.
- `tests/rules/test_scheduler_handler_contract_0287_r16_r26_r1_rule.py` tente volontairement une affectation sur un `Mapping[str, object]` immuable sous `pytest.raises(TypeError)`. **Ce diagnostic est attendu du point de vue du test** : le test démontre précisément qu'une vue en lecture seule refuse l'affectation. Garder l'assertion de comportement et isoler l'opération dans un helper typé ou un bloc local dont l'erreur de typage est intentionnelle et documentée, plutôt que rendre la mapping mutable.

**Décision de cette tranche**

- Aucun défaut de comportement confirmé par ces 170 diagnostics à eux seuls.
- Le défaut de contrat le plus directement actionnable est le retour `dict[str, object]` de l'outil d'audit, qui devrait décrire sa structure interne connue.
- Les tests de sérialisation doivent conserver leur couverture des structures JSON tout en introduisant un narrowing vérifiable ; ne pas les convertir en tests moins stricts.
- Les deux écritures par index sont de nature différente : fixture insuffisamment typée d'un côté, tentative volontaire de mutation interdite de l'autre.
- Aucun code source, test ou configuration n'a été modifié pendant cette classification ; les corrections restent différées jusqu'à la fin du tri Pyright.
- `reportIndexIssue` : **première classification par familles réalisée ; revue individuelle des 170 sites non close**.


#### G3.4 — Quatrième tranche : reportCallIssue (62)

Le rapport JSON contient **62 diagnostics** reportCallIssue. Ils se répartissent ainsi :

- **45 diagnostics** dans tools/visualize_cell_population_vispy.py, tous sur le mot-clé parent transmis aux constructeurs de visuels VisPy ;
- **4 diagnostics** dans tests/runtime/test_bus_visualization_adapter.py, sur les indexations imbriquées de la projection JSON ;
- **2 diagnostics** dans tests/observability/test_cellular_producers.py, sur le mot-clé operational_interval passé au Scheduler ;
- **7 diagnostics** d'appels de constructeur sans surcharge compatible ;
- **1 diagnostic** sur Mapping.get() dans le collecteur de processus ;
- **1 diagnostic** sur l'absence de ready_task_input_provider dans un test négatif ;
- **1 diagnostic** sur l'appel de numpy.isfinite avec un attribut de fake initialisé à None ;
- **1 diagnostic** sur str.join() avec une valeur de mapping typée object.

**1. VisPy : mot-clé parent (45)**

- Les 45 sites concernent les constructeurs scene.visuals.Text, Line et Markers, utilisés pour rattacher les visuels au graphe de scène (view.scene ou canvas.scene). Le mot-clé est répété sur les couches de géométrie, labels, contrôles et overlays.
- Le diagnostic Pyright dit uniquement que le paramètre nommé parent n'existe pas dans la signature exposée au vérificateur. Le rapport ne prouve pas que le runtime VisPy installé refuse ce paramètre ; les constructeurs de visuels de scène s'appuient sur la hiérarchie de nœuds, mais les signatures/stubs réellement chargés pour la baseline n'ont pas été collectés avec le JSON.
- **Classement : suspicion forte de décalage entre API dynamique VisPy et signatures/stubs analysés ; non confirmé comme défaut runtime.** Vérifier la version exacte de VisPy et la signature runtime des classes de scène dans l'environnement de baseline, puis comparer aux stubs utilisés par Pyright. Ne pas supprimer parent à l'aveugle : cela détacherait potentiellement les visuels du graphe et casserait leur rendu.

**2. Scheduler : operational_interval absent (2)**

- Les deux appels se trouvent dans tests/observability/test_cellular_producers.py. Ils construisent Scheduler(..., operational_interval=60.0, hardware_collector=hardware).
- Dans la branche auditée, le constructeur réel de src/kernel/scheduler.py accepte context_interval, telemetry et hardware_collector, mais pas operational_interval. Le Scheduler conserve le collecteur dans self.hardware_collector et le publie dans l'inventaire runtime ; sa boucle run() ne planifie toutefois aucune collecte périodique ni publication des états du collecteur matériel.
- Les tests attendent trois publications cellulaires traversant le bus, dont les états matériels. Ils ne sont pas sous pytest.raises : à l'exécution, le constructeur échoue immédiatement avec TypeError avant même que le Scheduler démarre.
- **Classement : défaut confirmé de cohérence test/API et wiring opérationnel absent**, pas simple diagnostic de typing. Le contrat de test attend une capacité opérationnelle qui n'est pas implémentée dans le Scheduler courant. À la correction, garder Scheduler comme seule autorité d'orchestration et faire planifier le collecteur par sa boucle existante ; ne pas créer un orchestrateur ou un manager parallèle.

**3. Projections JSON et mappings imbriqués (4)**

- Les quatre appels proviennent des assertions de tests/runtime/test_bus_visualization_adapter.py sur mapping["events"][...] et mapping["components"][...]. Ils recoupent les quatre diagnostics reportIndexIssue déjà classés en G3.3 : le type récursif JsonValue contient des scalaires non indexables et Pyright ne peut pas prouver le type du niveau suivant.
- **Classement : même cause de contrat JSON générique que G3.3**, sans nouveau défaut runtime. Traiter conjointement avec les assertions et helpers de narrowing de cette tranche précédente ; ne pas compter ces diagnostics comme quatre causes indépendantes supplémentaires.

**4. Constructeurs de commandes dans les tests négatifs (3 sur 7)**

- tests/rules/test_github_ready_run_research_admissibility_assembly_0287_rule.py retire volontairement run_manifest d'un mapping ready_run, puis vérifie que l'assemblage échoue proprement et ne déclenche aucune exécution.
- tests/rules/test_github_research_love_final_deliverable_sql_0287_rule.py altère volontairement la référence SQL d'un reçu pour vérifier le rejet d'une incohérence de lineage.
- tests/rules/test_github_research_love_publication_evidence_sql_0287_rule.py injecte volontairement une publication en mode preview pour vérifier qu'elle ne clôture pas le cycle.
- Dans les trois cas, les données invalides sont précisément le sujet du test. Le modèle d'entrée typé est plus strict que le payload corrompu fabriqué pour tester la validation.
- **Classement : test négatif franchissant une frontière de validation avec une donnée volontairement invalide** ; pas défaut de comportement confirmé. Préserver la capacité de tester les entrées mal formées. À terme, représenter explicitement le payload externe non fiable (mapping/JSON) et laisser le validateur de domaine le convertir ou le rejeter, plutôt que de prétendre que le payload corrompu satisfait déjà le type métier.

**5. Autres appels de constructeur et méthodes**

- src/observability/linux_hardware_collector.py : _last_result est déclaré dict[str, object], puis snapshot() passe les valeurs sample et cells à dict(...). À l'écriture, ces valeurs sont construites comme dictionnaire de sample et liste de cellules ; l'annotation efface leur forme. **Classement : contrat de stockage interne trop large**, à typer avec un résultat structuré/TypedDict ; aucun défaut runtime démontré.
- tools/plan_prototype_live_execution.py : requirements est obtenu par une expression conditionnelle qui appelle deux fois audit.get("live_requirements"). Le premier appel est testé avec isinstance(..., Mapping), mais le second n'est pas la même valeur pour le narrowing statique. **Classement : perte de narrowing évitable** ; stocker une fois le résultat, puis le vérifier avant de l'utiliser ou de le convertir en dict.
- src/observability/linux_process_collector.py : _read_process() retourne dict[str, int | str], puis parsed["pid"] est réutilisé comme clé de bindings, dont les clés sont des entiers. La donnée est effectivement parsée comme entier, mais le type du dictionnaire autorise aussi une chaîne. **Classement : contrat de parsing trop large** ; utiliser un type de résultat précis pour le processus, plutôt que convertir ou caster la clé au point d'appel.
- tools/run_specialist_capability_growth_reuse_audit_0285.py : _summary() reçoit dict[str, object] et transmet mapping["completed_patch_ids"] à str.join(). La structure de rapport est connue, mais sa valeur est opaque au point d'usage. **Classement : contrat de rapport trop large**, à typer précisément ; ne pas convertir arbitrairement chaque élément avec str().
- tests/visualization/test_cell_lens_vispy_geometry.py : le fake initialise self.data = None, puis lui affecte un tableau NumPy dans set_data(). Le test appelle ensuite np.isfinite(visual.data). **Classement : état du fake insuffisamment annoté** ; déclarer le type comme tableau optionnel et vérifier/narrower sa présence avant l'appel NumPy.
- tests/context/test_projects_bundle_views_and_copilot_projection_0284.py : le faux transport déclare payload=None sans type de payload, puis le traite comme mapping dans les branches POST (dict(payload), payload["name"]). **Classement : fake de transport sous-typé** ; typer la frontière REST avec un mapping optionnel ou des surcharges par méthode, puis vérifier le payload avant accès.

**6. Appels volontairement incomplets et signature VisPy de test**

- tests/context/test_github_research_love_transactional_step_runner_0287.py omet volontairement ready_task_input_provider dans un appel placé sous pytest.raises(TypeError). Le constructeur et la fabrique exigent explicitement ce fournisseur. **Classement : diagnostic attendu d'un test négatif** ; conserver le test qui vérifie l'échec fermé, sans rendre le fournisseur optionnel.
- tests/visualization/test_cell_lens_vispy_geometry.py : le fake _FakeLine initialise data à None et le test passe ensuite cette valeur à np.isfinite. **Classement : fake à typer/narrower**, pas défaut de la géométrie de production.

**Décision de cette tranche**

- **Défaut/wiring confirmé :** les tests de production du collecteur matériel passent un argument operational_interval absent du Scheduler actuel ; la boucle du Scheduler n'exécute pas la collecte matérielle attendue.
- **À confirmer dans l'environnement :** les 45 signatures VisPy parent ; ne pas les déclarer faux positifs de stubs sans comparer les versions et signatures runtime.
- **Dette de typage dominante :** mappings JSON, résultats de collecteurs, données de parsing, rapports d'audit et fakes de tests insuffisamment structurés.
- Les tests négatifs qui injectent volontairement des données invalides ou omettent une dépendance obligatoire doivent rester des tests négatifs ; leur contrat de données non fiables doit être séparé du modèle métier validé.
- Aucun code source, test ou configuration n'a été modifié pendant cette classification ; les corrections restent différées jusqu'à la fin du tri Pyright.
- reportCallIssue : **première classification par familles réalisée ; revue individuelle des 62 sites non close**.


## G3.5 — `reportOptionalMemberAccess` (44) — première classification

Baseline : 44 diagnostics, répartis entre 8 fichiers de production/outillage et
10 fichiers de tests. Aucun code, test ou paramétrage n'a été modifié pendant
cette classification.

Répartition par surface :
- `src/context/github_project_push_frame.py` : 13 ;
- `tools/plan_prototype_live_execution.py` : 6 ;
- `tests/context/test_scheduler_managed_db_api_sql_context_store_record_adapter_0260.py` : 4 ;
- `src/context/fake_laboratory_existing_scheduler_closed_loop_smoke_0274.py`,
  `tests/context/test_context_engine.py`,
  `tests/context/test_fake_laboratory_deliberation_composition_0274.py`,
  `tests/test_controlproxy_sizing_prepare.py`,
  `tools/install_github_projectv2.py`,
  `tools/visualize_cell_population_vispy.py` : 2 chacun ;
- un diagnostic chacun dans les autres fichiers listés ci-dessous.

### 1. Narrowing perdu par réévaluation de `Mapping.get` (21)

- `src/context/github_project_push_frame.py` (13) construit `ticket`,
  `project`, `workflow` et `options` avec une expression conditionnelle qui
  appelle deux fois `payload.get(...)` : une fois dans `isinstance`, puis
  une seconde fois pour affecter la valeur. Le contrôle ne garantit donc pas
  statiquement que la seconde valeur est la même Mapping non nulle.
- `tools/plan_prototype_live_execution.py` (6) répète le même schéma pour
  `audit.get("live_requirements")`, puis utilise `requirements` à plusieurs
  endroits.
- `tools/install_github_projectv2.py` (2) répète `plan.get("project")`
  entre le contrôle et l'affectation.

**Classement : défaut de narrowing confirmé ; risque runtime conditionnel, non
reproduit.** Une interface `Mapping` n'impose pas que deux appels successifs à
`get` renvoient le même résultat (mapping personnalisé ou mutation concurrente).
La correction devra capturer chaque valeur une seule fois, la vérifier, puis
la réutiliser. Ne pas masquer le problème par `Any` ou un cast.

### 2. Dépendances optionnelles après validation (2)

- `src/context/scheduler_managed_embedding_qdrant_projection_usage_0262.py`
  (1) et `src/context/scheduler_managed_qdrant_recall_sql_rehydrate_usage_0263.py`
  (1) appellent respectivement `executor.upsert_points(...)` et
  `executor.search_vector(...)`. La validation ajoute une erreur si
  `execute` est vrai et `executor` absent, puis la fonction retourne dès que
  la liste `issues` n'est pas vide. Cette logique rend le chemin d'appel
  protégé à l'exécution, mais Pyright ne déduit pas la relation entre la liste
  d'erreurs et la présence de l'exécuteur.

**Classement : flux de validation correct mais narrowing non exprimé.** Après
le retour sur erreurs, établir explicitement le contrat non nul sur le chemin
`execute` (garde/assertion justifiée ou validation structurée), sans rendre
l'exécuteur facultatif au moment de l'appel.

### 3. Cadre de clôture facultatif (2)

- `src/context/fake_laboratory_existing_scheduler_closed_loop_smoke_0274.py`
  lit `recall.closed_frame.get(...)` pour `final_ref` et `synthesis_ref`
  alors que `closed_frame` est optionnel dans le résultat de rappel.
- Le code doit démontrer que la fermeture a effectivement produit un cadre
  avant de lire ses champs. Vérifier `recall.valid` plus loin dans le calcul
  de complétude ne protège pas les accès déjà effectués.

**Classement : risque de défaut comportemental réel, non reproduit dans la
baseline.** Priorité de correction élevée : traiter explicitement l'absence de
`closed_frame` comme un résultat invalide/incomplet avant toute lecture, en
préservant les diagnostics de fermeture et sans supposer qu'un résultat
invalide possède un cadre.

### 4. Contrat optionnel de réponse GitHub (1)

- `tools/publish_git_exchange_artifact.py` récupère `commit` via
  `write_result.get("commit")`. Le helper `_gh` est typé comme pouvant
  retourner `None` pour son chemin 404 autorisé, même si cet appel précis
  utilise le comportement par défaut qui lève sur 404.

**Classement : contrat de retour trop large / narrowing manquant ; défaut
runtime non établi pour cet appel.** Affiner le contrat selon
`allow_404`, ou vérifier explicitement le résultat avant accès.

### 5. Transform VisPy optionnel dans un chemin best-effort (2)

- `tools/visualize_cell_population_vispy.py` accède à
  `view.scene.transform.imap(event.pos)` dans deux traitements d'interaction.
  La transformation de scène peut être absente. Les accès sont déjà contenus
  dans un `try/except` qui abandonne le hit-test HUD ou le hover lorsque la
  conversion échoue ; le commentaire décrit précisément ce comportement
  best-effort.

**Classement : optionalité prise en charge par le fallback, pas défaut
comportemental confirmé.** Une garde explicite sur la transformation rendrait
le contrat plus lisible et éviterait de dépendre d'une exception pour le cas
normal d'absence. Ne pas supprimer le fallback qui protège le picking 3D.

### 6. Tests : assertions de présence manquantes ou fakes optionnels (16)

- `tests/context/test_scheduler_managed_db_api_sql_context_store_record_adapter_0260.py`
  (4) : la fabrique retourne un adaptateur optionnel parce que l'entrée store
  peut être absente ; les tests lui passent un store concret mais ne prouvent
  pas explicitement le résultat non nul avant d'utiliser
  `controlled_write` ou `schema_bootstrap_called`.
- `tests/context/test_context_engine.py` (2) : les tests accèdent à
  `scheduler.context_engine.collector` alors que le contrat Scheduler expose
  `context_engine` comme facultatif. Le setup fournit un intervalle de
  contexte, mais l'invariant doit être établi explicitement dans le test ou
  dans le contrat de construction.
- `tests/context/test_fake_laboratory_deliberation_composition_0274.py` (2) :
  les deux résultats `final_artifact` sont optionnels ; le test de
  déterminisme doit vérifier leur présence avant `to_mapping()`.
- `tests/context/test_github_project_v2_source_candidate_durable_consumer_0272.py`
  (1) : `context_ref` optionnel sur le record avant `startswith`.
- `tests/context/test_source_candidate_store.py` (1) : le chemin de rapport
  est optionnel dans la policy ; le test doit établir sa présence avant
  `read_text()`.
- `tests/inference/test_qdrant_sql_authority_scope_0271.py` (1) :
  `search_query` est initialisé à `None` dans le fake puis lu comme requête
  après l'appel de recherche ; assertion de présence manquante.
- `tests/kernel/test_event_and_dispatcher.py` (1) : `request.request` est
  optionnel ; le test doit vérifier la requête avant d'accéder à son timeout.
- `tests/rules/test_love_qdrant_live_analysis_projection_0287_rule.py` (1) :
  `result.payload` est optionnel ; le test doit établir sa présence avant
  l'assertion sur `sql_ref`.
- `tests/test_controlproxy_sizing_prepare.py` (2) : les champs
  `desired` et `active` sont optionnels dans les éléments de plan ; le test
  doit les vérifier avant de comparer leurs tailles.
- `tests/visualization/test_cell_lens_vispy_geometry.py` (1) : les données du
  fake visuel sont optionnelles ; vérifier qu'elles existent avant de lire
  `shape`.

**Classement : contrat de test insuffisamment affirmé, pas défaut de production
démontré.** Ajouter des assertions de présence explicites ; ne pas supprimer
l'optionalité des modèles de production uniquement pour satisfaire les tests.

### 7. Décision de cette tranche

- **Risque comportemental prioritaire :** accès à `recall.closed_frame`
  avant d'avoir établi sa présence.
- **Défauts de narrowing confirmés :** réévaluation des mêmes `Mapping.get`
  dans le frame GitHub, le plan prototype et l'installateur ProjectV2.
- **Contrats optionnels à clarifier :** exécuteurs Qdrant validés par liste
  d'erreurs, retour de `_gh`, transform VisPy best-effort.
- **Dette de tests :** assertions de présence manquantes sur dix fichiers ;
  préserver l'optionalité métier et expliciter les invariants dans les tests.
- Aucun code source, test ou configuration n'a été modifié pendant cette
  classification ; les corrections restent différées jusqu'à la fin du tri
  Pyright.
- `reportOptionalMemberAccess` : **première classification par familles
  réalisée ; revue individuelle des 44 sites non close**.


## G3.6 — `reportReturnType` (37) — première classification

La baseline Pyright contient **37 diagnostics** `reportReturnType`. La revue
les sépare en deux familles : **31 déclarations de Protocol dont le corps ne
contient qu'une docstring**, et **6 incompatibilités de type sur des valeurs
réellement retournées**. Aucun code source, test ou paramétrage n'a été modifié
pendant cette tranche.

### 1. Corps de méthodes Protocol réduits à une docstring (31)

Les déclarations suivantes annoncent un type de retour, mais leur corps ne fait
qu'exécuter une docstring. Pour Python, cela constitue un corps exécutable qui
retourne implicitement `None`, même si la méthode est uniquement un contrat
structurel et n'est pas appelée sur cette classe Protocol.

Les occurrences concernent notamment :

- les ports Scheduler et SQL/context : `context_revision_scheduler_execution_0287.py`,
  `fake_laboratory_closed_local_handoff_0274.py` ;
- les contrats de laboratoires et de spécialistes : 
  `deterministic_fake_laboratory_provider_0273.py`,
  `native_love_laboratory_first_specialist_0287.py`,
  `native_love_laboratory_second_specialist_0287.py`,
  `specialist_multitask_model_0287.py` ;
- les contrats de projection, historique et publication GitHub :
  `love_async_hybrid_retrieval_execution_0287.py`,
  `love_imported_actions_runtime_contract_0287.py`,
  `love_memory_evidence_liaison_synthesis_0287.py`,
  `love_specialist_live_projection_binding_0287.py`,
  `specialist_capability_growth_closed_loop_smoke_0285.py`,
  `specialist_capability_growth_durable_history_0285.py`,
  `specialist_capability_growth_projects_operator_authorized_adapter_0286.py`,
  `specialist_capability_growth_projects_publication_plan_0286.py`,
  `specialist_capability_growth_projects_review_projection_0286.py` ;
- les interfaces de pipelines et CLI E5 :
  `e5_cli.py`, `e5_corpus.py`, `e5_corpus_cli.py`,
  `e5_rank_cli.py`, `e5_ranker.py`, `e5_rebuild_cli.py`,
  `e5_tool_cli.py`.

**Classement : défaut de déclaration des contrats statiques confirmé, sans
preuve d'un défaut d'exécution des implémentations.** Les corps de Protocol
doivent exprimer explicitement leur caractère abstrait, normalement avec
`...` (y compris les propriétés de Protocol), plutôt que laisser une
docstring constituer tout le corps. Ne pas ajouter de retour fictif ni modifier
les implémentations concrètes pour masquer ces diagnostics. La correction
devra préserver les signatures, les types de retour et les docstrings utiles.

### 2. Incompatibilités sur des valeurs effectivement retournées (6)

- `src/observability/linux_process_collector.py:236` : le dictionnaire
  retourné peut contenir des valeurs `None`, alors que le type annoncé limite
  les valeurs à `int | str`. Il faut déterminer si l'absence est un état
  métier valide du snapshot processus ou si le parseur doit rejeter/normaliser
  ces champs ; ne pas élargir le type sans examiner les consommateurs.
- `tools/assemble_fetched_github_research_admissibility_0287.py:285` :
  invariance de `list` entre `list[dict[...]]` et
  `list[Mapping[str, Any]]`. Contrat de collection à préciser, sans cast.
- `tools/audit_architecture_docs_and_surfaces.py:355` : même famille
  d'invariance pour un dictionnaire retourné comme `dict[str, object]`.
  Préférer une structure concrète précisément typée ou une interface en
  lecture seule adaptée.
- `tools/run_love_actions_closed_loop_0287.py:674` : une fabrique dynamique
  est inférée comme retournant `object`, alors que le port attend un bail ou
  des ports runtime importés. La frontière de chargement doit valider et
  exposer le contrat réel, sans remplacer la fabrique par un registre parallèle.
- `tools/run_qdrant_real_closed_loop_smoke_0283.py:708` : le tuple de
  callbacks peut contenir `None`, contrairement au contrat de retour
  non-optionnel. Vérifier la garde qui sélectionne ces callbacks et établir
  explicitement leur présence avant le retour.
- `tools/visualize_cell_population_vispy.py:773` : un tuple de coordonnées
  de longueur indéterminée est retourné là où le contrat attend exactement
  trois coordonnées. Le calcul géométrique doit garantir et typer la dimension
  3 au point de construction.

**Classement : écarts de contrat de retour confirmés statiquement ; défauts
runtime non démontrés par le rapport seul.** Les cas Linux process et Qdrant
méritent une vérification comportementale prioritaire, car l'optionalité
pourrait traverser une frontière consommée. Les cas de collections relèvent
d'abord de la précision des types et de leur variance.

### 3. Décision de cette tranche

- Les 31 déclarations Protocol sont une famille homogène : rendre explicite
  le corps abstrait avec `...`, sans toucher à l'orchestration ou aux
  implémentations concrètes.
- Les 6 retours concrets restent à vérifier individuellement contre leurs
  consommateurs et leurs chemins de validation.
- Aucun défaut de comportement n'est déclaré confirmé à partir de ces
  diagnostics seuls.
- Aucun code source, test ou configuration n'a été modifié ; les corrections
  restent différées jusqu'à la fin du tri Pyright.
- `reportReturnType` : **première classification réalisée ; vérification
  comportementale et revue des 6 retours concrets encore ouvertes**.


## G3.7 — `reportOptionalSubscript` (27) — première classification

La baseline Pyright contient **27 diagnostics** `reportOptionalSubscript`.
Les 27 occurrences sont dans des tests ; aucune ne pointe directement vers
`src/`. Plusieurs expressions déclenchent en parallèle des diagnostics
`reportIndexIssue`, `reportArgumentType` ou `reportCallIssue` : elles
doivent être traitées comme un même problème de contrat de données, et non
comptées comme des défauts distincts.

### 1. Sérialisations de candidats et résultats de consommation (11)

- `tests/context/test_github_project_v2_source_candidate_durable_consumer_0272.py`
  (4) : les assertions accèdent à des champs de mapping et à des références
  optionnelles produites par `to_mapping()`/les résultats du consommateur.
  Le test doit établir le schéma et la présence du champ avant de l'indexer ;
  une valeur métier facultative ne doit pas être supposée présente parce que
  le scénario nominal l'attend.
- `tests/context/test_source_candidate.py` (6) : les assertions traversent
  le dictionnaire JSON imbriqué renvoyé par `to_json_dict()`. Le type
  `dict[str, object]` efface les types des objets imbriqués et des champs
  optionnels (notamment la décision). Le contrat de sérialisation doit être
  précisé ou les valeurs vérifiées/narrowées à chaque frontière.
- `tests/context/test_source_candidate_github_adapter.py` (1) :
  l'assertion traverse le mapping sérialisé du dry-run et de son plan ; même
  dette de schéma imbriqué, limitée au test.

**Classement : dette de typage et d'assertions des tests.** Aucun défaut
d'exécution n'est démontré. Préférer un schéma de sortie précis ou des
assertions explicites avant accès ; ne pas retirer l'optionalité des modèles
métier uniquement pour satisfaire Pyright.

### 2. Payloads de fakes externes optionnels (3)

- `tests/context/test_projects_bundle_views_and_copilot_projection_0284.py`
  (1) : le fake de transport REST accepte `payload=None`, mais certaines
  branches de test le traitent comme un mapping. Le test doit établir que le
  payload existe et possède la forme attendue avant de le parcourir.
- `tests/rules/test_start_clean_github_research_cycle_0287_rule.py` (1) :
  `stdin_payload` est optionnel dans le fake de commande, alors que le
  scénario de création d'issue indexe ses champs. Le scénario doit vérifier
  sa présence et sa structure avant les assertions.
- `tests/tools/test_execute_prototype_live_execution_0218.py` (1) :
  le fake HTTP conserve le point Qdrant dans un attribut de classe optionnel,
  puis le handler de recherche l'indexe sans garde. Il faut traiter
  explicitement l'absence de point (réponse d'erreur ou assertion de
  précondition) avant de lire `id` et `payload`.

**Classement : contrats de fakes insuffisamment affirmés.** Le cas du point
Qdrant peut masquer un ordre d'appel incorrect dans le test ; il faut conserver
un comportement explicite si la recherche survient avant l'upsert.

### 3. Mapping JSON du bus de visualisation (9)

- `tests/runtime/test_bus_visualization_adapter.py` (9) : les tests
  indexent `mapping["events"][i]["event_type"]` et
  `mapping["events"][i]["has_payload"]`. Le mapping est exposé via une
  valeur JSON récursive dont les éléments peuvent être scalaires ou `None` ;
  Pyright ne peut donc pas déduire que `events` est une liste de mappings et
  que chaque entrée est présente.

**Classement : contrat de sérialisation trop générique, déjà recoupé par
G3.3 (`reportIndexIssue`).** La correction devra typer le schéma de sortie
ou valider/narrower chaque niveau ; ne pas remplacer le type JSON récursif
par des casts non vérifiés. Les neuf diagnostics de cette famille ne
constituent pas neuf défauts runtime indépendants.

### 4. Données de géométrie VisPy dans un fake (2)

- `tests/visualization/test_cell_lens_vispy_geometry.py` (2) : le fake
  initialise `kwargs` à `None`, puis le test lit ses clés après
  `set_data()`. Le test prouve la présence de `data`, mais pas celle de
  `kwargs`. Ajouter une assertion/narrowing sur l'état du fake ou typer son
  état de manière cohérente avec l'initialisation et l'affectation.

**Classement : contrat de fake incomplet**, sans défaut de la géométrie de
production démontré.

### 5. Décision de cette tranche

- Les 27 diagnostics sont confinés aux tests ; aucun défaut de production
  n'est confirmé par cette règle seule.
- Les familles prioritaires sont les mappings JSON imbriqués (candidats et
  adaptateur EventBus), puis les fakes REST/HTTP dont les payloads ou points
  sont facultatifs.
- Les cas du bus de visualisation recoupent G3.3 et devront être résolus avec
  un contrat JSON précis commun, sans correction locale contradictoire.
- Aucun code source, test ou configuration n'a été modifié pendant cette
  classification ; les corrections restent différées jusqu'à la fin du tri
  Pyright.
- `reportOptionalSubscript` : **première classification réalisée ; revue
  comportementale des préconditions de fakes encore ouverte**.


## G3.8 — `reportGeneralTypeIssues` (22) — classification

La baseline contient **22 diagnostics** `reportGeneralTypeIssues`, répartis
entre contrats asynchrones trop larges, valeurs optionnelles non validées,
Protocol incomplet et frontières dynamiques. Cette règle agrège des erreurs
de nature différente : elle ne doit pas être corrigée par une stratégie
uniforme de casts ou d'élargissement des types.

### 1. Contrats asynchrones déclarés comme `object` (6)

- `src/context/git_exchange_server_processor.py` (3) : les appels
  `asyncio.to_thread`/les fonctions injectées sont vus comme renvoyant
  `object`, puis awaités. Les trois diagnostics concernent des appels
  dont le contrat callable perd le type awaitable.
- `src/context/github_research_love_externally_managed_runtime_0287.py`
  (2) : mêmes problèmes de contrat autour d'opérations asynchrones et de
  callbacks injectés.
- `src/context/love_openvino_e5_async_query_adapter_0287.py` (1) :
  l'adaptateur attend une opération dont l'annotation disponible est trop
  générale.

**Classement : défaut de précision des ports/callbacks injectés à confirmer
contre leurs implémentations réelles.** Les annotations doivent exprimer
`Awaitable[T]` ou `Coroutine[..., T]` lorsque l'appel est effectivement
asynchrone ; si l'API accepte volontairement sync et async, la normalisation
doit être explicite. Ne pas ajouter de `await` ou de `to_thread` sur la
seule base d'un diagnostic.

### 2. Valeurs optionnelles ou données dynamiques aux frontières (6)

- `src/context/github_controlled_advisory_issue_publication_0281.py` (1) :
  une valeur `Any | None` est convertie en flottant sans preuve qu'elle
  existe ; validation métier préalable nécessaire.
- `src/context/github_project_v2_source_candidate_vector_projection_0272.py`
  (1) : le store SQL peut être `None` alors qu'un chemin d'exécution exige
  `ExistingSqlContextStoreReader`. Le prérequis doit être validé avant
  l'appel, sans fabriquer un store de remplacement.
- `src/context/human_readable_artifact_identity_0287.py` (1) :
  une valeur `object` est parcourue comme séquence ; le contrat de
  configuration doit vérifier qu'il s'agit bien d'une collection itérable
  de chaînes.
- `src/observability/linux_hardware_collector.py` (2) :
  le snapshot public est un mapping `str, object`, mais
  `to_cell_states()` consomme les sous-structures comme des mappings
  obligatoires. La méthode doit valider/narrower le schéma produit par
  `snapshot()`, y compris l'état « pas encore collecté ».
- `tests/context/test_hybrid_retrieval_sql_rehydration_0287.py` (1) :
  donnée de test issue d'un mapping opaque ; vérifier la forme réelle avant
  conversion/itération.

**Classement : frontières insuffisamment validées ou schémas trop opaques.**
Le cas matériel du collecteur mérite une vérification comportementale
spécifique : son snapshot « unavailable » n'a pas la même forme que le
snapshot après collecte.

### 3. Protocol et tuple de cardinalité incorrects (2)

- `src/context/love_async_hybrid_retrieval_execution_0287.py` (1) :
  `AsyncDenseQueryEmbedder.embed_query` est déclaré dans un Protocol avec
  un corps docstring sans corps abstrait explicite ; Pyright signale qu'un
  retour `DenseQueryEmbedding` n'est pas garanti. Le protocole doit utiliser
  une déclaration abstraite (`...`) et conserver le type de retour attendu.
- `src/context/github_project_v2_parent_sub_ticket_mutation_plan_0282.py`
  (1) : un accès à l'index 0 est appliqué à une valeur typée `tuple[()]`,
  donc à un tuple statiquement vide. Contrairement à un simple mapping
  dynamique, cette cardinalité est explicitement contradictoire et doit être
  résolue en examinant le contrat de la collection source.

### 4. Contrat SQL dynamique (2)

- `src/context/love_postgresql_authority_binding_0287.py` (2) :
  la connexion et/ou son curseur sont typés `object`, alors que
  `_prepare_postgresql_schema()` appelle `cursor.execute()`. Le code
  valide déjà dynamiquement certaines capacités (`cursor`, `commit`,
  `close`) ; le port SQL doit représenter les opérations effectivement
  requises, sans prétendre qu'un objet arbitraire les expose.

### 5. Diagnostics de tests et outils (6)

Les occurrences restantes touchent les tests d'inférence, de dispatcher,
de collecte matérielle, de rappel LOVE/Qdrant et les outils d'audit/smoke.
Elles relèvent principalement de fakes dont les Protocols ne décrivent pas
la signature réelle, de fixtures optionnelles ou de mappings JSON dont le
schéma est perdu. Les outils doivent toutefois conserver leurs validations
d'entrée : un plan JSON externe reste non fiable et ne doit pas être casté
directement vers un type métier.

### 6. Décision de cette tranche

- Les 22 diagnostics ne sont pas 22 défauts runtime distincts.
- Les risques à traiter en priorité sont le tuple statiquement vide,
  l'optionalité du store SQL, le snapshot initial du collecteur matériel,
  et les ports async/SQL insuffisamment décrits.
- Le diagnostic du Protocol async est une dette de déclaration du contrat,
  pas une raison de rendre le résultat métier optionnel.
- Les tests et outils doivent être alignés sur les contrats de production,
  sans affaiblir les vérifications de données externes.
- Aucun code source, test ou configuration n'a été modifié dans cette tranche.
- La classification G3.8 est enregistrée ; les vérifications comportementales
  des frontières dynamiques restent ouvertes avant toute correction.


## G3.9 — `reportOperatorIssue` (16) — première classification

La baseline contient **16 diagnostics** `reportOperatorIssue`. Ils concernent
des opérations arithmétiques sur des valeurs optionnelles ou insuffisamment
narrowées, et des tests qui appliquent les opérateurs d'appartenance à des
valeurs déclarées `object`. Les diagnostics voisins d'autres règles ne sont
pas recomptés dans cette tranche.

### 1. Invariants numériques optionnels du contrat matériel (2)

- `src/contracts/hardware.py:247,249` : `capacity`, `reserved` et
  `available` sont déclarés `int | None`. Le constructeur accepte
  explicitement le cas où les trois sont inconnus et rejette celui où seule
  une partie est connue ; après ces gardes, il vérifie les relations
  numériques. L'invariant runtime est donc présent, mais Pyright ne déduit
  pas que les trois attributs sont simultanément non-None à partir des
  contrôles effectués sur le tuple.

**Classement : défaut de narrowing statique confirmé, pas défaut runtime
démontré.** La correction devra établir explicitement les trois valeurs
localement après validation, sans affaiblir l'invariant métier.

### 2. Valeur CPU issue du parseur / compteur de processus (1)

- `src/observability/linux_process_collector.py:130` : `cpu_ticks` est
  inféré comme `int | str`, alors que le calcul du delta CPU soustrait deux
  compteurs. Le parseur de `/proc` produit un mapping hétérogène ; la
  frontière qui extrait les champs numériques doit garantir et typer leur
  nature entière avant le calcul. Le diagnostic associé sur l'affectation
  du tuple historique confirme que le type du compteur se propage aussi
  dans l'état précédent.

**Classement : contrat de parsing trop large avec risque réel à la frontière.**
Vérifier la validation du champ `cpu_ticks` et de son type avant de décider
si le problème est seulement l'annotation du parseur ou une donnée invalide
qui pourrait atteindre le calcul.

### 3. Date optionnelle dans la visualisation (1)

- `tools/visualize_cell_population_vispy.py:2036` : une date issue de
  `_journal_datetime()` est soustraite à une autre date alors que le résultat
  du parseur peut être `None`. La condition appelle le parseur pour vérifier
  le résultat, puis l'expression le rappelle ; Pyright ne conserve pas le
  narrowing entre deux appels. Capturer la date une seule fois dans une
  variable locale et utiliser cette valeur validée évitera aussi une
  réévaluation inutile.

**Classement : défaut de narrowing par réévaluation confirmé ; risque runtime
faible mais le chemin doit rester protégé contre les dates invalides.**

### 4. Opérateurs d'appartenance sur des valeurs `object` dans les tests (12)

Les diagnostics restants se concentrent sur des tests de contrats contextuels,
de projections Qdrant, de rapports de source candidate, de routes Scheduler
et d'audits EventBus. Les assertions utilisent `in` ou `not in` pour
rechercher des clés ou des fragments dans une valeur exposée comme `object`.
Le test connaît la forme attendue, mais son type de retour ou son fixture
n'expose pas le contrat textuel ou mapping nécessaire à l'opérateur.

**Classement : dette de typage des tests / schéma de sortie insuffisamment
précis, sans défaut de production établi.** Chaque test doit vérifier la
forme attendue (`str`, mapping ou séquence selon le cas) avant l'opération,
ou consommer un contrat de sortie précisément typé. Ne pas convertir
aveuglément les valeurs externes avec `cast`.

### 5. Décision de cette tranche

- Les deux diagnostics du contrat matériel sont protégés par un invariant
  runtime existant ; leur correction relève du narrowing explicite.
- Le compteur CPU du collecteur Linux est le point de frontière à examiner
  en priorité : le type numérique doit être établi avant soustraction et
  mémorisation.
- La date de la Cell Lens doit être capturée une seule fois après parsing.
- Les tests doivent exprimer le type réel des rapports et payloads avant
  d'utiliser `in` / `not in`.
- Aucun code source, test ou configuration n'a été modifié pendant cette
  classification ; les corrections restent différées jusqu'à la fin du tri
  Pyright.
- `reportOperatorIssue` : **première classification par familles réalisée ;
  validation du parseur CPU et revue individuelle des 16 sites encore
  ouvertes**.


## G3.10 — `reportMissingImports` (16) — classification

La baseline contient **16 diagnostics** `reportMissingImports`, tous dans
des fichiers de tests sous `tests/tools/`. L'inspection des imports et de
l'arborescence de la branche montre que les modules ciblés sont présents :
**15 modules sont dans `tools/` et un module est dans
`templates/github/projects-repository/scripts/`**. Aucun des 16 cas ne
correspond, sur cette branche, à un fichier importé absent du dépôt.

### 1. Modules d'outillage (15)

Les imports concernés couvrent :
- les profils de lancement et serveurs Cell Lens (profils desktop/local,
  vues navigateur et flux SSE) ;
- les utilitaires de nettoyage IA locale et d'orchestration Aider ;
- les sept CLI SourceCandidate (index d'artefacts, bundle, journal d'audit,
  replay local, synthèse opérateur, rapport de clôture et contrat de handoff) ;
- le visualiseur Cell Lens VisPy.

Les tests concernés insèrent explicitement le répertoire `tools/` dans
`sys.path` avant l'import. Ce mécanisme est pertinent à l'exécution Python,
mais Pyright ne déduit pas de manière générale les chemins d'import depuis
une mutation dynamique de `sys.path`.

**Classement : résolution statique des chemins incomplète, pas module absent.**
Le contrat de résolution Pyright doit déclarer le répertoire `tools`
comme chemin d'import supplémentaire, ou les tests doivent importer via un
chemin de paquet stable si la structure du projet le permet.

### 2. Module du template GitHub Projects (1)

- `tests/tools/test_projects_bundle_readiness_0287_r7_r15_r2_r2.py`
  ajoute explicitement
  `templates/github/projects-repository/scripts/` à `sys.path`, puis
  importe `projects_bundle_readiness_contract`.
- Le module existe bien dans ce répertoire, à côté du script CLI qui
  l'utilise.

**Classement : même défaut de visibilité statique**, pour un second chemin
d'import qui doit être déclaré à Pyright. Ce n'est pas un import cassé à
l'exécution établi par la baseline.

### 3. Configuration et décision

- Aucun `pyrightconfig.json` ni `pyproject.toml` n'existe à la racine
  de la branche examinée ; la baseline ne bénéficie donc pas d'une
  configuration de chemins explicite à cet emplacement.
- La correction ultérieure devra rendre les deux racines visibles à Pyright
  (`tools` et `templates/github/projects-repository/scripts`) dans la
  configuration réellement utilisée pour l'audit, sans ajouter de
  contournement local dans les tests.
- La résolution devra être vérifiée par un nouveau passage Pyright avec
  exactement la configuration retenue ; cette vérification n'a pas été
  exécutée pendant la classification.

Aucun code source, test ou fichier de configuration n'a été modifié.**Les 16 diagnostics sont classés comme défaut de configuration/résolution
statique ; aucun module manquant réel n'a été confirmé.** La revue individuelle
des 16 imports est couverte par la vérification d'existence et de chemin
ci-dessus, sous réserve de la validation Pyright après correction.

## G3.11 — `reportIncompatibleMethodOverride` (13) — classification
La baseline contient **13 diagnostics** `reportIncompatibleMethodOverride`.
Le groupe dominant concerne les implémentations de `Component.tick`, dont
les signatures ne correspondent pas au contrat abstrait déclaré dans
`src/contracts/component.py`.
### 1. Contrat async-generator de `Component.tick`

Le contrat de base est actuellement écrit :

```python
async def tick(self) -> AsyncGenerator[Event, Any]:    ...
```

Une fonction `async def` annotée `AsyncGenerator` produit en réalité un
coroutine dont le résultat est un générateur asynchrone. Les implémentations
des composants, elles, utilisent `async def` avec `yield` et produisentdirectement un `AsyncGenerator`. Pyright signale donc une incompatibilité
de retour lors de la redéfinition.

Le comportement attendu dans le code est bien celui d'un générateur
asynchrone consommé par `ComponentProxy` (notamment via
`__anext__` / `asend`). La signature de base devrait donc être une
méthode ordinaire annotée `def tick(...) -> AsyncGenerator[Event, Any]`,
avec son corps abstrait, et non une coroutine qui retourne un générateur.

Les diagnostics se retrouvent dans les composants et fakes de plusieurs
domaines : `src/experts/dummy.py`, les tests contextuels et d'inférence,
le test de politique Scheduler, la télémétrie et les nombreux composants
de `tests/runtime/test_component_proxy.py`. Ils partagent une même cause
contractuelle ; il ne faut pas corriger chaque override séparément.

**Classement : défaut confirmé du contrat abstrait de production**, avec
propagation aux implémentations et fakes. La correction devra aligner
l'interface et vérifier le cycle complet `yield` / `asend`, l'arrêt,
l'annulation et les erreurs dans `ComponentProxy`.

### 2. Portée et limites de la classification

Les diagnostics de cette règle doivent rester distincts des erreurs
voisines de la baseline, notamment les incompatibilités de fakes E5 ou les
accès d'attributs dans les tests : ils relèvent d'autres règles Pyright et
ne sont pas comptés ici.

La correction du contrat `tick` devra être suivie d'une revue de toutes
les implémentations de `Component`, y compris celles hors des fichiers
cités ci-dessus, afin d'éviter qu'un composant conserve une signature
coroutine incompatible ou un faux générateur.

### 3. Décision de cette tranche

- Le défaut central est localisé dans `src/contracts/component.py` :
  `tick` est un générateur asynchrone, pas une coroutine qui renvoie un
  générateur.
- Les overrides des composants et des fakes sont principalement des
  conséquences de cette déclaration de base incorrecte.
- La correction doit être centralisée dans le contrat, puis validée par
  les tests de proxy et de cycle de vie ; aucun cast ni élargissement de
  type n'est justifié.
- Aucun code source, test ou fichier de configuration n'a été modifié
  pendant cette classification.
- La revue exhaustive des 13 sites et la validation comportementale
  restent à effectuer avant de fermer définitivement cette règle.

## G3.12 — `reportAssignmentType` (4) — classification

La baseline contient **4 diagnostics** `reportAssignmentType`. Ils couvrent
deux contrats de données (tuple de cardinalité fixe et attribut de Protocol),
un test négatif qui affecte volontairement une valeur invalide, et une
annotation trop large d'adresse socket dans un test local.

### 1. Résultat de readiness PostgreSQL : tuple de cardinalité variable (1)

- `src/context/love_manual_runtime_readiness_0287.py:186` construit
  `values` avec `tuple(output.split("|")) if output else ()`, puis vérifie
  que sa longueur vaut quatre avant de décomposer les valeurs.
- La validation runtime existe déjà ; le type statique reste toutefois
  `tuple[str, ...] | tuple[()]` et ne devient pas un tuple de quatre éléments
  par le seul test de longueur.

**Classement : défaut de narrowing statique confirmé, pas défaut runtime
démontré.** Après la vérification, il faudra matérialiser explicitement le
tuple de quatre chaînes ou valider les quatre champs sans assertion non
justifiée. Le cas vide doit rester traité comme une réponse invalide.

### 2. Protocol TextTokenizer et fake immuable (1)

- `tests/inference/test_openvino_tokenizer_contract.py:142` affecte
  `FakeTokenizer()` à `TextTokenizer`.
- `FakeTokenizer` est une dataclass gelée ; le Protocol expose actuellement
  `name: str` comme attribut inscriptible. Pyright considère donc que le
  fake ne respecte pas le contrat mutable.

**Classement : contrat Protocol trop exigeant/inadapté à un nom en lecture
seule.** Le registre ne fait que lire `name` ; une propriété read-only dans
le Protocol décrit mieux l'usage réel et permet à une implémentation
immuable de satisfaire le contrat. Aucun défaut runtime n'est établi.

### 3. Référence invalide de handler dans un test négatif (1)

- `tests/rules/test_scheduler_handler_contract_0287_r16_r26_r1_rule.py:175`
  affecte volontairement `123` à `HANDLER_REF`, dans une classe déclarée
  à l'intérieur d'un `pytest.raises(TypeError)`.
- Cette valeur incorrecte est précisément l'entrée qui vérifie que la
  métaclasse refuse une référence de handler non textuelle.

**Classement : diagnostic attendu dans un test négatif**, à conserver.
Ne pas remplacer la valeur par une chaîne ni masquer l'erreur de typage :
le test doit continuer à exercer le rejet runtime de la déclaration invalide.

### 4. Adresse de serveur HTTP locale IPv4/IPv6 (1)

- `tests/tools/test_execute_prototype_live_execution_0218.py:75`
  décompose `HTTPServer.server_address` en `host, port`.
- Les stubs de socket exposent une union IPv4/IPv6 ; une adresse IPv6
  comporte davantage de champs. Le serveur du test est explicitement lié à
  `127.0.0.1`, donc le scénario construit est IPv4 et utilise bien les deux
  champs attendus.

**Classement : narrowing de test manquant face à une API réseau générique.**
La correction devra établir le cas IPv4 à partir du type/la forme réellement
retourné, sans supposer que toutes les adresses socket sont des paires.

### 5. Décision de cette tranche

- Deux diagnostics relèvent d'un contrat statique à préciser : le tuple
  validé de readiness et l'attribut read-only du Protocol tokenizer.
- Le diagnostic sur `HANDLER_REF = 123` est intentionnel et doit rester
  dans le test négatif.
- Le test HTTP doit exprimer explicitement sa contrainte IPv4 au lieu de
  traiter l'union IPv4/IPv6 comme une paire universelle.
- Aucun code source, test ou fichier de configuration n'a été modifié.
- Cette classification est une première passe ; les validations de
  comportement restent à exécuter pendant la phase de corrections.


## G3.13 — `reportOptionalIterable` (2) — classification

La baseline contient **2 diagnostics** `reportOptionalIterable`, tous deux
dans des outils de planification/audit qui sélectionnent une surface à partir
d'un mapping JSON.

### 1. Sélection de surface dans le plan de rappel contextuel (1)

- `tools/plan_context_recall_integration.py`, dans `_select_surface()` :
  la seconde passe récupère `matched_tokens` avec un appel à
  `surface.get()` dans la condition, puis rappelle `surface.get()` pour
  construire la liste. Pyright ne peut pas conserver le narrowing entre ces
  deux lectures et considère que la valeur utilisée par la compréhension
  peut être `None`.
- La première passe vérifie déjà explicitement que `matched_tokens` est une
  liste. La seconde passe doit appliquer le même principe en capturant la
  valeur une seule fois avant le test et la conversion.

**Classement : perte de narrowing par réévaluation d'un accès Mapping.**
Avec les dictionnaires issus du JSON attendu, aucune défaillance runtime
n'est établie ; la correction doit néanmoins conserver une validation
explicite du type au lieu de supposer que la valeur est itérable.

### 2. Sélection de surface dans le plan de projection SQL/Qdrant (1)

- `tools/plan_sql_qdrant_projection.py`, dans `_select_surface()` :
  la seconde passe reproduit le même motif : test de
  `surface.get("matched_tokens")`, puis nouvel accès au même champ dans
  la compréhension de liste. Le diagnostic porte sur cette valeur
  potentiellement optionnelle.
- La fonction rejette déjà les entrées `surfaces` qui ne sont pas une
  liste et ignore les éléments qui ne sont pas des mappings. Le point
  restant est le narrowing de la valeur imbriquée.

**Classement : même défaut de narrowing statique**, dans un outil distinct
mais avec une cause identique. Il ne justifie ni cast non vérifié ni
élargissement du type de sortie.

### 3. Décision de cette tranche

- Les deux diagnostics partagent le même motif de double lecture de
  `matched_tokens` dans la passe de repli.
- La correction ultérieure devra capturer une seule fois la valeur,
  vérifier `isinstance(tokens, list)`, puis construire la liste à partir
  de cette valeur validée (ou d'une liste vide).
- Les gardes déjà présentes sur `surfaces` et sur chaque élément doivent
  être conservées.
- Aucun code source, test ou fichier de configuration n'a été modifié.
- Cette classification ne constitue pas une validation comportementale ;
  les chemins d'entrée JSON devront être couverts lors des corrections.


## G3.14 — `reportUndefinedVariable` (2) — défauts confirmés

La baseline contient **2 diagnostics** `reportUndefinedVariable`. Contrairement
à plusieurs familles précédentes de narrowing, les deux références examinées
sont réellement non définies dans les fichiers de la branche.

### 1. Mauvais nom de variable dans le format shell (1)

- `tools/run_local_vector_indexing_live_smoke.py:493` parcourt
  `active_plan.commands` dans la branche `--format shell`.
- La fonction construit le plan dans la variable locale `plan` et utilise
  déjà `plan` pour le rendu Markdown ainsi que pour l'exécution.
- Aucun `active_plan` n'est défini dans cette portée.

**Classement : défaut fonctionnel confirmé.** Le chemin de sortie shell
provoque une référence à un nom inexistant au lieu d'afficher les commandes
du plan construit. La correction devra utiliser la variable réellement
construite et ajouter une régression ciblant explicitement
`--format shell`.

### 2. Fonction de hachage absente dans la géométrie des satellites (1)

- `tools/visualize_cell_population_vispy.py:412` appelle
  `_unit_hash(point.cell_id + ":" + target)` pour déterminer l'angle et le
  rayon d'un satellite de processus.
- La recherche dans le fichier complet ne trouve aucune définition ni aucun
  import de `_unit_hash` : l'appel est la seule occurrence.
- Le chemin concerne le placement des satellites de processus liés à un
  composant ; il n'est pas nécessairement parcouru dans les scènes sans
  ce type de liaison.

**Classement : défaut fonctionnel confirmé sur le chemin de placement des
satellites.** Lorsque ce chemin est atteint, le nom non défini provoque un
`NameError`. La correction devra rétablir une fonction déterministe cohérente
avec le placement géométrique attendu, puis couvrir le cas par un test de
liaison processus-composant. Il ne faut pas remplacer arbitrairement le
calcul par une valeur aléatoire ni supprimer le chemin.

### 3. Décision de cette tranche

- Les deux diagnostics sont de véritables références non définies, pas des
  faux positifs de stubs ou de chemins d'import.
- Le premier est un mauvais identifiant local dans la branche shell du CLI.
- Le second est un helper géométrique absent du module, appelé par la
  construction des satellites.
- Ces deux défauts doivent être prioritaires dans le plan de correction,
  avec un test de sortie shell et un test de géométrie déterministe.
- Aucun code source, test ou fichier de configuration n'a été modifié pendant
  cette classification.
- La revue des deux diagnostics est ciblée et leurs causes sont confirmées ;
  les corrections et leurs validations restent à effectuer.


## G4 — Consolidation de la baseline Pyright et stratégie de correction

La baseline Pyright de référence reste celle de G3 : **1 450 erreurs et 1 avertissement**, répartis sur **337 fichiers** (1791 fichiers analysés), avec Pyright 1.1.414 et Python 3.14.7. Les 14 règles représentées dans cette baseline totalisent bien les 1 450 erreurs :

| Règle | Diagnostics |
|---|---:|
| `reportArgumentType` | 850 |
| `reportAttributeAccessIssue` | 185 |
| `reportIndexIssue` | 170 |
| `reportCallIssue` | 62 |
| `reportOptionalMemberAccess` | 44 |
| `reportReturnType` | 37 |
| `reportOptionalSubscript` | 27 |
| `reportGeneralTypeIssues` | 22 |
| `reportOperatorIssue` | 16 |
| `reportMissingImports` | 16 |
| `reportIncompatibleMethodOverride` | 13 |
| `reportAssignmentType` | 4 |
| `reportOptionalIterable` | 2 |
| `reportUndefinedVariable` | 2 |
| **Total** | **1 450** |

Cette consolidation ne transforme pas les classifications G3 en revue exhaustive de chaque occurrence. Les tranches G3.1 à G3.14 ont été documentées par familles et par règles ; plusieurs indiquent explicitement que la revue individuelle ou la validation comportementale reste ouverte. En particulier, les groupes `reportArgumentType`, `reportAttributeAccessIssue`, `reportIndexIssue`, `reportCallIssue`, `reportGeneralTypeIssues` et `reportOperatorIssue` nécessitent encore des vérifications ciblées avant correction.

### 1. Défauts de contrat ou de comportement déjà confirmés

Les points suivants sont suffisamment étayés pour entrer dans le plan de correction, avec des tests de régression adaptés :

- **Contrat de générateur asynchrone `Component.tick`** : `src/contracts/component.py` déclare une coroutine retournant un `AsyncGenerator`, alors que les composants et `ComponentProxy` utilisent un générateur asynchrone direct. La signature de base est incohérente avec le protocole réellement consommé.
- **Port EventBus incomplet** : `_EventBusObserverPort` dans `cell_lens_linux_runtime_observer.py` ne déclare pas `publish`, alors que des consommateurs/collecteurs qui reçoivent ce port publient sur l'EventBus canonique. Il faut réaligner le Protocol sur les opérations effectivement requises, sans créer un second transport.
- **Référence locale inexistante dans le CLI shell** : `tools/run_local_vector_indexing_live_smoke.py` utilise `active_plan` dans le rendu shell alors que le plan local construit est `plan`. Le chemin peut lever `NameError`.
- **Helper géométrique absent** : `tools/visualize_cell_population_vispy.py` appelle `_unit_hash` pour positionner les satellites de processus sans définition ni import correspondant. Le chemin concerné peut lever `NameError`.
- **Incompatibilité test/API autour de `operational_interval`** : le test de producteur matériel tente de construire le Scheduler avec cet argument, que son API actuelle n'accepte pas. Cela confirme une incohérence entre le test et l'API exposée ; l'intention de collecte périodique doit être clarifiée et raccordée sous l'autorité du Scheduler, sans déduire de ce seul diagnostic que le collecteur lui-même est défectueux.

Ces constats ne signifient pas que leurs corrections ont été appliquées : aucun code source, test ou configuration n'a été modifié pendant les tranches de classification G3.

### 2. Contrats et frontières à réaligner ou à vérifier

Les familles suivantes révèlent des contrats incomplets, trop étroits ou insuffisamment validés. Elles ne doivent pas être converties automatiquement en défauts d'exécution :

- Protocols de composition Scheduler/runtime trop étroits par rapport aux dépendances réellement injectées (`CanonicalSchedulerProcess`, `ExternallyManagedResearchRuntime`) ; contrat du fournisseur de snapshots d'état des composants encore dynamique.
- Union `DataHandle | RouteMessage` et autres objets de frontière exposés comme `object` : déterminer le discriminant et le contrat réel avant d'accéder aux attributs.
- `SourceCandidate` accepte et normalise `Path | str`, mais conserve une annotation d'entrée plus large après normalisation ; décider si l'interface doit décrire l'entrée ou l'état normalisé.
- Résultats SQL, lignes et colonnes dynamiques : typer explicitement les valeurs extraites et les conversions, notamment les identifiants attendus entiers.
- Compteurs CPU du collecteur Linux : `cpu_ticks` est inféré `int | str` avant soustraction. La validation effective du champ issu de `/proc` doit être vérifiée avant de classer ce point comme défaut runtime.
- Snapshot matériel initial et contrats asynchrones signalés par G3.8 : vérifier les chemins de valeur optionnelle et le type awaitable réel ; la classification de cette tranche n'est pas une preuve de défaut d'exécution.
- Accès à `closed_frame` dans le smoke test du laboratoire : vérifier l'ordre des gardes et ajouter un cas de cadre absent avant de décider de la correction.

### 3. Dette de typage des données dynamiques, tests et stubs

Une part importante de la baseline concerne des contrats statiques trop génériques plutôt qu'une anomalie de comportement démontrée :

- Structures JSON imbriquées, `Mapping[str, object]`, `JsonValue` et rapports d'audit indexés sans validation de leur forme ; privilégier des schémas explicites (TypedDict ou types récursifs appropriés) et du narrowing runtime.
- Fakes et fixtures de tests qui exposent `object`, des signatures callable différentes des Protocols, des attributs mutables incompatibles avec des objets gelés, ou des états optionnels non établis.
- APIs VisPy/NumPy et stubs externes : les paramètres `parent`, les objets caméra, les emitters, les formes et les dtypes doivent être confrontés à la version réellement installée avant de modifier les appels. Ne pas supprimer un paramètre uniquement parce qu'un stub est incomplet.
- Imports dynamiques des outils : les modules existent, mais Pyright ne connaît pas les chemins ajoutés à `sys.path` à l'exécution. Les chemins `tools` et `templates/github/projects-repository/scripts` devront être déclarés dans la configuration effective, puis la résolution devra être mesurée.
- Plusieurs diagnostics d'affectation, d'itération et d'accès optionnel dans les tests sont des préconditions insuffisamment exprimées ou des tests négatifs intentionnels. Les entrées invalides exercées sous `pytest.raises` doivent rester invalides.

### 4. Ordre de correction et critères de sortie

L'ordre de traitement retenu est le suivant :

1. **Revue ciblée des défauts confirmés** : `Component.tick`, port EventBus, deux noms non définis, puis incompatibilité Scheduler/test sur l'intervalle de collecte. Définir pour chacun un test de régression qui démontre le comportement attendu.
2. **Revue des frontières à risque** : parsing CPU, snapshot matériel initial, `closed_frame`, Protocols de composition et contrats SQL. Ne corriger qu'après avoir établi les invariants runtime et les propriétaires des opérations.
3. **Réparation des contrats de données et des fakes** : schémas JSON, signatures, Protocols, valeurs optionnelles et fixtures. Éviter les `cast` non justifiés, les unions élargies pour faire taire Pyright et les annotations `Any` de contournement.
4. **Résolution de configuration et vérification des stubs** : déclarer les chemins d'import requis ; confronter les signatures VisPy/NumPy aux dépendances réelles.
5. **Validation par tranches** : tests ciblés après chaque famille, suite de tests pertinente, Ruff et Pyright avec une configuration identique à la baseline ; examiner les diagnostics nouveaux et résiduels.
6. **Nouvelle baseline et clôture** : produire une baseline datée et reproductible, comparer les diagnostics par règle et fichier, puis documenter les exceptions restantes avec leur justification.

**Garde-fous :** ne pas affaiblir la configuration Pyright, ne pas désactiver de règle, ne pas supprimer un diagnostic de la baseline pour obtenir artificiellement un résultat vert, et ne pas masquer une frontière dynamique par `Any` ou un `cast` non validé. Une baisse du nombre d'erreurs n'est pas un critère suffisant si elle provient d'une perte de couverture.

### 5. État de clôture G4

- Les 14 règles et les 1 450 erreurs sont réconciliées avec la baseline détaillée.
- Les défauts confirmés, risques à vérifier, dettes de contrats/tests/stubs et problème de résolution statique sont distingués.
- Les classifications G3 restent des premières passes lorsqu'elles le précisent ; la revue individuelle des sites et les validations comportementales ne sont pas déclarées terminées.
- Aucun code source, test, configuration Pyright ou baseline n'a été modifié dans cette étape.
- **G4 consolide le diagnostic et fixe l'ordre de correction ; il ne clôt pas l'audit G.** La suite immédiate est G4.1 : revue individuelle des défauts confirmés et des frontières à risque, puis préparation des corrections minimales et de leurs tests.

## G4.1 — Revue individuelle des quatre défauts confirmés

Cette première revue G4.1 a confronté les quatre constats prioritaires aux sources de la branche `docs/unification-027x`. Elle confirme les incohérences ci-dessous au niveau du code ; elle ne prétend pas remplacer les tests de régression ni la revue des autres diagnostics.

### 1. Contrat `Component.tick`

- Fichier : `src/contracts/component.py`, méthode abstraite `Component.tick`.
- Déclaration observée : `async def tick(self) -> AsyncGenerator[Event, Any]`.
- Consommation observée : `src/runtime/component.py`, `ComponentProxy._tick_loop`, appelle `self._real.tick()`, puis `await generator.__anext__()` et `await generator.asend(result)`.
- Conclusion : incohérence confirmée. Une méthode `async def` sans `yield` retourne une coroutine dont le résultat serait un générateur ; le proxy attend directement un itérateur asynchrone. La signature abstraite attendue est une méthode ordinaire `def tick(self) -> AsyncGenerator[Event, Any]` (avec corps abstrait).
- Correction minimale à préparer : modifier uniquement le contrat de base, puis vérifier les implémentations et les proxies.
- Tests requis : premier `__anext__`, échange `asend`, fin normale, exception, arrêt et annulation. Aucun changement source ou test effectué dans cette revue.

### 2. Port EventBus de l'observateur Linux

- Fichier : `src/observability/cell_lens_linux_runtime_observer.py`.
- Le Protocol `_EventBusObserverPort` ne déclare que `subscribe` et `unsubscribe`.
- La méthode `CellLensLinuxRuntimeObserver._publish_snapshot` appelle pourtant `self._event_bus.publish(Event(...))` pour chaque état collecté.
- Conclusion : contrat Protocol incomplet confirmé. L'observateur utilise bien la publication du transport canonique ; le type injecté ne décrit pas l'ensemble des opérations consommées.
- Correction minimale à préparer : ajouter à ce Protocol la signature exacte de `publish` conforme au port EventBus canonique déjà existant, ou réutiliser directement ce contrat canonique si sa dépendance est appropriée. Ne pas créer un second bus ni élargir le port à `object`.
- Tests requis : publication des états processus et matériel, abonnement/désabonnement et consommation des événements. Aucun changement source ou test effectué dans cette revue.

### 3. Variable hors portée dans le rendu shell

- Fichier : `tools/run_local_vector_indexing_live_smoke.py`, fonction `main`.
- La fonction construit le plan dans la variable locale `plan`, puis le chemin `--format shell` parcourt `active_plan.commands`.
- `active_plan` n'existe que dans la fonction distincte `run_local_vector_indexing_smoke` ; sa portée ne couvre pas `main`.
- Conclusion : défaut fonctionnel confirmé, indépendant de Pyright. Le rendu shell lève un `NameError` au lieu d'imprimer les commandes.
- Correction minimale à préparer : utiliser `plan.commands` dans cette branche.
- Test requis : appeler `main([... , "--format", "shell"])` sans `--execute` et vérifier la sortie des commandes ainsi que le code de retour. Aucun changement source ou test effectué dans cette revue.

### 4. Helper de hash absent du visualiseur

- Fichier : `tools/visualize_cell_population_vispy.py`, fonction de géométrie des satellites de processus.
- L'appel `_unit_hash(point.cell_id + ":" + target)` est présent, mais aucun helper de ce nom n'est défini ni importé dans le module.
- Une implémentation déterministe SHA-256 existe déjà dans `src/visualization/cell_lens_layout.py`. Le visualiseur importe actuellement `CellCluster` et `cluster_cell_points` depuis ce module, mais pas le helper.
- Conclusion : défaut de résolution de nom confirmé sur le chemin de placement des satellites liés à un composant.
- Correction minimale à préparer : réutiliser la primitive existante depuis le module commun, en décidant explicitement si son exposition publique est nécessaire ; ne pas recopier l'algorithme ni créer un hash concurrent.
- Tests requis : liaison explicite processus-composant, positions déterministes pour une même identité, absence de satellite sans liaison explicite. Aucun changement source ou test effectué dans cette revue.

### 5. État de cette tranche

- Les quatre défauts sont confirmés par lecture croisée des déclarations et de leurs sites d'utilisation.
- Les changements proposés restent des corrections minimales ; ils ne sont pas appliqués dans ce commit.
- Les tests de régression cités sont à ajouter ou à identifier avant la correction.
- Les autres familles G3 et les frontières à risque (collecte périodique, parsing CPU, snapshot matériel, composition Scheduler/runtime, SQL, stubs) restent ouvertes.
- **G4.1 n'est pas terminé** : cette tranche valide les quatre premiers défauts seulement. La prochaine revue doit établir les tests existants et les contrats exacts avant de corriger ces quatre points, puis poursuivre les risques prioritaires.

### G4.1.1 — Inventaire de la couverture de régression existante

Les fichiers de tests de la branche ont été consultés pour les quatre défauts. Cet inventaire décrit la couverture présente dans le dépôt ; aucun test n'a été exécuté dans cet environnement et aucune source/test n'a été modifié.

| Défaut | Couverture existante | Lacune / action nécessaire |
|---|---|---|
| `Component.tick` | `tests/runtime/test_component_proxy.py` couvre le round-trip `yield` → dispatch → `asend`, l'événement inconnu, l'échec d'initialisation et la livraison de messages. Les composants de test implémentent eux-mêmes `async def tick` avec `yield`. | Le comportement du proxy est déjà couvert. Ajouter/adapter un contrôle de contrat statique après correction de la signature de base ; vérifier séparément arrêt/annulation et propagation d'exception si la couverture existante ne les couvre pas. |
| Port EventBus de l'observateur | `tests/observability/test_cell_lens_linux_runtime_observer.py` démarre l'observateur avec le vrai `EventBus`, vérifie les snapshots initiaux et déclenchés par événement, et constate les cellules publiées dans le journal. | Le comportement de publication est déjà couvert. La lacune est le contrat statique du Protocol : s'assurer que le port expose `publish` avec la signature canonique et que Pyright analyse l'injection concrète. Pas besoin d'un faux bus ou d'un second test de transport redondant. |
| CLI `--format shell` | `tests/tools/test_local_vector_indexing_live_smoke_0141.py` couvre la préparation du plan et le CLI `--format markdown`. `tests/rules/test_local_vector_indexing_live_smoke_0141_rule.py` verrouille les contraintes architecturales, pas l'exécution du rendu shell. | **Test fonctionnel manquant** : ajouter un cas `main(..., "--format", "shell")` sur des surfaces présentes, vérifier les commandes imprimées et le code retour, sans lancer les commandes externes. |
| Géométrie satellites / `_unit_hash` | `tests/tools/test_visualize_cell_population_vispy.py::test_process_satellites_require_explicit_component_binding` appelle déjà le chemin défectueux et vérifie qu'un processus lié produit un satellite, tandis qu'un processus non lié n'en produit pas. | Le test existe déjà et exerce précisément le chemin cassé ; il doit passer après réutilisation de la primitive commune. Renforcer éventuellement avec une assertion de déterminisme des coordonnées, sans dupliquer l'algorithme de hash. |

#### Décision de préparation

1. Réutiliser les tests runtime existants pour `ComponentProxy` et l'observateur ; compléter leur couverture seulement là où un scénario de cycle de vie ou un contrat statique manque réellement.
2. Ajouter un unique test CLI shell ciblé, qui aurait détecté le nom hors portée.
3. Conserver le test de satellites existant comme test de régression principal et lui ajouter une assertion déterministe si utile.
4. Appliquer les corrections minimales dans une tranche source dédiée, puis exécuter les tests ciblés correspondants avant de relancer Ruff et Pyright.
5. Ne pas considérer le nombre de tests présents comme preuve que les quatre défauts sont corrigés : le test satellites est actuellement confronté au symbole manquant, et le test shell n'existe pas.

**État G4.1 après inventaire :** les tests de comportement `tick`, EventBus et satellites existent déjà ; la couverture CLI shell manque. Le contrat statique EventBus et le contrat abstrait `Component.tick` nécessitent une validation Pyright ciblée. Les corrections restent à faire.

### G4.1.2 — Corrections minimales des quatre défauts confirmés

Corrections appliquées sur `docs/unification-027x` :

1. `src/contracts/component.py` : `Component.tick` est désormais une méthode abstraite ordinaire retournant `AsyncGenerator[Event, Any]`. Les implémentations concrètes conservent leur forme `async def` avec `yield`, ce qui correspond au protocole réellement consommé par `ComponentProxy`.
2. `src/observability/cell_lens_linux_runtime_observer.py` : le Protocol local déclare maintenant `async publish(event: Event) -> None`, opération effectivement utilisée, sans introduire de bus ou de port parallèle.
3. `src/visualization/cell_lens_layout.py` et `tools/visualize_cell_population_vispy.py` : la primitive déterministe SHA-256 `unit_hash` est exposée par le module de géométrie partagé et réutilisée par le placement des satellites. Le calcul n'est pas dupliqué.
4. `tools/run_local_vector_indexing_live_smoke.py` : le rendu shell parcourt `plan.commands`, variable construite dans `main`, au lieu de la variable hors portée `active_plan`.
5. `tests/tools/test_local_vector_indexing_live_smoke_0141.py` : ajout d'un test CLI `--format shell` en dry-run, qui compare exactement les lignes imprimées aux commandes du plan et n'exécute aucun backend.

Les tests existants de `ComponentProxy`, de publication de l'observateur et de liaison des satellites sont conservés comme couverture comportementale.

#### Validation

- Les changements et les fichiers ont été relus sur la branche distante après écriture.
- Les tests ciblés, Ruff et Pyright **n'ont pas été exécutés dans cet environnement** ; aucun résultat vert n'est revendiqué.
- Vérification locale attendue : tests `tests/runtime/test_component_proxy.py`, `tests/observability/test_cell_lens_linux_runtime_observer.py`, `tests/tools/test_local_vector_indexing_live_smoke_0141.py` et `tests/tools/test_visualize_cell_population_vispy.py`, puis Ruff/Pyright sur les fichiers touchés.
- Après ces vérifications, la baseline Pyright doit être recalculée sans désactiver ni assouplir de règle.

**État :** quatre défauts corrigés dans le dépôt et un test de régression ajouté ; validation d'exécution encore en attente. G4.1 reste ouvert jusqu'à confirmation des tests et des analyses statiques.

### G4.1.3 — Revue ciblée des frontières CPU, matériel et rappels

Cette tranche confronte trois risques de G3.8/G3.9/G3.5 au code actuel de `docs/unification-027x`. Elle distingue les erreurs de comportement des diagnostics de typage et des constats devenus obsolètes depuis la baseline.

#### 1. Compteur CPU du collecteur de processus

- Fichier : `src/observability/linux_process_collector.py`.
- `_read_process()` convertit explicitement en `int` les champs procfs `utime` et `stime`, puis construit `cpu_ticks` par addition. Les autres champs numériques (`pid`, `parent_pid`, `thread_count`, `start_ticks`) sont eux aussi convertis explicitement.
- La méthode retourne cependant `dict[str, int | str]` pour représenter à la fois le nom du processus et les champs numériques. Cette annotation globale fait perdre le type propre de `cpu_ticks` lorsque `collect()` relit le dictionnaire.
- Les erreurs de parsing numérique lèvent `ValueError`, interceptée dans la boucle de collecte avec les erreurs de lecture et de forme procfs ; elles n'atteignent donc pas la soustraction du delta.
- Les tests actuels couvrent l'identité stable, le delta CPU, les associations explicites et le filtrage des PID déclarés.

**Conclusion :** dette de typage de schéma confirmée ; aucun chemin actuel permettant à une chaîne non numérique d'atteindre la soustraction n'a été identifié. La correction appropriée sera un contrat de résultat structuré (TypedDict ou dataclass interne) qui distingue `name: str`, les compteurs `int` et les métriques mémoire `int | None`. Ne pas ajouter de conversion tardive ou de cast au point de soustraction.

#### 2. Snapshot initial du collecteur matériel

- Fichier : `src/observability/linux_hardware_collector.py`.
- Avant le premier `collect()`, `snapshot()` retourne explicitement `status=unavailable`, sans clé `sample`, avec des listes `metrics`, `cells` et `errors`.
- `to_cell_states()` teste la présence et la forme du champ `sample` avant de lire `observed_at`, et retourne un tuple vide dans le cas initial.
- Après collecte, `_last_result` est construit exclusivement à partir des sérialisations `HardwareSample.to_dict()` et `HardwareCell.to_dict()`. Les sous-mappings consommés par `to_cell_states()` proviennent donc du producteur interne, pas d'un document externe injecté.
- Le type public `dict[str, object]` reste trop opaque pour Pyright et la validation structurelle de chaque sous-mapping n'est pas matérialisée.

**Conclusion :** pas de défaut d'accès avant collecte démontré ; le cas initial est explicitement traité. Le problème est la précision du contrat snapshot et la validation de son schéma interne. Une évolution devra préserver le snapshot initial sans inventer un sample et typer la forme collectée, sans faire du dictionnaire public une autorité de données externes.

#### 3. Cadre de clôture du rappel dans le smoke laboratory

- Fichiers : `src/context/fake_laboratory_existing_scheduler_closed_loop_smoke_0274.py` et `src/context/fake_laboratory_recall_closed_result_frame_0274.py`.
- Le résultat `LaboratoryRecallClosureResult.closed_frame` est déclaré `Mapping[str, Any]` avec une valeur par défaut vide ; le constructeur normalise l'entrée facultative par `dict(closed_frame or {})`.
- Les lectures `recall.closed_frame.get(...)` sont donc sûres même si aucun cadre n'a été construit : elles retournent les valeurs par défaut. Le résultat invalide conserve par ailleurs ses issues et ses indicateurs `closed_result_frame_built` / `valid`.
- Le code ne dépend pas d'un cadre non nul ; il calcule les références à partir d'une projection vide et la complétude reste conditionnée par la validité et la construction du cadre.

**Conclusion :** le risque d'exception décrit dans G3.5 n'est pas confirmé sur le code actuel. La qualification « accès à un Optional avant garde » est obsolète ou issue d'une version antérieure de la source. Il reste souhaitable de rendre la condition de présence du cadre explicite dans la logique métier, mais il ne faut pas inventer un contrôle contre `None` sur un champ désormais toujours Mapping.

#### 4. Tuple statiquement vide dans le plan parent/sub-ticket

- Fichier : `src/context/github_project_v2_parent_sub_ticket_mutation_plan_0282.py`.
- Le champ `existing_issues` du command est déclaré comme tuple de snapshots ; les résultats `root_matches` et `marker_matches` sont des tuples construits par filtrage.
- Les accès aux index 0 sont précédés des branches qui traitent l'absence et les collisions multiples. La branche d'accès correspond à exactement un élément.
- Le fichier actuel ne déclare pas de collection source `tuple[()]` pour ces accès ; la cardinalité du tuple filtré dépend des gardes explicites sur les résultats.

**Conclusion :** aucun accès à tuple vide n'a été reproduit par inspection de la source actuelle. Le diagnostic G3.8 doit être confronté à la baseline recalculée et à la ligne exacte qu'elle rapporte avant toute modification. Ne pas remplacer ces gardes par un cast ou un index protégé artificiellement.

#### Décision

- Le compteur CPU relève d'un schéma interne trop large ; correction de typage structurée à planifier.
- Le snapshot matériel initial est déjà protégé ; préciser le contrat de snapshot sans modifier son comportement.
- Le risque `closed_frame=None` n'est pas confirmé par le contrat courant ; reclasser ce constat comme obsolète à la date de cette revue.
- Le diagnostic du tuple vide n'est pas confirmé dans le fichier courant ; attendre la nouvelle baseline et le point source exact.
- Aucun code source, test ou configuration n'a été modifié dans G4.1.3. Les conclusions sont une revue de source, pas un résultat de test exécuté.


### G4.1.4 — Revue des contrats asynchrones et des frontières SQL

Cette tranche confronte les diagnostics G3.8 et G3.1 aux implémentations
concrètes, aux compositions et aux tests de la branche. Elle ne modifie aucun
code source ni test : les corrections ne sont décidées qu'après vérification
des contrats réellement consommés.

#### 1. Contrats asynchrones

**Git exchange — exécution de sous-processus**

- Dans `src/context/git_exchange_server_processor.py`, la lecture du titre
  GitHub utilise bien `await asyncio.to_thread(subprocess.run, ...)` :
  l'opération bloquante est déportée et son résultat est consommé après
  l'attente.
- La publication de la réponse est une fonction synchrone locale exécutée
  elle aussi par `asyncio.to_thread(publish, run_dir)`. À l'intérieur,
  `self.run_process` est appelé de manière synchrone ; il n'est pas attendu
  comme une coroutine.
- Le paramètre injecté `run_process` n'a cependant pas de contrat callable
  explicite, alors que le code attend un résultat compatible avec
  `subprocess.CompletedProcess[str]` (`returncode`, `stdout`, `stderr`).
  C'est une frontière de typage à préciser, pas la preuve d'un mauvais
  `await` ni d'un défaut d'exécution asynchrone.
- Les chemins d'échec du sous-processus sont convertis en erreur de
  publication et propagés ; les erreurs d'observation Cell Lens restent
  isolées du traitement métier.

**Runtime externe — observateurs et fournisseur d'état**

- `RuntimePassiveObserver.start()` et `stop()` sont correctement déclarées
  asynchrones et les appels dans `start()` / `stop()` sont attendus. Aucun
  décalage async/sync n'est établi pour ce port.
- `component_state_provider` est déclaré `object | None`, puis interrogé
  dynamiquement via `collect_component_state_snapshots`. Le code appelle
  volontairement cette méthode de manière synchrone et rejette un résultat
  awaitable. Il ne faut donc pas convertir ce fournisseur en coroutine :
  le défaut est l'absence d'un Protocol synchrone précis, à construire à
  partir du type de retour de l'implémentation injectée.
- Le champ `event_bus` du sink est également exposé comme `object | None`,
  alors que `_publish_cell_state` attend `publish(Event)`. Le contrat
  devrait réutiliser le type EventBus canonique ou un port étroit qui en
  reprend exactement la signature ; ne pas conserver `object` et ne pas
  introduire un transport parallèle.

**Adaptateur E5 asynchrone**

- `AsyncEmbeddingPipeline.embed_text` est correctement asynchrone :
  l'implémentation concrète `OpenVINOEmbeddingPipeline.embed_text` retourne
  `OpenVINOEmbeddingPipelineResult` et l'adaptateur attend effectivement
  cette opération.
- Le Protocol local dans
  `src/context/love_openvino_e5_async_query_adapter_0287.py` annonce
  néanmoins `Any` comme résultat. Il perd donc le contrat concret du
  pipeline et oblige l'adaptateur à récupérer `vector`, `values`,
  `dimension` et `normalized` par réflexion. Le retour devrait être
  exprimé par le type de résultat existant, ou par un Protocol de résultat
  en lecture seule si le découplage est intentionnel. Les fakes doivent
  satisfaire cette forme sans élargir le résultat à `Any`.
- Le test
  `tests/context/test_love_openvino_e5_async_query_adapter_0287_r7_r15_r3_r7.py`
  possède déjà un pipeline asynchrone factice et couvre préfixe, dimension,
  normalisation et publication EventBus. Il devra être réaligné sur le
  contrat de résultat précis, sans perdre ces scénarios.

**Protocol de l'exécution hybride**

- Dans `src/context/love_async_hybrid_retrieval_execution_0287.py`,
  `AsyncDenseQueryEmbedder.embed_query` est une méthode de Protocol avec
  seulement une docstring dans son corps. Le contrat doit être explicitement
  abstrait avec `...` ; son type de retour `DenseQueryEmbedding` et son
  caractère asynchrone sont cohérents avec l'adaptateur E5 et l'appelant qui
  fait `await embedder.embed_query(...)`.
- Le test
  `tests/context/test_love_async_hybrid_retrieval_execution_0287_r7_r15_r3_r8.py`
  est le test de composition à conserver pour vérifier le passage de
  l'embedding asynchrone à la composition hybride existante.

**Conclusion async :** aucun appel async/sync inversé n'est confirmé dans les
chemins examinés. Les défauts établis sont des contrats d'injection trop
opaques (`run_process`, fournisseur d'état, EventBus, résultat E5) et un
corps de Protocol qui doit être abstrait. Les signatures doivent être
corrigées à partir des implémentations réelles ; aucun `cast`, `Any`
supplémentaire ni conversion artificielle en coroutine n'est justifié.

#### 2. Frontières SQL — autorité de lancement Scheduler

- Fichier : `src/context/scheduler_task_launch_sql_authority_0287.py`.
- Le Protocol DB-API local déclare `fetchone() -> Sequence[object] | None`
  et `fetchall() -> Sequence[Sequence[object]]`. Cette signature est
  volontairement générique pour accepter les pilotes DB-API, mais elle ne
  décrit pas le schéma des lignes SQL.
- Les tables concernées déclarent explicitement les colonnes de compteurs,
  versions, capacités et budgets en `INTEGER`. Après lecture, le code
  convertit les colonnes concernées par `int(row[index])`, notamment dans
  `_lock_command_for_launch`, `_charge_command_budget`,
  `_reserve_resources` et `_persist_ready_task`.
- Les conversions sont donc des validations de frontière implicites :
  une valeur non convertible ou une ligne de forme incorrecte provoque une
  exception au lieu d'être acceptée comme compteur. Le chemin transactionnel
  intercepte l'échec, effectue le rollback et remonte une erreur métier
  assainie. L'inspection ne démontre pas une corruption acceptée ni une
  mutation partielle persistée.
- Le défaut de typage reste réel : Pyright ne peut pas déduire qu'une colonne
  déclarée SQL `INTEGER` devient un entier Python à travers
  `Sequence[object]`. La correction doit centraliser le contrôle de forme
  et la conversion des colonnes attendues, avec erreurs SQL métier explicites,
  plutôt que multiplier les `int(object)` ou utiliser des casts non vérifiés.
- La revue doit également préserver la distinction entre `row is None`
  (absence métier prévue) et ligne présente mais mal formée (erreur de
  frontière), ainsi que le rollback atomique de l'ensemble du lancement.

#### 3. Couverture de régression existante et lacunes

- `tests/context/test_scheduler_task_launch_sql_authority_0287_r16_r31_r1.py`
  couvre le commit relationnel atomique, le replay idempotent, le rollback
  après capacité insuffisante, le rejet d'une commande réclamée par un autre
  Scheduler et le refus d'une connexion autocommit.
- Cette suite ne couvre pas explicitement les lignes DB-API mal formées :
  type texte non numérique dans une colonne compteur, valeur booléenne,
  ligne trop courte ou résultat de `fetchone()` inattendu. Ajouter des cas
  ciblés uniquement si le parseur de ligne introduit un contrat de rejet
  explicite ; chaque cas doit vérifier le rollback et l'absence de mutation
  partielle.
- Pour les contrats async, réutiliser les tests Git exchange, runtime externe,
  adaptateur E5 et exécution hybride existants. Ajouter un test seulement si
  la nouvelle signature ne peut pas être verrouillée par Pyright et les tests
  de comportement déjà présents.

#### Décision G4.1.4

1. Préciser le callable synchrone `run_process` et le fournisseur synchrone
   d'état à partir de leurs implémentations réelles.
2. Remplacer les frontières `object` EventBus par le contrat canonique
   existant.
3. Donner au Protocol E5 le résultat réel du pipeline et rendre explicite
   le corps abstrait de `AsyncDenseQueryEmbedder`.
4. Introduire un parseur/contrat de ligne SQL qui valide les champs entiers
   avant les opérations métier, sans affaiblir les garanties transactionnelles.
5. Conserver les tests nominaux existants et ajouter des cas de lignes SQL
   invalides avec vérification du rollback.

Aucun code source, test ou configuration n'a été modifié dans G4.1.4.
Aucun test, Ruff ou Pyright n'a été exécuté dans cette revue documentaire.


#### Retour d'exécution — tests ciblés G4.1.4

L'utilisateur a exécuté la commande de tests ciblés et rapporté **21 réussites et
2 échecs**. Les deux échecs sont des assertions `KeyError: 'zone_id'` :
- le test du sink de cycle de vie handler attendait
  `activity["cell_lens"]["zone_id"] == "scheduler-handlers"` ;
- le test de l'adaptateur E5 attendait
  `activity["cell_lens"]["zone_id"] == "inference"`.

La lecture croisée du schéma et de la projection montre que ces assertions
confondaient les métadonnées publiées avec la classification de visualisation.
Les producteurs écrivent `cell_lens.component_name`; la projection/layout
dérive ensuite les groupes à partir de `activity_type`, `source_class` et
`component_id`. Le modèle actuel ne définit pas `zone_id` dans le payload
CellState. Les deux assertions obsolètes ont donc été retirées, sans ajouter
de métadonnée artificielle aux publications EventBus et sans modifier le
comportement des producteurs.

Commits de correction des tests :
- `a2f1d04d6e3bd9899b53bcdbf5bf358f88962085`
- `6900eb14ae97e332f70442409f94462e84aa947b`

À rejouer : la commande complète des cinq modules indiquée plus haut.
Le résultat après correction n'est pas encore connu. Ruff/Pyright restent à
exécuter après les modifications de cette famille ; aucun résultat vert
n'est présumé.


#### Retour d'exécution complémentaire — correction de l'assertion E5

Après suppression des deux assertions obsolètes `zone_id`, l'utilisateur a
rejoué les cinq modules ciblés : **22 réussites et 1 échec**. Le seul échec
restant comparait `adapter._observation_errors` à `()`, alors que
l'implémentation initialise explicitement ce champ comme une liste
(`list[str]`, initialisée à `[]`). Le comportement attendu du test est
l'absence d'erreur, pas une représentation conteneur immuable. L'assertion a
été remplacée par `assert not adapter._observation_errors`, sans modifier
l'adaptateur ni son contrat interne.

Commit du test : `737a6b46d0841aa54dc6ded2db0fb977b3744c40`.
La suite complète des cinq modules doit être rejouée une nouvelle fois ; les
23 tests ne sont pas encore validés. Ruff et Pyright restent également à
exécuter après stabilisation des tests.


### G4.1.4.1 — Première correction Ruff sans changement de comportement

La sortie Ruff fournie par l'utilisateur sur les huit fichiers ciblés contenait
47 diagnostics. La revue a séparé les corrections de style mécaniques des
suggestions susceptibles de modifier le comportement.

Corrections appliquées sur `docs/unification-027x` :

- `src/contracts/component.py` : import de `AsyncGenerator` depuis
  `collections.abc`, conformément à UP035.
- `src/observability/cell_lens_linux_runtime_observer.py` : tri des imports
  et suppression de l'import `Path` inutilisé.
- `src/visualization/cell_lens_layout.py` : import de `Iterable` et
  `Mapping` depuis `collections.abc`, avec imports réordonnés.
- `tools/run_local_vector_indexing_live_smoke.py` : import de `Sequence`
  depuis `collections.abc`, suppression de `Any` inutilisé et tri des imports.
- `tests/context/test_github_research_love_externally_managed_runtime_0287_r16_r48_r49.py` :
  réordonnancement des imports.

Ces changements sont limités aux imports et à la suppression d'un import
inutilisé. Ils ne modifient ni les contrats ni les chemins d'exécution.

Commits successifs :
- `8c130ec5edd38f1c653e3cf28935a96b036e09ff`
- `1fd145244cb93b63854acda8b0e325e5ee2f9072`
- `5d77f3d62195855af68eb27b9c5460cbb83f0852`
- `2bc7590d998786cd7befd5b40a6c196d85f2ae5f`
- `d95e88f5e7b3d648352d736fda5878bcbd149e2a`

Les diagnostics Ruff restants ne sont pas corrigés à l'aveugle :
- `BLE001` / `S110` dans l'observateur et le visualiseur : les exceptions
  isolent des collectes ou interactions graphiques best-effort ; leur portée
  doit être examinée avant de les resserrer.
- `SIM103`, `UP022`, `PIE810` et conversions datetime : propositions
  signalées comme potentiellement non sûres ou dont l'équivalence doit être
  confirmée.
- Les signatures VisPy/NumPy (`parent`, couleurs, tailles, caméra,
  `EmitterGroup`, timers) relèvent principalement des stubs et contrats
  externes ; aucune correction d'API n'est présumée.
- Les variables locales signalées par `F841` / `RUF059` doivent être
  examinées individuellement pour distinguer calcul devenu inutile et
  valeur conservée pour une étape graphique ultérieure.
- Les suggestions `UP022` sur `subprocess.run` sont laissées inchangées :
  la capture séparée stdout/stderr est consommée par le code appelant.

**Validation en attente :** l'utilisateur doit récupérer ces commits, puis
rejouer Ruff sur les huit fichiers et les cinq modules de tests ciblés. Aucun
nouveau résultat Ruff ni test n'est revendiqué à ce stade. G4.1.4 reste ouvert.


### G4.1.4.2 — Triage de la seconde sortie Ruff et corrections ciblées

La seconde sortie Ruff fournie par l'utilisateur comporte **43 diagnostics**.
Elle a permis de corriger un défaut introduit lors du précédent tri d'import :
les imports `CellState`, `EventType` et `EventBus` avaient été dupliqués
dans le test du runtime externe. Le fichier a été remis dans un ordre unique.

Corrections supplémentaires appliquées :

- imports de `cell_lens_layout.py`, du test du runtime externe et du
  visualiseur VisPy remis dans l'ordre Ruff ;
- import local NumPy placé avant l'import VisPy ;
- `SIM103` dans le prédicat de l'observateur remplacé par le retour booléen
  équivalent, en conservant exactement la condition métier ;
- `UP022` dans les deux appels `subprocess.run` remplacé par
  `capture_output=True` ; le code continue à consommer séparément
  `stdout` et `stderr` ;
- `FURB105` remplacé par `print()` ;
- deux tests de préfixes fusionnés en appels `startswith(tuple)` sans
  changer les préfixes reconnus ;
- calculs locaux jamais consommés supprimés du visualiseur
  (`working_positions`, `marker_positions`, `marker_colors`,
  `selected_key`, coordonnées de panneau inutilisées et lecture
  `current_points()` inutile) ;
- alias `datetime.UTC` utilisé pour les instants UTC ;
- condition de lecture temporelle combinée sans changer sa garde ;
- les exceptions larges sont explicitement justifiées par des commentaires
  Ruff ciblés : l'observateur doit isoler les défaillances d'un collecteur,
  et le visualiseur doit tolérer l'indisponibilité temporaire des
  transformations de caméra pour conserver les autres interactions.

Commits de cette tranche :
- `bbc97febb8962bc5919d8537971bd59061b55a5d` — imports du test corrigés ;
- `82abcd861249bc8929c6bc4694b2b51854ff9e20` — imports layout ;
- `87fd93ed8078a88c643edfb97fb2cb675ba97758` — imports visualiseur ;
- `628ff336a9e33abd52de6a1cc1e19301930bc294` — exceptions et prédicat observateur ;
- `8fcb20b2acc4fb5028cfbb294d5cdf850fd34c6d` — sous-processus et sortie vide ;
- `07fa116c8f4ca6f49f8130cf1991f08a8591ef3d` et
  `bd1dcb6d3aa0b2fed7038d81eb5aa245d246ee02` — imports VisPy ;
- `6f54bc80aab00192dbb8aa5511f32598ed9cbdcb` et
  `90e9f99c3920c9cb1de8e73f9d1f5bc2b1a72eb6` — nettoyage des calculs
  morts et correction d'indentation du bloc de lecture temporelle.

Suggestions délibérément conservées pour vérification ou décision ultérieure :

- `FURB162` : conserver la conversion du suffixe ISO `Z` en `+00:00`
  tant que la version minimale Python garantie n'est pas explicitement
  établie. La cible de développement Python 3.14 ne prouve pas, à elle seule,
  que les versions antérieures à 3.11 sont hors du périmètre de compatibilité ;
  ne pas perdre la compatibilité des journaux historiques.
- `TRY004` : garder `ValueError` pour un payload JSON de forme invalide ;
  il s'agit d'une valeur sérialisée mal formée, pas d'un appel Python avec
  un argument d'un type incorrect.
- `EXE001` : le visualiseur conserve son shebang, mais son mode Git n'a pas
  été modifié dans cette tranche ; le lancement documenté reste via Python.
- les erreurs de signatures VisPy, les autres diagnostics de types externes
  et les transformations caméra restent à examiner sur leur contexte exact.

**Validation en attente :** ces modifications n'ont pas été exécutées dans
l'environnement local. Rejouer Ruff sur les huit fichiers ciblés, puis les
cinq modules de tests G4.1.4. Ne pas considérer les diagnostics résiduels
comme corrigés avant réception de cette nouvelle sortie. G4.1.4 reste ouvert.


### G4.1.4.3 — Derniers diagnostics Ruff de la tranche

La nouvelle sortie Ruff fournie par l'utilisateur contient **7 diagnostics**.
Les cinq modules de tests G4.1.4 ont parallèlement été exécutés localement
par l'utilisateur : **23 passed en 0,37 s**.

Corrections complémentaires :

- le visualiseur ne porte plus de shebang : son mode Git est non exécutable
  et son mode de lancement documenté est Python ; supprimer le shebang évite
  de suggérer une exécution directe impossible ;
- les imports du visualiseur sont maintenant triés par module ;
- les trois chaînes ISO sont transmises directement à
  `datetime.fromisoformat`. La cible du projet est Python 3.14 ; cette
  version accepte le suffixe UTC `Z`, donc le remplacement manuel par
  `+00:00` est redondant ;
- l'affectation inutilisée `points = current_points()` a été supprimée ;
- `ValueError` est conservé pour le payload externe mal formé, avec une
  suppression Ruff locale et motivée de `TRY004`. Il s'agit d'une valeur
  JSON invalide au regard du schéma attendu, pas d'un mauvais type passé
  par un appelant Python à une API publique.

Commits :
- `b48ec458dbd22684d4475849309a93a0ce26df3c` — import, dates ISO,
  shebang et variable inutilisée ;
- `9bb275112a20d17a0cd6495a0ca20fa5e72277b0` — justification locale
  du `ValueError` sur payload invalide.

**Validation en attente :** ces derniers changements doivent être vérifiés
par une nouvelle exécution Ruff et par les tests ciblés déjà passés avant
ces modifications. Pyright doit ensuite être rejoué sur l'ensemble du dépôt.
G4.1.4 reste ouvert jusqu'à réception des résultats.


Complément après retour Ruff : le dernier `I001` du visualiseur provenait
de l'ordre entre imports directs et imports `from`. Le bloc a été réordonné
sans changement fonctionnel dans le commit
`c2bd28108112390f677a0acef2e4650d2eb2d7fc`. Une nouvelle exécution Ruff
reste nécessaire pour confirmer zéro diagnostic.


Dernière correction I001 : le `ruff check --select I --fix` exécuté
localement par l'utilisateur n'a pas réordonné les imports ; il a supprimé
une ligne vide excédentaire entre le bloc d'import et `FAMILY_COLORS`.
Cette modification exacte est reportée dans
`bd73943c9d2f3d520c2431cf8365f34bb0715b82`. Le résultat Ruff complet
après synchronisation reste à confirmer.


### G4.1.4.4 — Validation Ruff et tests ciblés

L'utilisateur a confirmé après synchronisation des corrections :

- Ruff sur les huit fichiers ciblés : **All checks passed** ;
- les cinq modules de tests de régression G4.1.4 : **23 passed en 0,49 s**.

Ces résultats remplacent les mentions d'attente Ruff et tests ciblés des sous-sections précédentes. Ils valident la tranche Ruff et les tests comportementaux ciblés, mais pas encore l'analyse statique globale.

**Validation restante :** relancer Pyright sur l'ensemble du dépôt, comparer les diagnostics à la baseline G3 et examiner les diagnostics nouveaux ou disparus. G4.1.4 reste ouvert jusqu'à cette comparaison.


### G4.1.4.5 — Nouvelle analyse Pyright globale

Le nouvel artefact partagé dans `tmp/autodoc-pyright-diagnostics.json` a été lu et analysé. Le fichier `tmp/autodoc-pyright-stderr.txt` est vide.

Résultat Pyright 1.1.414 :

- 1 791 fichiers analysés ;
- 1 432 erreurs ;
- 1 warning ;
- 1 433 diagnostics au total.

La distribution des règles est identique à la précédente exécution connue (1 432 erreurs, 1 warning) : `reportArgumentType` 850, `reportAttributeAccessIssue` 182, `reportIndexIssue` 170, `reportCallIssue` 62, `reportOptionalMemberAccess` 44, `reportReturnType` 37, `reportGeneralTypeIssues` 22, `reportOperatorIssue` 16, `reportMissingImports` 16, `reportOptionalSubscript` 27, `reportAssignmentType` 4, `reportOptionalIterable` 2, `reportInvalidTypeVarUse` 1 warning.

Les cinq fichiers/familles directement corrigés et vérifiés par la tranche G4.1.2 restent sans diagnostic : `src/contracts/component.py`, `src/observability/cell_lens_linux_runtime_observer.py`, `src/visualization/cell_lens_layout.py`, `tools/run_local_vector_indexing_live_smoke.py` et son test CLI. Le fichier du runtime externe ciblé reste également sans diagnostic.

Le visualiseur VisPy conserve 83 diagnostics (23 argument, 45 appels, 11 accès d'attribut, 2 accès optionnels, 1 retour, 1 opérateur), dans les familles de stubs et contrats externes déjà recensées. Le test de l'adaptateur E5 conserve un diagnostic `reportIndexIssue` sur un accès indexé à `object`, déjà identifié comme dette de typage de test.

**Conclusion :** aucun diagnostic Pyright nouveau n'apparaît dans les fichiers corrigés de G4.1.2 ; le total global reste stable. Les erreurs Pyright restantes ne sont donc pas effacées par cette tranche et doivent être traitées par familles, sans abaisser la configuration. G4.1.4 a validé ses corrections comportementales, Ruff et les fichiers corrigés côté Pyright ; la dette globale G3 demeure ouverte.


## G4.2 — Correction des risques comportementaux aux frontières

G4.2 traite les risques de production établis pendant la revue G4.1, sans
affaiblir Pyright, sans ajouter de manager et sans déplacer l'autorité
d'orchestration hors du Scheduler. Les changements sont faits sur
`docs/unification-027x`. Chaque tranche doit conserver un test de régression
et recevoir une validation locale avant clôture.

### G4.2.1 — Validation stricte des lignes DB-API du lancement Scheduler

La revue G4.1.4 a confirmé que
`src/context/scheduler_task_launch_sql_authority_0287.py` lisait des lignes
DB-API déclarées comme `Sequence[object]`, puis convertissait les colonnes
avec `str(row[index])` et `int(row[index])`. Ces conversions pouvaient
masquer une donnée de mauvais type (notamment `None` transformé en chaîne,
ou une valeur booléenne acceptée comme entier) et une ligne trop courte
provoquait une erreur d'indexation plutôt qu'une erreur métier explicite.

Correction appliquée :

- ajout de `_require_sql_row`, qui vérifie la forme exacte de chaque ligne
  avant tout accès aux colonnes ;
- ajout de `_sql_text` et `_sql_integer`, qui imposent respectivement une
  chaîne et un entier Python strict (`bool` est refusé) ;
- application de ces contrôles aux lectures de commande, budget maximal,
  état de budget, inventaire de ressources, tâche existante et reçu de
  lancement ;
- conservation de la distinction entre `fetchone() is None` (absence métier)
  et une ligne présente mais mal formée (erreur de frontière) ;
- les erreurs de ligne mal formée utilisent
  `SchedulerTaskLaunchSqlAuthorityError`. Pendant `commit_launch`, elles
  suivent le chemin d'échec déjà présent et déclenchent le rollback complet.

Régressions ajoutées dans
`tests/context/test_scheduler_task_launch_sql_authority_0287_r16_r31_r1.py` :
un cas paramétré couvre une colonne INTEGER renvoyée comme texte, une valeur
booléenne à une colonne INTEGER et une ligne trop courte. Dans les trois cas,
la corruption est rencontrée après le verrouillage de commande et la mutation
de budget ; le test vérifie que le rollback restaure la commande, supprime
l'état de budget et ne laisse ni tâche, ni tentative, ni réservation, ni reçu
de lancement partiellement persisté.

Commits de cette tranche :

- `f034288ef01530d811e56ad08c426e55bb34c25f` — validation des lignes DB-API ;
- `d25bfe816246c6694ab3b5f0cc5e62e2b784371d` — tests des lignes mal formées
  et du rollback ;
- `f4571acebea2b99128eeedb6d5bb9dfe6867f008` — typage du faux DB-API de test ;
- `b08fa936787f32467fef4bc2a7c57f20473dcac4` et
  `7b221c123f39215c1f1cb62fe802cfdafa23c354` — formatage des changements.

**Validation locale en attente :** exécuter le module SQL ciblé, Ruff sur le
module source et son test, puis Pyright sur ces deux fichiers. Aucun test ni
analyse statique n'est déclaré exécuté dans cette tranche. G4.2.1 reste ouvert
jusqu'à réception de ces résultats.



#### G4.2.1 — retour de validation et ajustements

Première exécution locale après synchronisation :

- 8 tests réussis, 1 échec : le scénario `text_integer` ne provoquait pas
  l'entrée texte attendue, car SQLite applique l'affinité de colonne
  `INTEGER` et reconvertit la valeur `"2"` en entier lors de la lecture.
- Ruff a signalé les deux blocs d'import, trois frontières de rollback
  `except Exception`, le rollback best-effort et une lecture de fichier de
  test sans gestionnaire de contexte.
- Pyright a signalé uniquement l'incompatibilité de stubs entre
  `sqlite3.Connection` et le Protocol DB-API interne `_Connection`.

Ajustements effectués :

- le faux DB-API injecte désormais directement `("2", reserved, version)`
  au retour de `_fetchone`, sans passer par le stockage SQLite ; le test
  exerce ainsi réellement le rejet de type ;
- le test utilise `cast(_Connection, connection)` pour exprimer le contrat
  DB-API effectivement utilisé, malgré l'incomplétude/incompatibilité des
  stubs SQLite sur cette frontière ;
- lecture du source de test via `Path.read_text()` ;
- les catches larges sont conservés aux frontières transactionnelles :
  toute exception DB-API doit déclencher rollback, puis être convertie en
  erreur métier assainie ; les commentaires Ruff explicitent cette intention.
  Le rollback best-effort conserve l'exception primaire si rollback échoue.

Commits d'ajustement : `85248ef0890915e87c902bdd4978114adf7cb18e`,
`b487f479abbb74c892e1eee7d99efe592edecd5a` et
`908acd4b6d2ead8dd165cff9a21478abddc04f5e`, suivis du commit de
documentation courant.

**Validation locale confirmée par l'utilisateur après synchronisation
sur le commit `d0d9cf0b` :**

- module SQL ciblé : **9 passed en 0,16 s** ;
- Ruff sur les deux fichiers : **All checks passed** ;
- Pyright sur les deux fichiers : **0 erreur, 0 warning, 0 information**.

G4.2.1 est validé. La validation porte sur le module ciblé et ses deux
fichiers ; elle ne remplace pas une nouvelle analyse Pyright globale.


### G4.2.2 — Réutilisation du contrat EventBus canonique

La revue G3/G4.1 avait identifié des ports EventBus locaux ou opaques alors
que les composants utilisent tous le bus canonique
`kernel.event_bus.EventBus`. Cette tranche ne crée aucun bus ni protocole
supplémentaire : elle réutilise directement l'implémentation contractuelle
existante.

Corrections :

- `CellLensLinuxRuntimeObserver` reçoit désormais un `EventBus` canonique ;
  le protocole local `_EventBusObserverPort`, redondant, est supprimé ;
- `BufferedPersistentHandlerInformationSink.event_bus` est typé
  `EventBus | None` et publie directement via `EventBus.publish` ;
- l'adaptateur E5 et sa fabrique exposent également `EventBus | None` et
  utilisent directement sa méthode asynchrone `publish`, sans découverte
  réflexive par `getattr`.

Les chemins de publication restent passifs : les erreurs du sink et de
l'adaptateur sont toujours isolées et enregistrées comme erreurs
d'observation ; l'observateur Linux conserve son isolation des erreurs de
collecte. Aucune responsabilité d'admission, de sélection de handler ou
d'orchestration n'est déplacée vers EventBus.

Commits :

- `b1e11964f88836c24a00785b2b284daf94d0e3b8` — observer Linux ;
- `8ec5afcebf39ca84a9ab2c746abf4012fb60e7ec` — sink des notices Scheduler ;
- `761d83b6ffa7fc8007b8d78ff69484638643fed7` — publication E5 ;
- `6c35e8f780f8bb278794980f0956536d07593fee` — annotation de la fabrique E5.
- `eb65ebce047217d0eb0785d52d4bd541d98687eb` et
  `98e0b6fa08d9fa22b543a6936d90ceb8863692e1` — correction et tri des blocs
  d'import après intégration du contrat canonique.

**Validation locale en attente :** exécuter les trois modules de tests
`tests/observability/test_cell_lens_linux_runtime_observer.py`,
`tests/context/test_github_research_love_externally_managed_runtime_0287_r16_r48_r49.py`
et
`tests/context/test_love_openvino_e5_async_query_adapter_0287_r7_r15_r3_r7.py`,
puis Ruff et Pyright sur les trois sources et les tests associés.
G4.2.2 reste ouvert jusqu'à réception des résultats.


#### G4.2.2 — retour de validation et correction des frontières typées

La première validation locale des trois modules a confirmé 10 tests passants,
mais a révélé des diagnostics Ruff et cinq erreurs Pyright dans le runtimeexterne. Les causes ont été séparées :

- les métadonnées de tentative étaient de type `object` et converties
  directement par `int()` ; elles passent maintenant par une normalisation
  stricte qui accepte les entiers non booléens et les chaînes décimales ;
- le fournisseur de snapshots était déclaré `object | None`, puis interrogé
  par réflexion ; son contrat est désormais explicite et retourne les  snapshots canoniques `ServerComponentStateSnapshot` ou leurs mappings ;
- la publication de la cellule de persistance recherchait dynamiquement un
  bus sur le Scheduler, alors que le sink possède déjà la référence
  `EventBus | None` canonique ; la publication réutilise cette référence
  sans étendre artificiellement le contrat minimal du Scheduler ;
- les catches des publications et observateurs passifs sont explicitement
  justifiés : leur défaillance ne doit ni masquer le résultat métier ni  interrompre les autres observateurs ;
- l'adaptateur E5 utilise `datetime.UTC` et son Protocol asynchrone déclare
  explicitement son corps abstrait.

Commits de correction :
- `c816d5f28bd13b698a724008c1c9f0a295137a79` — runtime externe ;
- `487b4a511a91c40cbee86079ee42e5ebfd5af8a5` — adaptateur E5.
**Validation locale confirmée par l'utilisateur après synchronisation :**

- les trois modules de tests ciblés : **10 passed en 0,27 s** ;
- Ruff `--select I --fix` a corrigé un bloc d'import ;
- Ruff sur les six fichiers : **All checks passed** ;
- Pyright sur les trois sources : **0 erreur, 0 warning, 0 information**.
Les modifications locales de tri Ruff ont été intégrées à la branche dans
les quatre fichiers concernés (runtime externe, autorité SQL et son test,
test de l'observateur Linux). Elles ne changent aucun comportement.

G4.2.2 est validé. Cette validation porte sur les trois modules et les six
fichiers ciblés ; elle ne remplace pas une nouvelle analyse Pyright globale.


### G4.2.3 — Typage des contrats asynchrones E5 et hybrid retrieval

La revue G4.1.4 avait relevé deux contrats asynchrones trop faibles :
`AsyncEmbeddingPipeline.embed_text()` retournait `Any`, puis l'adaptateur
inspectait dynamiquement le résultat et son vecteur ; le Protocol
`AsyncDenseQueryEmbedder.embed_query()` avait un corps constitué uniquement
d'une docstring.

Corrections appliquées :

- `AsyncEmbeddingPipeline.embed_text()` retourne désormais le type canonique
  `OpenVINOEmbeddingPipelineResult` défini par le pipeline d'inférence existant ;
- l'adaptateur E5 lit directement `result.vector`, `values`, `dimension` et
  `normalized`, sans `getattr`, valeur par défaut silencieuse ni conversion
  réflexive ;
- le fake de test annonce le même contrat et explicite le cast limité à sa
  fixture, qui ne construit que la partie du résultat consommée par l'adaptateur ;
- `AsyncDenseQueryEmbedder` déclare explicitement son corps abstrait avec
  `...`, sans modifier le comportement d'exécution.

Aucun nouveau Scheduler, gestionnaire, registre ou protocole de transport
n'est ajouté. Le type du résultat est réutilisé depuis
`src/inference/embedding_pipeline.py`.

**Validation locale confirmée par l'utilisateur :** les deux modules de
tests E5 et hybrid retrieval : **9 passed en 0,16 s** ; Ruff sur les quatre
fichiers : **All checks passed** ; Pyright sur les deux sources :
**0 erreur, 0 warning, 0 information**. Le tri d'import Ruff a été intégré
avant la dernière validation Pyright.


### G4.2.4 — Typage du runner de publication Git Exchange

La revue G4.1.4 avait relevé que `GitExchangeServerProcessor.run_process`
était injecté sans annotation explicite, alors que le chemin de publication
consomme `returncode`, `stdout` et `stderr` d'un résultat de sous-processus.

Correction : le callable est maintenant typé par l'alias local
`ProcessRunner = Callable[..., subprocess.CompletedProcess[str]]`, cohérent
avec l'appel synchrone à `subprocess.run(..., text=True)`. Il est toujours
exécuté via `asyncio.to_thread` dans le chemin de publication ; aucune
exécution bloquante n'est déplacée dans la boucle asynchrone. Les fakes du
test renvoient désormais de vrais `CompletedProcess[str]` plutôt que des
`SimpleNamespace` partiels.

Aucun nouveau gestionnaire ni protocole d'exécution n'est introduit :
le contrat décrit simplement le callable déjà injecté.

**Validation locale finale confirmée par l'utilisateur :**
`tests/context/test_git_exchange_server_processor.py` : **5 passed en
0,13 s** ; Ruff sur la source et le test : **All checks passed** ; Pyright
sur les deux fichiers : **0 erreur, 0 warning, 0 information**. Les trois
frontières asynchrones et le runner injecté sont donc validés statiquement
et par le test ciblé.


### G4.2.5 — Schéma typé des enregistrements de processus Linux

La revue G4.1.3 avait identifié `LinuxProcessCollector._read_process()` comme
une frontière de parsing trop large : `dict[str, int | str]` mélangeait le nom
du processus et les compteurs numériques. Le calcul du delta CPU dépend de
`cpu_ticks`, mais le type de retour n'exprimait pas que ce champ est toujours
un entier après parsing.

Correction :

- ajout du `TypedDict` privé `_ProcessRecord`, avec `name: str`, compteurs
  `int` et métriques mémoire `int | None` ;
- `_read_process()` retourne désormais ce schéma validé ;
- `publish_cell_states()` reçoit le `kernel.event_bus.EventBus` canonique au
  lieu d'un `object` opaque ; aucune nouvelle abstraction de transport n'est
  créée ;
- ajout d'un test direct qui vérifie les compteurs numériques et l'absence de
  métriques mémoire comme `None`, sans convertir artificiellement les valeurs.

Le calcul du delta CPU reste inchangé : les champs `utime` et `stime` sont
convertis en entiers au parsing de `/proc/<pid>/stat`, puis additionnés avant
le stockage dans `_ProcessRecord`. Les erreurs de parsing existantes
continuent d'exclure les processus disparus ou inaccessibles.

**Validation locale en attente :** exécuter
`tests/observability/test_linux_process_collector.py`, Ruff sur la source et
le test, puis Pyright sur les deux fichiers. G4.2.5 reste ouvert jusqu'à
réception des résultats.


#### G4.2.5 — retour Ruff et ajustements

La première validation locale a confirmé **5 tests passés** et Pyright à
**0 erreur, 0 warning, 0 information**. Ruff a toutefois relevé deux points
sur la source : le test des préfixes de références pouvait utiliser une
unique invocation de `startswith` avec un tuple, et l'horodatage UTC devait
utiliser l'alias `datetime.UTC`.

Corrections intégrées dans le commit
`4ed9f69e746395c2c60d1b12ede92203cd71f8cc`. La modification de
`startswith` conserve le même ensemble de préfixes acceptés ; le changement
UTC conserve le format ISO avec suffixe `Z`.

**Validation restante :** après synchronisation, relancer Ruff sur les deux
fichiers, puis le module de tests et Pyright pour confirmer la tranche après
ces ajustements. G4.2.5 reste ouvert jusque-là.


#### G4.2.5 — validation finale

Après synchronisation et application locale du tri Ruff des imports, les
résultats confirmés par l'utilisateur sont :

- `tests/observability/test_linux_process_collector.py` : **5 passed en
  0,07 s** ;
- Ruff sur les deux fichiers : **All checks passed** ;
- Pyright sur les deux fichiers : **0 erreur, 0 warning, 0 information**.

Le tri d'import exact a été intégré dans le commit
`1577231eea1c6f13d7b4a16dfc9c17c84354dbac`. La tranche G4.2.5 est
validée sur ses fichiers et tests ciblés. Une nouvelle analyse globale reste
nécessaire pour mesurer l'effet cumulé sur la baseline Pyright.


### G4.2.6 — Conservation des snapshots matériels typés

La revue de `LinuxHardwareCollector` a confirmé une frontière de données trop
opaque : le collecteur construisait déjà les modèles canoniques
`HardwareSample`, `HardwareCell` et `HardwareMetric`, les sérialisait
immédiatement dans `_last_result: dict[str, object]`, puis relisait les
dictionnaires par indexation dynamique dans `to_cell_states()`. Le même
composant déclarait son EventBus en `object` malgré l'existence du bus
canonique.

Corrections engagées :

- conservation de `HardwareSample` et des `HardwareCell` dans des attributs
  internes explicitement typés ;
- `to_cell_states()` construit les `CellState` directement depuis les
  modèles métier, sans relire un snapshot sérialisé ;
- `snapshot()` et le retour de `collect()` conservent leur forme sérialisée
  existante pour ne pas modifier la frontière publique ;
- `publish_cell_states()`, `start()` et la boucle de publication utilisent
  `kernel.event_bus.EventBus` ;
- horodatage modernisé avec `datetime.UTC` ;
- deux tests de régression ajoutés : indépendance de `to_cell_states()`
  vis-à-vis de la sérialisation publique et publication des deux cellules
  matérielles sur l'EventBus canonique.

Aucun nouveau Protocol, bus, manager ou chemin d'orchestration n'est ajouté.
La capacité Scheduler reste inconnue tant qu'elle n'est pas fournie par son
autorité ; le collecteur physique ne l'infère pas.

Commits :
- `7ac78a5f990678e14342e77a3a36cd2d4299f25a` — modèles internes typés ;
- `e39946c3685a26eb18503f9f75f3e34a0dde6de3`,
  `eae0cfb2bd6cc119b25305e4c57c93a9b39428dd` et
  `d7bf36403f25b9b504eb5f8b49b263adeaef664b` — tests et ajustements ;
- `6993e315ba3faeec036877b653d6f43ac91339b3` et
  `b47540d201840f7789041c8c01a328d0c70bca3d` — organisation des imports.

**Validation locale en attente :** exécuter les modules
`tests/observability/test_linux_hardware_collector.py` et
`tests/observability/test_cellular_producers.py`, Ruff sur
`src/observability/linux_hardware_collector.py` et ces deux tests, puis
Pyright sur le collecteur et son test dédié. G4.2.6 n'est pas clôturé avant
réception des résultats.


### 2026-12-08 — Recalage du suivi des Code Rules pendant G

Correction de la note précédente : les Code Rules ne sont pas un corpus externe
qui aurait été oublié au profit de G. Le présent `DEVELOPMENT_CONTRACT.md`
est déjà le document directeur de reprise et intègre par synthèse les principes
généraux de `code_rule.md`, ses addenda, les arbitrages du mainteneur et les
règles spécialisées mobilisées. Le fichier historique reste une source de
provenance, pas le document de reprise actif.

Le contrat contient déjà :

- la matrice progressive des règles mobilisées (section 6.1), avec source,
  directive, applicabilité, surfaces, preuve, état, contrôle, lacune et suite ;
- la synthèse des principes généraux de `code_rule.md` et de ses addenda ;
- la cartographie et la classification des 255 sources historiques, sans
  imposer leur lecture exhaustive ;
- les familles architecturales à extraire, la filiation des règles et les
  critères de conformité ;
- l'obligation de relier les constats de A2–F aux règles pertinentes, puis de
  faire appliquer les règles durant H.

Il serait donc incorrect de prétendre que la matrice est entièrement absente
ou que les règles n'ont été intégrées qu'à travers les tests. La stratégie
retenue par le document est **une traçabilité progressive et proportionnée** :
on ne dépouille pas mécaniquement les 255 fichiers historiques ; on consolide
les directives actives, les règles spécialisées réellement pertinentes et
leurs preuves sur les surfaces examinées.

L'écart réel constaté est opérationnel : pendant les tranches G4.1/G4.2,
les comptes rendus n'ont pas systématiquement indiqué quelles règles du
contrat avaient été revues, quels contrôles les appliquaient, ni si une mise à
jour de règle était nécessaire. Cela rend le suivi moins visible et ne permet
pas de démontrer, tranche par tranche, que l'exigence de traçabilité a été
respectée.

**Décision de suivi :** conserver la doctrine et la matrice existantes, ne pas
lancer un dépouillement exhaustif des archives, et rétablir pour chaque tranche
de correction un court relevé :
`code_rule_review`, `code_rule_update_required`,
`code_rule_reason`, règles/invariants concernés, surfaces, tests ou preuves,
lacunes et statut. Les règles spécialisées ne sont rouvertes que si le code,
un test, un défaut ou une contradiction le justifie.

Le volet Code Rules est donc **intégré au document directeur et à la méthode
normative**, mais la traçabilité de son application aux tranches G4.1/G4.2
doit être complétée. Il n'est ni abandonné ni réputé automatiquement appliqué
par Ruff, Pyright ou pytest.

#### G4.2.6 — traçabilité Code Rules et état après synchronisation

**Revue Code Rules de la tranche :**

- `code_rule_review` : effectuée contre les invariants des sections 3.1, 3.3 et 3.4, ainsi que la procédure de la section 4.
- Règles/invariants appliqués : réutilisation de l'EventBus canonique ; maintien de l'autorité du Scheduler pour le cycle de vie ; précision des types aux frontières ; conservation des modèles métier typés ; tests de régression ciblés ; aucune abstraction parallèle.
- Surfaces : `src/observability/linux_hardware_collector.py`, `tests/observability/test_linux_hardware_collector.py` et `tests/observability/test_cellular_producers.py`.
- `code_rule_update_required` : non, aucune nouvelle règle ni modification de la doctrine n'est justifiée par cette tranche à ce stade.
- `code_rule_reason` : les corrections appliquent des invariants déjà présents ; la question du raccordement au cycle de vie du Scheduler doit être tranchée par l'examen de son contrat réel, et non par l'ajout d'une API supposée.

**État de synchronisation au 2026-12-08 :** l'utilisateur a confirmé un `git pull --ff-only` réussi, avec fast-forward de `22046ad0` à `ee37e2f3`. Les corrections du collecteur matériel, ses tests et la présente mise à jour documentaire sont donc présentes dans son arbre local. Aucun résultat de validation postérieur à ce pull n'a encore été communiqué ; les échecs obtenus avant ce pull portaient sur l'ancien arbre et ne constituent pas une validation ni un verdict sur la version synchronisée.

**Point de méthode à corriger :** le document directeur doit être utilisé avant chaque intervention et mis à jour dans la même unité de travail que le code. Il ne suffit pas d'annoncer qu'il sera consulté ou de reporter sa mise à jour à une reprise ultérieure. Pour chaque tranche, le compte rendu et la modification documentaire doivent être livrés avec le changement correspondant : périmètre, invariants/Code Rules examinés, décisions, preuves réellement disponibles, statut exact et prochaine unité. Les résultats non encore fournis restent explicitement « en attente » ; aucune validation ne doit être déduite d'un pull réussi.

**Statut G4.2.6 :** ouvert — synchronisation confirmée ; validation locale post-pull en attente ; raccordement éventuel au cycle de vie du Scheduler non conclu tant que son contrat existant n'a pas été vérifié.



## 2026-12-08 — Exigence d'extensibilité des producteurs de résultats

### Objectif fonctionnel à intégrer au plan de reprise

Tout élément applicatif capable de produire un résultat exploitable par un
laboratoire doit pouvoir être déclaré, initialisé et étendu selon un mécanisme
commun de génération de producteurs. Le périmètre comprend notamment :

- les graphes et visualisations ;
- les différents types de réponses et sorties structurées ;
- les modèles et scènes 3D ;
- les autres objets, représentations ou résultats fournis par les applications
  et consommables par les laboratoires.

L'objectif est qu'un nouveau moyen de production puisse être ajouté avec un
coût local et prévisible, sans modifier en cascade le cœur de MissiPy ni les
laboratoires consommateurs.

### Orientation technique demandée

L'orientation à étudier est un générateur d'objets/producteurs qui :

- s'appuie sur les métaclasses pour déclarer, caractériser ou initialiser les
  familles de producteurs lorsque cela apporte une valeur réelle ;
- expose les producteurs construits ou disponibles par une interface
  itérative, notamment au moyen de `yield`, afin de permettre leur découverte
  et leur consommation progressive ;
- repose sur des contrats typés communs décrivant les capacités, les entrées,
  les résultats, les dépendances et le cycle de vie des producteurs ;
- permet aux laboratoires de consommer les résultats sans dépendre des détails
  d'implémentation de l'application productrice ;
- soumet les classes, extensions et nouveaux producteurs aux Code Rules,
  contrôles statiques, tests de contrats et validations du
  `DEVELOPMENT_CONTRACT`.

### Garde-fous architecturaux

Cette exigence fixe le résultat attendu, pas encore le choix définitif de
l'implémentation. La conception devra comparer métaclasses, fabriques,
générateurs Python et mécanismes de découverte déjà présents dans le dépôt.
Les métaclasses ne seront pas imposées à toutes les classes si une solution
plus simple respecte les mêmes contrats.

Le mécanisme ne doit pas devenir un second Scheduler, un registre parallèle
ou un nouveau bus. Le Scheduler conserve l'autorité d'orchestration et de
cycle de vie qui lui appartient ; EventBus reste le transport canonique
lorsqu'une communication cellulaire est nécessaire. La découverte et la
construction des producteurs ne doivent pas déclencher implicitement des
travaux coûteux ou des effets de bord non maîtrisés.

Les Code Rules sont appliquées au développement et à la validation des
producteurs. Elles ne doivent pas être confondues avec une exécution dynamique
de l'ensemble des contrôles de développement dans le runtime de production.

### Critères d'acceptation à inscrire dans le plan

1. Un producteur de chaque famille représentative (graphe, réponse, modèle 3D)
   peut être déclaré et exposé par le mécanisme commun.
2. Un laboratoire peut découvrir et consommer ces producteurs via les contrats
   communs, sans importer leurs implémentations concrètes.
3. L'ajout d'un producteur ne nécessite pas de modification du cœur ni des
   consommateurs existants, hors évolution explicite d'un contrat partagé.
4. Les types, erreurs, dépendances, capacités et cycles de vie sont explicites
   et vérifiés.
5. Les tests démontrent l'itération `yield`, la découverte, l'initialisation,
   l'isolation des extensions défaillantes et la compatibilité des producteurs.
6. Ruff, Pyright, les tests de règles et les tests comportementaux couvrent
   les nouvelles classes et leur intégration.
7. Le mécanisme est validé de bout en bout avec au moins une extension ajoutée
   sans modification du noyau ni du laboratoire consommateur.

**Position dans le plan :** cette exigence est ajoutée au périmètre de
consolidation des Code Rules et de préparation de la reprise du développement.
Après la clôture ordonnée de G, elle devient un chantier architectural dédié
à traiter avant ou au début de la reprise des fonctionnalités qui produisent
des résultats pour les laboratoires.

**Statut :** exigence fonctionnelle acceptée par le mainteneur ; conception
technique et audit des mécanismes existants à réaliser. Aucun code de plugin
ou de métaclasse n'est déclaré implémenté à ce stade.

**Revue Code Rules :**
- `code_rule_review` : principes de typage explicite, contrats, composition,
  responsabilités uniques, absence d'abstraction parallèle, tests et
  validation progressive.
- `code_rule_update_required` : non à ce stade ; l'exigence applique et
  précise les principes existants.
- `code_rule_reason` : le besoin porte sur l'extensibilité des producteurs ;
  les règles existantes suffisent à cadrer l'étude. Le choix métaclasse /
  fabrique / générateur sera arbitré après examen du code réel.


#### G4.2.6 — examen du cycle de vie réel du Scheduler

L'examen direct de `src/kernel/scheduler.py`, des contrats de télémétrie,
du collecteur matériel, du Launcher et de `src/kernel/lifecycle.py` établit
les faits suivants :

- `Scheduler.__init__` accepte `hardware_collector: object | None` et
  conserve cette référence ; il n'accepte aucun paramètre
  `operational_interval`.
- `Scheduler.run()` publie l'inventaire runtime et démarre uniquement sa
  tâche d'horloge de contexte. Il ne lance ni
  `KernelTelemetry.start()`, ni `LinuxHardwareCollector.start()`.
- `Scheduler._finalize()` annule uniquement l'horloge de contexte ; il
  n'appelle pas les méthodes `stop()` des producteurs.
- `KernelTelemetry` et `LinuxHardwareCollector` exposent chacun des méthodes
  `start(event_bus, interval_seconds=...)` et `stop()`.
- Le contrat `TelemetryRecorder` ne décrit que l'enregistrement des mesures
  et les snapshots ; il n'inclut pas le cycle de publication périodique.
- `Launcher` démarre et arrête les `ComponentProxy` et son
  `EventRecorder`. Son `LifecycleManager` enregistre des handlers d'états
  LOAD/START/STOP/ERROR/TICK ; il ne démarre pas les deux producteurs
  cellulaires.
- Le constructeur du Scheduler et les tests
  `tests/observability/test_cellular_producers.py` sont donc désynchronisés :
  les tests passent un argument inexistant et attendent une gestion du cycle
  de vie que l'implémentation ne réalise pas. Le test unitaire du collecteur
  compare aussi `component_id` à `COMPONENT_ID`, alors que le contrat
  actuel ajoute l'identifiant de l'hôte.

**Conclusion de revue :** les échecs de ces tests ne prouvent pas que les
corrections de snapshots typés sont erronées. Ils révèlent une incohérence
entre le comportement attendu par les tests et le cycle de vie effectivement
implémenté. Le besoin de publication cellulaire périodique est réel dans le
périmètre de Cell Lens, mais son propriétaire doit rester le Scheduler,
conformément à l'invariant d'orchestration du projet.

**Suite de G4.2.6 :** corriger cette incohérence en réutilisant le Scheduler
comme autorité de démarrage et d'arrêt, sans ajouter de manager ou de
paramètre fictif. Le contrat des producteurs doit être typé et compatible
avec les capacités réellement fournies ; le contrat général
`TelemetryRecorder` ne doit pas être élargi artificiellement si seuls les
producteurs cellulaires ont un cycle de publication. Les tests doivent couvrir
le démarrage, la publication sur l'EventBus canonique, l'arrêt propre et
l'absence de tâche orpheline. L'identifiant de composant du collecteur doit
être testé selon son contrat hôte-spécifique.

**Revue Code Rules :**
- `code_rule_review` : sections 3.1, 3.3, 3.4 et procédure 4 ; autorité
  Scheduler, contrat explicite, typage précis, tests alignés sur le code et
  absence de manager parallèle.
- `code_rule_update_required` : non ; la doctrine actuelle couvre déjà ce
  cas.
- `code_rule_reason` : l'écart vient de l'implémentation et des tests, pas
  d'une règle manquante.

**Statut :** analyse du contrat effectuée ; correction du cycle de vie et
validation locale encore à réaliser. G4.2.6 reste ouvert.


#### G4.2.6 — correction du cycle de vie des producteurs cellulaires

À la suite de l'examen du contrat réel, le Scheduler reprend explicitement
l'autorité de démarrage et d'arrêt des producteurs cellulaires déjà présents :

- le constructeur accepte désormais un intervalle commun
  `cellular_interval`, strictement positif, et un
  `LinuxHardwareCollector | None` précisément typé ;
- le Scheduler démarre le producteur `KernelTelemetry` lorsqu'il utilise
  l'implémentation cellulaire canonique, ainsi que le collecteur matériel
  lorsqu'il lui est fourni ;
- le démarrage a lieu dans le cycle de vie de `Scheduler.run()` ;
- `_finalize()` arrête les producteurs, même lorsque la boucle du Scheduler
  se termine par une erreur ; les erreurs d'arrêt sont isolées et conservées
  dans les erreurs d'observation ;
- le Launcher construit le collecteur Linux et le fournit au Scheduler :
  il reste responsable du bootstrap, tandis que le Scheduler demeure
  responsable de son exécution et de son arrêt ;
- les tests n'utilisent plus le paramètre inexistant
  `operational_interval` et tiennent compte de l'identifiant matériel
  qualifié par hôte (`component:linux-hardware-collector:<host>`) ;
- les tests filtrent les publications des producteurs parmi les autres états
  du Scheduler, puis vérifient leur passage par l'EventBus et le journal
  Cell Lens.

Aucun nouveau manager ni bus n'est ajouté. Le contrat général
`TelemetryRecorder` reste limité à l'enregistrement des mesures ; le cycle
de publication périodique n'est pas artificiellement imposé aux implémentations
de télémétrie qui ne le fournissent pas.

**Fichiers modifiés :**
- `src/kernel/scheduler.py` ;
- `src/kernel/launcher.py` ;
- `tests/observability/test_cellular_producers.py`.

**Revue Code Rules :**
- `code_rule_review` : sections 3.1, 3.3 et 3.4 ; propriété du cycle de vie
  par le Scheduler, bootstrap limité du Launcher, EventBus canonique,
  typage précis, arrêt propre et tests comportementaux.
- `code_rule_update_required` : non.
- `code_rule_reason` : le comportement attendu découle des invariants
  existants ; aucune règle supplémentaire n'est nécessaire.
- Contrôles attendus : tests des deux modules observabilité, Ruff sur les
  sources/tests touchés, Pyright sur les sources touchées.

**Validation locale communiquée :**
- tests ciblés : **9 passed** (`test_linux_hardware_collector.py` et
  `test_cellular_producers.py`) ;
- Pyright sur les fichiers ciblés : **0 erreur, 0 avertissement,
  0 information** ;
- Ruff : 8 diagnostics initiaux : trois imports non triés, trois captures
  larges d'exception, une simplification de monkeypatch et un formatage
  du bloc d'imports matériel.

**Traitement des diagnostics Ruff :** imports remis en ordre, imports du
contrat matériel formatés, monkeypatch remplacé par `dict`. Les quatre
captures de `Exception` sont intentionnelles : elles isolent les erreurs
d'observation afin qu'elles ne bloquent ni l'ordonnancement, ni l'arrêt des
autres producteurs, ni les cycles de publication suivants. Des exemptions
`BLE001` locales et commentées documentent cette frontière de résilience.

**Validation finale communiquée après synchronisation :**
- `tests/observability/test_linux_hardware_collector.py` et
  `tests/observability/test_cellular_producers.py` : **9 passed** ;
- Ruff sur les cinq fichiers concernés : **All checks passed** ;
- Pyright sur les quatre fichiers concernés : **0 erreur, 0 avertissement,
  0 information**.

**Statut :** G4.2.6 est **validé et clôturé**. Le démarrage, la publication
sur l'EventBus canonique, le passage vers le journal Cell Lens et l'arrêt
des producteurs cellulaires sont couverts par les tests ciblés ; les
contrôles statiques ciblés sont propres.


**Précision de portée pour la future architecture de générateurs :** le
raccordement explicite de `KernelTelemetry` et de
`LinuxHardwareCollector` au Scheduler corrige le cycle de vie des deux
producteurs actuellement identifiés. Il ne constitue pas l'architecture
générique de plugins demandée dans l'exigence précédente. La conception du
générateur commun devra remplacer cette croissance de dépendances concrètes
par une découverte et une exposition contractuelles des producteurs, tout en
laissant au Scheduler le démarrage, l'arrêt et l'orchestration. Cette
généralisation reste planifiée après la clôture ordonnée de G ; elle ne doit
pas être anticipée par un registre parallèle improvisé dans G4.2.6.


### G4.2.7 — Contrat EventBus canonique de KernelTelemetry

La revue des frontières de publication a révélé une exception restante :
`KernelTelemetry` déclarait son propre Protocol local
`CellEventPublisher`, alors que le Scheduler lui transmet déjà l'instance
`kernel.event_bus.EventBus` canonique et que le collecteur matériel utilise
directement ce même contrat.

Correction appliquée dans `src/observability/telemetry.py` :

- suppression du Protocol local redondant ;
- annotation de `start()`, `publish_cell_state()` et
  `_publish_loop()` avec `EventBus` ;
- suppression de l'import `Any` inutilisé ;
- modernisation de l'horodatage avec `datetime.UTC`, cohérente avec les
  autres composants observabilité.

Le comportement de publication reste inchangé : les événements cellulaires
continuent d'être publiés sur le bus canonique, en diffusion, et les erreurs
de publication restent isolées dans la boucle du producteur. Aucun nouveau
bus, Protocol, manager ou chemin d'orchestration n'est introduit.

**Fichier modifié :** `src/observability/telemetry.py`.

**Validation locale attendue :** module
`tests/observability/test_cellular_producers.py`, Ruff sur
`src/observability/telemetry.py` et le test ciblé, puis Pyright sur la
source. La validation comportementale et statique reste en attente de
confirmation locale.

**Statut :** correction préparée ; G4.2.7 reste ouvert jusqu'à réception
des résultats ciblés.


#### Ajustements Ruff après validation locale

La première validation locale a confirmé les quatre tests ciblés et zéro
diagnostic Pyright. Ruff a signalé deux points dans
`src/observability/telemetry.py` :

- la capture large dans la boucle périodique est conservée et explicitement
  justifiée : une erreur de publication ne doit pas arrêter les cycles suivants ;
- le suivi du maximum de queue utilise désormais `max()`.

Ces ajustements ne changent pas le comportement. La revalidation Ruff est
requise avant clôture de G4.2.7.


**Validation finale communiquée le 2026-12-08 :**
- `tests/observability/test_cellular_producers.py` : **4 passed** ;
- Ruff sur `src/observability/telemetry.py` et `tests/observability/test_cellular_producers.py` : **All checks passed** ;
- Pyright sur `src/observability/telemetry.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.7 est **validé et clôturé**. Le contrat de publication de `KernelTelemetry` est aligné sur l'EventBus canonique ; les tests comportementaux et les contrôles statiques ciblés sont propres.

### G4.2.8 — Typage du retour d'acquisition memfd sur EventBus

L'examen de la frontière de transport memfd a relevé une méthode publique
dont le comportement était déjà explicite et testé, mais dont le contrat
statique restait incomplet : `EventBus.acquire_data_blocks()` retournait
un `CellMessageMemfdConsumer` sans l'indiquer dans sa signature.

Correction appliquée dans `src/kernel/event_bus.py` :

- ajout d'une importation sous `TYPE_CHECKING` du type
  `CellMessageMemfdConsumer` ;
- annotation du retour de `acquire_data_blocks()` avec ce type concret ;
- conservation de l'import local à l'exécution, afin de préserver la
  frontière d'import différé et d'éviter de charger l'adaptateur memfd
  lorsque l'acquisition n'est pas utilisée.

Aucun comportement de transport, de duplication de descripteur, de transfert
de propriété ou de fermeture n'est modifié. Aucun nouveau Protocol, bus ou
registre n'est introduit.

**Couverture existante identifiée :**
- acquisition d'un bloc ciblé ;
- duplication et acquisition pour chaque destinataire d'une diffusion ;
- nettoyage des livraisons non réclamées au désabonnement ;
- transfert memfd sur requête/réponse corrélée ;
- libération après expiration d'une requête ;
- contrat du consommateur dans
  `tests/runtime/test_cell_message_memfd.py`.

**Fichier source modifié :** `src/kernel/event_bus.py`.

**Validation locale attendue :**
- `tests/kernel/test_event_and_dispatcher.py` ;
- `tests/runtime/test_cell_message_memfd.py` ;
- Ruff sur la source et les tests concernés ;
- Pyright sur `src/kernel/event_bus.py`.

**Statut :** correction préparée ; G4.2.8 reste ouvert jusqu'à réception
des résultats de validation locale.

#### Ajustements Ruff après première validation locale

Les 22 tests ciblés passent et Pyright signale zéro erreur. Ruff a toutefois
identifié sept diagnostics de style dans les trois fichiers contrôlés :
imports à réordonner, usage déprécié de `typing.DefaultDict`, alias
`asyncio.TimeoutError` et context managers imbriqués.

Corrections appliquées sans changement fonctionnel :
- annotation du dictionnaire d'observateurs avec
  `collections.defaultdict`, déjà utilisé à l'exécution ;
- remplacement de `asyncio.TimeoutError` par `TimeoutError` ;
- remise en ordre des imports ;
- regroupement des deux acquisitions broadcast dans un unique `with`.

La validation Ruff, les tests et Pyright doivent être rejoués sur cette
version synchronisée avant clôture de G4.2.8.

Une revalidation a confirmé 22 tests réussis et zéro diagnostic Pyright. Ruff
ne signalait plus qu'un tri du bloc d'import de `tests/runtime/test_cell_message_memfd.py`.
L'ordre a été ajusté en tenant compte du classement des modules effectué par Ruff.
La dernière vérification Ruff sur ce fichier reste à effectuer avant clôture.




La première tentative de réordonnancement n'a pas satisfait Ruff : le module tiers
`pytest` doit précéder les imports du projet. Le bloc a été corrigé dans cet ordre ;
la vérification Ruff finale reste en attente.


La correction exacte produite par `ruff check --fix` a montré que le dernier `I001`
venait uniquement d'une ligne blanche supplémentaire entre le bloc d'import et
`pytestmark`. Cette ligne a été retirée ; validation Ruff finale encore attendue.


**Validation finale communiquée le 2026-12-08 :**
- `tests/kernel/test_event_and_dispatcher.py` et
  `tests/runtime/test_cell_message_memfd.py` : **22 passed** ;
- Ruff sur les fichiers concernés : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement,
  0 information**.

**Statut :** G4.2.8 est **validé et clôturé**. Le retour du consommateur
memfd est désormais explicitement typé, sans modifier le cycle de vie des
blocs ni introduire de nouveau mécanisme de transport.


### G4.2.9 — Préservation de l'erreur primaire pendant le rollback memfd

La revue du chemin d'échec de
`CellMessageMemfdConsumer.acquire()` a identifié un défaut de robustesse :
si une duplication échouait après plusieurs acquisitions réussies, une
exception levée pendant la fermeture de rollback interrompait le nettoyage
des duplicatas restants et remplaçait l'exception primaire de duplication.

Correction dans `src/runtime/cell_message_memfd.py` :

- le rollback tente désormais la fermeture de chaque duplicata acquis ;
- les erreurs de fermeture sont collectées sans interrompre les tentatives
  suivantes ;
- l'exception primaire est relancée et les échecs de nettoyage lui sont
  ajoutés comme notes diagnostiques ;
- aucun changement au transfert de propriété ou au cycle de vie normal des
  descripteurs.

Régression ajoutée dans
`tests/runtime/test_cell_message_memfd.py` : une troisième duplication
échoue après deux réussites ; la fermeture du premier duplicata échoue
également. Le test vérifie que le second duplicata est tout de même fermé,
que l'exception de duplication reste l'exception principale et que l'échec
de nettoyage est conservé dans ses notes.

**Validation locale attendue :** tests ciblés memfd, Ruff sur la source et
le test, puis Pyright sur `src/runtime/cell_message_memfd.py`.
**Statut :** correction préparée ; G4.2.9 reste ouvert jusqu'à validation
locale.


#### Ajustements Ruff après première validation locale

Les sept tests ciblés passent et Pyright ne signale aucun diagnostic. Ruff a
identifié six points dans `src/runtime/cell_message_memfd.py` : import de
`Iterable` à moderniser, annotations forward inutilement citées, usage du
type `Self` pour `__enter__`, et deux captures larges dans les chemins de
fermeture.

Corrections publiées :
- import de `Iterable` depuis `collections.abc` ;
- annotations de retour modernisées grâce à `from __future__ import annotations`
et au type `Self` ;
- exemptions `BLE001` locales et commentées : le rollback et la fermeture
doivent continuer à traiter tous les descripteurs même si une fermeture
individuelle échoue, puis conserver les erreurs pour diagnostic.

**Validation après ces ajustements :** en attente de relecture locale.
G4.2.9 reste ouvert jusqu'à confirmation des tests, de Ruff et de Pyright.


**Validation finale communiquée le 2026-12-08 :**
- `tests/runtime/test_cell_message_memfd.py` : **7 passed** ;
- Ruff sur `src/runtime/cell_message_memfd.py` et
  `tests/runtime/test_cell_message_memfd.py` : **All checks passed** ;
- Pyright sur `src/runtime/cell_message_memfd.py` : **0 erreur,
  0 avertissement, 0 information**.

**Statut :** G4.2.9 est **validé et clôturé**. Le rollback tente toutes
les fermetures, conserve l'exception primaire et ajoute les échecs de
nettoyage comme notes diagnostiques.

### G4.2.10 — Préservation de l'erreur primaire pendant le rollback memfd de l'EventBus

La revue du chemin de duplication dans
`EventBus._prepare_memfd_deliveries()` a identifié le même défaut de
robustesse que celui corrigé côté consommateur en G4.2.9 : une fermeture de
rollback pouvait interrompre le nettoyage des autres duplicatas et remplacer
l'erreur primaire de duplication.

Correction dans `src/kernel/event_bus.py` :

- ajout d'un nettoyage de rollback commun aux deux niveaux de duplication
  (blocs d'un destinataire et destinataires déjà préparés) ;
- tentative de fermeture de chaque duplicata même si une fermeture échoue ;
- conservation de l'exception primaire de duplication ;
- ajout des erreurs de nettoyage comme notes diagnostiques sur l'exception
  primaire.

La correction ne modifie ni le routage EventBus, ni les destinataires, ni le
transfert de propriété des blocs en fonctionnement normal. Elle n'ajoute aucun
bus, registre ou mécanisme de transport.

Une régression dans
`tests/kernel/test_event_and_dispatcher.py` simule une diffusion vers deux
destinataires et deux blocs : la quatrième duplication échoue après trois
réussites, puis une fermeture de rollback échoue. Le test vérifie que les
autres duplicatas sont tout de même fermés, que l'erreur de duplication reste
l'erreur principale et que l'échec de nettoyage est conservé dans ses notes.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits source et test :**
- `264aee2cacdf43b7b6923281017077eeb6845d2b` — correction du rollback ;
- `416ac3089a166e04f5adddc4ac51492fa9498d2d` — test de régression ;
- `551188c831d8241304de8000d02f46fd8aa69513` — formatage du test.

**Validation locale :** en attente de synchronisation et de résultats
communiqués par le mainteneur. Contrôles attendus : tests
`tests/kernel/test_event_and_dispatcher.py` et
`tests/runtime/test_cell_message_memfd.py`, Ruff sur les deux fichiers
source/test touchés, puis Pyright sur `src/kernel/event_bus.py`.

**Validation mainteneur :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` : 24 tests réussis ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` : aucune anomalie ;
- `pyright src/kernel/event_bus.py` : 0 erreur, 0 avertissement, 0 information.

**Statut :** G4.2.10 validé et clôturé.

### G4.2.11 — Fermeture exhaustive des livraisons memfd en attente à l'arrêt EventBus

L'examen du chemin de fermeture a identifié un défaut distinct du rollback de
duplication traité en G4.2.10 : `EventBus._close_blocks()` interrompait la
fermeture au premier descripteur en erreur. De plus, `EventBus.close()`
pouvait s'arrêter sur une livraison et laisser les autres références en
attente dans sa table de propriété.

Correction dans `src/kernel/event_bus.py` :

- `_close_blocks()` tente la fermeture de chaque bloc de son lot ;
- les échecs de fermeture sont remontés ensemble dans un `ExceptionGroup`,
  sans empêcher les tentatives suivantes ;
- `EventBus.close()` extrait toutes les références encore détenues, vide la
  table de livraisons, puis effectue une fermeture exhaustive en une opération ;
- les descripteurs dont la fermeture a échoué restent signalés dans le groupe
  d'exceptions, tandis que les autres sont effectivement fermés.

La régression dans `tests/kernel/test_event_and_dispatcher.py` prépare deux
blocs pour deux destinataires, injecte un échec sur la deuxième fermeture et
vérifie que les quatre fermetures sont tentées, que les trois autres
descripteurs sont fermés et que la table de propriété a été vidée.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `5f7d72d32bd832c9ffe44772a2a9f16c150790dd` — fermeture exhaustive d'un lot ;
- `69c6fc8aef2b824855c6ab244a97b24b0b37047c` — fermeture globale exhaustive ;
- `4a4e37d764b9d81ec1ed6782afd2d62ff3275e78` — régression de fermeture ;
- `1b848f7517dbb613bae5e305b3dc943a91b6a576` — correction du fixture de duplication.

**Validation locale :** en attente de synchronisation et de résultats
communiqués par le mainteneur. Contrôles attendus : tests
`tests/kernel/test_event_and_dispatcher.py` et
`tests/runtime/test_cell_message_memfd.py`, Ruff sur
`src/kernel/event_bus.py` et `tests/kernel/test_event_and_dispatcher.py`,
puis Pyright sur `src/kernel/event_bus.py`.

**Correction finale du test :** le commit `2807b1f2f743857aede74bd9cb1499f00fa6f3c3` retire un échappement littéral accidentel en fin de fichier, qui empêchait la collecte du test.

**Validation mainteneur communiquée le 2026-12-08 après synchronisation :**
- `tests/kernel/test_event_and_dispatcher.py` et
  `tests/runtime/test_cell_message_memfd.py` : **25 passed** ;
- Ruff sur `src/kernel/event_bus.py` et
  `tests/kernel/test_event_and_dispatcher.py` : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement,
  0 information**.

**Statut :** G4.2.11 est **validé et clôturé**. La fermeture exhaustive
des livraisons memfd en attente à l'arrêt de l'EventBus est couverte par la
régression et les contrôles comportementaux et statiques ciblés.



### G4.2.12 — Fermeture exhaustive des livraisons memfd au désabonnement d'un composant

L'examen de `EventBus.unsubscribe_component()` a révélé que la méthode
fermait les livraisons en attente événement par événement. Si la fermeture
d'un bloc échouait pour un événement, l'exception interrompait la boucle :
les livraisons du même composant pour les événements suivants restaient
alors dans la table de propriété et leurs descripteurs n'étaient pas traités.

Correction dans `src/kernel/event_bus.py` :

- extraction de toutes les références memfd détenues pour le composant ;
- retrait de ces références de chaque entrée de livraison avant toute
  fermeture ;
- fermeture du lot complet via `_close_blocks()`, qui tente chaque
  descripteur et agrège les erreurs ;
- conservation des livraisons des autres composants, qui restent sous la
  propriété de l'EventBus.

La régression dans `tests/kernel/test_event_and_dispatcher.py` prépare
deux événements diffusés à deux destinataires, injecte un échec sur la
première fermeture du composant désabonné et vérifie que la deuxième
fermeture est tout de même tentée, que les entrées du composant sont retirées
et que les livraisons de l'autre destinataire restent disponibles jusqu'à
la fermeture du bus.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `206fc1f4cbd3c8c9244b8e8f5c6711b3f9acb2ed` — fermeture exhaustive au désabonnement ;
- `075f8f9d1c091cf537fd5016431a62b12097d25b` — test de régression.

**Validation locale attendue après synchronisation :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Validation mainteneur communiquée le 2026-12-08 après synchronisation :**
- `tests/kernel/test_event_and_dispatcher.py` et
  `tests/runtime/test_cell_message_memfd.py` : **26 passed** ;
- Ruff sur `src/kernel/event_bus.py` et
  `tests/kernel/test_event_and_dispatcher.py` : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement,
  0 information**.

**Statut :** G4.2.12 est **validé et clôturé**. Le désabonnement extrait
toutes les livraisons du composant avant la fermeture exhaustive ; les
livraisons des autres composants restent détenues par l'EventBus.


### G4.2.13 — Nettoyage de la copie consommateur si la libération EventBus échoue

L'examen de `EventBus.acquire_data_blocks()` a révélé un défaut de
nettoyage après acquisition : le consommateur duplique correctement les
descripteurs, mais si la fermeture des références encore détenues par
l'EventBus échoue ensuite, l'exception empêche de retourner le consommateur.
Ses duplicatas restent alors ouverts sans être remis à l'appelant.

Correction dans `src/kernel/event_bus.py` :

- si la fermeture des références EventBus échoue après acquisition, fermer
  également les duplicatas détenus par le consommateur avant de relancer
  l'exception primaire ;
- si cette fermeture secondaire échoue, conserver l'erreur primaire et
  ajouter l'échec secondaire comme note diagnostique ;
- conserver dans la table EventBus la livraison dont la fermeture a échoué,
  afin que son propriétaire puisse retenter le nettoyage via les chemins
  existants (`close`, désabonnement ou annulation).

La régression dans `tests/kernel/test_event_and_dispatcher.py` injecte un
échec de fermeture sur la référence EventBus après la duplication du
consommateur. Elle vérifie que la copie consommateur est fermée, que la
référence EventBus reste détenue pour nettoyage ultérieur et que le bloc
producteur reste valide.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `c08fdf89cafac60353bc673fffcb1b20623a8ea2` — nettoyage de la copie consommateur ;
- `f1031d1b599397d22b43078c0a2a7c22746014d1` — ajout de la régression ;
- `9d57bc9b21b87b111e16e796b1e4d002cc944d8b` — conversion du test en scénario asynchrone.
- `361c072f20617f792f731fc72c3c5d1708588cc4` — justification locale de la capture large dans le nettoyage.

**Validation locale attendue après synchronisation :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Première validation mainteneur communiquée le 2026-12-08 :**
- les deux modules de tests ciblés : **27 passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement, 0 information** ;
- Ruff a signalé une directive `noqa: BLE001` devenue inutile sur la capture de l'erreur primaire.

La directive inutile a été retirée dans le commit
`ee21aaac6cbf32c59cb3a18ff7539c3eaa276dfa`. Les tests et Pyright sont
déjà verts sur la version précédente ; la revalidation Ruff reste attendue
sur cette correction de style avant clôture de G4.2.13.

**Validation finale mainteneur communiquée le 2026-12-08 après correction Ruff :**
- `tests/kernel/test_event_and_dispatcher.py` et
  `tests/runtime/test_cell_message_memfd.py` : **27 passed** ;
- Ruff sur `src/kernel/event_bus.py` et
  `tests/kernel/test_event_and_dispatcher.py` : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement,
  0 information**.

La directive `noqa: BLE001` devenue inutile a été retirée dans le commit
`ee21aaac6cbf32c59cb3a18ff7539c3eaa276dfa`. La revalidation Ruff confirme
que les deux fichiers sont propres.

**Statut :** G4.2.13 est **validé et clôturé**. L'échec de libération
EventBus après acquisition ne laisse plus de duplicatas consommateur ouverts
sans propriétaire ; l'erreur primaire et la possibilité de nettoyage
ultérieur sont préservées.


### G4.2.14 — Refus des identifiants d'événement déjà associés à une livraison memfd

L'examen de `EventBus.publish()` a révélé qu'une seconde publication pouvait
réutiliser l'identifiant d'un événement dont une livraison memfd était encore
en attente. La table `_memfd_deliveries`, indexée par cet identifiant, était
alors remplacée par les nouveaux duplicatas : les références de la première
publication perdaient leur propriétaire et ne pouvaient plus être acquises
ni nettoyées par les chemins normaux.

Ce cas est possible même si `Event` est immuable : ses méthodes de copie,
notamment `with_request()` et `with_source()`, conservent l'identifiant.

Correction dans `src/kernel/event_bus.py` :
- avant toute nouvelle préparation de livraison, refuser une publication
  lorsque le même identifiant possède encore des livraisons memfd en attente ;
- ne pas modifier la table existante et ne pas créer de nouveaux duplicatas
  en cas de collision.

Régression dans `tests/kernel/test_event_and_dispatcher.py` : la première
publication est conservée ; une seconde publication avec le même identifiant
est refusée ; le destinataire acquiert toujours le contenu initial et le
producteur reste valide.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `3da701c94b379d7202909b335d87b2f37eaba9f0` — protection contre la collision ;
- `7e33d527e13a4ac917fd1dc508a963dc81f48036` — test de régression.

**Validation locale attendue après synchronisation :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Validation mainteneur communiquée le 2026-12-08 :**
- `tests/kernel/test_event_and_dispatcher.py` et
  `tests/runtime/test_cell_message_memfd.py` : **28 passed** ;
- Ruff sur `src/kernel/event_bus.py` et
  `tests/kernel/test_event_and_dispatcher.py` : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement,
  0 information**.

**Statut :** G4.2.14 est **validé et clôturé**. Une publication ne peut
plus remplacer une livraison memfd encore en attente sous le même identifiant ;
la première livraison reste acquérable et nettoyable.


### G4.2.15 — Conservation de propriété après échec d'annulation d'une livraison memfd

L'examen de `EventBus.cancel_data_delivery()` a révélé que la méthode
retirait la livraison de `_memfd_deliveries` avant de fermer ses descripteurs.
Si une fermeture échouait, les références restantes perdaient leur propriétaire
et ne pouvaient plus être nettoyées via l'EventBus.

Correction dans `src/kernel/event_bus.py` :
- récupérer les blocs en attente sans retirer immédiatement l'entrée ;
- tenter la fermeture exhaustive avec `_close_blocks()` ;
- ne retirer le destinataire et l'entrée d'événement qu'après réussite complète ;
- en cas d'échec partiel, conserver la livraison pour permettre une nouvelle
tentative. Les blocs déjà fermés tolèrent une fermeture répétée.

Régression dans `tests/kernel/test_event_and_dispatcher.py` : deux blocs sont
livrés ; la fermeture du premier échoue tandis que le second est fermé. Le test
vérifie que la livraison reste détenue, puis qu'une seconde annulation fermele descripteur restant et retire l'entrée sans invalider les blocs producteurs.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `e2cfc39bbd00a4e89b63cb065a8acd4b46237ae7` — conservation de propriété ;- `740e37d8f8acc79f6b1f9188904b63bce0a69136` — test de régression.

**Validation locale attendue après synchronisation :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Validation locale reçue :**- tests ciblés : **29 passed** ;
- Ruff : **All checks passed** ;
- Pyright : **0 errors, 0 warnings, 0 informations**.

**Statut :** G4.2.15 validé et clôturé.


### G4.2.16 — Préservation du timeout et de l'annulation pendant le nettoyage memfd
L'examen de `EventBus.request()` a révélé que l'échec de
`cancel_data_delivery()` dans les branches timeout ou annulation pouvait
remplacer l'exception de terminaison initiale par une erreur de nettoyage.
Cela masquait notamment un `TimeoutError` ou un `CancelledError` au code appelant.

Correction dans `src/kernel/event_bus.py` :
- conserver l'exception de timeout ou d'annulation comme erreur principale ;- tenter le nettoyage de la livraison memfd ;
- ajouter l'échec éventuel du nettoyage comme note diagnostique ;
- relancer l'exception de terminaison initiale.

Régression paramétrée dans `tests/kernel/test_event_and_dispatcher.py` :
les scénarios timeout et annulation injectent une erreur de fermeture du bloc.
Ils vérifient que l'appelant reçoit toujours le type de terminaison attendu et
que le bloc producteur reste valide.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `8f58eff8233e2672a73404f76e70de1277c624b2` — préservation de la terminaison ;
- `04a2256adc312504bd1f56ffbe6296f7ea876c5c` — tests timeout/annulation.

**Validation locale attendue après synchronisation :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Validation locale reçue :**
- tests ciblés : **31 passed** ;
- Ruff : **All checks passed** après correction B009 ;
- Pyright : **0 errors, 0 warnings, 0 informations**.

**Statut :** G4.2.16 validé et clôturé.


### G4.2.17 — Préservation de l'erreur primaire lors du nettoyage d'une création memfd

L'examen de `MemfdDataBlock.create()` a révélé que si la construction du
`DataHandle` ou une autre étape de création échouait, l'appel direct à
`os.close(fd)` dans le bloc de nettoyage pouvait lui-même échouer et remplacer
l'erreur initiale. Le diagnostic présenté à l'appelant ne décrivait alors plus
la cause réelle de l'échec de création.

Correction dans `src/runtime/memfd_data_block.py` :
- capturer l'erreur primaire de création ;
- tenter la fermeture du descripteur nouvellement créé ;
- ajouter toute erreur de fermeture comme note diagnostique à l'erreur primaire ;
- relancer l'erreur primaire sans la remplacer.

Régression dans `tests/runtime/test_memfd_data_block.py` : une création avec
un producteur invalide déclenche une erreur de validation après création du
memfd ; la fermeture est ensuite simulée en échec. Le test vérifie que
`DataHandleValidationError` reste l'erreur levée et que l'échec de fermeture
est présent dans ses notes.

**Fichiers modifiés :**
- `src/runtime/memfd_data_block.py` ;
- `tests/runtime/test_memfd_data_block.py`.

**Commits :**
- `0b3be39daaba3d32d008546a081688839978f095` — préservation de l'erreur primaire ;
- `2c1e5db84f28ad5bad5b6a89be3f60f06e769c7f` — test de régression.

**Validation locale attendue après synchronisation :**
- `python -m pytest -q tests/runtime/test_memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/memfd_data_block.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/memfd_data_block.py`.

**Statut :** correction publiée ; G4.2.17 reste ouvert jusqu'à réception
des résultats de validation locale.


**Première validation mainteneur communiquée :**
- tests ciblés : **37 passed** ;
- Pyright sur `src/runtime/memfd_data_block.py` : **0 errors, 0 warnings, 0 informations** ;
- Ruff a signalé neuf points de style dans les deux fichiers : tri des imports,
  annotations différées, usage de `Self`, expression isolée dans
  `__enter__` et alias `datetime.UTC`.

Corrections Ruff publiées :
- annotations de retour modernisées et `Self` utilisé pour `__enter__` ;
- vérification explicite de l'état fermé dans `__enter__`, sans expression
  isolée ;
- usage de `datetime.UTC` ;
- réorganisation des imports dans le code et le test.

Le test de comportement et Pyright sont déjà verts sur la version validée ;
la revalidation Ruff après ces corrections reste attendue avant clôture.


**Correction Ruff complémentaire — 2026-12-08 :** la première réorganisation
des imports du test n'avait pas respecté l'ordre exact attendu par Ruff
(`force-sort-within-sections`). Le bloc est désormais ordonné avec les imports
`import` avant `from` dans la même section. Commit :
`2b0ea2e11cf347632db53441eb792d3e53238837`. La validation Ruff finale reste
attendue après synchronisation.

**Clôture G4.2.17 — validation mainteneur communiquée le 2026-12-08 :**
- tests ciblés : **37 passed** ;
- Ruff sur les deux fichiers : **All checks passed** ;
- Pyright sur `src/runtime/memfd_data_block.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.17 est **validé et clôturé**.

### G4.2.18 — Conservation des livraisons memfd après échec de fermeture de l'EventBus

L'examen de `EventBus.close()` a révélé que la table
`_memfd_deliveries` était vidée avant la fermeture effective des
descripteurs. En cas d'échec de fermeture, les références restantes
perdaient leur propriétaire ; un nouvel appel à `close()` ne pouvait donc
pas retenter leur libération.

Correction publiée dans `src/kernel/event_bus.py` :
- tenter la fermeture de chaque descripteur de chaque destinataire ;
- retirer les références dont la fermeture a réussi ;
- conserver dans `_memfd_deliveries` uniquement les références dont la
  fermeture a échoué ;
- agréger les erreurs après les tentatives exhaustives, afin qu'un appel
  ultérieur à `close()` puisse retenter les fermetures restantes.

La régression dans `tests/kernel/test_event_and_dispatcher.py` injecte
un échec sur un descripteur pendant la fermeture globale. Elle vérifie que
tous les descripteurs sont tentés, que les fermetures réussies sont retirées,
que le descripteur en échec reste détenu, puis qu'un second appel le ferme
et vide la table.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `2faa5578b547d5af1f88d18ad6866e9167ad8eb1` — conservation des fermetures échouées ;
- `17578fc3b9f828f24cd57c9fdd7373031c0034d8` — test de réessai.

**Validation locale attendue :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Validation locale communiquée le 2026-12-08 :**
- tests ciblés : **31 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.18 est **validé et clôturé**.

### G4.2.19 — Conservation des livraisons memfd après échec de fermeture au désabonnement

L'inspection de `unsubscribe_component()` a montré que les livraisons du
composant étaient retirées de `_memfd_deliveries` avant la fermeture effective
de leurs descripteurs. Une fermeture en échec faisait donc perdre au bus la
référence nécessaire à une nouvelle tentative.

Correction publiée dans `src/kernel/event_bus.py` :
- retirer immédiatement la boîte de réception du composant ;
- tenter la fermeture de tous ses blocs en attente ;
- supprimer les références dont la fermeture a réussi ;
- conserver, livraison par livraison, uniquement les blocs dont la fermeture
  a échoué ;
- agréger les erreurs après les tentatives exhaustives, afin que
  `EventBus.close()` puisse retenter les fermetures restantes.

La régression dans `tests/kernel/test_event_and_dispatcher.py` couvre deux
événements diffusés à deux destinataires. Elle vérifie qu'un bloc en échec
reste détenu pour le composant désabonné, que les autres blocs sont libérés,
puis qu'un appel à `close()` retente et termine le nettoyage.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `25b4167540b0ec037ba14929e9abef816a73879c` — correction du désabonnement ;
- `3e0a1b49869c7902acca1df6c46472333b4256dc` — test de réessai.

**Validation locale attendue :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Validation locale communiquée le 2026-12-08 :**
- tests ciblés : **31 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.19 est **validé et clôturé**.


### G4.2.20 — Conservation des descripteurs après échec du rollback de préparation memfd

L'examen du rollback de `_prepare_memfd_deliveries()` a révélé qu'un échec
de fermeture pendant l'annulation d'une duplication était seulement ajouté
en note à l'erreur primaire. Le descripteur restait ouvert, mais aucune
référence détenue par l'EventBus ne permettait de retenter sa fermeture.

Correction publiée dans `src/kernel/event_bus.py` :
- le rollback tente toujours de fermer tous les blocs déjà dupliqués ;
- il retourne les blocs dont la fermeture a échoué ;
- `_prepare_memfd_deliveries()` conserve ces blocs dans
  `_memfd_deliveries`, même si l'événement n'a pas été publié ;
- l'erreur de duplication initiale reste l'erreur primaire ;
- un appel ultérieur à `EventBus.close()` peut retenter le nettoyage.

La régression injecte un échec de duplication sur un destinataire après
une duplication réussie et simule simultanément l'échec de fermeture d'un
descripteur du rollback. Elle vérifie la conservation de la référence,
la préservation de l'erreur primaire, puis la fermeture effective lors
de la nouvelle tentative.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `fcdc1fde2dd3091010243af11bb82373b6c9983c` — conservation des descripteurs du rollback ;
- `dfaa5a3ef29fd7392b57c286293f29eb1849ca64` — test de régression ;
- `de412d6f4368fab5a73445aa82552b081cd70903` — précision du destinataire conservé.

**Validation locale attendue :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Statut :** correction publiée ; G4.2.20 reste ouvert jusqu'à réception
des résultats de validation locale.

**Validation locale communiquée le 2026-12-08 :**
- tests ciblés : **31 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.20 est **validé et clôturé**.


### G4.2.21 — Conservation des descripteurs après échec du rollback côté consommateur

L'acquisition d'un message cellulaire dupliquait les blocs memfd pour donner
au consommateur une durée de vie indépendante. Si une duplication échouait
et qu'une fermeture de rollback échouait aussi, le descripteur restant ouvert
était seulement mentionné dans une note de l'erreur primaire ; l'instance
consommateur n'étant jamais construite, aucune référence de reprise n'était
accessible à l'appelant.

Correction publiée dans `src/runtime/cell_message_memfd.py` :
- tenter la fermeture de toutes les duplications déjà obtenues ;
- conserver les objets dont la fermeture a échoué ;
- attacher ces objets à l'exception primaire sous
  `_missipy_pending_memfd_blocks`, sans remplacer l'exception initiale ;
- permettre à l'appelant de retenter explicitement leur fermeture, sans
  introduire de registre global ou de nouvel orchestrateur.

La régression injecte un échec de duplication et un échec de fermeture,
vérifie l'identité de l'erreur primaire et récupère le bloc restant depuis
l'exception pour terminer son nettoyage.

**Fichiers modifiés :**
- `src/runtime/cell_message_memfd.py` ;
- `tests/runtime/test_cell_message_memfd.py`.

**Commits :**
- `7820b8e1a588f3fb611b004affe5a4302e1330e5` — conservation de la propriété du bloc ;
- `847078358800ccbdf047d000df875744b03949f0` — test de régression.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/cell_message_memfd.py tests/runtime/test_cell_message_memfd.py` ;
- `pyright src/runtime/cell_message_memfd.py`.

**Validation locale communiquée le 2026-12-08 :**
- tests ciblés : **32 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur `src/runtime/cell_message_memfd.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.21 est **validé et clôturé**.


### G4.2.22 — Conservation du consommateur après un double échec de nettoyage à l'acquisition

L'acquisition via `EventBus.acquire_data_blocks()` crée une copie propre au
consommateur, puis ferme les copies détenues par le bus. Si cette fermeture
échoue, le bus tente de fermer la copie du consommateur avant de propager
l'erreur primaire. Lorsque cette seconde fermeture échoue également,
l'objet consommateur n'était ni retourné ni conservé : son descripteur restait
ouvert sans référence accessible pour une nouvelle tentative.

Correction publiée dans `src/kernel/event_bus.py` :
- conserver l'erreur primaire de fermeture des copies du bus ;
- si la fermeture de secours du consommateur échoue, attacher l'objet
  consommateur à cette erreur sous
  `_missipy_pending_memfd_consumer` ;
- permettre à l'appelant de reprendre explicitement le nettoyage via
  `consumer.close()`, sans registre global ni mécanisme parallèle.

La régression injecte un échec de fermeture sur la copie du bus puis sur
la copie du consommateur. Elle vérifie que les deux propriétaires restent
accessibles, que l'erreur primaire est préservée, puis que les deux
descripteurs peuvent être fermés lors de nouvelles tentatives.

**Fichiers modifiés :**
- `src/kernel/event_bus.py` ;
- `tests/kernel/test_event_and_dispatcher.py`.

**Commits :**
- `5daf1188fa6b9c93e53526d78c74096e101af27d` — conservation du consommateur ; 
- `df2a44f8b84e0cdf3b1b376cd24803e245736cfc` — test de régression.

**Validation locale attendue :**
- `python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py` ;
- `ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py` ;
- `pyright src/kernel/event_bus.py`.

**Validation locale communiquée le 2026-12-08 :**
- tests ciblés : **33 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.22 est **validé et clôturé**.


### G4.2.23 — Conservation du descripteur après échec du nettoyage de duplicate()

`MemfdDataBlock.duplicate()` crée un descripteur avec `os.dup()`, puis
le valide et le transfère à `from_fd()`. Si cette validation échouait,
la fermeture de secours était tentée. Lorsque cette fermeture échouait
également, elle remplaçait l'erreur primaire et le descripteur dupliqué
n'était plus référencé par un objet accessible.

Correction publiée dans `src/runtime/memfd_data_block.py` :
- préserver l'exception primaire de validation ;
- ajouter l'échec de fermeture en note ;
- conserver le numéro du descripteur encore ouvert sous
  `_missipy_pending_memfd_fd` sur l'exception, pour permettre à l'appelant
  de retenter explicitement sa fermeture ;
- ne pas introduire de registre de descripteurs.

La régression injecte un échec de validation après duplication et un échec
de fermeture de secours. Elle vérifie l'identité de l'erreur primaire,
l'accessibilité du descripteur restant et sa fermeture possible après
restauration de l'appel système.

**Fichiers modifiés :**
- `src/runtime/memfd_data_block.py` ;
- `tests/runtime/test_memfd_data_block.py`.

**Commits :**
- `60d7c98b7a5fc95a79f97b72a6343a53acaf8fe2` — conservation du descripteur ;
- `fb25bf0c2c24256efbbb9c08ff8d21fb3e75ffca` — test de régression ;
- `5e795ea789b18351243c9640f5033f7a25a7ba82` — annotation du test.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/memfd_data_block.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/memfd_data_block.py`.

**Validation locale reçue :**
- pytest : **40 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur `src/runtime/memfd_data_block.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.23 est **validé et clôturé**.

### G4.2.24 — Conservation des seules copies memfd encore ouvertes après fermeture partielle

EventBus.acquire_data_blocks() et cancel_data_delivery() fermaient les
copies détenues pour un destinataire en parcourant toute la collection.
Si une fermeture échouait après qu'une ou plusieurs autres avaient réussi,
la livraison conservait encore la collection initiale. Une nouvelle
tentative pouvait donc réessayer de fermer des descripteurs déjà fermés.

Correction publiée dans src/kernel/event_bus.py :
- _close_blocks() tente toujours toutes les fermetures ;
- la méthode retourne séparément les blocs dont la fermeture a échoué et
  les exceptions correspondantes ;
- l'acquisition et l'annulation ne conservent que les blocs encore ouverts ;
- l'acquisition continue de préserver le nettoyage indépendant du
  consommateur et son transfert à l'exception si ce nettoyage échoue.

La régression paramétrée injecte un échec sur le second descripteur pour
les chemins d'acquisition et d'annulation. Elle vérifie que le premier
descripteur est fermé, que seul le second reste détenu, puis que
EventBus.close() termine le nettoyage sans nouvelle tentative sur le
descripteur déjà fermé.

**Fichiers modifiés :**
- src/kernel/event_bus.py ;
- tests/kernel/test_event_and_dispatcher.py.

**Commits :**
- a4f03967d5629fbd01d1acf0f7320178e2279b9b — correction ;
- b3a42dc2489fe601cf7dfeaa53790e47f7ba5fe0 — tests de régression.

**Validation locale attendue :**
- python -m pytest -q tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- ruff check src/kernel/event_bus.py tests/kernel/test_event_and_dispatcher.py ;
- pyright src/kernel/event_bus.py.



**Validation locale reçue :**
- pytest : **42 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur `src/kernel/event_bus.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.24 est **validé et clôturé**.

### G4.2.25 — Conservation des seules copies memfd encore ouvertes par le consommateur

CellMessageMemfdConsumer.close() tentait de fermer tous les descripteurs,
mais conservait la collection complète si l'une des fermetures échouait.
Après une fermeture partielle, un nouvel appel retentait donc également les
fermetures déjà réussies, et l'objet ne distinguait pas les ressources encore
possédées de celles déjà libérées.

Correction publiée dans src/runtime/cell_message_memfd.py :
- toutes les fermetures sont tentées ;
- les copies fermées avec succès sont retirées immédiatement de l'ensemble
  détenu par le consommateur ;
- seules les copies dont la fermeture a échoué restent accessibles pour
  une nouvelle tentative ;
- le consommateur passe à l'état fermé et vide ses références lorsque toutes
  les fermetures ont réussi.

Le test de régression injecte un échec sur le second descripteur, vérifie que
le premier est fermé et retiré, puis confirme que le second peut être fermé
lors d'un nouvel appel sans retenter le premier.

**Fichiers modifiés :**
- src/runtime/cell_message_memfd.py ;
- tests/runtime/test_cell_message_memfd.py.

**Commits :**
- 7b364703a825f0140cad4d3109dc2b1ff580941e — correction ;
- 8019133765ddf577abd6c3d16fcd522f6bea5f6e — test de régression.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py tests/runtime/test_cell_message_memfd.py ;
- pyright src/runtime/cell_message_memfd.py.



**Validation locale reçue :**
- pytest : **43 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur `src/runtime/cell_message_memfd.py` : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.25 est **validé et clôturé**.

### G4.2.26 — Préservation de l'exception primaire dans les context managers memfd

Les context managers de MemfdDataBlock et CellMessageMemfdConsumer appelaient
close() directement depuis __exit__. Si le corps du bloc with levait déjà une
exception et que la fermeture échouait également, l'exception de nettoyage
remplaçait l'erreur initiale. Le descripteur restait détenu, mais la cause
réelle de l'échec du traitement était masquée.

Correction publiée :
- si le corps du context manager se termine normalement, close() conserve
  son comportement habituel et son éventuelle erreur remonte ;
- si le corps a déjà échoué, __exit__ tente toujours la fermeture ;
- une erreur de fermeture est ajoutée comme note à l'exception primaire,
  sans la remplacer ;
- les objets conservent leurs références aux descripteurs dont la fermeture
  a échoué, afin de permettre une nouvelle tentative explicite.

Tests de régression ajoutés pour les deux context managers : chacun injecte
une erreur de fermeture pendant qu'une exception du corps est active et
vérifie que l'exception primaire est celle qui remonte, avec la note de
nettoyage et le descripteur encore récupérable.

**Fichiers modifiés :**
- src/runtime/cell_message_memfd.py ;
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_cell_message_memfd.py ;
- tests/runtime/test_memfd_data_block.py.

**Commits :**
- ecc9d68249f298aac0274cbabdc7004b30e73267 — context manager consumer ;
- 515d1407aaa147cae9736bfc97647ab0a4a90b04 — context manager data block ;
- dac26e766bcb7d6ca361880a3eadcdb65450eb4f — test consumer ;
- 01f5dcf53448dbb2efb66db8c0d1cc5d7fc7edc3 — test data block.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **45 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.26 est **validé et clôturé**.

### G4.2.27 — Conservation de toutes les erreurs de fermeture du consommateur memfd

CellMessageMemfdConsumer.close() tentait de fermer tous les descripteurs et
conservait correctement ceux dont la fermeture échouait. En revanche, lorsque
plusieurs fermetures échouaient, seule la première exception était exposée
comme cause de l'erreur remontée. Les autres échecs étaient donc masqués,
alors même que toutes les ressources concernées restaient détenues.

Correction publiée dans src/runtime/cell_message_memfd.py :
- continuer à tenter la fermeture de chaque bloc ;
- ne conserver que les blocs encore ouverts pour permettre une nouvelle
  tentative ;
- agréger toutes les exceptions de fermeture dans une ExceptionGroup,
  conservée comme cause de CellMessageMemfdConsumerError.

Le test de régression injecte deux échecs distincts. Il vérifie que les deux
fermetures sont tentées, que les deux blocs restent détenus, et que les deux
exceptions originales sont accessibles dans le groupe de causes.

**Fichiers modifiés :**
- src/runtime/cell_message_memfd.py ;
- tests/runtime/test_cell_message_memfd.py.

**Commits :**
- 71eb5982b313e5fc9e36db70e469a26ae260207a — agrégation des erreurs ;
- 8161b408f22551b75dbf1869007525ca78655d17 — test de régression.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **46 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.27 est **validé et clôturé**.

### G4.2.28 — Vérification du maintien de propriété après échec de close()

MemfdDataBlock.close() ne marque le bloc comme fermé qu'après le succès de
os.close(). En cas d'échec, le descripteur doit donc rester accessible et
l'objet doit permettre une nouvelle tentative explicite. Ce comportement
était indirectement couvert par les tests du consommateur et de l'EventBus,
mais pas au niveau de la primitive qui détient réellement le descripteur.

Test de régression ajouté dans tests/runtime/test_memfd_data_block.py :
- injecter un échec au premier appel à os.close() ;
- vérifier que l'exception remonte et que le descripteur reste accessible ;
- vérifier qu'une seconde fermeture réussit et marque le bloc comme fermé ;
- vérifier qu'un appel ultérieur à close() reste idempotent.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Commit :**
- aee5a995671c2ebb54b8968a1f33b27730b9251b — test de régression.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **47 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.28 est **validé et clôturé**.

### G4.2.29 — Contrat de propriété de MemfdDataBlock.from_fd()

Le paramètre take_ownership de MemfdDataBlock.from_fd() définit deux
comportements distincts :
- par défaut, le bloc attaché possède une duplication indépendante du FD
  fourni ; fermer cette vue ne doit pas fermer le descripteur du producteur ;
- avec take_ownership=True, le bloc attaché prend possession du FD fourni ;
  l'ancien détenteur doit abandonner sa référence pour éviter une double
  fermeture.

Deux tests de régression couvrent explicitement ces garanties dans
tests/runtime/test_memfd_data_block.py, y compris la validité du producteur
après fermeture de la vue non propriétaire et l'invalidation du FD après
fermeture de la vue propriétaire.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Commit :**
- a7088041f5b19bd54301e590c69211f54f9ca88f — tests des deux modes de propriété.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **49 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.29 est **validé et clôturé**.

### G4.2.30 — Propriété récupérable après échec de nettoyage de duplicate()

Lorsque MemfdDataBlock.duplicate() ne peut pas finaliser son attachement
et que la fermeture de son FD temporaire échoue, l'exception primaire
porte désormais un MemfdDataBlock propriétaire via
_missipy_pending_memfd_block, plutôt qu'un entier FD opaque.
Le détenteur de l'exception peut ainsi vérifier le bloc et retenter sa
fermeture avec l'API normale, sans manipuler directement os.close().

Le test de régression injecte un échec d'attachement puis un échec de
fermeture, vérifie que l'exception conserve un bloc lisible et ferme ce
bloc avec succès lors d'une seconde tentative.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Commits :**
- 772562916fe8d2084b301524daf5e2f69f530099 — conservation d'un propriétaire récupérable ;
- 107ecdb1e19d92e003c0626155b459d4e6b05e08 — test de régression.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **49 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.30 est **validé et clôturé**.

### G4.2.31 — Conservation d'une ressource memfd après échec du nettoyage de create()

MemfdDataBlock.create() préservait l'exception primaire si la fermeture du
descripteur échouait pendant le nettoyage, mais perdait alors la propriété
de la ressource : seule une note contenant l'erreur secondaire subsistait.
Le descripteur devenait inaccessible par l'API du bloc.

Correction publiée dans src/runtime/memfd_data_block.py :
- construire et valider le DataHandle avant de créer le memfd, afin de
  disposer d'un contrat valide pour représenter toute ressource créée ;
- si une opération après création échoue et que os.close() échoue aussi,
  conserver un MemfdDataBlock propriétaire dans
  _missipy_pending_memfd_block sur l'exception primaire ;
- préserver l'exception primaire et sa note de nettoyage.

Le test injecte un échec de scellement puis un échec de fermeture. Il vérifie
que le bloc reste lisible et que sa fermeture peut être retentée avec l'API
normale après restauration de os.close().

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **49 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.31 est **validé et clôturé**.

### G4.2.32 — Normalisation de l'échec de duplication dans from_fd()

Lorsque from_fd() devait créer une référence indépendante, os.dup() pouvait
échouer et exposer directement une OSError, contrairement aux autres erreurs
de rattachement de descripteur déjà normalisées en MemfdDataBlockError.
Le contrat de l'API était donc incohérent selon le point de défaillance.

Correction publiée dans src/runtime/memfd_data_block.py :
- distinguer explicitement le transfert de propriété de la duplication ;
- convertir l'échec de os.dup() en MemfdDataBlockError ;
- conserver l'OSError originale comme cause ;
- ne modifier ni fermer le descripteur source en cas d'échec.

Le test injecte un échec de duplication et vérifie le type d'exception,
la conservation de sa cause et la validité persistante du descripteur
du producteur.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **50 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.32 est **validé et clôturé**.

### G4.2.33 — Transfert de propriété conditionné au succès de from_fd()

Le paramètre take_ownership=True ne doit pas faire perdre le descripteur
au détenteur initial lorsque le rattachement échoue pendant la validation.
Le transfert de propriété intervient uniquement si from_fd() retourne
avec succès un MemfdDataBlock.

Le contrat est explicité dans la docstring de from_fd(). Un test de
régression fournit un DataHandle dont la taille ne correspond pas au
descripteur avec take_ownership=True, puis vérifie que le FD source reste
ouvert, accessible et lisible par son propriétaire initial.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **51 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.33 est **validé et clôturé**.

### G4.2.34 — Normalisation de l'échec de duplication dans duplicate()

MemfdDataBlock.duplicate() exposait directement l'OSError de os.dup(),
alors que from_fd() normalise déjà cette défaillance en
MemfdDataBlockError. Cette différence rendait le contrat d'erreur
incohérent entre les deux API de duplication.

La duplication initiale est maintenant protégée et convertit l'OSError
en MemfdDataBlockError tout en conservant l'exception système comme cause.
Le test injecte l'échec de os.dup(), vérifie la chaîne d'exception et
confirme que le bloc source reste lisible.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **52 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.34 est **validé et clôturé**.

### G4.2.35 — Nettoyage après échec de construction du wrapper from_fd()

Après validation du descripteur, from_fd() doit encore construire le wrapper
propriétaire. Si cette construction échoue, le chemin sans transfert doit
fermer la duplication temporaire ; le chemin take_ownership=True doit au
contraire laisser le descripteur au détenteur initial, puisque le transfert
n'a pas abouti.

La fermeture de nettoyage d'une duplication est protégée : si elle échoue,
l'exception primaire conserve un MemfdDataBlock récupérable dans
_missipy_pending_memfd_block, construit sans rappeler le constructeur qui
vient précisément d'échouer.

Deux tests injectent un échec de construction : le premier vérifie la
fermeture du FD dupliqué et la validité du producteur ; le second vérifie
que le FD original reste ouvert lorsque le transfert n'a pas abouti.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **54 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.35 est **validé et clôturé**.

### G4.2.36 — Normalisation des erreurs de lecture de MemfdDataBlock

read_bytes() exposait directement une OSError si os.pread() échouait,
alors que les défaillances de validation et de duplication du bloc sont
normalisées en MemfdDataBlockError. Le contrat de lecture doit également
fournir une erreur métier stable sans perdre la cause système.

La lecture de chaque segment est maintenant protégée : une OSError issue
de os.pread() est convertie en MemfdDataBlockError avec l'exception
originale conservée comme cause. Les erreurs de contenu tronqué et de
empreinte SHA-256 restent distinctes.

Un test injecte une défaillance de pread(), vérifie le type d'exception
et sa cause, puis restaure la lecture pour confirmer que le bloc source
reste intact et lisible.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **55 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.36 est **validé et clôturé**.

### G4.2.37 — Normalisation des erreurs d'écriture et de scellement

La création d'un MemfdDataBlock normalisait déjà l'échec de memfd_create(),
mais les erreurs OSError issues de os.write() et de F_ADD_SEALS remontaient
sans enveloppe métier. Les différents points de défaillance de create()
exposaient donc des contrats d'exception incohérents.

Les erreurs système d'écriture et de scellement sont maintenant converties
en MemfdDataBlockError, avec l'OSError originale conservée comme cause.
Le mécanisme de nettoyage existant continue de fermer le descripteur créé
et de préserver l'exception primaire si le nettoyage échoue.

Deux tests injectent séparément un échec d'écriture et un échec de scellement.
Ils vérifient le type d'exception, sa cause et la fermeture du descripteur
créé.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** correction et tests publiés ; G4.2.37 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **57 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

La première exécution a révélé une assertion obsolète dans le test de
rétention après échec du nettoyage : le test attendait OSError, alors que
l'exception primaire est désormais MemfdDataBlockError et conserve
l'OSError de scellement dans __cause__. Le test a été réaligné sur le
contrat et la seconde exécution complète a réussi.

**Statut :** G4.2.37 est **validé et clôturé**.

### G4.2.38 — Écriture complète malgré les écritures partielles

os.write() n'est pas tenu d'écrire l'intégralité du buffer demandé en un
seul appel. create() doit donc poursuivre tant que des octets restent à
écrire, sans perdre ni dupliquer de contenu avant le scellement.

Un test injecte des écritures partielles successives via os.write(), puis
vérifie que plusieurs appels ont été nécessaires et que le contenu relu
est strictement identique au buffer initial.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.38 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **58 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.38 est **validé et clôturé**.

### G4.2.39 — Bloc memfd de taille nulle

La création d'un bloc vide doit rester valide : la boucle d'écriture ne doit
pas appeler os.write() pour un buffer vide, le scellement doit réussir et
read_bytes() doit restituer b"" tout en validant la taille et l'empreinte
SHA-256 déclarées.

Un test couvre explicitement le cycle complet d'un bloc de taille nulle,
y compris la fermeture de sa référence propriétaire.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.39 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **59 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.39 est **validé et clôturé**.

### G4.2.40 — Lecture complète malgré les lectures partielles

os.pread() peut renvoyer moins d'octets que demandé sans signaler une
fin de fichier. read_bytes() doit donc poursuivre à partir de l'offset
effectivement lu jusqu'à atteindre la taille déclarée, puis vérifier
l'empreinte du contenu complet.

Un test injecte des lectures partielles successives et vérifie que
plusieurs appels sont effectués et que le contenu reconstitué est
strictement identique au contenu initial.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.40 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **60 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.40 est **validé et clôturé**.

### G4.2.41 — Fin de fichier prématurée après une lecture partielle

La boucle de lecture doit tolérer les lectures courtes, mais ne doit pas
confondre une lecture partielle avec une fin de fichier. Si os.pread()
renvoie ensuite b"" avant que la taille déclarée soit atteinte,
read_bytes() doit lever MemfdDataBlockError plutôt que retourner un
contenu incomplet ou poursuivre indéfiniment.

Le test simule une première lecture partielle suivie d'une fin de fichier,
vérifie l'erreur métier et l'offset de reprise, puis restaure la lecture
réelle pour confirmer que le bloc reste intact.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.41 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **61 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.41 est **validé et clôturé**.

### G4.2.42 — Vérification SHA-256 après lectures partielles

La reconstitution du contenu par plusieurs appels à os.pread() ne doit
pas affaiblir la vérification d'intégrité. L'empreinte doit porter sur
l'intégralité des octets reconstitués, et une empreinte déclarée erronée
doit toujours être rejetée après plusieurs lectures courtes.

Le test attache une seconde référence au même descripteur avec une
empreinte volontairement incorrecte, injecte des lectures partielles,
puis vérifie que read_bytes() lève MemfdDataBlockError pour divergence
SHA-256. La référence productrice reste lisible et inchangée.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.42 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **62 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.42 est **validé et clôturé**.

### G4.2.43 — Vérification d'intégrité d'un bloc vide

Pour un bloc de taille nulle, la boucle de lecture ne réalise aucun appel
à os.pread(). Le contrôle SHA-256 doit néanmoins être exécuté sur b""
et rejeter une empreinte déclarée incorrecte.

Le test crée un bloc vide, attache une seconde référence avec une
empreinte volontairement erronée, vérifie que read_bytes() lève
MemfdDataBlockError, puis confirme que la référence productrice reste
lisible et restitue b"".

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.43 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **63 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.43 est **validé et clôturé**.

### G4.2.44 — Fermeture normale à la sortie du contexte

Le gestionnaire de contexte doit fermer sa référence propriétaire après
une sortie normale du bloc with. Le test vérifie que la référence est
utilisable pendant le contexte, que le descripteur est effectivement
fermé à la sortie, et qu'un close() répété reste sans effet.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.44 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **64 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.44 est **validé et clôturé**.

### G4.2.45 — Refus d'entrée en contexte après fermeture

Un objet MemfdDataBlock déjà fermé ne doit pas pouvoir entrer dans un
bloc with. __enter__ doit lever MemfdDataBlockError avant l'exécution
du corps du contexte, sans tenter de réutiliser le descripteur fermé.

Le test ferme la référence, vérifie le refus d'entrée et confirme qu'un
close() répété reste idempotent.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.45 reste ouvert jusqu'à réception des résultats de validation locale.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **65 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.45 est **validé et clôturé**.

### G4.2.46 — Fermeture après exception du corps du contexte

Une sortie exceptionnelle du bloc with doit également fermer la référence
memfd lorsque le nettoyage réussit, tout en laissant remonter sans altération
l'exception produite par le corps. Le test vérifie l'identité de l'exception,
la fermeture effective du descripteur et l'idempotence d'un close() ultérieur.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.46 reste ouvert jusqu'à réception des résultats de validation locale.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **66 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

La correction Ruff de la ligne de contexte composée a été intégrée avant
cette validation. **Statut :** G4.2.46 est **validé et clôturé**.

### G4.2.47 — Échec de fermeture à la sortie normale du contexte

Lorsque le corps d'un bloc with se termine normalement mais que os.close()
échoue dans __exit__, l'erreur de fermeture doit remonter à l'appelant.
Le descripteur doit rester détenu par l'objet afin qu'une fermeture
ultérieure puisse être retentée ; l'objet ne doit ni marquer la référence
fermée prématurément ni perdre l'accès aux données.

Un test injecte un échec ponctuel de os.close() à la sortie normale du
contexte. Il vérifie la propagation de l'OSError, la conservation du
descripteur et la lisibilité du bloc, puis restaure la fermeture réelle et
confirme qu'un nouvel appel à close() ferme effectivement la référence.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** test publié ; G4.2.47 reste ouvert jusqu'à réception des résultats de validation locale.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **67 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

La correction Ruff du contexte composé a été intégrée avant cette
validation. **Statut :** G4.2.47 est **validé et clôturé**.

### G4.2.48 — Récupération après échec de nettoyage d'une sortie exceptionnelle

Lorsque le corps du contexte lève une exception et que la fermeture échoue
également, __exit__ doit préserver l'exception du corps et annoter celle-ci
avec l'échec du nettoyage. La référence memfd doit rester récupérable :
son descripteur doit être encore valide, les données doivent rester lisibles,
et une fermeture explicite ultérieure doit pouvoir réussir.

Le test existant est renforcé pour vérifier l'identité de l'exception
primaire, la présence de la note de nettoyage, la conservation du descripteur,
la lecture intacte du contenu et la fermeture effective après restauration
de la méthode close().

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** test renforcé publié ; G4.2.48 reste ouvert jusqu'à réception des résultats de validation locale.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **67 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.48 est **validé et clôturé**.

### G4.2.49 — Préservation d'une exception de contrôle pendant le nettoyage

Le gestionnaire de contexte doit préserver une exception du corps qui dérive
directement de BaseException, et non uniquement de Exception, lorsque le
nettoyage échoue. Cette distinction couvre les signaux de contrôle tels que
SystemExit et KeyboardInterrupt : l'échec de fermeture ne doit pas les
remplacer. La note de nettoyage doit être ajoutée et le descripteur doit
rester récupérable.

Un test utilise une sous-classe dédiée de BaseException, injecte un échec
de fermeture, vérifie l'identité de l'exception primaire, la note, la
conservation du descripteur, puis ferme explicitement la référence après
restauration de close().

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **68 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.49 est **validé et clôturé**.

### G4.2.50 — Préservation de l'exception primaire face à une exception de nettoyage BaseException

Le gestionnaire de contexte préserve déjà une exception du corps dérivée
de BaseException lorsque le nettoyage lève une exception ordinaire.
Il doit conserver la même priorité si la fermeture elle-même lève une
exception dérivée directement de BaseException : une interruption ou une
exception de contrôle secondaire ne doit pas remplacer l'exception primaire
déjà en cours. L'échec secondaire doit être ajouté aux notes de l'exception
primaire et le descripteur doit rester récupérable.

Le bloc __exit__ capture désormais BaseException pour le seul nettoyage
d'une sortie déjà exceptionnelle. Un test injecte une exception de nettoyage
dédiée dérivée de BaseException, vérifie l'identité de l'exception primaire,
la note détaillant l'échec secondaire et la conservation du descripteur,
puis restaure close() et ferme explicitement le bloc.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **69 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.50 est **validé et clôturé**.

### G4.2.51 — Propagation d'une exception BaseException lors d'une sortie normale

À la sortie normale du contexte, une exception levée par close() doit
remonter à l'appelant, y compris si elle dérive directement de BaseException.
La référence doit rester détenue et récupérable : le descripteur doit rester
valide, les données lisibles, et une fermeture ultérieure doit pouvoir réussir.
Ce comportement complète le cas déjà couvert pour une OSError ordinaire.

Un test injecte une exception de nettoyage dédiée dérivée de BaseException
pendant une sortie normale. Il vérifie sa propagation, l'unicité de la
tentative, la conservation du descripteur et la lecture intacte du bloc,
puis restaure close() et ferme explicitement la référence.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.51 reste ouvert jusqu'à réception des résultats de validation locale.

**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **70 passed** ;
- Ruff : **All checks passed** après correction de SIM117 dans le test ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.51 est **validé et clôturé**.

### G4.2.52 — Conservation du descripteur après une BaseException dans close()

La méthode close() ne doit marquer la référence comme fermée que si
os.close() s'est terminé normalement. Si l'appel lève une exception dérivée
directement de BaseException, l'objet doit conserver son descripteur et
permettre une nouvelle tentative explicite. Le test injecte une exception
de contrôle lors d'une première fermeture, vérifie que le descripteur et
les données restent accessibles, puis restaure os.close() et confirme
qu'une seconde fermeture réussit.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.52 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **71 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.52 est **validé et clôturé**.

### G4.2.53 — Propagation de l'échec système à travers la sortie du contexte

Le cas direct de `close()` qui reçoit une exception dérivée de BaseException
est maintenant couvert. Il faut vérifier le chemin composé du gestionnaire
de contexte : lorsque sa sortie normale appelle réellement `os.close()`
et que cet appel lève une exception de contrôle, cette exception doit
remonter, sans marquer prématurément la référence comme fermée. Le descripteur
et les données doivent rester accessibles ; une seconde fermeture explicite
doit pouvoir réussir après rétablissement de l'appel système.

Le test injecte une exception BaseException sur le premier appel à
`os.close()`, puis laisse le second appel atteindre l'implémentation réelle.
Il vérifie la propagation, le nombre de tentatives, la lisibilité du bloc
et la fermeture effective lors de la reprise.

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.53 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **72 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

**Statut :** G4.2.53 est **validé et clôturé**.

### G4.2.54 — Préservation de l'exception du corps face à un échec système BaseException

Le chemin de sortie exceptionnelle doit également être vérifié au niveau
de l'appel système réel. Si le corps du contexte lève une exception métier
et que os.close() lève une exception dérivée directement de BaseException,
__exit__ doit préserver l'identité de l'exception du corps et lui ajouter
une note décrivant l'échec du nettoyage. Le descripteur doit rester détenu,
valide et lisible afin de permettre une fermeture explicite ultérieure.

Le test injecte une exception de contrôle dans os.close() pendant le
nettoyage d'un corps qui lève une RuntimeError. Il vérifie la priorité et
l'identité de l'exception primaire, la note secondaire, la conservation
du descripteur et la possibilité de fermer après restauration de os.close().

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.54 reste ouvert jusqu'à réception des résultats de validation locale.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **73 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

La première exécution a révélé une divergence entre l'échappement du
contenu de la fixture et celui de l'assertion ajoutée ; l'attendu a été
aligné sur les octets réellement stockés avant cette validation.
**Statut :** G4.2.54 est **validé et clôturé**.

### G4.2.55 — Préservation d'une exception de contrôle primaire face à un échec système BaseException

Le cas G4.2.54 vérifie la priorité d'une RuntimeError du corps sur une
exception BaseException levée par os.close(). Il reste à couvrir la même
interaction lorsque l'exception primaire du corps dérive elle-même
directement de BaseException. __exit__ doit conserver l'identité de cette
exception primaire, ajouter une note décrivant l'échec système secondaire,
et laisser le descripteur valide et les données lisibles pour une fermeture
explicite ultérieure.

Le test injecte une exception BaseException dédiée dans le corps et une
seconde exception BaseException dans os.close(). Il vérifie l'identité et
la priorité de l'exception du corps, la note de nettoyage, l'unicité de la
tentative système, la conservation du descripteur et la reprise de fermeture
après restauration de os.close().

**Fichier modifié :**
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.55 reste ouvert jusqu'à réception des résultats de validation locale.


### G4.2.56 — Correction du contrat de fermeture Linux après retour en erreur

La revue des tranches G4.2.47 à G4.2.55 a mis en évidence une hypothèse
incorrecte : sous Linux, close(2) libère le numéro de descripteur tôt dans
l'opération, même si l'appel signale ensuite une erreur. Conserver ce numéro
dans l'objet et retenter close() peut donc fermer un descripteur sans rapport
qui aurait été réattribué entre-temps. Un retour en erreur de close() ne
constitue pas une preuve que le descripteur reste ouvert.

MemfdDataBlock.close() transfère désormais son état local vers « fermé »
avant l'appel système et ne retente jamais une fermeture ayant retourné une
erreur. L'exception de fermeture reste propagée lors d'une sortie normale ;
lorsqu'une exception du corps est déjà active, __exit__ la préserve et ajoute
une note sur l'échec du nettoyage. Dans les chemins de nettoyage de création,
d'attachement et de duplication, un échec de close() est annoté mais ne crée
plus de pseudo-référence récupérable à partir d'un numéro dont l'état est
indéterminé ou déjà libéré.

Les tests d'appel système simulent maintenant le cas Linux pertinent :
l'appel close réel est exécuté, puis le wrapper injecte l'erreur de retour.
Ils vérifient que l'objet abandonne le numéro, qu'aucune seconde tentative
n'est faite et que le numéro n'est plus valide. Les tests qui remplacent
directement la méthode close() restent limités à la vérification de la
préservation de l'exception primaire au niveau du gestionnaire de contexte ;
ils ne prétendent pas reproduire la sémantique du syscall.

**Fichiers modifiés :**
- src/runtime/memfd_data_block.py ;
- tests/runtime/test_memfd_data_block.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.56 reste ouvert jusqu'à réception des résultats de validation locale. Les hypothèses de récupération après erreur système de fermeture formulées dans G4.2.47 à G4.2.55 sont remplacées par le présent contrat Linux.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **74 passed** ;
- Ruff : **All checks passed** après réduction des trois captures de nettoyage à `OSError` ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

La correction Ruff est publiée dans le commit `135df646`.
**Statut :** G4.2.56 est **validé et clôturé**. Les hypothèses de
récupération des tranches G4.2.47 à G4.2.55 restent explicitement
supplantées par la sémantique Linux documentée dans cette tranche.

### G4.2.57 — Alignement du consommateur CELL_MESSAGE sur la fermeture Linux

Le contrat corrigé de `MemfdDataBlock.close()` doit être respecté par
`CellMessageMemfdConsumer`. Lors d'un rollback d'acquisition ou de la
fermeture du consommateur, un bloc dont `close()` signale une erreur ne
doit plus être conservé dans une liste de références à retenter : le numéro
de descripteur a déjà été abandonné par `MemfdDataBlock` et peut avoir été
réattribué. Le consommateur doit poursuivre le nettoyage des autres blocs,
vider sa collection et se déclarer fermé, puis signaler les erreurs
rencontrées. Un rollback doit préserver l'exception primaire et ajouter
les erreurs de nettoyage en notes, sans attacher de pseudo-références à
cette exception.

Les tests doivent exécuter le vrai `os.close()` via la méthode originale,
puis injecter une erreur de retour, afin de représenter le cas Linux
post-fermeture. Ils vérifient l'absence de seconde tentative, l'absence de
références conservées, la poursuite du nettoyage des autres blocs, et la
préservation de l'exception primaire lors d'un rollback ou d'une sortie
exceptionnelle du contexte.

**Fichiers modifiés :**
- src/runtime/cell_message_memfd.py ;
- tests/runtime/test_cell_message_memfd.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.57 reste ouvert jusqu'à réception des résultats de validation locale.


**Retour de validation locale du 2026-12-08 :**
- pytest ciblés : **72 passed, 1 failed** ;
- le test restant en échec est un ancien contrat d'EventBus qui attend
  encore qu'un consommateur et ses descripteurs restent récupérables après
  une erreur de fermeture ;
- Ruff : **All checks passed** ;
- Pyright sur les deux modules runtime : **0 erreur, 0 avertissement, 0 information**.

Les tests du consommateur CELL_MESSAGE passent ; l'intégration EventBus
révèle que ses propres chemins de propriété doivent être alignés sur le
contrat Linux. G4.2.57 reste ouvert jusqu'à validation intégrée après cette
correction.

### G4.2.58 — Alignement de la propriété memfd de l'EventBus sur close(2) Linux

Le contrat de fermeture Linux doit être appliqué à toutes les références
memfd détenues par l'EventBus, pas uniquement au consommateur CELL_MESSAGE.
Les chemins de fermeture lors de l'acquisition, de l'annulation, du
désabonnement, du rollback de publication et de la fermeture globale ne
doivent jamais conserver un objet après qu'une tentative de `close()` a
signalé une erreur. Chaque référence traitée est retirée de la collection
du bus ; le nettoyage poursuit les autres références et agrège les erreurs.
Pendant un rollback, l'erreur primaire reste prioritaire et les erreurs de
fermeture sont ajoutées comme notes, sans créer de livraison récupérable.

L'acquisition ferme les copies appartenant au bus, retire la livraison,
puis ferme les copies du consommateur si le nettoyage des copies du bus
échoue. L'annulation et le désabonnement retirent la livraison avant le
nettoyage. La fermeture globale vide d'abord l'ensemble des livraisons.
Ces opérations signalent les erreurs rencontrées, mais ne retentent jamais
les numéros de descripteur abandonnés par `MemfdDataBlock.close()`.

Les tests d'échec simulent le comportement Linux en exécutant la méthode
de fermeture réelle, puis en injectant une erreur de retour. Ils vérifient
la fermeture de toutes les références, l'absence de livraison résiduelle,
la poursuite du nettoyage, et la préservation des erreurs primaires.

**Fichiers modifiés :**
- src/kernel/event_bus.py ;
- tests/kernel/test_event_and_dispatcher.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.58 reste ouvert jusqu'à réception des résultats de validation locale.


**Retour de validation locale du 2026-12-08 :**
- pytest ciblés : **72 passed, 1 failed** ;
- l'échec restant porte uniquement sur l'intitulé de la note attachée au
  `TimeoutError` : le nettoyage était bien exécuté, les descripteurs étaient
  fermés et la livraison supprimée, mais le libellé ne satisfaisait pas
  l'assertion du test ;
- Ruff : **All checks passed** ;
- Pyright sur les trois modules : **0 erreur, 0 avertissement, 0 information**.

Le libellé des notes de nettoyage des requêtes a été harmonisé pour
identifier explicitement une « request cleanup failure » en cas de timeout
ou d'annulation. Aucun changement de comportement de fermeture ou de
propagation du timeout n'est introduit. Correction publiée dans
`97dce1a8`.

**Statut :** G4.2.57 et G4.2.58 restent ouverts jusqu'à validation intégrée
après cette correction.


**Validation locale reçue le 2026-12-08 :**
- pytest ciblés : **73 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les trois modules : **0 erreur, 0 avertissement, 0 information**.

La correction du libellé de note de nettoyage a été validée sans autre
modification du comportement. **G4.2.57 et G4.2.58 sont validées et
clôturées.**

### G4.2.59 — Alignement du consommateur memfd de génération de route sur close(2) Linux

La revue des chemins de propriété memfd a identifié un consommateur distinct
dans `RouteGenerationMemfdConsumer`. Son contrat de fermeture conservait
la référence logique de génération lorsqu'un descripteur signalait une
erreur de fermeture, alors que `MemfdDataBlock.close()` abandonne déjà le
numéro conformément à la sémantique Linux. Son rollback d'acquisition pouvait
également interrompre le nettoyage sur la première erreur et masquer
l'échec de duplication initial.

La tranche aligne ce consommateur sur les contrats validés des tranches
G4.2.56 à G4.2.58 :
- le nettoyage de rollback tente toutes les fermetures, préserve l'erreur
  primaire de duplication et ajoute les erreurs secondaires comme notes ;
- le rollback tente aussi de libérer la référence logique de génération ;
- la fermeture vide d'abord la collection de descripteurs, tente chaque
  fermeture, puis libère la référence de génération même si un `close()`
  signale une erreur post-fermeture ;
- une fermeture répétée ne retente pas les numéros abandonnés ;
- `__exit__` préserve une exception déjà levée dans le corps et annote
  celle-ci si le nettoyage échoue.

Les tests simulent les erreurs post-fermeture en appelant la fermeture réelle
avant de lever l'erreur injectée. Ils couvrent la poursuite du nettoyage,
la libération de la génération, l'absence de nouvelle tentative, le rollback
d'une duplication partielle et la priorité de l'exception du corps.

**Fichiers modifiés :**
- src/runtime/route_generation_memfd.py ;
- tests/runtime/test_route_generation_memfd.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.59 reste ouverte jusqu'à réception des résultats de validation locale.

**Retour de validation locale du 2026-12-08 — G4.2.59 :**
- pytest ciblés : **79 passed** ;
- Pyright sur les quatre modules : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : **7 violations**, limitées à l'ordre des imports, aux annotations de retour, à un `noqa` devenu inutile et à un contexte de test imbriqué.

Les corrections Ruff sont publiées ; la tranche reste ouverte jusqu'à confirmation locale de Ruff et à la nouvelle validation intégrée.

**Retour de validation locale complémentaire — G4.2.59 :**
- pytest ciblés : **79 passed** ;
- Pyright : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : une seule violation `I001` subsistait, due à un espacement excédentaire entre le bloc d'import et `pytestmark`.

L'espacement est corrigé ; la tranche attend une dernière validation Ruff intégrée.

**Validation locale reçue le 2026-12-08 — G4.2.59 :**
- pytest ciblés : **79 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les quatre modules : **0 erreur, 0 avertissement, 0 information**.

La correction finale concernait uniquement l'espacement du bloc d'import
dans le fichier de tests. **G4.2.59 est validée et clôturée.**

### G4.2.60 — Séparation entre fermeture des descripteurs et libération logique de génération

La fermeture de `RouteGenerationMemfdConsumer` comporte deux ressources de
natures différentes : les descripteurs memfd, qui ne sont jamais retentés
après un retour en erreur de `close(2)`, et la référence logique de génération,
dont la libération est assurée par `RouteRuntimeManager.release_consumer()`.

Le contrat restant à vérifier est le suivant : si les descripteurs sont
fermés mais que la libération logique échoue, le consommateur ne doit pas
perdre silencieusement la possibilité de retenter cette libération. Une
seconde invocation de `close()` doit retenter uniquement la libération
logique, sans réutiliser ni fermer à nouveau les anciens numéros de
descripteur. Une fois la libération logique réussie, l'objet doit être
définitivement fermé et les appels ultérieurs doivent être sans effet.

Le test doit injecter un échec transitoire de `release_consumer()`, vérifier
que tous les descripteurs sont déjà fermés et que la référence logique reste
active, puis restaurer ou laisser réussir la libération lors du second appel.
Il doit enfin vérifier qu'aucune fermeture de descripteur n'est retentée et
que la référence logique n'est plus active.

**Fichiers concernés :**
- src/runtime/route_generation_memfd.py ;
- tests/runtime/test_route_generation_memfd.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.60 est ouverte ; G4.2.59 est clôturée.

**Implémentation publiée — G4.2.60 :**
- l'état des descripteurs fermés est maintenant distinct de l'état de
  libération logique de la génération ;
- les descripteurs sont retirés et fermés une seule fois, avant la tentative
  de libération logique ;
- si `release_consumer()` échoue, l'exception est propagée et la référence
  logique reste retentable ; un nouvel appel à `close()` ne reprend que
  cette libération ;
- après réussite de la libération, les appels suivants à `close()` sont
  sans effet ;
- les éventuelles erreurs de fermeture des descripteurs sont ajoutées comme
  notes à une erreur de libération qui serait déjà en cours de propagation.

Un test injecte un échec transitoire de libération, vérifie que les
descripteurs sont fermés et que la référence logique reste active, puis
vérifie que la reprise libère cette référence sans nouvelle tentative de
fermeture. **La tranche reste ouverte jusqu'à validation locale.**

**Validation locale reçue le 2026-12-08 — G4.2.60 :**
- pytest ciblés : **80 passed** ;
- Ruff : **All checks passed** ;
- Pyright : **0 erreur, 0 avertissement, 0 information**.

Le test de reprise confirme que l'échec transitoire de
`release_consumer()` ne provoque aucune nouvelle fermeture de descripteur,
que la référence reste active jusqu'à la reprise, puis qu'elle est libérée
une seule fois. **G4.2.60 est validée et clôturée.**

 
### G4.2.61 — Récupération d'une référence logique après échec du rollback d'acquisition

Le rollback de `RouteGenerationMemfdConsumer.acquire()` peut lui-même échouer
lors de `release_consumer()`, après qu'une duplication de bloc a échoué.
L'exception de duplication doit rester l'exception primaire, mais la
référence logique ne doit pas devenir irrécupérable simplement parce que
l'acquisition n'a pas pu retourner son consommateur.

Lorsque la libération de rollback échoue, l'exception primaire reçoit un
consommateur de reprise accessible par
`RouteGenerationMemfdConsumer.recovery_from(error)`. Cet objet ne possède
aucun descripteur : les duplications partielles ont déjà fait l'objet de
leur tentative de fermeture et il ne doit jamais les retenter. Il conserve
uniquement l'identité de la référence logique et permet de retenter sa
libération avec `close()`. La reprise n'est créée que si la libération de
rollback échoue ; l'exception de duplication originale reste propagée sans
être enveloppée.

Le test injecte une duplication partielle en échec, puis un échec transitoire
de libération. Il vérifie l'accès à l'objet de reprise depuis l'exception
primaire, la persistance temporaire de la référence active, puis sa
libération lors d'une reprise explicite, sans nouvelle fermeture de
descripteur.

**Fichiers modifiés :**
- src/runtime/route_generation_memfd.py ;
- tests/runtime/test_route_generation_memfd.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.61 reste ouverte jusqu'à réception de la validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.61 :**
- pytest ciblés : **80 passed** ;
- Ruff : **All checks passed** ;
- Pyright : **0 erreur, 0 avertissement, 0 information**.

La validation confirme que l'échec du rollback conserve l'exception de
duplication initiale tout en exposant une reprise explicite de la référence
logique. La reprise libère la référence sans réessayer la fermeture des
descripteurs partiels. **G4.2.61 est validée et clôturée.**


### G4.2.62 — Préservation de l'exception du corps face à une interruption de nettoyage

Le gestionnaire de contexte de `RouteGenerationMemfdConsumer` doit préserver
l'exception déjà levée dans le corps, même si le nettoyage déclenche une
sous-classe de `BaseException` qui n'est pas une simple `Exception`
(par exemple `KeyboardInterrupt`). Dans ce cas, l'interruption de nettoyage
est ajoutée comme note à l'exception primaire. En l'absence d'exception dans
le corps, le nettoyage doit continuer à propager normalement son interruption.

Le test injecte une interruption pendant la libération logique déclenchée par
`__exit__`, vérifie que l'exception du corps reste celle propagée, que la
note décrit l'interruption et que la référence logique reste récupérable.
Après restauration de la libération, il vérifie que `close()` termine cette
libération sans réouvrir ni refermer les descripteurs.

**Fichiers concernés :**
- src/runtime/route_generation_memfd.py ;
- tests/runtime/test_route_generation_memfd.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.62 est implémentée et reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.62 :**
- pytest ciblés : **80 passed** ;
- Ruff : **All checks passed** ;
- Pyright : **0 erreur, 0 avertissement, 0 information**.

Le test confirme que l'interruption du nettoyage ne remplace pas l'erreur
du corps, que la référence logique reste récupérable et que la reprise
termine sa libération sans nouvelle fermeture des descripteurs.
**G4.2.62 est validée et clôturée.**


### G4.2.63 — Préserver l'erreur primaire face aux interruptions du rollback d'acquisition

Le rollback de `RouteGenerationMemfdConsumer.acquire()` doit continuer à
préserver l'erreur de duplication initiale si la fermeture d'une duplication
partielle ou la libération de la référence logique déclenche une sous-classe
de `BaseException`. Chaque interruption de nettoyage est ajoutée comme note ;
elle ne doit ni interrompre les autres étapes du rollback ni masquer l'erreur
primaire. Si la libération logique échoue, l'objet de reprise doit rester
accessible par `recovery_from(error)`.

Le test injecte une erreur de duplication, puis une interruption lors de la
fermeture du descripteur partiel et une autre lors de la libération logique.
Il vérifie la conservation de l'erreur primaire, les notes de nettoyage,
l'état fermé du descripteur, puis la reprise effective de la référence.

**Fichiers concernés :**
- src/runtime/route_generation_memfd.py ;
- tests/runtime/test_route_generation_memfd.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.63 est implémentée et reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.63 :**
- pytest ciblés : **83 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

La validation confirme que les interruptions de fermeture partielle et de
libération logique n'interrompent pas le rollback et ne masquent pas l'erreur
de duplication initiale. La référence logique reste récupérable et peut être
libérée explicitement. **G4.2.63 est validée et clôturée.**


### G4.2.64 — Continuité du nettoyage face aux interruptions de fermeture dans close()

La méthode `RouteGenerationMemfdConsumer.close()` doit être examinée pour
les interruptions qui ne dérivent pas de `Exception`. Le chemin actuel
agrège les erreurs ordinaires de fermeture des blocs, puis tente la
libération logique de génération ; une interruption de type
`KeyboardInterrupt` ou `SystemExit` pendant la fermeture d'un bloc peut
toutefois interrompre la boucle avant les autres descripteurs et empêcher
la libération logique.

La tranche doit établir un contrat cohérent avec G4.2.62 et G4.2.63 :
- chaque descripteur détenu est retiré de l'état du consommateur avant le
  nettoyage et fait l'objet d'une seule tentative de fermeture ;
- toute erreur de fermeture, y compris une sous-classe de `BaseException`,
  est mémorisée sans interrompre la fermeture des autres blocs ;
- la libération logique de génération est tentée après la boucle, même si
  une fermeture a été interrompue ;
- si la libération logique échoue, elle reste retentable et les erreurs
  de fermeture sont attachées comme notes à l'erreur de libération ;
- si la libération logique réussit mais qu'une fermeture a échoué, le
  consommateur est marqué libéré et l'erreur de fermeture est ensuite
  signalée sans conserver ni retenter les descripteurs ;
- le type d'agrégat doit préserver la nature des exceptions collectées
  (`ExceptionGroup` pour les seules `Exception`, `BaseExceptionGroup`
  si des interruptions non-`Exception` sont présentes), sans envelopper
  ou perdre l'exception primaire d'une libération échouée.

Les tests doivent injecter une interruption pendant la fermeture d'un
premier bloc, vérifier que les suivants sont tout de même fermés et que la
libération logique est tentée, puis couvrir séparément l'échec de cette
libération et sa reprise. Ils doivent aussi confirmer qu'aucun descripteur
n'est retenté après une première tentative.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** G4.2.64 est la prochaine tranche ; aucune implémentation ne
doit être considérée comme validée avant retour des contrôles locaux.


**Implémentation publiée — G4.2.64 :**
- `close()` mémorise désormais les erreurs de fermeture sous le type
  `BaseException` et poursuit toutes les tentatives de fermeture ;
- la libération logique est tentée après la boucle, même si une fermeture
  a déclenché une interruption ;
- une erreur de libération reste prioritaire et retentable, avec les erreurs
  de fermeture ajoutées à ses notes ;
- après libération réussie, les erreurs de fermeture sont signalées au moyen
  d'un `BaseExceptionGroup`, qui se réduit automatiquement en
  `ExceptionGroup` lorsque toutes ses causes sont des `Exception` ;
- deux tests couvrent l'interruption d'une fermeture avec libération réussie,
  puis l'interruption simultanée d'une fermeture et de la libération logique,
  suivie d'une reprise sans nouvelle fermeture des descripteurs.

**Statut :** implémentation publiée ; G4.2.64 reste ouverte jusqu'à
validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.64 :**
- pytest ciblés : **85 passed** ;
- Ruff : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

La validation confirme que chaque descripteur est tenté une seule fois,
que les interruptions de fermeture n'empêchent ni le nettoyage des blocs
suivants ni la tentative de libération logique, et que l'échec de cette
dernière reste récupérable sans nouvelle fermeture. **G4.2.64 est validée
et clôturée.**


### G4.2.65 — Rollback d'acquisition après interruption de duplication

Le chemin RouteGenerationMemfdConsumer.acquire() acquiert la référence
logique de génération avant de dupliquer les blocs. Son rollback actuel
est déclenché par except Exception. Une interruption de duplication qui
dérive directement de BaseException (par exemple KeyboardInterrupt
ou SystemExit) contourne donc le rollback : les duplications déjà
effectuées et la référence logique peuvent rester détenues alors que
l'acquisition n'a retourné aucun consommateur.

La tranche doit étendre le contrat de rollback aux interruptions :
- toute exception levée pendant la duplication, y compris une sous-classe
  de BaseException, déclenche le nettoyage des duplications partielles
  puis la tentative de libération logique ;
- l'exception de duplication/interruption reste l'exception primaire et
  n'est ni enveloppée ni remplacée ;
- chaque duplication partielle fait l'objet d'une seule tentative de
  fermeture ; une erreur de nettoyage, y compris une interruption, est
  ajoutée comme note et ne bloque pas les fermetures suivantes ;
- la libération logique est tentée après les fermetures partielles, même
  si l'une d'elles a été interrompue ;
- si la libération logique échoue, l'objet de reprise reste accessible
  via RouteGenerationMemfdConsumer.recovery_from(error) et permet
  de retenter uniquement cette libération, sans descripteur à refermer.

Les tests doivent injecter une interruption lors d'une duplication après
au moins une duplication réussie. Ils vérifient la fermeture unique des
duplicatas partiels, la tentative de libération logique et la propagation
inchangée de l'interruption. Un second cas combine interruption de
duplication et échec de libération, puis vérifie la reprise explicite de
la référence sans nouvelle fermeture de descripteur.

**Fichiers concernés :**
- src/runtime/route_generation_memfd.py ;
- tests/runtime/test_route_generation_memfd.py.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** G4.2.65 est définie ; l'implémentation et les tests restent
à réaliser et à valider localement.


**Implémentation publiée — G4.2.65 :**
- le rollback de acquire() intercepte désormais BaseException afin que
  les interruptions pendant la duplication déclenchent elles aussi le
  nettoyage des duplications partielles et la libération logique ;
- l'interruption initiale reste propagée telle quelle ; les interruptions
  de fermeture partielle sont ajoutées comme notes et n'empêchent pas les
  fermetures suivantes ni la tentative de libération ;
- si la libération logique échoue, le consommateur de reprise est attaché
  à l'exception primaire et ne détient aucun descripteur ; close() permet
  de retenter uniquement cette libération ;
- deux tests couvrent l'interruption de duplication avec rollback réussi,
  puis l'interruption combinée à un échec de fermeture partielle et de
  libération, avec reprise explicite de la référence.

**Fichiers modifiés :**
- src/runtime/route_generation_memfd.py ;
- tests/runtime/test_route_generation_memfd.py.

**Commits d'implémentation :**
- source : 6a061218 ;
- tests : c3c3ae6e.

**Statut :** implémentation publiée ; G4.2.65 reste ouverte jusqu'à
validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.65 :**
- pytest ciblés : **87 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

La validation confirme que l'interruption pendant une duplication déclenche
le rollback, que l'interruption primaire est conservée et que les erreurs
survenant pendant le nettoyage n'empêchent pas la tentative de libération
logique. Lorsque cette libération échoue, la référence reste récupérable
sans descripteur à refermer. **G4.2.65 est validée et clôturée.**

### G4.2.66 — Continuité du rollback sur plusieurs duplications partielles

Les tests de G4.2.65 couvrent l'interruption du nettoyage d'une duplication
partielle, mais pas encore le cas où plusieurs duplications ont réussi avant
l'interruption de la duplication suivante. Le rollback parcourt alors
plusieurs descripteurs : une interruption pendant la fermeture du premier
ne doit pas empêcher la tentative de fermeture des suivants ni la libération
logique de la génération.

La tranche doit vérifier précisément ce chemin :
- au moins deux blocs sont dupliqués avec succès, puis une interruption
  survient pendant la duplication d'un bloc ultérieur ;
- la fermeture du premier duplicata déclenche une sous-classe de
  `BaseException`, après avoir réellement fermé son descripteur ;
- le rollback poursuit la fermeture du second duplicata et tente ensuite
  la libération logique ;
- l'interruption de duplication initiale reste l'exception propagée ;
  l'interruption de fermeture est ajoutée comme note ;
- chaque duplicata partiel ne fait l'objet que d'une seule tentative de
  fermeture et aucun descripteur ne reste ouvert ;
- la référence logique n'est plus active après un rollback réussi.

Si le test révèle que l'implémentation actuelle ne respecte pas ce contrat,
corriger uniquement le chemin de rollback concerné. Ne pas modifier le
protocole de transport ni introduire un mécanisme de gestion parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** G4.2.66 est définie ; elle reste à implémenter ou à confirmer
par le test ciblé, puis à valider localement.


**Test ciblé publié — G4.2.66 :**
- le test provoque deux duplications réussies, puis une interruption de la
  troisième ;
- la fermeture du premier duplicata ferme effectivement son descripteur,
  puis déclenche une interruption ; le rollback doit néanmoins fermer le
  second duplicata et libérer la référence logique ;
- le test vérifie la propagation de l'interruption de duplication initiale,
  la note de nettoyage, l'unicité des tentatives de fermeture et l'absence
  de référence active résiduelle ;
- l'inspection confirme que l'implémentation actuelle satisfait déjà ce
  contrat grâce au traitement indépendant de chaque fermeture dans le
  rollback ; aucune modification du code runtime n'est nécessaire.

**Commit du test :** 4c52eeff.

**Statut :** test publié ; G4.2.66 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.66 :**
- pytest ciblés : **88 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

La validation confirme que le rollback poursuit la fermeture de chaque
duplication partielle malgré une interruption de nettoyage, puis libère la
référence logique. L'interruption de duplication initiale reste propagée et
l'interruption de fermeture est conservée comme note.
**G4.2.66 est validée et clôturée.**


### G4.2.67 — Idempotence et indisponibilité d'un consommateur libéré

La fermeture réussie d'un `RouteGenerationMemfdConsumer` rend sa référence
logique et ses descripteurs définitivement indisponibles. Le contrat doit
être explicite et testé sur les opérations publiques qui peuvent être
réappelées après cette fermeture :

- un second appel à `close()` est sans effet et ne relance ni fermeture de
  descripteur ni libération de référence logique ;
- `blocks` et `data_handles` refusent l'accès après libération au lieu
  d'exposer des descripteurs fermés ou des métadonnées présentées comme
  encore détenues ;
- `__enter__()` refuse l'entrée dans un consommateur déjà libéré ;
- ces refus ne réacquièrent pas implicitement la génération et ne modifient
  pas l'état du gestionnaire.

Le test doit fermer un consommateur normalement, répéter `close()`, puis
vérifier les refus d'accès et d'entrée ainsi que l'absence de seconde
libération logique. Si le comportement actuel satisfait déjà le contrat,
aucune modification runtime n'est nécessaire.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** G4.2.67 est définie ; elle reste à examiner, tester et valider
localement.


**Test ciblé publié — G4.2.67 :**
- le test ferme un consommateur puis rappelle `close()` et vérifie que la
  libération logique n'est exécutée qu'une fois ;
- il vérifie que le descripteur dupliqué est fermé, que `blocks` et
  `data_handles` refusent l'accès après libération et que `__enter__()`
  refuse un consommateur déjà libéré ;
- il vérifie enfin que la génération ne conserve aucun consommateur actif ;
- le comportement runtime existant satisfait déjà ces invariants ; aucune
  modification de production n'est nécessaire.

**Commit du test :** 030dc13c.

**Statut :** test publié ; G4.2.67 reste ouverte jusqu'à validation locale.


**Correction du test G4.2.67 — 2026-12-08 :**
- la première exécution a révélé que `RouteRuntimeManager` est une
  dataclass gelée : le remplacement de `release_consumer` sur l'instance
  provoquait `FrozenInstanceError` avant l'exécution des assertions ;
- le test instrumente désormais la méthode au niveau de la classe, en
  conservant l'appel à l'implémentation originale ;
- aucune modification du runtime n'a été effectuée.

**Commit correctif du test :** 5458ec95.

**Statut :** G4.2.67 reste ouverte jusqu'à une nouvelle validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.67 :**
- pytest ciblés : **89 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

La validation après correction confirme l'idempotence de `close()`, l'indisponibilité des propriétés et le refus d'entrée dans un consommateur libéré. **G4.2.67 est validée et clôturée.**


### G4.2.68 — Préserver les erreurs du corps lors de la sortie du contexte consommateur

La sortie du contexte `RouteGenerationMemfdConsumer` appelle `close()`.
Lorsque le corps du contexte a déjà levé une exception et que le nettoyage
échoue également, `__exit__()` doit préserver l'exception du corps et lui
ajouter une note décrivant l'échec du nettoyage. En l'absence d'exception
du corps, l'erreur de nettoyage doit être propagée normalement.

Les tests ciblés doivent couvrir les deux chemins :
- exception du corps + échec de libération logique : l'exception du corps
  reste l'objet propagé, l'échec du nettoyage est ajouté à ses notes, les
  descripteurs sont fermés une seule fois et la référence logique reste
  active/récupérable ;
- corps sans erreur + échec de libération logique : l'erreur de nettoyage
  est propagée sans être masquée et la référence logique reste retentable ;
- après restauration du gestionnaire, un nouvel appel à `close()` libère
  la référence logique sans tenter de refermer les descripteurs déjà fermés.

Ne pas changer le contrat de gestionnaire ni introduire un mécanisme
parallèle. Modifier `__exit__()` uniquement si les tests démontrent un
écart au comportement attendu.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.68 :**
- deux tests couvrent la préservation de l'exception du corps et la
  propagation de l'erreur de nettoyage lorsqu'aucune exception du corps
  n'existe ;
- ils vérifient la fermeture unique des descripteurs, le maintien de la
  référence logique après échec, puis sa libération par reprise explicite ;
- le comportement runtime existant semble satisfaire le contrat ; la
  validation locale doit le confirmer avant toute conclusion.

**Statut :** tests publiés ; G4.2.68 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.68 :**
- pytest ciblés : **91 passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : première exécution avec deux remarques `SIM117` dans les nouveaux tests ; les contextes imbriqués ont été regroupés ;
- après correction, Ruff sur les huit fichiers concernés : **All checks passed**.

Les deux chemins de sortie du contexte sont validés : l'exception du corps reste prioritaire si le nettoyage échoue, tandis qu'une erreur de nettoyage est propagée en l'absence d'erreur du corps. La référence logique reste retentable après échec. **G4.2.68 est validée et clôturée.**


### G4.2.69 — Continuité de fermeture après erreur d'un descripteur

Le consommateur possède potentiellement plusieurs duplications de descripteurs.
Lors de `close()`, une erreur sur la fermeture d'un descripteur ne doit pas
empêcher la tentative de fermeture des suivants ni la libération de la
référence logique de génération.

Le test doit couvrir :
- au moins deux descripteurs détenus ;
- la fermeture réelle du premier descripteur, suivie d'une erreur injectée ;
- la tentative de fermeture du second descripteur malgré cette erreur ;
- la libération effective de la référence logique ;
- la propagation d'une erreur agrégée qui conserve l'erreur de fermeture
  initiale comme cause ;
- l'état final fermé et l'idempotence d'un nouvel appel à `close()`, sans
  nouvelle tentative de fermeture ni nouvelle libération.

Ne pas changer le runtime si le comportement actuel satisfait déjà ces
invariants. Aucun mécanisme parallèle de gestion des descripteurs ne doit
être introduit.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.69 :**
- un test injecte une erreur après fermeture réelle du premier duplicata ;
- il vérifie que le second descripteur est néanmoins fermé, que la
  référence logique est libérée et que l'erreur est propagée avec sa cause ;
- il vérifie également l'idempotence de `close()` après cette fermeture
  avec erreur ;
- aucune modification runtime n'est anticipée : le test doit confirmer
  le comportement existant.

**Statut :** test publié ; G4.2.69 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.69 :**
- pytest ciblés : **92 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

La fermeture tente bien chaque descripteur même après une erreur sur le premier,
puis libère la référence logique. L'erreur de fermeture est conservée comme
cause agrégée ; le consommateur est fermé et un nouvel appel à `close()`
n'effectue aucun nettoyage supplémentaire. **G4.2.69 est validée et clôturée.**


### G4.2.70 — Préserver les erreurs de fermeture lors d'un échec de libération logique

Le chemin combiné doit être vérifié : un ou plusieurs descripteurs peuvent
signaler une erreur de fermeture, puis la libération de la référence logique
peut elle-même échouer. Dans ce cas, l'erreur de libération reste l'erreur
propagée et doit conserver les erreurs de fermeture dans ses notes. Le
consommateur reste récupérable : les descripteurs sont déjà fermés, mais la
référence logique doit pouvoir être libérée lors d'un nouvel appel à
`close()`.

Le test doit vérifier :
- au moins deux duplications détenues ;
- fermeture effective des deux descripteurs, avec erreur injectée après
  fermeture du premier ;
- échec de la première libération logique, avec propagation de cette erreur ;
- présence de l'erreur de fermeture dans les notes de l'erreur de libération ;
- état intermédiaire non libéré, mais descripteurs marqués fermés et
  référence toujours active ;
- au second appel, aucune nouvelle fermeture, nouvelle tentative de
  libération réussie et état final libéré.

Ne modifier le runtime que si ce test révèle une perte d'information ou une
rupture de reprise. Ne pas réessayer les fermetures déjà effectuées et ne
pas introduire de mécanisme parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.70 :**
- le test injecte une erreur après fermeture réelle du premier duplicata,
  puis fait échouer la première libération logique ;
- il vérifie la conservation de l'erreur de fermeture dans les notes,
  l'absence de nouvelle fermeture au retry et la libération au second appel ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.70 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.70 :**
- pytest ciblés : **93 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Le scénario combinant erreurs de fermeture et échec de libération est validé :
l'erreur de libération reste propagée, l'erreur de fermeture lui est ajoutée
comme note, les descripteurs ne sont pas refermés au nouvel essai et la
référence logique est finalement libérée. **G4.2.70 est validée et clôturée.**


### G4.2.71 — Agrégation de plusieurs erreurs de fermeture

Les tranches précédentes vérifient qu'une erreur de fermeture n'interrompt
pas le parcours des descripteurs et qu'elle reste conservée lors d'un échec
de libération. Il reste à vérifier le cas où plusieurs descripteurs échouent
indépendamment pendant la même fermeture.

Le test utilise au moins trois duplications et provoque deux erreurs
distinctes, après fermeture effective des descripteurs concernés. Il vérifie
que chaque descripteur est tenté exactement une fois, que tous sont fermés,
que la référence logique est libérée et que l'erreur publique conserve les
deux erreurs originales dans son groupe de cause, dans l'ordre de parcours.
Un nouvel appel à `close()` ne doit répéter ni fermeture ni libération.

Ne modifier le runtime que si le test révèle que l'agrégation perd une
erreur ou que le parcours s'interrompt prématurément. Ne pas introduire de
gestionnaire parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.71 :**
- trois duplications sont fermées ; la première et la troisième signalent
  chacune une erreur après fermeture réelle ;
- le test vérifie la tentative unique de chaque fermeture, l'agrégation
  ordonnée des deux erreurs, la libération logique et l'idempotence ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.71 reste ouverte jusqu'à validation locale.



**Validation locale reçue le 2026-12-08 — G4.2.71 :**
- pytest ciblés : **94 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Le test confirme que les trois descripteurs sont tous traités, que les deux
erreurs distinctes sont conservées dans le groupe de cause dans leur ordre
d'apparition et que la référence logique est libérée. Un nouvel appel à
`close()` ne répète aucun nettoyage. **G4.2.71 est validée et clôturée.**


### G4.2.72 — Indépendance de durée de vie entre producteur et consommateur memfd

La duplication effectuée à l'acquisition doit établir une propriété de
possession indépendante : fermer le descripteur du producteur ne doit pas
invalider la duplication détenue par le consommateur. Cette vérification
complète le cas déjà couvert où la fermeture du consommateur laisse le
descripteur du producteur utilisable.

Le test doit vérifier :
- acquisition d'un consommateur à partir d'un bloc producteur valide ;
- distinction effective entre le FD du producteur et celui du duplicata ;
- fermeture du producteur après acquisition ;
- lecture complète du payload depuis le duplicata après fermeture du
  producteur ;
- maintien de la référence logique tant que le consommateur est actif ;
- fermeture du consommateur et libération de sa référence logique ;
- nettoyage sûr même si une assertion échoue.

Ne modifier le runtime que si la duplication ne garantit pas cette
indépendance. Ne pas introduire de gestionnaire ou de mécanisme de durée de
vie parallèle : la propriété doit découler de la duplication FD existante.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Test ciblé publié — G4.2.72 :**
- le test ferme le producteur immédiatement après l'acquisition ;
- il vérifie que le consommateur peut toujours lire le payload via son FD
  indépendant, puis libère normalement sa référence de génération ;
- aucune modification runtime n'est anticipée.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** test publié ; G4.2.72 reste ouverte jusqu'à validation locale.



**Validation locale reçue le 2026-12-08 — G4.2.72 :**
- pytest ciblés : **95 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

La fermeture du producteur n'invalide pas le duplicata : le consommateur
continue à lire le payload et conserve sa référence logique jusqu'à sa
propre fermeture. **G4.2.72 est validée et clôturée.**


### G4.2.73 — Préserver l'ordre des blocs et des DataHandles du consommateur

Lorsque plusieurs blocs sont transmis à l'acquisition, le consommateur doit
conserver leur correspondance et leur ordre. Les métadonnées exposées dans
`data_handles` doivent suivre exactement l'ordre des blocs détenus dans
`blocks`, sans permutation ni association croisée entre un handle et son
contenu.

Le test utilise trois blocs distincts, avec des identifiants et payloads
différents. Il vérifie :
- l'ordre des handles dans `data_handles`, identique à celui des blocs
  producteurs transmis ;
- l'ordre et l'identité des handles dans les duplications détenues ;
- la lecture de chaque payload correspondant à son handle ;
- l'indépendance des descripteurs du consommateur par rapport aux producteurs ;
- le nettoyage du consommateur et des producteurs, même en cas d'échec
  d'assertion.

Ne modifier le runtime que si la correspondance ou l'ordre est altéré.
Aucun mécanisme parallèle de transport ou de registre n'est requis.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Test ciblé publié — G4.2.73 :**
- trois blocs avec identifiants et contenus distincts sont acquis ensemble ;
- le test vérifie l'ordre des `DataHandle`, la lecture des payloads associés
  et la distinction des descripteurs ;
- aucune modification runtime n'est anticipée.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** test publié ; G4.2.73 reste ouverte jusqu'à validation locale.



**Validation locale reçue le 2026-12-08 — G4.2.73 :**
- pytest ciblés : **96 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Après correction d'une assertion de test qui traitait à tort un `DataHandle`
comme un bloc, l'ordre des handles, leur correspondance avec les payloads et
l'indépendance des descripteurs sont confirmés. **G4.2.73 est validée et clôturée.**


### G4.2.74 — Matérialisation de l'itérable avant acquisition de la référence

L'entrée `blocks` accepte un `Iterable`, qui peut être paresseux et échouer
pendant son parcours. La conversion en tuple doit donc terminer avant toute
acquisition de référence logique ou duplication de descripteur. Une erreur
d'itération ne doit laisser ni lease actif ni duplication partielle.

Le test fournit un générateur qui livre un premier bloc puis lève une
exception distincte. Il vérifie :
- la propagation de l'exception d'itération d'origine ;
- l'absence de tout appel à `MemfdDataBlock.duplicate()` ;
- l'absence de consommateur actif dans la génération ;
- la disponibilité et l'intégrité du bloc producteur après l'échec.

Ne modifier le runtime que si l'itérable est parcouru après acquisition ou
si l'échec laisse des ressources engagées. Ne pas ajouter de couche de
prévalidation ou de gestionnaire parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Test ciblé publié — G4.2.74 :**
- un générateur émet un bloc puis échoue pendant sa matérialisation ;
- le test vérifie l'absence de duplication et de référence logique active,
  ainsi que la conservation du bloc producteur ;
- aucune modification runtime n'est anticipée.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** test publié ; G4.2.74 reste ouverte jusqu'à validation locale.



**Validation locale reçue le 2026-12-08 — G4.2.74 :**
- pytest ciblés : **97 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Le générateur interrompu échoue pendant la matérialisation, avant toute
duplication et avant toute acquisition de référence logique. Le bloc
producteur reste lisible et aucune lease consommateur n'est enregistrée.
**G4.2.74 est validée et clôturée.**


### G4.2.75 — Ne pas dupliquer si l'acquisition de la lease est refusée

L'acquisition de la référence de génération précède la duplication des
descripteurs. Si le gestionnaire de runtime refuse cette acquisition,
aucune duplication ne doit être tentée et le bloc producteur doit rester
intact. L'erreur du gestionnaire doit être propagée sans être remplacée.

Le test injecte un refus explicite de `acquire_consumer()` et vérifie :
- la propagation de la même instance d'exception ;
- un seul appel à l'acquisition de lease avec les identifiants attendus ;
- aucun appel à `MemfdDataBlock.duplicate()` ;
- l'intégrité et la lisibilité du bloc producteur ;
- l'absence de consommateur actif dans la génération.

Aucune modification runtime n'est anticipée : le test doit confirmer que
l'ordre actuel acquisition de lease puis duplication protège correctement
les ressources. Ne pas introduire de mécanisme de réservation parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.75 :**
- le test fait échouer `acquire_consumer()` avant toute lease effective ;
- il vérifie qu'aucune duplication n'est tentée et que le producteur reste
  lisible ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.75 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.75 :**
- pytest ciblés : **98 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Le refus de lease est propagé sans tentative de duplication ; le bloc
producteur reste lisible et aucune référence consommateur n'est enregistrée.
**G4.2.75 est validée et clôturée.**


### G4.2.76 — Rejeter un itérable vide avant toute acquisition

Un itérable vide ne constitue pas un ensemble valide de blocs memfd. Le
consommateur doit le rejeter avant l'acquisition de la référence de génération
et avant toute duplication. Le rejet ne doit laisser aucune ressource engagée.

Le test transmet un itérateur vide et vérifie :
- la levée de `RouteGenerationMemfdConsumerError` avec le motif attendu ;
- l'absence d'appel à `RouteRuntimeManager.acquire_consumer()` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- l'absence de consommateur actif dans la génération.

Aucune modification runtime n'est anticipée : il s'agit de confirmer le
garde-fou d'entrée déjà présent, sans ajouter de mécanisme parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.76 :**
- un itérateur vide est rejeté avant acquisition et duplication ;
- le test vérifie l'absence d'appel aux deux opérations et l'absence de lease active ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.76 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.76 :**
- pytest ciblés : **99 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

L'itérateur vide est rejeté avant toute acquisition de lease ou duplication,
sans consommateur actif résiduel. **G4.2.76 est validée et clôturée.**


### G4.2.77 — Accepter un générateur valide et préserver l'ordre des blocs

Après vérification des erreurs de matérialisation et du rejet d'un itérable
vide, le chemin nominal d'un itérable paresseux doit être confirmé. Un
générateur non vide doit être entièrement consommé, puis ses blocs doivent
être dupliqués dans le même ordre, sans dissocier les DataHandle de leurs
payloads.

Le test fournit deux blocs distincts par un générateur et vérifie :
- une duplication par bloc, dans l'ordre de production ;
- l'ordre des DataHandle exposés par le consommateur ;
- l'identifiant et le payload correspondant à chaque duplication ;
- l'indépendance des descripteurs du consommateur par rapport aux producteurs ;
- l'acquisition puis la libération de la référence logique ;
- le nettoyage des duplications et des producteurs.

Ne modifier le runtime que si le générateur valide n'est pas accepté ou si
l'ordre/la correspondance est altéré. Ne pas ajouter de couche de gestion
des itérables ni de mécanisme parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.77 :**
- deux blocs aux identifiants et payloads distincts sont fournis par un
générateur ;
- le test vérifie l'ordre de duplication, des handles et des payloads,
  ainsi que l'indépendance des descripteurs et la libération de la lease ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.77 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.77 :**
- pytest ciblés : **100 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Le générateur non vide est accepté ; les duplications, handles et payloads
conservent leur ordre, les descripteurs sont indépendants et la référence
logique est libérée. **G4.2.77 est validée et clôturée.**


### G4.2.78 — Matérialiser un itérable à passage unique avant la lease

La matérialisation doit consommer l'itérable exactement une fois et atteindre
sa fin avant l'acquisition de la référence logique. Le chemin nominal ne doit
pas réitérer l'objet source après sa conversion en séquence stable.

Le test fournit un itérable instrumenté à passage unique et trace les étapes.
Il vérifie :
- un seul appel à son protocole d'itération ;
- la production complète de tous les blocs avant l'appel à
  `RouteRuntimeManager.acquire_consumer()` ;
- l'ordre ultérieur des duplications, identique à l'ordre de production ;
- la correspondance des handles et des payloads ;
- la libération de la référence logique après fermeture du consommateur.

Ne modifier le runtime que si l'itérable est parcouru plusieurs fois ou si
l'acquisition commence avant la fin de sa matérialisation. Ne pas ajouter de
couche d'adaptation ou de gestionnaire parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.78 :**
- un itérable instrumenté produit deux blocs et journalise sa consommation ;
- le test exige une seule itération complète avant acquisition de la lease,
  puis contrôle l'ordre de duplication et la libération logique ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.78 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.78 :**
- pytest ciblés : **101 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

L'itérable à passage unique est consommé exactement une fois et entièrement
avant l'acquisition de la lease ; les duplications suivent ensuite l'ordre
attendu. **G4.2.78 est validée et clôturée.**


### G4.2.79 — Rejeter un bloc répété dans un générateur avant la lease

La validation d'unicité des identifiants doit également s'appliquer aux
itérables paresseux. Si un générateur livre deux fois le même bloc, l'entrée
doit être rejetée après matérialisation mais avant toute acquisition de
référence logique ou duplication de descripteur.

Le test fournit deux occurrences du même bloc dans un générateur et vérifie :
- le rejet par `RouteGenerationMemfdConsumerError` avec le motif d'unicité ;
- l'absence d'appel à `RouteRuntimeManager.acquire_consumer()` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité et l'intégrité du bloc producteur ;
- l'absence de consommateur actif dans la génération.

Ne modifier le runtime que si la validation d'unicité est contournée par
l'itérable ou si une ressource est engagée avant le rejet. Ne pas ajouter de
registre ni de prévalidation parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.79 :**
- un générateur transmet deux fois le même bloc ;
- le test vérifie le rejet avant acquisition et duplication, sans lease
  résiduelle et sans altération du producteur ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.79 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.79 :**
- pytest ciblés : **102 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Le doublon livré par le générateur est rejeté avant acquisition et duplication ;
le producteur reste lisible et aucune lease active ne subsiste.
**G4.2.79 est validée et clôturée.**


### G4.2.80 — Préserver l'échec du protocole `__iter__` avant la lease

L'échec peut survenir dès l'obtention de l'itérateur, avant même que son
parcours commence. Cet échec doit être propagé tel quel, sans acquisition de
référence logique, duplication de bloc ni altération du producteur.

Le test fournit un objet dont `__iter__()` lève une exception instrumentée.
Il vérifie :
- la propagation de la même instance d'exception ;
- l'absence d'appel à `RouteRuntimeManager.acquire_consumer()` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité du bloc producteur ;
- l'absence de consommateur actif dans la génération.

Ne modifier le runtime que si l'exception est masquée/remplacée ou si une
ressource est engagée avant l'échec. Ne pas ajouter de couche de gestion des
itérateurs.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.80 :**
- un itérable dont `__iter__()` échoue immédiatement transmet une exception
  déterminée ;
- le test vérifie sa propagation exacte et l'absence de lease/duplication ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.80 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.80 :**
- pytest ciblés : **103 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

L'échec immédiat de `__iter__()` est propagé avec la même instance ; aucune
acquisition ni duplication n'a lieu, et le producteur reste lisible.
**G4.2.80 est validée et clôturée.**


### G4.2.81 — Préserver une interruption pendant la matérialisation

Un itérable peut être interrompu après avoir déjà livré un ou plusieurs blocs.
Une interruption de type `BaseException` pendant ce parcours doit être
propagée telle quelle, avant toute acquisition de lease ou duplication ; les
blocs déjà observés restent la propriété du producteur et doivent rester
intacts.

Le test fournit un générateur qui livre un bloc puis lève une
`KeyboardInterrupt` instrumentée. Il vérifie :
- la propagation de la même instance de `KeyboardInterrupt` ;
- l'absence d'appel à `RouteRuntimeManager.acquire_consumer()` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité du bloc déjà livré ;
- l'absence de consommateur actif dans la génération.

Ne modifier le runtime que si l'interruption est masquée/remplacée ou si une
ressource est engagée avant la fin de la matérialisation. Ne pas ajouter de
couche de gestion des itérateurs.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.81 :**
- un générateur livre un bloc puis lève une `KeyboardInterrupt` déterminée ;
- le test vérifie la propagation exacte et l'absence de lease/duplication,
  sans fermeture ni altération du bloc producteur ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.81 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.81 :**
- pytest ciblés : **104 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

L'interruption pendant le parcours est propagée avec la même instance de
`KeyboardInterrupt`, sans acquisition ni duplication ; le bloc déjà livré
reste intact. **G4.2.81 est validée et clôturée.**


### G4.2.82 — Rejeter les métadonnées de stockage incompatibles avant la lease

La matérialisation d'un générateur peut contenir plusieurs blocs. Tous les
DataHandle doivent être vérifiés avant tout engagement : si l'un d'eux déclare
un stockage autre que `memfd`, l'ensemble doit être rejeté avant l'acquisition
de la référence logique et avant la duplication du premier bloc, même si les
blocs précédents sont valides.

Le test transmet par générateur un bloc valide suivi d'un bloc dont le
DataHandle déclare `shm`. Il vérifie :
- le rejet par `RouteGenerationMemfdConsumerError` ;
- l'absence d'appel à `RouteRuntimeManager.acquire_consumer()` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` pour le bloc valide comme
  pour le bloc invalide ;
- la lisibilité des deux blocs producteurs ;
- l'absence de consommateur actif dans la génération.

Ne modifier le runtime que si la validation est partielle ou intervient après
un engagement de ressource. Ne pas ajouter de validation parallèle au
contrôle déjà porté par les DataHandle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.82 :**
- un générateur fournit un bloc valide puis un bloc au stockage déclaré `shm` ;
- le test exige le rejet global avant toute lease ou duplication, sans
  altération des deux producteurs ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.82 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.82 :**
- pytest ciblés : **105 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Un DataHandle déclarant `shm` est rejeté avant acquisition et duplication,
les deux blocs producteurs restant lisibles. **G4.2.82 est validée et clôturée.**


### G4.2.83 — Détecter les identifiants répétés sur des blocs distincts

Le contrôle d'unicité ne doit pas se limiter à détecter deux occurrences du
même objet Python. Deux objets `MemfdDataBlock` distincts peuvent exposer des
DataHandle portant le même `handle_id` ; ils doivent être rejetés avant toute
acquisition de lease ou duplication.

Le test crée deux blocs producteurs indépendants avec le même identifiant et
les transmet via un générateur. Il vérifie :
- que les deux objets sont distincts mais exposent le même identifiant ;
- le rejet par `RouteGenerationMemfdConsumerError` pour violation d'unicité ;
- l'absence d'appel à `RouteRuntimeManager.acquire_consumer()` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité des deux producteurs et l'absence de consommateur actif.

Ne modifier le runtime que si l'unicité est contrôlée par identité d'objet au
lieu de l'identifiant contractuel du DataHandle. Ne pas introduire de registre.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.83 :**
- deux blocs memfd indépendants partagent le même `handle_id` ;
- le test exige le rejet avant acquisition/duplication et la préservation des
  deux producteurs ;
- aucune modification runtime n'est anticipée.

**Validation locale reçue le 2026-12-08 — G4.2.83 :**
- pytest ciblés : **105 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Deux blocs producteurs distincts portant le même `handle_id` sont rejetés
avant acquisition et duplication ; les deux producteurs restent lisibles.
Le test est déjà présent dans la suite validée à 105 tests.
**G4.2.83 est validée et clôturée.**


### G4.2.84 — Rejeter un objet qui n'expose pas un DataHandle

La vérification du stockage `memfd` doit d'abord garantir que la métadonnée
exposée est réellement une instance de `DataHandle`. Un bloc valide suivi
d'un bloc dont l'attribut `handle` a été remplacé par un objet arbitraire doit
être rejeté avant toute acquisition de lease ou duplication du premier bloc.

Le test fournit les deux blocs via un générateur et vérifie :
- le rejet par `RouteGenerationMemfdConsumerError` avec le motif de
  métadonnées DataHandle attendu ;
- l'absence d'appel à `RouteRuntimeManager.acquire_consumer()` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité des deux producteurs après restauration de la métadonnée
  originale du second bloc ;
- l'absence de consommateur actif dans la génération.

Ne modifier le runtime que si le contrôle `isinstance(handle, DataHandle)`
est absent ou intervient après un engagement de ressource. Ne pas ajouter de
validation parallèle.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.84 :**
- un générateur fournit un bloc valide puis un bloc dont `handle` n'est pas
  un `DataHandle` ;
- le test exige le rejet global avant lease/duplication et vérifie que les
  deux producteurs restent lisibles après restauration du handle ;
- aucune modification runtime n'est anticipée.

**Statut :** test publié ; G4.2.84 reste ouverte jusqu'à validation locale.



**Validation locale reçue le 2026-12-08 — G4.2.84 :**
- pytest ciblés : **107 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** après correction
  de la dernière occurrence B010 ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Un objet arbitraire utilisé comme métadonnée `handle` est rejeté avant
acquisition et duplication ; les producteurs restent lisibles après
restauration du handle original. **G4.2.84 est validée et clôturée.**


### G4.2.85 — Rejeter les éléments qui ne sont pas des blocs memfd

L'annotation `Iterable[MemfdDataBlock]` ne garantit pas à elle seule le type
des éléments fournis à l'exécution. Un générateur peut livrer un bloc valide
puis un objet arbitraire. Le consommateur doit rejeter l'ensemble avec
`RouteGenerationMemfdConsumerError` avant de lire les métadonnées des
éléments, d'acquérir la référence logique ou de dupliquer le premier bloc.

Le test fournit un générateur contenant un `MemfdDataBlock` valide suivi d'un
objet sans interface de bloc. Il vérifie :
- le rejet par `RouteGenerationMemfdConsumerError` avec un message identifiant
  l'exigence de `MemfdDataBlock` ;
- l'absence d'appel à `RouteRuntimeManager.acquire_consumer()` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité du producteur valide ;
- l'absence de consommateur actif dans la génération.

Ne modifier le runtime que pour ajouter le contrôle de type avant tout accès
à l'attribut `handle`. Ne pas introduire de protocole ou d'abstraction parallèle :
le type concret `MemfdDataBlock` est déjà le contrat de cette API.

**Fichiers concernés :**
- `src/runtime/route_generation_memfd.py` ;
- `tests/runtime/test_route_generation_memfd.py`.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.85 :**
- un générateur fournit un bloc valide puis un objet qui n'est pas un
  `MemfdDataBlock` ;
- le test exige le rejet global avant lecture des handles, lease et
  duplication, sans altération du producteur valide ;
- le contrôle runtime attendu est localisé dans l'entrée existante
  `RouteGenerationMemfdConsumer.acquire()`.

**Statut :** test publié ; G4.2.85 reste ouverte jusqu'à validation locale.

**Validation locale reçue le 2026-12-08 — G4.2.85 :**
- pytest ciblés : **108 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Un élément non MemfdDataBlock est rejeté avant lecture de ses handles,
acquisition et duplication ; le producteur valide reste lisible.
**G4.2.85 est validée et clôturée.**


### G4.2.86 — Vérifier le rollback réel après fermeture d'un producteur

Le rollback de duplication doit aussi fonctionner face à un descripteur
producteur réellement fermé, et pas seulement face à une exception injectée
dans duplicate(). Le scénario fournit un bloc valide suivi d'un bloc déjà
fermé : le premier duplicata est créé, puis la duplication du second échoue.

Le test vérifie :
- la propagation de MemfdDataBlockError lors de la duplication du bloc fermé ;
- la fermeture effective du duplicata partiel créé pour le premier bloc ;
- la lisibilité du producteur valide original ;
- le maintien à l'état fermé du second producteur ;
- la libération de la référence de génération, sans consommateur actif.

Aucune modification runtime n'est anticipée : le rollback existant doit
suffire. Ne pas ajouter de couche de gestion de ressources.

**Fichiers concernés :**
- tests/runtime/test_route_generation_memfd.py ;
- src/runtime/route_generation_memfd.py uniquement si le test révèle un défaut.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Validation locale reçue le 2026-12-08 — G4.2.86 :**
- pytest ciblés : **109 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Le rollback ferme effectivement le duplicata partiel lorsque la duplication
d'un producteur déjà fermé échoue ; le producteur valide reste intact et
aucun consommateur ne demeure actif. **G4.2.86 est validée et clôturée.**

### G4.2.87 — Préserver un lease préexistant lors d'un identifiant consommateur déjà actif

Un appel à `RouteGenerationMemfdConsumer.acquire()` peut recevoir un
`consumer_id` déjà enregistré sur la génération. Le refus du gestionnaire
ne doit ni dupliquer les blocs ni libérer le lease détenu par le consommateur
déjà actif. Ce cas distingue explicitement l'échec d'acquisition d'un échec
survenant après acquisition, qui seul déclenche le rollback local.

Le test acquiert d'abord directement un lease pour un identifiant, puis
appelle l'adaptateur memfd avec le même identifiant. Il vérifie :
- le rejet par `RouteGenerationLifecycleError` ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité du producteur ;
- le maintien exact de l'identifiant préexistant dans
  `active_consumers` après le rejet ;
- la libération explicite du lease de préparation à la fin du test.

Ne modifier le runtime que si l'échec d'acquisition déclenche à tort une
duplication ou un rollback du lease préexistant. Le lease n'appartient pas à
l'appel qui a échoué ; aucun mécanisme de gestion supplémentaire ne doit être
introduit.

**Fichiers concernés :**
- `tests/runtime/test_route_generation_memfd.py` ;
- `src/runtime/route_generation_memfd.py` uniquement si le test révèle un défaut.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.87 :**
- un lease existant est établi pour un `consumer_id`, puis l'adaptateur
  tente d'acquérir le même identifiant ;
- le test exige le rejet sans duplication et sans libération du lease
  préexistant ; le producteur doit rester lisible.

**Validation locale reçue le 2026-12-08 — G4.2.87 :**
- pytest ciblés : **111 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Une tentative avec un identifiant déjà actif est rejetée sans duplication
et sans libération du lease préexistant. **G4.2.87 est validée et clôturée.**


### G4.2.88 — Refuser un nouveau consommateur sur une génération en drainage

L'adaptateur memfd doit respecter le cycle de vie de la génération : une
génération passée à l'état `draining` n'accepte plus de nouveau consommateur.
Le test exerce ce refus via `RouteGenerationMemfdConsumer.acquire()`, et
non uniquement via l'API du gestionnaire.

Le test active puis met la génération en drainage avant la tentative. Il
vérifie :
- le rejet par `RouteGenerationLifecycleError` indiquant que l'acquisition
  exige une génération active ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité du producteur original ;
- l'absence de consommateur actif après le rejet.

Ne modifier le runtime que si l'adaptateur duplique des blocs avant que le
gestionnaire refuse l'acquisition ou si un lease est créé malgré le drainage.
Le contrôle du cycle de vie reste dans `RouteRuntimeManager` et le module
de cycle de vie existant ; ne pas ajouter de vérification parallèle dans
l'adaptateur.

**Fichiers concernés :**
- `tests/runtime/test_route_generation_memfd.py` ;
- `src/runtime/route_generation_memfd.py` ou
  `src/runtime/route_generation_lifecycle.py` uniquement si le test révèle
  un défaut.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Test ciblé publié — G4.2.88 :**
- une génération est mise en drainage avant l'appel à l'adaptateur ;
- le test exige le refus avant duplication, sans altération du producteur
  ni apparition d'un consommateur actif.

**Validation locale reçue le 2026-12-08 — G4.2.88 :**
- pytest ciblés : **111 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

L'adaptateur refuse un nouveau consommateur lorsque la génération est en
drainage, avant duplication ; le producteur reste lisible et aucun lease
n'est créé. **G4.2.88 est validée et clôturée.**

### G4.2.89 — Refuser un consommateur sur une génération candidate non activée

Une génération matérialisée mais pas encore activée ne doit pas accepter de
lease consommateur. L'adaptateur memfd doit transmettre la demande au
gestionnaire de cycle de vie, qui reste l'autorité sur l'état de génération.

Le test matérialise une génération sans l'activer, puis tente d'acquérir un
consommateur via `RouteGenerationMemfdConsumer.acquire()`. Il vérifie :
- le rejet par `RouteGenerationLifecycleError` indiquant qu'une génération
  active est exigée ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité du producteur original ;
- l'absence de consommateur actif dans la génération candidate.

Ne modifier le runtime que si l'adaptateur contourne le contrôle du
gestionnaire, duplique avant le refus ou laisse un lease actif. Ne pas ajouter
de contrôle d'état parallèle dans l'adaptateur.

**Fichiers concernés :**
- `tests/runtime/test_route_generation_memfd.py` ;
- `src/runtime/route_generation_memfd.py` ou
  `src/runtime/route_generation_lifecycle.py` uniquement si le test révèle
  un défaut.

**Test ciblé publié — G4.2.89 :**
- une génération candidate est matérialisée sans activation ;
- le test exige le refus avant duplication, sans altération du producteur
  ni apparition d'un consommateur actif.

**Validation locale reçue le 2026-12-08 — G4.2.89 :**
- pytest ciblés : **112 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Une génération candidate non activée refuse l'acquisition avant duplication,
sans altération du producteur ni lease résiduel.
**G4.2.89 est validée et clôturée.**

### G4.2.90 — Rejeter un identifiant consommateur invalide avant duplication

L'adaptateur memfd doit laisser le gestionnaire de cycle de vie valider
`consumer_id`. Un identifiant contenant un caractère hors de l'alphabet
contractuel doit être rejeté sans duplication de bloc et sans création de
lease.

Le test appelle l'adaptateur sur une génération active avec un identifiant
contenant une barre oblique. Il vérifie :
- le rejet par `RouteGenerationLifecycleError` pour caractères invalides ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité du producteur original ;
- l'absence de consommateur actif après le rejet.

Ne modifier le runtime que si la validation est absente, intervient après
duplication ou laisse une référence partielle. La validation reste dans
`_validate_consumer_id()` du module de cycle de vie ; ne pas la recopier
dans l'adaptateur.

**Fichiers concernés :**
- `tests/runtime/test_route_generation_memfd.py` ;
- `src/runtime/route_generation_memfd.py` ou
  `src/runtime/route_generation_lifecycle.py` uniquement si le test révèle
  un défaut.

**Test ciblé publié — G4.2.90 :**
- un identifiant contenant `/` est présenté à l'adaptateur ;
- le test exige le rejet avant duplication, sans altération du producteur
  ni apparition d'un consommateur actif.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** test publié ; G4.2.90 reste ouverte jusqu'à validation locale.



**Validation locale reçue le 2026-12-08 — G4.2.90 :**
- pytest ciblés : **113 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Un identifiant consommateur contenant `/` est rejeté par le gestionnaire
avant duplication ; le producteur reste lisible et aucun lease résiduel
n'est créé. **G4.2.90 est validée et clôturée.**


### G4.2.91 — Rejeter un identifiant consommateur trop long avant duplication

Le gestionnaire de cycle de vie impose une longueur maximale de 128
caractères à `consumer_id`. L'adaptateur memfd doit conserver ce contrôle
centralisé : un identifiant de 129 caractères doit être rejeté avant toute
duplication et sans lease résiduel.

Le test appelle l'adaptateur sur une génération active avec un identifiant
de 129 caractères. Il vérifie :
- le rejet par `RouteGenerationLifecycleError` indiquant la limite de
  128 caractères ;
- l'absence d'appel à `MemfdDataBlock.duplicate()` ;
- la lisibilité du producteur original ;
- l'absence de consommateur actif après le rejet.

Ne modifier le runtime que si la validation de longueur est absente,
intervient après duplication ou laisse une référence partielle. La règle
reste dans `_validate_consumer_id()` du module de cycle de vie ; ne pas
la recopier dans l'adaptateur.

**Fichiers concernés :**
- `tests/runtime/test_route_generation_memfd.py` ;
- `src/runtime/route_generation_memfd.py` ou
  `src/runtime/route_generation_lifecycle.py` uniquement si le test révèle
  un défaut.

**Test ciblé publié — G4.2.91 :**
- un identifiant de 129 caractères est présenté à l'adaptateur ;
- le test exige le rejet par le gestionnaire avant duplication, sans
  altération du producteur ni apparition d'un consommateur actif.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** test publié ; G4.2.91 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.91 :**
- pytest ciblés : **114 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Un identifiant consommateur de 129 caractères est rejeté par le gestionnaire
avant duplication ; le producteur reste lisible et aucun lease résiduel
n'est créé. **G4.2.91 est validée et clôturée.**


### G4.2.92 — Rejeter un identifiant consommateur vide avant duplication

Le gestionnaire de cycle de vie exige un consumer_id non vide. L'adaptateur
memfd doit conserver ce contrôle centralisé : une chaîne vide doit être
rejetée avant toute duplication et sans lease résiduel.

Le test appelle l'adaptateur sur une génération active avec consumer_id vide.
Il vérifie :
- le rejet par RouteGenerationLifecycleError indiquant qu'un identifiant
  non vide est requis ;
- l'absence d'appel à MemfdDataBlock.duplicate() ;
- la lisibilité du producteur original ;
- l'absence de consommateur actif après le rejet.

Ne modifier le runtime que si la validation de chaîne vide est absente,
intervient après duplication ou laisse une référence partielle. La règle
reste dans _validate_consumer_id() du module de cycle de vie ; ne pas
la recopier dans l'adaptateur.

**Fichiers concernés :**
- tests/runtime/test_route_generation_memfd.py ;
- src/runtime/route_generation_memfd.py ou
  src/runtime/route_generation_lifecycle.py uniquement si le test révèle
  un défaut.

**Test ciblé publié — G4.2.92 :**
- une chaîne vide est présentée comme consumer_id à l'adaptateur ;
- le test exige le rejet par le gestionnaire avant duplication, sans
  altération du producteur ni apparition d'un consommateur actif.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** test publié ; G4.2.92 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.92 :**
- pytest ciblés : **115 passed** ;
- Ruff sur les huit fichiers concernés : **All checks passed** ;
- Pyright sur les quatre modules runtime : **0 erreur, 0 avertissement, 0 information**.

Un identifiant consommateur vide est rejeté par le gestionnaire avant
duplication ; le producteur reste lisible et aucun lease résiduel n'est
créé. **G4.2.92 est validée et clôturée.**


### G4.2.93 — Préserver un lease lors du rejet d'un identifiant invalide à la libération

La libération d'un consommateur doit valider consumer_id avant toute
modification de la table de génération. Un identifiant vide, contenant un
caractère interdit ou dépassant 128 caractères ne doit jamais permettre
de libérer le lease d'un autre consommateur.

Le test crée une génération active et acquiert un lease valide. Il tente
ensuite trois libérations avec des identifiants invalides (vide, barre
oblique, puis 129 caractères). Pour chaque tentative, il vérifie :
- le rejet par RouteGenerationLifecycleError ;
- la conservation exacte du lease valide préexistant ;
- l'absence de mutation de la liste des consommateurs actifs.

Le contrôle reste centralisé dans _validate_consumer_id() du module de
cycle de vie. Ne pas ajouter de validation parallèle dans l'adaptateur.

**Fichiers concernés :**
- tests/runtime/test_route_generation_lifecycle.py ;
- src/runtime/route_generation_lifecycle.py uniquement si le test révèle
  une mutation avant validation.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_lifecycle.py tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_lifecycle.py tests/runtime/test_route_generation_lifecycle.py src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_lifecycle.py src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Test ciblé publié — G4.2.93 :**
- un lease valide est acquis ;
- les trois formes d'identifiants invalides sont rejetées ;
- le lease valide reste présent après chaque tentative.

**Statut :** test publié ; G4.2.93 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.93 :**
- pytest ciblés : **123 passed** ;
- Ruff sur les dix fichiers concernés : **All checks passed** ;
- Pyright sur les cinq modules runtime : **0 erreur, 0 avertissement, 0 information**.

Les identifiants invalides sont rejetés avant toute mutation et le lease
valide préexistant est conservé. **G4.2.93 est validée et clôturée.**


### G4.2.94 — Refuser une seconde acquisition du même lease sans altérer le premier

Un consommateur ne peut détenir qu'une seule référence par génération.
Une seconde acquisition avec le même `consumer_id` doit être refusée sans
dupliquer l'entrée, supprimer le lease existant ni modifier la table.

Le test crée et active une génération, acquiert une première fois le lease
`component:reader-existing`, puis répète exactement la même acquisition.
Il vérifie :
- le rejet par `RouteGenerationLifecycleError` indiquant que le consommateur
  détient déjà une référence ;
- la conservation exacte d'une seule entrée dans `active_consumers` ;
- la persistance du lease initial après le rejet.

Le contrôle reste dans `acquire_route_generation_consumer()` et sous le
verrou de cycle de vie existant. Ne pas ajouter de registre de leases ni de
mécanisme parallèle.

**Fichiers concernés :**
- `tests/runtime/test_route_generation_lifecycle.py` ;
- `src/runtime/route_generation_lifecycle.py` uniquement si le test révèle
  une duplication ou une mutation incorrecte.

**Test ciblé publié — G4.2.94 :**
- une première acquisition crée le lease ;
- une acquisition répétée avec le même identifiant est rejetée ;
- le lease initial reste présent exactement une fois.

**Validation locale attendue :**
- `python -m pytest -q tests/runtime/test_route_generation_lifecycle.py tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py` ;
- `ruff check src/runtime/route_generation_lifecycle.py tests/runtime/test_route_generation_lifecycle.py src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py` ;
- `pyright src/runtime/route_generation_lifecycle.py src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py`.

**Statut :** test publié ; G4.2.94 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.94 :**
- pytest ciblés : **124 passed** ;
- Ruff sur les dix fichiers concernés : **All checks passed** ;
- Pyright sur les cinq modules runtime : **0 erreur, 0 avertissement, 0 information**.

Une seconde acquisition du même consommateur est rejetée sans duplication
du lease initial. G4.2.94 est validée et clôturée.


### G4.2.95 — Refuser une seconde libération du même lease sans mutation

La libération d'un lease est une transition unique. Après une première
libération réussie, une nouvelle demande avec le même consumer_id doit
être rejetée comme référence inconnue ; elle ne doit ni modifier l'état de
la génération ni recréer ou altérer une référence.

Le test crée une génération active, acquiert un lease, le libère une première
fois, puis répète la libération. Il vérifie :
- le succès de la première libération et l'absence de consommateur actif ;
- le rejet de la seconde demande par RouteGenerationLifecycleError ;
- la conservation de la génération à l'état actif et de la liste des
  consommateurs vide après le rejet.

Le contrôle reste dans release_route_generation_consumer() sous le verrou
de cycle de vie existant. Ne pas introduire d'historique parallèle des leases
ni rendre la libération artificiellement idempotente.

Fichiers concernés :
- tests/runtime/test_route_generation_lifecycle.py ;
- src/runtime/route_generation_lifecycle.py uniquement si le test révèle
  une mutation incorrecte.

Test ciblé publié — G4.2.95 :
- une première libération supprime le lease ;
- une seconde libération est rejetée ;
- l'état actif et l'absence de lease sont conservés.

Validation locale attendue :
- python -m pytest -q tests/runtime/test_route_generation_lifecycle.py tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_lifecycle.py tests/runtime/test_route_generation_lifecycle.py src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_lifecycle.py src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

Statut : test publié ; G4.2.95 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.95 :**
- pytest ciblés : **125 passed** ;
- Ruff sur les dix fichiers concernés : **All checks passed** ;
- Pyright sur les cinq modules runtime : **0 erreur, 0 avertissement, 0 information**.

Une seconde libération du même consommateur est rejetée sans mutation
supplémentaire de la génération. **G4.2.95 est validée et clôturée.**


### G4.2.96 — Préserver les leases des autres consommateurs lors d'une libération

La libération d'un consommateur ne doit affecter que le lease désigné.
Lorsqu'une génération active possède plusieurs consommateurs, libérer l'un
d'eux doit conserver les références de tous les autres.

Le test crée et active une génération, acquiert deux leases distincts
(component:reader-a et component:reader-b), puis libère uniquement
component:reader-a. Il vérifie :
- que le résultat de la libération ne contient plus que
  component:reader-b ;
- que la table persistée contient exactement ce lease restant ;
- que la génération conserve son état active.

Le comportement doit rester assuré par release_route_generation_consumer()
et le verrou de cycle de vie existant. Ne pas ajouter de registre ou de
mécanisme parallèle.

Fichier concerné :
- tests/runtime/test_route_generation_lifecycle.py ;
- src/runtime/route_generation_lifecycle.py uniquement si le test révèle
  une suppression trop large.

Test ciblé publié — G4.2.96 :
- deux consommateurs acquièrent chacun un lease ;
- la libération du premier préserve le second dans le résultat et dans la
table persistée ;
- la génération reste active.

Validation locale attendue :
- python -m pytest -q tests/runtime/test_route_generation_lifecycle.py tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_lifecycle.py tests/runtime/test_route_generation_lifecycle.py src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_lifecycle.py src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

Statut : test publié ; G4.2.96 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.96 :**
- pytest ciblés : **126 passed** ;
- Ruff sur les dix fichiers concernés : **All checks passed** ;
- Pyright sur les cinq modules runtime : **0 erreur, 0 avertissement, 0 information**.

La libération d'un consommateur préserve les leases des autres, dans le
résultat et dans la table persistée. **G4.2.96 est validée et clôturée.**


### G4.2.97 — Maintenir le drainage tant que tous les consommateurs n'ont pas libéré leur lease

Une génération en drainage ne peut être fermée tant qu'au moins un
consommateur conserve une référence. La libération partielle de plusieurs
leases ne doit donc pas abaisser prématurément cette barrière.

Le test crée une génération active, acquiert deux leases, puis passe la
génération en drainage. Il libère le premier lease et vérifie que :
- le second lease reste présent dans le résultat et dans la table persistée ;
- une tentative de fermeture est rejetée avec l'erreur indiquant que des
  consommateurs détiennent encore des références ;
- la génération reste à l'état draining.

Il libère ensuite le dernier lease et vérifie que la fermeture devient
possible. Le comportement reste porté par les fonctions de cycle de vie
existantes ; aucun compteur ou registre parallèle ne doit être ajouté.

**Fichier concerné :**
- tests/runtime/test_route_generation_lifecycle.py ;
- src/runtime/route_generation_lifecycle.py uniquement si le test révèle
  une fermeture prématurée ou une perte de lease.

**Test ciblé publié — G4.2.97 :**
- deux consommateurs acquièrent chacun un lease ;
- la génération passe en drainage ;
- la libération partielle ne permet pas la fermeture ;
- la fermeture devient possible après libération du dernier lease.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_lifecycle.py tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_lifecycle.py tests/runtime/test_route_generation_lifecycle.py src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_lifecycle.py src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Statut :** test publié ; G4.2.97 reste ouverte jusqu'à validation locale.


**Validation locale reçue le 2026-12-08 — G4.2.97 :**
- pytest ciblés : **127 passed** ;
- Ruff sur les dix fichiers concernés : **All checks passed** ;
- Pyright sur les cinq modules runtime : **0 erreur, 0 avertissement, 0 information**.

La génération reste en drainage jusqu'à la libération du dernier lease, puis
sa fermeture est acceptée. **G4.2.97 est validée et clôturée.**


### G4.2.98 — Interdire toute libération de lease après fermeture définitive

La libération d'un consommateur n'est autorisée que lorsque la génération est
active ou en drainage. Après la transition vers closed, même une demande
répétée avec l'identifiant d'un ancien consommateur doit être rejetée sans
modifier l'état persistant.

Le test crée une génération, acquiert un lease, la passe en drainage, libère
le lease, puis ferme la génération. Il répète ensuite la libération du même
identifiant et vérifie :
- le rejet par RouteGenerationLifecycleError avec le garde-fou d'état ;
- le maintien de la génération à l'état closed ;
- l'absence de lease dans la table et dans le fichier de statut persistant.

Le contrôle reste dans release_route_generation_consumer() ; aucun
historique de leases ni mécanisme parallèle n'est requis.

**Fichier concerné :**
- tests/runtime/test_route_generation_lifecycle.py ;
- src/runtime/route_generation_lifecycle.py uniquement si le test révèle
  une mutation après fermeture.

**Test ciblé publié — G4.2.98 :**
- un consommateur acquiert puis libère son lease pendant le drainage ;
- la génération est fermée ;
- une libération tardive du même identifiant est rejetée ;
- l'état closed et l'absence de lease sont préservés dans les données
  chargées et persistées.

**Validation locale attendue :**
- python -m pytest -q tests/runtime/test_route_generation_lifecycle.py tests/runtime/test_route_generation_memfd.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py tests/kernel/test_event_and_dispatcher.py ;
- ruff check src/runtime/route_generation_lifecycle.py tests/runtime/test_route_generation_lifecycle.py src/runtime/route_generation_memfd.py tests/runtime/test_route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py tests/kernel/test_event_and_dispatcher.py tests/runtime/test_cell_message_memfd.py tests/runtime/test_memfd_data_block.py ;
- pyright src/runtime/route_generation_lifecycle.py src/runtime/route_generation_memfd.py src/kernel/event_bus.py src/runtime/cell_message_memfd.py src/runtime/memfd_data_block.py.

**Validation locale reçue le 2026-12-08 — G4.2.98 :**
- pytest ciblés : **128 passed en 0,69 s** ;
- Ruff sur les dix fichiers concernés : **All checks passed** ;
- Pyright sur les cinq modules runtime : **0 erreur, 0 avertissement, 0 information**.

La libération tardive d'un ancien lease est rejetée après fermeture ; la table
et le fichier de statut persistent à l'état closed, sans consommateur actif.
**G4.2.98 est validée et clôturée.**

**Clôture G4.2 :** les 98 tranches sont validées selon leurs résultats
documentés. Les tests ciblés de cycle de vie des générations, de transport
memfd et d'EventBus passent désormais à 128 cas ; Ruff et Pyright sont propres
sur le périmètre des dix fichiers et cinq modules contrôlés. Cette clôture
ne vaut pas validation globale de la suite de tests ni extinction de la dette
Pyright du dépôt. La prochaine étape doit établir une nouvelle mesure globale
reproductible avant de définir les familles de diagnostics restantes.



## G4.3 — Dette Pyright et effectivité des règles de codage

G4.3 traite conjointement la dette de typage et l'application réelle des règles
de programmation. Les règles de `doc/history/code-rules/code_rule.md` et les
invariants des sections 3.2 à 3.4 du présent contrat s'appliquent à chaque
unité de travail. Une règle écrite n'est pas considérée comme respectée sans
preuve adaptée au périmètre.

### G4.3.0 — Baseline Pyright globale enregistrée

Mesure fournie par le mainteneur et rattachée à la révision
`8cc7a3e677e938e8fd6b0686fe60c2dfc6a87492` :

| Mesure | Résultat |
|---|---:|
| Pyright | 1.1.414 |
| Fichiers analysés | 1 791 |
| Erreurs | 1 432 |
| Avertissements | 1 |
| Informations | 0 |
| Fichiers avec diagnostics | 329 |
| Durée | 37,764 s |
| stderr | vide |

Répartition des erreurs par règle :

| Règle Pyright | Erreurs |
|---|---:|
| reportArgumentType | 850 |
| reportAttributeAccessIssue | 182 |
| reportIndexIssue | 170 |
| reportCallIssue | 62 |
| reportOptionalMemberAccess | 44 |
| reportReturnType | 37 |
| reportOptionalSubscript | 27 |
| reportGeneralTypeIssues | 22 |
| reportOperatorIssue | 16 |
| reportMissingImports | 16 |
| reportAssignmentType | 4 |
| reportOptionalIterable | 2 |
| **Total** | **1 432** |

L'unique avertissement est `reportInvalidTypeVarUse` dans
`src/kernel/scheduler_handler_execution.py:84` : `ResultT` devrait être
contravariant dans le protocole générique `SchedulerHandlerResultProjector`.

La mesure précédente connue était de 1 432 erreurs et un avertissement.
Cette nouvelle mesure confirme un total stable, et non une réduction nette de
la dette. Les déplacements entre familles de règles ne constituent pas à eux
seuls une amélioration. La répartition par périmètre communiquée est de
901 diagnostics dans `tests/`, 359 dans `src/`, 164 dans `tools/` et 9 dans
`templates/` ; ces sous-totaux incluent l'avertissement unique et ne doivent
pas être présentés comme un décompte d'erreurs seules.

### G4.3.1 — Inventaire initial de l'effectivité des règles

L'examen de la branche `docs/unification-027x` à la révision de la baseline
établit les faits suivants :

| Source / contrôle | État observé | Portée réelle |
|---|---|---|
| `doc/history/code-rules/code_rule.md` | Source de règles présente (963 lignes) | Philosophie, contrats de composants, instrumentation native, typage, CLI, politiques, résultats immuables, effets de bord, dépendances, tests et documentation |
| Sections 3.2 à 3.4 du présent contrat | Obligations opérationnelles présentes | Hooks, modèle objet, Python 3.14, typage exhaustif, immuabilité, validation et livraison |
| `tests/rules/` | 501 fichiers | Ensemble de tests spécialisés ; ce nombre ne mesure ni les règles couvertes ni leur exhaustivité |
| `tests/rules/test_code_rule_compliance.py` | Contrôle AST transversal présent | Quatre invariants seulement : imports externes autorisés, dataclasses gelées dans `src/contracts`, imports interdits du Scheduler, isolement d'OpenVINO |
| Configuration Ruff | Aucune configuration versionnée repérée à la racine | Les exécutions ciblées rapportées ne prouvent pas une politique globale reproductible |
| Configuration Pyright | Aucune configuration versionnée repérée à la racine | La baseline globale prouve une exécution, pas à elle seule le caractère strict et stable de sa configuration |
| CI GitHub Actions | Aucun workflow YAML ; seul `.github/workflows/README.md` est présent | Aucune exécution automatique de Ruff, Pyright ou pytest n'est établie |

Le contrôle AST actuel ne démontre pas à lui seul la conformité aux règles
suivantes : typage exhaustif et absence de `Any` de convenance, précision des
retours et des génériques, usage justifié des hooks, propriétés et descripteurs,
immutabilité au-delà des dataclasses de contrats, séparation des effets de
bord, frontière CLI/use-case, ni application systématique de la revue
`code_rule_review`. Les tests spécialisés existants doivent être cartographiés
avant toute extension afin de réutiliser leurs preuves et d'éviter les doublons.

### Protocole obligatoire de conformité pour chaque unité G4 à G9

Avant toute modification, l'unité doit identifier les règles applicables de
`code_rule.md` et du présent contrat. Son bilan doit enregistrer :

```text
code_rule_review: done
code_rule_update_required: true|false
code_rule_reason: ...
```

La preuve est consignée sous la forme : règle/invariant, fichiers concernés,
contrôle existant ou contrôle ajouté, résultat réellement observé. Si la règle
n'est pas automatisable de façon pertinente, la revue doit expliciter la
raison et fournir une vérification manuelle traçable. Une exception doit être
locale, bornée, justifiée et ne doit pas servir à masquer une dette.

Les corrections de typage doivent préserver les contrats réels : pas de
`Any`, `object`, `cast`, ignore ou élargissement de signature utilisés comme
échappatoire lorsque le type exact peut être exprimé. Toute exception
nécessaire doit être justifiée au point d'usage et couverte par une preuve
appropriée. Les tests doivent eux-mêmes respecter les règles ; ils ne sont pas
une zone d'exemption.

Aucun framework parallèle de règles n'est introduit. Les contrôles sont
renforcés dans `tests/rules` et les outils déjà retenus, après cartographie
des couvertures existantes. La création d'un workflow CI reste une décision
distincte et ne fait pas partie de cette étape.

### Découpage de G4.3

- **G4.3.0 — baseline :** enregistrée ci-dessus à partir de l'artefact fourni.
- **G4.3.1 — effectivité des règles :** inventaire initial enregistré ;
  cartographie détaillée règle → contrôle → preuve à poursuivre.
- **G4.3.2 — cartographie des diagnostics :** regrouper les diagnostics par
  fichier, famille, couche et cause racine ; distinguer code de production,
  tests et outils.
- **G4.3.3 — priorisation :** établir les lots de correction à partir des
  causes communes et des frontières architecturales, sans choisir les lots
  sur le seul volume d'erreurs.
- **G4.3.4+ — corrections :** une unité cohérente à la fois, revue explicite
  des règles, tests ciblés et mesure de non-régression.
- **Clôture G4.3 :** fournir une nouvelle mesure comparable, documenter la
  dette restante, démontrer l'effectivité des règles sur les périmètres
  traités et définir la suite sans déclarer une conformité globale non prouvée.

**Cartographie G4.3.2 détaillée ci-dessous. Les lots ciblés G4.3.3-A à D et les unités E-1 à E-4 sont désormais clôturés sur leurs périmètres vérifiés ; la prochaine unité est la mesure globale post-lots G4.3.3-E-5.**



### G4.3.2 — Cartographie des diagnostics et premières causes communes

L'analyse de l'artefact JSON complet confirme 1 433 diagnostics : 1 432 erreurs
et un avertissement. La répartition par racine de dépôt est :

| Racine | Diagnostics | Part approximative |
|---|---:|---:|
| `tests/` | 901 | 62,9 % |
| `src/` | 359 | 25,1 % |
| `tools/` | 164 | 11,4 % |
| `templates/` | 9 | 0,6 % |
| **Total** | **1 433** | **100 %** |

Répartition croisée des familles dominantes :

| Famille | tests | src | tools | templates |
|---|---:|---:|---:|---:|
| reportArgumentType | 503 | 261 | 77 | 9 |
| reportIndexIssue | 168 | 0 | 2 | 0 |
| reportAttributeAccessIssue | 134 | 31 | 17 | 0 |
| reportCallIssue | 13 | 2 | 47 | 0 |
| reportReturnType | 0 | 32 | 5 | 0 |
| reportOptionalSubscript | 27 | 0 | 0 | 0 |
| reportMissingImports | 16 | 0 | 0 | 0 |

Les autres diagnostics sont répartis entre les accès membres optionnels,
opérateurs, types généraux, affectations et itérables optionnels. Les nombres
par famille et par racine incluent l'avertissement unique dans
`reportInvalidTypeVarUse`.

#### Causes communes déjà identifiées

1. **Propagation d'un type trop large `object` — cause transversale à confirmer
   par zone.** Parmi les 850 erreurs d'arguments, 206 commencent par un
   argument de type `object`. Les erreurs d'indexation comprennent 143 cas
   où `__getitem__` est absent sur `object`. Les erreurs d'accès d'attribut
   montrent aussi des valeurs `object` utilisées comme contrats plus précis.
   Il faut remonter à la frontière qui a perdu le type (port, fixture,
   résultat, projection ou donnée externe) et restaurer le contrat exact ; ne
   pas remplacer mécaniquement `object` par `Any` ou par un cast.
2. **Projections de mapping insuffisamment décrites dans les tests.** Le fichier
   `tests/runtime/test_bus_visualization_adapter.py` concentre 48 diagnostics.
   Les assertions indexent des structures imbriquées issues de
   `snapshot.to_mapping()` ; le type exposé ne décrit pas les clés et valeurs
   attendues à chaque niveau. Le contrat de projection et les assertions
   doivent être confrontés avant de choisir une structure typée (par exemple
   TypedDict ou résultat structuré), sans relâcher le type en `Any`.
3. **Construction par déballage d'un dictionnaire hétérogène dans les
   fabriques Scheduler.** Trois fichiers de production présentent une série
   cohérente de diagnostics sur une même ligne de `values = dict(...)`, puis
   son déballage `**values` :
   - `src/kernel/scheduler_task_graph.py` : 32 diagnostics ;
   - `src/kernel/scheduler_task_model.py` : 17 diagnostics ;
   - `src/kernel/scheduler_task_launch_preparation.py` : 14 diagnostics.

   Le type inféré du dictionnaire devient une union des types de toutes ses
   valeurs ; le déballage est alors incompatible avec chacun des paramètres
   nommés. Cette famille représente 63 diagnostics concentrés dans trois
   fabriques. Le correctif devra préserver les paramètres précis et la
   construction immuable, en préférant des arguments nommés explicitement ou
   un contrat de données précisément typé plutôt qu'un dictionnaire élargi.
4. **API et stubs VisPy dans l'outil Cell Lens.** Le visualiseur
   `tools/visualize_cell_population_vispy.py` porte 83 diagnostics, dont
   45 appels signalés pour le paramètre `parent`, plusieurs incompatibilités
   de signatures/couleurs et des attributs de caméra ou d'`EmitterGroup`
   inconnus. Cela peut relever d'un décalage entre l'API réellement installée,
   ses stubs et les appels utilisés. Aucune signature ne doit être changée
   avant comparaison avec la version runtime et l'API effective.
5. **Contrats des tests et doubles de test.** Les tests portent 901 diagnostics,
   notamment 503 erreurs d'arguments, 168 d'indexation et 134 d'accès
   d'attribut. Les doubles et fixtures doivent être typés selon les protocoles
   réellement consommés. Les tests ne doivent pas être exclus du contrôle ni
   rendus artificiellement permissifs.

#### Priorité de correction proposée

L'ordre de traitement proposé, à confirmer avant modification du code, est :

- **Lot G4.3.3-A — fabriques Scheduler :** corriger le déballage des
  dictionnaires hétérogènes dans les trois modules ci-dessus ; objectif
  vérifiable : supprimer les 63 diagnostics de cette cause sans changement du
  contrat fonctionnel.
- **Lot G4.3.3-B — projections et fixtures typées :** traiter les structures
  de mapping et les doubles de test à partir des contrats de production.
- **Lot G4.3.3-C — frontières de production :** traiter les valeurs `object`
  et les unions trop larges dans `src/`, par frontière et non par annotation
  cosmétique.
- **Lot G4.3.3-D — Cell Lens / VisPy :** vérifier l'API et les stubs de la
  version réellement utilisée avant toute correction.
- **Lot G4.3.3-E — diagnostics résiduels :** traiter les erreurs restantes
  par familles cohérentes, puis refaire une mesure globale.

Le lot G4.3.3-A a été appliqué sur la branche unique
`docs/unification-027x`, dans les trois fabriques ciblées :

- `src/kernel/scheduler_task_graph.py` : normalisation des séquences en tuples,
  calcul du digest avec arguments nommés, puis construction explicite du graphe ;
- `src/kernel/scheduler_task_model.py` : normalisation des dépendances et
  références en tuples, calcul du digest et construction explicite de la tâche ;
- `src/kernel/scheduler_task_launch_preparation.py` : calcul explicite des
  valeurs avant/après, digest et construction explicite de la mutation de budget.

La modification supprime le déballage des dictionnaires hétérogènes tout en
conservant les champs, l'ordre des valeurs digestées, les tuples immuables et
les validations de construction. Aucun type permissif, cast ou suppression
Pyright n'a été ajouté. Aucun nouveau mécanisme Scheduler n'a été introduit.

**Revue des règles de codage — G4.3.3-A**

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction locale de précision des types ; règles existantes
                   respectées, aucun changement de doctrine requis
```

Preuves de conformité : les trois fabriques utilisent désormais des arguments
nommés explicitement ; les collections restent normalisées en tuples ; les
dataclasses gelées et leurs validations restent inchangées ; les digests
reçoivent les mêmes valeurs et dans le même ordre logique ; aucune suppression
de diagnostic ni conversion artificielle n'est introduite.

**Validation locale reçue le 2026-12-08 — première passe G4.3.3-A :**

- pytest ciblés : **26 passed en 0,12 s** ;
- Pyright ciblé sur les trois modules : **0 erreur, 0 avertissement,
  0 information** ;
- Ruff : six remarques non bloquantes, limitées au tri des imports, à un
  encodage UTF-8 redondant, à l'alias UTC et à une suggestion de simplification
  de parsing signalée comme risquée.

Les corrections Ruff ont été appliquées dans les trois modules :
retrait de l'argument UTF-8 redondant à `encode()`, usage de `datetime.UTC`
pour la comparaison de fuseau, suppression de l'import inutilisé et correction
des lignes vides signalées par `I001`. Une régression syntaxique introduite
lors de cette dernière correction (affectation de `_SHA256_RE`) a été réparée
dans le commit `1826aca8`.

Le dernier diagnostic `FURB162` concernait le remplacement du suffixe `Z`
par `+00:00` avant `datetime.fromisoformat()`. La revue des règles de codage
confirme Python 3.14 comme cible du projet ; cette version accepte directement
le suffixe `Z` (comportement disponible depuis Python 3.11). Le parseur
conserve le contrôle préalable strict du suffixe `Z`, puis vérifie que le
résultat est UTC. Le code a donc été simplifié en
`datetime.fromisoformat(value)`, sans élargir les chaînes acceptées par le
contrat. Un test dédié couvre une date UTC valide, un suffixe alternatif,
une date impossible et une valeur non textuelle.

**Validation locale reçue après la simplification UTC :**

- pytest ciblés : **27 passed en 0,12 s** ;
- Pyright ciblé : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : trois diagnostics dans le fichier de test (I001, C408, SIM115),
  sans diagnostic dans les trois modules de production.

Les trois constats Ruff du test ont été corrigés dans le commit
`91345947` : séparation correcte entre imports et constantes, construction
du dictionnaire littéral et lecture du fichier via `Path.read_text()`.
La validation finale après ce correctif reste à recevoir ; les résultats
27/0 ci-dessus précèdent cette dernière modification du test.

Les tests de contrat déjà présents et directement concernés sont :

- `tests/kernel/test_scheduler_task_graph_0287_r16_r29.py`
- `tests/kernel/test_scheduler_task_model_0287_r16_r28.py`
- `tests/kernel/test_scheduler_task_launch_preparation_0287_r16_r31.py`

Le contrôle Pyright ciblé doit être effectué sur les trois modules de
production ci-dessus. La cible de ce lot est la disparition des 63 diagnostics
attribués aux trois fabriques dans la baseline ; cette disparition ne sera
déclarée acquise qu'après réception du résultat réel. Les tests et le contrôle
Pyright doivent être verts avant clôture du lot.

Le lot n'introduit aucun protocole ou registre et ne modifie pas la
responsabilité du Scheduler.

**Dernière correction Ruff — G4.3.3-A :**

Après le pull du commit `43d8daa8`, le mainteneur a confirmé 27 tests réussis
et Pyright sans diagnostic. Ruff ne signalait plus qu'un `I001` dans le
bloc d'import du test `test_scheduler_task_launch_preparation_0287_r16_r31.py`.
Le symbole privé `_parse_utc` a été replacé en tête des imports du module
(`fbeb4667`). La validation finale Ruff et pytest après ce réordonnancement
reste à recevoir ; la clôture de G4.3.3-A demeure conditionnée à ces résultats.

**Rectification du tri Ruff des imports — G4.3.3-A :**

Le premier réordonnancement de `_parse_utc` dans le commit `fbeb4667` ne
respectait pas l'ordre attendu par Ruff : les noms commençant par une
minuscule/underscore doivent rester après les noms de classes dans ce bloc.
Le bloc a été corrigé dans `b627d03f`, en plaçant `_parse_utc` après les trois
noms de classes. La validation locale après ce commit reste à recevoir ; ne
pas considérer Ruff vert avant son résultat effectif.

**Diagnostic Ruff résolu — G4.3.3-A :**

La vérification locale du mainteneur sur Ruff 0.17.6 (HEAD local
`16e589bb`) a montré que le dernier `I001` ne concernait pas l'ordre des
imports : `ruff check --diff` ne proposait que la suppression d'une ligne
vide supplémentaire entre le dernier import et la constante `NOW`. Les
précédentes interprétations centrées sur l'ordre de `_parse_utc` étaient donc
incorrectes. La correction distante supprime uniquement cette ligne vide,
sans modifier les imports ni le comportement du test.

Le mainteneur a signalé dans son arbre de travail une modification préexistante
de `src/context/git_exchange_server_processor.py`, ainsi que les éléments
non suivis `rapport-ruff.txt` et `tmp/`. Ils sont hors périmètre et ne sont
ni modifiés ni intégrés. La validation Ruff, pytest et Pyright après réception
de cette correction reste à confirmer ; G4.3.3-A n'est pas encore clôturée.


**Clôture vérifiée de G4.3.3-A — 2026-12-08 :**

Le mainteneur a récupéré le commit `cdbd56aa`, qui supprime la seule ligne
vide superflue entre le bloc d'import et la constante `NOW` dans
`tests/kernel/test_scheduler_task_launch_preparation_0287_r16_r31.py`.
Sur cet état, les validations locales sont toutes vertes :

- Ruff 0.17.6 sur le test : **All checks passed** ;
- pytest sur les trois tests Scheduler ciblés : **27 passed en 0,11 s** ;
- Pyright sur les trois modules Scheduler : **0 erreur, 0 avertissement,
  0 information**.

G4.3.3-A est donc clôturée. Les résultats ont été fournis par le mainteneur ;
ils ne sont pas présentés comme une exécution locale de l'assistant.

**Préparation de G4.3.3-B — projections et fixtures typées :**

Le premier périmètre à examiner est
`tests/runtime/test_bus_visualization_adapter.py`, identifié dans la
cartographie initiale avec 48 diagnostics Pyright. Le test indexe les résultats
de `ExistingBusVisualizationSnapshot.to_mapping()` comme des structures JSON
imbriquées. Le contrat de production actuel retourne
`dict[str, JsonValue]`, où `JsonValue` est une union récursive de scalaires,
tuples et mappings ; cette annotation ne décrit pas les clés et les types
spécifiques des projections `events`, `components` et de leurs éléments.

Le module de production associé est
`src/runtime/bus_visualization_adapter.py`. Il définit déjà des vues
immuables (`BusEventView`, `ContextComponentView`,
`ExistingBusVisualizationSnapshot`) et des conversions explicites
`to_mapping()`. Le travail doit partir de ces contrats réels et de tous leurs
consommateurs, avant de choisir entre une projection précisément typée
(`TypedDict` ou autre forme appropriée) et des assertions de test sur les
objets structurés. Ne pas décider à l'avance d'une nouvelle API, ne pas
introduire `Any` pour faire taire Pyright et ne pas modifier la sémantique
JSON observable sans preuve de compatibilité.

Périmètre initial de revue :
- `src/runtime/bus_visualization_adapter.py` ;
- `tests/runtime/test_bus_visualization_adapter.py` ;
- tous les consommateurs de `to_mapping()` et des types de vue concernés,
  à identifier avant correction.

Critères d'acceptation de B : contrat de projection explicite et cohérent
avec les consommateurs existants ; aucune conversion permissive ni suppression
de diagnostic ; tests ciblés et Ruff/Pyright verts sur le périmètre modifié ;
revue des règles consignée avant clôture. Les fixtures et doubles ne seront
élargis qu'après identification de leur contrat réellement consommé.

```text
code_rule_review: pending
code_rule_update_required: pending
code_rule_reason: la stratégie de typage de la projection doit être décidée
                  après inventaire de ses consommateurs
```


**Avancement de l'implémentation G4.3.3-B — contrat de projection :**

L'analyse de l'artefact `autodoc-pyright-diagnostics.json` confirme que les
48 diagnostics de `tests/runtime/test_bus_visualization_adapter.py` sont
exclusivement situés aux lignes 68 à 71. Ils proviennent des indexations
imbriquées de `snapshot.to_mapping()` : Pyright ne connaît que
`dict[str, JsonValue]`, donc ne peut déduire ni les clés des événements ni
celles des composants.

Une première correction a été publiée dans
`src/runtime/bus_visualization_adapter.py` :

- ajout des contrats `BusEventMapping`,
  `ContextComponentMapping` et
  `ExistingBusVisualizationMapping` sous forme de `TypedDict` ;
- annotation précise des trois méthodes `to_mapping()` concernées ;
- ajout de `_thaw_json_mapping()` pour exprimer le retour dictionnaire
  après dégel, tout en conservant la récursion et les valeurs JSON ;
- aucune modification de la forme des clés, des valeurs, des tuples ou de la
  sémantique de projection attendue.

Commits publiés :
- `04c77434` — contrats TypedDict et annotations des projections ;
- `287ff3ac` — import explicite de TypedDict.

Les fichiers de périmètre directement identifiés sont le module de production,
le test runtime et le test de règle `tests/rules/test_bus_visualization_adapter_rule.py`.
La recherche GitHub de références de code n'a pas fourni d'index exploitable ;
l'absence d'autres consommateurs ne doit donc pas être affirmée sur cette seule
base. La validation locale du mainteneur doit confirmer Ruff, les tests runtime
et de règles, ainsi que Pyright sur le module et le test concernés.

**État B : implémentation initiale publiée ; validation locale en attente.**

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: précision statique d'un contrat de projection existant ;
                  aucune modification de la sémantique ni de la doctrine
```


### G4.3.3-B — validation locale : blocage de règles corrigé, revalidation requise

La première validation locale de B a donné :
- Ruff : réussi.
- Pyright sur l'adaptateur et son test runtime : 0 erreur, 0 avertissement, 0 information.
- Pytest ciblé : 9 réussis, 2 échecs dans `tests/rules/test_bus_visualization_adapter_rule.py`.

Les deux échecs provenaient de références à deux documents absents de la branche :
- `doc/architecture/BUS_VISUALIZATION_ADAPTER_0093_R2.md`
- `doc/manifests/MANIFEST_0093_R2_CHANGED_FILES.md`

Le test de règle référençait également la formulation historique « EventBus is observation only », incompatible avec le contrat architectural courant. Il s'agissait d'une dette du test de règle, et non d'un défaut de typage dans l'adaptateur.

Corrections publiées après ce résultat :
- le test de règle lit désormais `doc/DEVELOPMENT_CONTRACT.md` et le rapport existant `PHASE0093_R2_TEST_REPORT.md` ;
- ses assertions vérifient le périmètre réellement documenté par ce rapport ;
- la formulation obsolète « EventBus is observation only » a été remplacée dans le module par : « EventBus remains the canonical cellular transport; this adapter is a passive read consumer. » ;
- le test de règle verrouille désormais explicitement cette formulation canonique.

Commits de correction :
- `567442d5999f9097d87dccdab7e63220a8dca047` — références documentaires et assertions du test de règle ;
- `738c43892ec9b1adef28460411a82b7331fa2c08` — documentation du module réalignée sur le contrat EventBus ;
- `44151d4e4044530dab8488bdad3b2d67fdd53cbc` — assertion de règle sur le contrat EventBus canonique.

`code_rule_review: done`
`code_rule_update_required: false`
`code_rule_reason: correction de références obsolètes et alignement d'une formulation de documentation/test sur un invariant architectural déjà arbitré ; aucune nouvelle règle de programmation n'est introduite.`

Statut B : **correction publiée, validation locale complète encore attendue**. Les résultats Pyright et Ruff précédents restent valides pour les fichiers qu'ils ont contrôlés, mais les deux tests de règle doivent être rejoués après les corrections.


Complément de revalidation G4.3.3-B :
- Après les corrections précédentes, Ruff passe, Pyright reste à zéro diagnostic et 10/11 tests ciblés passent.
- L'unique échec restant était une assertion du test de rapport qui attendait deux phrases absentes du rapport ; celui-ci expose le même périmètre sous forme de champs d'état (scheduler_modified, network_added, qdrant_added, llm_or_openvino_added).
- Assertion corrigée pour vérifier les champs effectivement présents, sans imposer de formulation non documentée.
- Commit : 7b344cf2f201dba6a8e559a75c530974d23780de.
- Statut : correction publiée ; validation locale finale requise avant clôture.


### Clôture vérifiée de G4.3.3-B — 2026-12-08

Le mainteneur a confirmé après récupération des corrections :
- Ruff sur le module, le test runtime et le test de règle : **All checks passed** ;
- tests runtime et règles ciblés : **11 passed en 0,13 s** ;
- Pyright sur le module et le test runtime : **0 erreur, 0 avertissement, 0 information**.

G4.3.3-B est clôturé. La projection `to_mapping()` est désormais décrite par les `TypedDict` dédiés, sans changement déclaré de sa forme observable. Les références documentaires obsolètes et l'assertion de règle non alignée sur le rapport ont été corrigées. Les résultats sont ceux fournis par le mainteneur.

`code_rule_review: done`
`code_rule_update_required: false`
`code_rule_reason: précision d'un contrat de projection existant et réalignement des tests de règle sur les documents présents ; aucune nouvelle règle de programmation requise.`

### G4.3.3-C — première frontière de production à traiter

La baseline `autodoc-pyright-diagnostics.json` reste la référence de départ (Pyright 1.1.414, 1 432 erreurs et 1 avertissement sur 1 791 fichiers). Après les lots A et B, le périmètre C doit être traité par frontières de production identifiables, sans correction mécanique de tous les `object`.

Une première unité d'analyse est identifiée dans `src/context/specialist_capability_growth_observation_projection_0285.py`, fonction `build_specialist_capability_growth_observation_event()`, autour de la ligne 504. La variable `kwargs` est déclarée `dict[str, object]`, puis déballée dans `Event(**kwargs)` ; cette seule construction concentre 10 diagnostics `reportArgumentType` dans la baseline. Les champs et leurs types sont déjà connus à cet endroit : `EventType`, source/destination textuelles, projection comme payload, corrélation textuelle, métadonnées et identifiant optionnel.

L'objectif de cette première unité est de restaurer le contrat exact de construction de `Event` sans élargir vers `Any`, sans cast, sans modifier `Event`, sans créer de nouvel adaptateur/protocole, et sans changer les valeurs ni les champs publiés. L'option à évaluer en premier est la construction directe avec arguments nommés, en distinguant le cas où `event_id` est absent de celui où il est fourni, afin de préserver le comportement par défaut de l'identifiant.

Test runtime directement concerné identifié : `tests/context/test_specialist_capability_growth_observation_projection_0285.py`, notamment `test_event_uses_reserved_result_type_and_observability_destination` et les tests de publication via le faux EventBus. Les invariants à conserver sont le type d'événement réservé, la destination `observability`, l'identifiant fourni lorsqu'il existe, la corrélation, les métadonnées et la publication unique sur le port EventBus existant. La revue des éventuels tests de règle et des autres consommateurs reste à faire avant modification.

Cette unité C-1 est une correction locale d'une frontière de construction, pas un nettoyage global du module ni une modification de la sémantique du bus. Aucun changement de code n'est déclaré avant la revue complète de ses tests et règles.

`code_rule_review: pending`
`code_rule_update_required: pending`
`code_rule_reason: à confirmer après revue des tests de règle et des consommateurs directs de la fonction.`


**Avancement de G4.3.3-C-1 — frontière de construction Event :**

La première correction ciblée est publiée dans `src/context/specialist_capability_growth_observation_projection_0285.py`. La construction `Event(**kwargs)` via `dict[str, object]` a été remplacée par deux appels `Event` explicites avec arguments nommés : l'un conserve l'identifiant généré par `Event` lorsque `event_id` est absent ; l'autre transmet `id=event_id` après validation stricte de la valeur fournie. Aucun changement n'est apporté à `Event`, au contrat EventBus, aux métadonnées, au payload ou aux règles d'orchestration.

Le test `tests/context/test_specialist_capability_growth_observation_projection_0285.py` couvre désormais aussi l'identifiant généré par défaut et le rejet d'un identifiant explicite vide, en plus du cas d'identifiant fourni déjà couvert.

Commits publiés :
- `36cbb36bffa159f2d3a485e8fe8a07e7f12ca93f` — construction `Event` explicitement typée ;
- `51e3d2cc9f9f4120761dc40f89982dc0cdc9846a` — tests de l'identifiant par défaut et de l'identifiant vide.

Revue des règles pour C-1 :
`code_rule_review: done`
`code_rule_update_required: false`
`code_rule_reason: le dictionnaire hétérogène et son déballage ont été supprimés au profit d'appels constructeur explicites ; le contrat Event immuable, la validation des entrées, la génération par défaut de l'identifiant et la séparation des responsabilités sont conservés. Aucun assouplissement de type, cast, Any, protocole ou mécanisme supplémentaire n'est introduit.`

Statut C-1 : correction publiée ; validation locale Ruff, pytest et Pyright requise avant clôture. La baseline de 10 diagnostics est un objectif attendu de cette unité, mais leur disparition n'est pas déclarée avant mesure Pyright réelle.


**Retour de validation locale — G4.3.3-C-1 :**

Après récupération de la première correction :
- pytest ciblé : **12 passed en 0,15 s** ;
- Ruff : deux diagnostics I001 de tri des imports, un dans le module et un dans le test ;
- Pyright sur le module et le test : aucun diagnostic dans le module de production, mais deux erreurs dans le test : mutation directe d'un attribut gelé dans le test d'immuabilité, et fixture revision() trop étroitement typée pour le cas volontairement invalide proposal_ref=None.

Corrections publiées :
- 1a8213fd0274b7a87961e2651cde29f84f905ac4 — tri des imports du module ;
- 18998d03d1ba6eab0ea2e53535658ba8f78d910c — tri des imports du test, typage explicite de revision(proposal_ref: str | None), et recours à setattr() dans le test pour exercer à l'exécution le garde-fou de dataclass gelée sans demander à Pyright d'accepter une affectation statiquement interdite.

Cette correction ne retire pas le test d'immuabilité : elle conserve l'attente de FrozenInstanceError à l'exécution. La fixture exprime maintenant le cas None déjà testé comme une entrée volontairement possible.

La validation Ruff/Pyright après ces deux commits reste à recevoir. C-1 n'est donc pas clôturé à ce stade.

code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction des imports et amélioration du typage des tests ; aucune règle de programmation nouvelle ni exception locale n'est ajoutée.



**Retour de validation locale complémentaire — G4.3.3-C-1 :**

Après récupération des corrections précédentes, le mainteneur a confirmé :
- pytest ciblé : **12 passed en 0,15 s** ;
- Pyright sur le module et le test : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : deux diagnostics restants, un I001 dans le module de production et un B010 dans le test d'immuabilité.

Les corrections publiées ensuite sont :
- `38494455881febbb83b0d261aea1580bd69789df` — ordre Ruff du bloc d'import du module ;
- `02024576a9cd1377b466d9c522a57bc6903fdd8e` — ordre Ruff des imports du test et conservation du test de dataclass gelée avec un nom d'attribut indirect, afin de garder l'exception runtime `FrozenInstanceError` sans déclencher B010.

Le contrôle Pyright et les 12 tests verts précèdent ces deux derniers commits. La validation Ruff, pytest et Pyright doit donc être rejouée sur leur état combiné avant clôture de C-1. Les modifications locales hors périmètre signalées par le mainteneur restent intactes.

`code_rule_review: done`
`code_rule_update_required: false`
`code_rule_reason: correction du tri des imports et préservation d'un test d'immuabilité sous contraintes Ruff/Pyright ; aucune règle de programmation nouvelle ni exception locale n'est introduite.



**Rectification du tri Ruff — G4.3.3-C-1 :**

La validation locale après les commits `38494455` et `02024576` confirme
toujours **12 tests réussis** et **0 diagnostic Pyright**, mais Ruff signale
encore I001 dans les deux fichiers. La correction précédente avait séparé
les imports `context` et `contracts` par une ligne vide, alors que Ruff
attend un seul bloc d'import interne contigu, trié alphabétiquement par module.
Cette séparation superflue a été retirée dans :
- `ed613fce163285447cddcb5bcb45071548b8bf90` — module de production ;
- `9ca960bfea6ec73e66e06a15388cc56f0a543254` — test ciblé.

La validation locale complète sur ces deux commits reste à recevoir.
C-1 n'est pas clôturé tant que Ruff, pytest et Pyright ne sont pas tous
confirmés verts sur le même état.

`code_rule_review: done`
`code_rule_update_required: false`
`code_rule_reason: retrait d'une séparation de ligne vide incorrecte entre imports internes ; aucun changement de comportement ni de règle de programmation.


### Clôture vérifiée de G4.3.3-C-1 — 2026-12-08

Le mainteneur a récupéré les commits de correction jusqu'à
`60446a84` et confirmé les trois validations sur le même état :

- Ruff sur le module et son test : **All checks passed** ;
- pytest ciblé : **12 passed en 0,14 s** ;
- Pyright sur le module et le test : **0 erreur, 0 avertissement,
  0 information**.

La construction de l'événement ne dépaquette donc plus un dictionnaire
hétérogène typé `object`. Le test conserve la vérification de l'identifiant
généré par défaut, de l'identifiant explicite et du rejet d'une valeur vide.
Les contraintes Ruff sur le bloc d'import sont également satisfaites.
G4.3.3-C-1 est clôturée. Ces résultats sont ceux communiqués par le
mainteneur et ne sont pas présentés comme une exécution locale de l'assistant.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction locale d'une frontière de construction Event et
                  adaptation des tests/imports aux contrats Ruff/Pyright ;
                  aucune règle nouvelle, exception ou modification
                  architecturale n'est requise.
```

### Suite de G4.3.3-C

C-1 est terminée. La prochaine unité C-2 doit être choisie à partir des
diagnostics Pyright encore présents dans les modules de production, et non
par simple proximité de fichier ni par remplacement mécanique de `object`.
La baseline initiale attribuait 261 diagnostics `reportArgumentType` à
`src`, mais cette répartition ne suffit pas à identifier le prochain
contrat fautif. Avant toute correction, relever l'état courant des diagnostics
sur `src`, les regrouper par fichier, règle et ligne, puis sélectionner
une frontière de production compacte dont les types et consommateurs peuvent
être examinés ensemble. Le périmètre C-2, ses invariants et ses tests ciblés
seront consignés avant modification.

Aucun changement de code n'est autorisé sur C-2 tant que ce diagnostic ciblé
et la revue des règles applicables n'ont pas établi le défaut précis.

```text
code_rule_review: pending
code_rule_update_required: pending
code_rule_reason: à établir après sélection documentée de la prochaine
                  frontière de production dans les diagnostics Pyright
                  courants.
```


### Cartographie Pyright courante de `src` après C-1 — 2026-12-08

Le mainteneur a exécuté Pyright sur l'arborescence `src` après récupération
de la clôture C-1. Le relevé courant est de **249 diagnostics**, répartis ainsi :

| Règle | Diagnostics |
|---|---:|
| `reportArgumentType` | 167 |
| `reportReturnType` | 30 |
| `reportAttributeAccessIssue` | 28 |
| `reportOptionalMemberAccess` | 17 |
| `reportGeneralTypeIssues` | 3 |
| `reportOperatorIssue` | 2 |
| `reportAssignmentType` | 1 |
| `reportInvalidTypeVarUse` | 1 |

Le fichier ayant le plus de diagnostics est
`src/context/github_project_push_frame.py` (**13**), devant
`src/context/github_research_love_publication_evidence_sql_0287.py`
(**12**) et plusieurs fichiers à 11 diagnostics. Cette concentration en fait
un candidat d'investigation, pas encore un défaut confirmé ni un choix
automatique de correction.

La lecture du module révèle une frontière de construction depuis
`Mapping[str, Any]`, plusieurs projections JSON en `dict[str, Any]` et des
validations de données d'opinion Copilot. Il faut vérifier si ces annotations
sont effectivement à l'origine des 13 diagnostics, puis examiner les
consommateurs et les tests avant de décider d'un contrat plus précis. Il ne
faut ni remplacer `Any` à l'aveugle, ni changer la forme JSON, ni transformer
ce contrat de données en composant actif.

**Étape de diagnostic demandée avant décision C-2 :** extraire les 13
diagnostics détaillés de ce fichier (règle, ligne, colonne et message), puis
identifier les tests et consommateurs directs de ses types et fonctions.
Aucune modification de code n'est encore autorisée.

```text
code_rule_review: pending
code_rule_update_required: pending
code_rule_reason: le candidat C-2 est sélectionné pour investigation selon
                  la cartographie courante ; la cause et le contrat exact
                  restent à confirmer par les diagnostics détaillés et
                  l'inventaire des consommateurs.
```


### Diagnostic détaillé du candidat C-2 — `github_project_push_frame.py`

Le mainteneur a fourni les 13 diagnostics Pyright détaillés du fichier
`src/context/github_project_push_frame.py`. Ils sont tous de règle
`reportOptionalMemberAccess`, et concernent exclusivement les appels
`.get()` dans `build_project_push_frame_from_ticket_payload()` :

- `ticket` : accès à `number`, `kind`, `title` et `url` ;
- `project` : accès à `url` ;
- `workflow` : accès à `column_name` et `column` ;
- `options` : accès aux cinq booléens et à `requested_depth`.

La cause est identifiée dans le motif d'affectation actuel :
`payload.get("ticket") if isinstance(payload.get("ticket"), Mapping) else {}`
(et les trois variantes analogues). L'expression appelle deux fois
`payload.get()`. Le contrôle `isinstance` porte sur le premier résultat,
mais la valeur réévaluée dans la branche vraie n'est pas celle que Pyright
peut conserver comme valeur non optionnelle. Les appels `.get()` suivants
sont donc signalés comme potentiellement effectués sur `None`.

La correction candidate est de lire chaque valeur une seule fois dans une
variable locale, puis de tester cette même variable avec `isinstance` avant
de l'affecter à la variable mapping utilisée ensuite. Cette approche conserve
le comportement de repli sur `{}`, les clés, valeurs par défaut et conversions
actuelles ; elle n'exige ni cast, ni `Any` supplémentaire, ni modification
du contrat JSON.

**Statut C-2 : cause technique des 13 diagnostics comprise ; périmètre de
correction non encore autorisé.** Il reste à identifier les tests et
consommateurs directs du constructeur et des contrats de ce module, puis à
confirmer leurs attentes de compatibilité. Aucun fichier de code ou test n'a
été modifié dans cette étape.

```text
code_rule_review: pending
code_rule_update_required: pending
code_rule_reason: correction locale de narrowing à envisager après inventaire
                  des tests et consommateurs ; compatibilité des entrées
                  Mapping et du repli sur mapping vide à confirmer.
```


### G4.3.3-C-2 — correction du narrowing des mappings

Le périmètre a été confirmé par l'inventaire local fourni par le mainteneur :

- le constructeur est utilisé directement dans
  `tests/context/test_github_project_push_frame_config_0165.py` ;
- `src/context/github_action_ticket_artifact.py` réutilise les dataclasses
  et la validation de ce module, mais n'appelle pas le constructeur depuis
  un autre point de production ;
- les tests 0165 couvrent déjà la construction depuis un payload valide,
  les options par défaut et la validation d'une opinion Copilot ;
- les tests 0166 couvrent la réutilisation des contrats par l'artifact GitHub
  Action et son bundle.

Correction publiée :

- chaque sous-payload (`ticket`, `project`, `workflow`,
  `context_options`) est lu une seule fois dans une variable `raw_*` ;
- `isinstance(raw_*, Mapping)` vérifie exactement la valeur ensuite affectée ;
- le repli sur `{}`, les conversions, les clés, les valeurs par défaut et
  la forme JSON restent inchangés ;
- un test couvre les quatre sous-payloads invalides/non-mappings et vérifie
  les valeurs de repli, notamment le fallback `project_url`.

Fichiers modifiés :
- `src/context/github_project_push_frame.py`
- `tests/context/test_github_project_push_frame_config_0165.py`

Commits :
- code : `669345fd2cb3d4704766faeb0bd649db33a077c3`
- test : `a63cea82937b45983684dccdef16b9ab4a036cbe`

Le contrôle local reste à effectuer par le mainteneur : Ruff, les tests 0165
et 0166, puis Pyright ciblé sur le module et les tests concernés.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction locale de narrowing par variable intermédiaire
                  et test de non-régression des fallbacks ; aucun nouvel
                  invariant, aucune exception et aucune règle de codage
                  supplémentaire ne sont nécessaires.
```


Complément de validation C-2 : le mainteneur a confirmé les résultats initiaux
suivants après intégration du correctif fonctionnel :

- tests 0165 + 0166 : 11 réussis ;
- Pyright ciblé : 0 erreur, 0 avertissement, 0 information ;
- Ruff : 3 diagnostics dans le module de production (I001, UP035, UP012).

Les trois points Ruff ont été corrigés dans le même module :
- ordre des imports ;
- import de `Mapping` depuis `collections.abc` ;
- retrait de l'encodage UTF-8 explicite redondant sur `str.encode()`.

Commit de mise au propre : `15741887698e9bfda6ee84ee35c5b2a437e250bb`.
**C-2 reste en attente d'une nouvelle validation Ruff après ce commit.**


Dernier retour Ruff C-2 : le contrôle après le premier ajustement a encore
signalé `I001` sur le bloc d'import. Le tri précédent n'était donc pas
conforme à la configuration Ruff effective. Le bloc a été réordonné une
seconde fois, en suivant le tri lexical des modules :

`collections.abc`, `dataclasses`, `hashlib`, `typing`.

Commit : `037b5d6d029f49ef8a2cb15429fceb9c98e92ebf`.
La clôture C-2 attend toujours le résultat Ruff exécuté sur ce commit.


Second retour Ruff C-2 : le tri attendu par la configuration est celui
qu'indique explicitement le correctif `--fix` : les imports absolus simples
précèdent les imports `from`. Le bloc est désormais :

```python
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
```

Commit : `2aabb1daa089766d2d9e9228f3c740ae10be5292`.
La clôture C-2 reste conditionnée au nouveau contrôle Ruff local.


Troisième retour Ruff C-2 : `ruff check --diff` a établi que le problème
n'était plus l'ordre des imports, mais une ligne vide excédentaire entre le
bloc d'import et `_FRAME_SCHEMA`. La correction supprime uniquement cette
ligne ; le bloc d'import lui-même est conservé tel que Ruff le demande.

Commit : `6aa68cb78a132a8b9d7f62cf62b7e42308faaa3a`.
La clôture C-2 attend le contrôle Ruff final sur la révision mise à jour.


**Clôture G4.3.3-C-2 — validée par le mainteneur**

Après intégration du commit `191fab7100fa384057b3002534cd5f4f301d1234`,
le mainteneur a relancé Ruff sur le module et son test dédié :

- `ruff check src/context/github_project_push_frame.py tests/context/test_github_project_push_frame_config_0165.py`
- résultat : `All checks passed!`

Les validations précédentes restent acquises :
- tests 0165 + 0166 : 11 réussis ;
- Pyright ciblé sur le module et les deux tests : 0 erreur, 0 avertissement,
  0 information.

C-2 est donc clôturée. Les corrections Ruff successives n'ont touché qu'au
formatage des imports et à l'espacement ; aucune modification fonctionnelle
supplémentaire n'a été nécessaire.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction de narrowing locale et ajout d'un test de
                  non-régression ; validation Ruff, Pytest et Pyright
                  confirmée ; aucune nouvelle règle ni exception requise.
```

### G4.3.3-C-3 — investigation de la validation de `issue_number`

Le relevé Pyright courant fourni par le mainteneur après C-2 compte
**235 erreurs et 1 avertissement**, dans **79 fichiers de `src/`**. Ce
relevé remplace, pour la sélection des unités C en cours, les anciennes
cartographies de 249 diagnostics ; il ne faut pas réutiliser ces anciennes
valeurs comme état courant.

Le candidat retenu est
`src/context/correlated_research_work_package_0287.py`, qui présente un
diagnostic `reportArgumentType` lors de la construction de
`CorrelatedResearchWorkPackage`. Le champ `issue_number` est lu depuis le
mapping de la requête puis validé comme entier strictement positif, avec
rejet explicite de `bool`. Malgré cette validation, Pyright conserve un type
résiduel trop large au point de construction.

L'inventaire local fourni par le mainteneur établit les consommateurs et
contrats suivants :

- appels directs de `build_correlated_research_work_package()` depuis
  `src/context/love_full_deterministic_local_smoke_0287.py` et
  `src/context/github_ready_run_research_admissibility_0287.py` ;
- réutilisation de `WORK_PACKAGE_SCHEMA` par
  `github_research_work_package_admissibility_0287.py` et
  `github_research_love_first_visit_dispatch_0287.py` ;
- contrat structurel `CorrelatedResearchWorkPackageLike` consommé par
  `specialist_deep_analysis_contract_0287.py` ;
- tests runtime du constructeur dans
  `tests/context/test_correlated_research_work_package_0287.py` ;
- test runtime du contrat concret dans
  `tests/context/test_specialist_deep_analysis_contract_0287.py` ;
- tests de règles dédiés au work package, à l'admissibilité, au dispatch
  spécialisé et à l'assemblage du ready-run.

La revue du code identifie aussi un détail de frontière à conserver dans le
périmètre : le helper des pièces jointes reçoit actuellement
`issue_number if isinstance(issue_number, int) else 0`. En Python,
`bool` est une sous-classe de `int` ; ce fallback peut donc transmettre
`True` ou `False` au helper alors même que la validation métier rejette
explicitement les booléens. Cela ne permet pas de produire un work package
valide, car une erreur est déjà enregistrée, mais la valeur intermédiaire
n'est pas conforme au contrat entier strict.

**Correction envisagée, non encore appliquée :** matérialiser une variable
locale explicitement typée `int`, alimentée uniquement par une valeur qui
est un `int` et qui n'est pas un `bool` (avec une valeur neutre pour les
entrées invalides). Réutiliser cette valeur pour le contrôle des pièces
jointes, le digest et le constructeur final. La validation existante
(`int` strict, non booléen, supérieur à zéro) reste l'autorité ; les valeurs
valides, la forme JSON, le calcul déterministe du digest, les schémas, les
références d'attachement et les consommateurs ne doivent pas changer.

Tests de non-régression prévus dans le test runtime dédié : préserver le cas
valide `issue_number=17` et vérifier le rejet des valeurs invalides
représentatives, notamment `True`, une chaîne, `None`, zéro et un entier
négatif. Les tests de règles existants doivent rester inchangés sauf preuve
qu'une assertion est réellement obsolète. Les deux appels de production
seront vérifiés par Pyright ciblé en plus du constructeur et de ses tests.

Aucun code ni test n'est modifié à ce stade. Le périmètre reste strictement
limité à la matérialisation du numéro d'issue validé ; aucune modification de
contrat métier, d'orchestration Scheduler, de transport EventBus, de
persistance ou de flux GitHub n'est autorisée.

```text
code_rule_review: pending
code_rule_update_required: pending
code_rule_reason: la validation métier existante doit être rendue explicite
                  dans le type transmis au work package et au helper
                  d'attachements ; la correction et les tests restent à
                  confirmer avant toute modification.
```

**Correction C-3 publiée — validation matérialisée :**

Le diagnostic a été traité sans modifier les contrats publics ni les deux
consommateurs de production. Après la validation existante, le constructeur
matérialise désormais `validated_issue_number: int` uniquement lorsque la
valeur est un entier strictement positif et non booléen ; toute valeur invalide
produit une valeur neutre interne, tandis que la liste `issues` conserve le
rejet métier et empêche la construction du work package.

Cette valeur explicitement typée est utilisée de façon cohérente pour :
- la corrélation avec le manifeste des pièces jointes ;
- le contenu stable participant au digest déterministe ;
- le champ `issue_number` du work package final.

Cela supprime également le passage accidentel d'un booléen au helper des
pièces jointes, car `bool` est une sous-classe de `int` en Python.

Un test runtime couvre les rejets de `True`, d'une chaîne, de `None`, de
zéro et d'un entier négatif. Le cas valide existant à 17 continue de protéger
la construction déterministe et la projection du numéro d'issue. Les tests de
règles et les consommateurs directs n'ont pas nécessité de modification.

Commits publiés :
- source : `fe79e7fa8077ec7a37a5cff649bd56f2c53880a2` ;
- test : `f1b2fd89f26452d9fc73099849e0d58b99b4988f`.

Revue des règles :
- section 3.3 : le type local explicite respecte le typage statique exhaustif
  et évite `Any`, `object` de convenance et cast ;
- section 3.4 : test runtime ciblé ajouté ; tests de règles existants examinés
  et conservés ;
- aucune règle nouvelle, exception locale ou modification architecturale.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: la valeur validée est matérialisée dans un entier strict,
                  réutilisé à chaque frontière aval ; les entrées booléennes
                  restent rejetées et ne sont plus transmises comme entiers
                  au helper des pièces jointes ; aucune règle supplémentaire
                  ni exception n'est nécessaire.
```

**Statut C-3 :** correction et test publiés ; validation locale Ruff, Pytest
et Pyright ciblé encore attendue. Ne pas clôturer C-3 avant confirmation du
mainteneur sur un même état de code.

**Retour de validation locale C-3 et corrections de conformité :**

Le premier retour du mainteneur après le commit `a7127379` a confirmé :
- Ruff : 6 diagnostics dans les quatre fichiers explicitement contrôlés
  (ordre des imports, import inutilisé et `TRY004`) ;
- Pytest : 39 réussites et 5 échecs de tests de règles, tous liés à des
  références documentaires absentes du dépôt (`doc/README_CURRENT.md`,
  manifestes et documents d'architecture déplacés/retirés) ;
- Pyright : 16 diagnostics dans les tests et contrats adjacents, sans
  diagnostic rapporté dans le constructeur de production corrigé.

Corrections publiées ensuite :
- importations Ruff réordonnées dans le constructeur et ses deux consommateurs ;
  import inutilisé retiré ;
- l'entrée de type incorrecte dans `_unique_texts` lève désormais
  `TypeError`, conformément à la règle Ruff `TRY004` ;
- les mappings d'entrée de `CorrelatedResearchWorkPackageCommand` sont
  annotés `Mapping[str, object]`, car ce sont des données externes non encore
  validées ;
- les collections de références sont annotées `Sequence[str]` puis
  normalisées en tuples dans `__post_init__`, ce qui reflète l'entrée
  effectivement acceptée et permet au test de rejet d'une chaîne de rester
  statiquement typé ;
- le helper de test utilise un `TypedDict` et `Unpack` au lieu d'un
  dictionnaire `dict[str, object]` déballé dans le constructeur ;
- les tests accèdent aux mappings imbriqués après narrowing explicite ;
- le protocole `CorrelatedResearchWorkPackageLike` expose ses attributs en
  propriétés en lecture seule, compatibles avec le work package gelé ;
- les tests de règles 0287 ont été réalignés sur les rapports de phase encore
  présents dans le dépôt. Ils ne supposent plus la présence de
  `README_CURRENT.md`, des anciens manifestes ou de documents d'architecture
  archivés/retirés. Les assertions d'autorité, de frontière et de phase
  suivante sont conservées à partir des rapports maintenus.

Ces changements n'élargissent pas la correction métier C-3. Ils réparent les
contrats de typage des tests, l'interface en lecture seule et les contrôles
documentaires rendus obsolètes par le nettoyage de `doc/`.

Commits de suivi :
- `3c848a87`, `fff2702c`, `e69043ab` : conformité Ruff ;
- `384945c8`, `1a8d7812`, `75f2d3c4`, `b5bcbeef` : typage et narrowing ;
- `af8111e8`, `9d9bce19` : tests de règles alignés sur les rapports conservés ;
- `b81c95fe`, `fde9837f`, `6d3b06e9` : contrat Sequence, test et assertion de rapport.

**Validation locale de suivi encore attendue :** Ruff sur les quatre fichiers
ciblés, les sept tests Pytest indiqués précédemment et Pyright sur les huit
fichiers du périmètre. Aucun de ces résultats ne peut être considéré comme
vert avant le nouveau retour du mainteneur.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le premier contrôle a mis en évidence des écarts Ruff,
                  des annotations trop larges dans les fixtures et un
                  protocole mutable incompatible avec le contrat gelé ; les
                  correctifs sont limités aux annotations, propriétés
                  read-only, narrowing et tests de règles pointant désormais
                  vers les rapports de phase conservés. Aucune règle nouvelle
                  ni exception locale n'est requise.
```

**Statut C-3 :** corrections de suivi publiées ; validation locale finale
toujours requise. Ne pas clôturer avant le nouveau retour Ruff/Pytest/Pyright.


**Retour de validation locale complémentaire C-3 — 2026-12-09**

Le mainteneur a interrompu le `git pull --ff-only` avant son terme ; les
résultats transmis proviennent donc de l'arbre local antérieur aux derniers
commits publiés. Ils montrent :

- Ruff : deux diagnostics `I001`, dans le module smoke et le test runtime
  du work package ;
- Pytest : 42 réussites et un échec, limité à une assertion du test de règle
  qui attendait des formulations absentes du rapport r7-r14 conservé ;
- Pyright : deux erreurs `reportArgumentType` à la construction du work
  package, car les références de commande sont des `Sequence[str]` alors
  que le work package immuable exige des `tuple[str, ...]`.

Correctifs publiés après ce retour :

- conversion explicite en tuples au seul point de construction du work
  package, sans modifier l'API de commande qui accepte des séquences ;
- assertions du test de règle réalignées sur les formulations exactes du
  rapport conservé, y compris les frontières Scheduler, SQL, Qdrant et
  mutation GitHub ;
- import du contrat Scheduler replacé dans le groupe first-party trié du
  module smoke.

Commits :
- tuple de références : `ad38dcbc9c6c35c344d64b9aea7a9cc81ebd9d34` ;
- assertions du rapport : `d222789f932409525acb73e2a22e0b79a26e28ef` ;
- tri des imports du smoke : `a7cb1f3859edf89d0702283595e5111fb8cc03c5`.

Le diagnostic Ruff du test runtime reste à confirmer par `ruff check --diff`
ou `ruff check --fix --diff` sur l'arbre actualisé : aucun ordre d'import
supplémentaire n'est présumé sans le diff effectif de Ruff. La validation
Pytest et Pyright de ces nouveaux commits reste également à effectuer.

**Statut C-3 : ouvert.** Ne pas clôturer avant validation locale sur une même
révision intégrant tous les commits ci-dessus.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le point Pyright était une frontière entre séquence
                  d'entrée et tuple immuable de sortie ; la conversion est
                  explicite au constructeur. Le test de règle a été réaligné
                  sur le rapport réellement conservé. Le reliquat Ruff
                  nécessite encore le diff de l'outil ; aucune règle nouvelle
                  ni exception locale n'est introduite.
```


**Dernier ajustement Ruff C-3 — 2026-12-09**

Le diff Ruff fourni par le mainteneur a établi que le dernier diagnostic
`I001` du test runtime ne concernait pas l'ordre des imports : une ligne
vide supplémentaire séparait le bloc d'import de `REQUEST_SHA`. Elle a été
supprimée sans autre changement.

Commit : `f29983e6d79a4ccc17a5e710db6456ca1ee626ce`.

La validation finale Ruff, Pytest et Pyright doit maintenant être relancée
après récupération de ce commit. **C-3 reste ouverte** jusqu'à confirmation
des trois résultats sur ce même état.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction purement locale d'espacement d'import, prescrite
                  par le diff Ruff exact ; aucun changement fonctionnel,
                  aucune nouvelle règle et aucune exception.
```

**Retour de validation locale final C-3 — 2026-12-09**

Sur la révision intégrant le dernier ajustement d'espacement, le mainteneur a
confirmé :
- Pytest ciblé : **43 réussites** ;
- Pyright ciblé sur les huit fichiers : **0 erreur, 0 avertissement,
  0 information** ;
- Ruff : deux diagnostics `I001`/`F811` dans
  `love_full_deterministic_local_smoke_0287.py`.

L'inspection du bloc d'import a établi que `SchedulerContract` était présent
deux fois : une première fois avant les imports standards, puis une seconde
fois dans le groupe first-party. Le correctif supprime uniquement la première
occurrence ; l'import conservé reste dans le groupe first-party, après les
imports standards. Aucun comportement ni contrat d'exécution n'est modifié.

Commit source : 9b3f0b5c93bbf1745644f170c1c5a6832f3097ee.

**Statut C-3 :** Pytest et Pyright sont validés ; Ruff reste à confirmer après
récupération du correctif d'import. Ne pas clôturer C-3 avant un résultat Ruff
vert sur la même révision.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: suppression d'un import strictement dupliqué, localisée
                  selon les diagnostics Ruff ; aucun changement fonctionnel,
                  aucune nouvelle règle ni exception locale.
```

**Second ajustement Ruff C-3 — 2026-12-09**

Le contrôle Ruff après suppression du doublon a précisé le tri attendu :
`contracts.scheduler.SchedulerContract` doit être placé après l'ensemble
des imports `context.*`, et non avant ce groupe. Le premier ajustement avait
supprimé la duplication mais conservé un placement non conforme.

Le correctif déplace l'import unique `SchedulerContract` à la fin du bloc
first-party, exactement selon le diff Ruff. Aucun autre import, symbole ou
comportement n'est modifié.

Commit : `519b54d7e150376c57b83e9f8a38b4eb2690c767`.

Le mainteneur a confirmé à nouveau 43 tests réussis et Pyright sans
diagnostic sur les huit fichiers. Ruff doit être relancé après récupération
de ce dernier ajustement avant clôture de C-3.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: déplacement de l'import unique à l'emplacement exact
                  prescrit par Ruff ; correction de conformité sans effet
                  fonctionnel, règle nouvelle ou exception locale.
```


**Retour de validation locale complémentaire C-3 — 2026-12-09**

Après récupération du commit `519b54d7`, le mainteneur confirme :
- Pytest ciblé : **43 réussites** ;
- Pyright ciblé sur les huit fichiers : **0 erreur, 0 avertissement,
  0 information** ;
- Ruff : un unique diagnostic `I001` dans le module smoke.

Le diff Ruff montre que l'import `SchedulerContract` est désormais dans le
bon ordre, mais qu'une ligne vide le sépare encore du dernier import
`context.*`. Le correctif supprime uniquement cette ligne vide afin que
l'ensemble des imports first-party forme un bloc continu. Aucun code métier
n'est modifié.

**Statut C-3 :** Pytest et Pyright restent validés ; la clôture attend le
résultat Ruff après ce dernier ajustement.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: suppression d'une ligne vide excédentaire exactement
                  identifiée par Ruff ; aucun changement fonctionnel,
                  aucune règle nouvelle ni exception locale.
```


**Troisième ajustement Ruff C-3 — 2026-12-09**

Après récupération du commit `0ba90aaf`, le mainteneur a signalé un
diagnostic `I001` résiduel. Le bloc d'import était désormais trié, mais
deux lignes vides séparaient le dernier import et la constante de module.
Le correctif conserve une seule ligne vide, conformément au format attendu
par Ruff.

Commit source : `358a7eed21002ed121285751a3fa4c0bc3f213c2`.

Pytest (43 réussites) et Pyright (zéro diagnostic) ont déjà été confirmés
sur le code fonctionnel précédent ; ce dernier changement ne porte que sur
l'espacement. La clôture C-3 attend le contrôle Ruff après récupération.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction d'espacement exactement déduite du diagnostic
                  I001 ; aucun changement fonctionnel, aucune règle nouvelle
                  ni exception locale.
```


### Clôture vérifiée de G4.3.3-C-3 — 2026-12-09

Le mainteneur a récupéré le commit `e7eecfd3` et confirme le résultat
`ruff check` sur les quatre fichiers ciblés : **All checks passed**.

Les preuves déjà communiquées pour cette même unité sont :
- Pytest ciblé : **43 réussites** ;
- Pyright ciblé sur les huit fichiers : **0 erreur, 0 avertissement,
  0 information** ;
- Ruff ciblé sur les quatre fichiers : **All checks passed**.

La correction de validation de `issue_number`, son test de non-coercition
(`bool`, chaîne, absence, zéro et entier négatif), les contrats structurels
read-only et les adaptations des consommateurs sont donc validés. Les
ajustements successifs Ruff n'ont modifié que les imports et leur espacement.
**G4.3.3-C-3 est clôturée.**

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: règles de validation stricte des entrées, de typage précis,
                  d'immuabilité du contrat et de conformité Ruff examinées ;
                  tests ciblés et analyse statique confirmés par le mainteneur.
```

### Ouverture de G4.3.3-D — Cell Lens / VisPy

La prochaine unité commence par une vérification d'API, sans modification
préventive du visualiseur. La cartographie antérieure recense 83 diagnostics
Pyright dans `tools/visualize_cell_population_vispy.py` : 45 concernent le
mot-clé `parent` des constructeurs VisPy, les autres touchent notamment les
types de géométrie, les attributs et les chemins optionnels.

**D-1 — établir la vérité de l'environnement VisPy** :
- relever la version VisPy réellement installée dans l'environnement de
  référence ;
- inspecter les signatures runtime des classes de scène concernées par
  `parent=` et les confronter aux stubs effectivement chargés par Pyright ;
- distinguer les incompatibilités réelles des écarts de stubs/API dynamique ;
- ne supprimer ni remplacer `parent` avant d'avoir établi son effet sur la
  hiérarchie des nœuds et le rendu ;
- consigner les preuves et choisir ensuite un sous-lot de correction borné.

Fichiers de départ : `tools/visualize_cell_population_vispy.py`,
`tests/visualization/test_cell_lens_vispy_geometry.py` et les références
VisPy/NumPy de la cartographie G4.3.2. Aucun changement de code n'est engagé
dans D-1 avant cette vérification.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: D-1 est une investigation de signatures et de stubs ;
                  aucune règle ni exception de code n'est modifiée.
```


**Résultat D-1, première observation runtime — 2026-12-09 :**

Le mainteneur a exécuté l'introspection dans l'environnement de référence :
- VisPy **0.16.2** ;
- module chargé depuis
  `/home/eric/python/lib/python3.14/site-packages/vispy/__init__.py` ;
- parmi les classes directement exposées par `scene.visuals`, seules
  `Node(parent=None, name=None, transforms=None)` et
  `VisualNode(parent=None, name=None)` déclarent explicitement le paramètre
  `parent` dans leur signature inspectée.

Cette observation ne démontre pas une incompatibilité runtime des 45 appels :
les classes concrètes peuvent hériter du mécanisme de parenté et ne pas
répéter le paramètre dans leur signature. Il faut relever les signatures et
MRO des classes concrètement instanciées (`Text`, `Markers`, `Line`,
`Rectangle`, `Mesh`) et examiner leur constructeur avant tout changement.

**D-1 reste en investigation ; aucun appel `parent=` n'est supprimé.**


**D-1, vérification de l'implémentation VisPy — 2026-12-09 :**

L'introspection complémentaire fournie par le mainteneur établit, pour
`Text`, `Markers`, `Line`, `Rectangle` et `Mesh` :
- chaque classe a le MRO `Classe -> VisualNode -> Node -> Visual -> ...`
  (avec la classe visuelle concrète propre à chaque type) ;
- le constructeur de la classe générée et son `__init__` exposent
  `(*args, **kwargs)` ;
- `VisualNode.__init__` accepte explicitement `parent=None` ;
- `Node.__init__` accepte explicitement `parent=None` ;
- les constructeurs visuels concrets ne prennent pas `parent` : le wrapper
  généré l'extrait des kwargs puis transmet le parent à
  `VisualNode.__init__`.

La lecture du code source de VisPy `vispy/scene/visuals.py` confirme
`create_visual_node` : il retire `parent` et `name` des kwargs, appelle le
constructeur du visuel, puis appelle `VisualNode.__init__(parent=parent,
name=name)`. Les 83 occurrences relevées dans le visualiseur sont donc
conformes au contrat runtime ; les 45 diagnostics statiques associés ne
justifient aucune suppression de `parent`.

**Prochaine preuve requise :** obtenir les diagnostics Pyright exacts du
fichier seul (règle, ligne, message et types), puis identifier les stubs
effectivement utilisés. La correction devra être localisée à la frontière
de typage VisPy, sans modifier la sémantique du graphe de scène.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: API runtime et implémentation du wrapper VisPy examinées ;
                  aucune règle de code n'est modifiée.
```


**D-1, analyse des 83 diagnostics Pyright — sortie locale du 2026-12-09 :**

`pyright tools/visualize_cell_population_vispy.py` reproduit 83 erreurs,
0 avertissement et 0 information. Les erreurs `reportCallIssue` « No
parameter named parent » sont nombreuses ; des `reportArgumentType`
connexes rejettent notamment des couleurs RGBA, `border_width` flottant,
les paramètres de `Markers.set_data` et les couleurs de visuels. Cela
concorde avec une perte du type de la classe de scène générée, et non avec
un usage runtime invalide.

L'implémentation VisPy examinée déclare
`create_visual_node(subclass: _T) -> _T`, alors qu'elle construit
dynamiquement une classe `(VisualNode, subclass)`. Cette annotation de
retour décrit seulement le type de la classe visuelle source et omet
l'interface de scène ajoutée dynamiquement. Elle est une cause probable
commune aux faux diagnostics sur `parent` et aux signatures de paramètres
trop étroites. À confirmer sur le code exact installé en version 0.16.2
avant de choisir le point d'adaptation.

Les diagnostics restants (caméra, événements, optionnels, géométrie,
conversions et indexation) sont indépendants et seront traités après
l'établissement de cette frontière.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: diagnostic de typage uniquement ; aucune règle de code
                  modifiée et aucun contournement ajouté.
```


**D-1, annotation dynamique confirmée sur l'installation de référence — 2026-12-09 :**

La sortie Python fournie confirme directement, dans
`/home/eric/python/lib/python3.14/site-packages/vispy/scene/visuals.py`,
que VisPy 0.16.2 déclare :
`create_visual_node(subclass: _T) -> _T`.
Le corps retourne pourtant `type(clsname, (VisualNode, subclass), ...)`.
Le retour annoncé omet donc effectivement la base `VisualNode` ajoutée
dynamiquement. Il ne s'agit pas d'une hypothèse sur un stub externe : la
déclaration Python installée elle-même porte cette approximation de typage.

La cartographie Pyright de 83 diagnostics est cohérente avec cette
approximation : les appels générés sont vus comme les seules classes
visuelles source, ce qui explique à la fois l'absence de `parent` et les
signatures trop étroites de plusieurs paramètres. Les diagnostics
indépendants de caméra, événements, valeurs optionnelles, géométrie et
indexation restent à traiter séparément.

**Décision D-1 : investigation runtime et déclaration installée terminée.
Aucune modification du paquet VisPy installé et aucun changement de
parentage dans le visualiseur.** Le sous-lot suivant doit définir une
frontière de typage locale, explicite et limitée aux visuels réellement
utilisés, puis vérifier qu'elle ne masque pas les erreurs d'usage des
instances.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: contrat runtime confirmé et cause statique identifiée ;
                  aucune règle de code modifiée.
```


### G4.3.3-D-2 — frontière de typage VisPy (en cours)

Le code installé de VisPy 0.16.2 confirme que `create_visual_node`
construit dynamiquement une classe héritant de `VisualNode` et du visuel
source, mais annonce à tort un retour limité au type source `_T`.
L'adaptation ne doit donc pas altérer le graphe runtime.

Avant de choisir le mécanisme local, établir la résolution effective de
Pyright dans l'environnement du mainteneur :
- version de Pyright exécutée ;
- fichier de configuration éventuellement chargé ;
- chemins de recherche et origine résolue pour `vispy.scene.visuals` ;
- présence éventuelle de stubs tiers ou locaux qui remplaceraient
  l'annotation Python installée.

Ne pas ajouter de stubPath, de configuration Pyright globale, de
`Any` de convenance ni de cast massif sur la seule base de l'hypothèse.
Comparer ensuite les options au plus petit périmètre : stub local ciblant
uniquement la fabrique dynamique, ou adaptation typée confinée au
visualiseur. Toute solution doit préserver les signatures spécifiques
des visuels et permettre à Pyright de détecter les mauvais arguments.

Fichier candidat : `tools/visualize_cell_population_vispy.py`.
Aucune modification de code n'est engagée tant que la résolution Pyright
n'est pas établie.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: frontière de typage en investigation ; aucune règle ni
                  exception locale ajoutée à ce stade.
```


**D-2, résolution Pyright confirmée par l'environnement — 2026-12-09 :**

- Pyright : `1.1.414`.
- Le chemin `stubPath` annoncé est `<racine>/typings`, mais le dépôt
  ne contient pas ce dossier à sa racine.
- Les chemins Python incluent bien
  `/home/eric/python/lib/python3.14/site-packages`.
- Aucun stub VisPy alternatif n'apparaît dans les résolutions affichées ;
  Pyright analyse le module Python installé.
- L'import IPython manquant (`IPython.config.application`) est un
  diagnostic de dépendance annexe, distinct de la fabrique VisPy.

La solution ne doit pas déposer un stub partiel qui remplacerait le module
`vispy.scene.visuals` sans réexporter son API. Avant de fixer la frontière,
relever les classes visuelles source exactes, leurs modules et les
signatures d'initialisation. Les cinq fabriques du visualiseur concernées
sont `Text`, `Markers`, `Line`, `Rectangle` et `Mesh`.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: observation de résolution seulement ; aucun contournement
                  de typage introduit.
```


**D-2, signatures concrètes des visuels — 2026-12-09 :**

Inspection runtime des classes de scène :
- `Text -> VisualNode -> Node -> TextVisual -> Visual`
- `Markers -> VisualNode -> Node -> MarkersVisual -> Visual`
- `Line -> VisualNode -> Node -> LineVisual -> CompoundVisual`
- `Rectangle -> VisualNode -> Node -> RectangleVisual -> PolygonVisual`
- `Mesh -> VisualNode -> Node -> MeshVisual -> Visual`

Les signatures des classes source sont non annotées. L'inférence depuis les
valeurs par défaut rétrécit donc certains paramètres pourtant polymorphes :
`LineVisual.color`, `RectangleVisual.border_width`, ainsi que les
paramètres tableau/couleur/taille de `MarkersVisual.set_data`.
Les 79 constructions recensées dans le visualiseur utilisent exclusivement
ces cinq fabriques. Les mises à jour `set_data` concernent notamment
`Markers` et `Mesh`.

Orientation retenue pour le correctif : stub partiel local du sous-module
`vispy.scene.visuals`, avec marqueur de paquet partiel, déclarant seulement
les cinq classes effectivement consommées et leurs signatures nécessaires.
Il devra :
- faire hériter les déclarations de `Node` et de la classe visuelle source ;
- déclarer explicitement `parent` et `name` ;
- élargir uniquement les paramètres documentés comme polymorphes
  (couleurs, tableaux, tailles et largeurs) ;
- préserver les méthodes des classes source par héritage ;
- ne pas introduire `Any`, `cast` généralisé, suppression de diagnostic
  ni modification du paquet installé.

Cette orientation reste soumise à Pyright : si le mécanisme de paquet
partiel ne fusionne pas correctement le module installé, le stub sera
retiré plutôt que d'ajouter une configuration globale.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le correctif envisagé formalise les signatures runtime
                  existantes ; aucune règle générale n'est modifiée.
```


**D-2, première implémentation locale créée — en attente de validation :**

Ajout de `typings/vispy/py.typed` (paquet partiel), des marqueurs de
paquet `__init__.pyi` et de `typings/vispy/scene/visuals.pyi`.
Le stub ne déclare que `Text`, `Markers`, `Line`, `Rectangle` et
`Mesh`, avec héritage typé des classes source et de `Node`, et les
paramètres runtime nécessaires au visualiseur. Il précise également les
formes polymorphes utilisées par `Markers.set_data` et `Mesh.set_data`.

Commits de création :
- `a7c0afb6` : marqueur de paquet partiel ;
- `e82a59e0` : paquet VisPy ;
- `fad34b21` : paquet scene ;
- `6382cf50` : déclarations des cinq visuels.

**Statut : non validé.** La résolution effective du stub, l'absence de
régression d'import et la réduction des diagnostics doivent être établies
par Pyright sur l'environnement Python 3.14. Aucun diagnostic n'est
considéré corrigé avant ce contrôle.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: stub limité aux cinq fabriques observées ; validation
                  statique et compatibilité du paquet partiel encore requises.
```


**D-2, correction du paquet partiel après le premier essai :**

La première validation utilisateur a donné 95 erreurs et révélé que les
`__init__.pyi` vides masquaient les exports runtime de `vispy` et
`vispy.scene` (`app`, `SceneCanvas`, `cameras`, `visuals`). Ces
deux fichiers vides ont été supprimés dans les commits `e9e3fda2` et
`8eeb3086`. Le marqueur `partial` et le stub ciblé
`vispy/scene/visuals.pyi` sont conservés afin que les initialiseurs runtime
restent la source des exports du paquet.

Le résultat statique de cette seconde version n'est pas encore connu.
Validation utilisateur requise après synchronisation.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction de résolution du paquet partiel ; aucune règle
                  de codage générale modifiée.
```


**D-2, seconde validation utilisateur et diagnostic de résolution :**

Après suppression des deux initialiseurs vides, Pyright revient à 83
diagnostics. Les exports de `vispy.scene` sont de nouveau accessibles,
mais les appels aux fabriques restent typés comme les classes source :
`parent` absent, couleurs et largeurs trop étroitement inférées.
Conclusion : le paquet de stubs sous `typings` doit exposer explicitement
les symboles d'initialisation, au lieu de laisser les initialiseurs runtime
être supposés fusionnés.

Ajout de déclarations d'initialisation explicites :
- `typings/vispy/__init__.pyi` expose les sous-modules `app` et `scene` ;
- `typings/vispy/scene/__init__.pyi` expose `SceneCanvas`, `Node`,
  `cameras` et `visuals`.

Commit : `51cc0dd9` et `2723710c`.
Ce changement est un essai ciblé de résolution, pas encore validé par
Pyright. Si les déclarations explicites bloquent d'autres exports runtime,
elles seront complétées à partir des imports effectivement consommés, pas
par des exports génériques non vérifiés.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: compléter les symboles d'initialisation requis par les
                  imports observés ; aucun assouplissement de contrôle.
```

**D-2, troisième validation utilisateur et extension des stubs API — 2026-12-09 :**

La validation après réintroduction des initialiseurs explicites ramène le
résultat à **46 diagnostics**. Les erreurs de parentage des cinq fabriques
visuelles ont disparu et les imports de scène sont de nouveau résolus.
Les diagnostics restants se répartissent entre :
- exports et attributs de caméras insuffisamment décrits
  (`TurntableCamera`, propriétés de rotation et rectangle de caméra) ;
- API événementielle dynamique (`EmitterGroup`) ;
- intervalle numérique du timer, inféré à tort comme chaîne ;
- quelques paramètres de `Markers.set_data` encore inférés depuis les
  valeurs par défaut runtime ;
- erreurs indépendantes du stub : tuple de coordonnées, date optionnelle,
  clés numériques de mapping et accès optionnels à `transform`.

Ajout de déclarations locales ciblées pour les API réellement consommées :
`scene.cameras` (`BaseCamera`, `TurntableCamera`, `PanZoomCamera`),
`app.Timer`/`app.run` et `util.event.EmitterGroup`. L'initialiseur de scène
réexporte explicitement `TurntableCamera`. Ces stubs ne modifient pas le
paquet installé et ne touchent pas au code runtime.

Commits de cette extension :
- `4dc368cc` à `2eb88259` : déclarations caméra ;
- `711a90a7`, `729b2397` : application et timer ;
- `6f3aa23c` : groupe d'événements ;
- `6a3c4eb3` : export de caméra dans l'initialiseur de scène.

**Statut : en attente de validation locale.** Le prochain contrôle doit
établir si les déclarations de caméra, d'événement et de timer sont bien
résolues. Les diagnostics restants seront ensuite corrigés par groupe,
sans élargir les types au-delà du contrat runtime.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: stubs limités aux interfaces VisPy effectivement utilisées ;
                  aucune règle générale ni aucun comportement runtime modifié.
```

**D-2, quatrième validation utilisateur et correction de l'héritage des stubs — 2026-12-09 :**

La quatrième sortie Pyright est descendue à **25 diagnostics**. Les API
de caméra sont désormais résolues, mais l'assignation à `ViewBox.camera`
montrait que le stub précédent modélisait incorrectement l'héritage :
`TurntableCamera` hérite en réalité de `Base3DRotationCamera`, lui-même
sous-classe de `PerspectiveCamera` et `BaseCamera`.

Correction alignée sur VisPy 0.16.2 :
- ajout de `PerspectiveCamera` et `Base3DRotationCamera` ;
- rattachement de `TurntableCamera` à `Base3DRotationCamera` ;
- export des classes de caméra depuis `scene.cameras` ;
- déclaration directe de `app.Timer` dans le stub du paquet ;
- déclaration des six événements effectivement connectés par le visualiseur
  sur le type d'événements de `Canvas`.

Les déclarations suivent les classes et attributs de la source VisPy 0.16.2.
Elles ne changent aucun code d'exécution. Commits de cette correction :
- `98f71997` : hiérarchie des caméras perspective/3D ;
- `e840fb44`, `10f72d74` : héritage Turntable et exports ;
- `a9d68dde` : export direct de Timer ;
- `f76b92dd` : événements Canvas.

**Statut : en attente de validation locale.** Il faut vérifier que
l'héritage de caméra, les événements Canvas et `app.Timer` sont désormais
reconnus avant de poursuivre sur les diagnostics indépendants.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction des stubs ciblés selon l'API VisPy 0.16.2 ;
                  aucun changement runtime ni dérogation aux règles.
```

**Cinquième validation utilisateur et correction des exports de paquets — 2026-12-09 :**

La cinquième sortie Pyright est descendue de 25 à **23 diagnostics** :
`app.Timer` est maintenant correctement résolu. En revanche, la caméra
et les événements restent typés via les classes de base, car les stubs
précédents ne reproduisaient pas complètement les exports utilisés par
les modules runtime.

Nouvelle correction ciblée :
- `TurntableCamera` déclare explicitement le contrat `BaseCamera`, qui
  est le type accepté par le setter `ViewBox.camera` ;
- `vispy.app` réexporte désormais `Canvas`, `KeyEvent` et `MouseEvent`,
  conformément à `vispy/app/__init__.py` de VisPy 0.16.2 ;
- `Canvas.events` décrit les émetteurs réellement initialisés par le
  constructeur Canvas, y compris les événements consommés par SceneCanvas.

Cette correction est déclarative uniquement. La sortie Pyright locale
est nécessaire pour confirmer que les exports sont suivis par la chaîne
de résolution du stub partiel. Les autres diagnostics restent ouverts.

Commits : `af2973de`, `eacacfd5`, `84a2c280`.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: alignement des stubs partiels sur les exports et le
                  contrat Canvas de VisPy 0.16.2 ; aucun code runtime modifié.
```


**D-2, sixième retour Pyright et correction des diagnostics résiduels — 2026-12-09 :**

La sortie locale après les premiers stubs d'API VisPy est descendue à **15
diagnostics**. Les erreurs de résolution de ViewBox, de hiérarchie caméra
et d'émetteurs d'événements ne figurent plus dans le résultat. Les erreurs
restantes ont été regroupées par cause :

- coordonnées 3D construites par itération : le type tuple variable ne prouvait
  pas les trois coordonnées exigées ; remplacement par une construction
  explicite à trois éléments ;
- dimensions physiques HiDPI : ajout de physical_size au contrat Canvas ;
- distance de TurntableCamera : la propriété est réellement optionnelle ;
  les opérations de zoom et de translation s'arrêtent proprement si elle vaut
  None, au lieu de forcer une conversion ;
- viewport : les branches PanZoom et Turntable sont maintenant discriminées
  explicitement par leur classe ; le chemin PanZoom utilise un objet caméra
  concret au lieu de laisser la variable se réduire au littéral "panzoom" ;
- date d'observation : le résultat du parseur est capturé une seule fois avant
  soustraction, afin de conserver le rétrécissement du type ;
- horodatage de transport : le dernier élément des chemins est un timestamp
  nanoseconde entier ; l'annotation erronée en float a été corrigée en
  int, sans conversion artificielle des clés.

Le stub Canvas expose désormais physical_size. Le stub PanZoom expose un
rectangle avec ses quatre bornes numériques. Le code du visualiseur utilise
les classes de caméra réelles et conserve la sémantique des distances
optionnelles.

Commits :
- f97758ce : corrections du visualiseur VisPy ;
- 46ba0170 : dimensions physiques Canvas ;
- b8b2aecf : rectangle PanZoom précisément typé.

**Statut : en attente de validation locale.** Relancer Pyright sur
tools/visualize_cell_population_vispy.py. Cette sortie déterminera si
D-2 peut être clôturé ou si des diagnostics supplémentaires restent à
corriger. Aucun résultat de test local n'est présumé.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction des annotations et des branches de caméra selon
                  les types réels ; les stubs restent limités à l'API VisPy
                  consommée, sans Any de convenance ni modification du
                  comportement métier.
```


Complément avant validation : deux constructions de pose de caméra conservaient
encore des tuples générés par compréhension, et la caméra nouvellement créée
était relue via la propriété polymorphe ViewBox.camera. Elles ont été
remplacées par des coordonnées explicites à trois éléments et par une variable
locale TurntableCamera conservant le type concret. Le commit correspondant est
88f5db9d. Cette précision fait partie de la même unité D-2 ; la validation
Pyright reste en attente.


**D-2, validation locale finale — 2026-12-09 :**

La sortie Pyright fournie après intégration des commits D-2 est :
**0 erreur, 0 avertissement, 0 information** pour
tools/visualize_cell_population_vispy.py. Les corrections des tuples 3D,
dimensions Canvas, distances optionnelles, viewport PanZoom/Turntable,
dates et horodatages sont donc validées sur l'environnement local.

Le lot G4.3.3-D est clôturé pour ce périmètre. Cette validation ne vaut pas
validation globale de tous les stubs VisPy ni de l'ensemble du dépôt.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: la sortie Pyright ciblée est nulle ; aucune règle n'a été
                  désactivée, aucun type permissif ni cast de convenance
                  n'a été ajouté.
```

### G4.3.3-E — Reprise mesurée des diagnostics résiduels

Les lots A à D sont terminés sur leurs périmètres respectifs. Le lot E ne
doit pas être traité à partir de l'ancienne baseline de 1 433 diagnostics :
les corrections successives ont modifié cette population et aucun nouveau
décompte global comparable n'a encore été fourni.

**E-1 — nouvelle mesure globale avant correction :**

- exécuter Pyright sur le dépôt entier, sans limiter les chemins ;
- conserver la sortie JSON complète, afin de classer les diagnostics par
  fichier et règle ;
- exécuter Ruff sur le dépôt entier et conserver sa sortie complète ;
- comparer les résultats aux diagnostics initiaux et aux périmètres A à D,
  sans considérer un diagnostic disparu comme preuve suffisante si le fichier
  ou la couverture n'est plus analysé.

Aucune correction E ne sera engagée avant cette mesure. Les familles seront
ensuite ordonnées par cause racine et couche (production, tests, outils,
templates), puis traitées une unité à la fois.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: clôture fondée sur le résultat Pyright ciblé communiqué ;
                  E-1 est une collecte de preuve globale, sans modification
                  de code ni affaiblissement des contrôles.
```

**E-1, mesures globales reçues — 2026-12-09 :**

Les fichiers JSON fournis par le mainteneur établissent la nouvelle base
mesurée, avec Pyright 1.1.414 :

| Contrôle | Mesure |
|---|---:|
| Pyright — fichiers analysés | 1 808 |
| Pyright — erreurs | 1 178 |
| Pyright — avertissements | 1 |
| Pyright — informations | 0 |
| Pyright — fichiers comportant au moins un diagnostic | 313 |
| Ruff — diagnostics | 2 764 |
| Ruff — fichiers comportant au moins un diagnostic | 1 269 |

Répartition Pyright par règle :
- `reportArgumentType` : 708 ;
- `reportAttributeAccessIssue` : 169 ;
- `reportIndexIssue` : 144 ;
- `reportReturnType` : 35 ;
- `reportOptionalMemberAccess` : 29 ;
- autres règles : 93, dont 16 imports manquants et un avertissement
  `reportInvalidTypeVarUse`.

Répartition Ruff par règle dominante :
- `I001` : 1 187 ;
- `RUF100` : 299 ;
- `UP035` : 264 ;
- `TRY004` : 172 ;
- `EXE001` : 129 ;
- `F401` : 90 ;
- `B009` : 80 ;
- `UP022` : 76 ;
- `BLE001` : 72 ;
- `UP037` : 65.

Les diagnostics Pyright touchent principalement les tests (837), puis le
code de production sous `src` (235), les outils (81), les templates (9)
et les stubs (17). Ruff touche principalement les outils (944), `src`
(906), les tests (824), les templates (72) et les stubs (10), auxquels
s'ajoutent huit diagnostics à la racine.

Pour Ruff, 2 124 diagnostics proposent un correctif annoncé « safe »,
175 « unsafe », 14 « displayonly » et 451 n'ont pas de correctif fourni.
Cette disponibilité technique ne vaut pas autorisation d'appliquer un
autofix global : chaque correction reste soumise à l'analyse sémantique,
au périmètre et aux tests.

Cette mesure remplace toute estimation ancienne pour la planification du
lot E. Elle n'est pas comparée arithmétiquement à l'ancienne baseline de
1 433 diagnostics, qui ne constitue pas un relevé courant comparable.
Les deux sorties complètes restent les preuves sources de cette mesure.

**E-1 est clôturé :** le reliquat global est maintenant quantifié et classé
par couche et par règle. Aucune correction de code n'a été effectuée dans
cette étape.

### G4.3.3-E-2 — premier défaut de contrat de retour dans une unité de production

Périmètre initial retenu :
`src/context/github_research_love_publication_evidence_sql_0287.py`.

La mesure globale y relève 12 diagnostics Pyright :
- 11 erreurs `reportArgumentType` liées à une valeur inférée comme
  `Mapping[str, Any] | str` transmise à des validateurs qui exigent un
  mapping ;
- une erreur `reportAttributeAccessIssue` sur l'accès à `.get` depuis
  une branche inférée comme chaîne.

La cause à examiner est le contrat de retour de
`_validated_remote_publication`, actuellement déclaré comme un
dictionnaire dont les valeurs sont une union de mapping et de chaîne,
alors que ses consommateurs traitent le résultat comme un mapping
homogène. La correction devra exprimer distinctement les champs structurés
et les champs textuels, sans cast de convenance ni affaiblissement du
contrat. Le même fichier porte deux diagnostics Ruff : `I001` et
`RUF022`, à traiter dans le même périmètre après examen de leur impact.

Critères de clôture :
- contrat de retour explicite et cohérent avec les accès réellement effectués ;
- aucune modification du comportement de validation ou de persistance ;
- tests ciblés existants identifiés et complétés seulement si une lacune est
  démontrée ;
- Pyright ciblé sans diagnostic et Ruff ciblé sans diagnostic ;
- résultat local communiqué par le mainteneur avant clôture.

Aucun autre fichier ne doit être corrigé dans E-2 sans nécessité démontrée.

**Implémentation proposée, en attente de validation locale :**

Le retour de `_validated_remote_publication` utilise maintenant le
`TypedDict` privé `_ValidatedRemotePublication`, qui distingue les quatre
champs mapping des deux champs texte (`plan_digest` et
`lineage_digest`). La structure de données et les validations runtime
restent inchangées ; seul le contrat statique est rendu précis.
Le même fichier reçoit les deux corrections Ruff locales (ordre des imports
et ordre de `__all__`).

Tests existants identifiés pour ce périmètre :
- `tests/rules/test_github_research_love_publication_evidence_sql_0287_rule.py`
  couvre le plan, la persistance SQL, le rejeu idempotent, les frontières
  de publication et le refus du mode preview ;
- `tests/context/test_github_research_love_publication_evidence_digest_boundary_0287_r16_r56.py`
  couvre la normalisation et le rejet des digests invalides.

Commit de l'implémentation : `ab107530677990fe5906ebbf4e390c267fe8f3e1`.

**Statut : non clôturé.** Pyright, Ruff et les deux fichiers de tests
doivent être exécutés localement sur la branche de travail. Aucun résultat
de validation n'est présumé.

**E-2, première validation locale et correction Ruff résiduelle — 2026-12-09 :**

Le mainteneur a communiqué les résultats suivants sur
`src/context/github_research_love_publication_evidence_sql_0287.py` :
- Pyright : 0 erreur, 0 avertissement, 0 information ;
- tests ciblés : 12 réussites ;
- Ruff : un seul diagnostic `I001`, sur le regroupement des deux alias
  importés depuis `github_research_love_final_deliverable_sql_0287`.

Le diagnostic Ruff a été corrigé en séparant ces deux imports, sans toucher
aux symboles ni au comportement. Commit : `8fa05758488e30f428f7c97c0c0fa9903dc2ecb4`.

**Statut : clôturé — validation locale finale communiquée le 2026-12-09.**
Après synchronisation du commit `8fa05758488e30f428f7c97c0c0fa9903dc2ecb4`,
le mainteneur a relancé Ruff sur le fichier et obtenu `All checks passed!`.
Les preuves de clôture sont donc réunies :
- Pyright : 0 erreur, 0 avertissement, 0 information ;
- Ruff : `All checks passed!` ;
- tests ciblés : 12 réussites.

Aucun comportement métier, aucune validation runtime et aucune règle de
contrôle n'ont été modifiés dans cette unité.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction de formatage d'import signalée par Ruff ; aucun
                  changement de contrat, de logique ou de comportement.
```


```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: TypedDict précise le contrat d'une structure déjà existante ;
                  les données, validations et effets de bord restent inchangés.
```


### G4.3.3-E-3 — sélection par concentration réelle des diagnostics

E-2 est clôturée avec les validations locales ci-dessus. E-3 ne doit pas
être choisi sur la seule fréquence globale des règles : les 708
`reportArgumentType` peuvent être concentrés dans un petit nombre de
fichiers ou dispersés entre des contrats distincts. La prochaine unité
sera le premier fichier de production présentant la plus forte concentration
de diagnostics Pyright, après exclusion des périmètres déjà clôturés A à D
et E-2. À défaut de fichier de production dominant, la sélection sera
réexaminée par cause racine et couche.

**Sélection E-3 établie sur les rapports complets fournis le 2026-12-09 :**

Les rapports postérieurs à E-2 donnent le reliquat suivant :
- Pyright 1.1.414 : 1 166 erreurs, 1 avertissement, 0 information,
  sur 1 808 fichiers analysés ;
- Ruff : 2 762 diagnostics sur 1 268 fichiers.

Le plus grand regroupement Pyright est un test VisPy (68 diagnostics) ;
il n'est pas retenu comme première unité de production. Les deux fichiers
de production les plus chargés totalisent chacun 11 diagnostics. Le choix
est porté sur
`src/context/github_specialist_capability_growth_issue_contract_0286.py`,
qui concentre 11 diagnostics Pyright :
- 7 diagnostics `reportArgumentType` liés aux valeurs extraites de mappings
  JSON/GitHub insuffisamment affinées ;
- 4 diagnostics `reportAttributeAccessIssue` sur des appels `.get`
  appliqués à des valeurs encore typées `object`.

Le même fichier porte un diagnostic Ruff `I001` sur ses imports. Le périmètre
est cohérent : extraction et normalisation de l'enveloppe GitHub, avec les
tests dédiés
`tests/context/test_github_specialist_capability_growth_issue_contract_0286.py`
et
`tests/rules/test_github_specialist_capability_growth_issue_contract_0286_rule.py`.
L'examen initial confirme que ce module est une frontière d'entrée non
autoritative : il ne doit ni approuver une révision, ni déclencher le
Scheduler, ni écrire dans SQL/Qdrant ou GitHub.

**État : candidat E-3 sélectionné ; analyse de correction à poursuivre.**
Aucun correctif n'est encore proposé ni appliqué. La prochaine étape est
d'établir des types précis pour les formes d'enveloppe effectivement prises
en charge, sans cast de convenance ni modification du comportement de
validation, puis de vérifier les cas de tests existants et les invariants
de la règle dédiée.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: clôture d'une correction locale de contrat de retour et
                  d'ordre d'import ; aucune règle générale n'est modifiée.
```


**E-3, première implémentation du contrat d'enveloppe — en attente de validation locale :**

Le module utilise maintenant `_GitHubIssueEnvelope`, un `TypedDict` qui
décrit les six champs normalisés remis au constructeur de la requête.
L'extraction des mappings imbriqués est conditionnée par
`_is_string_mapping`, un `TypeGuard` qui vérifie également que leurs clés
sont des chaînes. La conversion du numéro d'Issue est isolée dans
`_issue_number_value`, qui n'accepte que les types scalaires convertibles
explicitement reconnus et transforme les conversions invalides en erreur de
contrat. Le parseur conserve le libellé courant dans une variable affinée.

Les trois formes d'entrée sont conservées : artefact
`missipy.github.authoritative_request.v1`, événement GitHub avec
`issue/repository/sender`, et Issue brute accompagnée des paramètres
`repository/actor`. Aucun droit d'approbation, de révision, de dispatch,
d'écriture SQL/Qdrant ou de mutation GitHub n'est ajouté.

Commits d'implémentation :
- `274d0712` : contrat d'enveloppe et affinage des mappings ;
- `43c202ef` : conservation du contexte de section dans le parseur et ordre
  des imports.

**Validation locale requise avant clôture :**
- Pyright ciblé sur le module ;
- Ruff ciblé sur le module ;
- les deux fichiers de tests de contexte et de règles identifiés plus haut.

Aucun résultat local n'est présumé. Si les tests révèlent une différence de
comportement sur les formes d'entrée, corriger dans cette même unité avant
d'élargir l'audit.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le contrat d'entrée est exprimé par TypedDict et TypeGuard ;
                  les conversions sont explicites, sans Any, cast ni ignore.
                  Les trois formes d'entrée et les frontières non autoritatives
                  sont conservées ; les validations locales restent en attente.
```


**E-3 — retour de validation intermédiaire et corrections de cohérence :**

Retour local reçu après les commits `274d0712`, `43c202ef` et
`deef1fb4` :
- Pyright du module : 0 erreur, 0 avertissement, 0 information ;
- Ruff : un `I001` sur l'ordre des imports ;
- tests ciblés : 11 réussis, 2 échecs dans les règles documentaires.

Les deux échecs n'étaient pas des défauts de comportement du parseur :
1. le guide cumulatif d'installation ne contenait plus les trois marqueurs de
   version historique attendus par la règle ;
2. le test cherchait l'architecture, le manifeste et le changelog dans leurs
   anciens chemins racine, alors que le dépôt les conserve sous
   `doc/history/architecture/`, `doc/history/manifests/` et
   `doc/history/legacy-root/`.

Corrections publiées :
- `54be80ce` : ordre Ruff des imports ;
- `2ec002cf` et `bca5ee78` : restauration des marqueurs de versions
  cumulatives dans le guide d'installation ;
- `9e586721` : alignement des chemins du test de règles sur l'emplacement
  réel des documents historiques.

Ces corrections n'altèrent ni le parseur, ni les contrats d'autorité, ni les
documents historiques. Validation locale de cette nouvelle révision encore
requise ; E-3 reste ouverte.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le correctif de typage est contrôlé par Pyright ; la règle
                  d'architecture est réalignée sur l'emplacement réel des
                  documents historiques. Les échecs documentaires ont été
                  corrigés à la source sans réduire les assertions.
```


**E-3, deuxième validation locale et correction documentaire du bundle — 2026-12-09 :**

Le retour local après synchronisation de `f71fc542` confirme :
- Pyright ciblé : 0 erreur, 0 avertissement, 0 information ;
- Ruff ciblé : `All checks passed!` ;
- tests ciblés : 12 réussites et un échec documentaire.

L'unique échec restant concerne le README du bundle GitHub Projects :
le test cumulatif vérifie explicitement que
`specialist-capability-growth.yml` figure dans le README comme dans le
guide d'installation. Le guide était à jour, mais le README ne nommait pas
encore le formulaire dédié.

Le README a été complété dans sa section « Contenu » pour identifier
explicitement le formulaire et rappeler qu'il exprime une demande sans
approbation ni autorisation d'exécution. Commit :
`8fd5512234dbc974d86f0cbcc86905f9a2bf769b`.

**Statut : E-3 reste ouverte jusqu'à la nouvelle validation locale complète.**
Aucun test n'a été supprimé ou assoupli ; le comportement runtime du module
n'a pas été modifié dans cette correction documentaire.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: documentation du contenu réel du bundle ; le formulaire
                  existant et ses frontières non autoritatives sont
                  explicités sans changement de code runtime ni de règle.
```


**E-3, troisième validation locale et restauration des marqueurs cumulatifs — 2026-12-09 :**

Le retour local après `323f4164` confirme encore Pyright sans diagnostic,
Ruff propre et 12 tests réussis sur 13. L'assertion suivante porte sur
`AUTODOC_COPILOT_ADVISORY_ENABLED=false`, marqueur de la politique
historique d'installation 0284-r1-r5.

L'examen du document historique, de l'ancien test de règle et du workflow
courant révèle une distinction à préserver : le marqueur 0284-r1-r5 est
conservé pour la traçabilité cumulative, mais le workflow initial actuel
fixe `AUTODOC_COPILOT_REQUIRED_RESOLVED: "true"` et ne lit pas
`AUTODOC_COPILOT_ADVISORY_ENABLED`. Le guide précise maintenant cette
différence au lieu de présenter la variable historique comme un réglage
opérationnel actif.

Le même ajustement restaure les deux marqueurs de version historiques sous
la forme littérale attendue par le test et précise que les chemins retirés
du manifeste sont seulement signalés : aucune suppression n'est effectuée,
et `--delete` n'est pas une option de l'installateur.

Commit : `5713d5e3387eb8307319f7de0cc873956ce1f919`.

**E-3 reste ouverte** jusqu'à validation locale des deux fichiers de tests.
Cette correction reste documentaire ; elle ne change ni le workflow ni
l'exécution runtime.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: restauration des marqueurs cumulatifs avec distinction
                  explicite entre historique 0284-r1-r5 et le contrat du
                  workflow actuel ; aucune modification runtime ou
                  atténuation des assertions.
```



**E-3, validation locale finale — 2026-12-09 :**

Après synchronisation du commit `36af7097`, le mainteneur a communiqué :
- tests de contexte et de règles : **13 réussites** ;
- Pyright ciblé : **0 erreur, 0 avertissement, 0 information** ;
- Ruff ciblé : `All checks passed!` (résultat communiqué sur la validation précédente, avant le dernier ajustement documentaire).

Le dernier échec documentaire relatif à `AUTODOC_COPILOT_ADVISORY_ENABLED=false`
a été résolu dans le guide d'installation, en conservant la distinction entre
la politique historique et le workflow courant. Aucune assertion n'a été
supprimée ou assouplie.

**Statut : E-3 clôturée.** Le contrat d'enveloppe GitHub et ses tests sont
validés. La correction de typage n'a pas modifié les frontières
d'autorité ni les effets de bord.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: validation locale finale communiquée ; les marqueurs
                  cumulatifs et les chemins documentaires sont rétablis
                  sans désactivation de contrôle ni modification runtime.
```

### G4.3.3-E-4 — vérification de la prochaine unité de production

L'inventaire Pyright conservé dans `autodoc-pyright-diagnostics.json`
classe historiquement `src/kernel/scheduler_task_graph.py` en tête du
reliquat de production, avec 32 diagnostics `reportArgumentType`.
Cette sélection est provisoire : le rapport a été généré avant les commits
`a3609286`, `340f44f6` et `54a81662`, qui ont ensuite modifié ce fichier
(contrats explicites de fabrique, puis ajustements Ruff). Les positions et
diagnostics du rapport ne peuvent donc pas être considérés comme l'état
courant du fichier.

Le périmètre candidat reste
`src/kernel/scheduler_task_graph.py`, avec les tests :
- `tests/kernel/test_scheduler_task_graph_0287_r16_r29.py` ;
- `tests/rules/test_scheduler_task_graph_0287_r16_r29_rule.py`.

Avant toute correction, le mainteneur doit relancer Pyright et Ruff sur le
fichier courant et les deux tests ciblés. Si les 32 diagnostics ont disparu
ou changé, la sélection E-4 sera recalculée depuis un rapport actualisé ;
aucune correction n'est autorisée sur la seule base de diagnostics périmés.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: vérification préalable de fraîcheur de l'inventaire ; aucun
                  code ni contrôle n'est modifié avant mesure ciblée courante.
```


**E-4 — vérification locale communiquée, 2026-12-09 :**

Le mainteneur a exécuté Pyright, Ruff et les tests ciblés sur
`src/kernel/scheduler_task_graph.py` :
- Pyright : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : `All checks passed!` ;
- tests : **11 réussites, 1 échec**.

L'unique échec était un chemin documentaire obsolète dans
`tests/rules/test_scheduler_task_graph_0287_r16_r29_rule.py`.
Le document d'architecture est bien conservé sous
`doc/history/architecture/SCHEDULER_TASK_GRAPH_0287_R16_R29.md`.
Le test a été réaligné sur ce chemin dans le commit
`58759691`, sans retirer ses assertions d'architecture ni ses contrôles
de frontière sans effets de bord.

Le fichier de production candidat est donc **sans dette Pyright ciblée**.
L'unité ne doit pas être modifiée davantage pour l'audit de typage.

L'inventaire initial conservé indique ensuite
`src/kernel/scheduler_task_model.py` avec 17 diagnostics
`reportArgumentType`. Cet inventaire étant antérieur à plusieurs commits,
ce fichier est un candidat à vérifier, pas un diagnostic actuel établi.
La prochaine étape consiste à relancer Pyright et Ruff sur ce fichier et
ses tests associés avant toute correction.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction limitée au chemin d'un document historique ;
                  les assertions existantes sont conservées et les contrôles
                  ciblés de production sont déjà propres.
```


**E-4 — vérification statique du modèle de tâches, 2026-12-09 :**

Le mainteneur a exécuté les contrôles ciblés sur
`src/kernel/scheduler_task_model.py` :
- Pyright : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : `All checks passed!`.

Les 17 diagnostics `reportArgumentType` présents dans l'inventaire historique
ne sont donc plus observés sur ce fichier. Aucun correctif de production
n'est requis sur cette unité.

La validation comportementale et documentaire reste à confirmer avec :
- `tests/kernel/test_scheduler_task_model_0287_r16_r28.py` ;
- `tests/rules/test_scheduler_task_model_0287_r16_r28_rule.py`.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: aucune correction de production ; contrôle statique courant
                  propre. Les tests spécialisés restent la preuve à recueillir.
```


**E-4 — correction des références documentaires du modèle de tâches :**

Le mainteneur a exécuté les tests ciblés de
`scheduler_task_model.py` : **9 réussites, 2 échecs**. Les deux échecs
étaient exclusivement des `FileNotFoundError` dans le test de règle :
les documents d'architecture et de règle sont archivés sous
`doc/history/architecture/` et `doc/history/code-rules/`.

Correction publiée dans `c6d5cb42` : les deux constantes de chemin du test
pointent désormais vers ces emplacements réels. Les assertions métier et
les contrôles de conformité sont inchangés. La validation après correction
reste à effectuer localement.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction des chemins de fixtures documentaires uniquement ;
                  aucun changement du modèle ou des assertions de règle.
```


**E-4 — validation locale finale du modèle de tâches, 2026-12-09 :**

Après correction des deux chemins documentaires dans `c6d5cb42`, le
mainteneur confirme **11 tests réussis** pour
`tests/kernel/test_scheduler_task_model_0287_r16_r28.py` et
`tests/rules/test_scheduler_task_model_0287_r16_r28_rule.py`.
Combiné à Pyright (0/0/0) et Ruff (`All checks passed!`), cela clôt
l'unité `scheduler_task_model.py`. Aucun changement du modèle n'a été
nécessaire.

Le prochain candidat de production issu de l'inventaire historique est
`src/context/scheduler_task_launch_sql_authority_0287.py`
(16 diagnostics `reportArgumentType` dans le rapport archivé). Ses tests
associés sont :
- `tests/context/test_scheduler_task_launch_sql_authority_0287_r16_r31_r1.py` ;
- `tests/rules/test_scheduler_task_launch_sql_authority_0287_r16_r31_r1_rule.py`.

Ces diagnostics sont une piste de sélection, pas un état courant établi.
Avant toute correction, relancer Pyright et Ruff sur le module actuel ;
les tests seront exécutés ensuite selon les résultats réellement observés.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: clôture sur preuves locales communiquées ; le prochain module
                  est sélectionné depuis l'inventaire historique et doit être
                  re-mesuré avant toute intervention.
```


**E-4 — vérification statique de l'autorité SQL de lancement, 2026-12-09 :**

Le mainteneur a relancé les contrôles sur
`src/context/scheduler_task_launch_sql_authority_0287.py` :
- Pyright : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : `All checks passed!`.

Les 16 diagnostics `reportArgumentType` de l'ancien inventaire ne sont
donc plus présents dans cette unité. Aucun correctif de production n'est
requis.

Le candidat suivant est `src/kernel/scheduler_task_launch_preparation.py`,
qui portait historiquement 14 diagnostics `reportArgumentType`. Cet
inventaire reste indicatif et doit être revalidé avant toute correction.
Tests associés :
- `tests/kernel/test_scheduler_task_launch_preparation_0287_r16_r31.py` ;
- `tests/rules/test_scheduler_task_launch_preparation_0287_r16_r31_rule.py`.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: contrôle statique courant propre sur l'autorité SQL ; prochain
                  candidat issu de l'inventaire historique, à re-mesurer.
```


**E-4 — vérification statique de la préparation du lancement, 2026-12-09 :**

Le mainteneur a relancé les contrôles sur
`src/kernel/scheduler_task_launch_preparation.py` :
- Pyright : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : `All checks passed!`.

Les 14 diagnostics `reportArgumentType` de l'ancien inventaire ne sont
donc plus présents. Aucun correctif de production n'est requis.

Le prochain candidat de production issu du rapport historique est
`src/context/github_project_push_frame.py` (13 diagnostics dans cet
inventaire). Les diagnostics actuels ne sont pas connus : relancer Pyright
et Ruff sur ce fichier avant toute correction. Ne pas déduire leur présence
du rapport ancien.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: contrôle statique courant propre sur la préparation du
                  lancement ; candidat suivant sélectionné depuis l'inventaire
                  historique et à re-mesurer avant intervention.
```


**E-4 — vérification statique de la trame de publication GitHub, 2026-12-09 :**

Le mainteneur a relancé les contrôles sur
`src/context/github_project_push_frame.py` :
- Pyright : **0 erreur, 0 avertissement, 0 information** ;
- Ruff : `All checks passed!`.

Les 13 diagnostics de l'ancien inventaire ne sont donc plus présents.
Aucun correctif de production n'est requis.

Les candidats historiques suivants déjà traités dans les unités E-2 et E-3
ne sont pas rouverts. Le prochain candidat de production non encore traité
dans cette sélection est
`src/context/specialist_capability_growth_closed_loop_smoke_0285.py`
(11 diagnostics dans l'inventaire archivé). Ce nombre reste indicatif :
relancer Pyright et Ruff sur le fichier actuel avant toute correction.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: contrôle statique courant propre sur la trame de publication ;
                  prochain candidat sélectionné après exclusion des unités E-2
                  et E-3 déjà clôturées, à re-mesurer avant intervention.
```

**E-4 — correction des contrats de types du smoke de croissance des capacités, 2026-12-09 :**

La mesure locale du mainteneur sur
src/context/specialist_capability_growth_closed_loop_smoke_0285.py
a confirmé les 11 diagnostics historiques, plus deux diagnostics Ruff :
I001 (ordre des imports) et F401 (import inutilisé).

Analyse des causes :
- Le protocole du résultat de laboratoire déclarait to_mapping() avec un
  corps ne retournant aucune valeur, malgré son retour annoncé
  Mapping[str, object].
- Les champs visit_mode et available_execution_boundaries perdaient
  leurs unions littérales au profit de str.
- Le port de résultat décrivait des attributs mutables et un command: object,
  alors que le résultat concret r5 est une dataclass gelée contenant le
  FakeLaboratoryClosedLoopSmokeCommand.
- Le binder r8 déclarait plusieurs dépendances injectées comme object,
  alors que leurs contrats sont déjà définis par les modules r5 existants.
  Cela empêchait Pyright de vérifier la délégation vers le chemin existant.
- Le helper de normalisation des chaînes effaçait le type littéral des
  frontières d'exécution.

Correction publiée dans 9be72a09 et 54f13c34 :
- le protocole expose des propriétés en lecture seule alignées sur le résultat
  immuable r5 ; son contrat to_mapping() possède un corps de protocole explicite ;
- les annotations de commande réutilisent
  SpecialistLaboratoryVisitMode et SpecialistExecutionBoundary, et le
  helper générique conserve les types littéraux ;
- le binder utilise les contrats existants
  SchedulerContract, ExistingSqlContextStore, EmbeddingSpaceProfile,
  EmbeddingCallable, RecallExecutorFactory, ExistingObservationBus et
  FakeLaboratoryClosedLoopSmokeCommand ;
- les imports de types sont placés sous TYPE_CHECKING afin de préserver
  l'import différé du module r5 et d'éviter une dépendance runtime/cycle
  supplémentaire ;
- le paramètre projection_executor reste Any à cette frontière car le
  contrat de la fonction r5 appelée le déclare lui-même ainsi ; aucune
  précision plus forte n'est actuellement fournie par son API ;
- l'ordre des imports est corrigé et Any est utilisé uniquement pour cette
  frontière héritée.

Aucune autorité Scheduler/EventBus, aucun chemin d'exécution, aucune validation
métier et aucune donnée persistée ne sont modifiés. Les tests ciblés doivent
encore être exécutés localement après récupération des deux commits.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction des annotations et du contrat structurel à partir
                  des ports r5 existants ; aucune règle de programmation
                  nouvelle ni exception locale de typage non justifiée.
```

Complément après vérification locale du mainteneur :
- le résultat concret r5 expose dans son champ command le
  PortableSpecialistExistingChainSmokeCommand (et non la commande interne
  FakeLaboratoryClosedLoopSmokeCommand). Le protocole r8 a été aligné sur ce
  contrat exact dans 7bc70a9 puis 717b775 ;
- le contrôle de livrables pointait vers doc/architecture alors que les deux
  documents ont été archivés sous doc/history/architecture. Le test a été
  corrigé pour suivre leur emplacement réel dans 74171bb, sans déplacer ni
  dupliquer les documents ;
- les contrôles locaux après ces trois corrections restent à confirmer.



**E-4 — correction du dernier chemin documentaire du smoke R8, 2026-12-09 :**

Après synchronisation du commit `bc87a728`, le mainteneur a confirmé :
- Pyright ciblé : **0 erreur, 0 avertissement, 0 information** ;
- Ruff ciblé : `All checks passed!` ;
- tests ciblés : **14 réussites, 1 échec**.

L'unique échec concernait le changelog R8. Le document existe sous
`doc/history/legacy-root/CHANGELOG_0285_R8_SPECIALIST_CAPABILITY_GROWTH_CLOSED_LOOP_SMOKE.md`,
mais le test de règle cherchait encore son ancien emplacement sous `doc/`.
Le chemin du test a été réaligné sur l'archive dans le commit
`b34acacc`. Aucune assertion n'est supprimée et
aucun document n'est déplacé ou dupliqué. La validation locale après ce
correctif reste requise.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction d'une référence documentaire obsolète ; le
                  livrable historique est conservé à son emplacement réel,
                  sans modification du code runtime ni affaiblissement du test.
```


**E-4 — correction du chemin documentaire du manifeste R8, 2026-12-09 :**

Après le commit `65aa7912`, le mainteneur a confirmé 14 tests réussis et
un échec dans le contrôle de présence des livrables. Le manifeste existe
sous `doc/history/manifests/MANIFEST_0285_R8_SPECIALIST_CAPABILITY_GROWTH_CLOSED_LOOP_SMOKE.md` ;
le test le cherchait encore sous `doc/manifests/`. Le chemin est réaligné
sur l'archive dans le commit `f38bc115`.
Aucune assertion n'est supprimée et aucun livrable n'est déplacé. Une nouvelle
validation locale reste nécessaire avant clôture de l'unité.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction de la référence vers un manifeste historique
                  archivé ; aucune modification runtime ou réduction du test.
```

**E-4 — validation locale finale du smoke R8, 2026-12-09 :**

Après synchronisation du commit `a9949661`, le mainteneur confirme
**15 tests réussis** pour les tests de contexte et de règles de
`specialist_capability_growth_closed_loop_smoke_0285.py`. Les contrôles
statiques communiqués précédemment sur ce module restent : Pyright
**0/0/0** et Ruff `All checks passed!`.

L'unité smoke R8 est clôturée. Les deux derniers candidats de production
retenus pour terminer le périmètre E-4 sont désormais :
- `src/context/github_operator_laboratory_advisory_projection_0281.py` ;
- `src/context/specialist_capability_growth_observation_projection_0285.py`.

Leur sélection provient de l'inventaire historique uniquement. Aucun
ancien nombre de diagnostics n'est tenu pour actuel. La prochaine opération
est une mesure Pyright et Ruff sur les deux fichiers présents, avant toute
correction ; leurs tests de contexte et de règles seront ensuite exécutés
selon les résultats observés.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: validation locale finale du smoke R8 communiquée ; les
                  chemins des livrables archivés sont corrigés sans
                  affaiblissement des assertions. Les deux candidats restants
                  sont à re-mesurer avant toute intervention.
```

**E-4 — correction de la projection d'avis opérateur, 2026-12-09 :**

La mesure locale communiquée sur les deux derniers candidats montre que
`specialist_capability_growth_observation_projection_0285.py` ne produit
aucun diagnostic Pyright/Ruff dans la sortie fournie. En revanche,
`github_operator_laboratory_advisory_projection_0281.py` présente 10 erreurs
Pyright et trois diagnostics Ruff.

Causes et corrections publiées dans `7f590fd9` :
- la liste d'incidents construite depuis un attribut dynamique était
  inférée `list[Never]` ; elle est explicitement typée `list[str]` ;
- le dictionnaire `common` effaçait la distinction entre les champs chaîne
  et les trois drapeaux booléens par défaut des dataclasses v1/v2 ; les
  arguments communs sont désormais passés explicitement, sans expansion
  de mapping non discriminé ;
- les imports sont ordonnés ;
- le séparateur NUL de l'identité reste un assemblage par tuple/join, avec
  exemption locale documentée de FLY002, car la substitution proposée est
  classée unsafe et n'apporte aucune amélioration de contrat ;
- une entrée qui n'est pas une séquence de chaînes dans le champ strict
  produit désormais `TypeError`, conformément à TRY004.

Le test de règle cherchait également le document d'architecture sous
`doc/architecture/`, alors qu'il est archivé sous
`doc/history/architecture/`. Sa référence a été réalignée dans
`e3ff5172`, sans déplacer le document ni supprimer d'assertion.

Les tests de contexte et de règle restent à exécuter localement après
récupération des commits. Les contrôles Pyright/Ruff doivent aussi être
relancés pour confirmer la correction ; aucune validation locale n'est
présumée à partir de ces modifications.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction des contrats de types et des diagnostics Ruff
                  selon les types concrets des deux projections ; exception
                  FLY002 locale motivée par la conservation du séparateur NUL
                  et le caractère unsafe du remplacement suggéré. Le contrôle
                  documentaire suit l'archive réelle sans réduire le test.
```

**E-4 — réalignement du test de règle de la projection d'observation r7, 2026-12-09 :**

Après les corrections de la projection opérateur, le mainteneur a confirmé
Pyright **0/0/0** et Ruff `All checks passed!` sur les deux candidats.
Les 23 tests ciblés de contexte et de règles donnent 21 réussites et deux
échecs, tous deux dans le test de règle de
`specialist_capability_growth_observation_projection_0285.py`.

Les deux attentes obsolètes ont été corrigées dans `6698f070` :
- les chemins d'architecture, DOT, manifeste et changelog suivent désormais
  leurs emplacements réels sous `doc/history/` ;
- le test d'installation vérifie désormais la phrase actuelle du guide
  (`L'installation est séparée en deux opérations et deux scripts.`),
  plutôt qu'un ancien intitulé qui n'existe plus.

Aucune assertion de comportement n'est supprimée ; aucun document n'est
déplacé, dupliqué ou modifié. Le test continue de vérifier la présence des
livrables et la revue du guide d'installation du bundle. Les quatre tests
ciblés doivent être relancés localement après récupération pour confirmer
la correction.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: correction des références d'archive et de l'attente
                  documentaire devenue obsolète ; le test vérifie la
                  formulation réellement publiée dans le guide et conserve
                  les assertions sur les livrables et les frontières d'autorité.
```


**E-4 — validation locale finale des projections opérateur et observation, 2026-12-09 :**

Après synchronisation du commit `a169b890`, le mainteneur confirme que les
quatre tests ciblés des projections opérateur et observation réussissent :
**23 passed in 0.51s**. Les deux références documentaires et l'attente sur
le guide d'installation corrigées dans `6698f070` sont donc validées
localement.

Les contrôles statiques précédemment communiqués sur les deux modules sont
également propres : Pyright **0 erreur, 0 avertissement, 0 information** et
Ruff `All checks passed!`. La projection d'observation n'avait pas présenté
de diagnostic dans la mesure initiale ; la projection opérateur a été
corrigée dans `7f590fd9` puis vérifiée sans diagnostic.

**E-4 est clôturée** pour le périmètre retenu. Cette clôture signifie que les
unités ciblées et leurs tests associés ont été vérifiés selon les résultats
locaux communiqués ; elle ne prétend pas constituer une nouvelle mesure
globale Pyright/Ruff ni une validation de tous les modules du dépôt.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: validation locale finale confirmée des quatre tests ciblés
                  (23 réussites), avec Pyright et Ruff propres sur les deux
                  derniers modules ; les références archivées ont été
                  corrigées sans suppression d'assertions.
```


### G4.3.3-E-5 — nouvelle mesure globale après les lots ciblés

Les unités ciblées A à D et E-1 à E-4 ont été clôturées sur la base des
résultats locaux communiqués par le mainteneur. Elles ne démontrent pas à elles
seules la réduction globale de la dette : plusieurs candidats de l'ancien
inventaire se sont révélés déjà propres, et les corrections des unités
sélectionnées doivent maintenant être mesurées sur l'ensemble courant.

**Aucune nouvelle correction n'est autorisée avant cette mesure.** La baseline
G4.3.0 (1 432 erreurs et un avertissement Pyright, 1 791 fichiers analysés)
reste un point historique de comparaison, pas un état courant présumé.
L'ancienne mesure Ruff de E-1 est également historique et ne doit pas être
comparée à une exécution utilisant une version ou un périmètre différents.

Le mainteneur doit exécuter depuis la racine du dépôt, sur le HEAD actualisé :

```bash
git pull --ff-only
git rev-parse --short HEAD
pyright --version
pyright --outputjson > /tmp/autodoc-pyright-current.json 2> /tmp/autodoc-pyright-current.stderr
ruff --version
ruff check . --output-format=json > /tmp/autodoc-ruff-current.json
```

Les deux commandes d'analyse peuvent retourner un code de sortie non nul
lorsqu'elles trouvent des diagnostics ; les fichiers JSON doivent néanmoins
être conservés. Les sorties stderr Pyright doivent être signalées si le fichier
correspondant n'est pas vide. Les artefacts sont placés sous `/tmp` pour ne
pas toucher aux fichiers locaux non suivis déjà présents dans le dépôt.

À communiquer pour Pyright : version, nombre de fichiers analysés, erreurs,
avertissements, informations, fichiers avec diagnostics, distribution par
règle et par racine (`src/`, `tests/`, `tools/`, `templates/`, autres),
ainsi que le contenu éventuel de stderr.

À communiquer pour Ruff : version, nombre total de diagnostics, distribution
par règle et par racine, en distinguant les diagnostics de production, tests,
outils et templates. Ne pas appliquer `--fix` pendant cette mesure.

La comparaison devra être faite à version et périmètre constants lorsque cela
est possible. Tout changement de version, d'exclusions ou de périmètre sera
explicitement signalé ; aucun chiffre ne sera présenté comme une réduction
comparable si ces paramètres diffèrent. L'artefact brut pourra être fourni
ensuite pour cartographier les reliquats par fichier, règle et cause racine.

Critères de sortie :
- nouvelle baseline globale reproductible enregistrée ;
- delta avec G4.3.0 et les mesures intermédiaires interprété sans assimiler
  les changements de périmètre à des corrections ;
- reliquat regroupé par cause et frontière architecturale ;
- proposition du prochain lot construite à partir des diagnostics actuels,
  sans sélection sur le seul volume ;
- aucune configuration Ruff/Pyright, règle d'exclusion ou CI ajoutée sans
  décision explicite du mainteneur.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: étape de mesure et de cartographie uniquement ; aucune
                  modification du code, des règles, de la configuration
                  d'analyse ou de la CI.
```


**G4.3.3-E-5 — baseline globale confirmée, 2026-12-09 :**

Le mainteneur confirme que le fichier
`/tmp/autodoc-pyright-current.stderr` est vide. Les métadonnées de la
mesure sont donc complètes :

- HEAD : `95986243` ;
- Pyright : `1.1.414` ;
- Ruff : `0.17.6` ;
- périmètre : dépôt complet, 1 808 fichiers analysés par Pyright ;
- aucun `--fix` appliqué.

**Résultats Pyright :**
- 1 134 erreurs, 1 avertissement, 0 information ;
- 309 fichiers comportent des diagnostics ;
- règles dominantes : `reportArgumentType` (671),
  `reportAttributeAccessIssue` (164), `reportIndexIssue` (144),
  `reportReturnType` (33), `reportOptionalMemberAccess` (29) ;
- répartition par racine : `tests/` 837 erreurs, `src/` 190 erreurs
  et 1 avertissement, `tools/` 81 erreurs, `typings/` 17 erreurs,
  `templates/` 9 erreurs.

**Résultats Ruff :**
- 2 756 diagnostics sur 1 265 fichiers ;
- règles dominantes : `I001` (1 183), `RUF100` (299),
  `UP035` (264), `TRY004` (171), `EXE001` (129),
  `F401` (89), `B009` (80), `UP022` (76),
  `BLE001` (72) et `UP037` (65) ;
- répartition par racine : `tools/` 944, `src/` 898,
  `tests/` 824, `templates/` 72, `typings/` 10,
  racine 8 ;
- applicabilité des corrections : 2 118 `safe`, 174 `unsafe`,
  14 `displayonly`, 450 sans correctif proposé.

**Comparaison avec E-1 :**
- Pyright passe de 1 178 à 1 134 erreurs, soit 44 erreurs de moins
  (environ 3,7 %), avec un avertissement inchangé et 1 808 fichiers
  analysés dans la mesure actuelle. La version actuelle est connue
  (`1.1.414`) ; la comparabilité dépend de la version E-1.
- Ruff passe de 2 764 à 2 756 diagnostics et de 1 269 à 1 265 fichiers
  concernés. La variation est faible (8 diagnostics, environ 0,3 %).
  La version E-1 n'étant pas documentée dans les éléments disponibles,
  cette comparaison reste indicative et ne démontre pas à elle seule
  une réduction comparable.

La baseline E-5 est clôturée comme photographie reproductible du dépôt
au HEAD indiqué. Elle ne signifie pas que le dépôt est conforme ni que
tous les diagnostics sont des défauts de production : les tests représentent
la majorité des erreurs Pyright et les outils la majorité des diagnostics
Ruff.

**Étape suivante proposée — E-6 : cartographie des diagnostics de production.**
Avant toute correction, isoler les diagnostics actuels de `src/` et les
regrouper par fichier, règle et cause probable. La priorité sera donnée aux
contrats de types de production et aux règles qui protègent les frontières
MissiPy ; les diagnostics d'import/style répétitifs seront traités séparément
pour éviter qu'un grand volume de changements mécaniques masque les corrections
de contrat. Les diagnostics de tests, outils et templates ne seront pas
mélangés à ce premier lot de production.

Aucune modification de configuration, exclusion, CI ou code n'est incluse
dans la clôture E-5. Le prochain lot doit commencer par une cartographie
précise et une mesure ciblée des fichiers candidats, puis être soumis à
validation avant correction.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: baseline E-5 confirmée par les versions, le HEAD et stderr
                  vide communiqués par le mainteneur ; photographie globale
                  enregistrée sans correction ni modification de configuration.
```


### G4.3.3-E-6 — cartographie des diagnostics de production

Objectif : isoler le reliquat de `src/` à partir des artefacts E-5, sans
relancer une analyse différente ni modifier le code. E-6 est une étape
d'inventaire et de qualification ; elle ne corrige aucun diagnostic.

Artefacts de référence :
- `/tmp/autodoc-pyright-current.json` ;
- `/tmp/autodoc-ruff-current.json` ;
- HEAD de mesure : `95986243` ;
- Pyright `1.1.414`, Ruff `0.17.6`.

Le mainteneur doit joindre à la conversation les deux JSON bruts de E-5
(`autodoc-pyright-current.json` et `autodoc-ruff-current.json`). Ne pas
reconstituer les diagnostics depuis les seuls totaux : la cartographie doit
conserver les messages, règles, fichiers et positions d'origine.

Travail de cartographie :
1. filtrer strictement les chemins sous `src/` pour chaque outil ;
2. établir les totaux et distributions par règle et par fichier ;
3. pour Pyright, regrouper les diagnostics par famille de contrat :
   arguments/appels, attributs et protocoles, indexation/collections,
   retours, valeurs optionnelles, imports/dépendances et autres ;
4. pour Ruff, distinguer les règles de correction mécanique (imports,
   modernisation syntaxique, annotations inutilisées) des règles de robustesse,
   d'API et de contrôle de flux ;
5. rapprocher les diagnostics qui touchent un même fichier ou une même
   frontière sans supposer qu'ils ont une cause commune ;
6. proposer un premier lot restreint, avec fichiers concernés, risque,
   justification architecturale et validations ciblées attendues.

Priorité de lecture : contrats et frontières de production MissiPy, Scheduler,
EventBus, cellules et projections. Les diagnostics de tests, outils, templates
et typings hors production restent hors du périmètre E-6. Aucun changement de
configuration, exclusion, CI, type public ou comportement d'exécution n'est
autorisé au titre de cette cartographie.

Critères de sortie :
- inventaire `src/` exhaustif et traçable aux JSON E-5 ;
- causes probables séparées des faits observés ;
- candidats classés par cohérence de contrat et risque, pas par volume seul ;
- premier lot proposé mais non appliqué avant validation du mainteneur.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: cartographie de diagnostics existants uniquement ; aucun
                  changement de code ou de politique d'analyse.
```


### G4.3.3-E-6 — cartographie de production terminée

Cartographie établie à partir des deux artefacts E-5 déjà fournis et conservés
dans la bibliothèque de la conversation. Aucune nouvelle mesure ni aucun
réenvoi n'est requis.

Référence de mesure : HEAD `95986243`, Pyright `1.1.414`, Ruff `0.17.6`.

#### Pyright — périmètre `src/`

- 191 diagnostics : 190 erreurs et 1 avertissement ;
- 74 fichiers concernés ;
- répartition par règle :
  - `reportArgumentType` : 129 ;
  - `reportReturnType` : 28 ;
  - `reportAttributeAccessIssue` : 23 ;
  - `reportOptionalMemberAccess` : 4 ;
  - `reportGeneralTypeIssues` : 3 ;
  - `reportOperatorIssue` : 2 ;
  - `reportAssignmentType` : 1 ;
  - `reportInvalidTypeVarUse` : 1 avertissement.

Les familles dominantes sont donc les frontières d'arguments (129), les
contrats de retour (28) et les accès à des attributs insuffisamment typés (23).
Elles demandent une lecture sémantique ; elles ne justifient pas un élargissement
général des types vers `Any` ou `object`.

#### Ruff — périmètre `src/`

- 898 diagnostics ;
- règles dominantes :
  - `I001` : 289 ;
  - `UP035` : 133 ;
  - `TRY004` : 82 ;
  - `UP037` : 65 ;
  - `BLE001` : 55 ;
  - `F401` : 52 ;
  - `B009` : 34 ;
  - `RUF022` : 31 ;
  - `SIM102` : 21 ;
  - `ISC004` : 18.

La majorité des occurrences les plus fréquentes relève de la mise en forme
des imports et de la modernisation syntaxique. En revanche, `BLE001`,
`TRY004` et les diagnostics de gestion d'exceptions ne doivent pas être
traités comme des changements purement cosmétiques. Le volume Ruff ne doit
donc pas piloter seul l'ordre des lots.

#### Candidat prioritaire E-7

Premier lot proposé : `src/context/scheduler_handler_execution_sql_authority_0287.py`.

Constats croisés dans les artefacts E-5 :
- 7 diagnostics Pyright, tous `reportArgumentType`, concentrés sur les
  conversions numériques de valeurs lues depuis les lignes SQL ;
- 5 diagnostics Ruff : 1 `I001`, 3 `BLE001` et 1 `S110` ;
- les diagnostics Ruff d'exceptions concernent les chemins d'annulation et
  de rollback, dont un `try/except/pass` silencieux.

Justification : ce module porte la persistance SQL atomique de la fin d'un
handler Scheduler. Le lot permet d'examiner ensemble le typage des données
issues de la frontière DB-API et la sémantique des erreurs/rollback, sans
modifier l'autorité du Scheduler ni introduire un mécanisme parallèle.

Risque et garde-fous :
- ne pas remplacer les valeurs SQL par des conversions permissives ou des
  assertions de type ;
- préserver l'atomicité, le rollback, les collisions de reçu et les erreurs
  métier explicites ;
- ne pas masquer une erreur de rollback par un `pass` sans décision explicite
  sur la propagation et le chaînage ;
- conserver le contrat DB-API et les deux styles de paramètres déjà supportés.

E-7 devra examiner ce seul module, ses appelants immédiats et ses tests
contractuels pertinents. Les modifications seront limitées aux contrats
nécessaires ; aucune correction automatique globale Ruff n'est autorisée.
Aucun code n'est modifié par E-6 : ce candidat reste soumis à validation avant
l'ouverture du lot de correction.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: E-6 établit une cartographie et propose un lot ; aucune
                  modification du code ou de la politique d'analyse.

#### E-7 — correction de l'autorité SQL de fin de handler (clôturé)

Le mainteneur a validé l'ouverture du lot E-7. La correction est limitée au
module `src/context/scheduler_handler_execution_sql_authority_0287.py` et à
son test comportemental existant.

Modifications publiées sur `docs/unification-027x` :
- Les colonnes SQL utilisées comme entiers (`reserved`, `amount`,
  `state_version` et `task_state_version`) passent par un contrôle explicite
  qui n'accepte que les valeurs Python `int`, en excluant `bool`. Aucune
  coercition de chaîne, valeur flottante ou objet arbitraire n'est effectuée.
- Les exceptions DB-API restent interceptées aux frontières de transaction :
  les hiérarchies concrètes diffèrent selon les pilotes. Les trois exceptions
  larges sont bornées et justifiées localement par `BLE001`, sans changer le
  contrat des pilotes.
- Le rollback n'ignore plus ses propres échecs. Si le rollback échoue, une
  `SchedulerHandlerExecutionSqlAuthorityError` indique que l'état
  transactionnel est indéterminé et chaîne un `ExceptionGroup` contenant
  l'erreur primaire et l'erreur de rollback.
- Les tests ciblés couvrent le rejet de valeurs SQL non entières et la
  conservation des deux erreurs lorsque commit et rollback échouent.

Preuves et limites :
- Code publié : commits `985169b8`, `8d1b18d0` puis `7a7aa8ae` (alignement final des imports Ruff).
- Tests ajoutés : commit `3aeb1394`.
- Dossier de traçabilité : `patch/0297-e7-sql-authority-rollback/` (README, métadonnées et diff).
- Validation locale du mainteneur : les deux fichiers de tests ciblés passent
  (`6 passed in 0.21s`) ; Pyright rapporte zéro erreur et zéro avertissement ;
  Ruff confirme `All checks passed!`.
- Le premier échec du test de règle provenait de deux chemins documentaires
  historiques déplacés ; le test a été corrigé pour suivre `doc/history/`.
- L'atomicité, le rejeu idempotent, les collisions de reçu, les styles
  `qmark`/`format` et l'autorité exclusive du Scheduler restent inchangés.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: E-7 validé localement ; six tests ciblés passent, Pyright
                  et Ruff sont propres sur le module de production.
```

```


#### Clôture E-7 — autorité SQL de fin de handler

Validation du mainteneur reçue après récupération du commit `ef3c0afc` :
- les deux fichiers de tests ciblés passent : `6 passed in 0.21s` ;
- Pyright sur le module : `0 errors, 0 warnings, 0 informations` ;
- Ruff sur le module : `All checks passed!` ;
- le premier échec du test de règle était uniquement dû à deux chemins
  documentaires historiques déplacés ; le test a été corrigé et les six tests
  passent désormais.
E-7 est clôturé. Aucun test local n'est revendiqué au-delà de ces résultats
explicitement fournis par le mainteneur.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: E-7 validé localement ; six tests ciblés passent, Pyright
                  et Ruff sont propres sur le module de production.
```

#### E-8 — candidat proposé : autorité SQL des révisions de contexte

Le croisement des mesures E-5 conservées avec la cartographie E-6 identifie
`src/context/context_revision_sql_authority_0287.py` et son test
`tests/context/test_context_revision_sql_authority_0287.py` comme prochain lot
cohérent. Le candidat couvre les erreurs de typage aux frontières de
désérialisation SQL et le contrat du connecteur DB-API, plutôt qu'une simple
réduction cosmétique.

Diagnostics de la baseline E-5 :
- source : cinq erreurs Pyright — compatibilité du protocole de connexion
  DB-API et conversion de chaînes vers les types littéraux
  `ContextMembershipState`, `ContextRevisionStatus`,
  `ContextSignificance` et `VectorProjectionState` ;
- test comportemental : trois erreurs Pyright — deux helpers de fixtures
  exposent des paramètres `str` trop larges pour les états littéraux et le
  même désaccord de protocole entre `sqlite3.Connection` et `_Connection` ;
- Ruff source : un `I001` sur l'ordre des imports ;
- Ruff ne signale pas le test comportemental.

Portée proposée :
- typer explicitement les validateurs/conversions de valeurs externes vers les
  unions littérales, en rejetant les valeurs inconnues ;
- résoudre proprement la compatibilité DB-API/SQLite sans `Any`, cast
  aveugle ou affaiblissement du protocole ;
- corriger les annotations des helpers de tests avec les types littéraux
  réels ;
- conserver le stockage relationnel SQL comme autorité, les vecteurs hors SQL,
  Qdrant comme projection/recall uniquement, et l'absence d'appel OpenVINO,
  Scheduler ou ControlProxy dans ce module ;
- conserver les tests de DAG multi-parent, rejeu idempotent, collisions,
  métadonnées de projection et pont de compatibilité v1.

#### E-8 — correction ciblée engagée

Le mainteneur a validé l'ouverture de E-8. Les premiers changements sont
publiés sur `docs/unification-027x` :
- les valeurs SQL désérialisées vers les quatre unions `Literal` passent par
  des prédicats `TypeGuard` dédiés ; une valeur inconnue ou d'un type inattendu
  est rejetée explicitement avant la construction du modèle ;
- le protocole de curseur DB-API accepte désormais les paramètres sous la
  forme `Iterable[object] | Mapping[str, object]`, compatible avec la
  signature d'exécution SQLite et les tuples transmis par le store ;
- les fixtures de tests utilisent les alias `ContextMembershipState` et
  `ContextSignificance`, au lieu d'annotations `str` trop larges ;
- l'ordre des imports du module de production a été réorganisé pour traiter
  le diagnostic Ruff `I001`.

Commits publiés :
- source : `bc349defb7cb6d1fbb29f44dadc793555cb6d095`, puis
  harmonisation du format : `6847f5ba4c6c2f4d0836c73130b879be7b7802e7` ;
- annotations de test : `a75ffec89aafc574edeb7674dc4f607ab6b09efa`, puis
  ordre des imports : `0862ea56246d44b6e44f2b7d07f5fe180e29c101`.

Aucun comportement d'orchestration n'est ajouté. SQL reste l'autorité des
identités, révisions et relations ; Qdrant reste une projection/recall, les
vecteurs ne sont pas stockés en SQL, et ce module n'appelle ni Scheduler,
ni ControlProxy, ni OpenVINO.

Validation locale encore requise :
- tests comportementaux du module et éventuels tests de règle associés ;
- Pyright sur le module et son test ;
- Ruff sur le module et son test.

Les résultats ne sont pas présumés : le mainteneur doit les communiquer après
récupération des commits. Si le protocole DB-API reste incompatible, corriger
la signature au plus près de la frontière sans introduire `Any`, cast
aveugle ou relâchement du contrat.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: premières corrections de désérialisation Literal, protocole
                  DB-API/SQLite et annotations de fixtures publiées ; validation
                  locale Pyright, Ruff et tests attendue.
```




#### Clôture E-8 — autorité SQL des révisions de contexte

Validation locale finale du mainteneur après récupération du commit
`940f15e6` :
- tests ciblés comportementaux et règles : `12 passed in 0.22s` ;
- Pyright sur le module et son test : `0 errors, 0 warnings, 0 informations` ;
- Ruff sur le module et son test : `All checks passed!`.

Les deux défauts révélés par la première validation sont résolus : le
protocole accepte le curseur SQLite concret sans affaiblissement en `Any`,
et le test de règle pointe vers les documents réellement conservés dans
`doc/history/`. E-8 est clôturé sur la base de ces résultats explicitement
communiqués par le mainteneur.

Les garanties de périmètre restent inchangées : SQL est l'autorité durable,
Qdrant une projection/recall, les vecteurs ne sont pas stockés en SQL et le
module n'appelle ni Scheduler, ni ControlProxy, ni OpenVINO.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: E-8 validé localement ; douze tests ciblés passent,
                  Pyright et Ruff sont propres sur les deux fichiers.
```

#### E-8 — ajustements après première validation locale

La première validation du mainteneur après récupération de `b05f8b0d` a
confirmé que Ruff était propre et que les neuf tests comportementaux/règles
non concernés par les chemins documentaires passaient. Elle a révélé deux
points restant à corriger :

- Pyright signalait encore le retour de `sqlite3.Connection.cursor()` face
  au protocole `_Connection`, à deux sites (store de production et fixture).
  Le contrat de retour du protocole accepte désormais explicitement
  `sqlite3.Cursor` en plus du curseur DB-API structurel, sans `Any` ni cast.
- Trois tests de règle utilisaient des chemins documentaires antérieurs à la
  consolidation de `doc/`. Les références ont été alignées sur les
  emplacements réellement suivis : `doc/history/legacy-root/`,
  `doc/history/architecture/` et `doc/history/manifests/`. Le rapport
  conservé à la racine reste inchangé.

Commits correctifs publiés :
- protocole SQLite : `5752370ff30dc9099b6e7794414608976386be8f` ;
- chemins du test de règle : `344298b4668f87a1ac91f24aa59a9f1ce63326dd`.

Ces corrections ne sont pas encore considérées comme validées. Le mainteneur
doit relancer les tests ciblés, Pyright et Ruff après récupération de ces deux
commits. E-8 reste ouvert jusqu'à confirmation des résultats.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: correction des deux causes démontrées par la première
                  validation locale ; revalidation locale encore attendue.
```


#### E-9 — lot proposé et ouvert : admission pure des tâches Scheduler

Après clôture E-8, le candidat suivant retenu dans la cartographie E-6 est
`src/kernel/scheduler_task_admission.py`, avec son test comportemental
`tests/kernel/test_scheduler_task_admission_0287_r16_r30.py` et son test de
règle associé.

Justification du choix :
- le module porte une décision pure d'admission : budgets, échéances,
  backoff, équité, disponibilité des ressources et pression matérielle ;
- il ne lance aucun handler et ne devient pas une autorité d'orchestration ;
  le Scheduler vivant reste seul responsable d'appliquer le plan ;
- les diagnostics de la baseline E-5 sont circonscrits à deux erreurs
  Pyright autour de la conversion d'une valeur externe potentiellement
  optionnelle en flottant, et quatre diagnostics Ruff : imports (`I001`),
  conversion UTC (`FURB162`) et deux usages de `timezone.utc` (`UP017`).

Portée E-9 :
- rétrécir explicitement la valeur `object` lue depuis `CellState.load`
  avant conversion numérique, en préservant le rejet des booléens, des
  valeurs non numériques, des valeurs non finies et des pressions hors
  intervalle ;
- traiter les trois familles Ruff localement, sans appliquer de correction
  automatique globale ni modifier les règles du projet ;
- vérifier les tests comportementaux et la règle documentaire existants,
  en corrigeant leurs chemins historiques si nécessaire ;
- préserver la séparation stricte entre signal de pression matérielle et
  capacité de ressource : les cellules matérielles ajustent seulement la
  priorité, elles ne créent ni ne réduisent la capacité ;
- ne pas introduire d'appel EventBus, d'exécution de handler, de transport,
  de mutation de tâche ou de persistance dans ce planificateur pur.

Aucun changement de code n'est encore revendiqué au titre de E-9 dans cette
section. Les corrections seront limitées aux diagnostics démontrés et
validées localement avant clôture.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: lot E-9 ouvert sur un contrat Scheduler pur ; corrections
                  typées et Ruff ciblées, sans changement d'autorité ni d'effet.
```


#### E-9 — corrections ciblées publiées, validation locale attendue

Première passe de correction publiée sur la branche unique :
- la valeur `CellState.load[*].value`, de type externe `object`, est
  désormais réduite explicitement à `int | float | str` avant conversion ;
  les booléens et valeurs d'autres types sont ignorés, les chaînes numériques
  restent compatibles, et les contrôles de finitude et d'intervalle
  `[0, 100]` restent en place ;
- les imports ont été réorganisés et les accès UTC utilisent `datetime.UTC`
  plutôt que `timezone.utc` ;
- le helper de test accepte désormais la valeur externe `object`, et un test
  paramétré vérifie que les valeurs numériques sont interprétées tandis que
  `bool` n'est pas assimilé à un nombre ;
- le test de règle pointe vers les documents sous
  `doc/history/architecture/` et `doc/history/code-rules/`.

Commits :
- source : `1ff54f5dacae750a204761bfefdcb5f067faf802` ;
- test comportemental : `fea139b847a5092f4e7162a55a39b9266269d6b2` ;
- test de règle : `bbad8bd834888ecaaab7e198a8929ff62009acfe`.

La baseline E-5 signalait également un diagnostic `FURB162`. La forme
actuelle de `_parse_utc` ne contient plus le remplacement de suffixe Z
signalé dans cette mesure ; il ne faut pas réintroduire de modification
cosmétique si Ruff ne reproduit plus ce diagnostic. La validation locale
doit déterminer les diagnostics encore présents sur la version courante.

E-9 reste ouvert jusqu'à réception des résultats du mainteneur :
- tests comportemental et de règle ;
- Pyright sur le module et son test ;
- Ruff sur le module et son test.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: correction de la frontière numérique CellState et des
                  diagnostics Ruff encore applicables ; validation locale requise.
```


#### E-9 — ajustements après première validation locale

La première validation du mainteneur après récupération de `a81a3e81`
confirme les treize tests ciblés et Pyright sans diagnostic. Elle révèle
quatre diagnostics Ruff, désormais corrigés :

- les blocs d'import du module et du test ont été remis dans l'ordre attendu
  par Ruff ;
- `_parse_utc` transmet désormais directement l'horodatage ISO 8601 avec
  suffixe `Z` à `datetime.fromisoformat`. Le contrôle préalable exige
  toujours un horodatage textuel UTC se terminant par `Z`, puis le résultat
  est normalisé en `UTC` ;
- la lecture du fichier source dans le test de frontière est maintenant
  effectuée dans un gestionnaire de contexte.

Commits correctifs publiés :
- module : `4ca0d597bf97a323c7656c68dd037639d4fe7f56` ;
- test : `904d9021ddc6430a3d6417e6d5491593f1bd9a37`.

Ces changements ne modifient ni les règles de validation de pression, ni
l'admission pure, ni la séparation entre signal matériel et capacité de
ressource. Le Scheduler reste seul responsable d'appliquer les décisions.
La revalidation locale des tests, Pyright et Ruff est encore requise ;
E-9 reste ouvert jusqu'à réception de ces résultats.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: quatre diagnostics Ruff révélés par la première validation
                  locale corrigés sans changement d'autorité ni d'effet ;
                  revalidation locale attendue.
```


#### E-9 — second ajustement Ruff après revalidation

La revalidation après le premier correctif a confirmé les treize tests et
Pyright propre. Ruff a conservé deux diagnostics `I001` : les imports
standards directs devaient précéder les imports standards `from ...`, et
`pytest` devait précéder l'import `from dataclasses` dans le test.
L'ordre a été corrigé dans les deux fichiers, sans changement fonctionnel.

Commits :
- module : `06f0be84e38c808b7094d1bcf4e086583dc486f4` ;
- test : `48557f072245cd8fa77b48a4e122abd52ad241a8`.

E-9 reste ouvert jusqu'à confirmation locale de Ruff et à la revalidation
finale des trois contrôles.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: deux diagnostics I001 résiduels corrigés selon l'ordre
                  isort ; validation locale finale encore attendue.
```


#### E-9 — troisième ajustement Ruff après revalidation

La validation après le commit `081be33b` confirme de nouveau les treize tests
et Pyright sans diagnostic, mais Ruff reproduit les deux diagnostics `I001`.
La correction précédente avait mal interprété l'ordre attendu : dans le bloc
standard, isort trie les modules par nom (y compris les imports directs et
les imports `from`), et les imports tiers suivent les imports standards.

Les deux blocs ont été réorganisés en conséquence :
- le module de production place `collections`, `dataclasses`, `datetime`,
  `enum`, puis `hashlib`, `math` et `re` ;
- le test place `dataclasses` avant l'import tiers `pytest`.

Commits correctifs :
- module : `02644465567483b157a0858b193c74252ab91347` ;
- test : `e7bfb3257770568df3b350682373c29b30d48c27`.

Aucun comportement ni contrat métier n'a été modifié. E-9 reste ouvert dans
l'attente d'une nouvelle validation locale complète.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: deux I001 reproduits après la précédente correction ; ordre
                  isort révisé en triant les modules standards par nom ;
                  revalidation locale finale attendue.
```


#### E-9 — quatrième ajustement Ruff après revalidation

La revalidation après le troisième ajustement confirme toujours les treize
tests et Pyright sans diagnostic. Les deux diagnostics `I001` précisent que
Ruff attend les imports directs avant les imports `from` dans le groupe
standard. Le test doit également conserver les imports tiers et standards
dans un même groupe, sans ligne vide intermédiaire.

Les blocs ont été alignés sur l'aperçu de correction Ruff :
- module : `hashlib`, `math`, `re`, puis les imports standards `from ...` ;
- test : `import pytest`, puis `from dataclasses import replace`, sans
  séparation artificielle entre ces deux imports.

Commits :
- module : `5d03290a0a6a3fc993bd5090cfb50fb96f66a7ae` ;
- test : `45033aeff6827f977f87936e8035e662a841c349`.

Aucun comportement fonctionnel n'a été changé. E-9 reste ouvert jusqu'à la
validation locale finale des tests, Pyright et Ruff.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: ordre exact des imports réappliqué selon les aperçus I001 ;
                  revalidation locale finale attendue.
```


#### E-9 — ajustement Ruff guidé par le diff exact

La validation après le commit `e321e7d4` confirme les treize tests et
Pyright sans diagnostic. Ruff conserve deux `I001`. Cette fois, son diff
complet a été utilisé directement :
- le test place `from dataclasses import replace` avant l'import tiers
  `pytest`, avec une ligne vide entre les groupes ;
- le bloc du module de production ne demandait plus de réordonnancement,
  mais uniquement la suppression d'une ligne vide supplémentaire avant
  `_TYPED_REF_RE` ;
- le test demandait également la suppression de la ligne vide superflue
  avant `NOW`.

Les deux fichiers ont été corrigés exactement selon ce diff, sans changement
fonctionnel. Les tentatives précédentes avaient mal interprété les indications
résumées de Ruff ; le diff complet constitue désormais la référence.

Commits :
- module : `278df6de2a6d75c53ba57df6f89248df3dda563e` ;
- test : `4362e9845c4e58dc3ed351db82130b306dc90429`.

E-9 reste ouvert jusqu'à la validation locale finale des tests, Pyright et
Ruff après récupération de ces commits.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: correction des deux I001 selon le diff exact de Ruff ;
                  revalidation locale finale attendue.
```


#### Clôture E-9 — admission pure des tâches Scheduler

Validation locale finale communiquée par le mainteneur après récupération du
commit `c07dfa86` :
- tests comportementaux et test de règle : `13 passed in 0.16s` ;
- Pyright sur le module et son test : `0 errors, 0 warnings, 0 informations` ;
- Ruff sur le module et son test : `All checks passed!`.

Les corrections de frontière numérique `CellState.load`, de parsing UTC et
d'hygiène des imports sont validées. La pression matérielle n'altère que la
priorité, jamais la capacité des ressources. Le module reste un planificateur
pur : aucun handler, EventBus, transport, mutation de tâche ou persistance ;
le Scheduler demeure seul responsable d'appliquer les décisions.
E-9 est clôturé sur la base de cette validation locale explicite.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: E-9 validé localement ; treize tests passent, Pyright et
                  Ruff sont propres sur les fichiers ciblés.
```

#### E-10 — candidat proposé et ouvert : typage de l'intégration Cell Lens Scheduler

Le candidat suivant issu de la cartographie E-6 est
`src/context/autonomous_scheduler_cell_lens_0289.py`, avec son test
`tests/context/test_autonomous_scheduler_cell_lens_0289.py`.

Justification mesurée dans la baseline Pyright E-5 : trois diagnostics
`reportArgumentType` dans le constructeur de `AutonomousSchedulerCellLens0289` :
- le champ `event_bus: object` du protocole Scheduler ne satisfait pas le
  port `EventBusSubscriber` du pont Cell Lens ;
- le même champ `object` ne satisfait pas le type EventBus attendu par
  l'observateur Linux ;
- le champ `hardware_collector: object` ne satisfait pas le type
  `LinuxHardwareCollector | None` attendu par cet observateur.

Portée proposée :
- remplacer les champs `object` trop larges par les contrats structurels
  exacts réellement requis par les deux consommateurs, ou par les types
  concrets déjà exposés par Scheduler lorsque cela évite une duplication ;
- conserver les contrôles runtime de compatibilité qui protègent la frontière
  d'intégration, sans leur substituer des casts aveugles ;
- retirer du protocole les attributs inutilisés ou les typer seulement si
  leur usage réel le justifie ;
- préserver l'observation strictement passive du même EventBus canonique,
  sans créer de bus, manager ou autorité de cycle de vie supplémentaire ;
- conserver la collecte matérielle et processus, l'ordre de démarrage/arrêt,
  les journaux cellules/transport et les tests request/reply existants.

Aucun changement de code n'est engagé au titre de E-10 à ce stade. Le lot
commencera par vérifier les signatures exactes des deux consommateurs et les
tests existants, puis les corrections seront limitées aux diagnostics
reproduits. Validation locale ciblée des tests, Pyright et Ruff requise avant
clôture.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: candidat E-10 choisi sur trois erreurs Pyright mesurées à
                  une frontière d'intégration ; contrat EventBus canonique
                  et observation passive à préserver.
```


#### E-10 — première correction de frontière publiée

Le protocole local `_SchedulerObservationPort` dans
`src/context/autonomous_scheduler_cell_lens_0289.py` n'expose plus des
`object` génériques :
- `event_bus` est typé avec l'`EventBus` canonique, compatible à la fois
  avec le contrat structurel `EventBusSubscriber` du pont et avec le type
  concret requis par `CellLensLinuxRuntimeObserver` ;
- `hardware_collector` est typé `LinuxHardwareCollector | None`, comme
  l'API du Scheduler et le constructeur de l'observateur ;
- `registry` a été retiré du protocole, car l'intégration Cell Lens ne le lit
  ni ne l'utilise.

Les gardes runtime `subscribe()`, `publish()`, `collect()` et
`to_cell_states()` sont conservées. Aucun cast, bus secondaire, changement de
cycle de vie ou changement de comportement n'a été introduit.

Commit source : `9d100959daf11977ff2c468f82e4a502df3dc1d6`.

E-10 reste ouvert jusqu'à la validation locale ciblée des deux tests
Cell Lens, de Pyright et de Ruff.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: frontière EventBus/collecteur matériel désormais typée ;
                  revalidation locale ciblée en attente.
```


#### E-10 — ajustements après première validation locale

La première validation locale après récupération de `b29ca399` confirme
Pyright sans diagnostic, mais révèle un défaut dans le test d'intégration et
cinq diagnostics Ruff :
- le test attendait un fichier de transport contenant les publications
  `CellState`. Or le pont sépare volontairement les cellules de données des
  arêtes de transport : les publications `CELL_MESSAGE` portant un
  `CellState` n'écrivent pas dans le journal transport. Le test vérifie
  désormais explicitement que ce journal n'est pas créé par ces seules
  publications ; le test request/reply existant reste responsable de vérifier
  les deux arêtes et leurs identifiants de corrélation ;
- les imports ont été réordonnés selon le groupe attendu par Ruff ;
- les trois captures larges d'exception du cycle de vie portent maintenant
  une justification locale : l'échec de démarrage déclenche le nettoyage
  partiel, et chaque étape d'arrêt est tentée même si l'étape précédente
  échoue. Les erreurs restent enregistrées dans `self.errors`.

Commits correctifs publiés :
- intégration et captures de cycle de vie : `69d73cc3` ;
- test de séparation cellules/transport : `8afe2063`.

La revalidation locale des tests, Pyright et Ruff est requise. E-10 reste
ouvert ; aucun résultat n'est présumé.

```text
code_rule_review: in_progress
code_rule_update_required: false
code_rule_reason: correction du test selon la sémantique existante du pont
                  (CellState n'est pas une arête de transport), imports et
                  captures d'exception de cycle de vie justifiées ;
                  revalidation locale requise.
```


#### Clôture E-10 — typage de l'intégration Cell Lens Scheduler

Validation locale finale communiquée par le mainteneur après récupération du
commit `c21a6e96` :
- tests ciblés : `2 passed in 0.19s` ;
- Pyright sur le module et son test : `0 errors, 0 warnings, 0 informations` ;
- Ruff sur le module et son test : `All checks passed!`.

La frontière locale du Scheduler expose maintenant le type EventBus canonique
et le type réel du collecteur matériel. Les publications de données
`CellState` restent distinctes des arêtes du journal transport ; le test
request/reply vérifie les arêtes et leurs corrélations. Les erreurs de cycle
de vie sont enregistrées tout en permettant le nettoyage des deux ressources.
E-10 est clôturé sur la base de cette validation locale explicite.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: E-10 validé localement ; deux tests passent, Pyright et Ruff
                  sont propres sur les fichiers ciblés.
```

#### E-11 — frontière SSE du journal cellulaire : correction publiée, validation différée

Fichiers concernés :
- `src/context/cell_snapshot_sse.py` ;
- `tests/context/test_cell_snapshot_sse.py` ;
- `tests/rules/test_cell_snapshot_sse_stream_contract_rule.py` ;
- `tests/rules/test_cell_snapshot_sse_server_rule.py` ;
- contrat et manifestes historiques SSE sous `doc/history/`.

La revue a confirmé que le lecteur JSONL retourne un journal mixte :
`CellSnapshot | CellState`. Le contrat `missipy.cell_snapshot_sse.v1`
décrit exclusivement le payload `missipy.cell.v1`. La politique retenue est
donc explicite : les enregistrements `CellState` sont exclus du flux SSE v1 ;
ils ne sont ni convertis ni sérialisés comme snapshots.

Correction publiée :
- le paramètre de chemin est désormais `Path`, en cohérence avec le lecteur ;
- la projection filtre explicitement les valeurs avec
  `isinstance(record, CellSnapshot)` avant le convertisseur SSE ;
- la limite du lecteur reste appliquée aux enregistrements du journal avant
  projection ; les identifiants SSE émis restent contigus dans l'ordre des
  snapshots conservés ;
- les tests couvrent un journal alternant snapshots et CellState, ainsi que
  la limite appliquée avant projection ;
- les tests de règle et les manifestes ont été réalignés sur les emplacements
  documentaires réellement suivis sous `doc/history/`.

Commits publiés :
- source : `36c9a87e` ;
- tests comportementaux : `dd18a923`, puis formatage : `2f442610` ;
- contrat documentaire : `22bdf9b1` ;
- tests de règles et manifestes : `605518cb`, `966b899c`,
  `21d38f53`, `ded4395a`.

Aucun serveur, socket, nouveau canal, nouveau schéma SSE ou changement du
lecteur JSONL n'a été ajouté. Le contrat v1 et les snapshots historiques
restent inchangés.

La validation locale pytest/Pyright/Ruff est volontairement différée à la
campagne globale demandée par le mainteneur. E-11 reste ouvert jusqu'à cette
validation ; aucun résultat local n'est présumé.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: politique de projection explicite entre CellSnapshot et
                  CellState ; contrat SSE v1 inchangé, aucune nouvelle règle
                  de programmation ni exception de typage.
```

#### E-12 — frontière de désérialisation SQL des commandes Scheduler : correction publiée, validation différée

Candidat issu de la cartographie E-6 :
`src/context/github_research_scheduler_command_sql_authority_0287.py`,
avec le test comportemental
`tests/context/test_github_research_scheduler_command_sql_authority_0287_r16_r25.py`
et le test de règle existant
`tests/rules/test_github_research_scheduler_command_sql_authority_0287_r16_r25_rule.py`.

La baseline E-6 identifiait huit diagnostics Pyright
`reportArgumentType` sur des conversions de valeurs SQL typées
`object` vers des entiers ou flottants :
- priorité de commande ;
- numéro d'issue GitHub ;
- génération de contexte ;
- budgets entiers du Scheduler ;
- durée maximale d'exécution ;
- TTL de route ;
- version d'état SQL.

La même unité présentait quatre diagnostics Ruff : un `I001`, deux
`BLE001` sur les frontières DB-API et un `RUF022` sur `__all__`.

Correction publiée :
- `_sql_integer` n'accepte que les entiers Python et rejette explicitement
  les booléens et les autres types ;
- `_sql_float` n'accepte que les entiers/flottants, rejette les booléens et
  les valeurs non finies ;
- les huit lectures numériques passent par ces contrôles typés ; aucune
  coercition de chaîne ni cast n'est introduit ;
- les deux captures générales d'exception sont conservées aux frontières
  DB-API, dont les hiérarchies varient selon le pilote, avec justification
  locale `BLE001` ; les erreurs restent traduites vers l'erreur d'autorité
  SQL existante ;
- imports et exports publics sont ordonnés selon Ruff ;
- un test paramétré vérifie le rejet des valeurs numériques malformées dans
  les huit colonnes, sans modifier le schéma SQL.

Commits publiés :
- source et contrôles numériques : `01100898` ;
- test de non-régression : `54786ceb` ;
- alignement Ruff : `c252f13b`.

Le modèle de commande, l'autorité SQL relationnelle, l'idempotence, le claim
atomique, le Scheduler propriétaire de l'exécution et les contrats DB-API
restent inchangés. Aucun composant ou service supplémentaire n'est ajouté.

La validation locale pytest/Pyright/Ruff est volontairement différée à la
campagne globale. E-12 reste ouvert jusqu'à réception des résultats sur
l'ensemble des modifications publiées.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: les frontières de lecture SQL expriment désormais les types
                  numériques réels et échouent explicitement en cas de donnée
                  malformée ; aucune nouvelle règle ni dérogation n'est créée.
```


#### E-13 — typage de la composition des ports durables installés : correction publiée, validation différée

Fichiers concernés :
- `src/context/love_externally_managed_installed_backend_foundation_0287.py` ;
- `src/context/github_research_love_externally_managed_component_binding_0287.py` ;
- `tests/context/test_github_research_love_externally_managed_component_binding_0287_r16_r60.py` ;
- `tests/rules/test_github_research_love_externally_managed_component_binding_0287_r16_r60_rule.py`.

La baseline E-6 relevait huit erreurs Pyright à la composition de la fondation
installée avec les ports durables : le store de claim, le store de continuation,
le builder de step runner, les quatre fournisseurs d'entrée et le store
d'observations étaient exposés comme `object` ou callable retournant
`object`, alors que la composition possède déjà les protocoles exacts.

Correction publiée :
- `LoveExternallyManagedInstalledBackendFoundation.command_store` utilise
  désormais le protocole existant `SchedulerCommandClaimStore` ; la valeur
  optionnelle issue du binding PostgreSQL est contrôlée puis conservée dans
  une variable locale typée avant construction de la fondation ;
- le bundle `GitHubResearchLoveExternallyManagedDurablePorts` réutilise les
  contrats déjà définis pour continuation, step runner, fournisseurs de
  première visite, groupe, aval, publication et observation ;
- les gardes runtime de présence des méthodes restent en place ; aucun
  nouveau protocole, registre ou adaptateur n'est ajouté ;
- l'échec de fermeture d'une ressource pendant le nettoyage est conservé dans
  les notes de l'erreur primaire ; les callbacks suivants sont toujours
  exécutés dans l'ordre inverse, sans masquer la cause initiale ;
- les doubles de tests implémentent les ports typés et un test vérifie qu'un
  échec de fermeture reste visible sans interrompre le nettoyage ;
- le test de règle verrouille la réutilisation des protocoles existants.

Les diagnostics Ruff de cette unité sont également traités :
- imports réordonnés et import inutilisé supprimé ;
- le `try/except/pass` silencieux remplacé par une collecte des erreurs de
  fermeture ;
- la capture large est bornée à la frontière de fermeture de ressources et
  justifiée localement.

Commits publiés :
- fondation et port de claim : `b45fffb3` ;
- composition typée et nettoyage : `b0d3d6d9`, puis import inutilisé retiré
  dans `9f5d4d4a` ;
- tests comportementaux : `ed914395` ;
- test de règle : `103e6e09`.

Le Scheduler canonique, la fondation PostgreSQL/OpenVINO/Qdrant, les dix
handlers, les protocoles de cycle de vie et les responsabilités OpenRC restent
inchangés. Aucun backend, EventBus ou ordonnanceur supplémentaire n'est créé.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-13 reste ouvert jusqu'à réception des résultats sur l'ensemble des commits.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: la composition réutilise les ports structurés déjà présents ;
                  les erreurs de fermeture sont rendues visibles sans
                  compromettre le nettoyage ni l'exception primaire.
```


#### E-14 — frontière de typage du CLI corpus E5 : correction publiée, validation différée

Fichiers concernés :
- `src/inference/e5_corpus_cli.py` ;
- `src/inference/e5_cli_contracts.py` ;
- `tests/inference/test_e5_corpus_cli.py`.

La baseline E-6 relevait huit diagnostics Pyright :
- un retour absent dans la méthode de protocole `E5CorpusPipelineBuilder.__call__` ;
- un résultat de recherche transmis sous le type `object` ;
- deux passages de corpus exposés sous `Sequence[object]` ;
- quatre paramètres de flux CLI trop étroits (`TextIOBase`) pour accepter les flux standard `sys.stdout` et `sys.stderr`.

Correction publiée :
- le protocole de fabrique déclare explicitement son corps abstrait ;
- le CLI dépend d'un petit contrat structurel de bundle exposant uniquement le
  pipeline E5 requis ; le pipeline réutilise le protocole existant
  `E5CorpusPipelineLike` ;
- le résultat de recherche utilise `E5CorpusSearchResults` ;
- les passages acceptés sont exprimés avec les types existants
  `str | E5Text | E5CorpusDocument` ; la politique de collecte expose plus
  précisément `str | E5CorpusDocument`, correspondant à ses deux sources
  réelles ;
- les flux CLI utilisent `typing.TextIO`, compatible avec les flux standard
  et les flux mémoire utilisés par les tests ;
- le faux bundle de test est aligné sur le contrat structurel, sans modifier
  le pipeline OpenVINO ni la construction E5.

Aucune modification de préfixe E5, de vectorisation, de stockage JSON,
d'indexation incrémentale, de classement ou de sortie CLI n'a été effectuée.
Le contrat reste renderer-neutral et le pipeline OpenVINO reste la
dépendance d'exécution réelle.

Commits publiés :
- politique de collecte typée : `c4151a0b` ;
- CLI et protocole de bundle : `e168988c`, import concret inutile retiré
  dans `e2177482` ;
- double de test typé : `767d89d1` ;
- ordre des imports : `f4289755`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-14 reste ouvert jusqu'à réception des résultats sur les fichiers ciblés et
sur le dépôt complet.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le CLI utilise les contrats de pipeline et de passage déjà
                  présents ; seules les frontières d'injection et de flux
                  sont précisées, sans changement fonctionnel.
```


#### E-15 — frontière de chemin du store SourceCandidate : correction publiée, validation différée

Fichiers concernés :
- `src/context/source_candidate_store.py` ;
- `tests/context/test_source_candidate_store.py`.

La baseline E-6 relevait sept diagnostics Pyright sur le chemin du store et
du rapport. Les politiques acceptent intentionnellement `Path | str` (et
`Path | str | None` pour le rapport), puis normalisent la valeur à la
construction ; Pyright ne propage toutefois pas le raffinement à travers
`object.__setattr__`.

Correction publiée :
- les validations de construction utilisent une variable locale `Path`
  normalisée, tout en conservant les entrées `Path` et `str` ;
- les politiques exposent désormais `resolved_path`, de type `Path` pour le
  store et `Path | None` pour le rapport ;
- lecture, écriture atomique, résultat d'upsert et rapport utilisent cette
  frontière typée plutôt que de réexposer l'union d'entrée ;
- les tests lisent les fichiers via `resolved_path` et vérifient la
  normalisation des chemins fournis sous forme de chaînes ;
- les validations existantes du repository, de l'encodage, du nom de fichier
  et du répertoire cible sont conservées.

Aucun changement de schéma JSON, d'identité de candidat, de stratégie de
remplacement, de création atomique ou de comportement de rapport n'est
introduit.

Commits publiés :
- frontière Path normalisée : `535eeb62` ;
- tests : `ac8bfd22` ;
- conservation des validations de politique après revue : `fc10b3d1`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-15 reste ouvert jusqu'à réception des résultats sur les deux fichiers.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le type d'entrée Path | str est conservé et sa normalisation
                  est exposée par une propriété Path explicite ; aucun
                  relâchement ni cast n'est introduit.
```


#### E-16 — contrat du fournisseur laboratoire factice : correction publiée, validation différée

Fichiers concernés :
- `src/context/deterministic_fake_laboratory_provider_0273.py` ;
- `tests/rules/test_deterministic_fake_laboratory_provider_0273_rule.py`.

La baseline E-6 relevait sept diagnostics Pyright :
- deux méthodes du protocole `LaboratoryProvider` ne terminaient pas leur
  déclaration abstraite par `...` ;
- cinq champs de résultat de suivi étaient construits via un dictionnaire
  `dict[str, object]`, puis développés dans `LaboratoryVisitResult`, dont
  les contrats exigent des tuples de références.

Correction publiée :
- les deux méthodes du protocole déclarent explicitement leur corps abstrait ;
- les références de contexte, de spécialiste et de suivi sont représentées
  par trois tuples typés, initialisés vides ;
- les scénarios `needs_context` et `needs_specialist` remplissent
  uniquement les tuples qui leur correspondent ;
- la construction de `LaboratoryVisitResult` transmet explicitement ces
  champs typés ; le dictionnaire dynamique et le développement `**kwargs`
  sont supprimés ;
- les tests existants continuent de couvrir les scénarios de suivi et le test
  de règle verrouille la forme typée.

Aucun changement de scénario, de validation de résultat, de référence de
suivi, de déterminisme, de sécurité réseau ou de propriété du Scheduler
n'est introduit. Le fournisseur reste un faux local, synchrone et sans
backend externe.

Commits publiés :
- source typée : `19489d4b` ;
- tuples mis en forme : `97992c43` ;
- test de règle : `60621f1b`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-16 reste ouvert jusqu'à réception des résultats sur les fichiers concernés.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le protocole et les champs de suivi expriment désormais les
                  types de résultat déjà définis par le contrat laboratoire ;
                  aucune nouvelle abstraction ni modification de comportement.
```


#### E-17 — frontière des flux texte du dispatcher E5 : correction publiée, validation différée

Fichiers concernés :
- `src/inference/e5_tool_cli.py` ;
- `tests/inference/test_e5_tool_cli.py`.

La baseline E-6 relevait six diagnostics Pyright à la frontière entre le
dispatcher E5 et ses six sous-commandes. Le contrat utilisait `TextIOBase`,
alors que les flux standard `sys.stdout` et `sys.stderr`, ainsi que les
sous-commandes corpus, sont exposés sous le contrat `TextIO`. Le protocole
de handler ne déclarait pas non plus explicitement son corps abstrait.

Correction publiée :
- le protocole de handler et toutes les fonctions de dispatch utilisent
  `typing.TextIO` pour leurs flux d'entrée/sortie ;
- le protocole `E5ToolSubcommandHandler.__call__` possède un corps abstrait
  explicite ;
- les six adaptateurs de sous-commandes transmettent désormais le même
  contrat de flux sans conversion ni cast ;
- les handlers de test utilisent le contrat `TextIO` et les assertions de
  contenu restent effectuées par le test sur les objets `StringIO`.

Le dispatch paresseux, les noms de commandes, les arguments, les codes de
retour et l'isolation des imports restent inchangés.

Commits publiés :
- source : `7dd656b4` ;
- tests : `eb0c8352`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-17 reste ouvert jusqu'à réception des résultats sur les deux fichiers.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le dispatcher partage désormais le contrat de flux texte
                  réellement utilisé par Python et ses sous-commandes ;
                  aucune conversion ni modification de comportement.
```


#### E-18 — contrat partagé du pipeline de corpus E5 et CLI rebuild : correction publiée, validation différée

Fichiers concernés :
- `src/inference/e5_corpus.py` ;
- `src/inference/e5_corpus_cli.py` ;
- `src/inference/e5_rebuild_cli.py` ;
- `tests/inference/test_e5_rebuild_cli.py`.

La baseline E-6 relevait cinq diagnostics Pyright dans le CLI de rebuild :
retour abstrait incomplet du builder, flux texte trop étroits et passages de
corpus exposés sous `Sequence[object]`. La revue de la frontière commune a
également révélé que le CLI corpus conservait encore quelques annotations
`TextIOBase` sur ses entrées optionnelles et son writer, malgré le premier
alignement de E-14.

Correction publiée :
- le protocole de pipeline minimal `E5CorpusPipelineLike` déclare
  explicitement son corps abstrait ;
- le contrat de bundle en lecture seule `E5CorpusPipelineBundle` est
  centralisé dans `e5_corpus.py` et réutilisé par les CLI corpus et rebuild ;
  il expose uniquement le pipeline réellement consommé ;
- le builder rebuild déclare un corps abstrait explicite et retourne ce
  contrat partagé plutôt que le bundle concret OpenVINO ;
- les passages transmis au build et à l'incrémental sont typés avec
  `str | E5Text | E5CorpusDocument` ;
- tous les flux du CLI rebuild et les annotations restantes du CLI corpus
  utilisent `typing.TextIO`, y compris les paramètres optionnels et le
  writer de sortie ;
- les doubles de tests utilisent une configuration typée et un pipeline fake
  structurel ; aucune dépendance OpenVINO réelle n'est introduite dans les
  tests.

Le staging, la validation des requêtes, le diagnostic gate, le verrou,
l'écriture atomique et la promotion restent inchangés. Le CLI corpus conserve
ses commandes, rapports, projections de contexte et sorties existantes.

Commits publiés :
- bundle et protocole partagé : `3e4c9937` ;
- réutilisation dans le CLI corpus : `7b662848`, `627db793`,
  `4528e280` ;
- rebuild CLI : `43a07d19` ;
- double de test : `644d249b` ;
- compléments sur les flux du CLI corpus et le protocole pipeline :
  `53f7b52a`, `138011dd`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-18 reste ouvert jusqu'à réception des résultats sur les trois modules CLI,
les tests associés et le dépôt complet.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: les deux CLI réutilisent désormais un contrat de bundle
                  minimal placé à la frontière corpus existante ; aucun
                  changement de pipeline, de modèle ou de stratégie de rebuild.
```


#### E-19 — construction du snapshot de continuation Scheduler : correction publiée, validation différée

Fichiers concernés :
- `src/kernel/scheduler_canonical_continuation.py` ;
- `tests/rules/test_scheduler_canonical_continuation_0287_r16_r34_r35_rule.py`.

La baseline E-6 relevait six diagnostics Pyright dans
`SchedulerDurableGraphSnapshot.create`. Les arguments du constructeur
étaient d'abord regroupés dans un dictionnaire inféré comme
`dict[str, object]`, puis transmis avec `**values`, ce qui effaçait leurs
types précis à la frontière du dataclass.

Correction publiée :
- suppression du dictionnaire intermédiaire ;
- transmission explicite des six champs typés au constructeur ;
- calcul du digest inchangé et toujours fondé sur les mêmes valeurs ;
- renforcement du test de règle pour empêcher le retour d'un dépaquetage
  dynamique `**values` dans cette fabrique.

Aucun changement du graphe, de la promotion, du digest, de l'ordre des tâches,
du nombre maximal d'étapes ou de l'autorité du Scheduler n'est introduit.

Commits publiés :
- source : `45d35c3b` ;
- test de règle : `f3944cda`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-19 reste ouvert jusqu'à réception des résultats.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: la fabrique transmet directement les champs déjà typés ;
                  aucun contrat de continuation ni algorithme de digest n'est
                  modifié.
```


#### E-20 — désérialisation SQL du graphe de continuation PostgreSQL : correction publiée, validation différée

Fichiers concernés :
- `src/context/github_research_love_postgresql_continuation_store_0287.py` ;
- `tests/context/test_github_research_love_postgresql_continuation_store_0287.py` ;
- `tests/rules/test_0287_r16_r65_postgresql_continuation_and_runner_rules.py`.

La baseline E-6 relevait sept diagnostics Pyright :
- six conversions `int(row[n])` de valeurs DB-API typées `object` lors de la
  reconstruction des tâches ;
- une valeur `authority_ref` extraite de `**available` et transmise au
  constructeur sans validation de son type.

Correction publiée :
- `_sql_integer` accepte uniquement un entier Python et rejette booléens,
  chaînes et autres types au lieu de les convertir implicitement ;
- les six champs numériques relus (`contract_version`, `state_version`,
  priorités initiale/effective, nombre maximal de tentatives et nombre de
  tentatives) passent par cette frontière ;
- la fabrique extrait explicitement `authority_ref` des options disponibles,
  vérifie qu'il s'agit d'une chaîne et conserve la compatibilité des autres
  options ignorées par le constructeur ;
- les tests couvrent les six colonnes malformées et le rejet d'une référence
  d'autorité non textuelle ;
- le test de règle interdit le retour aux conversions directes
  `int(row[...])`.

La connexion DB-API partagée, les transactions de promotion, la révision
durable dérivée des commits, les tables normalisées et le digest du graphe
restent inchangés. Aucun driver, stockage JSON, Scheduler ou service
supplémentaire n'est créé.

Commits publiés :
- source : `d161776c` ;
- tests : `76588c8c`, puis annotation du helper dans `9c32e9de` ;
- test de règle : `c6ea9e28`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-20 reste ouvert jusqu'à réception des résultats.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: les valeurs SQL sont contrôlées selon leurs types réels
                  avant reconstruction ; l'autorité relationnelle et les
                  transactions canoniques restent inchangées.
```


#### E-21 — projection Qdrant live des analyses SQL : correction publiée, validation différée

Fichiers concernés :
- `src/context/love_qdrant_live_analysis_projection_0287.py` ;
- `tests/context/test_love_qdrant_live_analysis_projection_0287_r7_r15_r3_r11.py` ;
- `tests/rules/test_love_qdrant_live_analysis_projection_0287_rule.py`.

La baseline E-6 relevait sept diagnostics Pyright :
- un appel `publish` récupéré dynamiquement comme `object`, donc non
  awaitable ;
- six valeurs de la fabrique de reçu transmises comme `object` au dataclass
  `LoveAnalysisProjectionReceipt`.

Correction publiée :
- l'injection EventBus utilise désormais le type concret du bus cellulaire
  canonique `EventBus | None` ; après le contrôle d'absence, une variable
  locale non optionnelle est utilisée pour publier les cellules d'activité ;
- aucun bus secondaire ni protocole de publication parallèle n'est créé ;
- la fabrique du reçu expose explicitement le schéma, les métadonnées de
  projection et les quatre indicateurs booléens ; elle construit le reçu
  champ par champ ;
- le type de retour de `project` et de la fabrique est
  `LoveAnalysisProjectionReceipt`, importé statiquement sous
  `TYPE_CHECKING` pour conserver l'import runtime différé et éviter un cycle ;
- les tests utilisent désormais le véritable reçu du domaine et le véritable
  EventBus, plutôt qu'un faux reçu de forme trop large ;
- le test de règle verrouille ces deux frontières typées.

La vectorisation OpenVINO/E5, le schéma dense+sparse, la dimension 384,
l'écriture Qdrant nommée, la projection de références uniquement et l'autorité
PostgreSQL restent inchangés.

Commits publiés :
- source et fabrique typées : `9b28058e` ;
- EventBus canonique importé et utilisé directement :
  `837c7bb7`, `d5d64844` ;
- tests avec le reçu réel : `0190a8d0` ;
- test de règle : `efdec822`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-21 reste ouvert jusqu'à réception des résultats.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: la projection publie sur l'EventBus canonique et construit
                  le reçu avec ses types de domaine explicites ; PostgreSQL
                  reste l'autorité et Qdrant la projection.
```


#### E-22 — contrats de messages spécialiste/laboratoire : lecture seule compatible avec les frames immuables

Fichiers concernés :
- `src/context/specialist_laboratory_message_contract_0284.py` ;
- `src/context/specialists_laboratories_existing_chain_smoke_0284.py` (consommateur vérifié) ;
- `tests/rules/test_specialist_laboratory_message_contract_0284_rule.py`.

La baseline E-6 relevait cinq diagnostics Pyright dans le smoke de chaîne
spécialiste/laboratoire : les projections immuables de demande et de résultat
ainsi que les frames de délibération gelées n'étaient pas assignables aux
protocoles de message. Ces protocoles exposaient leurs champs comme attributs
mutables, alors que les consommateurs ne font que les lire.

Correction publiée :
- les quatre protocoles existants
  (`LaboratoryVisitRequestLike`, `LaboratoryVisitResultLike`,
  `SpecialistDemandFrameLike` et `SpecialistOpinionFrameLike`) exposent
  maintenant leurs champs sous forme de propriétés en lecture seule ;
- les dataclasses gelées et les projections existantes satisfont ainsi les
  contrats structurels sans copie, conversion, cast ou assouplissement des
  champs ;
- les builders de messages continuent de consommer les mêmes valeurs et
  n'obtiennent aucun droit de mutation ;
- un test AST vérifie que tous les champs des quatre protocoles restent
  exposés par des propriétés.

Aucun changement du format des messages, du schéma de conversation, des
frames de délibération, du chemin Scheduler ou du transport n'est introduit.
Les contrats de données immuables sont renforcés plutôt que relâchés.

Commits publiés :
- protocoles en lecture seule : `c48671a4` ;
- test de règle : `18ad1eb6`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-22 reste ouvert jusqu'à réception des résultats.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: les protocoles expriment maintenant leur usage réel en lecture
                  seule et deviennent compatibles avec les dataclasses gelées ;
                  aucune donnée ni responsabilité n'est modifiée.
```


#### E-23 — composition du runtime externe : ports EventBus, Cell Lens et bootstrap typés

Fichiers concernés :
- `src/context/github_research_love_externally_managed_installed_composition_0287.py` ;
- `src/context/github_research_love_externally_managed_runtime_0287.py` ;
- `tests/context/test_github_research_love_externally_managed_installed_composition_0287_r16_r58.py` ;
- `tests/rules/test_github_research_love_externally_managed_installed_composition_0287_r16_r58_rule.py`.

La baseline E-6 relevait sept diagnostics de compatibilité de ports dans la
composition du runtime installé. Les champs du bootstrap complet étaient
exposés comme attributs mutables malgré les frames immuables ; le fournisseur
d'état composant et les observateurs étaient trop largement typés ; les accès
dynamiques à l'EventBus et au collecteur matériel ne fournissaient pas de
valeurs suffisamment étroites à Cell Lens.

Correction publiée :
- `FullGroupedSchedulerBootstrapView` expose ses quatre champs en lecture
  seule, ce qui permet aux bundles immuables existants de satisfaire le
  protocole sans copie ni mutation ;
- `component_state_provider` réutilise le protocole existant
  `ComponentStateSnapshotProvider` ;
- les observateurs passifs utilisent le contrat existant
  `RuntimePassiveObserver` ;
- l'EventBus récupéré sur le Scheduler est vérifié comme instance du bus
  canonique avant d'être transmis au sink et au pont Cell Lens ;
- le collecteur matériel est récupéré puis vérifié comme
  `LinuxHardwareCollector` avant construction de l'observateur ;
- les attributs opérationnels dynamiques restent configurés au même endroit
  et avec les mêmes valeurs, via `setattr`, sans élargir le protocole minimal
  du cycle de vie OpenRC ;
- les doubles de tests sont typés et le test de règle verrouille les ports
  existants et la vérification du bus.

Aucun Scheduler, EventBus, dispatcher, manager, cycle de vie ou transport
supplémentaire n'est introduit. OpenRC conserve son protocole minimal
`run/running/shutdown` ; le Scheduler existant reste l'unique autorité.

Commits publiés :
- protocole bootstrap en lecture seule : `9eb7690a` ;
- composition et ports runtime : `cf507238` ;
- imports : `bf9d5a14` ;
- tests : `0c565c44`, `e7521306` ;
- test de règle : `ca581d73`.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-23 reste ouvert jusqu'à réception des résultats.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: les contrats de lecture et les types concrets du bus et du
                  collecteur reflètent les ports réellement consommés ; le
                  protocole OpenRC minimal et les autorités du runtime restent
                  inchangés.
```


#### E-24 — bundle intermédiaire des sept ports durables : contrats existants réutilisés

Fichiers concernés :
- `src/context/github_research_love_externally_managed_durable_port_factory_0287.py` ;
- `tests/context/test_github_research_love_externally_managed_durable_port_factory_0287_r16_r61.py` ;
- `tests/rules/test_github_research_love_externally_managed_durable_port_factory_0287_r16_r61_rule.py`.

La baseline E-6 relevait sept diagnostics Pyright à la frontière entre le
bundle de composants r16-r61 et le bundle de ports durable r16-r60. Les sept
champs du bundle intermédiaire étaient déclarés `object` (et le builder
comme `Callable[..., object]`) alors que le consommateur réutilisait déjà
les contrats précis du Scheduler et des providers métier.

Correction publiée :
- le store de continuation réutilise `SchedulerDurableContinuationStore` ;
- le builder réutilise le contrat `StepRunnerBuilder` déjà défini par la
  composition installée, avec son type de retour
  `SchedulerReadyTaskStepRunner` ;
- les quatre providers réutilisent respectivement
  `GitHubResearchLoveFirstVisitInputProvider`,
  `GitHubResearchLoveGroupedInputProvider`,
  `GitHubResearchLoveGroupedDownstreamInputProvider` et
  `GitHubResearchLoveGroupedPublicationInputProvider` ;
- le store d'observation réutilise `SchedulerTemporalObservationStore` ;
- le test de règle vérifie la présence de ces sept contrats et empêche le
  retour des annotations `object` sur les champs du bundle ;
- le test de comportement conserve ses doubles locaux et déclare le builder
  comme non invoqué, sans introduire de backend réel.

La fabrique dynamique, les validations de ports, la preuve d'installation,
la réutilisation de la fondation, PostgreSQL autorité durable, Qdrant
projection/rappel et la dimension E5 de 384 restent inchangés. Aucun
protocole, manager, Scheduler, EventBus, backend ou chemin d'exécution
supplémentaire n'est introduit.

La revue de la règle de développement ne requiert aucune règle nouvelle :
cette correction applique les contrats déjà définis au point de composition.

La validation locale pytest/Pyright/Ruff est différée à la campagne globale.
E-24 reste ouvert jusqu'à réception des résultats.

```text
code_rule_review: done
code_rule_update_required: false
code_rule_reason: le bundle intermédiaire expose les sept contrats existants
                  au lieu d'effacer leur type avec object ; aucune
                  responsabilité ni exécution métier n'est modifiée.
```
