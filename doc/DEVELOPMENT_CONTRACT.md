# Contrat de développement Autodoc / MissiPy

> **Statut :** version initiale — audit en cours  
> **Référence normative principale :** `doc/history/code-rules/code_rule.md`  
> **Branche de référence examinée :** `docs/unification-027x`  
> **Commit de base observé :** `80f849fa2bab3611e4aa605a7443685358346a25`  
> **Dernière vérification de l'état distant :** 2026-12-06

Ce document est le contrat opérationnel de suivi des travaux de remise en conformité.
Il complète la référence normative ; il ne la remplace pas et ne peut pas servir à
justifier une déviation par rapport à celle-ci.

Il évolue pendant l'analyse, puis pendant les corrections. Chaque mise à jour doit
refléter l'état réellement vérifié du dépôt.

## 1. Autorité des références

1. `doc/history/code-rules/code_rule.md` est la référence normative principale,
   conformément à la décision du mainteneur.
2. Les décisions architecturales plus récentes explicitement validées par le
   mainteneur doivent être prises en compte lorsqu'un passage historique est
   devenu obsolète. La contradiction doit être documentée, jamais résolue
   silencieusement.
3. Les règles de phase conservées dans `doc/history/code-rules/` et les diagrammes
   d'architecture apportent des contraintes complémentaires. Leur applicabilité
   doit être vérifiée : une règle de phase historique ne doit pas être considérée
   automatiquement comme actuelle si une décision ultérieure la remplace.
4. Le code existant constitue une preuve de comportement, pas une autorisation
   de reproduire une incohérence.
5. En cas de conflit non résolu entre références, code et demande, suspendre la
   modification concernée et demander une décision.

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
- La sémantique actuelle de l'EventBus doit être confrontée aux formulations
  historiques « observation-only ». Les publications cellulaires et les
  communications de composants doivent être analysées à partir des décisions
  récentes, sans rétablir aveuglément une ancienne formulation.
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

1. Relire ce contrat et `code_rule.md`.
2. Vérifier la branche, le HEAD réel et les changements intervenus depuis la
   dernière progression enregistrée.
3. Reprendre les décisions et les points non résolus ; ne pas repartir d'une
   hypothèse ou d'un ancien résumé si le dépôt a changé.
4. Reprojeter la prochaine étape à partir de l'état réel et de la demande.
5. Définir le périmètre, les fichiers concernés, les dépendances, les risques et
   les critères d'acceptation.
6. Pour toute décision architecturale non déjà validée, présenter le choix et
   attendre l'accord du mainteneur.
7. Réaliser uniquement l'étape validée.
8. Actualiser ce document avec les preuves, les résultats réels, les blocages et
   la prochaine étape.

Si une demande nouvelle modifie la priorité ou le périmètre, le plan est
reprojeté explicitement ; les étapes précédentes ne sont pas effacées.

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

### 5.3 Règles et tensions à réconcilier

- `code_rule.md` décrit les hooks d'introspection comme infrastructure de contrôle
  et d'observabilité, et indique que chaque composant est exposé au système via
  `ComponentProxy`.
- Les règles historiques `0254` à `0258` indiquent que le Scheduler possède
  les composants runtime et leur cycle de vie, tandis que le Launcher reste
  limité au bootstrap. Le rôle observé de `Launcher.boot()` doit être confronté
  à ces règles et à toute décision ultérieure.
- Les formulations historiques qui qualifient l'EventBus de canal
  « observation-only » doivent être rapprochées du modèle cellulaire plus récent
  validé par le mainteneur.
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

Ce plan est le fil conducteur de reprise. Il ne s'agit pas d'une simple liste
de règles : chaque étape doit produire des preuves réutilisables par l'étape
suivante. Le document est actualisé au fur et à mesure ; une nouvelle session
doit pouvoir reprendre à partir des sections 6 à 8 sans reconstruire
l'historique des échanges.

| Étape | Travail attendu | État au 2026-12-07 | Critère de sortie |
|---|---|---|---|
| A — Références et état initial | Identifier dépôt, branche, HEAD, sources normatives, architecture et premiers chemins runtime. | Réalisée pour le périmètre initial ; l'état a ensuite été recalé à plusieurs HEAD. | Références et point de départ traçables. |
| A2 — Audit transversal et délégations | Confronter les règles au code, aux tests et aux chemins réellement composés ; inventorier les mécanismes natifs et les possibilités de délégation ; classer les écarts et décisions. | En cours. La matrice s'est étendue à l'audit des tests de règles et de la suite complète. Des défauts de code, des tests historiques obsolètes et des écarts documentaires sont distingués ; plusieurs familles restent à examiner. | Matrice complète des règles/tests/surfaces : invariant, preuve, statut, impact, décision et dépendances. Aucun écart majeur non classé. |
| B — Reconstitution historique du modèle objet | Reconstituer l'évolution de Component, ComponentProxy, loader, Launcher, Scheduler, Registry et des règles de propriété du cycle de vie à partir des commits et documents. | Partiellement documentée au fil d'A2 ; synthèse historique consolidée encore à produire. | Chronologie sourcée et différences entre intention historique, décisions récentes et code actuel. |
| C — Réconciliation normative et architecturale | Confronter `code_rule.md`, règles de phase, diagrammes et décisions récentes ; distinguer règles actives, historiques, obsolètes et contradictoires. | Partiellement amorcée ; plusieurs familles de contradictions et de chemins documentaires archivés sont classées. | Matrice normative arbitrée ; aucun conflit silencieux. |
| D — Inventaire du modèle objet | Examiner par classe/fichier les structures, générateurs/itérateurs, `yield`, `yield from`, `send`, `asend`, accès attributaires, propriétés, descripteurs Python, hooks, métaclasses, proxys, fabriques et délégation. | Plusieurs surfaces ont été auditées ; inventaire exhaustif consolidé non clôturé. | Carte complète des mécanismes présents/absents, de leur finalité et des usages requis/superflus. |
| E — Typage, structures, contrats et qualité | Auditer structures de données, annotations, génériques, Protocol, immuabilité, validation, style, tests AST/contrats et outils de contrôle. | En cours dans A2 ; plusieurs défauts d'immuabilité et de validation stricte sont consignés. | Matrice de conformité et lacunes classées, avec contrôles vérifiables proposés. |
| F — Instanciation et cycle de vie | Vérifier découverte, construction, injection, enregistrement, démarrage, arrêt, supervision, ownership Scheduler/OpenRC et chemins vivants. | Partiellement audité ; plusieurs compositions et défauts de cycle de vie consignés. | Flux de construction et de possession démontré pour chaque composition active. |
| G — Plan de correction | Regrouper les écarts confirmés, ordonner les corrections par dépendance et risque, définir tests et critères d'acceptation ; soumettre le plan au mainteneur. | Non clôturé ; dépend de la fermeture des analyses A2 et B–F. | Plan global explicite et validé avant la vague de corrections correspondante. |
| H — Mise à jour coordonnée du code | Appliquer une unité cohérente à la fois, ajouter/adapter les tests, exécuter les validations convenues, mettre à jour le contrat et les documents impactés. | Des vagues antérieures sont consignées dans l'historique ; la remise en conformité globale reste à planifier/achever. | Corrections acceptées, non-régression démontrée et documentation alignée. |

### Règles de passage entre étapes

- A2 ne se clôture pas parce qu'un sous-ensemble de tests est vert : chaque famille
  d'échecs du relevé de référence doit être classée et les surfaces critiques
  doivent avoir été examinées.
- B à F peuvent être approfondies en parallèle lorsque les preuves se recoupent,
  mais leurs conclusions doivent être consolidées avant G.
- Une correction locale déjà réalisée et documentée ne vaut pas validation du
  plan global G ; son périmètre, ses tests et son état réel restent traçables.
- Aucun nouveau gestionnaire, orchestrateur, registre, bus ou protocole ne doit
  être introduit pour simplifier une correction si les autorités existantes
  peuvent être réutilisées.
- Les mises à jour de ce document distinguent toujours inspection statique,
  test réellement exécuté, résultat rapporté par le mainteneur et hypothèse à
  vérifier.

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


## 8. Prochaine étape — état de reprise au 2026-12-07

### État consolidé

- La référence de travail reste la branche `docs/unification-027x`.
- Le document est un contrat opérationnel vivant : il doit guider la reprise
  de l'analyse et la préparation des corrections, pas seulement accumuler des
  constats techniques.
- L'audit A2 est toujours ouvert. La dernière tranche consignée porte sur
  `CellSnapshot`, `CellObservationEvent` et le lecteur de journal : immuabilité
  transitive incomplète, validation numérique/énumération insuffisante et
  validation trop permissive de `limit`, `offset` et `max_lines`.
- Le relevé de suite complète communiqué par le mainteneur indiquait
  3740 réussites, 909 échecs et 1 test ignoré : 886 échecs dans
  `tests/rules/` et 23 hors de ce répertoire (9 context/observability,
  7 tools, 7 visualization). Ces chiffres sont des résultats rapportés par le
  mainteneur, pas une exécution effectuée par l'assistant.
- Une grande partie des échecs de règles est liée à des références
  documentaires historiques déplacées sous `doc/history/`, mais les 886
  échecs ne sont pas tous assimilés à cette cause : les assertions AST/source,
  les marqueurs contradictoires et les familles comportementales doivent être
  classés séparément.
- Les familles hors règles ne sont pas toutes clôturées. Les audits context/
  observability sont en cours ; les familles tools et visualization restent à
  traiter selon le relevé de référence.
- Les défauts confirmés et les tests historiques incompatibles sont consignés
  séparément dans les sections A2. Aucune conclusion de conformité globale ne
  doit être tirée de ces constats partiels.

### Prochaine unité de travail

Poursuivre la classification des échecs context/observability, en commençant
par les contrats et raccords Cell Lens/SSE, l'ingestion d'observations
enregistrées et le handoff du recorder. Examiner chaque échec à partir de son
test compagnon et de l'implémentation réelle ; ne pas attribuer une cause à un
échec sans preuve correspondante.

Après cette famille, traiter les 7 échecs tools puis les 7 échecs
visualization. Revenir ensuite à la matrice globale A2 pour vérifier les
familles de règles encore non classées, compléter l'inventaire des structures
Python et des générateurs (`yield`, `yield from`, `send`, `asend`), puis
consolider B–F avant de proposer G.

### Discipline de reprise

À chaque nouvelle requête, reprendre depuis cette section et le journal de
progression ; vérifier le HEAD et les dernières modifications du dépôt, puis
mettre à jour cette section après le travail réellement effectué. Ne pas
recommencer une tranche déjà documentée sans raison, ne pas annoncer un test
comme exécuté sans résultat disponible et ne pas engager de nouvelle
correction de code hors du plan validé.

