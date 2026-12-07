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

## 6. Plan d'analyse et progression

| Étape | Travail | État | Critère de sortie |
|---|---|---|---|
| A | Établir le HEAD, les références normatives et les premières surfaces du runtime | Terminé pour le premier périmètre | Sources et commit de base identifiés |
| A2 | Identifier les tâches délégables et établir le dispositif de contrôle aligné sur le modèle MissiPy | Arbitrages validés ; premier inventaire AST confirmé sur deux fichiers (5 tests) ; neuf références documentaires mortes confirmées dans cinq règles ; divergences EventBus/Scheduler classées mais non réconciliées ; balayage global et matrice finale encore ouverts | Matrice par tâche et matrice des règles : outil responsable, invariant, contrôle existant, lacune, preuve et critère d'adoption |
| B | Reconstituer l'historique du modèle objet, de `ComponentProxy`, du loader et de la composition Scheduler/Launcher | En attente de clôture A2 | Évolution documentée par commits et différences vérifiables |
| C | Réconcilier les règles historiques, les décisions récentes et les diagrammes | À faire | Matrice des règles applicables, obsolètes ou contradictoires |
| D | Inventorier dans le code les hooks, propriétés, descripteurs, métaclasses, accès dynamiques, fabriques et instanciations, selon les orientations validées sur les attributs avancés | À faire — périmètre précisé | Inventaire par fichier/classe avec preuves |
| E | Auditer le typage, le style, l'immuabilité, les contrats et les tests de règles | À faire | Matrice de conformité et lacunes de validation |
| F | Auditer la propriété du cycle de vie, l'enregistrement et le chargement des composants | À faire | Flux de construction et de démarrage documenté |
| G | Établir le plan précis de remise en conformité et ses critères d'acceptation | Bloqué jusqu'à la fin de B–F | Plan ordonné présenté et validé par le mainteneur |
| H | Appliquer les corrections une par une, avec revue et progression après chaque étape | Non commencé | Toutes les corrections validées et non-régression démontrée |

Aucune correction de code n'a été effectuée dans cette première étape.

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

## 8. Prochaine étape

Poursuivre A2 en complétant le recensement des contrôles structurels au-delà
des fichiers déjà confirmés, puis effectuer un balayage systématique des
références de chemins dans les règles et leurs compagnons. Neuf références
mortes sont désormais confirmées dans cinq fichiers de règles : le chemin E5
`doc/code-rules/code_rule.md` ; les documents d'architecture 0254 et 0257 ;
les documents et DOT 0274 ; puis l'architecture, le DOT, le manifeste et le
changelog 0284. Les ressources correspondantes existent sous `doc/history/`
(architecture, docs/architecture, manifests, legacy-root ou code-rules) ; les
références des tests n'ont pas suivi ce déplacement. Les contrôles concernés
sont à réparer en C avec une stratégie cohérente de compatibilité historique,
pas par correction ponctuelle pendant A2.

La portée EventBus est maintenant mieux classée, sans arbitrage normatif :
0254 et 0257 portent une assertion globale `eventbus_observation_only` jusque
dans les modèles/validateurs exécutables ; 0274 répète l'affirmation dans sa
règle et son document ; 0284 décrit un bridge Cell Lens passif qui observe le
bus sans effet de contrôle, mais son marqueur `eventbus_observation_only` est
ambigu s'il est lu comme une propriété du bus entier. Les mentions 0106,
0110 et 0112 appartiennent à des frontières historiques ou spécialisées et
ne doivent pas être généralisées sans vérifier leur périmètre. Le contrat
actuel `CELLULAR_MESSAGE_TRANSPORT.md` établit que le même EventBus assure le
transport cellulaire canonique (`CELL_MESSAGE`, livraison ciblée, broadcast,
request/reply) et l'observation. Il faudra distinguer capacité globale du bus
et rôle local d'un consommateur/bridge avant de modifier les assertions.

Le relevé confirme aussi que les documents 0254/0257 expriment une propriété
du cycle de vie par le Scheduler, alors que le chemin Launcher examiné
construit le Scheduler, découvre/charge les composants, crée les proxys, les
enregistre et les démarre. Le registre 0257 précise pourtant
`instantiates_components=False` : il s'agit d'une projection déclarative, pas
d'une preuve d'instanciation effective. Ce conflit de portée/ownership doit
être rapproché des chemins OpenRC et des règles actuelles en B/C.

Prochaine action : poursuivre le balayage des références mortes et le
recensement AST avec une méthode de contenu fiable, puis consolider la matrice
des tests compagnons, des chemins vivants, de `dependency.txt`, des mécanismes
objet et des tâches délégables. A2 reste ouverte ; ne pas commencer C avant
cette cartographie. Aucune modification du code ni dépendance nouvelle avant
clôture de l'audit et validation du plan global.

Ne pas commencer les corrections ni ajouter de dépendance avant que l'audit et
le plan ordonné aient été validés.

### 2026-12-06 — Pré-inventaire A2 des délégations possibles

- HEAD de départ de l'audit A2 : `446e8e91caaadb77e2561f6a4fdf8d71e6ce46bb`.
- Premier commit de publication de l'actualisation A2 :
  `72dbb75d4aa33743bc2e4b324a55ed7a6ea94702`.
- `doc/DEPENDENCIES.md` confirme l'absence de manifeste Python global verrouillé.
- Surfaces examinées : Scheduler/queue/EventBus, ComponentProxy/loader,
  GitExchangeArtifactWatcher, journal JSONL, adaptateurs GitHub, OpenVINO,
  Qdrant, télémétrie et layout Cell Lens.
- Pistes prioritaires : gestion reproductible des dépendances (`uv`),
  lint/format et typage statique (Ruff + un seul de Pyright/mypy), validation
  des frontières JSON (jsonschema/msgspec/Pydantic à comparer).
- Pistes à évaluer sans décision : client GitHub typé ou maintien de `gh`,
  déclenchement GitHub Actions/webhook à la place du polling, VTK/PyVista pour
  la visualisation 3D, OpenTelemetry pour l'export, accélération JSONL.
- Scheduler, queue déterministe, EventBus cellulaire et contrats MissiPy sont
  explicitement hors périmètre de remplacement.
- Aucun code Python et aucune dépendance n'ont été modifiés.

### 2026-12-06 — Arbitrages utilisateur sur les dépendances et outils

- Confirmation : rester sur `dependency.txt`, sans migration vers uv ou un autre
  gestionnaire. Écart de dépôt à clarifier : le fichier n'est pas présent dans
  l'arbre distant de la branche au moment de cette vérification.
- Ruff + Pyright approuvés ; la doctrine sera portée par leur configuration et
  par les tests de règles AST/contrats du dépôt, pas par un nouveau framework.
- GitHub CLI et les adaptateurs actuels sont conservés.
- Gephi/Cytoscape écartés ; l'analyse graphique n'est pas une responsabilité du
  runtime et aucun besoin de délégation n'est établi.
- OpenTelemetry écarté à ce stade ; privilégier les interfaces Linux natives
  pour les métriques système utiles.
- Le périmètre A2 est transversal : les alternatives doivent être étudiées
  par rapport aux tâches réellement présentes et à la doctrine du dépôt, et
  non à partir d'une liste générique de bibliothèques.
- Modèle objet : examiner les accesseurs/mutateurs de propriétés, les accès
  dynamiques aux attributs, les descripteurs, hooks, proxys et mécanismes de
  délégation natifs avant de proposer une bibliothèque de remplacement.
- Sérialisation : bibliothèque standard et méthodes explicites existantes.
  Les propriétés peuvent fournir les valeurs à exposer, mais ne sérialisent
  pas automatiquement un objet ; `to_json_dict()` et `json.dumps()` restent
  le chemin explicite.
- jsonschema/msgspec restent des options conditionnelles. Leur comparaison
  doit couvrir les usages réellement pertinents (contrats, validation,
  structures typées, accès aux champs et sérialisation), et ne conclure à une
  adoption que si un avantage fonctionnel ou mesuré est établi.
- VTK/PyVista n'est pas une migration décidée ; comparaison uniquement si un
  problème concret de VisPy le justifie.
- Aucun code Python et aucune dépendance n'ont été modifiés.

### 2026-12-06 — Clarification du périmètre A2

- Le périmètre de l'étude des délégations est transversal : il couvre les tâches
  du dépôt et l'ensemble des mécanismes de programmation pertinents, pas
  uniquement la sérialisation ni uniquement les méthodes d'accès aux propriétés.
- `code_rule.md`, les documents d'architecture et les règles historiques
  applicables guident l'analyse. Les directives plus récentes validées dans les
  discussions sont intégrées comme compléments ; tout conflit reste explicite
  jusqu'à arbitrage.
- L'audit du modèle objet doit examiner ensemble les accès aux attributs,
  accesseurs/mutateurs de propriétés, descripteurs, hooks, proxys, délégation,
  contrats et cycle de vie, en distinguant les mécanismes natifs utiles des
  abstractions qu'une bibliothèque pourrait éventuellement apporter.
- Aucune conclusion de remplacement ou d'ajout de bibliothèque n'est prise par
  anticipation. Chaque proposition doit être reliée à une tâche et à un besoin
  observés dans le dépôt.
- Aucune correction du code Python ni dépendance n'a été effectuée.


### 2026-12-06 — Audit A2 des contrôles au HEAD 5d92606

- HEAD distant vérifié sur docs/unification-027x :
  5d92606bb8f7810bb11aca1b86a949e7bc9410b4.
- Le contrat avait évolué depuis le précédent passage ; la présente analyse est
  donc recalée sur ce HEAD et non sur l'ancien SHA mémorisé.
- Inventaire de tests/rules/ : 501 fichiers. Ce volume est un patrimoine de
  tests spécialisés de phase et d'architecture ; il ne signifie pas que les
  règles de programmation transversales sont toutes couvertes.
- Le test AST transversal test_code_rule_compliance.py contient actuellement
  quatre contrôles : liste blanche d'import externe, dataclasses gelées dans
  contracts, imports interdits dans Scheduler et isolation d'OpenVINO.
- Ruff, Pyright et mypy ne sont pas configurés dans les fichiers de
  configuration racine examinés. Aucun workflow CI n'est présent sous
  .github/workflows/ (README seul). pytest.ini configure uniquement pytest.
- dependency.txt est absent de l'arbre Git distant ; le manifeste observé est
  config/requirements-qdrant-client-0271.txt. La convention demandée reste
  retenue, mais son emplacement doit être clarifié avant intégration des outils.
- La stratégie de contrôle est précisée en quatre couches : Ruff, Pyright
  strict, tests AST/contrats et tests d'exécution/chemins vivants.
- La couverture AST doit être étendue à partir des invariants déjà définis,
  notamment frontières d'import, hooks, propriétés/descripteurs/proxys,
  communications inter-composants, immuabilité profonde, cycle de vie et
  Scheduler autorité unique. Aucun contrôle redondant ne doit être ajouté
  avant cartographie des tests existants.
- Les décisions récentes du mainteneur sur le Scheduler unique, les cellules
  d'état/publications sur l'EventBus canonique et le rôle de KernelTelemetry
  comme composant doivent être intégrées aux contrôles. Les formulations
  historiques observation-only seront réconciliées à l'étape C, sans
  modification silencieuse de la référence normative.
- Aucun code Python, configuration d'outil, dépendance ou workflow CI n'a été
  modifié. Cette mise à jour ne constitue pas une affirmation que Ruff ou
  Pyright ont été exécutés.



### 2026-12-06 — Validation des orientations sur les attributs avancés

- Le mainteneur valide les principes de la section « mécanismes avancés
  d'accès aux attributs » : `@property` reste facultative ; les descripteurs,
  mécanismes de délégation/interception, `__slots__` et
  `__init_subclass__` sont étudiés selon les besoins réels.
- Cette validation porte sur l'orientation de conception et les critères
  d'analyse, pas sur l'adoption systématique de ces mécanismes ni sur une
  modification immédiate de classes.
- L'audit devra distinguer accès attributaire, action/méthode, calcul coûteux,
  mutation contractuelle et instrumentation. Il devra également vérifier les
  effets sur l'immuabilité profonde, le typage strict et les proxys.
- La règle historique d'instrumentation native de `code_rule.md` est
  conservée comme référence ; toute évolution normative sera proposée après
  examen des usages et des éventuelles contradictions.
- HEAD vérifié avant cette actualisation : `bcfbcdad49cd1d8198e0ce20c262e85774a4bc31`.
- Aucun code Python, configuration d'outil, dépendance ou test n'a été modifié.


### Finalité directrice — remontée, contrôle et verbosité

Le mainteneur précise que l'intérêt recherché des mécanismes avancés d'accès
aux attributs est avant tout opérationnel : faire remonter des informations
vers les couches responsables, garder le contrôle sur l'exécution et rendre
le comportement observable/verbeux lorsque cela est nécessaire. Il ne s'agit
pas principalement de multiplier les accesseurs ni d'améliorer l'encapsulation
pour elle-même.

L'audit devra évaluer chaque mécanisme selon trois finalités :

1. **Remontée d'information** : rendre visibles les accès, sollicitations,
   dépendances, délégations, états ou tentatives non autorisées, et permettre
   leur publication par les voies cellulaires canoniques.
2. **Contrôle de l'exécution** : vérifier les permissions et invariants,
   maîtriser la délégation et le chargement paresseux, protéger les mutations
   et garantir que les opérations relevant du noyau restent sous l'autorité du
   Scheduler.
3. **Verbosité et observabilité** : tracer l'origine et la nature des accès,
   distinguer accès direct, proxy et délégation, et mesurer fréquence, durée
   ou coût lorsque ces mesures sont utiles.

Ces finalités ne signifient pas que chaque accès attributaire doit produire
systématiquement un événement ou déclencher une opération métier. L'audit
devra distinguer les accès ordinaires des accès instrumentés, prévoir des
niveaux de verbosité adaptés et éviter les coûts, récursions ou effets de bord
inutiles. Une interception ne doit pas devenir un chemin de contournement du
Scheduler ni introduire de logique métier dans les hooks.

Le modèle à examiner est donc : accès/demande sur l'objet ou le composant,
interception éventuelle par un mécanisme Python natif ou un proxy, puis
remontée d'information, contrôle ou instrumentation selon le besoin, avec
publication via les cellules et l'EventBus canonique lorsque cela relève du
modèle cellulaire. La responsabilité de décision et d'orchestration demeure
celle du Scheduler.

### 2026-12-06 — Finalité opérationnelle des attributs avancés

- Le mainteneur confirme que ces mécanismes visent surtout la remontée
  d'informations vers les couches responsables, le contrôle de l'exécution
  et la verbosité/observabilité, plutôt que la seule encapsulation.
- L'audit évaluera ces trois finalités, en distinguant accès ordinaire et accès
  instrumenté. Il ne devra pas imposer un événement à chaque lecture ni
  introduire de logique métier dans les hooks.
- La remontée devra respecter les voies cellulaires canoniques ; toute décision
  d'orchestration reste sous l'autorité du Scheduler.
- HEAD vérifié avant cette actualisation :
  `4f03ec958ad7da78989692e0585b5938d55f6ede`.
- Aucun code Python, test, configuration ou dépendance n'a été modifié.


### 2026-12-06 — Deuxième relevé A2 : outillage, tests et surfaces d'accès

État distant revérifié avant ce relevé : branche `docs/unification-027x`,
HEAD `d4873787d0c6f32ad4fb8103a5608cc8c216b3fc`.
Référence normative relue : `doc/history/code-rules/code_rule.md`,
963 lignes, blob `a781937f715ac0f84e8e8f0380624c095998f0a1`.

#### Inventaire du dépôt et contrôles

- L'arbre Git contient 429 fichiers Python sous `src/`, 1 117 sous
  `tests/`, dont 501 fichiers Python dans `tests/rules/`. Ce volume ne
  constitue pas une mesure de couverture des invariants généraux.
- Aucun fichier de configuration nommé `pyproject.toml`, `ruff.toml`,
  `.ruff.toml`, `pyrightconfig.json`, `mypy.ini`, `setup.cfg` ou
  `tox.ini` n'a été trouvé dans l'arbre examiné. Ruff et Pyright ne sont donc
  pas configurés dans le dépôt à ce HEAD.
- `.github/workflows/` ne contient que `README.md`. Cette absence est
  intentionnelle : le README interdit d'ajouter des workflows dans ce dépôt et
  indique que le workflow contrôlé est maintenu dans le bundle de
  `newicody/projects`. Ce point n'est donc pas une lacune à corriger ici.
- Le contrôle transversal `tests/rules/test_code_rule_compliance.py`
  contient quatre contrôles AST : liste blanche des imports externes,
  dataclasses gelées dans `contracts`, imports interdits dans Scheduler et
  isolation de l'import OpenVINO.
- Les 501 fichiers `tests/rules` ne sont pas 501 contrôles AST génériques.
  Plusieurs tests spécialisés vérifient des marqueurs textuels dans des
  sources, règles ou documents d'architecture. Leur valeur de verrouillage
  doit être distinguée d'une analyse structurelle du code et d'un test
  comportemental.
- La recherche de configuration n'a trouvé aucun `dependency.txt` ni
  `requirements.txt` sous ces noms. Le manifeste déjà identifié
  `config/requirements-qdrant-client-0271.txt` reste à confronter à la
  convention mainteneur `dependency.txt` ; aucun fichier n'a été créé.

#### Écarts et points de vigilance découverts

- `tests/rules/test_e5_code_rule_alignment.py` lit
  `doc/code-rules/code_rule.md`, mais ce chemin n'existe pas dans l'arbre
  Git du HEAD examiné ; la référence présente est
  `doc/history/code-rules/code_rule.md`. Si ce test est exécuté tel quel,
  sa lecture de fichier échouera. Aucune exécution de test n'est revendiquée.
- `tests/rules/test_scheduler_owned_runtime_component_lifecycle_0254_rule.py`
  verrouille la chaîne historique « EventBus remains observation-only ».
  Cette assertion doit être réconciliée avec la décision récente du mainteneur
  sur l'EventBus canonique cellulaire ; ne pas la modifier avant la phase C.
- Les règles 0254–0258 expriment la propriété Scheduler du cycle de vie et le
  rôle bootstrap-only du Launcher. Des règles plus récentes 0287 r16-r60/r63
  décrivent la composition de composants durables externes autour d'un
  Scheduler canonique existant. Leur portée respective doit être examinée en B/C
  avant de conclure à une contradiction ou à une dérogation.
- Dans les surfaces runtime examinées, `ComponentProxy` encapsule le composant
  et intercepte son cycle de vie coopératif, ses événements, son contexte et
  les messages cellulaires ; il ne présente pas de délégation générique des
  attributs par `__getattribute__`, `__getattr__` ou `__setattr__`.
  Il effectue toutefois des accès ciblés par `getattr` (nom et
  `on_cell_message`). Le contrat historique qui décrit l'interception des
  accès doit être confronté à cette surface réelle en B/D.
- Les propriétés natives repérées dans les fichiers examinés sont des lectures
  simples : `Scheduler.running`, `E5ContextEngineIntakeResult.feature_count`,
  `changed`, `ready` et `ContextEngine.current_inference_context`.
  Aucun setter n'est visible sur ces propriétés.
- `ContextEngine` utilise des helpers dynamiques fondés sur `object`,
  `hasattr`, `getattr` et des essais de signatures successifs. Ces usages
  constituent une surface prioritaire pour l'audit Pyright et l'analyse de
  contrôle/délégation ; ils ne prouvent pas à eux seuls qu'un hook générique
  soit requis.
- `freeze_mapping()` transforme récursivement les mappings mais laisse les
  objets mutables contenus dans les séquences sans gel. La portée de
  l'immuabilité profonde reste donc à examiner avec les contrats et les usages.

#### Conséquence pour la stratégie de contrôle

- Ruff doit rester responsable des diagnostics de style, formatage et erreurs
  usuelles qu'il sait déjà détecter ; il ne doit pas être remplacé par des tests
  AST maison.
- Pyright strict doit porter les contrats de types, les unions, les retours,
  les Protocols, les Optional et les usages de `Any`/ `object`. Les
  surfaces dynamiques observées doivent être typées ou justifiées, pas
  simplement masquées par des exclusions.
- Les tests AST/contrats doivent rester réservés aux invariants MissiPy
  intraduisibles en diagnostics Ruff/Pyright : frontières d'import,
  responsabilité Scheduler, interdiction de certains mécanismes, formes de
  contrats et règles de cycle de vie. Ils doivent avoir des cas positifs et
  négatifs.
- Les tests spécialisés existants doivent être classés selon ce qu'ils
  prouvent réellement : présence documentaire, structure source, ou
  comportement. Un test de présence textuelle ne remplace pas un test de
  comportement.
- Les résultats ci-dessus sont un deuxième relevé, pas la clôture A2 :
  l'inventaire complet des 501 tests, la comparaison des tâches délégables,
  l'audit exhaustif des usages objet et la matrice finale restent à produire.
- Aucun code Python, test, configuration, dépendance ou workflow CI n'a été
  modifié. Ruff, Pyright et pytest n'ont pas été exécutés dans cet audit.


#### Matrice de répartition des contrôles — relevé A2

| Besoin | Contrôle à privilégier | Ce que ce contrôle ne remplace pas |
|---|---|---|
| Formatage déterministe et conventions de code | Ruff format/check | Typage, invariants métier et comportement |
| Erreurs Python usuelles, imports et simplifications sélectionnées | Ruff lint avec sélection explicite des règles | Frontières architecturales MissiPy non exprimables par ses règles |
| Annotations, signatures, unions, Optional, Protocol, génériques, Any et object | Pyright strict | Validation des effets à l'exécution et des chemins réels |
| Interdictions structurelles, frontières d'import, propriété Scheduler, formes de contrats et règles de cycle de vie | Tests AST/contrats ciblés dans `tests/rules` | Style/formatage ou typage générique déjà couverts par Ruff/Pyright |
| Résultats, erreurs, transitions, déterminisme et intégration | Pytest unitaire et intégration | Garanties statiques de style et de typage |
| Capacité déclarée intégrée | Test de chemin vivant avec backend réel déclaré, selon `code_rule.md` | Test unitaire isolé utilisant un dummy |
| Contrats JSON externes formalisés par un schéma | `jsonschema` seulement si un contrat externe JSON Schema est requis | Validation systématique de tous les objets Python |
| Sérialisation JSON/JSONL interne | Bibliothèque standard et projections explicites existantes | Encodage automatique arbitraire d'objets métier |
| Besoins GitHub opérationnels | GitHub CLI `gh` et adaptateurs déjà présents | Client Python supplémentaire non justifié |
| Télémétrie système | Interfaces Linux natives derrière les composants existants | Nouveau framework de télémétrie sans besoin démontré |

Cette répartition applique le principe « un contrôle, une responsabilité » :
ne pas réimplémenter en AST une règle déjà correctement couverte par Ruff ou
Pyright ; conserver les tests de règles pour les invariants propres au modèle
MissiPy ; conserver pytest pour les preuves comportementales.

#### Classement qualitatif des tests de règles observés

L'arborescence compte 501 fichiers Python dans `tests/rules`. Un classement
par nom de fichier fait apparaître des familles qui se recouvrent (notamment
Scheduler/lifecycle, ControlProxy/RouteProxy, E5/inférence et import/
architecture). Ces nombres par motif ne sont pas des catégories exclusives et
ne constituent pas une mesure de couverture.

L'échantillonnage des fichiers a confirmé au moins trois natures de preuve :

1. **Présence documentaire ou marqueurs textuels** : vérifie que des mots,
   limites ou déclarations attendues figurent dans des documents ou modules.
   Utile pour verrouiller une décision écrite, mais sensible aux renommages et
   insuffisant pour prouver un comportement.
2. **Inspection structurelle/source** : recherche des imports interdits,
   constructions ou appels absents, parfois avec lecture textuelle et parfois
   avec AST. La méthode doit être vérifiée test par test ; un test qui lit le
   texte d'un fichier n'est pas automatiquement un contrôle AST.
3. **Preuve comportementale** : appelle un composant, une fabrique ou un outil
   et vérifie le résultat, les erreurs, les transitions ou les effets. Ces
   preuves sont à rapprocher des tests unitaires/intégration correspondants
   pour éviter la duplication.

Les tests de phases 0202–0204 échantillonnés illustrent surtout des tests de
contrat textuel de leurs outils, limites, documents et manifestes. Le test
0254 verrouille une formulation historique désormais à réconcilier. Le test
de conformité transversal est, lui, réellement fondé sur l'AST pour ses
quatre invariants identifiés. Il reste nécessaire de parcourir les familles
restantes avant de conclure à une couverture exhaustive.

#### Clarifications de portée

- L'absence de workflow dans `.github/workflows/` est une décision
  documentaire explicite, pas une lacune : ne pas créer de workflow dans
  `newicody/autodoc`. Le flux Actions se trouve dans le bundle
  `newicody/projects`.
- Le mainteneur confirme utiliser `dependency.txt` comme convention simple.
  Aucun fichier portant ce nom n'est présent dans l'arbre Git examiné ; le
  seul manifeste de dépendance repéré est
  `config/requirements-qdrant-client-0271.txt`. Il faut réconcilier ce
  décalage avec l'état local ou la convention effective avant de configurer
  Ruff/Pyright ; ne pas créer un second manifeste ni migrer vers un autre
  gestionnaire.
- `pytest.ini` définit uniquement `testpaths = tests`,
  `pythonpath = src` et le marqueur `integration`. Il ne configure ni
  Ruff ni Pyright.
- Le contrôle de chemin vivant du `code_rule.md` est plus exigeant qu'un
  simple test vert avec dummy : une capacité intégrée doit traverser commande
  typée, Scheduler, Handler, backend réel déclaré et résultat observable.

#### Décisions d'outillage confirmées à conserver

- Conserver Ruff et Pyright strict comme contrôles complémentaires, sans
  configurer ni exécuter leur déploiement avant la fin de l'audit.
- Conserver `dependency.txt` comme convention simple du mainteneur ; aucune
  migration de gestionnaire de dépendances.
- Ne pas introduire `jsonschema` sans contrat externe qui le justifie ;
  ne pas introduire `msgspec` sans benchmark comparatif démontrant un gain.
- Conserver `gh` et les adaptateurs GitHub existants ; pas de client Python
  spécialisé à ce stade.
- Pas de Gephi/Cytoscape pour le runtime ; pas d'OpenTelemetry actuellement.
  Préférer les interfaces Linux natives lorsque les besoins le justifient.
- Aucune migration VTK/PyVista n'est décidée ; comparaison ciblée seulement
  si un problème concret VisPy la justifie.

- Aucun code Python, test, configuration, dépendance ou workflow n'a été
  modifié. Aucun outil Ruff, Pyright ou pytest n'a été exécuté.


### 2026-12-06 — A2 : inventaire ciblé des mécanismes objet et des tests handlers

- HEAD de la branche docs/unification-027x revérifié avant cette actualisation :
  275cce018da9ed1d917e1f8baa0939ebb41884fd. Le contrat lu avait le blob
  69c780e1f406cb4a5b110d85f3960f225983372f.
- Le contrôle transversal tests/rules/test_code_rule_compliance.py a été
  relu : il contient bien quatre tests AST généraux. Les tests spécialisés ne
  doivent pas être assimilés à des contrôles AST simplement parce qu'ils
  inspectent du code.
- Nouvel usage avancé confirmé dans src/kernel/scheduler_handler_contract.py :
  SchedulerHandlerMeta valide les attributs obligatoires des classes de
  handlers, contrôle que execute est asynchrone, valide la politique et les
  informations déclarées, puis attache un HandlerDescriptor immuable à la
  classe. La métaclasse décrit et valide ; elle ne construit ni ne lance
  l'instance.
- HandlerDescriptor porte les types de commande/résultat, la version de
  contrat, la politique d'exécution et les informations de cycle de vie.
  HandlerInformation définit les modèles de messages et refuse les champs
  dynamiques inconnus. HandlerLifecycleNotice structure les informations ;
  HandlerInformationSink et son adaptateur texte rendent leur publication
  explicite et injectable, sans sortie implicite du noyau.
- Le test
  tests/rules/test_scheduler_handler_contract_0287_r16_r26_r1_rule.py
  apporte des preuves comportementales : descripteur construit, absence de
  lancement ou de sortie implicite, rejet d'une déclaration incomplète et
  rejet d'attribut informatif inconnu. Il vérifie également des marqueurs
  documentaires. Ce n'est pas un test AST.
- src/kernel/scheduler_handler_instance_lifecycle.py utilise une fabrique
  explicitement injectée et __slots__ pour son stockage de builders.
  src/kernel/scheduler_handler_execution.py sépare l'exécution contrôlée,
  les résultats typés et la fermeture injectée. Ces surfaces sont des
  mécanismes de contrôle explicites, distincts d'une interception générique
  de chaque lecture d'attribut.
- Dans les surfaces relues, ComponentProxy n'a pas de hook générique
  __getattribute__, __getattr__ ou __setattr__, mais effectue des accès
  ciblés avec getattr. ContextEngine utilise hasattr et getattr pour des
  adaptateurs dynamiques ; Scheduler utilise getattr pour inventorier ses
  composants facultatifs et expose running en propriété de lecture. Des
  propriétés de lecture et des normalisations par object.__setattr__ existent
  également dans les modèles de tâches et de résultats immuables examinés.
- L'échantillon confirme donc plusieurs formes distinctes : attributs de
  classe déclaratifs, métaclasse de validation, descripteur de métadonnées,
  propriétés calculées simples, accès dynamiques ciblés, fabrique injectée,
  __slots__ et normalisation de dataclasses gelées. Aucun besoin d'ajouter
  une interception globale n'est démontré par ces observations.
- Le test
  tests/rules/test_scheduler_handler_instance_lifecycle_0287_r16_r32_rule.py
  et les tests voisins r16-r27/r28/r33 couvrent des frontières de fabrique,
  catalogue, cycle de vie et exécution. Ils combinent assertions textuelles
  documentaires et tests comportementaux ; ils ne remplacent pas une analyse
  AST transversale.
- Le relevé de noms de fichiers dans les 501 tests tests/rules confirme des
  familles qui se recouvrent : 63 fichiers dont le nom contient scheduler,
  26 proxy, 19 handler, 31 contract et 13 eventbus. Ces nombres sont des
  indexations lexicales non exclusives, pas des mesures de couverture.
- Deux tensions déjà repérées restent confirmées : le test E5 lit le chemin
  absent doc/code-rules/code_rule.md au lieu de la référence historique
  présente ; le test 0254 verrouille toujours « EventBus remains
  observation-only ». Elles restent à traiter dans les étapes de
  réconciliation, sans correction isolée pendant A2.
- La recherche de code GitHub n'a fourni aucun résultat exploitable pour les
  motifs de hooks/accesseurs ; elle ne permet donc pas de déclarer ces
  mécanismes absents dans l'ensemble des 429 sources. Les constats ci-dessus
  sont limités aux fichiers effectivement lus.
- A2 reste ouverte : cartographie des familles de tests, inventaire objet
  élargi, références documentaires et comparaison des tâches délégables
  inachevés. Aucun code Python, test, configuration, dépendance ou workflow
  n'a été modifié. Ruff, Pyright et pytest n'ont pas été exécutés.


### 2026-12-06 — A2 : confrontation des règles d'instrumentation et du transport cellulaire

- La référence historique doc/history/code-rules/code_rule.md, section
  « Instrumentation native » (lignes 66–88), prescrit que les hooks Python
  servent au contrôle et à l'observabilité, sans logique métier, notamment
  pour événements, politiques, chargement paresseux, télémétrie et traçage.
  Elle indique explicitement que chaque composant est exposé via ComponentProxy,
  chargé d'intercepter les accès, de publier les événements et de préserver
  l'isolation.
- La classe actuelle src/runtime/component.py expose des méthodes start,
  wait, stop, tick loop, dispatch d'événement, boucle de messages cellulaires,
  arrêt de boîte de réception et context. Elle ne définit pas de délégation
  générale par __getattribute__, __getattr__ ou __setattr__. Les accès
  attributaires observés sont ciblés (nom du composant et handler
  on_cell_message). La différence entre l'interception de cycle de vie déjà
  présente et l'interception générale prescrite par la règle doit être
  évaluée en D ; elle ne doit pas être masquée par l'existence de la métaclasse
  SchedulerHandlerMeta, qui porte sur les classes de handlers et non sur les
  accès aux attributs des composants.
- La documentation actuelle doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md
  affirme que kernel.event_bus.EventBus est à la fois le transport cellulaire
  local canonique et la surface d'observation. Elle décrit la livraison ciblée,
  le broadcast, request/reply, les messages CELL_MESSAGE et la séparation
  entre transport cellulaire et autorité d'orchestration Scheduler.
- src/kernel/event_bus.py confirme cette double responsabilité dans son
  implémentation : boîtes de réception de composants, abonnements
  d'observation, livraison ciblée, broadcast, request/reply et transport
  de blocs memfd associés aux messages cellulaires.
- En contraste, tests/rules/test_prod_server_eventbus_attributes_readiness_0249_rule.py
  et tests/rules/test_prod_server_scheduler_intention_event_emission_0250_rule.py
  verrouillent des surfaces readiness/projection sans création ni publication
  EventBus, et les règles 0254/0287 sélectionnées contiennent des formulations
  « observation-only ». Le test tests/rules/test_eventbus_dataplane_boundary_0106_rule.py
  vérifie au contraire le contrat actuel de transport cellulaire et
  d'observation. Ces tests ne décrivent pas tous le même périmètre : certains
  contrôlent des modules de préparation ou des projections historiques, tandis
  que le contrat de transport actuel décrit le bus canonique. Leur portée
  doit être rapprochée avant de qualifier chaque assertion d'obsolète.
- Conclusion A2 limitée : le dépôt possède bien un EventBus canonique à double
  rôle, et les assertions « observation-only » ne peuvent pas être appliquées
  uniformément à toutes les surfaces. La décision du mainteneur sur le modèle
  cellulaire doit être reflétée dans la matrice de réconciliation C, sans
  supprimer la distinction entre transport de messages et observation passive.
- Aucun code ni test n'a été modifié. La présente actualisation ne modifie que
  le contrat de suivi ; aucune exécution Ruff, Pyright ou pytest n'est revendiquée.


### 2026-12-06 — A2 : assemblage, ownership et preuves des chemins runtime

- HEAD revérifié avant ce relevé : 10bff8f336bf7f5bbf1605e5e36270bbb4c5e29c.
  La référence code_rule.md est toujours le blob
  a781937f715ac0f84e8e8f0380624c095998f0a1 (963 lignes).
- Le chemin historique Launcher est concret dans src/kernel/launcher.py :
  Launcher construit Registry, EventBus, Dispatcher, Queue et Scheduler ;
  load_components() importe les modules experts et récupère l'attribut module
  component par getattr ; Launcher enveloppe chaque composant dans
  ComponentProxy, l'enregistre, démarre EventRecorder, lance Scheduler.run(),
  puis démarre chaque proxy. Ce chemin attribue donc à Launcher l'assemblage
  et l'enregistrement initial, et au proxy le démarrage coopératif.
- src/runtime/loader.py n'est pas une fabrique : il découvre les modules
  experts, importe chacun, lit l'attribut module component et ne retient que
  les instances de Component. L'instanciation éventuelle se produit dans les
  modules importés (ou en amont), pas dans le loader lui-même.
- Le modèle 0254 affirme que Scheduler possède l'instanciation et le cycle
  de vie, mais son implémentation contextuelle construit un modèle déclaratif
  de composants et un rapport ; elle ne construit ni ne démarre les objets.
  Le registre 0257 est explicitement un plan de sélection/réutilisation et
  affirme instantiates_components=False. L'attachement 0258 écrit deux
  attributs sur un Scheduler existant via setattr ; il ne crée ni n'instancie
  de composants et ne modifie pas Scheduler.run.
- La nouvelle composition 0287 est un autre chemin : la fabrique installée
  charge un provider module:function, inspecte sa signature pour filtrer les
  arguments nommés, appelle le provider puis valide les ports et attestations.
  Les fabriques de ports/composants r16-r60/r61/r63 réutilisent la fondation
  et le Scheduler injectés ; elles vérifient l'alignement des références et
  échouent fermé en cas d'incohérence. Elles ne construisent pas un Scheduler,
  Dispatcher ou EventBus parallèle.
- Le service OpenRC r16-r57 reçoit un Scheduler conforme à Protocol et un
  runtime externe injectés. Il appelle runtime.start(), crée une tâche sur
  scheduler.run(), exécute des ticks via runtime.run_tick(), puis appelle
  scheduler.shutdown(), attend la tâche et appelle runtime.stop(). Son test
  comportemental utilise cependant un Scheduler factice et un Runtime factice ;
  il vérifie le séquencement et les arrêts, pas le chemin de production avec
  backend réel.
- L'accès dynamique observé dans les fabriques est concentré aux frontières
  d'adaptation : import_module + getattr pour résoudre module:function,
  inspect.signature pour adapter les paramètres, getattr/hasattr pour lire
  les ports et vérifier les capacités, getattr pour fermer les callbacks.
  Ces usages sont ciblés et liés à une frontière provider ; ils restent des
  candidats prioritaires pour Pyright strict (object, Callable[..., object],
  Mapping[str, object], Any) et pour les contrats explicites, mais ne justifient
  pas à eux seuls des hooks globaux.
- L'attachement 0258 utilise setattr(scheduler, nom_attribut, payload) sur
  un paramètre typé object, puis hasattr pour vérifier l'attachement. Le test
  utilise FakeScheduler, pas Scheduler réel. C'est une mutation dynamique de
  métadonnées sur l'objet Scheduler, sans propriété ni descripteur Python ;
  il faut vérifier sa consommation réelle, son contrat de typage et sa place
  dans le modèle cellulaire avant de décider s'il faut conserver cette forme.
- Les tests de règles r16-r57/r16-r60/r16-r61/r16-r63 relus sont surtout des
  assertions de marqueurs textuels et de frontières interdites. Les tests
  comportementaux correspondants dans tests/context injectent des providers,
  ports, fondations, Scheduler ou Runtime factices et vérifient les erreurs,
  l'alignement et le cycle de vie.
- Le smoke 0274 traverse un Scheduler existant, mais emploie explicitement
  DemoQdrantProjectionExecutor et DemoQdrantRecallExecutor ; son rapport
  verrouille live_path_uses_real_backend=false. Il constitue une preuve de
  composition de démonstration, pas une preuve de chemin vivant avec backend
  réel au sens de code_rule.md.
- Les tests du handler r16-r32/r33 apportent de vraies preuves comportementales
  des frontières d'instanciation, des notices, des délais, de l'annulation,
  des erreurs de résultat et de fermeture. Les sinks restent informatifs :
  leur échec n'annule pas la décision du Scheduler. Ils utilisent des doubles
  injectés adaptés au test unitaire ; cela ne prouve pas l'intégration live.
- Le test 0257 vérifie encore eventbus_observation_only=True, alors que le
  contrat et l'implémentation EventBus actuels établissent le transport
  CELL_MESSAGE canonique et l'observation. La divergence est confirmée dans
  le test comportemental tests/context/test_scheduler_owned_runtime_registry_0257.py
  ainsi que dans les règles/documentations associées ; elle reste à arbitrer
  en C avec la portée exacte du registre 0257.
- Conclusion de ce relevé : l'ownership Scheduler n'est pas démontré par le
  seul champ owner="scheduler" d'un plan déclaratif. Il faut distinguer
  assemblage du noyau, découverte des composants, attachement de métadonnées,
  construction des composants, démarrage du runtime et orchestration effective.
  Les chemins Launcher et OpenRC doivent être traités comme deux compositions
  explicites jusqu'à réconciliation de leurs responsabilités.
- A2 reste ouverte. Aucun code Python, test, configuration, dépendance ou
  workflow n'a été modifié. Ruff, Pyright et pytest n'ont pas été exécutés.

### 2026-12-06 — A2 : classification complémentaire des preuves de tests et contrats de contexte

- HEAD revérifié sur `docs/unification-027x` : `65144cba7888dc8bc2f278ad7ed21e8f9f44ccd4`. Le contrat lu avant mise à jour est le blob `e10b4c52a617b5734e1ddc6e1e59644755fbdf70`. La référence normative `doc/history/code-rules/code_rule.md` a été relue, notamment sa section « Instrumentation native » (lignes 66–88) ; elle conserve l'exigence d'exposition des composants par `ComponentProxy` et d'interception des accès.
- Un échantillon supplémentaire confirme que les tests de `tests/rules` ne forment pas une catégorie homogène :
  - `tests/rules/test_code_rule_compliance.py` est une analyse AST réelle : parsing avec `ast.parse`, parcours `ast.walk`, contrôle des imports, des dataclasses gelées dans `contracts`, des imports du Scheduler et de l'isolation OpenVINO. Il comporte quatre tests transversaux identifiés, mais ne couvre pas les hooks/accesseurs, la délégation, la propriété du cycle de vie ou la sémantique EventBus.
  - `tests/rules/test_controlproxy_active_routes_rule.py` est un contrôle documentaire/textuel : il vérifie des marqueurs dans un document d'architecture et un module source, sans analyser leur structure AST ni exécuter le comportement.
  - `tests/rules/test_scheduler_handler_contract_0287_r16_r26_r1_rule.py` combine des preuves comportementales (métaclasse, descripteur, absence de sortie implicite, validation des déclarations et des champs informatifs) et des assertions documentaires. Il ne s'agit pas d'un test AST.
- La classification à retenir pour la matrice A2 doit donc distinguer au minimum : (1) assertions documentaires/textuelles, (2) inspections structurelles AST, (3) tests comportementaux unitaires avec doubles injectés, (4) tests d'intégration/chemin vivant avec backend réel déclaré. Un même fichier peut relever de plusieurs catégories ; le comptage par nom de fichier ou par marqueur ne suffit pas à mesurer la couverture.
- Les modules de contexte relus apportent des exemples supplémentaires de contrats et de typage : `ContextCollector` définit un `EventEmitter(Protocol)` minimal, émet une commande de contexte et publie les réponses sur l'EventBus ; les payloads restent des dictionnaires validés progressivement à l'exécution (`dict[str, object]`, `Mapping`, `isinstance`). `InferenceContextBuilder` et `ContextReducer` utilisent des projections explicites et `freeze_mapping`, mais conservent des points d'attention de typage (`object`, `Any`) et de garantie d'immuabilité profonde déjà relevés. Ces exemples alimentent l'audit Pyright et des contrats, sans justifier l'ajout d'une bibliothèque.
- La recherche GitHub de code par motifs (`ast.parse`, `ast.walk`, `inspect.getmembers`, hooks et `dependency.txt`) n'a retourné aucun résultat exploitable ; cette absence de résultat d'index n'est pas une preuve d'absence dans le dépôt. L'arbre Git récursif confirme néanmoins que `dependency.txt` n'est pas versionné à ce HEAD ; sa localisation locale reste à demander/réconcilier avant configuration des outils.
- Aucun workflow CI n'est à ajouter dans `autodoc` : `.github/workflows/README.md` maintient l'interdiction explicite déjà relevée. Aucun code Python, test, configuration, dépendance ou workflow n'a été modifié. Ruff, Pyright et pytest n'ont pas été exécutés.
- A2 reste ouverte : il faut encore classer les familles de tests au-delà de cet échantillon, examiner les surfaces de code restantes et résoudre les divergences documentaires/manifestes avant d'ouvrir B.

### 2026-12-06 — A2 : composants, proxys et valeur probante des smokes

- HEAD revérifié avant ce relevé : `85b63a8fc77cf3c13a88d5bfdb8ad298e35cf310`. Contrat lu : blob `e2723fc8c5fa43a6e23e7c26327b04171a3360e9`. La référence historique `doc/history/code-rules/code_rule.md` est inchangée (blob `a781937f715ac0f84e8e8f0380624c095998f0a1`, 963 lignes).
- `tests/runtime/test_component_proxy.py` est un test comportemental d'intégration en processus du noyau : il construit un Scheduler, Dispatcher, EventBus, Registry et LifecycleManager, puis vérifie des composants contrôlés par `ComponentProxy`. Les cas observés couvrent roundtrip tick, événement non géré, erreur locale, requête de contexte corrélée et livraison broadcast de CELL_MESSAGE. Les assertions portent aussi sur compteurs de dispatch et états de cycle de vie. Il ne teste toutefois pas une interception générique des lectures/écritures d'attributs du composant ; il valide les points d'entrée explicitement exposés par le proxy.
- Le test `tests/context/test_scheduler_owned_runtime_component_lifecycle_0254.py` appelle le constructeur du modèle déclaratif et son validateur. Il prouve la cohérence interne de la projection (liste de composants, dépendances et drapeaux d'autorité), pas que Scheduler instancie ou démarre ces composants en production. La règle associée est documentaire/textuelle et verrouille notamment `eventbus_observation_only` ; elle reste à réconcilier en C avec le transport cellulaire canonique.
- Les tests `tests/context/test_github_research_love_externally_managed_component_binding_0287_r16_r60.py` et `...durable_component_composition_0287_r16_r63.py` sont des tests comportementaux de frontière d'adaptation : ils injectent fondations, ports, Scheduler factice et providers locaux, vérifient la réutilisation d'objets, l'alignement, l'échec fermé et la fermeture en ordre inverse. Ils apportent une preuve utile de composition et de sûreté de la liaison, mais pas de démarrage d'un ensemble de composants de production ni d'ouverture réelle des backends.
- Le smoke `tests/context/test_fake_laboratory_existing_scheduler_closed_loop_smoke_0274.py` construit un vrai Scheduler en processus pour le scénario de test et exécute une chaîne locale avec SQLite et des exécutants explicitement nommés `DemoQdrantProjectionExecutor` et `DemoQdrantRecallExecutor`. Il vérifie convergence, fermeture sémantique, replay SQL et publication EventBus. C'est une preuve de boucle fermée de démonstration sur Scheduler existant, non une preuve de backend Qdrant réel ; les drapeaux de rapport `scheduler_created=false` décrivent le périmètre de la fonction testée, pas l'absence de construction du Scheduler par le harnais de test.
- `tests/rules/test_event_bus_cell_lens_live_bridge_0284_rule.py` vérifie surtout des marqueurs de source, de composition optionnelle et de documentation/rapport. La présence d'un champ de rapport `live_path_uses_real_backend: true` ne constitue pas, à elle seule, une exécution de ce chemin. Le test vérifie les frontières statiques du bridge et le profil de lancement, pas l'activité effective d'un backend dans le test lui-même.
- Les tests de règles r16-r63 consultés confirment la même hétérogénéité : certains contrôlent les marqueurs d'architecture et les interdictions dans le source ; les tests sous `tests/context` correspondants vérifient réellement des objets injectés et des erreurs de liaison. Il faut relier chaque règle à son test comportemental éventuel sans compter les deux comme deux preuves d'intégration live.
- Mise à jour de la grille de lecture A2 : (a) test unitaire de contrat/donnée ; (b) test comportemental d'un sous-système en processus avec doubles ; (c) intégration en processus traversant le Scheduler/EventBus avec composants ou backends de démonstration ; (d) chemin vivant avec backend réel et environnement déclaré. Les catégories (b) et (c) sont des preuves comportementales, mais ne doivent pas être promues en (d) par simple nommage « live », « smoke » ou par un booléen dans un rapport.
- Sur la finalité des attributs avancés, le constat reste circonscrit : les tests ComponentProxy vérifient l'instrumentation des opérations et du cycle de vie, mais ne couvrent pas les hooks d'accès génériques prescrits par la référence. L'écart entre doctrine historique et implémentation doit rester une question d'audit à trancher après inventaire, pas une correction automatique ni une raison d'intercepter chaque lecture.
- L'arbre Git au HEAD ne contient toujours aucun `dependency.txt` ; seul `config/requirements-qdrant-client-0271.txt` est présent comme manifeste de dépendance identifié. La divergence locale/versionnée n'est pas résolue.
- Aucun code, test, configuration, dépendance ou workflow n'a été modifié. Ruff, Pyright et pytest n'ont pas été exécutés. A2 reste ouverte : inventaire de tests non terminé, surfaces d'accès objet restantes à examiner, divergence de manifeste et réconciliation des règles historiques toujours en attente.


### 2026-12-06 — A2 : audit ciblé des accès aux attributs, proxys et remontées d'information

- HEAD revérifié sur `docs/unification-027x` : `5687eb7e5d4575f99337a63d95291ca749cf94d6`. Le contrat lu avant mise à jour est le blob `2cd16374cde2a4aebee153e762c589354152249a`. La référence normative `doc/history/code-rules/code_rule.md` est le blob `a781937f715ac0f84e8e8f0380624c095998f0a1` ; sa section « Instrumentation native » (lignes 66–88) prescrit explicitement que chaque composant soit exposé par `ComponentProxy`, chargé d'intercepter les accès, de publier des événements et de préserver l'isolation.
- Relecture directe de `src/runtime/component.py` : `ComponentProxy` intercepte actuellement les opérations de cycle de vie, les événements émis par `tick()`, les messages cellulaires et les demandes de contexte. Il mesure les dispatchs (début, succès, échec, annulation, durée et opérations en vol) puis expose ces statistiques dans le résultat de `context()`. Il utilise deux accès dynamiques ciblés : `getattr(real, "name", ...)` à la construction et `getattr(real, "on_cell_message", None)` pour découvrir le callback facultatif. En revanche, il ne définit pas `__getattribute__`, `__getattr__`, `__setattr__` ou `__delattr__`, et ne délègue pas génériquement les lectures/écritures d'attributs vers le composant réel.
- Le test `tests/runtime/test_component_proxy.py` confirme les comportements déjà recensés (tick round-trip, erreur locale, contexte corrélé, broadcast cellulaire, états et statistiques de dispatch), mais ne teste toujours pas la transparence d'accès aux attributs, leur contrôle, leur instrumentation ou leur remontée individuelle. L'écart entre la prescription normative et la surface réelle du proxy est donc désormais confirmé sur le code et son test principal ; il ne faut ni le déclarer conforme ni ajouter automatiquement une interception globale avant d'avoir défini précisément les accès qui doivent être contrôlés.
- Relecture des surfaces noyau : `Scheduler` expose une propriété lecture seule `running`, qui retourne simplement son état interne. `Dispatcher` et `EventBus` exposent des méthodes explicites ; aucun hook générique d'accès aux attributs n'a été relevé dans ces classes. L'EventBus assure bien les abonnements de composants, la livraison ciblée/broadcast, request/reply et la gestion des blocs memfd : il s'agit de capacités explicites du bus, pas d'une instrumentation déclenchée à chaque accès Python.
- Dans les modules runtime examinés, `RouteRuntimeManager` expose notamment `controlfs_root` et `runtime_root` par propriétés de lecture ; elles présentent des valeurs de configuration stables. Les handlers ControlProxy utilisent des contrats d'entrée, des fonctions injectées et des résolveurs ciblés (`import_module`, `getattr`, vérification `callable`) pour joindre le provider. Ces mécanismes relèvent de l'adaptation explicite et du contrôle d'une frontière d'exécution, pas d'une interception générale des attributs des composants.
- Les modèles de requêtes runtime utilisent des dataclasses gelées, `__post_init__` et parfois `object.__setattr__` pour normaliser/protéger des mappings. Cela correspond à la construction et à la validation de données immuables ; ce n'est ni un descripteur Python ni une propriété calculée. Aucun `__get__`, `__set__`, `__delete__`, `__getattribute__` ou `__setattr__` personnalisé n'a été trouvé dans les surfaces centrales ciblées de ce relevé. Cette observation est limitée aux fichiers lus, elle ne vaut pas inventaire exhaustif des 429 sources Python.
- Point de vigilance distinct, à classer pour le contrôle Pyright et la sûreté d'exécution : `ContextEngine` accepte actuellement plusieurs dépendances typées `object`, construit ses helpers en essayant plusieurs signatures et utilise `hasattr/getattr` pour découvrir `collect`, `reduce` et `build`. Les appels sont essayés avec plusieurs ensembles d'arguments en interceptant `TypeError`. Un `TypeError` émis à l'intérieur du constructeur ou de la méthode peut être confondu avec une incompatibilité de signature et provoquer une nouvelle tentative ; si la méthode a déjà produit un effet, celui-ci pourrait être répété. Il faut examiner les consommateurs et les compatibilités historiques avant de remplacer ce mécanisme par des Protocols/fabriques explicites. Ce constat est un risque de contrôle d'exécution et de typage, pas une justification pour ajouter `__getattr__` au moteur.
- Lecture de la finalité validée des attributs avancés : les exemples réels se répartissent entre (1) propriétés simples de lecture pour exposer un état stable (`Scheduler.running`, chemins du RouteRuntimeManager), (2) callbacks et capacités découverts à des frontières explicites, (3) métadonnées validées à la construction, et (4) instrumentation d'opérations déjà instrumentées dans ComponentProxy. La remontée d'informations vers les couches responsables, le contrôle de l'exécution et la verbosité doivent rester les critères de choix. Une lecture ordinaire ne doit pas produire automatiquement un événement ou une mesure ; les accès instrumentés doivent être limités aux points où ils apportent une information exploitable ou appliquent une politique.
- Conclusion intermédiaire : l'implémentation actuelle fournit une instrumentation explicite du cycle de vie et des dispatchs, mais pas l'interception des accès aux attributs décrite littéralement par `code_rule.md`. Il reste à déterminer si cette prescription doit être matérialisée par une délégation instrumentée bornée dans `ComponentProxy`, par des interfaces explicites d'accès/contrôle, ou si certains passages historiques doivent être précisés après confrontation aux décisions récentes. Aucune option n'est adoptée à ce stade.
- `code_rule_review: done`; `code_rule_update_required: false` pour ce relevé d'audit : il n'introduit aucune technique nouvelle et ne justifie pas encore de modifier la référence normative. La contradiction est enregistrée pour la phase C.
- Aucun code Python, test, configuration, dépendance ou workflow n'a été modifié. Ruff, Pyright et pytest n'ont pas été exécutés. A2 reste ouverte ; prochaine étape : poursuivre l'inventaire des mécanismes objet et des tests au-delà des surfaces centrales ciblées, puis terminer la matrice des familles de tests et réconcilier les divergences avant B.


### 2026-12-06 — A2 : premier recensement structurel et typologie des 501 tests de règles

- HEAD vérifié avant relevé : `9b11020f7bab679c9e14921451e52e5e0dcd2427`. Contrat lu : blob `584a4138343718060b42eec87e18529c3d331b39`. Référence `doc/history/code-rules/code_rule.md` : blob `a781937f715ac0f84e8e8f0380624c095998f0a1`.
- L'arbre Git récursif complet (non tronqué) confirme 501 fichiers Python dans `tests/rules/` et 616 autres fichiers Python de tests hors de ce répertoire. Une correspondance exacte de basename après retrait du suffixe `_rule` a été trouvée pour 269 des 501 fichiers. Ce rapprochement est un indicateur de navigation seulement : il ne prouve ni équivalence de périmètre, ni exécution, ni complémentarité de couverture.
- Répartition des 501 fichiers selon le numéro de phase détecté dans leur nom (heuristique de nommage, non couverture) : 93 sans numéro détectable ; les familles historiques sont généralement à un fichier par phase ; les phases récentes sont très concentrées : 0271 = 6, 0272 = 11, 0273 = 3, 0274 = 5, 0275 = 10, 0281 = 9, 0282 = 10, 0283 = 10, 0284 = 16, 0285 = 8, 0286 = 12, 0287 = 138. Le seul poids de 0287 représente une part majeure du corpus et impose de le sous-classer par sous-phase/sujet plutôt que de le traiter comme un seul bloc.
- Les mots du nom de fichier se recouvrent : 36 noms contiennent `smoke`, 40 `audit`, 20 `plan`, 10 `acceptance`, 31 `contract`, 19 `readiness`, 8 `closure`, 12 `compatibility`, 7 `boundary`, 8 `integration` et 26 `live`. Ces nombres ne sont pas des catégories exclusives et ne constituent pas une mesure de preuve. Le nom « smoke », « live », « acceptance » ou « audit » ne suffit pas à qualifier ce que le test exécute.
- Échantillonnage direct des sources : la catégorie dominante dans les fichiers examinés est le contrôle documentaire/textuel. Ces tests lisent source, architecture, règle, manifeste, changelog ou rapport et vérifient des marqueurs présents/absents. Exemples : `test_controlproxy_active_routes_rule.py`, `test_scheduler_owned_runtime_component_lifecycle_0254_rule.py`, `test_scheduler_owned_runtime_registry_0257_rule.py`, `test_scheduler_runtime_bootstrap_registry_attachment_0258_rule.py`, `test_github_research_love_externally_managed_component_binding_0287_r16_r60_rule.py`, `test_github_research_love_durable_component_composition_0287_r16_r63_rule.py`, `test_route_generation_lifecycle_rule.py`, `test_source_candidate_phase7_closure_report_rule.py` et plusieurs règles de smoke. Ils verrouillent utilement une intention ou une frontière, mais ne prouvent pas à eux seuls le comportement de la fonction.
- Contrôles AST/structurels : `test_code_rule_compliance.py` est le contrôle transversal principal identifié et comporte exactement quatre tests : whitelist d'import externe, dataclasses gelées dans contracts, absence d'import backend dans Scheduler, isolation de l'import OpenVINO. Il analyse les sources avec `ast.parse`/`ast.walk`. `test_route_proxy_runtime_minimal_0130_rule.py` ajoute une inspection AST ciblée des imports d'un module runtime. Les autres contrôles AST éventuellement présents dans le corpus restent à recenser ; l'échantillon ne permet pas de prétendre qu'il n'en existe que cinq.
- Tests comportementaux inclus dans `tests/rules` : `test_scheduler_handler_contract_0287_r16_r26_r1_rule.py` importe réellement le contrat handler et vérifie métaclasse, construction du descripteur, notices par sink injecté, rejet des déclarations incomplètes et champs inconnus ; il combine donc preuve comportementale et assertions documentaires. Ce cas montre qu'un fichier `*_rule.py` ne doit pas être automatiquement classé comme simple test textuel.
- Tests de smoke/réalité : `test_event_bus_cell_lens_live_bridge_0284_rule.py` contrôle les marqueurs source/documents/rapport et lit `live_path_uses_real_backend: true`, mais ne lance pas lui-même le chemin live ; le booléen du rapport n'est pas une preuve d'exécution. `test_fake_laboratory_existing_scheduler_closed_loop_smoke_0274_rule.py` verrouille la composition et les non-objectifs par lecture de source et de documents ; la preuve comportementale de boucle se trouve dans le test dédié hors `tests/rules`, déjà analysé séparément, et repose sur des exécutants Qdrant de démonstration. `test_qdrant_real_closed_loop_smoke_0283_rule.py` vérifie surtout les gardes et marqueurs du runner, pas une exécution réelle du backend dans ce fichier.
- Certains fichiers mélangent plusieurs types de preuve. Il faut donc conserver une classification multi-étiquettes par fichier (documentation, AST, comportement, intégration, chemin vivant) et relier explicitement le test de règle à son éventuel test compagnon hors `tests/rules`. Une simple partition par suffixe ou par mots-clés serait trompeuse.
- Défaut documentaire confirmé : `tests/rules/test_e5_code_rule_alignment.py` lit `doc/code-rules/code_rule.md`, alors que la référence présente dans l'arbre est `doc/history/code-rules/code_rule.md`. Il contrôle aussi d'anciennes formulations de la règle et des marqueurs E5. Il faut examiner les autres chemins documentaires obsolètes et traiter ce test lors de la réconciliation globale, pas le corriger isolément pendant A2.
- Divergences d'architecture déjà relevées confirmées dans les tests de règle : 0254 affirme « EventBus remains observation-only » ; 0284 et 0274 reprennent des formulations équivalentes dans rapports/documents ; 0106 vérifie au contraire le contrat courant de transport CELL_MESSAGE et observation. Les tests de règle sont donc aussi des points de propagation d'anciennes décisions. La résolution doit se faire par portée fonctionnelle en C, sans remplacer aveuglément toutes les occurrences « observation-only ».
- Premier bilan : le répertoire `tests/rules` est un ensemble mixte de gardes documentaires, de quelques contrôles structurels transversaux ou ciblés, de tests comportementaux ponctuels et de tests de phase. Le nombre 501 ne peut pas être présenté comme 501 règles exécutables AST ou 501 preuves de comportement. La matrice doit maintenant être complétée par lots, en priorité les 138 fichiers 0287 et les 93 fichiers sans numéro, puis par les tests compagnons et les chemins vivants réellement exécutés.
- Aucun code Python, test, configuration, dépendance ou workflow n'a été modifié. Ruff, Pyright et pytest n'ont pas été exécutés. A2 reste ouverte ; prochaine étape : sous-classer le corpus 0287 (r16-r66 et autres séries) par preuve et dépendances, puis les fichiers sans numéro et les tests compagnons.


### 2026-12-06 — A2 : sous-classement du corpus 0287 (138 fichiers de règles)

- HEAD lu avant le lot : `b6ceca2cf1bbfe4cbfd295b720c9df2cd66fdc45`; contrat blob `14011cd06c0170c4d3feb45187dc06f515a4247a`; référence normative `code_rule.md` blob `a781937f715ac0f84e8e8f0380624c095998f0a1`. Arbre Git récursif non tronqué.
- Les 138 fichiers `tests/rules/*0287*.py` se répartissent par lignées de nommage en 38 fichiers 0287 sans suffixe rN, 51 fichiers r5 à r15, et 49 fichiers r16 et suivants. Cette répartition décrit l'historique de la série, pas des classes de preuve.
- 72 fichiers sur 138 ont un compagnon exact dans un autre sous-répertoire de `tests/` lorsque l'on retire `_rule` du basename ; 66 n'ont pas de compagnon à basename exact. Ce rapprochement ne repère pas les tests compagnons nommés autrement et ne prouve pas qu'un compagnon exact couvre toutes les assertions de la règle.
- La famille initiale 0287 (38 fichiers) traite surtout l'ingestion GitHub/ProjectV2, les artefacts/actions, l'admissibilité de recherche, les cycles de publication, les spécialistes, les preuves multi-laboratoires et la fermeture du workflow. L'échantillon comprend à la fois des règles textuelles et des tests de comportement véritables. Exemples comportementaux : `test_build_github_actions_artifact_scan_config_0287_rule.py` importe les fonctions de construction/chargement et teste écriture, mode plan et refus d'alignement ; `test_github_projectv2_repository_owner_adapter_0287_rule.py` injecte un transport GraphQL, vérifie la normalisation et l'échec fermé ; `test_github_ready_run_research_admissibility_assembly_0287_rule.py` exerce l'assemblage avec dépendances remplacées ; `test_github_research_love_complete_closed_loop_0287_rule.py` teste l'ordre des étapes, l'arrêt sur inadmissibilité et la publication/fermeture avec fonctions injectées. Ces tests sont comportementaux sous doubles, non des intégrations avec GitHub réel.
- La lignée r5-r15 (51 fichiers) se concentre sur la compatibilité des artefacts, les bundles Projects, les adaptateurs E5/Qdrant/PostgreSQL, les fabriques runtime, les leases et les compositions de smoke. L'échantillon de règles consulté est majoritairement textuel : lecture des sources, configurations, rapports, documents et vérification de marqueurs. Même lorsqu'un test s'intitule `live`, `smoke` ou `readiness`, il ne lance souvent pas le backend ; il verrouille le contrat du runner ou de la composition. Les tests compagnons apportent parfois une preuve comportementale distincte.
- La lignée r16 et suivantes (49 fichiers) porte principalement sur la formalisation du Scheduler, les tâches, les handlers, la reprise/dispatch, les fabriques et ports runtime, la composition de composants durables, l'exécution SQL et le service OpenRC. Les règles r16-r28 à r16-r66 lues dans cet échantillon sont surtout des vérifications textuelles de sources et documents ; par exemple les règles r16-r28/r29/r30/r33 et r16-r57/r60/r64 ne construisent pas elles-mêmes le sous-système qu'elles décrivent. Elles verrouillent les frontières déclarées et l'absence de certains mécanismes.
- Les tests compagnons montrent une gradation de preuve qu'il faut conserver :
  - `tests/kernel/test_scheduler_task_admission_0287_r16_r30.py` exerce directement l'admission des tâches, la réservation, la stabilité de l'ordre, les délais, les budgets, le retry/backoff et l'influence des cellules matérielles fraîches/obsolètes. C'est une preuve comportementale du sous-système Scheduler en processus, pas un test de service de production.
  - `tests/context/test_github_research_love_externally_managed_runtime_0287_r16_r48_r49.py` utilise SQLite en mémoire et un EventBus réel en processus pour vérifier la persistance/relecture idempotente et la publication des notices du handler en cellules sur le bus canonique. C'est une intégration locale ciblée ; elle ne prouve pas un chemin PostgreSQL/Qdrant/OpenVINO réel.
  - `tests/context/test_github_research_love_openrc_scheduler_service_0287_r16_r57.py` vérifie le séquencement et l'arrêt coopératif avec Scheduler/Runtime de test ; cela ne prouve pas le démarrage du service OpenRC sur l'hôte ni un backend réel.
  - `tests/context/test_github_research_love_externally_managed_component_binding_0287_r16_r60.py` vérifie la réutilisation des composants injectés, l'alignement et la fermeture en ordre inverse avec dépendances remplacées ; preuve de frontière de composition, pas démarrage de la pile complète.
  - `tests/context/test_github_research_love_durable_component_composition_0287_r16_r63.py` vérifie la présence des ports non observationnels dans le bundle d'exécution ; il s'agit d'une preuve contractuelle en processus très ciblée.
  - `tests/context/test_github_research_love_postgresql_execution_core_0287_r16_r64.py` vérifie la réutilisation de transactions/adaptateurs partagés et le refus d'une fabrique absente ; le test utilise des dépendances de test/injectées et ne constitue pas un essai d'accès à une instance PostgreSQL de production.
- Un contraste utile apparaît dans la paire `test_scheduler_task_admission_0287_r16_r30_rule.py` / `tests/kernel/test_scheduler_task_admission_0287_r16_r30.py` : la règle fixe les frontières par lecture de texte, le compagnon apporte les assertions de comportement. Les deux sont complémentaires, mais ne doivent pas être comptés comme deux contrôles AST ou comme deux preuves de chemin vivant.
- Dans les fichiers 0287 examinés, aucun contrôle AST n'a été identifié. Les contrôles de règles 0287 utilisent essentiellement lecture de fichiers/chaînes et, dans une minorité, import/exécution de fonctions avec pytest, monkeypatch, tmp_path ou subprocess sur des scripts temporaires. Cette conclusion est limitée aux fichiers consultés dans ce lot ; elle ne prétend pas remplacer un balayage AST automatisé des 138 fichiers.
- Conclusion de lot : la famille 0287 est principalement une suite de verrouillages documentaires/textuels des frontières et des assemblages, accompagnée de tests comportementaux sous doubles et de tests d'intégration locale ciblés. Elle n'est pas une suite de 138 règles statiques générales, et les termes « live », « durable », « real » ou « smoke » dans les noms/rapports ne doivent pas surclasser la preuve réellement exécutée.
- Aucun test n'a été lancé pendant cet audit ; les descriptions ci-dessus proviennent de la lecture des sources de tests. Ruff, Pyright et pytest n'ont pas été exécutés. Aucun code, test, configuration, dépendance ou workflow n'a été modifié.
- A2 reste ouverte. Prochaine étape : examiner les 93 fichiers de règles sans numéro de phase détectable, poursuivre le repérage des chemins documentaires obsolètes et des contrôles AST au-delà de l'échantillon, puis consolider la matrice des tests compagnons et des chemins vivants avant la réconciliation C.


### 2026-12-07 — A2 : audit des fichiers de règles sans numéro de phase

- HEAD vérifié avant relevé : `0549897894798fa7a1043430a57f8bfa316d7455`. Contrat blob lu : `ece4ddd76ebd1ffecd6894b40e50587cb99c9c73`. Référence normative `doc/history/code-rules/code_rule.md` : blob `a781937f715ac0f84e8e8f0380624c095998f0a1`. Arbre Git complet non tronqué ; 501 fichiers Python dans `tests/rules/`.
- Correction de méthode sur le décompte précédent : 93 fichiers n'ont pas de marqueur numérique de quatre chiffres dans leur nom. Cinq de ces noms indiquent toutefois explicitement une phase textuelle (`phase6`, `phase7`, `phase9` ou `phase10`). Le corpus contient donc 88 fichiers réellement sans phase explicite et 5 fichiers avec phase explicite non normalisée sur quatre chiffres. Le nombre 93 reste le décompte « sans marqueur quatre chiffres », mais ne doit pas être présenté comme 93 fichiers sans phase. Cette distinction remplace l'heuristique précédente.
- Sur les 93 fichiers sans marqueur quatre chiffres, 63 possèdent un compagnon exact hors de `tests/rules/` après retrait du suffixe `_rule`. Pour les 88 fichiers réellement sans phase explicite, 60 ont un compagnon exact. L'absence de correspondance exacte ne signifie pas absence de tests compagnons : certains tests sont regroupés sous un autre nom ou dans un module de sous-système.
- Répartition thématique des 93 fichiers sans marqueur quatre chiffres (catégories exclusives établies par préfixe du nom, donc outil de navigation et non classification de preuve) :
  - 31 `source_candidate` (dont les 3 fichiers explicitement nommés phase6/phase7) ;
  - 19 autour de Cell Lens, cellules et visualisation (dont phase9/phase10) ;
  - 15 autour du transport route, frames, mmap/rings et routeproxy ;
  - 12 autour de ControlProxy, ControlFS et baby-fork ;
  - 9 autour de documentation et politiques de dépôt ;
  - 7 autres (dont conformité code_rule, alignement E5, runtime fake et surfaces Scheduler/route).
- Les règles `source_candidate` constituent la plus grosse famille : les 31 ont un compagnon exact. L'échantillon consulté montre que les règles contrôlent surtout les limites de responsabilité (local-only, lecture seule, mutation distante derrière garde, absence de réseau/processus, absence de modification Scheduler) par lecture des sources et manifestes. Les compagnons apportent des preuves comportementales séparées : `tests/context/test_source_candidate_decision_audit.py` vérifie les rapports déterministes et le CLI avec `tmp_path` ; `tests/context/test_source_candidate_external_probe_bundle.py` teste copie, chemins relatifs, refus de mismatch et rendu stable ; `tests/context/test_source_candidate_github_adapter.py` exerce un faux adaptateur et le verrou de mutation. Ces preuves sont locales et simulées, pas des opérations GitHub distantes.
- La famille Cell Lens/cellules juxtapose contrats d'observation et comportement des lecteurs. Exemple : `test_cell_snapshot_journal_reader_rule.py` verrouille schéma versionné, replay/tail, comportement best-effort et absence de renderer/réseau ; son compagnon `tests/context/test_cell_snapshot_journal_reader.py` exerce le replay JSONL ordonné, lignes invalides, mode strict, fichier absent et tail incomplet avec fichiers temporaires. C'est un test de comportement du lecteur local, pas une preuve de transport distant ni de rendu VisPy.
- Les règles ControlProxy/ControlFS et route sont principalement des vérifications textuelles de périmètre, manifestes, schémas et non-objectifs. Leurs compagnons peuvent néanmoins traverser des mécanismes locaux concrets : `tests/test_controlproxy_active_routes.py` matérialise des routes, vérifie le no-op de réconciliation et accepte une frame via mmap ; `tests/test_fake_runtime_replace_semantics.py` vérifie le remplacement de fichiers de routes lors d'exécutions répétées. Ces tests sont des intégrations locales avec fichiers/mmap et objets de test, pas une preuve d'IPC interprocessus ou d'un service système complet.
- Les règles documentaires et d'outillage (migration Markdown, politique SVG, génération d'artefacts, README, DOT) vérifient surtout les chemins, la portée locale et l'absence de modifications non autorisées. Les assertions utilisant `tmp_path` ou l'import d'un outil démontrent ponctuellement un comportement de script, mais ne deviennent pas pour autant des contrôles AST ou des intégrations runtime.
- Contrôles AST identifiés dans ce groupe : `test_code_rule_compliance.py` contient quatre tests transversaux basés sur `ast.parse`/`ast.walk` (imports externes autorisés, dataclasses gelées dans contracts, imports Scheduler, isolation d'import OpenVINO). Les autres fichiers de ce lot directement échantillonnés ne contiennent pas d'analyse AST. Le contrôle AST ciblé `test_route_proxy_runtime_minimal_0130_rule.py` est numéroté et appartient à un autre lot ; il ne doit pas être compté parmi les 88 fichiers sans phase.
- Défaut documentaire confirmé et toujours non corrigé : `test_e5_code_rule_alignment.py` lit `doc/code-rules/code_rule.md`, chemin absent dans l'arbre ; la référence présente est `doc/history/code-rules/code_rule.md`. Ce test vérifie aussi des formulations historiques. Il doit être rapproché de la référence normative actuelle lors de la réconciliation C, pas corrigé isolément pendant A2.
- Les fichiers `test_cell_observation_event_adapter_rule.py`, `test_cell_recorder_handoff_rule.py`, `test_cell_snapshot_browser_view_rule.py` et `test_cell_snapshot_sse_server_rule.py` décrivent des adaptateurs/lecteurs d'observation. Leurs assertions « observation-only » ont une portée locale aux surfaces de lecture et ne doivent pas être généralisées au contrat de l'EventBus canonique, qui transporte aussi les messages cellulaires. La distinction de portée doit rester explicite dans la réconciliation des règles EventBus en C.
- Bilan : le groupe sans phase est hétérogène et majoritairement constitué de contrats textuels spécialisés, mais ses compagnons exacts apportent souvent des preuves comportementales utiles. La présence d'un compagnon ne suffit pas à en faire une preuve de chemin vivant ; les échantillons examinés utilisent principalement fichiers temporaires, faux adaptateurs, SQLite ou sous-systèmes en processus. Aucun test de cette famille n'a été exécuté pendant l'audit.
- Aucun code Python, test, configuration, dépendance ou workflow n'a été modifié. Ruff, Pyright et pytest n'ont pas été exécutés.
- A2 reste ouverte. Prochaine étape : compléter l'inventaire des contrôles AST dans l'ensemble du corpus, poursuivre le relevé des chemins documentaires obsolètes et confronter les tests historiques EventBus/Scheduler aux contrats actuels ; la réconciliation C ne commencera qu'une fois cette cartographie terminée.


### 2026-12-07 — A2 : premier inventaire AST et contrôle structurel ciblé

- HEAD vérifié avant le relevé : `36a8906e78fde2c41684d05f531bafc7e89ae1bb` sur `docs/unification-027x`. L'arbre Git récursif est complet (`truncated=false`) et contient toujours 501 fichiers Python dans `tests/rules/`. Le contrat avant mise à jour est le blob `2b3bd0aeb10358f2c0f31605bf9c56f831d684d5` ; la référence normative relue est `doc/history/code-rules/code_rule.md`, blob `a781937f715ac0f84e8e8f0380624c095998f0a1`.
- Contrôle transversal confirmé dans `tests/rules/test_code_rule_compliance.py` : quatre fonctions de test utilisent `ast.parse` et `ast.walk` pour contrôler (1) les imports externes autorisés, (2) le caractère gelé des dataclasses de `contracts`, (3) les imports interdits dans Scheduler et (4) l'isolation d'OpenVINO. Le contrôle parcourt les sources sous `src/`, mais ne contrôle pas les hooks d'accès, les contrats d'instanciation ou la propriété du cycle de vie.
- Contrôle ciblé confirmé dans `tests/rules/test_route_proxy_runtime_minimal_0130_rule.py` : un test analyse avec `ast.parse`/`ast.walk` les imports du module `route_proxy_runtime_minimal.py` et refuse une liste d'importations. Les autres tests de ce fichier vérifient des marqueurs textuels et le manifeste. Le contrôle est donc mixte, mais une seule fonction de test y apporte une inspection AST.
- Le bilan directement confirmé est de cinq fonctions de test AST réparties dans deux fichiers de règles. Ce nombre est un minimum vérifié, pas un décompte exhaustif du corpus. L'arborescence ne fait apparaître que ces deux noms explicitement AST/structurels ; plusieurs fichiers dont le nom évoque les imports ou les frontières ont été lus et utilisent en réalité des recherches de chaînes, des positions de texte et des marqueurs documentaires. Échantillon vérifié : règles Python 3.14 dynamic import, imports paresseux Qdrant 0283, frontière EventBus 0106, frontière spécialiste 0110, route bridge 0112 et dépôt Projects 0284 ; aucune n'utilise AST.
- La recherche de code GitHub par `ast.parse`, `ast.walk`, `NodeVisitor` et `import ast` a retourné zéro résultat avec un index signalé incomplet. Elle ne permet donc pas de conclure à l'absence d'autres usages AST dans le corpus. Un balayage intégral exigerait la lecture du contenu des 501 fichiers ou un index de code fiable ; le relevé actuel doit rester qualifié de premier inventaire structurel, et non de recensement global terminé.
- Distinction à conserver pour la suite : (a) AST réel, qui inspecte des nœuds syntaxiques ; (b) inspection lexicale/textuelle, qui lit les sources mais cherche des fragments/positions ; (c) comportement pytest, qui importe et exécute du code ; (d) preuve d'intégration ou de chemin vivant. Une assertion textuelle sur `import` ou un rapport ne devient pas un contrôle AST.
- Aucun test n'a été exécuté pendant ce relevé. Ruff, Pyright et pytest n'ont pas été exécutés. Aucun code Python, test, configuration, dépendance ou workflow n'a été modifié. Pas de workflow CI à ajouter dans `autodoc`, conformément à la politique déjà établie.
- `code_rule_review: done`; `code_rule_update_required: false` : le relevé ne propose aucune technique de programmation nouvelle et ne justifie pas une modification de la référence normative. A2 reste ouverte. Prochaine étape : poursuivre le balayage structurel avec une méthode de contenu fiable, inventorier les chemins documentaires obsolètes au-delà du cas E5, puis réconcilier la portée des formulations EventBus/Scheduler avant C.


### 2026-12-07 — A2 : références documentaires mortes et portée EventBus/Scheduler

- HEAD de départ vérifié : `a8d431e478d95e0e9ddb8b95988c3f3eadc59d85` sur `docs/unification-027x`. L'arbre Git récursif est complet (`truncated=false`, 6 190 entrées). Le contrat avant mise à jour est le blob `78377dd993241d5f6f56bf8417049a6596bf7e0b` ; la référence normative relue précédemment reste `doc/history/code-rules/code_rule.md`.
- Neuf références de fichiers absents ont été confirmées dans cinq règles : (1) `test_e5_code_rule_alignment.py` vise `doc/code-rules/code_rule.md`, alors que la référence est sous `doc/history/code-rules/` ; (2) la règle 0254 vise `doc/architecture/SCHEDULER_OWNED_RUNTIME_COMPONENT_LIFECYCLE_0254.md`, déplacé sous `doc/history/architecture/` ; (3) la règle 0257 vise `doc/architecture/SCHEDULER_OWNED_RUNTIME_REGISTRY_0257.md`, déplacé sous `doc/history/architecture/` ; (4–5) la règle 0274 vise le document sous `doc/architecture/` et le DOT sous `doc/docs/architecture/runtime/`, alors que les deux sont sous `doc/history/architecture/` et `doc/history/docs/architecture/runtime/` ; (6–9) la règle 0284 vise l'architecture, le DOT, le manifeste et le changelog dans leurs anciens emplacements `doc/architecture/`, `doc/manifests/` et `doc/`, alors que les quatre ressources sont désormais sous `doc/history/architecture/`, `doc/history/manifests/` et `doc/history/legacy-root/`. Les chemins ont été comparés à l'arbre Git complet, pas seulement déduits des noms.
- Ces références sont dans les tests de règles, donc leur lecture de fichiers échouerait si les fonctions concernées étaient exécutées dans l'état actuel du dépôt. Aucun test n'a été exécuté pour confirmer le résultat d'exécution ; il s'agit d'une conclusion statique sur l'absence des chemins. Le cas E5 et les quatre familles 0254/0257/0274/0284 sont à traiter ensemble en C, en décidant si les tests historiques doivent pointer vers les archives ou être remplacés par des contrats actifs. Ne pas réparer ces chemins individuellement pendant A2.
- Portée EventBus : le modèle exécutable 0254 expose `eventbus_observation_only=True` et son validateur refuse la valeur contraire ; la règle 0254 attend également la formule « EventBus remains observation-only ». Le registre 0257 conserve le même champ et le même verrou dans son validateur et son test comportemental. Ces deux cas expriment donc une propriété globale du bus dans des modèles déclaratifs/validateurs, et pas uniquement la passivité d'un adaptateur.
- La règle et le document 0274 répètent « EventBus remains observation-only » dans le périmètre d'un smoke de laboratoire existant-Scheduler. Le test compagnon 0274 est une intégration locale avec Scheduler et exécutants de démonstration ; ce verrou documentaire ne prouve pas que le bus canonique ne transporte aucun message.
- Le bridge Cell Lens 0284 est, lui, réellement un consommateur passif : il s'abonne à l'EventBus, observe le flux, journalise les messages et n'introduit pas d'effet de contrôle. Son rapport indique `eventbus_observation_only: true`, mais cette clé décrit vraisemblablement le rôle du bridge/du patch, pas la capacité du bus ; son nom est trop ambigu. Le code du bridge reconnaît explicitement les événements `CELL_MESSAGE` et conserve source/destination. Sa règle pointe en outre vers quatre chemins documentaires absents, énumérés ci-dessus.
- Les formulations 0106, 0110 et 0112 sont historiques ou rattachées à des frontières spécialisées (route, spécialiste, plan de données). La règle 0106 vérifie désormais aussi le contrat actuel qui affirme transport cellulaire et observation ; il faut donc conserver la distinction entre la frontière route/mmap, les adaptateurs d'observation et le bus canonique. Ces formulations ne peuvent pas être lues comme une règle globale unique.
- Contrat courant relu : `doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md`, blob `5570d137b1a107c91840492bbaa4e408a5976b02`. Il définit EventBus comme transport local canonique et surface d'observation, avec `CELL_MESSAGE` ciblé/broadcast, request/reply et séparation d'avec l'autorité d'orchestration Scheduler. La divergence 0254/0257 est donc réelle au niveau du champ et du validateur, et non une simple différence de vocabulaire.
- Ownership Scheduler : le modèle 0254 affirme que Scheduler instancie et gère le cycle de vie, mais le registre 0257 indique `instantiates_components=False` et ne fait que projeter les surfaces réutilisables. Le chemin concret Launcher déjà relevé construit le Scheduler, charge les composants, crée/enregistre les `ComponentProxy` et les démarre ; il contredit une lecture littérale « Launcher bootstrap-only » si celle-ci exclut la construction/découverte/démarrage. Cette divergence doit être rapprochée du service OpenRC injectant un Scheduler existant et de la composition durable 0287 avant arbitrage.
- A2 reste ouverte. Aucun code, test, document historique, configuration, dépendance ou workflow applicatif n'a été corrigé dans ce lot ; seul le contrat opérationnel sera mis à jour. Aucun test, Ruff ou Pyright n'a été exécuté. Pas d'ajout de CI ni de dépendance.


## A2 — balayage complémentaire des références documentaires dans les règles (2026-12-07)

### Périmètre et méthode de ce relevé

- HEAD de départ revérifié : `e575495d92e1765f804601c96d9aa2a91bcee71d`, branche `docs/unification-027x`.
- Arbre Git récursif complet : 6 839 entrées, 6 190 blobs, `truncated=false`.
- Corpus : 501 fichiers Python dans `tests/rules/`, plus 616 fichiers Python de tests hors de ce répertoire.
- Un premier sous-ensemble ciblé de 40 fichiers `tests/rules/` a été lu directement. La sélection est fondée sur les noms (architecture, documentation, manifest, smoke, alignment, Scheduler, EventBus, Cell Lens, code_rule, README) ; elle ne constitue pas un balayage exhaustif des 501 fichiers.
- Les chaînes de chemins ont été comparées à l'arbre Git exact. Les références littérales de répertoires, les chemins construits dynamiquement et les mentions narratives doivent être distingués des chemins de fichiers réellement ouverts. Les absences ci-dessous sont des constats statiques ; aucun test n'a été exécuté.

### Références historiques dont le fichier existe désormais sous doc/history/

Le relevé confirme que plusieurs tests continuent à viser les anciens emplacements alors que le fichier est présent dans l'archive. Exemples vérifiés :

| Référence utilisée par le test | Fichier réellement versionné |
|---|---|
| `doc/ARCHITECTURE_LAYERS.md` | `doc/history/legacy-root/ARCHITECTURE_LAYERS.md` |
| `doc/architecture/CURRENT_ARCHITECTURE_STATE_0154.md` | `doc/history/architecture/CURRENT_ARCHITECTURE_STATE_0154.md` |
| `doc/docs/architecture/runtime/174_rebuilt_runtime_global_current_state.dot` | `doc/history/docs/architecture/runtime/174_rebuilt_runtime_global_current_state.dot` |
| `doc/smoke/BABY_FORK_CONTEXT_SMOKE_PROJECT.md` | `doc/history/smoke/BABY_FORK_CONTEXT_SMOKE_PROJECT.md` |
| `doc/manifests/MANIFEST_PART12_1_BABY_FORK_SMOKE_PROJECT_CONTEXT_FLOW.md` | `doc/history/manifests/MANIFEST_PART12_1_BABY_FORK_SMOKE_PROJECT_CONTEXT_FLOW.md` |
| `doc/manifests/MANIFEST_PART10_7_CELL_LENS_ALL_VIEW_LAUNCH_PROFILES.md` | `doc/history/manifests/MANIFEST_PART10_7_CELL_LENS_ALL_VIEW_LAUNCH_PROFILES.md` |
| `doc/maintenance/ROADMAP_B_CELL_LENS_INSERTION.md` | `doc/history/maintenance/ROADMAP_B_CELL_LENS_INSERTION.md` |
| `doc/docs/architecture/CELL_LENS_ARCHITECTURE.md` | `doc/history/docs/architecture/CELL_LENS_ARCHITECTURE.md` |
| `doc/code-rules/CELL_LENS_OBSERVATION_RULES.md` | `doc/history/code-rules/CELL_LENS_OBSERVATION_RULES.md` |
| `doc/reports/phase10/PART10_CELL_LENS_LOCAL_UI_CLOSURE_REPORT.md` | `doc/history/reports/phase10/PART10_CELL_LENS_LOCAL_UI_CLOSURE_REPORT.md` |
| `doc/maintenance/CELL_LENS_NEXT_HANDOFF_AFTER_PHASE10.md` | `doc/history/maintenance/CELL_LENS_NEXT_HANDOFF_AFTER_PHASE10.md` |
| `doc/reports/phase9/PART9_CELL_LENS_CLOSURE_REPORT.md` | `doc/history/reports/phase9/PART9_CELL_LENS_CLOSURE_REPORT.md` |
| `doc/maintenance/CELL_LENS_PHASE9_HANDOFF.md` | `doc/history/maintenance/CELL_LENS_PHASE9_HANDOFF.md` |
| `doc/architecture/CONTROLLED_DEV_ROUTE_PROXY_SMOKE_EXECUTION_0199.md` | `doc/history/architecture/CONTROLLED_DEV_ROUTE_PROXY_SMOKE_EXECUTION_0199.md` |
| `doc/code-rules/0199_controlled_dev_routeproxy_smoke_execution_rule.md` | `doc/history/code-rules/0199_controlled_dev_routeproxy_smoke_execution_rule.md` |
| `doc/architecture/CONTROLPROXY_OPERATIONAL_PLAN_0097.md` | `doc/history/architecture/CONTROLPROXY_OPERATIONAL_PLAN_0097.md` |
| `doc/architecture/RUNTIME_CONTROLFS_SHM_CLUSTER_FABRIC_GRAPH_0097.dot` | `doc/history/architecture/RUNTIME_CONTROLFS_SHM_CLUSTER_FABRIC_GRAPH_0097.dot` |
| `doc/architecture/EVENTBUS_VISPY_LIVE_BRIDGE_0284.md` | `doc/history/architecture/EVENTBUS_VISPY_LIVE_BRIDGE_0284.md` |
| `doc/architecture/FAKE_LABORATORY_EXISTING_SCHEDULER_CLOSED_LOOP_SMOKE_0274.md` | `doc/history/architecture/FAKE_LABORATORY_EXISTING_SCHEDULER_CLOSED_LOOP_SMOKE_0274.md` |
| `doc/architecture/GITHUB_PROJECT_V2_SOURCE_CANDIDATE_CLOSED_LOOP_SMOKE_0272.md` | `doc/history/architecture/GITHUB_PROJECT_V2_SOURCE_CANDIDATE_CLOSED_LOOP_SMOKE_0272.md` |
| `doc/architecture/FULL_DETERMINISTIC_LOCAL_SMOKE_0287_R7_R14.md` | `doc/history/architecture/FULL_DETERMINISTIC_LOCAL_SMOKE_0287_R7_R14.md` |

Ces occurrences sont des exemples issus du sous-ensemble lu, pas un décompte global. Elles confirment que le déplacement vers `doc/history/` a laissé des références de tests obsolètes dans plusieurs générations de règles, au-delà des neuf références déjà recensées.

### Références au chemin littéral absent, mais dont le basename a été retrouvé

Le rapprochement complémentaire des basenames a permis de reclasser les candidats suivants. Ils ne sont pas des documents sans équivalent : les tests visent des emplacements périmés et les sources ont été archivées, sauf le graphe global qui possède également un emplacement actif.

| Référence utilisée par le test | Fichier retrouvé |
|---|---|
| `doc/docs/architecture/00_global.dot` | `doc/architecture/current/00_global.dot` (actif) et `doc/history/docs/architecture/00_global.dot` (archive) |
| `doc/docs/architecture/runtime/90_controlproxy_runtime_overlay.dot` | `doc/history/docs/architecture/runtime/90_controlproxy_runtime_overlay.dot` |
| `doc/manifests/MANIFEST_PART8_2_ROADMAP_B_CELL_LENS_ARCHITECTURE_UPDATE.md` | `doc/history/manifests/MANIFEST_PART8_2_ROADMAP_B_CELL_LENS_ARCHITECTURE_UPDATE.md` |
| `doc/manifests/MANIFEST_PART10_8_CELL_LENS_PHASE10_CLOSURE_RUNBOOK.md` | `doc/history/manifests/MANIFEST_PART10_8_CELL_LENS_PHASE10_CLOSURE_RUNBOOK.md` |
| `doc/manifests/MANIFEST_PART9_4_CELL_LENS_PHASE9_CLOSURE_HANDOFF.md` | `doc/history/manifests/MANIFEST_PART9_4_CELL_LENS_PHASE9_CLOSURE_HANDOFF.md` |
| `doc/architecture/CONTROLPROXY_SCHEDULER_ADAPTER_0287_R16_R43.md` | `doc/history/architecture/CONTROLPROXY_SCHEDULER_ADAPTER_0287_R16_R43.md` |
| `doc/code-rules/0287_r16_r43_controlproxy_scheduler_adapter_rule.md` | `doc/history/code-rules/0287_r16_r43_controlproxy_scheduler_adapter_rule.md` |
| `doc/architecture/CONTROLPROXY_STALE_PRIORITY_ZONE_SMOKE_PLAN_0205.md` | `doc/history/architecture/CONTROLPROXY_STALE_PRIORITY_ZONE_SMOKE_PLAN_0205.md` |
| `doc/code-rules/0205_controlproxy_stale_priority_zone_smoke_plan_rule.md` | `doc/history/code-rules/0205_controlproxy_stale_priority_zone_smoke_plan_rule.md` |
| `doc/README_CURRENT.md` | `doc/history/legacy-root/README_CURRENT.md` |
| `doc/manifests/MANIFEST_PHASE7_10_CHANGED_FILES.md` | `doc/history/manifests/MANIFEST_PHASE7_10_CHANGED_FILES.md` |
| `doc/docs/architecture/runtime/97_controlproxy_root_alignment.dot` | `doc/history/docs/architecture/runtime/97_controlproxy_root_alignment.dot` |

La qualification exacte « supprimé » n'est donc pas retenue pour ces cas : ils ont été déplacés ou archivés. Le point à décider en phase C est la politique de référence des tests historiques : doivent-ils continuer à lire l'archive, pointer vers un document courant équivalent, ou cesser de verrouiller un artefact historique ? Aucune option n'est choisie ici.

### Autres observations du sous-ensemble

- Plusieurs règles 0187–0205 référencent des documents de phase sous `doc/architecture/` et `doc/code-rules/` qui ont été déplacés sous `doc/history/` ou ne sont plus présents. Cela touche notamment les smoke tests isolés RouteProxy/Scheduler et le plan ControlProxy.
- Les règles Cell Lens alternent entre documentation active sous `doc/demo/` (présente) et manifestes historiques sous `doc/manifests/` (souvent archivés). Il faut conserver cette distinction : le chemin de démonstration actif ne doit pas être déplacé par simple symétrie.
- Le contrôle 0282 de compatibilité documentaire contient des références à `doc/ARCHITECTURE_LAYERS.md`, à l'état d'architecture 0154 et au graphe 174 ; les trois sources existent dans l'archive, pas à l'ancien chemin.
- Le contrôle 0284 et le smoke 0274 confirment les chemins morts déjà recensés lors du relevé précédent ; ils ne sont pas comptés comme de nouvelles occurrences.
- Les références textuelles de forme `doc/code-rules/code_rule.md remains the primary rule` ne sont pas traitées comme des chemins ouverts : ce sont des fragments de phrase capturés par l'extraction lexicale, donc des faux positifs à exclure du décompte.

### Décision de progression

- `code_rule_review: done`
- `code_rule_update_required: false`
- Motif : ce relevé confirme des défauts de références et de cohérence documentaire ; il n'introduit aucune technique de programmation nouvelle et ne justifie pas de modifier la référence normative.
- Aucun test, Ruff ou Pyright n'a été exécuté.
- Aucun code Python, test, configuration, dépendance, workflow ou document historique n'a été modifié.
- A2 reste ouverte : le balayage exhaustif des 501 règles, des 616 tests compagnons et des références présentes dans les outils/scripts n'est pas terminé.

### Prochaine étape A2

1. Continuer le balayage des règles restantes, sans supposer que le sous-ensemble sélectionné par nom couvre le corpus.
2. Examiner les tests compagnons hors de `tests/rules/` pour chaque référence absente : déterminer s'ils relisent le même document, s'ils prouvent un comportement, ou s'ils ne font que verrouiller des marqueurs textuels.
3. Distinguer les chemins archivés intentionnels, les chemins réellement supprimés et les chemins générés/calculés.
4. Reprendre ensuite l'inventaire AST et les contrôles de typage/style, puis réconcilier `dependency.txt` avant toute configuration Ruff/Pyright.
5. Ne corriger aucune référence avant l'établissement et la validation du plan global.



## A2 — Audit ciblé des mécanismes objet et du cycle de vie (2026-12-07)

### Référence de dépôt

- Branche : `docs/unification-027x`.
- HEAD observé avant ce relevé : `28d79e5dacb0e6e57c0aafa03b3c5df944a6b89a`.
- Dernier commit : `docs: classify archived references found in A2 sweep`, limité à ce contrat.
- Lecture directe de 15 modules de production ciblés : composants, loader, Launcher, Scheduler, contrats de composant/lifecycle, catalogue et contrats de handlers, cycle de vie/exécution des handlers, ControlProxy, RouteProxy et fabriques runtime.
- Lecture directe de quatre tests de règles compagnons : 0254, 0255, 0204 et 0287-r16-r32. Ce lot est un audit ciblé, pas encore l'inventaire exhaustif du dépôt.

### Constat sur les accès aux attributs et propriétés

| Mécanisme observé | Emplacement | Rôle observé | Évaluation A2 |
|---|---|---|---|
| `@property running` | `src/kernel/scheduler.py` | Expose en lecture seule l'état privé `_running`. | Accesseur justifié : lecture stable d'un état runtime contrôlé. |
| `@property terminal_ref` | `src/kernel/scheduler_handler_execution.py` | Projette la référence terminale depuis exactement une variante de résultat. | Propriété calculée utile ; la validation de variante garantit le contrat. |
| `@property task_state` | `src/kernel/scheduler_handler_execution.py` | Projette l'état de tâche depuis la variante completion/failure/interruption. | Propriété calculée utile, sans effet de bord. |
| Méthodes `descriptor()` et `lifecycle_notice()` | `src/kernel/scheduler_handler_contract.py` | Accès au descripteur immuable et construction d'une notice typée. | Méthodes explicites préférables à des propriétés qui masqueraient une construction. |
| `templates()` | `src/kernel/scheduler_handler_contract.py` | Produit une vue `MappingProxyType` des modèles de notice. | Méthode de projection ; ne pas la convertir automatiquement en propriété. |
| Métaclasse `SchedulerHandlerMeta.__new__` | `src/kernel/scheduler_handler_contract.py` | Valide à la définition de classe les attributs déclarés, les types et la méthode asynchrone `execute`, puis attache un `HandlerDescriptor`. | Hook ciblé de déclaration/contrat, pas un hook d'accès runtime ni un lieu de logique métier. |
| `SchedulerHandlerFactory.create()` et `ExplicitSchedulerHandlerFactory.create()` | `src/kernel/scheduler_handler_instance_lifecycle.py` | Construction explicite d'une instance à partir d'un binding et d'un ticket. | Frontière de fabrique typée, injectée ; pas de découverte globale implicite. |

Aucun `__getattribute__`, `__getattr__`, `__setattr__`, `__delattr__`, ni descripteur Python métier (`__get__`, `__set__`, `__delete__`) n'a été relevé dans les modules de production de ce lot. Ce constat est limité aux fichiers lus et ne vaut pas encore conclusion exhaustive pour le dépôt.

### Cycle de vie réel des handlers

Le code lu distingue explicitement les étapes suivantes :

1. `SchedulerHandlerCatalog` décrit et résout les bindings ; il ne remplace pas l'autorité du Scheduler.
2. `SchedulerHandlerMeta` valide les déclarations de classes et attache leur descripteur immuable.
3. `SchedulerHandlerInstanceLifecycleService.create()` demande la construction à une fabrique injectée et publie une notice CREATED au mieux.
4. `start()` valide les dates et le ticket, construit le contexte et publie STARTED ; il ne lance pas `handler.execute()`.
5. `SchedulerHandlerExecutionService.execute()` porte l'exécution bornée, l'attente de cancellation/deadline, la projection du résultat, la fermeture et les notices terminales.
6. `HandlerInformationSink` est un port informatif ; son échec de publication est traité au mieux et ne doit pas devenir l'autorité de l'exécution.

Le test de règle `test_scheduler_handler_instance_lifecycle_0287_r16_r32_rule.py` vérifie les limites déclarées : fabrique explicitement injectée, ticket déjà commité, absence d'appel à `handler.execute()` dans le service de cycle de vie, sink informatif et absence de file JSONL/Dispatcher/EventBus parallèles. Il verrouille aussi le caractère observation-only de VisPy. Ce test de règle ne prouve pas, à lui seul, le comportement complet du cycle de vie en exécution.

### Couverture des tests compagnons et limites identifiées

- `test_code_rule_compliance.py` reste un contrôle AST transversal étroit : imports externes autorisés, dataclasses de contrats gelées, imports interdits dans Scheduler et isolement d'OpenVINO. Il ne couvre pas génériquement les hooks, propriétés, descripteurs, métaclasses, fabriques ou transitions de cycle de vie.
- Les tests 0254/0255 verrouillent des modèles et documents de propriété/réutilisation du runtime. Ils conservent notamment les formulations historiques `eventbus_observation_only` et « Launcher bootstrap-only » ; ces assertions doivent rester classées comme règles historiques en tension avec le modèle cellulaire et la composition Launcher/Scheduler validés plus récemment. Elles ne doivent pas être recopiées comme invariants courants.
- Le test 0204 verrouille l'audit ControlProxy/RouteProxy et l'interdiction d'ajouter un handler ou d'effectuer des écritures réseau dans cette étape. Il ne constitue pas un test général des hooks Python.
- Les tests lus sont majoritairement des tests de structure et de marqueurs contractuels. Leur présence ne permet pas de déclarer les comportements couverts à l'exécution.
- Les propriétés effectivement rencontrées correspondent aux critères validés par le mainteneur : accès stable/contrôlé ou projection calculée sans effet de bord. Aucune conversion générale de méthode en propriété n'est justifiée.

### Décision de progression

- `code_rule_review: done`
- `code_rule_update_required: false`
- Motif : le relevé confirme les usages ciblés et les lacunes de couverture ; il ne justifie ni nouveau hook générique ni modification de la règle normative à ce stade.
- Aucun fichier Python, test, configuration, dépendance ou référence historique n'a été modifié.
- Aucun test, Ruff ou Pyright n'a été exécuté.
- Seul ce contrat opérationnel est actualisé pour enregistrer les preuves et limites du relevé.

### Prochaine étape A2

1. Continuer l'inventaire des tests compagnons hors de `tests/rules/`, en priorité les tests runtime/kernel couvrant catalogue, fabrique, création, démarrage, exécution, cancellation, fermeture et publication des notices.
2. Recouper ces tests avec les méthodes et propriétés réellement utilisées ; distinguer couverture comportementale, vérification AST et simple assertion textuelle.
3. Poursuivre le balayage des autres familles de hooks, métaclasses, descripteurs et fabriques dans les modules non encore lus.
4. Maintenir en attente toute correction de tests historiques, de références documentaires, de `code_rule.md` ou de configuration Ruff/Pyright jusqu'à la matrice globale et au plan de correction validé.



## A2 — Recoupement des tests comportementaux du cycle de vie (2026-12-07)

### Tests compagnons lus

Lecture directe de cinq fichiers de tests, dont quatre ciblent les chemins runtime/kernel :

| Fichier | Couverture observée dans le code de test | Ce que cela prouve / ne prouve pas |
|---|---|---|
| `tests/kernel/test_scheduler_handler_instance_lifecycle_0287_r16_r32.py` | 4 tests : création + STARTED sans exécution, sink informatif en panne, type d'instance incorrect, deadline expirée. | Prouve les frontières create/start et l'absence d'exécution prématurée dans ces scénarios ; ne prouve pas l'exécution métier. |
| `tests/kernel/test_scheduler_handler_execution_0287_r16_r33.py` | 7 tests : succès, échec réessayable, cancellation préalable, deadline expirée, mauvais type de résultat, échec de fermeture, panne du sink. | Couvre les branches majeures de l'exécution, la fermeture et la non-autorité du sink ; ne constitue pas une preuve de chemin vivant avec backend externe réel. |
| `tests/kernel/test_scheduler_canonical_continuation_0287_r16_r34_r35.py` | 3 tests : promotion/ordre des tâches, cycle borné avec exécution et rechargement, refus de démarrer un Scheduler non possédé. | Couvre la continuation canonique et la limite d'ownership ; ne remplace pas les tests unitaires détaillés du handler. |
| `tests/runtime/test_component_proxy.py` | 6 tests asynchrones : round-trip tick, événement inconnu, erreur composant, requête de contexte cellulaire corrélée, échec d'initialisation, diffusion cellulaire. | Fournit une couverture comportementale du proxy et des communications cellulaires ; ne vérifie pas la délégation générique des attributs Python. |
| `tests/contracts/test_server_component_state.py` | 6 tests : construction/projection d'un snapshot d'état et validations de contrat, notamment timezone et champs. | Couvre un contrat de données ; ce n'est pas un test de cycle de vie d'instance. |

### Matrice de couverture affinée

- **Accès aux attributs/propriétés** : les tests consultés ne cherchent pas à imposer `@property`, `__getattribute__` ou `__setattr__`. C'est cohérent avec la décision de ne pas transformer l'accès objet en règle mécanique.
- **Création et démarrage** : comportement testé, y compris les refus et les erreurs de publication informative.
- **Exécution** : succès, erreur, timeout, cancellation, type de résultat et fermeture sont explicitement exercés par les tests kernel lus.
- **Communication composant** : le proxy possède des tests asynchrones réels pour événements, contexte corrélé et diffusion cellulaire.
- **Métaclasse et catalogue** : leur déclaration/validation est documentée et contrôlée par des tests de règles dédiés, mais leur comportement complet doit encore être recoupé avec les tests kernel/contracts qui les consomment.
- **Fabriques runtime** : plusieurs tests de contexte existent pour les fabriques installées et les ports durables ; ils doivent être lus avant de conclure sur leur couverture complète.
- **Outils de contrôle** : aucun test, Ruff ou Pyright n'a été exécuté dans ce relevé. Les nombres ci-dessus sont les cas de test identifiés à la lecture des sources, pas des résultats d'exécution.

### Décision

Le socle comportemental du cycle de vie des handlers est plus avancé que ne le laissait penser la seule lecture des tests de règles. Il n'est pas nécessaire d'ajouter maintenant des tests AST génériques sur les propriétés ou les hooks. La lacune restante est surtout une question de classement et de recoupement des tests existants, en particulier métaclasse/catalogue/fabriques, plutôt qu'une absence générale de tests d'exécution.

- `code_rule_review: done`
- `code_rule_update_required: false`
- Aucun code, test, référence historique, configuration ou dépendance modifié.
- Aucun test n'a été exécuté ; les tests ont été lus statiquement.
- La prochaine lecture porte sur les tests kernel/contracts du catalogue et du contrat de handler, puis les tests de fabriques runtime déjà présents. Ensuite seulement, la matrice objet/cycle de vie sera consolidée avec les autres familles de hooks et de proxys.



## A2 — Contrôle des catalogues, métaclasses et fabriques runtime (2026-12-07)

### Contrat de handler et métaclasse

Les tests de règle `tests/rules/test_scheduler_handler_contract_0287_r16_r26_r1_rule.py` comportent cinq cas ciblés :

- construction du descripteur par la métaclasse sans instancier/lancer le handler ;
- rendu des notices CREATED/STARTED/SUCCEEDED/CLOSED via un sink injecté ;
- refus d'une déclaration incomplète ;
- refus des champs dynamiques inconnus dans les modèles informatifs ;
- cohérence documentaire de la frontière Scheduler/handler.

Le contrat de production utilise des dataclasses gelées pour `HandlerInformation`, `HandlerDescriptor` et `HandlerLifecycleNotice`. Les attributs structurants du descripteur sont vérifiés à sa construction. La métaclasse valide les champs obligatoires dans le namespace concret et attache `__handler_descriptor__`.

**Réserve d'immuabilité confirmée :** le descripteur lui-même est gelé, mais la classe handler reste mutable après sa création. Le rattachement `__handler_descriptor__` et les attributs de déclaration de classe peuvent donc être réaffectés. Le test actuel vérifie les valeurs et l'absence de lancement implicite, mais ne tente pas ces réaffectations postérieures. Il faut distinguer « descripteur gelé » et « contrat de classe scellé ».

### Catalogue de capacités

Les tests de règle `tests/rules/test_scheduler_handler_catalog_0287_r16_r27_rule.py` comportent cinq cas ciblés :

- résolution exacte par type de commande, capacité et version ;
- rejet des doublons de clé de capacité ;
- rejet des doublons de `handler_ref` ;
- snapshot tuple et absence de méthode `register` ;
- verrouillage documentaire de la frontière du catalogue.

Le catalogue construit ses index localement puis expose des `MappingProxyType`. Les bindings et clés sont des dataclasses gelées. Cela protège les mappings et les valeurs, mais pas les références d'index elles-mêmes : `SchedulerHandlerCatalog` possède des slots, sans être gelé, et `_by_key` / `_by_handler_ref` peuvent être réaffectés après construction. Le test « immutable » ne vérifie actuellement que l'absence de mutateur public et la lecture du snapshot.

**Anomalie A2 à traiter :** l'immutabilité effective du catalogue et le scellement du contrat de classe ne sont pas prouvés par les tests actuels. Ajouter des assertions de non-réaffectation ciblées est préférable à une règle AST générique sur toutes les propriétés/descripteurs. Choisir ensuite la correction minimale qui préserve l'API explicite.

### Fabriques runtime installées et ports durables

Tests de contexte lus :

| Fichier | Tests | Couverture observée |
|---|---:|---|
| `tests/context/test_love_installed_runtime_factory_0287_r7_r15_r3_r1.py` | 5 | Chargement de configuration, erreur opérateur si absente, rejet des marqueurs non réels, composition des ports fournis, refus des ports manquants. |
| `tests/context/test_love_installed_runtime_factory_0287_r7_r15_r3_r15.py` | 2 | Préservation de l'identité d'un lease possédé par le provider après validation ; sélection d'une collection physique configurée. |
| `tests/context/test_love_installed_runtime_factory_provider_default_0287_r7_r15_r3_r2_r1.py` | 1 | Sélection du provider manuel canonique quand la référence est vide. |
| `tests/context/test_github_research_love_externally_managed_durable_port_factory_0287_r16_r61.py` | 1 | Validation du bundle typé et présence des sept ports durables. |

Tests de règle associés lus :

- `test_love_installed_runtime_factory_0287_r7_r15_r3_r1_rule.py` : réutilisation du contrat de ports, absence de construction de Scheduler/backends et absence de fallback factice.
- `test_github_research_love_externally_managed_durable_port_factory_0287_r16_r61_rule.py` : conservation des autorités et interdiction d'ouvrir des backends ou de construire un Scheduler/Dispatcher dans cette fabrique.

Constats de conception :

- `InstalledRuntimeFactorySettings` porte une configuration validée, et `to_mapping()` fournit une vue protégée.
- La fabrique installée charge explicitement un provider, ne passe que les arguments acceptés par sa signature, valide les ports et l'attestation contre la configuration.
- Le chemin lease préserve l'objet provider après validation des ports ; il ne substitue pas un nouvel owner.
- La fabrique durable R16-R61 reçoit la fondation déjà ouverte et un provider typé. Elle valide les méthodes des sept ports et n'ouvre ni PostgreSQL, ni Qdrant, ni OpenVINO.
- La flexibilité d'adaptation par signature est une frontière d'intégration explicite. Elle ne constitue pas un besoin de propriétés avancées.
- La couverture actuelle des fabriques est ciblée : elle ne démontre pas à elle seule un démarrage live de tous les backends.

### Mise à jour de la matrice A2

| Sujet | État de preuve | Suite |
|---|---|---|
| Propriétés d'accès et projections calculées | Usages justifiés identifiés ; aucun besoin de conversion systématique. | Conserver les usages utiles. |
| Hooks Python d'accès aux attributs | Aucun besoin démontré dans le périmètre examiné. | Ne pas introduire de hook générique. |
| Métaclasse handler | Validation à la déclaration testée ; scellement après création non testé. | Ajouter test ciblé et décider correction minimale. |
| Descripteur handler | Données gelées ; attachement à la classe réaffectable. | Verrouiller le rattachement et les attributs déclaratifs si nécessaire. |
| Catalogue handler | Index protégés en lecture ; attributs d'index réaffectables. | Garantir l'immuabilité effective, avec test négatif. |
| Fabriques runtime | Composition, validation et réutilisation des ports testées. | Conserver l'injection explicite ; pas de nouveau registre/factory manager. |
| Ports durables R16-R61 | Bundle typé des sept ports et frontière d'autorité testés. | Ajouter si besoin des tests de refus ciblés, pas de tests de style AST. |

### Décision et état des fichiers

- `code_rule_review: done`
- `code_rule_update_required: pending_global_matrix`
- `targeted_immutability_gap: confirmed_by_source_review`
- `factory_architecture_review: done_for_listed_modules`
- Aucun code ni test n'a été modifié.
- Aucun test n'a été exécuté ; les nombres indiqués sont ceux des fonctions de test lues dans les fichiers.
- Ce contrat est le seul fichier modifié pendant cette étape.

### Prochaine étape A2

1. Étendre l'audit des autres familles de proxys et hooks (composants, route/control, contexte, accès aux états) et des autres fabriques déclaratives.
2. Examiner les tests comportementaux kernel/runtime correspondants pour éviter les assertions redondantes.
3. Vérifier si l'immuabilité du catalogue et du descripteur est une exigence de contrat déjà documentée ailleurs ou une lacune à corriger localement.
4. Consolider la matrice finale, puis produire un lot de corrections limité : tests de non-réaffectation, correction de scellement si confirmée, et mise à jour des références normatives seulement si elles expriment encore les anciens invariants.



## A2 — Audit des proxys, transitions de composants et compositions externes (2026-12-07)

### ComponentProxy et contrat Component

Lecture de `src/runtime/component.py`, `src/contracts/component.py`, `src/runtime/loader.py`, `src/kernel/lifecycle.py` et de leurs tests :

- `ComponentProxy` expose directement `name`, `scheduler`, `state` et `last_error`, et conserve ses compteurs d'utilisation dans des attributs privés.
- `context()` est une méthode asynchrone explicite : elle interroge le composant réel et compose l'état du proxy, les statistiques et l'erreur éventuelle. Ce n'est pas une propriété, et cela ne doit pas le devenir : l'accès est asynchrone et peut effectuer un appel au composant.
- Le proxy contrôle explicitement start/wait/stop, initialise le composant, pilote son générateur asynchrone `tick()`, distribue les événements et reçoit les messages cellulaires via l'EventBus canonique.
- Le contrat `Component` ne définit aucun hook d'accès aux attributs ; il définit les points d'extension métier `initialize()`, `tick()` et `context()`.
- Aucun `__getattribute__`, `__getattr__`, `__setattr__`, `__delattr__` ou descripteur custom n'a été trouvé dans ces modules.

Le test `tests/runtime/test_component_proxy.py` exerce six scénarios asynchrones : round-trip, événement non géré, erreur de composant, contexte cellulaire corrélé, échec d'initialisation et diffusion. La couverture est comportementale ; elle ne prétend pas déléguer automatiquement les attributs du composant réel.

### LifecycleManager : distinction entre état historique et autorité d'exécution

`src/kernel/lifecycle.py` contient un `LifecycleManager` minimal qui maintient des dictionnaires publics `states` et `errors`, alimentés par des handlers d'événements. Il expose `state_of()`, mais aucun property ni hook d'attribut. Les handlers écrivent cette projection et impriment les événements.

Ce module doit être classé avec prudence : il ne pilote pas le lancement des composants et ne remplace pas le Scheduler, mais il maintient une projection d'état en mémoire distincte des cellules EventBus. Les nouvelles règles ne doivent pas en faire une autorité de cycle de vie ou une source durable. Son maintien, son adaptation ou sa dépréciation doit être décidé lors de la réconciliation des modèles d'état, sans introduire un autre manager.

### Proxys de contrôle et routes

Lecture de `controlproxy_scheduler_adapter.py`, `controlproxy_scheduler_handler.py`, `route_proxy_runtime_minimal.py` et `routeproxy_reconciler.py` :

- Les adaptateurs ControlProxy sont des fonctions et handlers explicites ; aucun hook de délégation d'attribut n'est utilisé.
- Le runtime RouteProxy expose des contrats de données et des fonctions explicites de préparation, permis, écriture, lecture et marquage stale.
- Le reconciler produit un plan descriptif ; il ne constitue pas un nouveau scheduler et ne lance pas implicitement les actions de réconciliation.
- Aucun property ou hook Python custom n'a été relevé dans ce lot.

Tests lus :

- `tests/runtime/test_route_generation_lifecycle.py` : cinq scénarios couvrent le cycle candidate → active → draining → closed, les transitions interdites, l'obligation de drainer avant une nouvelle génération active et le blocage de fermeture tant que des consommateurs détiennent une référence.
- `tests/test_routeproxy_reconciler.py` : six scénarios couvrent create/delete/update/noop et les manifests invalides ou incohérents.
- `tests/runtime/test_component_proxy.py` : six scénarios asynchrones décrits plus haut.

Les transitions de génération sont déjà vérifiées par des fonctions explicites et des tests d'état ; il n'y a pas de raison d'ajouter un descripteur ou une propriété calculée pour ces transitions.

### Provider manuel et composition de ports externes

Le provider `love_manual_installed_runtime_provider_0287.py` maintient une référence process-wide aux ports déjà composés, protégée par `RLock`. L'enregistrement refuse le remplacement par une autre composition ; le nettoyage exige l'identité exacte de la composition détenue par le propriétaire ; la lecture revalide les ports. Il ne crée ni Scheduler, ni backend, ni runtime parallèle.

Le test compagnon `tests/context/test_love_manual_installed_runtime_provider_0287_r7_r15_r3_r2.py` couvre le refus de lecture lorsque les ports ne sont pas enregistrés, mais ne couvre pas encore les séquences complètes register → duplicate-register refusé → owner-clear → re-register. Cette lacune mérite un test de contrat ciblé si le provider reste le point d'entrée canonique.

Les compositions externes R16-R60/R16-R63 utilisent des bundles typés, valident l'alignement des références, réutilisent la fondation existante et ferment les ressources en ordre inverse en cas d'échec. Les tests de contexte couvrent le succès, le défaut d'alignement, l'absence de factory et la fermeture de la fondation. Le contrôle d'immutabilité des bundles dépend des dataclasses utilisées ; aucun mécanisme de property/hook n'est requis pour leur API.

### Résultats de ce balayage

- Pas de besoin démontré pour `__getattribute__`, `__getattr__`, `__setattr__`, `__delattr__` ou descripteurs personnalisés dans les proxys et adaptateurs lus.
- Les méthodes asynchrones `context()` restent des méthodes : elles ne sont pas des accès synchrones et purs.
- Les états de ComponentProxy sont des données d'exécution explicites ; les exposer sous forme de propriétés n'ajouterait pas de contrôle en soi.
- Les transitions de route sont déjà modélisées comme opérations nommées avec préconditions et tests.
- Le provider manuel est une liaison process-wide stricte de ports existants, pas un nouveau gestionnaire d'exécution.
- `LifecycleManager.states` est une projection mémoire historique à réconcilier avec la représentation cellulaire ; ne pas en faire une nouvelle autorité.

### État consolidé A2

- `property_review: no_generic_property_or_hook_needed`
- `handler_catalog_immutability_gap: confirmed`
- `handler_class_descriptor_sealing_gap: confirmed`
- `manual_provider_lifecycle_test_gap: candidate`
- `component_proxy_behavior_coverage: existing`
- `route_generation_transition_coverage: existing`
- `lifecycle_manager_state_projection: legacy_alignment_review_required`
- `code_rule_update_required: pending_global_matrix`

Aucun code ni test n'a été modifié dans ce balayage. Aucun test, Ruff ou Pyright n'a été exécuté ; les cas listés ont été comptés à partir des fonctions de test lues. Le seul fichier modifié est le présent contrat.

### Prochaine étape A2

1. Terminer l'inventaire des classes de données et factories dans les familles restantes (inférence, bus/cell lens, stockage et ports) pour repérer les hooks/propriétés réellement utilisés.
2. Lire les tests compagnons des providers et compositions encore non recoupés, notamment le cycle complet d'enregistrement du provider manuel.
3. Vérifier la portée exacte de `LifecycleManager` dans les chemins de bootstrap actuels et décider si son état est une projection de compatibilité ou une duplication à retirer.
4. Puis arrêter l'audit et préparer un plan de corrections minimal couvrant scellement du catalogue/descripteur, tests du provider, et alignement des règles historiques.



## A2 — Audit des registres d'inférence, télémétrie et contrats cellulaires (2026-12-07)

### Propriétés réellement utiles identifiées

Le balayage des modules EventBus, Dispatcher, Registry kernel, PriorityQueue, inférence, télémétrie et CellState confirme qu'aucun hook générique d'accès aux attributs ou descripteur custom n'est nécessaire dans ces familles. Quelques propriétés existantes ont en revanche une justification fonctionnelle précise :

| Propriété | Rôle | Évaluation |
|---|---|---|
| `BackendRegistry.default_backend_name` | Lecture du backend par défaut courant. | Accès stable et sans effet de bord ; justifié. |
| `BackendRegistry.backends` | Vue `MappingProxyType` des backends enregistrés. | Vue en lecture seule ; justifiée pour inspection et sélection. |
| `InferenceAdapter.registry` | Retourne le registre exact utilisé par l'adapter. | Propriété de composition ; elle expose volontairement le registre mutable et ses opérations explicites. À garder seulement si cette surface d'accès fait partie du contrat d'assemblage. |
| `InferenceAdapter.default_backend_name` | Projection du nom par défaut du registre. | Accès calculé simple ; justifié. |
| `InferenceRequestHandler.observation_errors` | Snapshot tuple des erreurs de publication accumulées. | Vue immuable en lecture ; justifiée. |
| `KernelTelemetry.publication_errors` | Snapshot tuple des erreurs de publication cellulaire. | Vue immuable en lecture ; justifiée. |
| `TelemetrySnapshot.average_queue_latency_ns` | Moyenne calculée depuis les compteurs et durées cumulées, zéro si aucun dispatch. | Propriété calculée pure ; bon usage de `@property`. |
| `TelemetrySnapshot.average_dispatch_latency_ns` | Même principe pour la durée de dispatch. | Propriété calculée pure ; bon usage de `@property`. |

Ces exemples confirment la règle de conception : une propriété est utile quand elle exprime un état dérivé stable ou une vue contrôlée. Une opération asynchrone ou une mutation doit rester une méthode explicite.

### Tests compagnons lus

| Fichier | Tests | Couverture observée |
|---|---:|---|
| `tests/inference/test_backend_registry.py` | 4 | Enregistrement, backend par défaut, refus de doublon/inconnu, ordre stable des noms. |
| `tests/inference/test_inference_handler_cell_state.py` | 1 | Publication de l'état cellulaire d'inférence sans fuite de texte de requête ni de vecteur. |
| `tests/observability/test_kernel_telemetry.py` | 2 | Round-trip du noyau et refus de politique, compteurs et latences. |
| `tests/contracts/test_cell_state.py` | 4 | Round-trip, copie/protection du mapping externe, schéma/valeurs non finies, conservation des valeurs inconnues absentes. |
| `tests/kernel/test_event_and_dispatcher.py` | 16 | Routage, corrélation request/reply, diffusion, délais, handles memfd et libération des livraisons. |

Le test d'inférence confirme que la cellule publiée contient la dimension E5 et les métadonnées d'activité attendues, mais ni le texte privé de requête ni les vecteurs. Le test de télémétrie vérifie les moyennes calculées à travers le snapshot. Le bus EventBus est exercé en profondeur sur les chemins cellulaires et memfd ; aucune propriété ou magie d'accès objet n'est utilisée pour le transport.

### Réserve sur l'immuabilité de CellState

`CellState` est une dataclass gelée et ses mappings sont copiés à la construction puis enveloppés dans `MappingProxyType`. Cette protection est toutefois de premier niveau : les valeurs imbriquées issues du JSON (dict/list) restent des objets Python mutables accessibles sous les clés. Le test actuel vérifie explicitement le mapping externe `load`, pas une immuabilité récursive.

Il faut donc décrire précisément le contrat comme une copie défensive avec mapping externe en lecture seule, et non comme une structure profondément immuable. Si la stabilité récursive est nécessaire pour le replay ou la publication cellulaire, ajouter un test ciblé sur une valeur imbriquée puis décider entre gel récursif et copie récursive à la sérialisation. Ne pas imposer cette correction sans vérifier les consommateurs qui attendent des listes/dictionnaires JSON ordinaires.

### Registres et autorité

- Le `BackendRegistry` d'inférence est distinct du Registry des composants du kernel ; il ne constitue pas un second Scheduler.
- EventBus, Dispatcher et PriorityQueue utilisent des méthodes explicites ; aucun hook d'accès aux attributs n'a été relevé.
- Le `CellState` est un contrat de données versionné, pas une autorité d'exécution.
- `KernelTelemetry` publie un état cellulaire à partir de compteurs ; ses propriétés ne déclenchent pas de publication.
- Les chemins Qdrant/OpenVINO restent derrière les adapters et factories déjà présents ; ce lot n'identifie aucun besoin de nouveau manager ou de nouvelle fabrique.

### État consolidé après ce lot

- `useful_properties_confirmed: yes` pour les projections et vues listées.
- `generic_attribute_hooks_required: no`.
- `cell_state_recursive_immutability: not_guaranteed_by_current_contract`.
- `inference_adapter_registry_exposure: explicit_mutable_composition_surface`.
- `eventbus_and_memfd_behavioral_coverage: existing`.
- `code_rule_update_required: pending_global_matrix`.

Aucun code, test ou configuration n'a été modifié. Aucun test, Ruff ou Pyright n'a été exécuté ; les cas ont été identifiés par lecture des sources. Le présent contrat est le seul fichier modifié.

### Prochaine étape A2

1. Lire les tests du provider manuel dans son cycle complet et les tests des adapters/factories Qdrant/OpenVINO non encore recoupés.
2. Examiner les classes de données de transport cellulaire et memfd pour confirmer les garanties de copie/immutabilité.
3. Vérifier les usages concrets de `InferenceAdapter.registry` et de `CellState` imbriqué avant de proposer une modification d'API.
4. Clore ensuite l'inventaire et rédiger le plan final de correction, en séparant anomalies prouvées, choix de contrat et simple amélioration facultative.



## A2 — Audit des factories d'inférence, des ports Qdrant et des blocs memfd (2026-12-07)

### Propriétés et méthodes de contrôle du transport memfd

Deux classes exposent des propriétés qui ont une fonction de contrôle explicite :

| Classe/propriété | Garantie | Évaluation |
|---|---|---|
| `MemfdDataBlock.fd` | Refuse l'accès au descripteur après fermeture. | Propriété de contrôle d'accès justifiée : elle protège le cycle de vie de la ressource. |
| `CellMessageMemfdConsumer.blocks` | Refuse l'accès aux blocs après fermeture. | Propriété de contrôle justifiée. |
| `CellMessageMemfdConsumer.data_handles` | Retourne les références associées à la livraison, en passant par `blocks`. | Projection utile, soumise au même contrôle de fermeture. |
| `CellMessageMemfdConsumer.closed` | Expose l'état de fermeture. | État booléen simple, sans effet de bord. |

Les deux classes fournissent aussi `__enter__`/`__exit__` pour garantir une fermeture explicite par contexte. Il s'agit de hooks du protocole context manager, justifiés par la propriété des descripteurs, et non de hooks d'interception d'attributs. Aucun `__getattribute__`, `__getattr__`, `__setattr__`, `__delattr__` ou descripteur custom n'a été relevé.

Le consumer du message cellulaire valide le type d'événement, les DataHandles, l'unicité et la correspondance des références, puis duplique les descripteurs pour isoler la durée de vie de chaque consommateur. La fermeture du consumer ne ferme pas les descripteurs du producteur. Cette API illustre bien l'intérêt des propriétés : rendre explicite l'accès conditionné par l'état de ressource.

### Factories OpenVINO/E5

`OpenVINOBackendFactory` et `MultilingualE5SmallPipelineFactory` utilisent des méthodes explicites `build`, `build_and_register`, `build_selected_and_register` et `build_all_for_task`. Aucun property ou hook custom n'est nécessaire.

Tests lus :

- `tests/inference/test_openvino_backend_factory.py` : 6 tests couvrant construction depuis profil, enregistrement pour sélection via adapter, sélection explicite, refus d'un profil absent, ordre stable des profils et immuabilité du résultat de build.
- `tests/inference/test_e5_pipeline_factory.py` : 3 tests couvrant composition de registries sans chargement des dépendances par défaut, embedding via runtime/tokenizer injectés et exigence optionnelle de présence locale du modèle.

Les tests vérifient que les dépendances sont injectées et que les factories ne chargent pas de dépendances non demandées. Le résultat OpenVINO expose des métadonnées protégées et validées.

### Factory Qdrant scoped executor

`QdrantScopedExecutorFactoryPolicy` et `QdrantScopedExecutorFactoryReport` sont des contrats gelés. `QdrantScopedExecutorBinding.close()` délègue explicitement la fermeture au client déjà construit. L'inspection peut être effectuée en lecture seule avant construction.

`tests/inference/test_qdrant_scoped_executor_factory_0283.py` contient 11 tests ciblés :

- inspection sans construction de client ;
- réutilisation du builder concret et du scope SQL ;
- fermeture déléguée au client existant ;
- refus des opérations vides et dépendances invalides avant construction ;
- résolution du secret d'environnement sans sérialisation ;
- refus d'un secret absent ou d'une résolution interdite ;
- rapport sans secret en cas d'échec du builder ;
- maintien du gate d'effet existant ;
- contrats policy/report gelés.

Cette couverture verrouille la séparation inspection/construction, l'absence de fuite de secret et le contrôle des effets. Aucun besoin de propriété avancée supplémentaire n'a été identifié dans cette factory.

### Résultats de ce lot

- Les propriétés memfd sont justifiées par la protection d'une ressource et par son cycle de vie.
- Les context managers sont des hooks légitimes de gestion de ressources ; ils ne doivent pas être confondus avec les hooks d'accès aux attributs.
- Les factories OpenVINO/E5/Qdrant privilégient les méthodes explicites et l'injection ; aucun nouveau registre ou manager n'est nécessaire.
- Les tests des factories couvrent déjà les refus, la composition, la sélection, la fermeture et les gates d'effets.
- Les tests EventBus kernel couvrent la livraison, la duplication et la libération des blocs memfd. Le wrapper `CellMessageMemfdConsumer` n'a pas de fichier de test direct identifié dans l'arbre consulté ; ses validations et son idempotence de fermeture pourraient être testées directement si ce wrapper est utilisé en production.
- La réserve d'immuabilité récursive de `CellState` demeure ouverte et distincte de ces contrats gelés.

### État consolidé A2

- `property_usefulness: confirmed_for_state_projection_and_resource_guards`
- `context_manager_hooks: justified_for_owned_resource_lifecycle`
- `generic_attribute_hooks_required: no`
- `inference_factory_coverage: existing`
- `qdrant_factory_effect_and_secret_gates: existing`
- `memfd_consumer_direct_test: candidate`
- `code_rule_update_required: pending_global_matrix`

Aucun code, test, dépendance ou configuration n'a été modifié. Aucun test, Ruff ou Pyright n'a été exécuté ; les cas ont été identifiés par lecture des sources. Le présent contrat est le seul fichier modifié.

### Prochaine étape A2

L'inventaire des propriétés, hooks, factories et tests des principaux chemins runtime est désormais suffisamment large pour passer à la consolidation. Il reste à :

1. vérifier les usages de `InferenceAdapter.registry` et la portée du `LifecycleManager` dans les bootstraps actuels ;
2. décider si les tests directs du consumer memfd et du cycle complet register/clear du provider manuel sont requis ;
3. classer l'immuabilité du catalogue/descripteur et la profondeur de gel de `CellState` comme exigences ou améliorations facultatives ;
4. produire la matrice finale et le plan de correction minimal, avant toute modification normative.



## A2 — Complément : propriétés d'observation et portée du bootstrap Launcher (2026-12-07)

### Propriétés de l'observabilité cellulaire et des graphes

Le relevé des modules restants a identifié trois familles supplémentaires de propriétés pertinentes :

- `CellLensLinuxRuntimeObserver.snapshot_count` et `published_cell_count` exposent des compteurs d'observation ; `errors` retourne un tuple. Ce sont des lectures de télémétrie sans action cachée.
- `GitHubResearchLoveTaskGraphBuild.first_task_ref` projette la référence de la première étape depuis `stage_task_refs`. Le mapping est copié puis enveloppé dans `MappingProxyType` à la construction. La propriété est un raccourci de lecture stable et justifié.
- `TelemetrySnapshot.average_queue_latency_ns` et `average_dispatch_latency_ns` restent des projections arithmétiques pures.

Ces usages renforcent les critères validés : état observable, snapshot ou projection stable ; aucune propriété ne doit démarrer une tâche, publier une cellule, ouvrir une ressource ou muter un registre.

### Portée exacte du LifecycleManager

Correction de qualification : `src/kernel/launcher.py` construit explicitement `LifecycleManager`, appelle `register_handlers()` au bootstrap et enregistre ses handlers dans le Dispatcher. Le module n'est donc pas simplement inutilisé. Dans ce chemin Launcher, il maintient une projection mémoire des événements LOAD/START/STOP/ERROR/TICK et produit des traces texte.

Cette responsabilité reste distincte de l'orchestration des tâches : le module ne planifie pas les tâches et ne crée pas un Scheduler. La question à trancher n'est pas son existence en soi, mais la coexistence de sa projection `states/errors` avec les CellState canoniques et les rapports du Scheduler. Il faut vérifier si le Launcher concerné est encore le chemin de bootstrap actif du service OpenRC avant toute dépréciation ou modification.

### Complément de couverture memfd

Les tests EventBus `tests/kernel/test_event_and_dispatcher.py` couvrent directement les duplications par destinataire, les livraisons request/reply et le nettoyage des blocs non réclamés. Le wrapper `CellMessageMemfdConsumer` ajoute une couche de possession indépendante et de fermeture context manager ; aucun test direct de ce wrapper n'a été identifié dans l'arbre parcouru. Le test direct est une amélioration candidate, pas une preuve d'absence de couverture du transport memfd lui-même.

### État

- `cell_lens_observer_properties: justified`
- `task_graph_first_task_ref: justified`
- `lifecycle_manager_bootstrap_usage: confirmed_in_launcher_path`
- `openrc_bootstrap_path_alignment: still_to_verify`
- `memfd_transport_coverage: existing_at_eventbus_level`
- `memfd_consumer_wrapper_direct_coverage: candidate`

Aucun code ni test n'a été modifié. Aucun test ni analyse statique n'a été exécuté. Le présent contrat reste le seul fichier modifié pendant A2.



## A2 — Vérification des chemins OpenRC actuels et de l'état du Scheduler (2026-12-07)

### Chemin OpenRC autonome 0289

La lecture de `tools/run_autonomous_scheduler_openrc_0289.py`, `src/context/autonomous_scheduler_openrc_service_0289.py` et de leurs tests confirme :

- `build_autonomous_scheduler()` construit explicitement EventBus, Dispatcher, PriorityQueue, Registry et Scheduler avec le collecteur matériel.
- Le service OpenRC 0289 reçoit ce Scheduler et ne le reconstruit pas.
- La boucle Git d'échange et Cell Lens sont des tâches applicatives sœurs, composées en dehors de la frontière de cycle de vie OpenRC.
- Cell Lens se raccorde à l'EventBus du Scheduler existant et ses erreurs ne bloquent pas le Scheduler.
- Le service 0289 ne construit pas `Launcher` et n'instancie pas `LifecycleManager`.

Le test `tests/context/test_autonomous_scheduler_openrc_service_0289.py` comporte trois scénarios : démarrage/arrêt sans services managés, refus d'un Scheduler non canonique, absence de reporting/polling en arrière-plan. Le test du Cell Lens vérifie l'attachement à l'EventBus canonique et le nettoyage du bridge/observer.

### Chemin OpenRC GitHub Research 0287 R16-R57

Le service R16-R57 reçoit un protocole Scheduler dont `running` est une propriété en lecture seule. Il s'en sert pour refuser une instance déjà possédée et vérifier le démarrage/l'arrêt. C'est un bon usage contractuel d'une propriété : état observable, sans commande cachée.

Le runtime métier externally-managed est injecté et encadré par start/stop ; le service ne crée pas de Scheduler, Dispatcher, EventBus, connexion SQL, client Qdrant ou moteur OpenVINO. Le test `tests/context/test_github_research_love_openrc_scheduler_service_0287_r16_r57.py` couvre la possession unique, le refus d'une instance déjà active et le cycle de vie du runtime métier encadré par le service.

### Reclassement LifecycleManager

Le constat est maintenant précis :

- `LifecycleManager` est utilisé par le chemin historique `kernel.Launcher`, qui l'instancie et enregistre ses handlers.
- Le chemin autonome OpenRC 0289 n'utilise pas Launcher ni LifecycleManager.
- Le service OpenRC R16-R57 n'introduit pas non plus ce LifecycleManager ; il s'appuie sur le Scheduler injecté et son état `running`.

Il ne faut donc pas conclure que LifecycleManager est l'autorité active du service autonome. Il reste un composant du chemin Launcher/Phase 1 à classifier par rapport aux CellState canoniques, mais il n'est pas requis pour le bootstrap OpenRC 0289 observé.

### Mise à jour des propriétés justifiées

Ajouter à la liste des propriétés justifiées :

- `CanonicalSchedulerProcess.running` : propriété du protocole Scheduler utilisé par le service OpenRC R16-R57 pour lire l'état d'ownership.
- `Scheduler.running` : état d'exécution lu par les frontières de service et déjà justifié comme accesseur stable.
- `GitHubResearchLoveTaskGraphBuild.first_task_ref` : projection d'une référence issue d'un index gelé.
- Les compteurs et snapshots du Cell Lens : observation uniquement.

### État consolidé

- `openrc_0289_uses_launcher: false`
- `openrc_0289_uses_lifecycle_manager: false`
- `legacy_launcher_uses_lifecycle_manager: true`
- `openrc_scheduler_running_property: justified`
- `lifecycle_manager_is_canonical_scheduler_authority: false`

Aucun code ni test n'a été modifié. Aucun test n'a été exécuté ; les trois et trois cas cités ont été lus statiquement. Le présent contrat reste le seul fichier modifié.



## A2 — Vérification finale des accès au registre, de CellState et des tests de possession (2026-12-07)

### Correction : propriété InferenceAdapter.registry

Le bootstrap historique `kernel.Launcher` construit un `BackendRegistry` et le conserve dans `self.inference_registry`, puis injecte cette même instance dans `InferenceAdapter`. Dans le code consulté, aucun consommateur ne lit `InferenceAdapter.registry` : les handlers utilisent l'adapter, et le bootstrap garde déjà sa référence au registre.

Conclusion : la propriété est redondante dans le chemin Launcher actuel, mais elle peut être conservée comme surface d'inspection/intégration si son contrat est intentionnel. Il ne faut surtout pas la transformer en copie, snapshot ou registre séparé : l'identité de la composition injectée doit rester la même. Sa suppression n'est pas prioritaire et nécessiterait de vérifier les usages externes au dépôt.

### CellState : immuabilité récursive réellement absente

La lecture complète de `contracts/cell.py` confirme que `_freeze_mapping()` effectue une copie JSON profonde, puis enveloppe uniquement le dictionnaire externe dans `MappingProxyType`. Les valeurs imbriquées restent des dictionnaires et listes Python modifiables. `interactions` gèle chaque mapping externe, mais pas ses enfants imbriqués. `to_json_dict()` effectue également des copies superficielles.

Ce n'est pas seulement une question théorique de style : `Event` est une dataclass gelée mais son champ `payload` est de type `Any`. Le bridge cellulaire reçoit un `CellState` dans le payload de `CELL_MESSAGE`, puis le journalise et le projette. Les consommateurs peuvent donc partager le même objet Event/CellState. Un consommateur qui modifie un dictionnaire ou une liste imbriquée peut modifier les données observées par les autres consommateurs, malgré le contrat apparent de données immuables.

**Décision recommandée pour le lot de correction :** rendre récursivement immuables les valeurs JSON contenues dans `activity`, `load`, `freshness`, `provenance` et `interactions`, puis fournir une conversion récursive vers dict/list JSON dans `to_json_dict()`. Préserver le format JSON sur le fil et les clés/valeurs existantes. Ajouter des tests ciblés sur dict imbriqué, liste imbriquée, interactions et copie indépendante du payload source. Avant modification, vérifier les consommateurs qui attendent des instances concrètes de `dict` ou `list` plutôt que les interfaces `Mapping` / `Sequence`.

Le contrat historique `CellSnapshot` mérite une distinction : il est gelé au niveau dataclass mais ne copie ni ne protège actuellement ses mappings. Il ne doit pas être silencieusement confondu avec le contrat canonique `CellState`. Son statut de compatibilité et ses usages doivent être réconciliés séparément ; ne pas élargir automatiquement le correctif à tous les snapshots historiques.

### Consumer memfd : couverture déjà présente

Correction du relevé précédent : `tests/runtime/test_cell_message_memfd.py` existe et contient six tests directs. Ils couvrent duplication, propriété des descripteurs, fermeture idempotente, événements non cellulaires, références absentes/incohérentes, doublons et rollback de duplication partielle. `tests/runtime/test_memfd_data_block.py` ajoute cinq tests du bloc lui-même et `tests/runtime/test_route_generation_memfd.py` couvre trois scénarios d'intégration avec le cycle de génération de route.

Conclusion : aucune suite supplémentaire du consumer memfd n'est requise dans le plan A2 actuel. Les scénarios essentiels existent déjà. Ne pas ajouter de tests redondants.

### Provider manuel : lacune ciblée confirmée

`tests/context/test_love_manual_installed_runtime_provider_0287_r7_r15_r3_r2.py` ne contient qu'un test, qui vérifie le refus de lecture en l'absence de ports enregistrés. La source possède pourtant trois transitions distinctes : enregistrement unique, refus de remplacement par une autre composition, nettoyage réservé au propriétaire exact, puis lecture/validation de la composition enregistrée.

Le cycle de possession n'est donc pas entièrement couvert par ce fichier. Prévoir des tests ciblés :
- première inscription et conservation de l'identité ;
- réinscription de la même composition acceptée ;
- remplacement par une autre composition refusé ;
- nettoyage par un propriétaire différent refusé sans effacer l'inscription ;
- nettoyage par le propriétaire exact, puis lecture refusée ;
- nouvelle inscription après nettoyage.

Les tests doivent isoler le singleton process-wide avec monkeypatch ou fixture et restaurer l'état même en cas d'échec. Ne pas ajouter un gestionnaire de cycle de vie : le provider et le propriétaire du runtime restent les seules autorités de cette liaison.

### Matrice A2 — état des décisions

| Sujet | Conclusion consolidée | Action |
|---|---|---|
| Propriétés Python | Justifiées pour vues, projections pures et contrôle d'accès aux ressources. | Garder les usages ciblés. |
| Hooks génériques d'attributs | Aucun besoin démontré. | Ne pas en introduire. |
| Métaclasse / descripteur handler | Validations présentes ; classe hôte et rattachement réaffectables après création. | Sceller uniquement les champs contractuels, avec tests négatifs. |
| Catalogue handler | Mappings en lecture seule, mais attributs d'index réaffectables. | Immuabilité effective à garantir. |
| InferenceAdapter.registry | Redondant dans le Launcher actuel ; peut servir à l'intégration externe. | Pas de changement sans besoin externe confirmé. |
| CellState | Copie profonde initiale, gel superficiel seulement ; payload Event partagé. | Gel récursif + export JSON récursif. |
| CellSnapshot historique | Dataclass gelée mais mappings mutables. | Traiter dans la réconciliation de compatibilité, pas par extension implicite. |
| Provider manuel | Tests du cycle de possession insuffisants. | Ajouter les six scénarios ciblés. |
| Consumer memfd | Tests directs et intégration déjà présents. | Aucun test redondant. |
| LifecycleManager | Utilisé par Launcher historique, absent du bootstrap OpenRC autonome 0289. | Documenter la frontière ; pas de remplacement d'autorité. |
| Fabriques OpenVINO/Qdrant/runtime | Injection et gates d'effets déjà testés. | Conserver les frontières actuelles. |

### Clôture de l'audit A2 et préparation des corrections

L'inventaire des principales familles runtime, proxys, factories, handlers, registres, contrats cellulaires, EventBus et memfd est maintenant suffisamment étayé pour arrêter la phase de découverte générale.

- `code_rule_review: complete`
- `property_and_hook_review: complete`
- `targeted_immutability_gaps: confirmed`
- `cell_state_recursive_freeze: correction_recommended`
- `handler_catalog_and_descriptor_sealing: correction_recommended`
- `manual_provider_ownership_tests: correction_recommended`
- `memfd_consumer_tests: existing_no_action`
- `inference_adapter_registry: retain_pending_external_api_confirmation`
- `code_rule_update_required: yes_after_implementation`

Aucun code ni test n'a été modifié dans cette étape. Aucun test, Ruff ou Pyright n'a été exécuté ; les conclusions proviennent de la lecture statique des sources et tests. Le présent fichier est le seul fichier modifié.

### Ordre du prochain lot

1. Ajouter les tests de possession du provider manuel et les tests négatifs de réaffectation du catalogue/descripteur.
2. Implémenter le scellement minimal des déclarations handler/catalogue sans introduire de métaclasse générique supplémentaire.
3. Implémenter le gel récursif de CellState avec sérialisation JSON récursive et vérifier les consommateurs.
4. Mettre à jour les contrats et règles de développement qui décrivent ces garanties.
5. Exécuter les suites ciblées puis les contrats/kernel concernés ; Ruff et Pyright selon la portée modifiée.



## A2 — Première vague de corrections appliquée (2026-12-07)

### Tests ajoutés avant correction

- Le contrat handler teste maintenant la réaffectation et la suppression de chaque champ déclaratif ainsi que de `__handler_descriptor__`.
- Le catalogue teste la réaffectation et la suppression de ses deux index et de son marqueur interne de scellement.
- Le provider manuel teste l'enregistrement initial, la réinscription de la même composition, le refus de remplacement, le refus de nettoyage par un autre owner, le nettoyage par le owner exact et la réinscription après nettoyage.
- CellState teste désormais les mappings imbriqués, les séquences imbriquées, les interactions, la copie défensive de l'entrée et le détachement de l'export JSON.
- La projection Cell Lens teste la sérialisation JSON d'un CellState contenant des mappings et listes imbriqués.

### Corrections de production appliquées

- `SchedulerHandlerMeta` scelle les attributs déclaratifs contractuels et le descripteur certifié après création de la classe concrète. Les tentatives de réaffectation ou suppression lèvent `AttributeError`. La métaclasse ne lance toujours aucun handler.
- `SchedulerHandlerCatalog` scelle ses index après construction. Les mappings sont déjà protégés par `MappingProxyType`; les références d'index ne peuvent plus être remplacées ni supprimées par l'API objet ordinaire.
- `CellState` gèle récursivement les mappings JSON en `MappingProxyType` et les séquences en tuples après copie/normalisation JSON. L'export récursif recrée des dict/list détachés et conserve le format JSON existant.
- `CellRenderPoint.to_json_dict()` effectue une conversion récursive des mappings/tuples, afin que les projections Cell Lens restent sérialisables en JSON même avec un CellState profondément immuable.
- Le consumer memfd n'a reçu aucune modification : ses tests directs et d'intégration existaient déjà.

### Fichiers modifiés pendant cette vague

- `src/kernel/scheduler_handler_contract.py`
- `src/kernel/scheduler_handler_catalog.py`
- `src/contracts/cell.py`
- `src/visualization/cell_lens_projection.py`
- `tests/rules/test_scheduler_handler_contract_0287_r16_r26_r1_rule.py`
- `tests/rules/test_scheduler_handler_catalog_0287_r16_r27_rule.py`
- `tests/context/test_love_manual_installed_runtime_provider_0287_r7_r15_r3_r2.py`
- `tests/contracts/test_cell_state.py`
- `tests/visualization/test_cell_lens_projection.py`
- `doc/architecture/CELLULAR_AUTOMATON.md`
- `doc/DEVELOPMENT_CONTRACT.md`

### Réserves et validation

- Le provider manuel est couvert par des tests ciblés mais son cycle complet n'a pas été exécuté dans cet environnement.
- Les règles historiques de handlers restent sous `doc/history/code-rules/` ; elles ne sont pas ressuscitées dans `doc/code-rules/`. Le contrat courant porte désormais les garanties actualisées.
- `InferenceAdapter.registry` est conservée ; aucune suppression d'API n'est justifiée sans confirmer les intégrations hors dépôt.
- Le contrat historique `CellSnapshot` reste distinct et n'a pas été modifié.
- Aucun test, Ruff ou Pyright n'a été exécuté dans cette session : les changements ont été publiés par commits GitHub, sans environnement local de test disponible. Les nouveaux tests sont donc ajoutés mais non encore validés par exécution.
- Les changements de cette vague ne modifient ni EventBus, ni Scheduler, ni les autorités de cycle de vie, ni les formats de données JSON publiés.

### Suite immédiate

1. Vérifier les derniers diffs et les statuts CI de la branche.
2. Corriger toute incompatibilité de typing/lint révélée par CI.
3. Exécuter les suites ciblées contracts/kernel/context/visualization.
4. Si elles sont vertes, mettre à jour les règles de développement courantes et clore A2. Ne pas élargir le correctif à `CellSnapshot` sans décision distincte.



### Relecture finale de la première vague

Après la première publication des corrections, les tests de projection ont été complétés avec des assertions explicitement typées sur les structures JSON imbriquées. Les helpers de gel utilisent maintenant uniquement les primitives immuables `MappingProxyType` et `tuple`, sans sous-classes personnalisées de `dict` ou `list`. Cela conserve des types de données simples et un export JSON récursif explicite.

Dernier commit de cette vague : `9b2fd9996406e43cdbc87adbd218e109fa7de34f`.

Le dépôt ne signale aucun statut CI ni workflow push pour ce commit. Cela ne vaut pas validation d'exécution : les suites doivent encore être lancées dans le worktree local avant de considérer les corrections comme validées.



### Validation A2 — contrôle statique de cohérence après corrections

La relecture des fichiers modifiés a permis de corriger un défaut de cohérence antérieur aux changements de production : deux tests de règles lisaient encore les anciens chemins `doc/architecture/` et `doc/code-rules/`, alors que ces références avaient été archivées sous `doc/history/`. Les tests pointent désormais vers les documents historiques conservés. Le contrôle ne réintroduit aucun document de règle dans la documentation courante.

Le test du contrat handler ne fige plus l'ancienne formulation « EventBus observation-only ». La documentation courante `CELLULAR_AUTOMATON.md` décrit déjà EventBus comme transport des messages cellulaires et des observations, conformément à la frontière actuelle du projet.

Le contrôle du dépôt confirme également qu'aucun workflow GitHub Actions n'est actif dans `.github/workflows/` ; son README interdit explicitement d'y ajouter des workflows. Les validations automatisées ne peuvent donc pas être déclenchées depuis cette branche. Le worktree local de développement n'est pas accessible dans cet environnement : aucune exécution pytest/Ruff/Pyright n'est revendiquée.

La relecture statique des consommateurs CellState identifiés confirme que les chemins de publication/journalisation passent par `to_json_dict()` ou `CellState.from_payload()`, et que la projection Cell Lens convertit les mappings/tuples imbriqués en structures JSON détachées. Le consommateur Linux consulte les interfaces `Mapping` et les valeurs scalaires ; il ne dépend pas d'une liste mutable imbriquée.

**Statut :** les incohérences de chemins documentaires et la formulation obsolète du test ont été corrigées. La validation d'exécution reste à faire dans le worktree Gentoo/local avant clôture A2.


### A2 — correction complémentaire du contrat de métaclasse (2026-12-07)

La relecture du chemin de création des handlers a révélé un contournement :
une sous-classe concrète pouvait déclarer `ABSTRACT_HANDLER = True`, redéfinir
`execute()` et hériter du `__handler_descriptor__` de son parent sans déclarer
son propre contrat. Elle pouvait ainsi présenter un comportement spécialisé
sous le descripteur certifié d'une autre classe.

La métaclasse ne traite désormais ce marqueur comme une exemption que si
`ABCMeta` considère effectivement la classe comme abstraite
(`inspect.isabstract`). Une classe concrète doit toujours déclarer localement
l'ensemble des attributs contractuels, même si elle tente de se marquer abstraite.
Un test de règle reproduit précisément le contournement et attend le rejet de
la définition.

Cette correction ne change ni l'autorité du Scheduler, ni le catalogue, ni le
cycle de vie d'exécution. Le test a été ajouté mais n'a pas été exécuté dans
cet environnement ; la validation pytest/Ruff/Pyright reste à effectuer dans
le worktree local.



### A2 — gel récursif des attributs de notices handler (2026-12-07)

La relecture de `HandlerLifecycleNotice` a confirmé que la dataclass gelée et
le `MappingProxyType` initial ne protégeaient que la table externe :
les dictionnaires et listes imbriqués restaient modifiables, y compris via une
référence conservée par le producteur après publication.

Le constructeur copie maintenant récursivement les mappings et transforme
les listes/tuples en tuples, les ensembles en frozensets et les bytearrays en
bytes. La copie détache donc aussi la notice de ses conteneurs source ; les
feuilles non conteneurs sont conservées telles quelles. Un test couvre la
mutation de la source après publication et les tentatives de mutation des
conteneurs imbriqués.

La portée est volontairement limitée aux attributs de notice : aucune nouvelle
abstraction de sérialisation ni aucun mécanisme générique d'immutabilité n'est
introduit. Le test ajouté n'a pas été exécuté dans cet environnement ; les
suites ciblées et les contrôles Ruff/Pyright restent à valider localement.



### A2 — validation stricte des attributs avancés des handlers (2026-12-07)

La relecture des contrats a relevé trois coercitions ou acceptations trop permissives :
- une chaîne ressemblant à une valeur d'enum pouvait être fournie à
  `HandlerExecutionPolicy.idempotency` sans être un membre de
  `HandlerIdempotencyKind` ;
- une chaîne passée à `laboratory_compatibility` était parcourue caractère
  par caractère au lieu d'être refusée comme valeur de mauvais type ;
- `bool` était accepté comme version de contrat, car Python le considère
  comme une sous-classe de `int`.

La validation exige maintenant le type enum exact attendu, un tuple pour les
compatibilités de laboratoire, et un entier positif qui n'est pas un booléen.
Le descripteur valide également les types de sa politique et de ses
informations. Enfin, la métaclasse ne convertit plus les références handler et
capability en chaînes : les valeurs mal typées sont rejetées au lieu d'être
silencieusement normalisées.

Des tests ciblés couvrent ces cas. Ils sont ajoutés mais non exécutés ici ;
Ruff, Pyright et les suites pytest restent à valider dans le worktree local.



La même vérification a été étendue à `HandlerCapabilityKey` dans le catalogue :
une version booléenne ne peut pas être utilisée comme version de capacité, et
`SchedulerHandlerBinding` rejette maintenant une référence handler qui n'est
pas une chaîne valide. Le test du catalogue couvre explicitement le cas
`contract_version=True`.



### A2 — validation des bindings et notices de cycle de vie (2026-12-07)

La construction directe d'un `SchedulerHandlerBinding` vérifiait les relations
entre ses champs, mais déréférençait `key`, `handler_type` et `descriptor`
avant de garantir leurs types. Une entrée mal formée pouvait donc provoquer
une erreur indirecte (`AttributeError`) au lieu d'un rejet contractuel clair.
Le binding vérifie désormais d'abord les trois types, puis contrôle la
cohérence avec le descripteur certifié du handler. Des tests couvrent les
trois composants mal typés.

Le même principe est appliqué aux notices de cycle de vie : `phase` et
`level` doivent être leurs enums respectives, aussi bien à l'entrée de
`HandlerDescriptor.notice()` qu'à la construction directe d'une notice.
Cela évite qu'une valeur textuelle ressemblante ne passe la frontière puis
échoue plus tard dans le rendu ou le sink. Des tests ciblés couvrent les
entrées non typées.

Ces contrôles restent des validations de contrat ; ils ne déplacent aucune
décision d'exécution vers le catalogue ou le sink. Les tests ajoutés ne sont
pas exécutés dans cet environnement.



### A2 — références déclaratives non vides (2026-12-07)

La validation des préfixes ne suffisait pas : des valeurs comme
`handler: `, `capability:` ou `timeout-policy:` satisfaisaient le contrôle
de préfixe tout en ne désignant aucune ressource. Le validateur commun des
références handler exige maintenant un suffixe non vide après le préfixe
typé ; les clés et bindings du catalogue appliquent la même exigence à leurs
références capability et handler. Des tests couvrent les suffixes vides ou
composés d'espaces. Les tests ne sont pas exécutés dans cet environnement.



La frontière des attributs de notice est également stricte : l'argument
`attributes` doit être un `Mapping`, et ses clés doivent être des chaînes
non vides. Cette validation intervient à l'entrée de
`HandlerDescriptor.notice()` puis lors du gel de la notice, y compris si
celle-ci est construite directement. Les tests couvrent un conteneur non
mapping et une clé non textuelle ; ils restent à exécuter localement.



### A2 — exclusion des handlers abstraits du catalogue (2026-12-07)

La relecture du chemin de résolution a révélé qu'une sous-classe abstraite
pouvait hériter d'un descripteur valide d'un handler concret. Le contrôle
d'héritage seul ne suffisait donc pas à garantir qu'une entrée du catalogue
était instanciable : le catalogue pouvait accepter une classe abstraite qui
ne pourrait jamais être construite pour exécuter la capacité.

La méthode from_handler_type() vérifie maintenant que la classe est concrète
avant d'extraire son descripteur. Un test crée une sous-classe abstraite qui
possède son propre descripteur certifié et vérifie son rejet explicite. Cette
règle reste localisée à la frontière du catalogue ; elle ne modifie ni le cycle
de vie des handlers ni l'autorité du Scheduler. Le test ajouté n'a pas été
exécuté dans cet environnement.


### A2 — validation de la résolution par référence handler (2026-12-07)

La méthode by_handler_ref() acceptait directement toute valeur comme clé de
mapping. Une entrée mal typée ou une référence vide pouvait donc produire une
TypeError indirecte ou un résultat de recherche incohérent, alors que les
références sont déjà strictement typées à la déclaration et dans les bindings.

La validation du format handler:... est maintenant partagée entre le binding
et le point d'entrée de résolution. Une référence mal formée ou non textuelle
est rejetée avant l'accès à l'index. Un test couvre le suffixe vide, le suffixe
blanc et une valeur non textuelle. Cette validation ne change pas la résolution
exacte par identité de classe, capacité et version. Le test ajouté n'a pas été
exécuté dans cet environnement.


### 2026-12-07 — A2 : confrontation avec la suite complète exécutée localement

Le mainteneur a exécuté les validations sur le HEAD local `133772838a0cbc2cb1a1050d632544fd153d2d8a` (branche `docs/unification-027x`). Le `git status --short` communiqué est vide.

Résultats rapportés :

- tests A2 ciblés : **25 passed** ;
- `tests/contracts/` et `tests/kernel/` : **115 passed** ;
- suite complète : **3740 passed, 909 failed, 1 skipped**.

Ces résultats sont ceux de l'exécution locale rapportée par le mainteneur. Ils ne constituent pas une exécution dans l'environnement de l'audit.

#### Répartition générale des échecs

- **886 échecs dans `tests/rules/`** ;
- **23 échecs hors de `tests/rules/`** : 9 dans `tests/context/` et `tests/observability/`, 7 dans `tests/tools/`, 7 dans `tests/visualization/`.

L'analyse des traces relève au moins **656 échecs terminés par `FileNotFoundError`**. Le rapport contient 685 occurrences de chemins manquants, correspondant à 590 chemins distincts ; les chemins concernés sont dans l'arborescence documentaire `doc/`. Une part importante des tests de règles continue donc à ouvrir les anciens emplacements alors que les ressources ont été déplacées sous `doc/history/`. Ce constat prolonge le balayage A2 précédent, mais ne permet pas de classer automatiquement les 886 échecs comme de simples chemins morts : le rapport contient aussi des assertions textuelles ou structurelles en désaccord avec l'état documentaire courant.

Les autres échecs des règles doivent être regroupés par contrat et par famille avant toute correction. Les tests qui verrouillent des formulations historiques, des manifestes ou des fichiers d'archive ne doivent pas être réparés un par un sans stratégie cohérente de compatibilité historique et de réconciliation documentaire (étape C).

#### Écarts fonctionnels hors tests de règles

| Surface / tests | Constat établi dans le code ou la trace | Qualification provisoire |
|---|---|---|
| Bridge EventBus / Cell Lens — tests 0289 et composition 0287 r16-r58 | Le bridge écrit dans le journal de transport les événements non reconnus comme publications `CellState`, puis exclut explicitement les publications `CELL_MESSAGE` portant un `CellState`. Les tests attendent pourtant une entrée de transport pour ces publications. Le journal de cellules et le journal de transport sont donc incomplets par rapport à cette attente. | Écart réel entre implémentation et contrat de test. À arbitrer en conservant le fait qu'un `CELL_MESSAGE` est à la fois un message EventBus et, si son payload est un état, une cellule projetée dans le journal d'états ; ne pas recopier le payload dans le journal de transport. |
| Composition OpenRC — test du nombre de `passive_observers` | La composition installe deux consommateurs distincts : `EventBusCellLensLiveBridge` et `CellLensLinuxRuntimeObserver`. Le test attend un seul consommateur. | Le test semble conserver une cardinalité antérieure ; vérifier la responsabilité distincte des deux consommateurs avant de modifier le runtime. |
| Notices handler, adaptateurs E5 et projection Qdrant | Les tests exigent `activity.cell_lens.zone_id` (`scheduler-handlers`, `inference`, `vector-projection`). Les producteurs actuels publient `component_name`, sans `zone_id`. Le regroupement courant est dérivé par la projection/layout des cellules et non par trois zones déclarées dans chaque producteur. | Attente de test vraisemblablement héritée d'un ancien modèle de zones. Ne pas réintroduire de `zone_id` par défaut : le modèle courant distingue les groupes d'affichage et les relations observées. |
| Collecteur matériel Linux | `to_cell_states()` construit actuellement un `component_id` suffixé par le nom d'hôte, tandis que le test attend exactement `LinuxHardwareCollector.COMPONENT_ID`. L'hôte est également déjà présent dans la provenance et les références de ressources. | Question d'identité à trancher : identité stable du composant versus instance par hôte. Le contrat de cellule doit être cohérent avec les autres producteurs et le regroupement multi-hôte. |
| Scheduler / producteurs cellulaires | Le test fournit `operational_interval` au constructeur et attend le démarrage/arrêt des publishers `KernelTelemetry` et `LinuxHardwareCollector`. Le constructeur Scheduler actuel n'accepte pas cet argument et `run()`/`_finalize()` ne démarrent ni n'arrêtent ces publishers. La composition installée exige par ailleurs les attributs opérationnels du Scheduler. | Lacune d'intégration potentielle importante. Examiner le cycle de vie des producteurs et le double rôle du collecteur matériel dans le Scheduler et l'observateur Linux avant de choisir un branchement ; ne pas ajouter un deuxième propriétaire du cycle de vie. |
| Copilot advisory / workflow — tests 0277, 0279 et 0275 | Les fixtures de tests fournissent quatre champs de première opinion. Le script courant exige exactement dix champs, dont les représentations scientifiques, besoins de données/analyse/visualisation, preuves et plan de rapport. | Fixtures de tests obsolètes par rapport au contrat courant du script ; conserver le schéma strict si celui-ci est bien le contrat retenu. |
| VisPy — satellites de processus | `_process_satellite_geometry()` appelle `_unit_hash()`, nom non défini/importé dans le module. | Défaut d'exécution direct confirmé par `NameError`. |
| VisPy — extrémités de transport inconnues | `_transport_component_positions()` crée une ancre synthétique pour chaque endpoint observé, même si aucune cellule ni déclaration connue ne l'identifie. `_transport_geometry()` traite ensuite cette ancre comme une destination connue et dessine un segment. | Défaut de sémantique probable : un endpoint inconnu ne doit pas devenir un composant réel. Les ancres doivent être limitées aux composants déclarés/connus ; aucun destinataire caché ne doit être inventé. |
| VisPy — liens d'architecture | Le code actuel retourne volontairement zéro lien dans `_architecture_relationship_geometry()`, car une dépendance déclarée n'est pas un tunnel observé. Un test ancien exige au contraire des liens Scheduler→composants. | Contradiction de générations de tests. Conserver la séparation validée entre déclaration architecturale et trafic observé ; réconcilier le test ancien plutôt que fabriquer des tunnels. |
| VisPy — relations processus/ressources | Un test ancien attend des relations issues de `host-resource-association` et `explicit-component-process-binding`; le code courant ne dessine que les `virtual-process-component-binding` dans le mode explicite. Un test plus récent sépare justement les liens virtuels des relations observées. | Sémantique à clarifier dans la matrice des interactions avant modification ; ne pas fusionner association de provenance, liaison virtuelle et transport EventBus. |
| Layout Cell Lens | Le slug hôte est calculé à partir de `host:bareaux` sans retirer le préfixe `host:`, alors que les tests attendent `bareaux`. | Défaut de normalisation local confirmé. |
| Import du visualiseur VisPy | Plusieurs tests échouent à importer `SCHEDULER_RUNTIME_COMPONENT_SPECS` depuis `kernel.scheduler`, alors que la constante est présente dans le fichier source de la branche. | Anomalie d'import à reproduire et diagnostiquer (résolution de module, environnement pytest ou ordre d'import) avant toute modification du symbole. |
| Dispatch de recherche autorisée | Un test d'intégration attend un `SCHEDULER_ROUTE_REQUEST` sur l'EventBus, mais n'en reçoit aucun dans son délai d'une seconde. | Échec comportemental non diagnostiqué ; suivre la commande, l'admission Scheduler, la mise en queue, le dispatch et la publication avant de conclure. |

#### Conséquence pour la suite A2

1. Terminer l'inventaire des 23 échecs hors `tests/rules/`, en séparant les défauts directs, les attentes historiques et les problèmes d'environnement/import.
2. Cartographier les 590 chemins documentaires manquants par destination réelle : archive existante, document supprimé, ressource renommée ou assertion obsolète.
3. Regrouper les 886 échecs de règles par famille et par nature de preuve (présence documentaire, inspection de source, AST, comportement) ; ne pas assimiler un marqueur absent à une régression runtime.
4. Mettre à jour la matrice A2 et le présent journal avec les preuves avant de proposer un plan de correction.
5. Conformément au contrat de développement, aucune correction de code ni réparation ponctuelle des tests ne commence avant la clôture de l'audit et la validation du plan ordonné.

Aucune modification de code n'est faite dans ce relevé. La seule actualisation porte sur le contrat de suivi A2 ; les tests ne sont pas déclarés réexécutés par l'assistant.



### A2 — diagnostic du dispatch autorisé et frontière des producteurs (2026-12-07)

#### Dispatch de recherche autorisée : cause racine identifiée

Le timeout de `test_authorized_research_is_emitted_through_real_scheduler_objects`
est maintenant expliqué par un conflit d'enregistrement, et non par une
défaillance de la queue ou de la publication EventBus :

1. `Scheduler.__init__()` enregistre systématiquement
   `_SchedulerRouteRequestHandler` pour `SCHEDULER_ROUTE_REQUEST`.
   Ce handler conserve l'événement dans `received_route_requests` et renvoie
   seulement un accusé générique.
2. `register_existing_scheduler_route_handler()` cherche ensuite à installer
   `ControlProxySchedulerRouteRequestHandler`, mais refuse tout handler déjà
   présent qui n'est pas une instance de cette classe.
3. Dans le test d'intégration, la commande retourne donc avant
   `scheduler.emit(event)` avec `handler-registration-failed`. Le test attend
   malgré tout un événement sur l'abonnement EventBus ; aucun événement de
   route n'a été émis et l'attente finit en timeout.

Le chemin est démontré par les sources de
`src/kernel/scheduler.py`,
`src/context/github_research_scheduler_dispatch_0287.py`,
`src/kernel/dispatcher.py` et
`tests/rules/test_github_research_scheduler_dispatch_0287_rule.py`.
Le défaut se situe à la jonction entre le handler générique préinstallé par le
Scheduler et le handler métier ControlProxy exigé par le dispatch autorisé.
Il faudra choisir une seule stratégie de composition qui conserve Scheduler
comme autorité : soit le Scheduler ne préenregistre pas ce handler générique
lorsqu'un binding métier est attendu, soit le binding métier remplace ce
handler selon une règle explicite et contrôlée. Il ne faut ni créer un second
Scheduler, ni contourner la validation d'identité des handlers sans contrat.
Aucune de ces corrections n'est appliquée pendant l'audit.

#### Producteurs cellulaires : responsabilités actuellement distinctes

Les producteurs `KernelTelemetry` et `LinuxHardwareCollector` exposent chacun
`start(event_bus, interval_seconds=...)` et `stop()`. En revanche, le
`Scheduler` actuel ne les démarre ni ne les arrête : sa documentation de
classe indique explicitement qu'aucun producteur cellulaire périodique n'est
lancé au démarrage.

Le collecteur matériel est aussi utilisé par
`CellLensLinuxRuntimeObserver`, qui est décrit comme propriétaire côté
application-runtime. Cet observateur effectue un instantané au démarrage et
après une activité cellulaire observée ; il ne crée pas de timer et ne
déclenche pas de scan sur ses propres publications. Cette voie est distincte
du publisher périodique autonome de `LinuxHardwareCollector`.

La divergence du test `test_scheduler_starts_and_stops_both_cellular_producers`
est donc réelle au niveau du contrat de cycle de vie, mais son verdict
architectural reste ouvert : le test impose au Scheduler la propriété des deux
publishers, alors que le chemin Linux runtime documente un observateur possédé
par l'application. Avant toute correction, il faut établir si le producteur
périodique est un composant du runtime Scheduler, un mode alternatif à
l'observateur événementiel, ou un doublon à supprimer. Ne pas démarrer les deux
voies simultanément sans définir explicitement leur exclusivité et leur
propriétaire ; éviter en particulier deux collectes concurrentes du même hôte.

#### Statut

- Cause racine du timeout de dispatch : **conflit de handler confirmé**.
- Cycle de vie des producteurs : **écart de contrat confirmé, arbitrage d'architecture requis**.
- Aucun code ni test n'a été modifié.
- Aucun test n'a été exécuté par l'assistant dans cet environnement.



### A2 — approfondissement des géométries Cell Lens (2026-12-07)

#### Défauts d'implémentation confirmés

| Zone | Preuve dans le code courant | Diagnostic |
|---|---|---|
| Satellites de processus | `tools/visualize_cell_population_vispy.py::_process_satellite_geometry` appelle `_unit_hash`, alors que le symbole n'est ni défini ni importé dans ce module. La fonction existe dans `visualization.cell_lens_layout`. | `NameError` certain dès qu'un processus lié doit être placé en satellite. Importer ou partager le helper sera une correction ciblée à prévoir. |
| Destinataires de transport inconnus | `_transport_component_positions` ajoute une ancre `_stable_transport_anchor` à chaque participant d'événement absent des points observés. `_transport_geometry` trouve ensuite cette ancre et dessine le segment. | Contradiction directe avec le contrat affiché dans le commentaire de `_transport_geometry` et avec le test qui exige une impulsion d'origine sans tunnel vers un destinataire inconnu. Défaut fonctionnel confirmé. |
| Normalisation de l'hôte | `cell_lens_layout::_identity` applique à `host:bareaux` une normalisation qui conserve le préfixe `host:`, produisant `host-bareaux`. Le test attend `bareaux` dans l'identifiant du collecteur Linux. | Défaut de normalisation confirmé ; les références hôte doivent être converties en slug sans le préfixe de type. |
 
#### Contrats de relations : tests historiques incompatibles

Le test historique `tests/tools/test_visualize_cell_population_vispy.py::test_relationship_geometry_uses_only_explicit_visible_references`
fournit les types `host-resource-association` et
`explicit-component-process-binding`, puis attend deux liens en appelant
`_relationship_geometry(points)` sans option.

Le contrat plus récent de
`tests/visualization/test_cell_lens_vispy_geometry.py` est différent :
seul `virtual-process-component-binding` peut produire une relation, et
seulement avec `virtual_only=True`. Les associations de ressources, les
sources matérielles et les participants de dispatch ne sont pas des liens
processus-composant. Le code courant suit cette séparation stricte.

Conclusion : ne pas réactiver les anciens types de liens pour faire passer le
test historique. Il faut réaligner ce test sur le contrat actuel, après
validation de la sémantique voulue pour les relations virtuelles.

#### Géométrie des groupes

`cell_lens_layout::_semantic_group` classe les cellules observées dans les
trois groupes applications, Scheduler et matériel. Les tests de groupes qui
attendent ces trois catégories sont cohérents avec l'implémentation courante.
En revanche, `test_unbound_process_cells_share_the_process_collector_zone`
et `test_all_observed_cells_are_classified_into_the_three_architecture_groups`
dépendent de la normalisation hôte précédente ; leur échec peut être une
conséquence du slug `host-bareaux`, pas d'une mauvaise classification.

#### Import du catalogue Scheduler dans VisPy

Le module VisPy importe `SCHEDULER_RUNTIME_COMPONENT_SPECS` depuis
`kernel.scheduler`, et ce symbole est bien défini au niveau module dans
`src/kernel/scheduler.py`. L'échec d'import rapporté par la suite ne peut donc
pas être attribué à un symbole absent dans la source examinée. Il reste à
reproduire dans l'environnement pytest et à contrôler la résolution de
`kernel` (ordre de `sys.path`, module homonyme déjà chargé, racine
`src` effectivement présente). Aucun changement d'export n'est justifié
avant cette reproduction.

#### Statut actualisé des échecs VisPy/layout

- Défauts directs confirmés : helper `_unit_hash` absent du module appelant ;
  ancres synthétiques pour destinations inconnues ; préfixe hôte conservé
  dans le slug.
- Attente historique à réaligner : types de relations et appel par défaut.
- Cohérent avec le contrat courant : absence de tunnels de dépendances
  déclaratives ; exclusion des observateurs passifs du transport ; diffusion
  uniquement vers les cellules de composants effectivement observées.
- Non résolu : échec d'import du catalogue Scheduler, faute de reproduction
  de la résolution de modules.
- Aucun code ni test n'a été modifié et aucun test n'a été réexécuté.


### A2 — frontière publique du binding de catalogue (2026-12-07)

La relecture de `SchedulerHandlerBinding` a révélé une asymétrie dans la
protection contre les handlers abstraits. Le constructeur de fabrique
`from_handler_type()` rejette bien une classe abstraite avec
`inspect.isabstract()`. En revanche, `SchedulerHandlerBinding` est aussi un
dataclass public constructible directement, et son `__post_init__()` vérifie
l'héritage, le descripteur certifié et la cohérence des références, mais ne
vérifie pas que `handler_type` soit concret.

Une sous-classe abstraite qui hérite du descripteur d'un handler concret peut
donc contourner la garde en construisant directement un binding avec le
descripteur hérité, si les champs du binding correspondent à ce descripteur.
La protection ajoutée à `from_handler_type()` ne couvre pas toutes les voies
publiques de construction.

**Qualification : défaut de contrat confirmé par inspection statique.** La
frontière à garantir est l'invariant du binding lui-même, pas seulement celui
de sa fabrique. La correction devra être localisée dans la validation du
binding, avec un test qui construit directement un binding à partir d'une
sous-classe abstraite et d'un descripteur hérité. Aucun correctif n'est appliqué
pendant cette étape d'audit et aucun test n'a été exécuté ici.

#### Point de vigilance de typage

Le catalogue et le contrat utilisent encore plusieurs annotations
`Any`/ `type[Any]` pour les types de commande et de résultat, alors que
`SchedulerHandler` est générique en `CommandT` et `ResultT`. Cela mérite une
vérification ciblée au regard de l'objectif Pyright strict : déterminer si ces
types doivent rester volontairement effacés à la frontière hétérogène du
catalogue, ou si un alias générique/protocole permet de préserver davantage
l'information sans rendre le catalogue inutilisable. Ce point est **à
qualifier**, pas encore déclaré défaut : l'effacement peut être intentionnel
pour stocker plusieurs couples de types dans un même catalogue.



### A2 — certification effective du descripteur de handler (2026-12-07)

La relecture croisée de `SchedulerHandlerMeta` et
`SchedulerHandlerBinding` met au jour une seconde voie de contournement du
contrat de catalogue.

La métaclasse attache un objet `__handler_descriptor__` après validation et
scelle cet attribut ainsi que les champs déclaratifs. Cependant, elle ne
scelle pas la méthode de classe `descriptor()`. Une classe concrète peut donc
redéfinir cette méthode et retourner un autre `HandlerDescriptor`. Or
`SchedulerHandlerBinding.from_handler_type()` et `__post_init__()` lisent
`handler_type.descriptor()`, puis prennent l'identité de cette valeur comme
preuve qu'elle est celle certifiée. La redéfinition fournit précisément sa
propre valeur de référence et contourne ainsi la certification attachée par la
métaclasse.

**Qualification : défaut de frontière de confiance confirmé par inspection
statique.** La source de vérité doit être le descripteur attaché et scellé par
la métaclasse, et non une méthode de classe surchargeable. Il faut tester un
handler concret qui redéfinit `descriptor()` pour retourner un descripteur
divergent, puis décider si cette méthode doit être scellée ou si la lecture du
descripteur certifié doit être faite par un accès non surchargeable. Aucun
correctif ni test n'a été appliqué/exécuté pendant l'audit.

#### Invariants de binding à verrouiller ensemble

Deux défauts distincts touchent désormais le même point d'entrée public :

1. `SchedulerHandlerBinding.__post_init__()` ne rejette pas lui-même un type
   abstrait ; la garde `isabstract()` n'existe que dans la fabrique
   `from_handler_type()`.
2. La vérification d'identité du descripteur appelle une méthode surchargeable,
   au lieu de comparer au descripteur effectivement certifié par la métaclasse.

La correction devra renforcer l'invariant du binding direct et la provenance
du descripteur en une seule frontière cohérente, sans rendre le catalogue
responsable de l'instanciation ou du cycle de vie des handlers.



### A2 — échecs Copilot advisory des outils (2026-12-07)

La comparaison des deux tests outils en échec avec le script actuellement
appelé par le workflow établit une incompatibilité de fixture :

- `tests/tools/test_github_copilot_advisory_optional_0277.py::test_valid_copilot_response_builds_non_authoritative_artifact`
  fournit seulement quatre champs (`concrete_objective`,
  `expected_result`, `provided_constraints`, `success_criteria`).
- `tests/tools/test_github_copilot_advisory_response_extraction_0279.py::test_jsonl_cli_response_builds_advisory_artifact`
  fournit le même sous-ensemble de quatre champs.
- Le script courant `templates/github/scripts/run_autodoc_copilot_advisory.py`
  appelle `extract_first_opinion()`, qui exige exactement les dix champs
  `_FIRST_OPINION_RESPONSE_KEYS`, dont notamment les représentations
  scientifiques, besoins de données, exigences d'analyse/visualisation/preuves
  et plan du rapport.
- Le contrat d'intake v1/v2 de
  `tests/context/test_copilot_advisory_v1_v2_intake_compatibility_0287_r7_r3.py`
  confirme que le schéma v2 est distinct du schéma v1 et conserve le premier
  avis comme artefact consultatif séparé de la demande faisant autorité.

**Qualification : deux tests outils ont des fixtures obsolètes au regard du
contrat v2 courant**, et non une preuve d'un défaut de validation du script.
Le test d'extraction v1 à six champs peut rester pertinent pour la fonction
historique `extract_advisory()`, mais il ne représente plus le chemin CLI
utilisé par `main()`. Il faut réaligner uniquement les réponses de fixture
CLI sur les dix champs exacts, sans réintroduire le schéma historique dans le
workflow courant. Aucun test n'a été modifié ni exécuté pendant l'audit.



Le troisième échec outil
`tests/tools/test_github_dual_artifact_actions_workflow_0275.py::test_scripts_build_three_separate_artifacts`
réutilise lui aussi une réponse factice à quatre champs avant d'appeler le
même script CLI. Il appartient donc à la même famille de fixtures obsolètes :
**3 des 23 échecs hors règles sont maintenant reliés au décalage entre le
fixture quatre champs et le contrat CLI v2 à dix champs.** La suite de ce
classement doit encore vérifier les autres assertions et les erreurs
d'exécution séparément.



### A2 — première classification des règles documentaires (2026-12-07)

#### Famille dominante : tests restés sur les anciens chemins après consolidation

Le rapport complet contient 886 échecs dans `tests/rules/`. Le rapprochement
des tests représentatifs avec l'arborescence de la branche montre une famille
transversale : plusieurs règles de phases anciennes continuent à lire les
chemins de travail historiques, alors que la documentation de référence
déclare désormais que les audits, rapports de patches, essais et procédures
remplacées sont archivés sous `doc/history/`.

Cette migration est visible dans `doc/README.md`, qui distingue les documents
de référence actifs des archives historiques. Elle est également vérifiable
sur les artefacts eux-mêmes : les contenus existent sous leur nouveau chemin,
mais pas sous le chemin exigé par les tests.

Exemples vérifiés :

| Test / famille | Chemin attendu par le test | Artefact retrouvé | Qualification |
|---|---|---|---|
| ControlProxy 0079-r2 | `doc/architecture/CONTROLPROXY_SIZING_PREPARE_PROTOCOL.md` | `doc/history/architecture/CONTROLPROXY_SIZING_PREPARE_PROTOCOL.md` | Test de phase ancien non migré avec son document. |
| État architecture 0154 | `doc/architecture/CURRENT_ARCHITECTURE_STATE_0154.md` | `doc/history/architecture/CURRENT_ARCHITECTURE_STATE_0154.md` | Snapshot historique conservé, mais plus à la racine active. |
| VisPy Cell Lens | `doc/visualization/VISPY_CELL_LENS_VIEWER.md` | `doc/history/visualization/VISPY_CELL_LENS_VIEWER.md` | Contrat de phase archivé ; le test continue à exiger l'ancien emplacement. |
| Manifeste VisPy | `doc/manifests/MANIFEST_PART9_1_VISPY_CELL_LENS_VIEWER.md` | `doc/history/manifests/MANIFEST_PART9_1_VISPY_CELL_LENS_VIEWER.md` | Même décalage de migration. |
| Data Surface/EventBus 0224 | `doc/architecture/DATA_SURFACE_EVENTBUS_UPSTREAM_CONTRACT_0224.md` et `doc/code-rules/0224_...md` | Les deux fichiers sont présents sous `doc/history/architecture/` et `doc/history/code-rules/` | Le test de règle historique n'a pas suivi l'archivage. |

Le cas de consolidation 0270 est particulièrement révélateur :
`tests/rules/test_operational_documentation_consolidation_0270_rule.py`
continue à ouvrir `doc/architecture/CURRENT_ARCHITECTURE_STATE_0154.md`,
alors que le fichier est désormais archivé et que `doc/README.md` décrit
explicitement la séparation entre références courantes et archives. Le test
de la migration est donc lui-même resté attaché à l'ancien chemin.

**Qualification : famille de tests obsolètes par rapport à la migration
documentaire**, sous réserve de distinguer les assertions de contenu qui
restent éventuellement utiles. Il ne faut pas restaurer en bloc les anciens
fichiers dans `doc/` : cela annulerait la consolidation et réintroduirait
des documents historiques dans la surface de référence. La suite de l'audit
doit séparer les assertions de présence/chemin (à réaligner ou à retirer)
des assertions de contenu qui expriment encore un invariant courant.

#### Famille distincte : générations de marqueurs contradictoires dans le guide Projects

Le fichier vivant
`templates/github/projects-repository/INSTALLATION.md` contient 150 lignes
et décrit actuellement les deux installateurs, les secrets séparés, le
readiness en lecture seule et les limites de validation. Sa section
d'évolution spécialiste cite 0286-r3/r4. Elle ne contient pas les marqueurs
cumulatifs demandés par plusieurs règles récentes, notamment
`0287-r5-r1`, `0287-r5`, `0287-r5-r2-r2`, les anciens marqueurs 0284-r9
et les exemples de compatibilité associés.

Les règles en échec ne demandent donc pas seulement une phrase oubliée :
elles encodent plusieurs états successifs du guide et supposent qu'ils
coexistent tous dans le fichier d'installation courant. Le guide actuel a
été ramené à une documentation opérationnelle compacte, tandis que les
règles historiques attendent encore les marqueurs cumulés de phases de
développement.

**Qualification : conflit entre contrat de compatibilité historique et
documentation opérationnelle consolidée.** Il faut décider si certains
marqueurs sont réellement nécessaires à l'installation courante, ou s'ils
doivent rester dans les archives/rapports de phase. Ne pas réintroduire
automatiquement tous les marqueurs : plusieurs règles exigent des versions
différentes du même guide et leur présence cumulative doit être justifiée.

#### Famille distincte : contrat Copilot v2 quatre champs contre dix champs

Le test de règle
`test_copilot_first_opinion_advisory_v2_0287_r7_r2_rule.py` est fondé sur
l'ancien contrat analytique à quatre champs. Le document historique
`doc/history/architecture/COPILOT_FIRST_OPINION_ADVISORY_V2_0287_R7_R2.md`
décrit lui aussi ce schéma initial.

Le script CLI actuellement raccordé utilise cependant
`extract_first_opinion()` et exige les dix champs
`_FIRST_OPINION_RESPONSE_KEYS`, incluant représentations scientifiques,
données, analyses, visualisations, preuves et plan de rapport. Le runbook
courant `templates/github/projects-repository/COPILOT_ADVISORY_V2.md`
énumère ces dix champs.

**Qualification : règle de phase r7-r2 et document historique non migrés vers
l'extension du contrat courant.** La validation du script et le runbook
courant constituent ici les références à examiner ; ne pas réduire le schéma
à quatre champs pour satisfaire le test ancien.

#### Conséquence pour la matrice A2

1. Regrouper les échecs de chemin par opération d'archivage et vérifier chaque
   destination dans `doc/history/` avant de qualifier un fichier de perdu.
2. Marquer séparément les tests qui vérifient seulement l'ancien emplacement
   et ceux qui vérifient encore un invariant de contenu actuel.
3. Auditer les règles de marqueurs Projects et Copilot comme conflits de
   versions/contrats, et non comme simples erreurs de fichier absent.
4. Conserver les règles de sécurité et d'autorité qui restent valides, mais
   les rattacher aux documents actifs et au schéma courant.
5. Ne restaurer aucun document historique dans la surface de référence et ne
   modifier aucun test ou code avant la clôture A2 et l'acceptation du plan.

Aucun code ni test n'a été modifié. Aucun test n'a été exécuté par l'assistant ;
les observations ci-dessus proviennent du rapport fourni et de l'inspection
des fichiers de la branche.



### A2 — règles de contrat EventBus et ProjectV2 encore attachées aux anciennes formes (2026-12-07)

#### Bridge Cell Lens : abonnement global intentionnel, test encore limité à CELL_MESSAGE

Le test
`tests/rules/test_event_bus_cell_lens_live_bridge_0284_rule.py`
exige littéralement `subscribe(EventType.CELL_MESSAGE)`. Le bridge courant
`src/context/event_bus_cell_lens_live_bridge_0284.py` s'abonne avec
`self._event_bus.subscribe(None)` et se désabonne avec le même filtre global.

Ce n'est pas une omission accidentelle dans le code : le commentaire du bridge
explique qu'il observe le flux EventBus complet afin de représenter également
les événements opérationnels de dispatch, tandis que les publications
`CellState` restent identifiées séparément et ne sont pas transformées en
arêtes de transport. Le test de phase 0284 encode donc une restriction plus
étroite que l'implémentation actuelle et que le besoin d'observer les échanges
réels.

**Qualification : contrat de test historique trop restrictif**, à confronter
au contrat Cell Lens courant. Ne pas réduire l'abonnement à
`CELL_MESSAGE` sans perdre les événements opérationnels qui doivent
apparaître dans le journal de transport. La séparation entre publication de
données cellulaires et transport opérationnel doit rester explicite.

#### ProjectV2 : anciennes vues de board encore exigées par les tests

Les tests de phase 0275-r8/r9 attendent notamment une vue
`Actions serveur` et certaines formulations du README telles que
`ProjectV2 query-only → diff local`. Le modèle actuel
`templates/github/projects-repository/PROJECT_BOARD_TEMPLATE.md` décrit
les vues `Résultats`, `Recherches`, `Historique`, `Groupes` et `Tous`,
puis les vues organisées `Copilot`, `Connaissances serveur` et
`Boîtes de thèmes`. La configuration active
`projectv2_views.json` déclare en plus `Révisions spécialistes` et ne
déclare aucune vue `Actions serveur`.

La formulation query-only/diff local est toujours présente dans le modèle de
board, mais elle n'est plus reprise mot pour mot dans le README du bundle.
Le test cherche donc une ancienne formulation dans un autre document que
celui qui porte maintenant le détail.

**Qualification : plusieurs assertions sont des attentes de version
antérieure ou des contrôles de formulation/emplacement.** Le nom de vue
`Actions serveur` ne doit pas être réintroduit uniquement pour satisfaire
un test si le modèle et la configuration courants ne la déclarent plus.
Vérifier néanmoins que les invariants de lancement via Scheduler et
d'absence de mutation implicite restent testés sur les artefacts actifs.

#### Bundle README : détail de destination absent du README, présent dans le guide d'installation

Le test
`test_autodoc_projects_repository_boundary.py::test_projects_repository_bundle_remains_the_copy_source`
attend `newicody/projects` et le terme `copié` dans le README du bundle.
Le README courant identifie le répertoire comme source canonique et renvoie
vers le guide d'installation ; le nom de dépôt cible et le rôle de copie
figurent dans la table du guide `INSTALLATION.md`, pas dans le README.

**Qualification : défaut documentaire local possible, sans défaut de
frontière runtime établi.** À décider lors de la consolidation si le README
doit répéter la destination ou simplement déléguer au guide. Ne pas conclure
à une disparition de la destination : elle est documentée dans
`INSTALLATION.md`.

#### Copilot v2 : assertion textuelle plus stricte que la validation réelle

Le script courant exige exactement dix clés dans
`_FIRST_OPINION_RESPONSE_KEYS` et valide les tableaux non vides pour les
champs nécessaires. La validation parcourt plusieurs champs via une boucle
générique (`if not normalized[key]`) ; le test de règle exige la chaîne
littérale `if not normalized["success_criteria"]`.

L'échec sur cette chaîne ne démontre donc pas une absence de validation :
la garde existe sous une forme factorisée et couvre les champs de la boucle.
Le titre du test mentionne encore les « quatre champs », alors que son
assertion énumère déjà les dix champs attendus dans le script.

**Qualification : règle source-textuelle fragile et libellé de test périmé.**
Vérifier le comportement et les clés du schéma, pas une forme syntaxique
particulière de la boucle. Conserver les dix champs du contrat CLI courant.

#### Guide d'installation Projects : marqueurs de phases et sécurité à arbitrer

Les règles historiques qui relisent `INSTALLATION.md` vérifient des marqueurs
de nombreuses révisions successives (0284-r9, 0286-r3/r4, 0287-r5/r5-r1,
r5-r2-r2, r7-r6, r15, etc.). Le fichier courant est une notice opérationnelle
compacte de 150 lignes ; elle couvre les deux installateurs, les jetons,
l'absence de suppression des chemins retirés, les conflits, les secrets et
les limites de validation, mais ne conserve pas tous les marqueurs de phase.

Certaines règles vérifient aussi des exemples ou des paramètres précis
(`--delete`, chemin de preview, digest de plan, variables Copilot). Ces
éléments ne doivent pas être classés ensemble : une version historique
n'est pas nécessairement une exigence opérationnelle, tandis qu'une
protection d'installation ou une valeur par défaut peut rester importante.

**Qualification : famille mixte, non clôturée.** Il faut extraire chaque
assertion de sécurité et la comparer au workflow, aux scripts installateurs
et au runbook actif. Garder les contrôles de sécurité effectivement utilisés ;
archiver les simples marqueurs de version et les exemples retirés. Ne pas
réintroduire un paramètre tel que `AUTODOC_COPILOT_ADVISORY_ENABLED` sans
confirmer qu'il est encore lu par le workflow courant.

Aucun code ni test n'a été modifié. Aucun test n'a été exécuté par l'assistant.



### A2 — dépendance concrète du Scheduler vers KernelTelemetry (2026-12-07)

Le test AST
`tests/rules/test_code_rule_compliance.py::test_scheduler_has_no_domain_backend_imports`
échoue sur un import précis : `observability` est présent dans les racines
importées par `src/kernel/scheduler.py`.

La source confirme la cause :

- `scheduler.py` importe `KernelTelemetry` depuis
  `observability.telemetry` ;
- le constructeur choisit `KernelTelemetry()` comme implémentation par défaut
  lorsque `telemetry` n'est pas injecté ;
- `contracts.telemetry.TelemetryRecorder` définit déjà le contrat abstrait
  consommé par le Scheduler et `NullTelemetry` fournit une implémentation
  neutre ;
- `KernelTelemetry` ne se limite pas à enregistrer les compteurs : il expose
  aussi `start(event_bus)`, `stop()` et la publication périodique de son
  propre `CellState`.

**Qualification : dépendance concrète de couche confirmée**, et non échec de
documentation. Le Scheduler dépend correctement du protocole
`TelemetryRecorder` dans son annotation, mais son défaut de construction
réintroduit une dépendance vers le module observabilité et instancie un
composant concret depuis le noyau.

Cette situation doit être arbitrée avec le statut de KernelTelemetry comme
composant cellulaire à part entière. La voie de correction devra préserver
Scheduler comme autorité d'orchestration et ne pas lui confier le cycle de vie
périodique du producteur par effet de bord. Options à évaluer dans le plan,
sans décision prise pendant l'audit :

1. utiliser `NullTelemetry` comme défaut du noyau et injecter le recorder
   concret depuis la composition/runtime existant ;
2. séparer, si nécessaire, le rôle de compteur `TelemetryRecorder` du
   producteur cellulaire `KernelTelemetry`, sans créer de nouveau manager ;
3. conserver une seule instance et une seule responsabilité de publication,
   sans double collecte ni démarrage implicite.

Le point doit être rapproché de l'écart déjà relevé sur le cycle de vie de
`KernelTelemetry` et `LinuxHardwareCollector` : les tests demandent un
démarrage/arrêt par Scheduler, alors que le Scheduler actuel ne démarre pas
les producteurs périodiques. Les deux questions touchent la frontière de
composition et doivent être traitées ensemble.

Aucun code ni test n'a été modifié et aucun test n'a été exécuté par
l'assistant.



### A2 — contrats AST/source et manifestes de phases archivés (2026-12-07)

#### Contrat de couches : un échec runtime réel confirmé

Le rapport pytest identifie un seul échec dans
`tests/rules/test_code_rule_compliance.py` :
`test_scheduler_has_no_domain_backend_imports`.

Les trois autres règles de ce fichier ne figurent pas dans la liste des
échecs du rapport :

- `test_stdlib_first_no_unapproved_external_imports` ;
- `test_contract_dataclasses_are_frozen` ;
- `test_openvino_runtime_is_not_imported_before_runtime_phase`.

La cause du test en échec est établie dans le code courant :
`src/kernel/scheduler.py` importe `KernelTelemetry` depuis
`observability.telemetry`, puis l'instancie par défaut si aucun
`TelemetryRecorder` n'est injecté. Le protocole est pourtant défini dans
`contracts.telemetry`, avec `NullTelemetry` comme implémentation neutre.

**Qualification : violation confirmée de la règle de dépendance du noyau.**
Le Scheduler ne doit pas connaître l'implémentation observabilité concrète.
Ce point rejoint l'arbitrage de composition et de cycle de vie déjà ouvert
pour KernelTelemetry. Il ne faut pas traiter le test en autorisant
`observability` dans la liste noire : cela neutraliserait précisément la
frontière que la règle cherche à préserver.

#### Code rule E5 : contenu historique conservé, chemin actif supprimé

Le test
`tests/rules/test_e5_code_rule_alignment.py::test_code_rule_preserves_kernel_identity_and_adds_only_e5_addendum`
lit `doc/code-rules/code_rule.md`. Ce chemin n'existe plus sur la branche.
Le document correspondant est conservé sous
`doc/history/code-rules/code_rule.md`.

Le test est donc incapable de vérifier le contenu au chemin qu'il impose.
Le document archivé porte encore des formulations historiques selon
lesquelles EventBus est un canal d'observation seulement et que les
interactions transitent exclusivement par les événements interprétés par
Scheduler. Ces formulations ne peuvent pas être réactivées telles quelles
dans le contrat courant : la compréhension actuelle du projet fait de
l'EventBus le transport canonique des cellules/événements cellulaires.

**Qualification : test historique attaché à une règle archivée, avec
contenu lui-même à ne pas réimporter sans révision architecturale.** La
référence active doit rester cohérente avec
`doc/architecture/CELLULAR_AUTOMATON.md` et
`doc/architecture/CELLULAR_MESSAGE_TRANSPORT.md`, pas avec une copie
automatique de l'ancien document.

#### Nettoyage DOT : le manifeste de phase est archivé

Le test
`tests/rules/test_dot_code_rule_cleanup_rule.py` vérifie le manifeste
`doc/manifests/MANIFEST_PHASE7_10_CHANGED_FILES.md`. Il existe maintenant
sous `doc/history/manifests/`. Le rapport de nettoyage correspondant est
également archivé sous `doc/history/maintenance/`.

Le contenu du manifeste historique confirme que l'outil ne modifie que les
fichiers DOT et que les SVG ne sont pas touchés. Le rapport archivé indique
106 fichiers vérifiés, 9 fichiers DOT modifiés et 34 lignes retirées.
L'échec du test sur le chemin du manifeste ne remet donc pas en cause le
comportement de l'outil ; les autres assertions doivent toutefois rester
rattachées à un contrat actif si ce nettoyage reste une règle de maintenance.

**Qualification : chemin de preuve historique déplacé**, et non défaut
fonctionnel de l'outil établi.

#### Manifeste de chaque phase SourceCandidate : même migration, pas de preuve de modification Scheduler

Les tests SourceCandidate des phases 7.1, 7.4 et 7.10 lisent encore les
manifestes sous `doc/manifests/`. Les fichiers correspondants sont présents
sous `doc/history/manifests/`.

Vérification directe des manifestes archivés :

- Phase 7.1 — External Projection Contract : la section `Modified` indique
  `None` ;
- Phase 7.4 — GitHub Adapter Interface Fake-Only : la section `Modified`
  indique `None` ;
- Phase 7.10 — DOT code_rule Reference Cleanup : le manifeste indique
  l'outil et les fichiers DOT concernés.

Ainsi, les assertions `does_not_modify_scheduler` échouent d'abord parce
qu'elles tentent de lire l'ancien chemin. Elles ne prouvent pas que ces
phases ont modifié `src/kernel/scheduler.py`. Il serait incorrect de
conclure à une fuite d'autorité sur cette seule base.

Les fichiers DOT SourceCandidate (44 à 66) et E5 (66 à 74) sont également
conservés sous `doc/history/docs/architecture/{context,inference}/`,
et non sous `doc/docs/architecture/`. Les assertions de présence des
fichiers source et d'absence de SVG continuent donc à pointer vers l'ancien
arbre. La migration concerne ici les sources Graphviz elles-mêmes, pas
seulement les manifestes.

**Qualification : famille de tests de phase non migrés après déplacement
des manifestes et des graphes.** Ne pas recréer les anciens répertoires
`doc/manifests/` ou `doc/docs/` uniquement pour faire passer ces tests.
Les invariants encore utiles (aucune modification Scheduler, DOT source,
absence de SVG généré/versionné) doivent être vérifiés depuis les artefacts
actifs ou retirés s'ils ne décrivent plus une règle courante.

#### Découpage confirmé dans cette tranche

| Famille | Diagnostic |
|---|---|
| `test_code_rule_compliance` | Un échec réel : import observabilité concret dans Scheduler |
| `test_e5_code_rule_alignment` | Règle de philosophie archivée et chemin de test obsolète |
| `test_dot_code_rule_cleanup_rule` | Manifeste déplacé dans l'archive |
| SourceCandidate phases 7.x | Manifestes et graphes déplacés dans l'archive ; les échecs de chemin ne prouvent pas une modification du noyau |

Aucun code ni test n'a été modifié. Aucun test n'a été exécuté par
l'assistant ; les noms d'échecs proviennent du rapport fourni et les
qualifications des chemins proviennent de l'inspection de la branche.



### A2 — règles documentaires de composition GitHub Research Love R16 (2026-12-07)

Une nouvelle tranche des échecs de `tests/rules/` concerne les règles
R16-r45/r47, r50, r60, r61 et r63. L'inspection des règles et des chemins
du dépôt montre un motif commun : plusieurs tests lisent encore les
documents d'architecture sous `doc/architecture/`, alors que les documents
correspondants ont été déplacés sous `doc/history/architecture/`.

Chemins vérifiés :

| Famille | Chemin encore exigé par le test | Document retrouvé |
|---|---|---|
| R16-r63 — composition durable | `doc/architecture/GITHUB_RESEARCH_LOVE_DURABLE_COMPONENT_COMPOSITION_0287_R16_R63.md` | `doc/history/architecture/GITHUB_RESEARCH_LOVE_DURABLE_COMPONENT_COMPOSITION_0287_R16_R63.md` |
| R16-r60 — binding des composants externes | `doc/architecture/GITHUB_RESEARCH_LOVE_EXTERNALLY_MANAGED_COMPONENT_BINDING_0287_R16_R60.md` | `doc/history/architecture/GITHUB_RESEARCH_LOVE_EXTERNALLY_MANAGED_COMPONENT_BINDING_0287_R16_R60.md` |
| R16-r61 — fabrique des ports durables | `doc/architecture/GITHUB_RESEARCH_LOVE_EXTERNALLY_MANAGED_DURABLE_PORT_FACTORY_0287_R16_R61.md` | `doc/history/architecture/GITHUB_RESEARCH_LOVE_EXTERNALLY_MANAGED_DURABLE_PORT_FACTORY_0287_R16_R61.md` |
| R16-r50 — acceptation de bout en bout | `doc/architecture/GITHUB_RESEARCH_LOVE_END_TO_END_ACCEPTANCE_0287_R16_R50.md` | `doc/history/architecture/GITHUB_RESEARCH_LOVE_END_TO_END_ACCEPTANCE_0287_R16_R50.md` |
| R16-r45/r47 — clôture de publication groupée | `doc/architecture/GITHUB_RESEARCH_LOVE_GROUPED_PUBLICATION_CLOSURE_0287_R16_R45_R47.md` | `doc/history/architecture/GITHUB_RESEARCH_LOVE_GROUPED_PUBLICATION_CLOSURE_0287_R16_R45_R47.md` |

Les documents archivés consultés portent bien les frontières attendues :
Scheduler canonique unique, PostgreSQL comme autorité durable, Qdrant comme
projection/rappel, OpenVINO/E5, et absence de Scheduler parallèle. Pour
R16-r63, le code source confirme également la réutilisation de la fondation
PostgreSQL et du noyau d'exécution existant ; il n'ouvre pas de backend
parallèle et ne construit ni Scheduler ni Dispatcher.

**Qualification : échecs documentaires dus au déplacement vers l'archive,
pas preuve d'une régression de ces frontières dans le code.** Les tests
comportementaux/source doivent être conservés lorsqu'ils vérifient encore
une contrainte active ; les tests documentaires doivent être réorientés vers
la référence active ou explicitement maintenus comme vérifications
d'archives. Ne pas recopier automatiquement ces documents dans
`doc/architecture/` pour satisfaire leurs anciens chemins.

Cette vérification ne clôt pas toute la famille R16 : seuls les cinq
documents ci-dessus ont été contrôlés individuellement dans cette tranche.
Les autres échecs R16 du rapport restent à classifier assertion par
assertion.

Aucun code ni test n'a été modifié. Aucun test n'a été exécuté par
l'assistant ; les noms d'échecs proviennent du rapport fourni et les chemins
ont été vérifiés sur la branche distante.



### A2 — audits d'architecture historiques 0088/0099/0153/0154 et compatibilité 0282 (2026-12-07)

Cette tranche regroupe des tests de règles qui relisent des livrables de phases
anciennes après leur déplacement hors des surfaces documentaires actives.

#### 0154 — état courant et roadmap P1-P5

Le test impose encore les chemins actifs
`doc/architecture/CURRENT_ARCHITECTURE_STATE_0154.md`,
`P1_TO_P5_ROADMAP_0154.md`, `DOC_REFRESH_POLICY_0154.md`,
`doc/docs/architecture/runtime/154_*.dot` et
`doc/code-rules/0154_*.md`. Les cinq livrables correspondants consultés
existent sous `doc/history/architecture/` ou
`doc/history/code-rules/`.

**Qualification : migration documentaire confirmée.** Les tests de présence,
de marqueurs P1-P5 et de parsing DOT ne démontrent pas un défaut runtime.
Ne pas restaurer ces fichiers dans les répertoires actifs uniquement pour
satisfaire les chemins de phase.

#### 0153 — outil d'audit

Le script `tools/audit_architecture_docs_and_surfaces.py` existe toujours
dans l'arbre actif. Son en-tête le qualifie explicitement d'audit-only ;
l'implémentation inventorie des surfaces, des chemins, des chaînes attendues,
des graphes DOT et des signatures interdites. Aucun Scheduler, Dispatcher
ou orchestrateur parallèle n'est construit par cette logique consultée.

Le test échoue sur les livrables documentaires 0153 qu'il attend sous
`doc/architecture/` et `doc/code-rules/`. Les documents correspondants
ont été retrouvés sous `doc/history/architecture/` et
`doc/history/code-rules/`.

**Qualification : outil actif, preuves de phase archivées.** Ne pas supprimer
ni déplacer l'outil au seul motif que sa documentation de phase est archivée.
Les règles utiles doivent être rattachées à un contrat actif, tandis que les
tests de livrables historiques doivent viser l'archive.

#### 0099 — inventaire Graphviz / ControlProxy

Le test attend l'audit, le plan, le graphe DOT et le manifeste sous les
anciens chemins. L'audit et le plan sont présents sous
`doc/history/architecture/`, le manifeste sous
`doc/history/manifests/`. Le contenu de l'audit décrit un overlay
ControlProxy rattaché à l'ancien graphe global, et le manifeste affirme
l'absence de modification du noyau, de la queue, du Dispatcher et du contrat
de composant.

**Attention sémantique :** le texte 0099 archive encore la formulation
« EventBus facts/observation only ». Cette phrase est historique et entre en
tension avec le modèle cellulaire actuel où l'EventBus est le transport
canonique des cellules et événements cellulaires. Elle ne doit pas être
réintroduite comme règle courante, même si le reste de l'audit reste utile
pour comprendre le graphe de phase.

**Qualification : migration d'archive confirmée, avec contenu historique
partiellement obsolète.** Le graphe historique ne doit pas devenir la source
normative de la topologie actuelle.

#### 0088 — manifeste de phase ControlProxy

Le test lit `doc/manifests/MANIFEST_0088_CHANGED_FILES.md`. Le manifeste
a été retrouvé sous `doc/history/manifests/`. Il répertorie le handler
ControlProxy et ses tests, et indique que le kernel loop, la queue, le
Dispatcher et le contrat de composant n'ont pas été modifiés.

**Qualification : chemin de manifeste archivé.** Le contrôle de frontière
reste intéressant, mais il doit être vérifié contre le manifeste historique
ou remplacé par une règle active sur les dépendances actuelles. Le rapport
et l'alignement 0088 n'ont pas été retrouvés dans les chemins alternatifs
consultés ; leur statut individuel reste à vérifier.

#### 0282-r4 — ancres documentaires historiques

Les tests de compatibilité relisent encore `doc/ARCHITECTURE_LAYERS.md`,
`doc/architecture/CURRENT_ARCHITECTURE_STATE_0154.md` et le graphe
`doc/docs/architecture/runtime/174_rebuilt_runtime_global_current_state.dot`.
Le rapport de correction 0282-r4-r1 existe et précise que la correction
était documentaire, sans modification de source runtime, de Scheduler,
de schéma ni de topologie 0282.

Les deux premiers chemins imposés ne sont pas présents à leur emplacement
attendu sur la branche examinée. Le graphe 174 n'a pas été retrouvé à son
chemin attendu non plus. Le rapport confirme l'intention de compatibilité,
mais ne suffit pas à démontrer que tous les livrables de test ont été
conservés sous un autre chemin.

**Qualification : test de compatibilité dépendant d'ancres et de livrables
dont les chemins actifs ont disparu ; destination exacte de certains fichiers
non établie.** Ne pas recréer les anciens chemins sans vérifier d'abord
l'arborescence canonique voulue.

#### Synthèse de la tranche

| Famille | Diagnostic établi |
|---|---|
| 0154 | Livrables de phase déplacés vers l'archive |
| 0153 | Outil d'audit toujours actif ; documentation de phase archivée |
| 0099 | Audit/plan/manifeste archivés ; formulation EventBus historique obsolète |
| 0088 | Manifeste archivé ; rapport et alignement à localiser |
| 0282-r4 | Rapport de correction présent ; plusieurs chemins de compatibilité non résolus |

Aucun code ni test n'a été modifié. Aucun test n'a été exécuté par
l'assistant ; les échecs cités proviennent du rapport fourni et les chemins
ont été vérifiés sur la branche distante.


## 5.13 Topologie cellulaire, EventBus et contrats historiques Cell Lens

### Topologie 0225 — échecs de chemins, contrat de projection toujours pertinent

Inspection de `tests/rules/test_cellular_topology_eventbus_supervision_contract_0225_rule.py`,
du document, de la règle, du DOT, du manifeste et du rapport :

- Le test vise encore les chemins actifs `doc/architecture/`,
  `doc/code-rules/`, `doc/docs/architecture/runtime/` et
  `doc/manifests/`.
- Le document, la règle, le DOT et le manifeste sont présents sous
  `doc/history/architecture/`, `doc/history/code-rules/`,
  `doc/history/docs/architecture/runtime/` et
  `doc/history/manifests/`. Le rapport de phase reste à la racine.
- Le manifeste historique annonce un changelog sous `doc/CHANGELOG_0225…`,
  mais ce chemin et son emplacement sous `doc/history/` n'ont pas été retrouvés
  lors de cette vérification. Ce point reste à localiser ; il ne justifie pas de
  recréer le chemin actif.
- Les cinq tests de cette famille lisent d'abord le document au chemin historique
  devenu invalide. Les quatre échecs de contenu en cascade ne constituent donc
  pas quatre preuves indépendantes de violations du contrat.

Le contenu archivé 0225 garde une séparation saine : EventBus canonique en amont,
projection passive en aval, snapshots et audit facultatifs, aucune autorité
d'exécution ou de mutation pour le superviseur. Cette frontière reste compatible
avec Scheduler comme autorité unique. Aucun runtime `CellularTopology`
correspondant n'a été identifié dans les chemins source examinés ; 0225 doit être
traité comme contrat documentaire historique, pas comme preuve qu'un superviseur
topologique est actuellement implémenté.

### Sémantique actuelle de l'EventBus — correction de vocabulaire nécessaire

Les sources actives vérifiées montrent deux usages distincts sur le même bus :

- `EventBus.subscribe()/unsubscribe()` fournit des files d'observation
  (`EventType` précis ou flux complet) ;
- `subscribe_component()/unsubscribe_component()` gère les boîtes de réception
  cellulaires ; `publish()` remet les `CELL_MESSAGE` adressés ou diffusés aux
  composants abonnés ;
- `EventType.CELL_MESSAGE` est explicitement le type de communication
  cellulaire ;
- le contrat de classe décrit le bus comme « transport cellulaire local et
  surface d'observation », sans lui attribuer admission ni exécution.

Le pont Cell Lens actif s'abonne à `subscribe(None)` pour observer le flux
opérationnel complet. Il distingue les publications CellState des autres
événements et écrit les journaux d'observation/transport. Il ne commande pas le
système.

Conséquence : la règle historique « EventBus is not a command channel » reste
valide si elle signifie qu'une action opérateur ou une commande d'exécution ne
doit pas être envoyée par le chemin d'observation. En revanche, qualifier
globalement EventBus d'« observation-only » est faux et doit être écarté :
l'EventBus est aussi le transport canonique des messages cellulaires. Il faut
préserver cette distinction sans créer un second bus.

### Cell Lens historique — règles de séparation à conserver, roadmap à ne pas
prendre pour l'architecture actuelle

Les échecs de `test_cell_lens_architecture_rule.py` proviennent des chemins
`doc/maintenance/`, `doc/docs/architecture/`, `doc/code-rules/` et
`doc/manifests/` qui ont été déplacés sous `doc/history/`. Les documents
retrouvés définissent toujours des invariants utiles : le visualiseur ne commande
pas le système, le rendu reste hors du noyau, la santé ne se réduit pas à la
vitesse brute et les snapshots sont des contrats de données immuables.

En revanche, la roadmap historique en phases 8/9/10, le journal JSONL comme
unique pont stable, et le découpage générique « observation / commande » ne
décrivent pas à eux seuls l'architecture Cell Lens actuelle. Ils ne doivent pas
imposer un retour à un visualiseur passif déconnecté du graphe cellulaire réel,
ni empêcher l'affichage des communications cellulaires canoniques. Les groupes
d'affichage actuels (processus/apps, composants Scheduler, ressources
matérielles) restent des vues extraites d'un graphe unifié, pas des domaines
d'autorité séparés.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Règles topologie 0225 | Chemins déplacés ; contenu d'autorité aval encore compatible ; changelog non localisé | Dérive documentaire, avec un point de localisation ouvert |
| Règles Cell Lens architecture | Références de chemins historiques ; invariants « lens, not lever » encore utiles ; roadmap ancienne non normative pour le runtime actuel | Dérive documentaire et obsolescence partielle du modèle |
| Sémantique EventBus | Le code expose transport cellulaire et observation ; formulations « observation-only » trop larges | Contrat documentaire à réconcilier, pas défaut du bus établi |

Aucune modification de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.14 Contrats de snapshots, journal et raccords de supervision 0220–0221

### Documentation de snapshots — chemins archivés

Les tests de règles des phases 8.3, 8.4, 8.5 et 9.3 lisent les contrats sous
`doc/contracts/` et les manifests sous `doc/manifests/`. Les documents et
manifests correspondants ont été retrouvés sous `doc/history/contracts/` et
`doc/history/manifests/`. Les échecs de lecture sont donc une dérive de chemins,
pas la preuve que les modules source ou leurs schémas versionnés ont disparu.

Les sources actives existent :
- `src/context/cell_snapshot.py` : `missipy.cell.v1` ;
- `src/context/cell_snapshot_journal.py` :
  `missipy.cell_snapshot_journal.v1` ;
- `src/context/cell_snapshot_journal_reader.py` ;
- `src/context/cell_recorder_handoff.py` :
  `missipy.cell_recorder_handoff_dry_run.v1`.

Les contrats historiques restent utiles pour décrire les frontières de
sérialisation, replay et dry-run. Ils ne rendent pas le journal obligatoire au
runtime et ne doivent pas faire du fichier JSONL l'autorité des décisions.

### Défaut statique confirmé — immutabilité superficielle de CellSnapshot

`CellSnapshot` est une dataclass `frozen=True, slots=True`, mais ses champs
`activity`, `load`, `freshness`, `provenance` et les mappings contenus dans
`interactions` acceptent des objets mutables. `__post_init__` vérifie seulement
qu'il s'agit de mappings et ne les copie ni ne les fige ; les tuples d'interactions
ne sont pas non plus normalisés en profondeur. Une référence conservée par
l'appelant peut donc modifier le contenu d'un snapshot après sa construction,
malgré le contrat annoncé comme immuable.

C'est une incohérence réelle entre l'invariant de valeur immuable et
l'implémentation, distincte des échecs de chemins documentaires. Elle devra être
traitée dans le plan de correction, avec un test de mutation via la référence
d'entrée et un test sur les mappings imbriqués. Aucun choix d'implémentation
(profondeur de gel, copie canonique ou réduction des champs) n'est appliqué
pendant l'audit.

### Journal et handoff — limites vérifiées

Le writer JSONL est une utilité de frontière : append-only, best-effort par
défaut, sans import de Scheduler, EventBus, réseau ou renderer. Le reader opère
sur fichiers et fournit replay/tail bornés. Le handoff 9.3 lit des observations
enregistrées, dérive des snapshots, écrit puis relit le journal ; il n'a pas
d'abonnement live et n'est pas une commande.

Ces limites sont cohérentes avec un chemin d'observation non bloquant. Elles ne
signifient pas que le runtime doit dépendre du journal pour publier ses cellules :
le pont EventBus actif et les publications CellState constituent le raccord
live actuel.

### Contrat 0221 — réutilisation de l'EventBus, pas de bus parallèle

Le module `src/context/passive_bus_supervisor_cellular_snapshot.py` et l'outil
`tools/run_passive_bus_supervisor_cellular_snapshot_0220.py` existent. Le code
décrit un sink de projection en aval ; le chemin JSON/JSONL de l'outil est
explicitement replay/test, pas le hot path runtime. Le contrat 0221 archivé
confirme l'intention EventBus → sink → état cellulaire en mémoire → snapshot
facultatif, sans nouvelle implémentation EventBus ni autorité Scheduler parallèle.

Le test de règle 0221 échoue parce qu'il attend la règle, le changelog,
l'architecture et le DOT sous leurs anciens chemins actifs. La règle a été
retrouvée sous `doc/history/code-rules/`. Les sources runtime n'ont pas été
modifiées par cette inspection ; les documents de phase restent historiques.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Snapshot v1 / journal / reader / handoff | Sources présentes ; contrats et manifests déplacés sous `doc/history/` | Dérive documentaire |
| `CellSnapshot` | Conteneurs mutables exposés par un objet déclaré immuable | Défaut de contrat objet confirmé |
| Sink passif 0220–0221 | Implémentation de projection existante ; règles/documents historiques déplacés | Dérive documentaire ; frontière aval toujours pertinente |
| Journal JSONL | Outil de matérialisation/replay facultatif, pas autorité runtime | Invariant à préserver |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.15 Échecs d'intégration Cell Lens / publications cellulaires — composition et transport

### Composition installée : deux observateurs distincts, test de cardinalité obsolète

Le rapport complet montre que
`test_composition_builds_one_service_with_ten_handlers` et
`test_composition_bridge_observes_cellular_messages_on_the_scheduler_bus`
attendent exactement un élément dans `runtime.passive_observers`. La composition
actuelle en expose deux : `EventBusCellLensLiveBridge` et
`CellLensLinuxRuntimeObserver`. Ce sont deux rôles différents : le premier
projette le flux EventBus et son transport ; le second observe les ressources
Linux/processus et publie des CellState.

La cardinalité attendue par le test ne suffit donc pas à établir un défaut
d'architecture. Il faut vérifier que les deux observateurs ont des responsabilités
distinctes, un cycle de vie coordonné et qu'ils ne dupliquent pas la même collecte
hôte. La composition doit rester sous l'autorité du Scheduler/runtime existant ;
aucun superviseur ou manager supplémentaire n'est justifié.

### CellTransportJournal : désaccord entre test et filtre du pont

Le test 0289 publie un `CELL_MESSAGE` dont le payload est un `CellState`, puis
attend la création de `transport.jsonl`. Le test de composition R16-r58 fait de
même avec un mapping `missipy.cell_state.v1`, puis lit
`cell-transport.jsonl`.

Le pont actif reconnaît explicitement ces publications comme des données d'état
cellulaire et les exclut de `CellTransportJournalWriter` :
`is_cell_state_publication` vaut vrai et le bloc d'écriture transport est sauté.
Le même pont écrit néanmoins le CellState dans le journal de cellules. Si aucun
autre événement opérationnel n'a été émis, le journal de transport n'est donc
jamais créé, ce qui explique les `FileNotFoundError` du rapport.

Il s'agit d'un désaccord réel entre l'attente de tests et la politique de
projection du pont, pas d'un problème de chemin documentaire. L'arbitrage doit
respecter la distinction demandée par le mainteneur : les publications d'état
sont des cellules ; les communications/tunnels sont des relations de transport
EventBus. Il reste à décider si un même `CELL_MESSAGE` porteur de CellState
doit produire à la fois une cellule d'état et un enregistrement de transport,
ou si seuls les messages de commande/données non-CellState alimentent le tunnel.
Aucune des deux politiques ne doit être introduite implicitement pendant l'audit.

### Métadonnées `zone_id` : attentes héritées des anciennes zones

Trois tests exigent des identifiants fixes :
`scheduler-handlers`, `inference` et `vector-projection`, dans
`activity["cell_lens"]["zone_id"]`. Le rapport montre des `KeyError` sur ce
champ. Ces attentes reprennent un modèle de zones sémantiques statiques. Elles
ne correspondent pas automatiquement au graphe unifié actuel ni aux trois
groupes d'affichage extraits (processus/apps, composants Scheduler, ressources
matérielles). Le classement visuel doit être dérivé des identités et types de
cellules réels, pas réintroduire des zones d'autorité d'architecture.

Ce point est à traiter comme contrat de présentation à réconcilier : vérifier
quels attributs d'identité/groupe sont désormais canoniques, puis remplacer les
assertions `zone_id` seulement si elles ne représentent plus le modèle accepté.
Ne pas ajouter les trois anciennes zones pour faire passer les tests.

### Cell Lens 0289 et service R16-r58 — état de l'audit

| Échec | Cause constatée | Classement |
|---|---|---|
| 0289, transport journal absent | CellState publié comme `CELL_MESSAGE` est volontairement filtré du journal de transport ; aucun autre événement transport n'a créé le fichier dans le scénario | Désaccord contrat/test ↔ implémentation, arbitrage requis |
| R16-r58, observateurs attendus = 1, réels = 2 | Bridge EventBus + observateur Linux/processus présents dans la composition | Test de cardinalité probablement périmé ; vérifier non-duplication et cycle de vie |
| R16-r58, transport journal absent | Même filtre explicite du pont sur les publications CellState | Même arbitrage transport |
| Runtime handler lifecycle, OpenVINO et Qdrant, `zone_id` absent | Assertions sur des identifiants de zones fixes absents des CellState publiés | Contrat de présentation historique à réconcilier avec le graphe unifié |

Aucune correction n'a été appliquée. Les décisions sur la représentation du
transport CellState et les attributs de groupement restent ouvertes.


## 5.16 Producteurs matériels et télémétrie — échecs d'observabilité

### Identité du collecteur matériel — désaccord de contrat

Le test `test_linux_hardware_collector_exposes_cpu_and_memory_cell_states`
attend `state.component_id == LinuxHardwareCollector.COMPONENT_ID`. Le code
construit actuellement l'identité publiée comme
`component:linux-hardware-collector:<host>`, tandis que
`COMPONENT_ID` représente le préfixe commun
`component:linux-hardware-collector`. Le suffixe hôte rend l'identité
multi-hôte/non ambiguë, mais contredit l'assertion exacte du test.

Le choix entre identifiant de classe stable et identité d'instance qualifiée par
hôte doit être explicite. Pour le graphe unifié, l'identité d'instance qualifiée
peut être utile, mais elle doit être distinguée du type/composant déclaré. Aucun
changement n'est décidé.

### Démarrage des producteurs — test incompatible avec le contrat Scheduler actuel

Les deux tests qui construisent `Scheduler(..., operational_interval=...)`
échouent immédiatement : ce paramètre n'existe pas dans le constructeur actuel.
Le Scheduler ne démarre pas automatiquement `KernelTelemetry` ou
`LinuxHardwareCollector`, conformément à son contrat actuel qui indique que
les producteurs cellulaires périodiques ne démarrent pas au bootstrap.

Ces échecs ne prouvent donc pas que le Scheduler oublie un paramètre accidentel :
ils expriment une attente d'ownership différente. L'arbitrage déjà ouvert reste
nécessaire : producteurs périodiques sous propriété Scheduler, publication
déclenchée par le runtime observer, ou séparation entre télémétrie du noyau et
collecte hôte. Il faut éviter toute double collecte CPU/mémoire et ne pas
introduire un gestionnaire permanent de composants.

### Raccord observé au runtime

`CellLensLinuxRuntimeObserver` est un observateur de runtime applicatif :
il collecte processus et matériel au démarrage puis après certaines publications
CellState de composants ; il ne possède pas de timer, ignore ses propres
publications processus/matériel et ne déduit pas la capacité du Scheduler à
partir de l'utilisation physique. Ce rôle est distinct du producteur
`KernelTelemetry`, qui expose les compteurs queue/dispatch du Scheduler.

Le test de journal attend trois cellules (KernelTelemetry, CPU, mémoire) via
le bridge EventBus. Cette attente est compatible avec le modèle où les
publications sont des CellState sur le bus canonique ; elle ne tranche pas qui
doit démarrer des producteurs périodiques en production.

### Classement A2

| Échec | Diagnostic | Nature |
|---|---|---|
| Identité hardware `component_id` | Le code ajoute le host à l'identifiant de base ; le test attend le préfixe seul | Contrat d'identité à arbitrer |
| `operational_interval` absent | Le test attend une propriété et une ownership Scheduler non présentes dans le contrat courant | Attente de cycle de vie incompatible ; décision d'architecture ouverte |
| Journal de cellules | Le bridge et les producteurs partagent bien le même EventBus dans le scénario de test ; l'ownership du démarrage reste distincte | À conserver, sous réserve de la décision de cycle de vie |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.17 Visualiseur VisPy, géométrie et familles d'architecture vectorielle

### Défauts de géométrie confirmés

L'inspection croisée de `tools/visualize_cell_population_vispy.py`,
`src/visualization/cell_lens_layout.py` et des tests confirme :

1. `_process_satellite_geometry()` appelle `_unit_hash()`, mais ce nom n'est
   ni défini ni importé dans le module VisPy. Un chemin de placement de satellites
   processus déclenche donc un `NameError`.
2. `_transport_component_positions()` fabrique des ancres pour chaque
   participant de transport absent des points observés. `_transport_geometry()`
   trouve ensuite une position synthétique pour la destination et peut tracer un
   segment vers un composant qui n'a jamais été observé. Cela contredit le
   commentaire local et le contrat attendu : destination inconnue = impulsion à
   l'origine, sans nœud ni tunnel inventé.
3. `_identity()` transforme `host:bareaux` en slug `host-bareaux`, puis
   construit `component:linux-process-collector:host-bareaux`. Le test attend
   `component:linux-process-collector:bareaux`. La conservation du préfixe
   `host:` est une erreur de normalisation d'identité confirmée.
4. `_architecture_relationship_geometry()` retourne volontairement trois
   listes vides : une dépendance déclarée n'est pas un échange observé. C'est
   conforme à la séparation des tunnels actifs et des dépendances statiques.
5. `_relationship_geometry()` ne rend rien par défaut et n'affiche que les
   liens virtuels explicites lorsque `virtual_only=True`. Un ancien test attend
   des relations host-resource et explicit-component-process-binding avec le
   mode par défaut ; il est en conflit avec le contrat plus récent qui limite les
   relations aux références explicites et distingue les liens virtuels. Ne pas
   réactiver ces relations historiques sans décision.

### Contradictions internes des tests de géométrie

Un ancien test `test_kernel_node_is_connected_to_its_real_scheduler_components`
attend des segments d'architecture entre Scheduler et ses composants déclarés.
Le code actuel retourne intentionnellement aucune arête pour cette géométrie ;
un test plus récent `test_declared_architecture_dependencies_do_not_become_active_tunnels`
attend précisément cette absence. Le second exprime le contrat retenu : une
déclaration de composition ne crée pas un tunnel actif. L'ancien test doit être
reclassé comme obsolète, et non utilisé pour réintroduire des faux flux.

Le test de transport des destinations inconnues, en revanche, est cohérent avec
le contrat retenu et révèle le défaut d'ancres synthétiques décrit plus haut.
Le test de satellites expose le nom de fonction manquant. Ces deux cas sont des
défauts de code, non de simples attentes historiques.

### Groupement des trois familles visuelles

`_semantic_group()` définit les trois groupes attendus : Scheduler,
applications/processus et matériel. Les échecs de groupement observés dans le
rapport proviennent de l'identité hôte erronée qui change la clé du collecteur
processus ; ils ne démontrent pas à eux seuls une erreur de la classification
des trois familles.

La règle de présentation reste un graphe unique. Les trois groupes sont des
regroupements de rendu, pas des zones d'autorité ni des sous-systèmes isolés.
Les liens processus/composant explicites restent des relations, pas un transfert
de propriété du processus au composant.

### Import du module Scheduler depuis le visualiseur — non résolu

Le rapport contient un échec d'import de
`SCHEDULER_RUNTIME_COMPONENT_SPECS` depuis `kernel.scheduler`. Le symbole est
bien défini au niveau module dans `src/kernel/scheduler.py`, et
`src/kernel/__init__.py` existe (vide). L'échec rapporté
(`kernel.scheduler`, emplacement inconnu) ne prouve donc pas une absence du
symbole. La résolution du module, l'ordre de `sys.path` ou un module préchargé
doivent encore être examinés dans l'environnement réel. Ce point reste non
classé ; aucune modification d'import n'est proposée sur la seule base du
message d'erreur.

### Règle VisPy et règle vectorielle 0136

- `test_vispy_cell_lens_viewer_rule.py` vise un guide et un manifeste sous
  `doc/visualization/` et `doc/manifests/`. Le guide et le manifeste ont été
  retrouvés sous `doc/history/visualization/` et
  `doc/history/manifests/`. Les frontières de dépendance restent valides :
  VisPy est importé dans le tool, pas dans les contrats/projections/health core.
- Les tests de règle 0136 visent les chemins actifs `doc/architecture/`,
  `doc/code-rules/` et `doc/manifests/`. Le document, la règle et le
  manifeste ont été retrouvés sous `doc/history/architecture/`,
  `doc/history/code-rules/` et `doc/history/manifests/`. Le contenu confirme
  la réutilisation de la membrane Qdrant existante, de
  `VectorCollectionRegistry` et de `VectorProjectionJob`, sans adapter
  parallèle ; Scheduler n'importe pas Qdrant et SQL reste l'autorité durable.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Satellites processus | `_unit_hash` non défini dans le module VisPy | Défaut de code confirmé |
| Tunnel vers destination inconnue | Ancres synthétiques créées pour des endpoints non observés | Défaut de code confirmé |
| Identité du collecteur processus | Préfixe `host:` conservé dans le slug | Défaut de normalisation confirmé |
| Liens d'architecture | Ancien test exige des arêtes contredites par un test plus récent | Test historique incompatible |
| Relations processus/ressources | Ancien test attend des relations plus larges que le contrat explicite/virtuel actuel | Test historique à réconcilier |
| Import `kernel.scheduler` | Symbole présent ; cause de résolution inconnue | Non résolu |
| Règles VisPy et 0136 | Guides/manifests déplacés sous `doc/history/` | Dérive documentaire |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.18 Context Bus 0178, Context Recall 0213–0214 et export de graphe 0122

### Context Bus 0178 — lecteur de faits existant, pas de bus parallèle

Le module actif `src/context/github_artifact_context_bus_scheduler_intake.py`
et son outil existent. Le lecteur valide les messages via
`runtime.shm_runtime_schema.ContextBusMessage.from_mapping`, filtre le topic
`github.artifact_dataset.context` et le schéma
`missipy.github_artifact.dataset_context.v1`, puis réutilise le builder
d'intake 0177. Il ne construit pas d'EventBus, ne modifie pas
`Scheduler.run()`, ne déclenche pas le handler de route et ne contacte pas
GitHub.

Les trois échecs de règle 0178 concernent uniquement les chemins du document,
de la règle et du manifeste, retrouvés sous `doc/history/`. Le contrat
d'intake reste cohérent avec l'autorité Scheduler/policy : le fait contextuel
est une entrée contrôlée, pas une permission implicite. La mention historique
« Scheduler/policy/zone » doit être relue avec le vocabulaire d'autorité actuel,
sans déplacer la décision hors du Scheduler.

### Context Recall 0213–0214 — audit et plan, pas exécution

Les outils actifs `tools/audit_context_recall_integration.py` et
`tools/plan_context_recall_integration.py` sont des outils de lecture/planification.
Le premier lit une acceptation SQL/Qdrant et inventorie les surfaces existantes ;
le second lit cet audit et sélectionne les surfaces context/query, recall/Qdrant,
`sql_ref`/rehydratation et réponse. Leurs contrats interdisent explicitement
l'exécution de recall, les requêtes Qdrant, les lectures/écritures SQL, les
écritures Qdrant, les nouveaux backends, le nouveau chemin d'inférence et les
mutations de Scheduler/ControlProxy/RouteProxy.

Les tests de règle 0213 et 0214 échouent sur les chemins des documents, règles
et manifests, tous retrouvés sous `doc/history/`. Les outils restent présents.
Leurs docstrings mentionnent encore `doc/code-rules/code_rule.md` comme règle
principale ; le document normatif est désormais sous
`doc/history/code-rules/code_rule.md`. C'est une référence textuelle historique
à actualiser dans une future correction documentaire, pas une exécution
inappropriée.

Le flux cible documenté reste conforme aux frontières du projet :
`context/query -> Qdrant recall -> sql_ref -> SQL rehydrate -> response artifact`.
PostgreSQL/SQL conserve l'autorité durable ; Qdrant fournit la projection et le
rappel. Aucun nouveau chemin d'exécution n'est justifié par ces tests.

### Export de graphe 0122 — export contractuel passif

`src/context/context_graph_export.py` est toujours présent. Il transforme un
`GitHubProjectScenarioPacket` en snapshot et DOT déterministes, à partir de
contrats/références. Il n'observe pas le flux live, ne s'abonne pas à EventBus,
ne construit pas Scheduler/Dispatcher/PolicyEngine et n'importe ni renderer ni
backend. La séparation entre export documentaire et runtime est donc réelle.

Les trois tests de règle 0122 qui échouent lisent document, manifeste et DOT à
leurs anciens chemins ; les trois artefacts ont été retrouvés sous
`doc/history/architecture/`, `doc/history/manifests/` et
`doc/history/docs/architecture/runtime/`. L'export reste une surface
documentaire, pas une alternative à Cell Lens live.

### ResultFrame 0265 — événements factuels sur EventBus existant

Le module `src/context/closed_result_frame_eventbus_observation_0265.py`
construit des faits immuables depuis un ResultFrame fermé et fournit
`publish_closed_result_frame_observation_facts(event_bus, facts)`, qui reçoit
un EventBus existant. Son helper de démonstration crée explicitement un bus
local en mémoire pour un smoke isolé ; ce helper ne constitue pas un bus runtime
parallèle. Les événements sont sans Request ni réponse et ne sont pas des
commandes. Le module n'exécute ni SQL, ni OpenVINO, ni Qdrant, ni Scheduler.

La formulation locale « EventBus observation only » décrit ce producteur de
faits 0265 ; elle ne doit pas être généralisée à la sémantique du bus MissiPy,
qui transporte également les messages cellulaires canoniques. Le test de règle
0265 qui échoue attend uniquement son document d'architecture à l'ancien chemin,
retrouvé sous `doc/history/architecture/`.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Context Bus 0178 | Lecteur strict de `context.bus.jsonl` présent ; docs/règle/manifest archivés | Dérive documentaire |
| Context Recall 0213–0214 | Outils d'audit et de plan présents ; aucune exécution recall/SQL/Qdrant ; références normatives textuelles anciennes | Dérive documentaire, références à actualiser |
| Export graphe 0122 | Export DOT passif actif, sans EventBus ni autorité runtime | Chemins documentaires historiques |
| ResultFrame 0265 | Publication de faits sans Request sur EventBus injecté ; bus local uniquement dans le helper de démonstration | Frontière locale valide ; vocabulaire global « observation-only » obsolète |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.19 Context revision 0287-r7-r8-r2 / r8-r6 — autorité SQL et exécution Scheduler

### r8-r2 — autorité SQL de révisions

`src/context/context_revision_sql_authority_0287.py` est actif. Il ajoute un
contrat versionné distinct du store historique `SqlContextRecord`, avec objets
d'autorité, descripteurs d'artefacts, révisions, parents multiples,
appartenances, relations et métadonnées de projection. Le module réutilise
`SqlContextStorePolicy` et le pont depuis `SqlContextRecord`, n'importe pas
Qdrant/OpenVINO et ne modifie pas Scheduler/ControlProxy. Le rapport de phase
confirme que les écritures SQL locales DB-API sont implémentées, mais que les
writes Qdrant et les appels OpenVINO ne sont pas exécutés par cette phase.

Les échecs de règle r8-r2 ne démontrent pas un défaut de cette source. Le rapport
est à la racine ; architecture et manifeste ont été retrouvés sous
`doc/history/`. Le chemin `doc/README_CURRENT.md` attendu par le test n'existe
pas à l'emplacement actif ni sous `doc/history/` lors de la vérification.
Le DOT et le changelog attendus n'ont pas encore été localisés à leur nouvel
emplacement. Les points manquants restent à rechercher ; ne pas recréer
`README_CURRENT.md` ni un changelog/diagramme sans établir leur rôle actuel.

### r8-r6 — exécution autorisée d'un plan d'impact contextuel

La source `src/context/context_revision_scheduler_execution_0287.py` est
présente et le rapport de phase décrit une exécution réelle bornée : plan
d'impact sans effet, autorisation Scheduler liée au digest SHA-256 exact,
versions d'état des tâches, handler existant, mutation de tâches possédée par
Scheduler, résultat EventBus, notification laboratoire et adaptateur de route
uniquement si une transition de transport est explicitement demandée.

La séparation est cohérente avec l'architecture retenue :
- une révision sémantique SQL ne provoque pas automatiquement une transition
  de route ;
- ControlProxy reste transport-only ;
- EventBus transporte/observe les résultats sans devenir l'autorité de mutation ;
- aucun Scheduler, EventBus, ControlProxy ou LaboratoryManager parallèle n'est
  ajouté.

Les tests source et types d'événements couvrent les réutilisations ; les échecs
documentaires viennent de `doc/README_CURRENT.md` absent et des documents/
manifests attendus sous leurs anciens chemins. L'architecture et le manifeste
r8-r6 ont été retrouvés sous `doc/history/`, le rapport reste à la racine ;
le changelog n'a pas encore été localisé.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| 0287 r8-r2 | Source SQL authority présente et séparée des backends ; architecture/manifeste archivés ; README_CURRENT, DOT et changelog non localisés | Dérive documentaire partiellement non résolue |
| 0287 r8-r6 | Handler d'exécution bornée réutilise Scheduler/EventBus/route adapter ; docs/manifeste archivés ; README_CURRENT et changelog non localisés | Dérive documentaire partiellement non résolue |
| Autorité des révisions | SQL porte les identités/révisions/provenance ; Qdrant reste projection/rappel ; ControlProxy ne porte que le transport | Invariant architectural cohérent |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.20 Baby Fork / ControlFS / SHM — périmètre des phases 0071–0079 et 12.1

### Les sources sont des outils de projection et de test, pas un runtime parallèle

Les modules actifs examinés confirment les limites annoncées :

- `baby_fork_controlfs.py` écrit des manifestes ControlFS désirés et produit un
  plan RouteProxy dry-run ; il ne crée ni SHM, ni sémaphores, ni routes actives,
  ne démarre pas RouteProxy ou Scheduler et ne décide pas de la sécurité.
- `baby_fork_runtime_projection.py` convertit un rapport existant vers les
  schémas `DataHandle`, `EventBusMessage`, `ContextBusMessage` et
  `RouteMessage`. Il ne crée pas de SHM, ne démarre pas RouteProxy, n'appelle
  pas Scheduler et ne modifie pas ControlFS.
- `baby_fork_runtime_flow.py` orchestre uniquement un flux local de validation :
  rapport → projection → fake runtime → journal recorder, avec manifestes
  désirés et plan dry-run optionnels. Il ne lance pas le Scheduler réel, ne
  démarre pas RouteProxy et ne matérialise pas de transport réel. Le terme
  « orchestrator » dans cette phase désigne donc un helper de workflow local,
  pas une autorité d'orchestration du runtime MissiPy.
- `baby_fork_smoke_project.py` implémente le smoke project à domaine unique :
  retrieval stdlib de démonstration, deux variantes stub, ContextGate et journal
  Cell Lens. Le manifeste 12.1 confirme qu'aucune dépendance Qdrant n'est ajoutée.

Les documents de ces phases ont été retrouvés sous
`doc/history/architecture/`, `doc/history/smoke/` et
`doc/history/manifests/`. Les tests continuent de viser les chemins actifs
`doc/architecture/`, `doc/smoke/` et `doc/manifests/`. Les échecs de ces
familles sont donc principalement des dérives de chemins, pas des preuves que
les outils ou contrats ont disparu.

### SHM — document de conception, pas implémentation active

Le document 0073 archivé décrit un futur ring buffer local, les schémas logiques
déjà définis et la séparation notification/payload. Il dit explicitement que
l'implémentation réelle mmap, eventfd/futex/sémaphore, le daemon RouteProxy et le
raccord Scheduler ne sont pas réalisés dans cette phase. Cela reste une
conception historique, pas une autorisation de développer maintenant une
deuxième voie de transport.

Cette limite rejoint la décision actuelle : memfd sert les gros blocs de
données aux frontières prévues ; les messages cellulaires ordinaires restent
sur le transport EventBus canonique. Les anciens noms de routes/SHM ne doivent
pas créer une architecture parallèle sans décision du mainteneur.

### Projection de variantes — compatibilité réelle présente

Le module de projection contient les mécanismes attendus par les tests :
`hashlib`, digest SHA-256 déterministe, recherche de variantes dans plusieurs
emplacements de rapport et extraction des `variant_ids`. Le défaut historique
`variant_count = 0` malgré un variant sélectionné est précisément la raison
de l'adaptateur de compatibilité. Les tests de source n'indiquent pas un défaut
actuel sur ce point ; leurs échecs de règle viennent du guide archivé.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| ControlFS desired manifests / RouteProxy dry-run | Outils limités aux états désirés et plans, sans matérialisation | Dérive documentaire |
| SHM ring buffer 0073 | Conception seulement ; aucune implémentation réelle dans cette phase | Historique, non applicable comme runtime actuel |
| Runtime flow CLI 0074 | Workflow de test local sur fake runtime, pas un second Scheduler | Dérive documentaire ; terme « orchestrator » à lire dans son périmètre |
| Projection runtime 0066/compat | Adaptateur de schémas et fallback de variantes présent ; hash déterministe | Dérive documentaire, défaut historique déjà adressé |
| Smoke project 12.1 | Retrieval stdlib + variantes stub ; pas de Qdrant | Dérive documentaire ; périmètre volontairement limité |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.21 Files de remise de commandes autorisées 0179 / 0287 r16-r24

### 0179 — frontière de remise correcte, mais écrivain historique encore permissif

Le module commun `src/context/authorized_route_request_queue.py` possède deux
chemins distincts.

Le chemin 0179 lit `context.bus.jsonl`, exige `policy_decision_id`, valide
chaque mapping avec `SchedulerRouteRequest.from_mapping` et écrit
`scheduler.route_requests.jsonl`. Il ne démarre pas Scheduler, n'appelle pas
le handler, n'instancie pas EventBus et n'écrit pas de frame ControlProxy/
RouteProxy. Le test de règle 0179 échoue sur les seuls chemins documentaires
(document, règle, manifeste retrouvés sous `doc/history/`).

Cependant, cet écrivain historique :
- ouvre la file en append sans détecter les doublons de `request_id` ;
- n'effectue pas `fsync` ;
- peut donc ajouter plusieurs fois une même requête autorisée lors d'un rejeu ;
- reste appelable par son outil sans option explicite de compatibilité historique.

C'est un défaut de robustesse/idempotence du chemin historique et un risque de
coexistence avec la voie canonique plus récente. Il ne faut pas l'améliorer en
créant une deuxième file : il faut décider si le chemin 0179 est retiré,
désactivé ou conservé strictement comme compatibilité, avec garde explicite.

### 0287 r16-r24 — file JSONL marquée non canonique

La même source expose un chemin plus strict
`append_authorized_github_research_scheduler_intake` : il exige exactement
un résultat autorisé, revérifie repository/run_id/policy_decision_id,
valide `SchedulerRouteRequest`, rejoue de manière idempotente le même
`request_id`, refuse les collisions de contenu et synchronise l'écriture
(`fsync`). Le CLI correspondant exige
`--allow-legacy-filesystem-handoff` ; sans cette option, il refuse le chemin
historique et indique que le chemin canonique est une commande typée persistée
via PostgreSQL.

Le document r16-r24 archivé est explicite : la file JSONL est une compatibilité
historique non canonique ; le Scheduler local unique appartient au processus
serveur. Le Dispatcher reste un détail mécanique de `Scheduler.run()`, pas
une autorité applicative. Le document historique dit aussi que EventBus ne
transporte pas cette commande de remise — ce qui reste compatible avec le rôle
de transport cellulaire du bus, puisque cette commande de processus est remise
par la frontière de persistance et non par un événement cellulaire.

Le test r16-r24 est devenu obsolète sur deux points :
- il lit l'architecture et la règle dans les anciens chemins `doc/` actifs,
  alors qu'ils sont sous `doc/history/` ;
- il attend dans `templates/github/projects-repository/README_INSTALLATION.md`
  des marqueurs de remise locale. Ce fichier est désormais explicitement un
  ancien guide qui redirige vers `INSTALLATION.md`. Il ne doit pas être
  restauré comme procédure actuelle.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| 0179 reader/writer | Handoff autorisé sans exécution ; documentation archivée | Dérive documentaire |
| 0179 append | Pas d'idempotence de request_id, pas de fsync, pas de garde legacy explicite | Défaut de robustesse du chemin historique confirmé |
| 0287 r16-r24 | Rejeu idempotent, collision refusée, fsync, opt-in legacy ; docs marquées non canoniques | Implémentation de compatibilité cohérente |
| README r16-r24 | Test lit l'ancien README d'installation qui redirige désormais vers INSTALLATION.md | Test/document de phase obsolète |
| Autorité de consommation | La remise ne démarre aucun Scheduler ; la consommation relève du Scheduler canonique serveur | Invariant à préserver |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.22 Immutabilité des événements — écart de contrat confirmé

`contracts.event.Event` est une dataclass `frozen=True, slots=True` et sa
docstring le décrit comme un message immuable. Cependant, son champ `payload`
est de type `Any` et n'est ni copié ni figé dans `__post_init__`. Le champ
`metadata` accepte n'importe quel `Mapping` sans copie défensive ; les appels
`EventBus.request()` lui transmettent notamment un dictionnaire ordinaire via
`metadata or {}`.

`EventBus.publish()` place ensuite exactement la même instance `Event` dans
les queues d'observation et les inbox cellulaires. Le commentaire de classe
indique que les observateurs reçoivent une copie, mais le code ne clone pas
l'événement. Un consommateur qui reçoit un payload dict/list ou un metadata
mutable peut donc modifier les données vues par les autres consommateurs, et
l'appelant peut modifier le payload après publication.

À comparer avec `contracts.cell.CellState`, qui sérialise/copie puis fige
récursivement ses mappings/listes en `MappingProxyType`/tuples. Le contrat
CellState protège donc ses données, mais le contrat générique Event ne garantit
pas la même propriété.

Il s'agit d'un écart d'immutabilité confirmé au niveau du contrat objet et du
transport partagé. La correction devra choisir explicitement une stratégie
compatible avec les payloads autorisés : payloads typés profondément immuables,
normalisation JSON défensive lorsque c'est le contrat, ou copie isolée par
destinataire. Il ne faut pas simplement ajouter `MappingProxyType` en surface
si des payloads typés ou objets de réponse doivent rester supportés. Prévoir des
tests de mutation après construction et après publication, ainsi qu'un test
d'isolation entre deux abonnés. Aucun changement n'est appliqué pendant A2.


## 5.23 Supervision passive, topologie cellulaire et vues locales — audit 0234 / 0225 / phases 9–11

### Superviseur passif 0234 — smoke de sink, pas preuve d'intégration EventBus

`tools/run_all_surfaces_passive_supervisor_smoke_0234.py` est présent. Il
construit onze familles d'événements via les helpers de
`passive_bus_supervisor_cellular_snapshot.py`, instancie
`PassiveSupervisorSink`, lui transmet directement les objets avec
`accept` puis construit un snapshot. Le smoke n'instancie pas EventBus et ne
s'abonne pas à un EventBus réel. C'est cohérent avec son interdiction de créer
un bus, mais sa portée réelle est un test fonctionnel du sink et de la
normalisation des familles, pas une preuve de bout en bout de la publication
et de la consommation sur le bus canonique.

Le document 0234 archivé décrit bien la chaîne conceptuelle via EventBus. La
formulation doit être comprise comme contrat d'intégration visé ; le smoke
exécutable ne valide que le tronçon événements normalisés → sink → snapshot.
Il ne faut pas élargir artificiellement ce smoke ni lui faire créer un EventBus
de substitution.

### Superviseur et cellules de projection — nouvelle immutabilité superficielle

`BusSupervisorEvent` est `frozen=True`, mais son champ `payload` est
reconstruit en dictionnaire mutable. `CellularBusCell.refs`,
`PassiveBusSupervisorSnapshot.authority_boundary` et
`metadata` sont des mappings conservés tels quels, sans gel/copie défensive
systématique. Ces objets sont des projections de supervision déclarées comme
valeurs, mais leurs données internes peuvent être modifiées après construction.

Ce point prolonge le défaut d'immutabilité déjà établi pour `Event` et
`CellSnapshot`. Il ne s'agit pas de rendre toute la télémétrie profondément
immuable par principe : il faut définir un contrat cohérent pour les valeurs
partagées entre producteurs, consommateurs, journaux et vues. Le défaut de
supervision est confirmé statiquement ; aucun patch n'est appliqué.

### Topologie 0225 — contrat historique aligné sur l'EventBus canonique

Le contrat 0225 décrit explicitement EventBus comme transport canonique,
`PassiveSupervisorSink` comme projection aval, `CellularState` comme état
en mémoire, et snapshots/audit comme sorties facultatives. Il interdit au
superviseur de créer des identités d'autorité, d'exécuter des déplacements,
de planifier, de contrôler les proxies/SHM ou de prendre des décisions.

Ce modèle est compatible avec l'architecture actuelle. Les expressions
historiques « EventBus observation only » dans les documents 0093-r2 ou Cell
Lens décrivent la fonction de lecture de ces adaptateurs, mais ne définissent
pas la sémantique globale d'EventBus. Elles ne doivent pas être reprises comme
contrat général : EventBus transporte aussi les messages et états cellulaires
canoniques.

Le test de règle 0225 exige six artefacts sous leurs chemins historiques actifs.
Architecture, règle, DOT et manifeste ont été retrouvés sous `doc/history/`.
Le changelog au chemin attendu n'a pas été retrouvé. Le module
`passive_bus_supervisor_cellular_snapshot.py` est présent ; la recherche d'un
module autonome `cellular_topology.py` n'a pas abouti et ne prouve pas qu'une
projection topologique distincte existe actuellement.

### Vues Cell Lens phases 9–11 — surfaces actives, documentation dispersée

Les sources actives des adaptateurs d'observation, de l'ingestion enregistrée,
du contrat SSE, du serveur SSE, des deux serveurs Canvas et des profils de
lancement sont présentes. Les guides de démo des profils locaux et du bundle
sont aussi présents sous `doc/demo/`, et le runbook UI est présent sous
`doc/runbooks/`.

Les tests de règles continuent toutefois de référencer des livrables de phase
sous `doc/contracts/`, `doc/server/`, `doc/maintenance/`,
`doc/reports/phase9/`, `doc/reports/phase10/` et `doc/manifests/`.
Les manifests correspondants ont été retrouvés sous `doc/history/manifests/`.
Plusieurs guides précis demandés par les tests n'existent pas aux chemins
actifs vérifiés ; les rapports de fermeture et handoff Phase 9/10 ne sont pas
tous localisés sous leur nom attendu. Le runbook actuel couvre bien les
commandes de démo, VisPy, SSE et browser Canvas.

Les tests de règle des profils, vues browser et SSE vérifient surtout des
artefacts documentaires. Les sources serveur observées sont des outils locaux
read-only, liés au journal `missipy.cell.v1`, avec bind par défaut sur
`127.0.0.1`, sans chemin POST/commande ni dépendance au Scheduler/EventBus.
La présence de `ThreadingHTTPServer` dans les outils de bordure n'en fait pas
un service d'orchestration résident.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Smoke 0234 | Appelle directement le sink ; ne traverse pas EventBus | Portée du smoke à expliciter, pas un bus parallèle |
| Projections du superviseur | Mappings mutables conservés dans des dataclasses gelées | Défaut d'immutabilité confirmé |
| Topologie 0225 | Contrat aval aligné sur EventBus canonique ; artefacts historiques déplacés | Dérive documentaire |
| Bus adapter 0093-r2 | « observation only » local à la vue, formulation globale obsolète | Dette de vocabulaire contractuel |
| Cell Lens phases 9–11 | Sources et runbook présents ; plusieurs guides/rapports/manifests attendus absents ou archivés | Dérive documentaire partiellement non résolue |
| Serveurs SSE/Canvas | Outils de consultation locale read-only du même journal | Frontière cohérente à préserver |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.24 ControlProxy / RouteProxy — coexistence de chemins historiques et raccord canonique

### Le raccord Scheduler actuel passe par le handler et RouteRuntimeManager

Le chemin couvert par `tests/runtime/test_controlproxy_route_runtime_handler.py`
construit `ControlProxySchedulerRouteRequestHandler`, lui injecte un handler
qui délègue à `RouteRuntimeManager`, puis vérifie la matérialisation d'une
génération candidate. Le handler valide l'enveloppe et la décision typée avant
l'effet de données. `RouteRuntimeManager` ne décide ni autorisation ni
priorité ; il matérialise les générations, gère leur cycle de vie, les verrous,
les consommateurs et la table de générations.

Dans cette composition, `RouteRuntimeManager` est une façade mécanique du
plan de données, sous l'autorité du Scheduler, pas un orchestrateur métier
concurrent. La décision `RoutePrepareDecision` arrive déjà calculée. Le
handler reste une frontière mince.

### Deux chemins de publication JSONL historiques subsistent

Deux modules plus anciens ont encore un helper nommé « bus » qui écrit des
fichiers `event.bus.jsonl` et `context.bus.jsonl` via
`shm_runtime_schema.EventBusMessage` et `ContextBusMessage` :

- `controlproxy_pump.publish_pump_result_to_bus()` ;
- `scheduler_route_adapter.publish_scheduler_adapter_reply_to_bus()`.

Ces helpers n'utilisent pas l'instance canonique `kernel.event_bus.EventBus`.
Ils matérialisent les schémas de fichiers historiques. Le pump
`tick_controlproxy()` est un tick explicite qui peut les appeler lorsque
`publish_bus=True`. De même,
`handle_scheduler_route_request(..., publish_bus=True)` les appelle par
défaut.

Le raccord plus récent
`runtime.controlproxy_scheduler_adapter.handle_scheduler_route_request()`
passe explicitement `publish_bus=False` à l'adaptateur historique, et le
handler Scheduler courant délègue à `RouteRuntimeManager`. Cette voie évite
donc la double publication JSONL dans le scénario canonique inspecté.

La présence des helpers historiques ne prouve pas qu'ils sont encore appelés
par le service courant : aucun appel de production au pump n'a été établi par
les sources inspectées. Mais leur défaut `publish_bus=True` reste un risque
de réactivation accidentelle d'un canal de fichiers parallèle si un ancien
point d'entrée est réutilisé sans option explicite.

### Décision à inscrire au plan de correction

Il faudra établir la liste exhaustive des call sites et décider si ces
publications JSONL sont supprimées, rendues explicitement opt-in legacy, ou
adaptées pour publier des faits via l'instance EventBus injectée. Ne pas
remplacer les fichiers par un nouvel EventBus local : le raccord doit réutiliser
l'instance canonique possédée par le runtime. Les tests de compatibilité doivent
distinguer les schémas historiques de fichiers du transport live EventBus.

### Contrats historiques ControlProxy

Les règles 0079–0108 et 0204–0206 exigent des graphes, plans, manifests et
rapports sous les chemins actifs `doc/architecture/`,
`doc/docs/architecture/`, `doc/manifests/` et à la racine. Les documents
correspondants examinés pour 0081, 0204 et 0287 r16-r43 sont désormais sous
`doc/history/architecture/` et `doc/history/code-rules/`. Les sources
actives de materializer, pump, handler, adapter, manifest, lease et runtime
manager sont toujours présentes.

Ces tests mélangent des assertions de chemin et des assertions de vocabulaire
historique : « EventBus = observation only », « Dispatcher » et
« RouteRuntimeManager ». Ils ne doivent pas réintroduire un bus de commande,
ni faire de ControlProxy une autorité de politique/priorité. Le plan de
correction devra conserver uniquement les invariants encore vrais et renvoyer
les autres assertions à leur contrat actuel.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Handler → RouteRuntimeManager | Handler mince, décision préexistante, façade de plan de données | Contrat cohérent |
| Pump ControlProxy | Tick explicite non résident ; publie JSONL de schémas historiques | Compatibilité legacy à borner |
| Scheduler route adapter | Publication JSONL par défaut ; voie canonique plus récente passe `publish_bus=False` | Risque de canal parallèle si ancien chemin réactivé |
| Tests ControlProxy 0079–0108 / 0204–0206 | Artefacts historiques et vocabulaire de phase | Dérive documentaire/contractuelle ; call sites legacy à inventorier |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.25 Contrats de supervision 0224–0229 et laboratoire fictif 0273–0274

### Contrats 0224–0229 — intention alignée, artefacts de phase archivés

Les contrats 0224, 0227, 0228 et 0229 convergent sur la même règle :
`EventBus -> PassiveSupervisorSink -> CellularState` est le chemin live ;
snapshots et audit JSONL sont facultatifs ; le superviseur ne commande ni le
Scheduler, ni les proxies, ni SHM, ni policy, ni SQL/Qdrant/GitHub. Le Scheduler
reste l'autorité amont. Cette intention est compatible avec le modèle cellulaire
actuel.

Le contrat 0224 confirme que GitHub artifacts, SourceCandidate, SQL, Qdrant,
rehydration et pushback sont des surfaces amont observables et que le superviseur
ne fait que porter leurs références et états. Les documents 0224, 0227–0229
examinés sont sous `doc/history/architecture/` et les tests les cherchent dans
les anciens chemins actifs. Il s'agit de dérive documentaire.

Le triage 0229 est un outil d'analyse d'un rapport JSON, pas un gate runtime
ni un nouveau superviseur. Le smoke 0234 reste limité au sink comme précisé en
5.23 ; il ne valide pas à lui seul la traversée du véritable EventBus.

### Laboratoire fictif 0273–0274 — composition réutilisant les autorités existantes

Les sources actives confirment les frontières attendues :

- Le provider déterministe 0273 est une membrane synchrone, locale, réseau fermé,
  sans persistance, rappel vectoriel, publication d'événements ou orchestration.
  Il est lié à l'enregistrement de composant runtime déjà défini.
- La délibération 0274-r2 reçoit le Scheduler existant et passe par le binding
  `submit_laboratory_visit`. Elle compose les contrats d'orientation, opinions,
  tours, synthèse et enveloppe finale ; elle ne crée pas de Scheduler, queue,
  EventBus, Registry ou orchestrateur laboratoire.
- Le handoff 0274-r3 reçoit le store SQL et l'EventBus existants, réutilise les
  chemins SQL → E5/OpenVINO et embedding → Qdrant existants, publie des faits
  sans Request et prépare une prévisualisation GitHub qui reste soumise à la
  gate de publication.
- Le rappel 0274-r4 sépare les embeddings query et passage tout en exigeant le
  même espace vectoriel ; il réutilise Qdrant recall, SQL rehydration, ResultFrame
  fermé et publication des faits.
- Le smoke 0274-r5 injecte le Scheduler, le store SQL, l'EventBus et les
  executors Qdrant déjà existants. Il compose les phases précédentes sans
  posséder leur cycle de vie.

Ces composants de composition sont des helpers de scénario et de workflow
local, pas un Scheduler bis. Leur présence de noms comme « smoke », «
composition » ou « handoff » ne constitue pas une nouvelle autorité.

### Événements laboratoire — faits sans commande

Le handoff et la clôture ResultFrame publient des événements EventBus avec
`request=None`, des métadonnées d'observation et `command=False`. Ils ne
transforment pas les faits en ordres. La prévisualisation de publication GitHub
reste séparée de l'exécution de mutation, qui exige une décision explicite et
le chemin de publication existant.

La frontière est cohérente avec l'architecture : l'EventBus transporte les
messages cellulaires et les faits opérationnels ; l'observation seule caractérise
ces publications particulières, pas le bus dans son ensemble.

### Faux transport local et recorder — uniquement fixtures de développement

`FakeLocalRouteTransport` stocke des `RouteMessage` validés en JSONL sous
un répertoire fourni ; il n'est ni concurrent, ni SHM, ni ring buffer, ni
RouteProxy. `FakeRuntimeRecorder` lit les surfaces JSONL fake et produit un
journal déterministe. Ils servent aux tests et aux scénarios de validation
pré-runtime. Ils ne doivent pas être considérés comme la voie de transport
ordinaire de MissiPy ni comme un remplacement du memfd/mmap/EventBus selon la
frontière concernée.

La règle de remplacement des routes fake (`replace_routes=True` par défaut,
`--append-routes` explicite) correspond à la reproductibilité du scénario.
Elle ne doit pas être transposée aux journaux runtime canoniques.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Data Surface 0224 | Sources amont observables, sink strictement aval ; documents archivés | Dérive documentaire |
| Reprise supervision 0227–0229 | Gate et triage documentaires ; EventBus direct, snapshots/audit optionnels | Contrat architectural cohérent, documents archivés |
| Fake provider 0273 | Provider déterministe réutilisant le registre typé existant | Contrat cohérent |
| Laboratoire 0274-r2 à r5 | Scheduler/SQL/EventBus/Qdrant injectés ; pas d'autorité parallèle | Contrat cohérent |
| Publication des faits laboratoire | Événements sans Request/commande ; publication GitHub séparée et gated | Contrat cohérent |
| Fake route transport / recorder | JSONL local pour tests, sans SHM/RouteProxy réel | Fixture de développement, non canonique |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.26 E5 / Qdrant / recherche hybride — audit des contrats d'inférence et de rappel

### E5 — CLI unifiée et politiques typées présentes

Les modules actifs `e5_corpus_cli.py`, `e5_rebuild_cli.py`,
`e5_cli_contracts.py` et `e5_tool_cli.py` confirment les contrats attendus
par les règles E5 : commandes et politiques dataclass, factories de pipeline
injectables, écriture des rapports centralisée via
`write_json_report_atomic`, dispatch unifié `tools/e5.py` et wrappers de
compatibilité conservés. Le bundle de contexte enrichit le corpus/search
existant sans ajouter un nouveau script `context_e5.py`.

Le test `test_e5_code_rule_alignment.py` échoue notamment parce qu'il exige
`doc/code-rules/code_rule.md`. Le code rule historique a été retrouvé sous
`doc/history/code-rules/code_rule.md`. Les marqueurs E5 de cet ancien addendum
sont des exigences de phase, pas une preuve que les modules CLI actuels ont
disparu. Le contenu archivé décrit un modèle de composant plus ancien
(`tick()/context()`, appels exclusivement via événements) qui ne doit pas
écraser le contrat Scheduler/EventBus cellulaire actuel.

### Qdrant 0271 — audit de réutilisation et exécuteur concret déjà présents

L'audit source 0271 réutilise le protocole `QdrantProjectionExecutor` et
inspecte les surfaces existantes sans importer ni exécuter les modules audités.
L'exécuteur réel `src/inference/qdrant_client_projection_executor.py` existe
désormais comme membrane concrète du SDK officiel. Il traduit les opérations
projection/recherche vers le protocole existant, vérifie la distribution et sa
version, et exige un `QdrantClientEffectGate` avec identifiant de décision
`policy:` et permissions explicites. Le client réel reste à la frontière
d'outil/CLI ; le cœur de composition n'importe pas le SDK.

Le test de règle 0271 échoue sur le chemin du manifeste, retrouvé sous
`doc/history/manifests/`. La règle archivée interdit bien la création d'un
RuntimeManager/Orchestrator/Scheduler/service supplémentaire et maintient SQL
comme autorité durable.

### Projection SourceCandidate 0272-r9 — profil vectoriel verrouillé

La composition r9 réutilise les chemins 0261 SQL → OpenVINO/E5 et 0262
embedding → Qdrant, ajoute un `EmbeddingSpaceProfile` explicite et vérifie
modèle, révision, tokenizer, pooling, normalisation, dimension, distance,
rôle/préfixe, longueur, padding, troncature et collection avant projection.
Le profil courant est dimension 384, vecteurs normalisés, mean pooling et
Cosine, conforme à E5 small. Les rôles query/passage sont distincts et
doivent partager le même espace.

Le cœur r9 ne possède pas de client Qdrant ; l'outil opérateur construit
l'exécuteur réel uniquement en mode `--execute`, avec une gate d'effet explicite.
SQL reste l'autorité ; Qdrant ne porte que la projection et les références.
Architecture et manifeste r9 ont été retrouvés sous `doc/history/`, ce qui
explique les échecs de chemin du test de règle.

### Rappel hybride 0287 — fusion locale, contenu réhydraté depuis SQL

Le module `hybrid_retrieval_sql_rehydration_0287.py` injecte l'embedder E5,
l'exécuteur Qdrant dense/sparse et le lecteur SQL. Il applique les filtres
d'autorité, la fusion reciprocal-rank, le regroupement et la réhydratation SQL
localement. Les candidats Qdrant sont des références ; les contenus autoritatifs
ne sont pas copiés dans Qdrant. Le module n'importe ni qdrant-client ni
OpenVINO, et ne modifie pas Scheduler/ControlProxy.

Le test r8-r4 attend également `doc/README_CURRENT.md`, qui n'a pas été
retrouvé au chemin actif ni dans les emplacements historiques vérifiés ; le
rapport, l'architecture et le manifeste de phase sont des artefacts historiques.
Ne pas recréer un README_CURRENT de phase sans décider s'il a encore un rôle
dans la documentation racine consolidée.

### Runner vectoriel 0145 — enveloppe opérateur, pas nouvel orchestrateur

Le runner 0145 réutilise les outils de smoke Scheduler/RouteProxy/E5/Qdrant,
produit des artefacts locaux et ne construit aucun nouvel orchestrateur ni
adaptateur. Son document, sa règle et son manifeste sont archivés sous
`doc/history/`. Cette phase est cohérente comme outil opérateur historique ;
elle ne doit pas être interprétée comme le runtime canonique de la projection
SourceCandidate 0272 ou de la recherche hybride 0287.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| E5 CLI | Commandes/politiques typées, dispatch unifié, wrappers compatibles, rapport atomique | Code cohérent ; code rule historique archivé |
| Qdrant 0271 | Audit source + exécuteur concret SDK existant, gate explicite | Contrat de réutilisation cohérent ; manifeste archivé |
| SourceCandidate 0272-r9 | Profil d'espace vectoriel explicite, SQL autorité, Qdrant projection | Code cohérent ; architecture/manifeste archivés |
| Hybrid retrieval 0287 | Dense+sparse, fusion locale, références filtrées, SQL rehydrate | Code cohérent ; README_CURRENT attendu absent, docs de phase archivées |
| Runner 0145 | Runner opérateur autour des outils existants | Dérive documentaire, pas d'orchestrateur parallèle |

Aucun défaut fonctionnel n'a été confirmé dans ces surfaces pendant cette
inspection. Aucun code ni test n'a été modifié ou exécuté.


## 5.27 Readiness production server 0240–0268 — configuration déclarative, pas runtime installé

### Les phases 0240–0252 sont des validateurs/readiness sans effets

Les modules actifs décrivent des contrats de configuration et readiness :
- 0240 décrit les prérequis INI ;
- 0241 valide le fichier avec `configparser` stdlib ;
- 0242 construit une table déclarative de composants sans importer/appeler les
  factories ni instancier le Scheduler/EventBus ;
- 0244 décrit la surface OpenRC sans installer/démarrer de service ;
- 0245 produit du SQL DDL de revue sans connexion ni exécution ;
- 0246 inspecte la configuration E5 sans charger le modèle ni inférer ;
- 0247–0248 valident la readiness Qdrant et le chemin de projection ;
- 0249 valide l'allowlist d'attributs EventBus sans publier ni déclencher ;
- 0252 projette la forme d'un futur handler sans dispatch ni exécution SQL,
  OpenVINO ou Qdrant.

Ces modules sont des contrats d'opérateur/configuration, pas des composants
runtime à enregistrer dans Scheduler. Le registre 0242 ne charge aucune factory
et n'instancie aucun service ; il reste cependant une deuxième description
déclarative des composants dans l'INI, à comparer avec les specs runtime
existantes avant toute utilisation pour le bootstrap réel. Il ne doit pas
devenir un registre d'exécution concurrent.

### Attributs EventBus 0249 — readiness, pas enrichissement du contrat Event

0249 décrit des attributs requis/optionnels et une politique de redaction, avec
des références comme `intent_id`, `result_id`, `sql_ref`, `qdrant_ref`,
`payload_hash` et `priority`. Il vérifie que les gros payloads restent hors
du bus. Il ne modifie pas `contracts.event.Event`, n'ajoute pas les attributs
au runtime et ne publie aucun événement.

Il faut donc le considérer comme un schéma cible/configuration à réconcilier
avec le contrat Event actuel (source, destination, priorité, horodatage,
corrélation, metadata, payload) et les attributs avancés validés dans A2.
Ne pas conclure que les champs listés sont déjà présents dans les événements
runtime au seul motif que la readiness les décrit.

### OpenRC 0244 / 0268 — exemple historique et commande par défaut à corriger

Les deux phases sont explicitement des surfaces de préparation :
aucun appel à `rc-service`/`rc-update`, aucune installation, aucun démarrage
et aucune création de Scheduler. Cela respecte la frontière où OpenRC démarre
le processus principal et où Scheduler conserve l'orchestration interne.

Deux écarts de configuration sont toutefois à résoudre avant d'utiliser ces
artefacts comme base de service réel :

1. L'exemple OpenRC 0244 définit `command_user="autodoc:autodoc"`, alors que
   le besoin de déploiement retenu dans le projet est d'exécuter le service
   principal sous l'utilisateur `eric`. Cet exemple est historique et ne doit
   pas être copié tel quel.
2. Le rendu readiness 0268 utilise par défaut
   `tools/compose_scheduler_managed_closed_result_frame_0264.py --format summary`.
   C'est une commande de composition/smoke de phase, pas le point d'entrée
   permanent du Scheduler principal. Le modèle readiness ne constitue donc
   pas encore une configuration OpenRC prête à installer.

L'exemple 0244 déclare `need postgresql qdrant`. Cela représente des
dépendances de services externes, pas la gestion du cycle de vie des composants
MissiPy. Cette distinction doit rester claire : OpenRC démarre le service
principal et dépend des services externes requis ; Scheduler possède les
composants applicatifs.

### Documentation de readiness

Les tests 0240–0268 cherchent les documents d'architecture sous
`doc/architecture/`. Ces documents de phase ont été déplacés sous
`doc/history/architecture/` ; les sources INI/readiness et l'exemple INI
restent présents. Les échecs de chemin ne signifient pas que les validateurs
manquent, mais les documents historiques ne doivent pas être considérés comme
la configuration de déploiement actuelle.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| 0240–0252 readiness | Modules de validation/configuration sans effets runtime | Contrat cohérent, documentation historique |
| Registre 0242 | Catalogue INI sans chargement de factory ; risque seulement s'il devient registre d'exécution | Frontière à préserver |
| Attributs 0249 | Allowlist cible, pas champs déjà garantis par Event runtime | Écart entre readiness et contrat effectif |
| OpenRC 0244 | Exemple d'utilisateur `autodoc`, pas `eric` | Exemple historique non réutilisable tel quel |
| OpenRC 0268 | Commande par défaut de smoke one-shot, pas service Scheduler résident | Défaut de configuration readiness confirmé |
| Dépendances OpenRC | PostgreSQL/Qdrant sont services externes ; aucun pilotage des composants | Compatible avec OpenRC comme lanceur principal |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.28 Agrégation multi-laboratoires 0287-r1 à r7 — contrat d'évidence et état réel de persistance

### Agrégation et provenance — composition de contrats existants

Les modules r2–r6 sont présents sous leurs noms versionnés :
- r2 agrège des références d'évidence liées à des claims et digests ;
- r3 rattache ces références aux visites de laboratoire et aux transferts
  spécialistes existants ;
- r4 déduplique par digest sans supprimer les variantes de claims ni les
  alias de provenance ;
- r5 détecte des contradictions bornées et les laisse non résolues ;
- r6 produit une décision approve/reject/defer avec autorité explicite de
  l'opérateur et des dispositions par contradiction.

Les phases déclarent explicitement qu'elles ne sélectionnent pas les
laboratoires/spécialistes, ne s'autorisent pas elles-mêmes, ne publient pas
d'événements, ne mutent pas GitHub et ne créent pas Scheduler/EventBus/
LaboratoryManager/QdrantClient. Scheduler reste l'unique autorité de sélection
et d'orchestration ; SQL reste l'autorité durable.

Le module r1 est un audit de réutilisation source-only : il lit les textes
fournis et importe/exécute aucun module audité. Les tests de règles r1–r7
appellent le calcul de progression de l'audit sur les sources du dépôt ; ce
contrat de progression n'est pas lui-même un runtime de laboratoire.

### r7 « durable history » — port défini, persistance réelle non implémentée

Le nom de phase r7 pourrait laisser penser que l'historique est déjà persisté.
La docstring du module est explicite : l'adaptateur inclus est déterministe,
en mémoire et réservé aux tests ; la persistance réelle doit être fournie
derrière `MultiLaboratoryEvidenceHistoryPort`.

Le code définit bien les entrées adressées par `sql_ref`, la chaîne de digest,
l'append optimiste et l'exigence d'une décision r6 approuvée. Il ne contient
pas d'adaptateur SQL/PostgreSQL effectuant l'écriture durable. R7 ferme donc le
contrat et son algorithme, pas encore l'intégration durable au store SQL
canonique.

C'est une limite de réalisation à ne pas masquer : ne pas considérer les
décisions d'agrégation comme persistées simplement parce qu'elles possèdent un
`sql_ref` et un `history_ref`. R8 peut définir la sélection Scheduler sur
une tête d'historique, mais ne doit pas consommer une histoire durable fictive.
Il faudra un raccord au store SQL existant, sous propriété du Scheduler, avant
d'activer cette sélection.

### Documentation et installation

Les règles r2–r7 exigent architecture, DOT, changelog, manifeste et rapport
sous leurs chemins historiques `doc/architecture/`, `doc/manifests/` ou à
la racine. Les documents et manifests examinés sont désormais sous
`doc/history/`. `templates/github/projects-repository/INSTALLATION.md`
reste actif et les tests le relisent pour vérifier les garde-fous
opérationnels ; il ne s'agit pas d'un artefact à réintroduire dans
`doc/history/`.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| r1 audit | Inventaire source-only et progression cumulative | Contrat cohérent |
| r2–r5 | Agrégation, provenance, déduplication et contradictions non résolues | Contrats cohérents |
| r6 weighting | Décision explicite opérateur ; aucun auto-arbitrage laboratoire/spécialiste | Contrat cohérent |
| r7 history | Port, chaîne de digest et adaptateur mémoire test-only ; pas d'écriture SQL réelle | Intégration durable manquante confirmée |
| r1–r7 rules | Livrables de phase déplacés sous `doc/history/` | Dérive documentaire |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.29 Runtime Love installé — PostgreSQL live, E5 asynchrone et propriété Scheduler

### PostgreSQL — liaison live explicite à l'autorité existante

`love_postgresql_authority_binding_0287.py` est une frontière I/O concrète :
elle réutilise `DbApiContextRevisionAuthorityStore`, les transactions de
commandes Scheduler/tâches/handlers existantes et le port SQL partagé. Le
driver psycopg v3 est chargé paresseusement ; les tests peuvent injecter un
connecteur DB-API. Les secrets proviennent de l'environnement et ne sont pas
sérialisés dans les reçus. Aucun Scheduler, Dispatcher, QdrantClient ou runtime
OpenVINO n'est créé dans cette liaison.

Le seed SQL r11-r2 construit un objet autoritatif et une révision enfant de
`context-revision:love-base`, avec digest de plan et gate d'écriture dédiée
dans l'outil opérateur. Le module cœur reçoit le store injecté ; la CLI est la
frontière d'ouverture de la connexion. Cette étape est une transition
opérateur contrôlée, pas une nouvelle autorité de persistance.

### E5 query asynchrone — adaptation, pas réimplémentation

L'adaptateur `love_openvino_e5_async_query_adapter_0287.py` reçoit le pipeline
asynchrone existant et expose `embed_query`. Il applique le préfixe `query:`,
attend directement `embed_text`, et produit le contrat `DenseQueryEmbedding`
de dimension 384. Il ne construit ni pipeline OpenVINO, ni Scheduler, ni client
Qdrant/SQL ; il ne crée pas de boucle événementielle imbriquée.

Le module `love_async_hybrid_retrieval_execution_0287.py` attend cet embedder
puis délègue à `execute_hybrid_retrieval`, qui reste l'unique propriétaire
des filtres, fusion dense/sparse et réhydratation SQL. Le vecteur brut n'est pas
sérialisé dans le reçu.

### Qdrant hybride — port présent, adaptateur concret encore séquencé

Le contrat de recherche hybride définit `QdrantHybridQueryExecutor` comme
port injecté. Le wrapper asynchrone r8 ne réimplémente ni fusion, ni requête
lexicale, ni réhydratation ; il attend le futur adaptateur Qdrant dense/sparse.
Le test r8 indique explicitement que l'adaptateur Qdrant hybride est l'unité
suivante. Il ne faut donc pas présenter la recherche hybride live comme
entièrement installée avant la fermeture de cette frontière.

L'exécuteur Qdrant concret de projection/recall existant ne suffit pas à lui
seul à prouver la prise en charge complète de l'API hybride dense+sparse/RRF.
Le port et la composition existent ; l'adaptateur spécifique reste un jalon
séparé à auditer.

### Propriété du Scheduler — cycle tool-bounded ou externe

`love_tool_bounded_scheduler_owner_0287.py` reçoit l'unique Scheduler déjà
construit. En mode `tool-bounded`, il démarre ce même objet, attend
l'opération, appelle `shutdown()` et joint exactement la tâche qu'il a créée.
En mode `externally-managed`, il réutilise le Scheduler déjà actif, ne le
redémarre pas et le laisse actif après l'opération. Le dispatch métier exige
explicitement que le Scheduler existe déjà et refuse de démarrer un second
Scheduler.

Cette distinction est cohérente avec l'architecture : le propriétaire de cycle
de vie peut être un outil de test borné, tandis que le processus de production
reste géré par OpenRC et son Scheduler canonique. Aucun wrapper ne devient
autorité de sélection ou d'ordonnancement concurrente.

### Audit de composition — readiness avant activation

L'audit passif r5 énumère les surfaces déjà présentes et les adaptateurs encore
nécessaires : liaison PostgreSQL, embedder dense, adaptateurs Qdrant hybrides,
projection et seed de révision. Les phases r6–r8 apportent respectivement la
liaison SQL, l'adaptateur E5 asynchrone et l'exécution hybride déléguée.
L'adaptateur Qdrant hybride reste le prochain jalon explicite ; le compositeur
live et la prévisualisation d'actions importées restent des étapes ultérieures.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| PostgreSQL Love r6 | Store SQL existant, driver psycopg lazy, connecteur injectable | Frontière live cohérente |
| Seed SQL r11-r2 | Révision enfant immuable, gate opérateur, store injecté | Transition contrôlée cohérente |
| E5 query r7 | Pipeline async injecté, préfixe query, 384 dimensions, pas de boucle imbriquée | Adaptateur cohérent |
| Hybrid retrieval r8 | Réutilise la composition existante, vecteur non sérialisé | Wrapper cohérent |
| Qdrant hybrid executor | Port dense/sparse présent, adaptateur spécifique annoncé comme jalon suivant | Intégration live incomplète, explicitement séquencée |
| Scheduler owner r16-r42 | Cycle borné sur l'objet injecté ou réutilisation externe sans arrêt | Propriété cohérente, pas de Scheduler bis |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.


## 5.30 Spécialistes portables 0284–0285 et laboratoire Love natif 0287-r10/r11

### Spécialiste portable — description déclarative, sans provider attaché

Le contrat portable 0284 décrit l'identité stable, les capacités, profils
d'exécution, contrats d'entrée/sortie et liaison laboratoire. Il reste
déclaratif : `provider_bound=False`, `runtime_attached=False`, aucun
Scheduler/EventBus/backend n'est construit. Les contrats de transfert 0284
préservent la continuité d'identité et de provenance entre laboratoires sans
exécuter le transport.

Les étapes 0285 séparent la proposition de croissance, la révision de lineage,
la gate opérateur approve/reject/defer, l'historique et la projection
d'observation. Une proposition ou une révision ne vaut pas autorisation :
l'opérateur décide, puis Scheduler sélectionne explicitement la révision
approuvée. Le modèle d'observation publie des faits sur l'EventBus existant et
ne sélectionne ni spécialiste ni laboratoire.

Comme pour r7 multi-laboratoires, le module d'historique 0285-r5 inclut un
adaptateur mémoire test-only ; il ne réalise pas l'écriture SQL. Le port et le
contrat d'append sont présents, mais l'adaptateur durable PostgreSQL doit être
fourni par la frontière SQL existante avant de considérer la croissance comme
persistée.

### Love natif r10/r11 — handlers sur le Scheduler existant

Le premier spécialiste Love r10 est un provider natif content-dependent
fondé sur une analyse lexicale stdlib (`stdlib_lexical_v1`). Il n'est ni un
LLM, ni un backend OpenVINO réimplémenté, ni une sélection par scénario fake.
Le binding enregistre son handler sur le Dispatcher existant et soumet la
visite via `Scheduler.emit()`, PolicyEngine, PriorityQueue et Scheduler.run.
Il ne construit pas de Scheduler, queue, EventBus ou Registry.

Le second spécialiste r11 réutilise les contrats de message/conversation v2 et
le même chemin Scheduler. La collaboration exige deux visites soumises
séparément : le premier résultat prépare une éventuelle visite suivante, puis
la seconde est autorisée et soumise. Le binding n'ordonne pas lui-même les
visites, n'appelle pas directement le spécialiste et ne crée pas de synthèse
globale. La liaison de coordination reste le Scheduler canonique.

### Frontières à préserver

- Les contrats portables ne doivent pas instancier de provider.
- Les décisions de croissance ne sont pas auto-approuvées par un spécialiste
  ou un laboratoire.
- La persistance des révisions approuvées doit être SQL réelle, pas un
  adaptateur mémoire test-only.
- Les événements de projection restent des faits sans commande.
- Les visites et follow-ups passent par le handler/Dispatcher/Scheduler existant.
- « Natif » décrit ici le provider applicatif local ; cela ne signifie pas
  qu'un moteur LLM/OpenVINO est déjà attaché.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Contrat portable 0284 | Identité/capacités déclaratives, aucun provider/runtime attaché | Contrat cohérent |
| Growth 0285 r2–r4 | Proposition, lineage et gate opérateur séparés | Contrat cohérent |
| Growth 0285 r5 | Port d'historique et adaptateur mémoire test-only ; pas de write SQL | Intégration durable manquante confirmée |
| Growth 0285 r7 | Faits EventBus injecté + read-model passif | Contrat cohérent |
| Love r10 | Premier spécialiste lexical local, handler sur Scheduler existant | Runtime borné cohérent |
| Love r11 | Deux visites distinctes via Scheduler ; pas de séquenceur ni synthèse globale parallèle | Contrat cohérent |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.31 Publications cellulaires Love, composition Cell Lens et contrats 0289

### Métadonnées de regroupement manquantes — défauts confirmés

Les tests de publication sur EventBus atteignent bien leurs événements et
reçoivent des objets `CellState`, mais échouent ensuite sur l'absence de
`activity.cell_lens.zone_id` dans trois producteurs distincts :

- `BufferedPersistentHandlerInformationSink` publie le nom du handler mais
  omet la zone `scheduler-handlers` attendue par le contrat ;
- `LoveOpenVinoE5AsyncQueryEmbedder` publie le nom du composant E5 mais omet
  la zone `inference` ;
- `LoveQdrantLiveAnalysisProjection` publie le nom de la projection mais omet
  la zone `vector-projection`.

Ces échecs ne sont ni des pertes EventBus, ni des erreurs d'exécution E5 ou
Qdrant : les assertions précédentes confirment la réception des deux états
`running` et `completed`, leur type `CellState` et leur source. C'est une
incomplétude du contrat de classification Cell Lens. La correction devra
compléter les métadonnées des trois producteurs sans introduire un registre
de zones parallèle ; les identifiants doivent rester alignés sur les groupes
déjà définis par la topologie Cell Lens.

### Composition Love installée — deux consommateurs, pas un

La composition installée construit explicitement deux observateurs passifs
sur le même EventBus canonique : `EventBusCellLensLiveBridge` pour les
journaux de cellules et de transport, et `CellLensLinuxRuntimeObserver`
pour publier les états hôte/processus à l'initialisation et après une activité
cellulaire pertinente. Le test qui impose exactement un observateur est
obsolète : il contredit cette séparation des responsabilités et doit vérifier
les deux rôles plutôt qu'un cardinal fixe égal à un.

Le second test de composition s'arrête actuellement sur cette assertion de
cardinalité avant de vérifier le flux réel. Il ne prouve donc pas, dans le
rapport d'échec, une panne du bridge. Le test de cycle de vie 0289 confirme
par ailleurs que les deux consommateurs utilisent l'EventBus du Scheduler.

### Journal de transport — ne pas confondre publication d'état et trafic

Le bridge s'abonne à l'ensemble du flux EventBus. Il écrit dans le journal de
transport les événements opérationnels et messages qui constituent des
échanges, mais exclut volontairement les publications dont le payload est un
`CellState` : celles-ci alimentent le journal des cellules, pas une arête de
transport supplémentaire. Le test 0289 qui attend au moins cinq lignes de
transport après un snapshot matériel/processus et une publication d'état E5
confond ces deux catégories. Ce seuil est incompatible avec la séparation
actuelle et ne doit pas conduire à journaliser artificiellement chaque
publication de cellule comme un tunnel. Les tests request/reply, eux, vérifient
les deux extrémités, la corrélation et le type d'événement sur le journal de
transport ; ils expriment le bon contrat de tunnel.

### Producteur matériel — identité par hôte et ownership périodique

`LinuxHardwareCollector.to_cell_states()` construit un composant
`component:linux-hardware-collector:<host>`, et non l'identifiant générique
`LinuxHardwareCollector.COMPONENT_ID` seul. Le test qui exige l'égalité avec
l'identifiant de classe ignore la spécialisation par hôte déjà utilisée pour
distinguer les sources. Ce n'est pas, à ce stade, une preuve de défaut
d'identité ; la règle doit être formulée autour de l'identité hôte-scopée
attendue.

Deux autres assertions historiques attendent que `Scheduler` accepte
`operational_interval` et démarre/arrête directement les producteurs
périodiques. La signature actuelle ne possède pas ce paramètre et le
Scheduler documente explicitement l'absence de démarrage périodique à
l'initialisation. Cela rejoint la décision d'architecture déjà ouverte :
propriété des producteurs périodiques par Scheduler, usage de l'observateur
runtime événementiel, ou coexistence strictement exclusive. Ne pas satisfaire
ces tests en ajoutant simplement des arguments ou en lançant deux collectes
concurrentes. La décision doit aussi résoudre la frontière de couche :
`Scheduler` importe actuellement `KernelTelemetry` directement depuis
`observability.telemetry`, alors que le contrat `TelemetryRecorder` et
`NullTelemetry` existent déjà.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Handler / E5 / Qdrant | `cell_lens.zone_id` absent malgré publications reçues | Défaut de métadonnées confirmé |
| Composition installée | Test exigeant un observateur unique, alors que bridge et observateur hôte/processus ont deux rôles distincts | Test obsolète |
| Transport 0289 | Seuil de lignes compte implicitement les publications `CellState` comme trafic | Contrat de test incompatible avec la séparation cellule/transport |
| Identité matériel | ID composant suffixé par hôte, test exigeant l'ID générique | Assertion trop étroite, pas de défaut établi |
| Producteurs périodiques | Tests attendent une API Scheduler absente et un ownership non décidé | Décision d'architecture requise |
| Scheduler / KernelTelemetry | Import direct d'implémentation observabilité malgré le port `TelemetryRecorder` | Défaut de frontière de couche confirmé, lié au cycle de vie |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.32 Règles documentaires 0136, VisPy 9.1, 0234 et 0282-r4-r2

### Vector indexing / Qdrant 0136

Le test 0136 relit le contrat d'intégration vectorielle, sa règle de code et
son manifeste à leurs anciens emplacements actifs :
`doc/architecture/`, `doc/code-rules/` et `doc/manifests/`. Les trois
artefacts existent sous `doc/history/architecture/`,
`doc/history/code-rules/` et `doc/history/manifests/`. Le contenu retrouvé
confirme le chemin de projection Qdrant existant, la réutilisation de
`VectorCollectionRegistry` et `VectorProjectionJob`, l'absence de Qdrant
dans Scheduler et la conservation de SQL comme autorité durable.

Le manifeste historique est explicitement « tests and docs only ». Aucun
nouvel adaptateur parallèle ni changement runtime n'est requis par cette
phase. Le défaut observé est le chemin de lecture du test de règle, pas une
absence de l'architecture ou de l'intégration documentée.

### VisPy Cell Lens 9.1

Le test de règle lit le guide à `doc/visualization/` et le manifeste à
`doc/manifests/`. Les deux artefacts sont archivés sous
`doc/history/visualization/` et `doc/history/manifests/`. Le guide retrouvé
maintient explicitement le viewer comme outil desktop read-only,
observation-only, limité au journal JSONL, avec VisPy importé uniquement par
le script outil. Le manifeste déclare VisPy optionnel et aucun changement de
runtime requis.

La règle de frontière outil/core reste valide ; ses chemins de preuve sont
obsolètes. Ne pas déplacer à nouveau les documents vers les chemins actifs
pour satisfaire ces assertions.

### Smoke superviseur 0234

Le script `tools/run_all_surfaces_passive_supervisor_smoke_0234.py` reste
actif. Le test vérifie qu'il ne crée pas de bus ni n'exécute d'effet métier,
puis lit le contrat 0234 sous `doc/architecture/`. Ce contrat existe dans
`doc/history/architecture/` et décrit le chemin
EventBus → PassiveSupervisorSink → CellularState, avec snapshot et audit
facultatifs. Le smoke reste un test de normalisation/sink/snapshot ; il ne
prouve pas une souscription réelle à un EventBus et ne doit pas être réécrit
pour créer un bus concurrent.

### Compatibilité 0282-r4-r2

Le test attend le graphe 0174 sous `doc/docs/architecture/runtime/`. Le DOT
est présent sous `doc/history/docs/architecture/runtime/` et contient bien
les deux libellés demandés, « Observation / visualization » et
« Observation only », sur un même nœud. Le rapport 0282-r4-r2 reste à la
racine et affirme une modification de libellé uniquement, sans changement
du runtime, de la topologie, du Scheduler ou ajout d'adaptateur.

La défaillance est donc la résolution du chemin du graphe archivé. Le contenu
du DOT retrouvé satisfait les deux tokens ; aucune réintroduction du graphe
dans `doc/docs/` n'est justifiée.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Qdrant indexing 0136 | Contrat, règle et manifeste présents sous `doc/history/` | Dérive de chemins |
| VisPy 9.1 | Guide observation-only et manifeste optionnel archivés | Dérive de chemins |
| Smoke 0234 | Contrat archivé ; script smoke actif, downstream-only | Dérive de chemin, portée smoke à ne pas surinterpréter |
| 0282-r4-r2 | DOT archivé et tokens présents ; rapport actif | Dérive de chemin |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.33 Import VisPy de `kernel.scheduler` — anomalie de résolution non classée

Le script VisPy importe `SCHEDULER_RUNTIME_COMPONENT_SPECS` depuis
`kernel.scheduler`. Le symbole est effectivement défini au niveau module
dans `src/kernel/scheduler.py` sur la branche auditée, et
`tests/conftest.py` ajoute explicitement `src/` à `sys.path`. L'erreur du
rapport complet reste pourtant :

```text
ImportError: cannot import name 'SCHEDULER_RUNTIME_COMPONENT_SPECS'
from 'kernel.scheduler' (unknown location)
```

Cette trace ne démontre donc pas que le symbole est absent du source courant.
Elle indique une divergence entre le module résolu pendant cette exécution
pytest et le fichier attendu. L'hypothèse d'un module/package `kernel`
préchargé, masqué ou résolu depuis un autre emplacement reste à vérifier ;
aucune preuve suffisante ne permet de choisir entre ces causes.

Classement A2 : anomalie d'import/résolution non classée. Avant correction,
il faudra relever `kernel.__file__`, `kernel.__path__`,
`kernel.scheduler.__file__` et l'ordre réel des imports dans le processus
pytest fautif, puis vérifier si un test ou plugin modifie `sys.modules`.
Ne pas supprimer l'import du symbole ni déplacer la déclaration simplement
pour contourner une collision non identifiée.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.34 Attributs avancés des handlers — contrat déclaratif versus contrôle actif

### Descripteur certifié et attributs présents

`SchedulerHandlerMeta` exige pour chaque handler concret une déclaration
explicite de son identité, capacité, types de commande/résultat, version,
`HandlerExecutionPolicy` et `HandlerInformation`. Le descripteur certifié
est attaché à la classe et les attributs déclaratifs sont scellés contre leur
remplacement/suppression après certification.

`HandlerExecutionPolicy` porte actuellement :
- l'idempotence (`idempotent`, `deduplicated`, `non-idempotent`) ;
- une référence de politique de timeout ;
- une référence de politique de retry ;
- une référence de profil de ressources ;
- les familles de laboratoires compatibles.

`HandlerInformation` porte titre, résumé et modèles de texte par phase.
Les champs autorisés dans ces modèles sont fermés et validés ; le rendu reçoit
les attributs disponibles et laisse les champs absents vides. Les notices
structurées sont récursivement figées avant publication.

### Ce que ces attributs font — et ne font pas encore

Le catalogue `SchedulerHandlerCatalog` valide les liaisons capacité/version
et reste immuable. Son propre contrat précise toutefois qu'il s'agit d'une
vue de résolution statique destinée à une utilisation ultérieure par
Scheduler. Le Scheduler et le Dispatcher inspectés n'utilisent actuellement
ni ce catalogue, ni les références de timeout/retry/profil, ni la compatibilité
laboratoire pour décider ou borner l'exécution.

Ces champs sont donc des métadonnées déclaratives certifiées, pas encore des
mécanismes actifs d'exécution. Ils peuvent remonter des contraintes vers une
couche d'admission future et rendre les handlers plus explicites, mais ne
doivent pas être présentés comme garantissant un timeout, une reprise, une
allocation de ressources ou un filtrage laboratoire. Le comportement effectif
reste celui du Scheduler, de la PolicyEngine, de la queue et du handler
actuellement câblés.

Le chemin d'information est également distinct : `HandlerInformation`
sait rendre des textes et `HandlerLifecycleNotice` sait transporter les
attributs structurés ; cela ne signifie pas que chaque handler est déjà
enveloppé par une politique d'exécution qui exploite automatiquement ces
informations. Les publications cellulaires du sink de notices sont un
consommateur d'observation, pas une autorité de contrôle.

### Usage de `property`

Les propriétés read-only sont pertinentes lorsqu'elles exposent un état
calculé ou protègent une représentation interne : par exemple
`Scheduler.running`, `SchedulerHandler.descriptor()` (qui reste une méthode
de classe, pas une propriété), les compteurs/receipts des adaptateurs et les
statistiques du bridge. Il n'y a pas de raison de convertir mécaniquement les
champs du descripteur ou les références de politique en propriétés : ce sont
des données immuables déjà accessibles directement.

Une propriété n'apporte une valeur que si elle exprime un invariant, une
projection calculée ou une frontière read-only utile. Elle ne doit pas servir
à masquer une absence de branchement runtime, ni à transformer une métadonnée
déclarative en contrôle effectif.

### Classement A2

| Élément | Diagnostic | Nature |
|---|---|---|
| Métaclasse / descripteur | Déclaration explicite, certification et scellement | Contrat déclaratif cohérent |
| Politique d'exécution | Timeout/retry/profil/compatibilité exposés par références, sans application par Scheduler/Dispatcher | Intégration de contrôle non réalisée, à séquencer |
| Catalogue | Résolution immuable préparée pour intégration ultérieure, pas autorité runtime concurrente | Contrat de bootstrap cohérent |
| Information handler | Modèles fermés, rendu et notice structurée | Contrat de verbosité cohérent |
| Propriétés | Utiles pour état calculé/read-only ; pas de conversion systématique requise | Pas de défaut général |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.35 Pipeline des tâches R16 — intégration à l'autorité Scheduler non démontrée

### Contrats et étapes déjà présents

Le code actif contient désormais des briques typées distinctes :

1. `SchedulerTask` et ses transitions digestées ;
2. `SchedulerTaskGraph` et la promotion pure des tâches prêtes ;
3. `SchedulerTaskAdmissionPlanner`, qui calcule priorités, budgets,
   échéances et réservations proposées sans mutation ;
4. `SchedulerTaskLaunchPreparationService`, qui valide une décision admise,
   résout le handler dans `SchedulerHandlerCatalog`, construit la tentative
   et demande le commit atomique au port SQL ;
5. `SchedulerHandlerInstanceLifecycleService`, qui crée l'instance depuis
   une fabrique injectée et publie les notices CREATED/STARTED sans exécuter ;
6. `SchedulerHandlerExecutionService`, qui exécute sous deadline et
   annulation coopérative, ferme l'instance et produit une issue typée ;
7. les autorités DB-API de lancement et de clôture, qui persistent les
   transitions, réservations, résultats/échecs et libérations dans des
   transactions contrôlées ;
8. `SchedulerCanonicalBoundedCycle`, qui relit un snapshot durable, promeut,
   délègue une étape, puis relit l'état après le commit.

Les responsabilités de ces briques sont cohérentes avec un Scheduler unique :
les modèles et planners ne prennent pas les décisions d'exécution ; les ports
SQL ne choisissent pas les tâches ; le catalogue ne lance pas les handlers ;
les services d'instance et d'exécution consomment les décisions déjà prises.

### Trou d'intégration constaté

Le `Scheduler.run()` actif n'importe ni n'appelle le pipeline R16. Il continue
à traiter les événements par `PriorityQueue` puis `Dispatcher`. Le nouveau
`SchedulerCanonicalBoundedCycle` est une boucle bornée séparée, qui reçoit
un `running_probe` et un `SchedulerReadyTaskStepRunner` injectés. Ce dernier
n'est qu'un Protocol dans le module de continuation. Le test du cycle fournit
un runner factice qui réalise lui-même les transitions et la mise à jour du
store ; il ne compose pas les vrais services d'admission, de lancement,
d'instance, d'exécution et de commit SQL.

Les tests des services d'admission, d'instance et d'exécution valident chacun
leur contrat isolément. Ils ne démontrent pas à eux seuls que le Scheduler
canonique vivant les appelle dans une séquence unique, ni que le runner réel
est assemblé au bootstrap. Les adaptateurs SQL concrets existent, mais
l'existence de leurs ports et implémentations ne prouve pas leur raccordement
au chemin de dispatch courant.

Classement : **lacune d'intégration de bout en bout à confirmer/fermer**, pas
un échec fonctionnel individuel du rapport de 909 règles. La correction ne
doit pas transformer `SchedulerCanonicalBoundedCycle` en second ordonnanceur
indépendant. Il faudra soit faire invoquer le cycle borné et son runner par
l'autorité Scheduler existante, soit démontrer le point d'appel interne déjà
prévu et fournir un test de composition utilisant les vrais services avec
ports SQL injectés. La borne de cycle reste une limite coopérative, pas une
nouvelle boucle permanente ni un gestionnaire de composants.

### Registres historiques 0242–0258

Les règles 0242–0258 échouent sur des chemins documentaires actifs, alors que
les contrats et sources sont présents sous `doc/history/`. Les sources
0242/0243 restent des outils de validation/readiness INI sans chargement de
factory ni instanciation Scheduler/EventBus. Les modèles 0254/0257/0258 sont
des descriptions et aides d'attachement, pas la preuve que Scheduler instancie
déjà les six composants du registre historique.

Le registre INI 0242 et le registre descriptif 0257 ne doivent pas devenir deux
autorités d'exécution concurrentes. Le tuple
`SCHEDULER_RUNTIME_COMPONENT_SPECS` de `src/kernel/scheduler.py` est
actuellement la déclaration utilisée pour la visibilité Cell Lens ; il ne
constitue pas une factory registry ni une preuve d'instanciation. Toute
convergence future doit réutiliser une seule description canonique, sous
l'autorité Scheduler, sans ajouter un RuntimeManager.

Les formulations historiques « EventBus observation-only » de ces documents
ne définissent plus le contrat courant : EventBus transporte les messages et
états cellulaires canoniques ; les sinks, bridges et vues passifs les
consomment sans commander Scheduler. Les documents restent archivés comme
traces de phases et ne doivent pas être réactivés littéralement.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Modèle / graphe / admission | Briques typées et planification pure présentes | Contrats locaux cohérents |
| Lancement / instance / exécution | Services et autorités SQL présents, testés séparément | Composition intégrée non démontrée |
| Continuation bornée | Boucle séparée, dépend d'un runner abstrait ; test de cycle utilise un faux runner | Lacune de raccordement au Scheduler vivant |
| Registres 0242–0258 | Sources de readiness et modèles archivés ; pas d'ownership runtime démontré par ces artefacts | Dérive documentaire et historique |
| EventBus 0242–0258 | « Observation-only » est une ancienne sémantique | Vocabulaire historique à ne pas restaurer |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.36 Anciennes phases ControlFS / RouteProxy / SHM (0071–0095)

### Cause des échecs de règles

Les règles des familles baby-fork 0071–0073, ring in-process 0076–0078,
ControlProxy/RouteProxy 0079 et générations 0091–0095 lisent des documents,
manifestes et rapports sous les anciens chemins `doc/architecture/`,
`doc/manifests/` et à la racine. Les documents examinés sont présents sous
`doc/history/architecture/`. Les sources runtime restent actives.

Exemples :
- baby-fork : manifeste desired, plan dry-run et conception SHM 0073 ;
- ring : modèle 0076 et intégration frame 0078 ;
- générations : table 0091-r2, lifecycle 0092, lock 0094 et materializer 0095 ;
- topologie globale : graph ControlFS/SHM/RouteProxy et ADR-0062.

Les échecs correspondants sont des lectures de preuves historiques absentes
aux anciens emplacements, pas des erreurs de comportement dans ces modules.
Le manifeste 0091/0092/0094/0095 et les rapports de phase n'ont pas tous été
retrouvés à leurs chemins alternatifs ; ils restent à inventorier avant de
qualifier chaque assertion de portée/manifest comme purement documentaire.

### Portée réelle des implémentations

Les sources actives établissent des frontières plus limitées que le récit
d'une infrastructure SHM complète :

- `baby_fork_controlfs.py` écrit des manifestes desired et construit des
  plans ; il ne crée ni route active, ni mémoire partagée, ni daemon ;
- `routeproxy_reconciler.py` compare desired/active et retourne un plan
  dry-run ; il ne mute pas ControlFS, ne surveille pas le système de fichiers
  et n'appelle pas Scheduler ;
- `inprocess_ring_buffer.py` et `inprocess_frame_ring.py` sont des modèles
  en mémoire, sans mmap, memfd, sécurité interprocessus ou transport zéro-copy ;
- `route_generation_table.py`, `route_generation_lifecycle.py`,
  `route_generation_lock.py` et `route_generation_locked_materializer.py`
  fournissent des primitives de génération/lock/cleanup ; leurs docstrings
  excluent explicitement daemon, watcher et modification de
  `Scheduler.run()`.

Ces briques ne démontrent donc pas l'existence d'un transport SHM/memfd actif
ou d'un RouteProxy résident. Les tests de règles historiques ne doivent pas
faire passer les objectifs de phase pour des fonctionnalités livrées.

### Contradiction d'architecture à garder visible

Les graphes/ADR archivés décrivent Scheduler → ControlFS → RouteProxy passif
→ SHM Runtime, et attribuent au RouteProxy la matérialisation des routes. Ils
expriment aussi que Scheduler écrit un état desired, tandis que le RouteProxy
serait responsable d'un hot path SHM. Cette topologie est une proposition
historique de phase ; elle n'est pas l'autorité architecturale courante.

Le README courant affirme Scheduler comme autorité unique d'admission et
d'orchestration, ControlProxy comme transport autorisé mais non comme
politique/ordonnanceur, et distingue trois vues Cell Lens : messages EventBus,
références DataHandle/memfd et interactions externes observées. Il précise
qu'il ne faut pas inférer de lecteurs non observés ni prétendre à un transfert
interprocessus de descripteur memfd. Cette formulation prévaut sur les anciens
schémas de RouteProxy/SHM. Elle est compatible avec un RouteRuntimeManager
mécanique sous contrôle du Scheduler, mais pas avec l'introduction d'un daemon
autonome qui prendrait une autorité de cycle de vie ou de décision.

L'ancien vocabulaire de ControlProxy comme « ControlFS declarative surface +
RouteProxy materializer » doit donc être traité comme héritage de protocole,
pas comme permission de créer un second processus d'orchestration. Toute
réutilisation des primitives de génération devra être appelée dans un chemin
explicitement autorisé par le Scheduler et ne devra pas devenir un manager
parallèle. Le modèle ring in-process peut rester un outil de validation sans
préjuger du choix futur entre DataHandle/memfd et d'autres transports.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Baby-fork 0071–0073 | Documents archivés, code actif limité aux manifestes/plans | Dérive documentaire |
| Ring 0076–0078 | Modèles in-process uniquement, documents archivés | Dérive documentaire ; ne prouve aucun IPC |
| Route generation 0091–0095 | Primitives actives, documents/manifestes de phase archivés | Dérive documentaire ; raccord runtime à vérifier séparément |
| Graph/ADR ControlFS–RouteProxy | Modèle historique de daemon passif et hot path SHM | Architecture historique non normative |
| Transport SHM/memfd | Aucun des modules inspectés ne matérialise un transport interprocessus réel | Fonctionnalité non démontrée, pas un échec des tests de modèle |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.37 Route handler pipeline isolé 0179–0203 — preuves de smoke, pas intégration Scheduler

### Règles documentaires 0180–0203

Les règles des phases 0180–0203 relisent les contrats, règles et manifestes
sous `doc/architecture/`, `doc/code-rules/` et `doc/manifests/`. Les
contrats 0180, 0181, 0189, 0196 et 0197 ont été retrouvés sous
`doc/history/architecture/`. Les tests sont donc affectés par la migration
documentaire, indépendamment de leurs assertions sur les outils actifs.

Les sources 0180–0188 séparent correctement :
- audit de queue autorisée ;
- inventaire AST des surfaces existantes ;
- plan de handoff ;
- résolution des surfaces ;
- construction de commande ;
- plan d'exécution isolé ;
- smoke handler isolé ;
- readback isolé.

Les outils de planification n'importent pas les handlers runtime. Le smoke
0187, lui, appelle réellement `handle_scheduler_route_command`, mais
uniquement avec une racine runtime isolée et sans instancier Scheduler ni
EventBus. Le pipeline 0189 compose les étapes existantes et demeure un smoke
local isolé.

### Bloc B et Bloc C : exécution contrôlée, toujours hors Scheduler.run

Le tool 0199 exécute le pipeline 0189 par `subprocess.run`, avec
`policy_decision_id`, racine de runtime et racine isolée explicitement
fournis. Il vérifie que les frames restent dans la racine isolée et que les
flags `scheduler_modified`, `controlproxy_frames_written` et
`network_used` restent faux. Ce subprocess est une composition ponctuelle
d'outils de développement, pas un service résident ni une seconde autorité
d'orchestration de MissiPy.

Le Bloc C 0201 audite les surfaces Scheduler existantes ; 0202 produit un
plan de hook ; 0203 réutilise le pipeline isolé pour un smoke contrôlé. Les
contrats et le code 0203 disent explicitement qu'il ne lance pas
`Scheduler.run()`, ne le modifie pas, ne crée pas Scheduler/EventBus et
écrit uniquement dans la racine isolée. L'exécution du handler n'est donc pas
une preuve que le Scheduler canonique vivant a dispatché le travail.

Les artefacts de phases retrouvés décrivent 0197 comme clôture du Bloc A,
0198 comme plan du Bloc B, 0199 comme exécution isolée du Bloc B, 0200 comme
acceptation post-exécution, puis 0201–0203 comme audit/plan/smoke du Bloc C.
Ils ne démontrent pas à eux seuls la fermeture de l'intégration production.
Le rapport A2 identifie donc une limite de portée, pas un échec du smoke :
**le chemin route handler/RouteProxy est exercé de manière isolée, mais son
raccord au dispatch canonique Scheduler.run reste à démontrer**.

### Compatibilité avec l'architecture actuelle

Ces phases gardent Scheduler/policy/zone comme autorités et interdisent au
RouteProxy de décider de la sécurité. Elles ne doivent cependant pas être
interprétées comme autorisant un daemon RouteProxy ou une nouvelle boucle
d'orchestration. La composition isolée reste un outil de validation ; toute
intégration ultérieure doit passer par le Scheduler existant et réutiliser ses
contrats EventBus/handler, sans créer un autre Scheduler, Dispatcher ou bus.

Le fait que 0199 utilise `subprocess.run` est acceptable pour cette commande
de smoke explicitement bornée. Cela ne doit pas migrer dans le chemin
d'exécution applicatif. Les étapes 0201–0203 gardent cette distinction
explicite.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| Règles 0180–0203 | Contrats/règles/manifestes attendus sous les anciens chemins, contrats retrouvés archivés | Dérive documentaire |
| 0180–0186 | Audit, AST, résolution, planification et construction de commande | Outils de préparation uniquement |
| 0187–0189 | Handler appelé et pipeline exécuté sous racine isolée, sans Scheduler/EventBus | Smoke isolé valide, pas intégration production |
| 0199 | Composition ponctuelle via subprocess, politique et racines explicites | Orchestration de CLI bornée, pas autorité runtime |
| 0201–0203 | Audit/plan/smoke de hook sans exécuter ni modifier Scheduler.run | Intégration Scheduler non livrée/démontrée |
| RouteProxy | Writes isolés et readback, sans ControlProxy frame | Prototype data-plane, pas service permanent |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.38 Projection SQL/Qdrant et prototype de recall 0210–0218

### Règles documentaires 0210–0218

Les règles Bloc F/G/H relisent les contrats, règles et manifestes de phase
sous les anciens chemins `doc/architecture/`, `doc/code-rules/` et
`doc/manifests/`. Les documents d'architecture 0210–0218 consultés sont
présents sous `doc/history/architecture/`. Les outils de readiness, plan,
audit et acceptation restent présents sous `tools/`.

Les phases 0210–0212 auditent, planifient et acceptent le contrat SQL/Qdrant
sans écrire les backends. Les phases 0213–0215 auditent, planifient et
acceptent le contrat de recall/rehydratation sans exécuter de recall Qdrant
réel ni lire SQL. Elles produisent des preuves de préparation et des artefacts
contrôlés, pas un chemin opérationnel live.

### Limites précises du prototype 0218

0218 est bien une exécution réelle sur des services locaux, mais le code
inspecté ne correspond pas au chemin canonique E5/PostgreSQL du projet :

- l'autorité SQL de ce prototype est un fichier SQLite local, créé par
  `sqlite3.connect` avec une table `prototype_records`, pas le store
  PostgreSQL partagé ;
- le vecteur est produit par `_deterministic_vector(sql_ref, dimension)`,
  dérivé d'un hash SHA-256, avec dimension par défaut égale à 4 ; ce n'est pas
  un embedding E5, ni une inférence OpenVINO ;
- Qdrant est appelé directement par HTTP local via `urllib.request`, avec
  création/recréation de collection, upsert et query ; le code ne passe pas
  par le Qdrant client executor / effect gate courant ;
- le résultat fournit `payload.sql_ref`, puis le prototype relit la ligne
  SQLite et écrit un artefact de réponse ;
- le script indique explicitement qu'il n'importe pas les handlers runtime,
  n'instancie pas EventBus et n'exécute ni ne modifie `Scheduler.run()`.

Le test de succès 0218 prouve donc une boucle locale déterministe
SQLite → Qdrant → `sql_ref` → SQLite, sous les limites du prototype. Il ne
prouve ni la recherche sémantique E5 384-D, ni la persistance PostgreSQL
autoritaire, ni l'intégration au Scheduler vivant. La dimension configurable
ne change pas cette conclusion : le générateur reste déterministe et dérivé
du hash.

### Mise en perspective avec les composants ultérieurs

Les travaux plus récents fournissent des contrats distincts pour PostgreSQL,
E5/OpenVINO 384-D, projection Qdrant contrôlée et recherche hybride avec
réhydratation SQL. Ils doivent être évalués comme le chemin courant et ne
doivent pas être remplacés par la boucle SQLite/4-D de démonstration. La
présence du prototype 0218 ne permet pas de déclarer la chaîne live courante
terminée ; inversement, son périmètre volontairement local ne constitue pas
un défaut si on le garde comme preuve de concept historique.

Le pipeline actuel doit être validé par ses propres ports/adaptateurs et par
une composition contrôlée utilisant l'autorité PostgreSQL, le même espace
vectoriel E5 pour query/passage, Qdrant sous effect gate, et le Scheduler
existant. Les lacunes déjà relevées sur l'adaptateur Qdrant hybride concret
et le raccord du pipeline R16 restent ouvertes.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| 0210–0212 | Readiness/plan/acceptation sans IO SQL/Qdrant | Preuve de contrat |
| 0213–0215 | Audit/plan/acceptation sans recall live | Preuve de préparation |
| 0216–0217 | Readiness et plan d'un prototype local | Préparation de prototype |
| 0218 | SQLite + vecteur hash 4-D + Qdrant HTTP localhost, sans Scheduler.run | Prototype réel mais non canonique |
| Chemin courant | PostgreSQL + E5 384-D + Qdrant contrôlé + réhydratation SQL + Scheduler | Intégration de production à démontrer par composition |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.39 Croissance de capacités spécialistes via Projects 0285–0286 — fermeture logicielle et déploiement

### Proposition, décision et persistance

Les contrats 0285 séparent correctement la proposition de croissance, la
révision portable, la décision opérateur et la sélection d'une révision
approuvée par le chemin Scheduler/Dispatcher existant. Une proposition ou une
révision ne vaut pas autorisation. La projection d'observation publie des
faits sur l'EventBus existant sans sélectionner ni exécuter le spécialiste.

La limite de persistance reste ouverte : les ports d'historique de croissance
sont définis, mais l'adaptateur fourni est mémoire/test. Un `sql_ref` ou un
`history_ref` n'établit pas à lui seul que l'entrée est effectivement
persistée dans PostgreSQL. Il faut relier cette histoire au store SQL partagé
sous contrôle du Scheduler avant de présenter l'évolution de capacité comme
durable.

### Workflow GitHub Projects 0286

La séquence r2–r8 est cohérente dans ses frontières :
- r2 projette les données de revue sans faire de GitHub l'autorité ;
- r3 normalise le formulaire de demande, sans approbation ;
- r4 décrit les champs et vues ProjectV2 ;
- r5 prépare un plan immuable, digesté, idempotent et collision-guarded ;
- r6 délègue les effets à un port GitHub injecté, exige une décision
  opérateur `approve` et la confirmation du digest exact ;
- r7 effectue une lecture ProjectV2/Issue query-only ;
- r8 corrèle le plan, le résultat d'exécution et la preuve de lecture.

Le code r6 ne crée pas son propre client HTTP. Le code r7 n'effectue aucune
mutation. Le smoke r8 est pur : il consomme trois artefacts déjà fournis et
ne contacte ni GitHub, ni SQL, ni Qdrant, ni Scheduler/EventBus. Il distingue
explicitement `local_contract_closed` et `deployment_closed`. La clôture
logicielle r8 ne prouve un déploiement réel que si la preuve r7 est en mode
`live_query_only`, indique une lecture distante effectuée et établit
`deployment_ready=true`.

Le rapport r8 dit explicitement que l'installation `newicody/projects` n'a
pas été modifiée. Les tests qui exigent que `INSTALLATION.md` porte une
version r5, r6, r7 ou r8 confondent l'avancement des contrats de code avec un
changement de bundle déployé. Le guide reste à r4 parce que les phases
ultérieures ont réutilisé les surfaces existantes sans modifier formulaire,
workflow, champs/vues, variables, secrets ou fichiers d'installation. Ce
choix est documenté et ne doit pas être « corrigé » par une mise à jour
cosmétique du guide.

Le champ `qdrant_authoritative` vaut explicitement `false` dans les
résultats r5–r8 ; il s'agit d'un marqueur négatif de frontière, pas d'une
revendication d'autorité Qdrant. La propriété de l'autorité durable reste SQL.

### SQLContextStore 0116–0152 — cible PostgreSQL versus smoke local

`DbApiSqlContextStore` est une membrane DB-API sur connexion injectée et
peut recevoir une connexion PostgreSQL externe. Le module importe aussi
`sqlite3` pour sa commodité `SQLiteSqlContextStore`, destinée aux tests et
dry-runs. `PostgresSqlContextStoreTarget` décrit la cible PostgreSQL
(`fast_pool`, répertoire de données et sauvegardes `data_pool)), mais ne
crée ni driver, ni connexion, ni factory de production.

Les outils 0151–0152 exécutent réellement une écriture et une relecture, mais
leur connexion est SQLite. Le chemin `--db-path` → `AUTODOC_SQL_CONTEXT_DB`
→ `.var/local/sql_context_store.sqlite3` ne devient pas PostgreSQL par le
seul fait que le contrat DB-API accepte un autre pilote. Le smoke démontre la
persistance locale à travers le store commun, pas le branchement à
l'instance PostgreSQL active.

Le `SQLContextHydrator` 0117 reste correctement read-only et consomme un
store injecté. Son DOT historique exprime une cible PostgreSQL et un futur
chemin OpenVINO/Qdrant, mais les lignes pointillées et le graphe ne prouvent
pas que ces adaptateurs soient déjà assemblés. Le code de l'hydrateur ne
charge pas de driver ni ne crée Scheduler/EventBus.

Classement : la frontière DB-API réutilisable est présente ; le chemin
PostgreSQL réel du `SQLContextStore` générique n'est pas démontré par les
smokes 0151–0152. Il ne faut ni remplacer le store par un second moteur, ni
déclarer PostgreSQL intégré sur la seule base de `PostgresSqlContextStoreTarget`.
Il faut identifier et tester la factory/connexion PostgreSQL canonique ou
documenter explicitement l'adaptateur manquant. Les liaisons Love déjà
auditées constituent un chemin SQL distinct et ne prouvent pas
automatiquement le branchement de ce store contextuel.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| 0285 croissance spécialiste | Proposition/révision/décision séparées ; historique durable fourni en mémoire | Adaptateur PostgreSQL manquant |
| 0286 r2–r5 | Projection et plan digesté non autoritaires | Contrats locaux cohérents |
| 0286 r6 | Mutation seulement via port injecté, décision opérateur et digest exact | Effet borné, autorité externe réutilisée |
| 0286 r7 | Readback distant query-only | Preuve de lecture, pas mutation |
| 0286 r8 | Corrélation locale pure ; déploiement seulement avec preuve live r7 | Clôture logicielle distincte du déploiement |
| INSTALLATION.md | Version r4 inchangée par décision explicite ; r5–r8 n'ajoutent pas de surface bundle | Assertions de cumul obsolètes |
| SQLContextStore 0116–0152 | DB-API injectable ; smokes réels mais SQLite ; cible PostgreSQL descriptive | Raccord PostgreSQL non démontré |
| SQLContextHydrator 0117 | Lecture bornée sur store injecté | Contrat read-only cohérent |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.40 Plans vectoriels 0126–0136 et population synthétique — contrats de plan, pas runtime

### Plans 0126–0128

Les modules actifs `vector_contract_indexing_plan.py`,
`vector_collection_registry.py` et `vector_indexing_job_plan.py` sont des
contrats purs. Ils décrivent les rôles de collections, le routage de points,
les jobs d'embedding/projection et les commandes que Scheduler pourrait
admettre. Ils n'importent pas les clients OpenVINO/Qdrant, ne créent pas
Scheduler/Dispatcher/PolicyEngine et n'effectuent aucune E/S. La registry
0127 n'est pas une autorité d'exécution concurrente : elle décrit une
réconciliation à effectuer plus tard par un adaptateur.

Le modèle « une instance Qdrant, plusieurs collections orientées rôles » est
cohérent avec Qdrant comme projection/rappel et SQL comme autorité. Les rôles
context_chunks, contracts, specialist_outputs, deliberation_signals et
synthesis_candidates sont des catégories de projection, pas cinq autorités
ni cinq bases par spécialiste.

La phrase 0128 « route /dev/shm remains the multitask data-plane interface
and future grid seam » est une hypothèse historique de transport portée par
un plan déclaratif. Elle ne démontre aucun transport actif. Elle ne doit pas
être interprétée comme une exigence de revenir à un ring /dev/shm : la
direction actuelle privilégie memfd pour les gros blocs aux entrées/sorties
du Scheduler, sans l'imposer au transport ordinaire interne. Le chemin memfd
réel reste à évaluer dans son propre contrat/runtime ; les plans 0126–0128 ne
le mettent pas en œuvre.

### Intégration OpenVINO 0135

La phase 0135 relie par test le `VectorEmbeddingJob` à la membrane existante
`OpenVINOEmbeddingText` / `build_embedding_vector`. Le test ne crée pas
d'adaptateur OpenVINO parallèle et n'importe pas le runtime OpenVINO. Le
module `openvino_embedding_adapter.py` consomme un executor injecté et
valide les vecteurs ; l'import du runtime réel reste isolé dans
`openvino_runtime.py`.

Cette preuve établit la compatibilité des contrats embedding, pas un job
d'indexation automatiquement dispatché par Scheduler, ni une projection
Qdrant déjà exécutée. Le code de règle et les manifestes des phases sont
archivés ; les tests qui les cherchent dans `doc/architecture/`,
`doc/code-rules/` ou `doc/manifests/` reflètent l'ancienne arborescence.

### Plan global historique 0058 / MVTC / context

Le document `UPDATED_GLOBAL_ARCHITECTURE_PLAN_AFTER_CONTEXT_QDRANT_MVTC`
et ses exemples sont archivés sous `doc/history/architecture/`. Ils
contiennent des concepts encore utiles (pas de raccourci event→action,
validation de commandes typées, Qdrant non autoritaire, MVTC comme moteur de
variation de contexte), mais leur schéma d'EventBus comme flux d'observation
vers VolumeFilter/Recorder/Journal ne définit plus le transport courant.
EventBus transporte maintenant les états et messages cellulaires canoniques ;
les vues et projections passives consomment ce flux sans devenir autorités.

Le manifeste 11.2 R2 indique explicitement « Runtime changes: None ». Les
fichiers décrivent une proposition et une feuille de route, pas un runtime
installé. Les marqueurs sur `TaskContext`, `ContextGate`, MVTC et
`LanguageModelWorker` ne doivent pas être réintroduits comme dépendances
obligatoires de l'architecture actuelle sans décision explicite.

### Population cellulaire synthétique

`cell_snapshot_synthetic.py` génère de façon déterministe des
`CellSnapshot` au format `missipy.cell.v1`. Le générateur et son CLI
n'importent ni VisPy, ni Scheduler, ni EventBus, et écrivent un journal
JSONL de démonstration. Le contrat archivé le décrit explicitement comme
source remplaçable avant le consommateur réel du bus. Il reste adapté aux
tests, démos et validations de rendu, mais ne doit jamais être confondu avec
une publication cellulaire réelle ni devenir une seconde source d'autorité.

### Classement A2

| Famille | Diagnostic | Nature |
|---|---|---|
| 0126–0128 | Plans purs, registry de rôles et jobs descriptifs | Contrats déclaratifs, pas runtime |
| Qdrant | Une instance, collections par rôle ; SQL reste autorité | Frontière cohérente |
| /dev/shm 0128 | Futur seam décrit, aucune matérialisation démontrée | Hypothèse historique, à ne pas confondre avec memfd |
| 0135 OpenVINO | Compatibilité par test avec membrane E5/OpenVINO injectée | Intégration contractuelle, pas dispatch automatique |
| Plan global MVTC | Artefacts archivés, manifeste sans runtime change ; EventBus décrit selon ancienne sémantique | Dérive documentaire et sémantique historique |
| Population synthétique | Générateur déterministe JSONL, sans bus ni renderer | Fixture/demo remplaçable |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.41 Priorité Scheduler et handshakes RouteProxy 0085–0086 / 0105 / 0131–0133

### Invariants encore valides de 0105

La séparation `PolicyEngine` avant la queue, `PriorityQueue` comme ordre
déterministe, `Scheduler.run()` comme boucle et `Dispatcher` comme
résolution EventType→Handler reste cohérente. `RouteRuntimeManager` reste
une façade mécanique de matérialisation/locks/générations et ne doit pas
calculer la priorité globale ni décider de la politique de sécurité.

En revanche, la phrase historique « EventBus is observation only » dans
0105, son graphe DOT et les documents 0131/0133 n'est plus normative.
EventBus transporte maintenant les messages/états cellulaires canoniques ;
les faits d'observation et projections passives sont des consommateurs du
même flux. Les tests qui exigent littéralement « EventBus observation only »
ou « event_bus_observation_only » codent une ancienne sémantique et doivent
être réévalués, pas rétablis dans le runtime.

### Handshake 0085 et adaptateur 0086

`prepare_route_for_scheduler()` appelle explicitement
`tick_controlproxy()`, vérifie l'activation de route, puis acquiert/active
un lease. `handle_scheduler_route_request()` valide la demande déjà
autorisée et délègue au handshake. Ces fonctions sont synchrones et bornées :
elles ne créent pas de daemon, watcher, service OpenRC ou boucle Scheduler.
Ce caractère non résident reste un bon invariant.

Le point de vigilance est la publication historique : les deux fonctions
exposent `publish_bus=True` par défaut et le handshake appelle le pump avec
cette valeur. Le chemin historique peut donc produire les journaux
`event.bus.jsonl` / `context.bus.jsonl` via les anciens types de message,
en parallèle du transport EventBus canonique si ce chemin est réutilisé sans
précaution. Le nouvel adaptateur Scheduler/ControlProxy audité désactive
explicitement cette publication avec `publish_bus=False`. La valeur par
défaut historique ne doit pas être confondue avec le comportement du chemin
canonique ni être réintroduite dans une composition active sans décision.

### Handler 0131–0133 et transport

`SchedulerRouteHandler` consomme une commande déjà formée, demande un
writer permit à `RouteProxyRuntime`, puis écrit des frames sous une racine
de fichiers. La politique par défaut de ce runtime cible
`/dev/shm/autodoc/routes`. Le handler ne crée pas Scheduler/Dispatcher,
n'applique pas la politique globale et ne devient pas un service résident.
Le manifeste 0133 exclut explicitement toute modification de
`Scheduler.run()`.

Les smokes isolés 0187–0203 exécutent ce handler dans une racine de test ; ils
ne prouvent pas que le Scheduler canonique vivant l'appelle. Le handler
utilise une interface de frames fichier/chemin sous `/dev/shm`, pas une
transmission de descripteur memfd. Il ne faut donc pas le présenter comme
l'implémentation du chemin memfd souhaité pour les gros blocs aux frontières
du Scheduler. Ce transport fichier peut rester une primitive historique ou
un chemin de test tant que son rôle opérationnel n'est pas décidé.

### Classement A2

| Élément | Diagnostic | Nature |
|---|---|---|
| Priorité/admission 0105 | Queue, PolicyEngine, Dispatcher et Scheduler correctement séparés | Invariant encore valide |
| EventBus 0105/0131/0133 | « Observation-only » contredit le transport cellulaire canonique actuel | Sémantique historique obsolète |
| Handshake 0085 | Pump + route active + lease, sans daemon ni boucle résidente | Primitive synchrone valide |
| Adaptateur 0086 | Demande déjà autorisée, réponse typée ; publication legacy par défaut activable | Risque de double publication hors chemin canonique |
| Handler 0131–0133 | Writer permit et frames sous racine `/dev/shm`, sans Scheduler.run | Primitive locale/isolée, intégration live non démontrée |
| memfd | Aucun passage de FD démontré par ces modules | Fonctionnalité distincte encore à intégrer/valider |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.42 Vector indexing result frame 0143–0144 — backend réel sous CLI, pas job Scheduler live

Le smoke `tools/run_scheduler_vector_indexing_smoke.py` est une composition
opérationnelle locale plus avancée que les plans 0126–0128 : il écrit une
demande via `scheduler_route_handler_minimal` et
`RouteProxyRuntime`, appelle le smoke local strict qui utilise le chemin
E5/OpenVINO et Qdrant, puis écrit un frame de résultat par le handler existant.
Le chemin de démonstration utilise un subprocess/outil opérateur et une racine
de routes dédiée ; le frame contient notamment `sql_ref`, `point_id`,
`qdrant_rest_id`, le vecteur et le statut.

Cette preuve est utile : elle démontre un aller-retour local de requête et de
résultat, avec un backend embedding/projection réel lorsque le smoke strict
est activé. Elle ne démontre toutefois pas un job lancé par
`Scheduler.run()`. Le contrat 0144 dit explicitement que Scheduler.run n'est
pas modifié et que le frame reste un artefact opérateur/smoke jusqu'à son
raccord à un contrat durable de job/résultat.

Il faut donc conserver trois niveaux distincts :
1. plan d'indexation déclaratif 0126–0128 ;
2. smoke CLI 0143–0144, avec backend réel mais déclenché hors boucle Scheduler ;
3. futur job/résultat durable admis et orchestré par Scheduler, non démontré
   par ces artefacts.

Le test de règle 0144 échoue sur les chemins documentaires archivés
(`doc/history/architecture/`, `doc/history/code-rules/`,
`doc/history/manifests/`) ; les frontières décrites restent pertinentes.
Aucun worker de résultat ni orchestrateur vectoriel parallèle ne doit être
ajouté pour combler l'absence de raccord.

Classement A2 : contrat et smoke local cohérents ; **intégration au Scheduler
vivant et persistance durable du résultat restent non démontrées**. Cette
lacune est cohérente avec les constats précédents sur le pipeline R16, le
Qdrant hybride et le chemin PostgreSQL du SQLContextStore.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.43 Qdrant real closed-loop 0283 — E5/Qdrant réels, autorité SQLite de smoke

Le smoke `tools/run_qdrant_real_closed_loop_smoke_0283.py` est une vraie
exécution locale lorsque `--execute` est fourni avec les autorisations :
il utilise l'embedding OpenVINO/E5 multilingue en 384 dimensions, le client
Qdrant existant sous `QdrantClientEffectGate`, le transport data gRPC strict,
la projection et le rappel Qdrant, puis réhydrate par `sql_ref`. Les
contrats 0283 réutilisent le builder/executor Qdrant existant et l'enveloppe
de scope SQL ; ils n'ajoutent pas de client ou de transport parallèle.

La portée SQL doit toutefois être décrite précisément. Le chemin par défaut
`_open_smoke_sql_session()` ouvre
`qdrant_real_closed_loop_0283.sqlite3` avec `sqlite3.connect`, crée le
schéma `DbApiSqlContextStore`, insère le fixture puis le relit. Le scope
Qdrant est dérivé par `derive_sqlite_authority_scope` et encode
`store_kind="sqlite"`. Ainsi, « real SQL authority » dans le rapport 0283
signifie une vraie autorité SQL locale pour ce smoke, pas la base PostgreSQL
active de production. L'embedding E5 et les opérations Qdrant sont réels ;
la persistance/rehydratation SQL est réelle mais SQLite.

Les gates sont explicites : `--execute`, `--authorize-smoke`,
`--authorize-persistent-smoke-point`, un `policy_decision_id`, le modèle
local existant et une dimension 384. Le point Qdrant n'est pas supprimé
automatiquement ; l'outil expose le besoin de nettoyage et demande une
reconnaissance spécifique du caractère persistant. Il ne crée ni collection,
ni Scheduler, ni EventBus, ni transport SHM/MMIO. Ce smoke ne démontre donc
pas le branchement PostgreSQL, l'admission/dispatch par Scheduler, ni le
chemin memfd.

La readiness 0283 peut faire un probe live read-only de collection via
`get_collection`, mais les phases de configuration/factory restent
déclaratives et n'effectuent pas de projection/recherche. Le smoke r8 est la
preuve d'exécution locale bornée ; ses artefacts documentaires sont archivés
sous `doc/history/`, ce qui explique les lectures aux anciens chemins actifs.

Classement A2 : **boucle E5 384-D + Qdrant projection/rappel + réhydratation
SQLite réellement exercée sous gate ; PostgreSQL production et intégration
Scheduler restent à démontrer**. Ce diagnostic ne dévalue pas le smoke :
il précise sa portée et évite de confondre SQL local avec l'autorité
PostgreSQL de production.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.44 Artifact intake 0146 et runner dynamique 0147

Le contrat `src/context/artifact_intake_contract.py` est une enveloppe typée
pure : références d'artefact/SQL/job, type de texte, collection, dimension,
chemins et texte. Il valide les préfixes et les valeurs autorisées, normalise
le préfixe E5 query/passage et ne crée ni client, ni Scheduler, ni route.
Le runner `tools/run_local_artifact_vector_indexing_runner.py` a depuis
évolué pour dériver des références dynamiques via
`src/context/artifact_route_refs.py` et réutiliser le smoke existant.
Le test de règle 0146 exige encore dans ce runner des marqueurs de l'étape
0146 (par exemple l'absence de dérivation dynamique et les références
statiques) alors que le code annonce explicitement la transition 0147.
Cette partie de l'échec est une assertion cumulative devenue obsolète, pas
une régression du contrat 0146. Les documents 0146 sont conservés sous
`doc/history/architecture/`, pas dans l'ancien chemin actif
`doc/architecture/`.

Classement : **contrat pur valide ; test runner 0146 à réviser comme test
historique de phase ; chemins documentaires archivés**. Cela ne démontre
toujours pas un job d'indexation durable admis par le Scheduler vivant :
le runner reste une surface opérateur qui appelle la chaîne smoke existante.

## 5.45 Intake GitHub via context.bus 0178 — chemin historique, non preuve du bus canonique

Le module 0178 lit des lignes JSONL et les valide avec
`runtime.shm_runtime_schema.ContextBusMessage`, puis filtre strictement le
topic `github.artifact_dataset.context` et le schéma
`missipy.github_artifact.dataset_context.v1`. Il construit ensuite un plan
d'intake via le builder 0177. Il ne crée pas EventBus, n'appelle pas le
handler de route et ne modifie pas Scheduler.run ; le script associé est un
lecteur local/opérateur, sans client réseau.

La nuance importante est que le contrat 0178 nomme `context.bus.jsonl` comme
source opérationnelle. Ce fichier et `ContextBusMessage` appartiennent au
chemin historique SHM/context-bus, pas à une preuve d'abonnement ou de
publication sur l'EventBus cellulaire canonique actuel. Le lecteur ne raccorde
pas lui-même les faits à Scheduler : il produit des plans d'intake, dont
l'autorisation et l'exécution doivent rester sous l'autorité Scheduler/policy.
Ne pas restaurer une seconde autorité de bus ni assimiler ce JSONL à
l'EventBus canonique. Les docs et règles 0178 sont archivés sous
`doc/history/architecture/` ; les assertions de chemins actifs expliquent
les échecs correspondants.

Classement : **lecteur typé et borné valide dans son contexte historique ;
raccord au transport cellulaire canonique et à l'admission Scheduler non
démontré**. Le devenir opérationnel de cette voie historique reste à décider
dans le plan global de correction.

## 5.46 Export de graphe contextuel 0122 — export passif

`src/context/context_graph_export.py` construit un snapshot depuis un
`GitHubProjectScenarioPacket` et le rend en DOT. Le contrat exclut
explicitement watcher, service, EventBus, clients SQL/Qdrant/OpenVINO,
Scheduler, Dispatcher, PolicyEngine et bibliothèques de rendu importées dans
le module. C'est un export documentaire passif, pas une vue live de l'état
cellulaire ni un observateur de l'EventBus. La séparation SQL autorité durable
/ Qdrant projection et la place de Scheduler comme orchestrateur restent
compatibles avec les invariants actuels ; la mention historique d'absence
d'observation live décrit seulement cet export local.

Les documents 0122 et le DOT référencé sont archivés sous
`doc/history/architecture/` et `doc/history/docs/`. Les échecs sur
`doc/architecture/` et `doc/docs/architecture/` sont donc des références
de test non migrées. Le contrôle AST du module est une vraie vérification
source indépendante de ces chemins ; elle doit rester évaluée séparément.

Classement : **export passif cohérent ; dérive de chemins documentaires pour
les assertions de présence**. Ne pas transformer cet export en observateur
ou en service.

## 5.47 Rappel contextuel 0213–0214 — audit et plan, sans exécution

Les outils 0213 et 0214 sont strictement des étapes de lecture/planification.
0213 lit l'acceptation contrôlée du bloc précédent, inventorie les surfaces
context/query, rappel Qdrant, réhydratation SQL par `sql_ref` et artefact
résultat ; il ne fait ni requête Qdrant, ni lecture SQL, ni écriture, ni
exécution Scheduler. 0214 relit cet audit, sélectionne les surfaces et
produit un plan ; ses indicateurs d'autorisation d'exécution restent faux.
Aucun des deux ne crée un backend ou une voie d'inférence parallèle.

Les contrats, règles et manifestes attendus sous `doc/architecture/`,
`doc/code-rules/` et `doc/manifests/` sont archivés sous
`doc/history/`. Les échecs documentaires de 0213–0214 relèvent donc des
anciens chemins, pas d'une preuve que l'audit ou le plan exécutent le rappel.
Il reste toutefois à distinguer clairement ces plans des intégrations
d'exécution postérieures : leur existence ne prouve ni rappel hybride live,
ni réhydratation PostgreSQL de production, ni orchestration par Scheduler.

Classement : **audit et plan purs, cohérents avec la séparation SQL/Qdrant ;
échecs de chemins archivés ; exécution réelle à prouver par les phases
d'acceptation ultérieures**.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.48 Échecs context/observability : séparation cellule, transport et rendu

Les six échecs context/observability autour du Cell Lens et des cellules Love
ne forment pas une seule régression. L'inspection des traces du rapport
distingue les cas suivants.

### Identité et cycle de vie des producteurs matériels

`LinuxHardwareCollector.to_cell_states()` construit un identifiant de
composant qualifié par hôte (`<COMPONENT_ID>:<host>`). Le test attend
l'identifiant de classe non qualifié à l'identique. La qualification par hôte
est cohérente avec l'identité de ressources matérielles multi-hôtes ; le test
doit vérifier le préfixe et l'association à `host_ref`, pas supprimer cette
distinction sans décision.

Le test de cycle de vie des producteurs appelle Scheduler avec
`operational_interval`, paramètre absent de la signature actuelle : échec
immédiat de construction. Au-delà de cette incompatibilité de fixture, les
deux producteurs exposent bien `start(event_bus, interval_seconds)` et
`stop()`, mais Scheduler ne les démarre/arrête pas. Son contrat courant
indique explicitement qu'aucun producteur périodique n'est lancé au démarrage.
Le test exprime donc une décision d'architecture encore non validée, pas un
simple correctif de signature.

Un défaut de couche est confirmé indépendamment : `kernel.scheduler`
importe directement `observability.telemetry.KernelTelemetry` et en crée
l'instance par défaut, alors que le port `TelemetryRecorder` et
`NullTelemetry` existent déjà. KernelTelemetry est aussi un producteur
cellulaire, ce qui lie artificiellement l'implémentation observabilité au
noyau. Il faut traiter cette dépendance avec la décision de propriété du
cycle de vie des producteurs, sans ajouter un gestionnaire parallèle.

### Cell Lens : observation des cellules et journal de transport

Le bridge 0284 s'abonne à l'ensemble de l'EventBus. Il écrit un
`CellTransportEvent` pour les événements opérationnels, mais exclut
volontairement les publications dont le payload est un `CellState` :
une cellule d'état décrit un composant, elle ne matérialise pas à elle seule
une arête de transport. Les tests 0289/composition attendent pourtant un
`cell-transport.jsonl` rempli uniquement à partir d'émissions d'états
cellulaires ; dans ce scénario aucun événement non-cellulaire n'est publié,
donc le fichier peut ne pas être créé. Cette attente contredit la séparation
entre population de cellules et flux de messages. Les véritables échanges
CELL_MESSAGE adressés doivent alimenter le journal de transport ; les
publications d'état restent dans `cells.jsonl`.

La composition installée expose actuellement deux objets distincts dans
`passive_observers` : le bridge EventBus→journaux et l'observateur Linux
qui collecte les snapshots matériel/processus. Le test exige encore une
longueur égale à un. C'est une assertion de cardinalité devenue obsolète
après séparation des responsabilités ; elle ne prouve pas à elle seule une
double collecte. Il faut néanmoins vérifier le démarrage/arrêt coordonné et
éviter que le collecteur matériel soit interrogé simultanément par deux
boucles périodiques.

### Métadonnées de groupes et CellState des composants

Trois tests attendent `activity.cell_lens.zone_id` dans les CellState des
handlers, de l'adaptateur E5 et de la projection Qdrant. Les sources publient
un `component_name` descriptif, tandis que
`visualization.cell_lens_layout._semantic_group()` calcule le groupe à la
projection à partir de `activity_type`, `source_class` et de l'identité
du composant. Le `zone_id` rendu est donc un résultat de classement de vue,
pas nécessairement une donnée d'autorité que chaque producteur doit dupliquer.
Les attentes exactes des tests doivent être alignées sur le contrat de
projection actuel : conserver un graphe unique et les trois groupes dérivés
(Scheduler, applications, matériel), sans réintroduire des zones codées
localement dans chaque producteur. Vérifier toutefois que les familles
inférence et projection restent classables de façon déterministe.

### Portée des constats

| Échec | Diagnostic statique/trace | Classement |
|---|---|---|
| Hardware component ID | Identité qualifiée par hôte vs attente non qualifiée | Test trop strict à réviser |
| Scheduler producteurs | Paramètre obsolète ; start/stop non possédés par Scheduler | Décision de cycle de vie + test désynchronisé |
| Scheduler import KernelTelemetry | Dépendance directe observability dans le noyau | Défaut de frontière confirmé |
| Cell Lens 0289 transport journal | CellState exclu du journal de transport par conception | Attente de test contradictoire |
| Composition passive_observers | Bridge + observateur Linux, deux responsabilités | Assertion de cardinalité obsolète ; cycle à vérifier |
| Handler/E5/Qdrant zone_id | Groupe calculé par la vue, absent du payload source | Contrat test/producteur à réaligner |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.49 Cell Lens VisPy — géométrie confirmée, contrats historiques et import non résolu

L'audit des 14 échecs de visualisation (7 outils + 7 tests
`tests/visualization`) distingue trois défauts de code, plusieurs attentes
historiques et un problème d'import qui masque une partie des vérifications.

### Défauts de géométrie confirmés

1. `_transport_component_positions()` crée un ancrage synthétique pour tout
   endpoint absent des cellules observées. `_transport_geometry()` retrouve
   ensuite cet ancrage comme destination et trace un tunnel vers un composant
   qui n'existe pas dans la population observée. Le comportement contredit le
   commentaire et le test : destination inconnue = impulsion à l'origine,
   sans nœud ni tunnel inventé.
2. `_process_satellite_geometry()` appelle `_unit_hash()`, absent du module
   VisPy et non importé. Le helper existe dans
   `visualization.cell_lens_layout`. C'est un NameError confirmé dès qu'un
   processus lié doit être placé en satellite.
3. `_identity()` transforme `host:bareaux` en slug `host-bareaux` au lieu
   de `bareaux`. Les deux tests de regroupement qui attendent
   `component:linux-process-collector:bareaux` échouent donc sur l'identité
   du collecteur ; la classification applications reste bien celle du groupe
   calculé. Corriger l'identité sans fusionner les hôtes distincts.

### Tests historiques incompatibles avec la topologie actuelle

- `test_relationship_geometry_uses_only_explicit_visible_references`
  appelle la fonction avec `virtual_only=False` (valeur par défaut) et
  attend des liens `host-resource-association` et
  `explicit-component-process-binding`. Le code courant ne dessine que les
  liens explicitement typés `virtual-process-component-binding` lorsque
  `virtual_only=True`. Les nouvelles règles de propriété interdisent de
  convertir les simples associations/provenances en tunnels. Ne pas rétablir
  les deux anciens types sans décision architecturale.
- `test_kernel_node_is_connected_to_its_real_scheduler_components` attend
  des arêtes statiques Scheduler→composants et Dispatcher→handlers.
  `_architecture_relationship_geometry()` retourne intentionnellement
  trois listes vides : une dépendance déclarée n'est pas un échange observé.
  Cette attente contredit le test plus récent qui interdit les tunnels issus
  des dépendances déclaratives. Les composants déclarés restent visibles,
  mais les liens actifs doivent venir des événements observés.
- Les tests récents sur observateurs passifs, liaisons processus explicites,
  broadcast vers seuls destinataires observés, et échanges GitHub utilisent
  le bon modèle conceptuel, mais leurs imports du module VisPy échouent avant
  l'exécution des assertions : Python ne trouve pas
  `SCHEDULER_RUNTIME_COMPONENT_SPECS` dans le module `kernel.scheduler`
  chargé comme namespace « unknown location ». Le symbole est pourtant
  défini au niveau module dans `src/kernel/scheduler.py`. L'origine
  (ordre de `sys.path`, package `kernel` homonyme ou contexte d'import)
  reste à reproduire ; ne pas conclure que le symbole source manque.

### Classement des échecs

| Famille | Diagnostic | Classement |
|---|---|---|
| Endpoint transport inconnu | Ancrage synthétique transformé en tunnel | Défaut confirmé |
| Satellite processus | `_unit_hash` non défini/importé | Défaut confirmé |
| Identité collecteur processus | Préfixe `host-` conservé dans le slug | Défaut confirmé |
| Relations historiques | Types d'association anciens et appel sans `virtual_only` | Tests à réaligner |
| Liens statiques du noyau | Attente d'arêtes malgré la règle « déclaratif ≠ transport » | Test obsolète |
| Cinq tests géométrie récents | Import `kernel.scheduler` non résolu dans le contexte pytest | Diagnostic d'environnement/import encore ouvert |

La règle de topologie à conserver est : un graphe unique, des groupes
visuels dérivés (Scheduler, applications, matériel), des nœuds déclarés
distingués des cellules observées, et des tunnels uniquement pour les
échanges réellement publiés. Les publications d'état et les relations
déclaratives ne deviennent pas artificiellement du transport.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.50 Qdrant 0271–0283 et registre runtime 0257 — portée exacte du « Scheduler-managed »

### Executor concret 0271 et factory 0283

`QdrantClientProjectionExecutor` est une membrane SDK étroite sur le port
Qdrant existant. La dépendance `qdrant-client` est chargée à la frontière,
la configuration est sans secret, les références de SQL restent dans les
payloads, et les effets exigent un `QdrantClientEffectGate` portant un
`policy:` decision ID et les permissions explicites. Le constructeur de
l'executor reçoit le client et le module models injectés ; l'executor ne
démarre pas Qdrant, ne crée pas de collection et ne possède pas le Scheduler.
Les opérations de données peuvent être bornées au gRPC strict, avec REST
réservé à l'administration/readiness.

La factory 0283 contrôle configuration, version du SDK, environnement/API
key et readiness avant de construire le client ; le binding expose une
fermeture explicite. Le contrôle readiness sans live probe ne crée pas de
client ni de réseau ; le live probe ne lit que les métadonnées de collection.
Ces barrières sont cohérentes. Elles ne doivent pas être interprétées comme
un service Qdrant administré par MissiPy.

### Binding projection/rappel 0283 : composition contrôlée, pas Scheduler.run

Les bindings r4/r5 réutilisent respectivement les use cases 0262 et 0263 et
la factory scoped 0283. En preview, aucun client n'est construit. En
exécution, le binding est créé, injecté dans l'ancien use case, puis fermé.
Le rappel conserve des hits de référence et réhydrate via le store SQL
injecté. Les modules disent explicitement qu'ils ne modifient pas
`Scheduler.run`, n'ajoutent pas EventBus/ControlProxy/SHM et ne créent pas
un autre Scheduler.

Le terme « Scheduler-managed » décrit ici le contrôle et le contrat de
composition du use case, pas une preuve d'admission comme job dans la boucle
Scheduler vivante. L'exécution du smoke 0283 reste un outil opérateur qui
enchaîne E5, Qdrant et réhydratation SQL ; sa session SQL par défaut ouvre une
base SQLite dédiée (`store_kind=sqlite`). Le scope sait représenter
PostgreSQL, mais aucun adapter PostgreSQL branché à cette exécution n'est
démontré par le smoke. Donc : **E5/OpenVINO réel + Qdrant réel + relecture
SQL réelle en SQLite**, mais ni preuve PostgreSQL production ni preuve
d'intégration Scheduler.run.

Les bindings n'autorisent pas une création automatique de collection, ne
suppriment pas automatiquement le point smoke persistant et exigent des
autorisations explicites. Le point persistant et sa procédure de nettoyage
doivent rester visibles pour l'opérateur.

### Registre runtime 0257 : plan de sélection, pas moteur de cycle de vie

`scheduler_owned_runtime_registry_0257.py` produit un plan de six
inscriptions à partir des surfaces canoniques et d'une source map. Il ne
construit ni n'instancie les composants. Les champs lifecycle
(`validate`, `instantiate_by_scheduler`, `start_by_scheduler`,
`health_by_scheduler`, `stop_by_scheduler`) sont des étapes déclarées,
pas une preuve que le Scheduler les exécute actuellement.

Le plan conserve `eventbus_observation_only=True`, formulation historique
qui ne peut plus servir de définition du bus global : EventBus est le
transport canonique des messages et états cellulaires. La description du
rôle EventBus comme simple observation doit être corrigée dans le contrat
actif ou explicitement cantonnée au rôle du sink passif. Ce registre ne
doit pas devenir une seconde autorité d'exécution ou un manager ; Scheduler
reste l'unique propriétaire du cycle de vie.

### Conséquence pour la suite A2

| Surface | Ce qui est démontré | Ce qui ne l'est pas |
|---|---|---|
| Qdrant executor 0271 | Membrane SDK, effet gated, SQL refs, client injecté | Service Qdrant géré, Scheduler.run |
| Factory/binding 0283 | Readiness, client scoped, fermeture | Déploiement durable par lui-même |
| Projection/rappel r4/r5 | Réutilisation des use cases 0262/0263 | Job admis par le Scheduler vivant |
| Smoke 0283 | E5 + Qdrant + SQLite write/recall/rehydrate | PostgreSQL production |
| Registre 0257 | Plan déclaratif de six surfaces | Instanciation/cycle de vie effectifs |

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.51 SourceCandidate — contrat projection 7.1, adaptateur GitHub fake 7.4 et nettoyage DOT 7.10

### Phase 7.1 : projection externe neutre

`source_candidate_external_projection_contract.py` lit trois artefacts
locaux de handoff (manifest, preview, gate report), vérifie le passage de
gate, borne le nombre d'items, construit un contrat générique et écrit le
résultat JSON de façon atomique. Il n'appelle aucun backend, réseau,
Scheduler, Qdrant ou OpenVINO. La cible par défaut est
`generic_project_surface`, sans liaison GitHub. Le manifeste 7.1 indique
`Modified: None` : Scheduler n'a pas été modifié dans cette phase.

Le test de règle vérifie correctement le caractère local, neutre et
l'absence de SVG, mais lit le manifeste et le DOT sous leurs anciens chemins
`doc/manifests/` et `doc/docs/architecture/`. Le manifeste réel est dans
`doc/history/manifests/`; le DOT a été archivé dans
`doc/history/docs/architecture/context/`. Les assertions de chemins
expliquent l'échec de présence ; elles ne révèlent pas un défaut de contrat.

### Phase 7.4 : adaptateur GitHub fake-only

`source_candidate_github_adapter.py` définit un Protocol et une
implémentation `FakeSourceCandidateGithubProjectionAdapter`. Elle sépare
plan, dry-run et apply ; le dry-run passe par
`run_source_candidate_remote_mutation_gate`. L'apply simule uniquement une
mutation en ajoutant un plan à `applied_payloads` en mémoire et retourne
`fake_only=True`. Aucune API GitHub, requête réseau, gestion de token ou
mutation distante n'est présente. C'est une membrane de test/revue, pas
l'adaptateur distant de production.

Le manifeste 7.4 confirme `Modified: None` et la règle historique
`fake-only`. Là encore, le test de règle lit le manifeste et le DOT aux
anciens chemins actifs ; les artefacts correspondants sont archivés sous
`doc/history/`. Ne pas transformer le fake en client GitHub pour faire
passer le test : le passage à un adaptateur réel doit rester une phase
distincte, avec gate d'effet et autorisation explicite.

### Phase 7.10 : nettoyage des graphes DOT

`tools/dot_remove_code_rule_references.py` parcourt uniquement les fichiers
`*.dot` du répertoire d'architecture, retire les lignes correspondant à
`code_rule`, et produit un rapport local. Il ne modifie pas les SVG. Le
manifeste historique indique que seuls les DOT ont été modifiés ; le rapport
d'audit conservé indique 106 fichiers inspectés, 9 DOT modifiés et 34 lignes
retirées. Le test de règle utilise cependant le chemin actif
`doc/manifests/MANIFEST_PHASE7_10_CHANGED_FILES.md`, alors que le manifeste
est sous `doc/history/manifests/`.

### Classement

| Phase | Contrat/source | Cause de l'échec de règle |
|---|---|---|
| 7.1 | Projection locale neutre, gate explicite, écriture atomique | Manifeste/DOT archivés, chemins de test obsolètes |
| 7.4 | Protocol GitHub et faux adaptateur en mémoire uniquement | Manifeste/DOT archivés, chemins de test obsolètes |
| 7.10 | Nettoyage local des seuls DOT | Manifeste archivé, chemin de test obsolète |

Ces trois phases ne prouvent ni un chemin SourceCandidate connecté au
Scheduler vivant, ni une mutation GitHub réelle. Elles restent des contrats
et outils locaux. La migration documentaire doit conserver l'historique sans
réintroduire les anciens répertoires actifs.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.52 SourceCandidate — validation stricte des booléens du gate distant

Une faiblesse de validation est confirmée dans
`source_candidate_remote_mutation_gate.py`. Le gate consomme un payload
JSON, mais vérifie plusieurs marqueurs d'autorisation par coercition
`bool(payload.get(...))` au lieu d'exiger le type booléen JSON exact :
`projection_allowed` et `dry_run`. En Python, une chaîne non vide
`"false"` est vraie. Un payload mal typé peut donc satisfaire ces deux
conditions alors que sa représentation textuelle exprime faux. La vérification
`remote_mutation` utilise elle aussi `bool()`, mais dans son sens de refus :
une chaîne `"false"` provoque alors un blocage, ce qui est conservateur.

Le contrat 7.1 a le même motif sur `manifest["passed"]`,
`gate_result["passed"]` et `audit_present`. Un `"false"` textuel est
interprété comme vrai ; cela peut produire un faux gate pass ou masquer un
audit absent dans les indicateurs de sûreté. Ces champs proviennent de JSON
et doivent être validés comme booléens stricts, avec rejet explicite des
valeurs de mauvais type, plutôt que normalisés par vérité Python.

Portée : **défaut de validation confirmé par lecture du code**, mais pas
d'exécution d'un scénario d'exploitation et pas de mutation distante
démontrée. L'adaptateur 7.4 reste fake-only ; ce défaut doit néanmoins être
corrigé avant qu'un adaptateur distant réel puisse s'appuyer sur ce gate.
Le test de correction devra couvrir au minimum `false`, `"false"`,
`0`, `null` et les valeurs booléennes exactes pour chaque champ
d'autorisation, et vérifier que les mauvais types échouent fermés.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.53 SourceCandidate 7.3–7.6 — gate, export bundle et migration documentaire

Les phases 7.3 et 7.5 confirment la même frontière locale que 7.1/7.4 :
le gate distant n'appelle aucun service et l'export bundle copie les artefacts
locaux, exécute le gate puis le fake adapter et écrit un manifeste. Le DOT
7.3 décrit explicitement l'API distante comme « not contacted » ; le DOT
7.5 décrit le bundle comme artefact d'inspection local. Les règles 7.3 et
7.5 échouent sur les chemins actifs `doc/manifests/` et
`doc/docs/architecture/`, tandis que les manifestes et DOT existent sous
`doc/history/manifests/` et `doc/history/docs/architecture/context/`.

La phase 7.6 ajoute un outil de planification de migration Markdown. Son
comportement est explicitement en deux temps : construction d'un plan sans
déplacement, puis application explicite avec réécriture des références. Il
préserve le README racine et les README de bundles `patch/**`, et route les
documents historiques vers les namespaces doc. Le test de règle vérifie
également `doc/maintenance/MARKDOWN_DOC_LAYOUT.md` et le manifeste sous
leurs chemins pré-migration ; le guide et le manifeste sont conservés dans
`doc/history/maintenance/` et `doc/history/manifests/`.

Ces cas ne démontrent pas un défaut d'exécution des outils : ils démontrent
que les règles de phase continuent à exiger les emplacements qu'elles ont
elles-mêmes contribué à migrer. La correction devra préserver les invariants
des outils (planification avant mutation, migration sans suppression,
réécriture des références) tout en rendant les règles compatibles avec
l'archive documentaire. Ne pas réintroduire les chemins historiques à la
racine active.

Le défaut de coercition booléenne documenté en 5.52 reste indépendant et
prioritaire avant toute activation d'un futur adaptateur GitHub réel. Le
gate est fermé par défaut et la phase 7.4/7.5 ne fait aucune mutation distante,
mais un futur connecteur ne doit pas hériter de cette faiblesse.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.54 SourceCandidate 7.7–7.15 — migration, revue opérateur et bundles de probe

### 7.7 : migration des références Markdown

`markdown_doc_migrate_repo.py` réutilise le planificateur 7.6. Sans
`--apply`, il ne déplace rien ; avec `--apply`, il applique les
déplacements et réécrit les références Markdown/Python. Le test de règle
cherche encore le manifeste 7.7 sous `doc/manifests/`, alors que le
manifeste de migration est dans `doc/history/manifests/`. Le code est un
outil de migration explicite, pas un service de documentation résident.

### 7.8–7.9 : revue locale et probe externe simulé

Le rapport de revue 7.8 lit le manifeste du bundle, ses artefacts gate et
fake adapter, puis produit findings et recommandation ; il est read-only.
Le probe 7.9 définit un Protocol et un fake adapter qui renvoie
`external_call_performed=False`. Il vérifie la demande dry-run et les
checks demandés sans connexion externe. Les deux phases n'implémentent pas
un client GitHub réel. Leurs tests attendent les manifestes et DOT sous
les anciens chemins ; les artefacts correspondants sont archivés.

### 7.11–7.12 : bundle de probe et CLI

Le bundle 7.11 vérifie les schémas des trois entrées, vérifie que les
références repository concordent, copie les JSON localement et écrit un
manifeste. Le CLI 7.12 est preview par défaut ; seul `--apply` écrit le
bundle local. Aucun de ces modules ne fait d'appel externe ni ne modifie
Scheduler. Les tests de règle lisent encore les manifestes 7.11/7.12 sous
`doc/manifests/`, alors qu'ils sont sous `doc/history/manifests/`.
Le DOT 66 de 7.11 est lui aussi archivé.

### 7.13–7.15 : politique SVG, runbook et index d'artefacts

Le build policy 7.13 classe les SVG sous
`doc/docs/architecture/context` comme source-only et peut les supprimer
uniquement avec `--clean`; le mode normal produit un rapport
`would_remove`. Ce comportement est cohérent avec le choix de garder les
sources DOT sans versionner leurs SVG de contexte. Le runbook 7.14 décrit
le parcours local preview puis `--apply`. L'index 7.15 parcourt uniquement
les `manifest.json` de bundles et construit un index local ; il ne fait
pas de probe et n'exécute pas de mutation. Les tests 7.13–7.15 conservent
les anciens chemins de manifestes sous `doc/manifests/`. Le runbook 7.14
lui-même est resté sous `doc/runbooks/`, conformément à son manifeste.

### Validation de type à étendre au pipeline complet

Le motif de coercition booléenne identifié en 5.52 ne s'arrête pas au gate :
- 7.8 convertit `manifest.dry_run` et `manifest.mutation_allowed` avec
  `bool()` ;
- 7.9 convertit `report.dry_run` avec `bool()` ;
- 7.11 convertit `read_only`, `external_call_performed` et
  `probe_allowed` avec `bool()` ;
- 7.15 convertit les mêmes marqueurs dans chaque entrée d'index avec
  `bool()`.

Ainsi, des chaînes non vides comme `"false"` deviennent vraies. Dans les
phases actuelles, ces conversions déforment surtout la décision affichée
ou la métadonnée locale ; elles ne prouvent pas qu'un appel distant ait eu
lieu, puisque 7.9 est fake-only. Mais elles peuvent faire apparaître un
artefact comme autorisé/read-only à tort. La correction doit introduire une
validation booléenne stricte commune au niveau des frontières JSON, rejeter
les mauvais types et propager l'état validé sans nouvelle coercition dans
les rapports, bundles et index.

### Classement global 7.1–7.15

- Les contrats, fake adapters, bundles, rapports, CLI et index examinés sont
  des surfaces locales de préparation/revue ; ils ne démontrent pas un
  connecteur GitHub réel ni un job Scheduler vivant.
- Les échecs de présence des manifestes/DOT sont principalement dus aux
  chemins documentaires archivés.
- **Défaut fonctionnel confirmé : validation booléenne non stricte, à
  corriger de façon transversale avant de connecter un probe ou un adapter
  distant réel.**
- Le mode `--apply` de ces CLI applique une opération locale de fichiers ;
  il ne signifie pas mutation GitHub distante.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.55 Composition OpenRC 0289 — ownership réelle du Scheduler, Cell Lens et Git intake

L'inspection croisée de `autonomous_scheduler_openrc_service_0289.py`,
`autonomous_scheduler_cell_lens_0289.py`, du runner OpenRC et du Scheduler
précise la propriété effective des tâches.

- `build_autonomous_scheduler()` construit un EventBus, Dispatcher,
  PriorityQueue, Registry et Scheduler canoniques, avec un
  `LinuxHardwareCollector` injecté. Il ne lance aucun polling matériel ni
  producteur périodique.
- `AutonomousSchedulerOpenRcService.run()` possède uniquement la tâche
  `Scheduler.run()`, attend le signal d'arrêt, appelle `shutdown()` puis
  joint cette tâche. Il ne construit pas de manager de composants et ne
  démarre pas le watcher Git.
- Le runner applicatif compose à côté la surveillance Git (processor,
  receiver, watcher) et le Cell Lens passif. Ce sont des tâches du processus
  principal, coordonnées avec le signal d'arrêt, pas des services OpenRC
  secondaires.
- `AutonomousSchedulerCellLens0289` raccorde le bridge et l'observateur
  Linux au même EventBus injecté. Le bridge est lancé avant le snapshot
  initial ; à l'arrêt, l'observateur est stoppé avant le bridge.
- `CellLensLinuxRuntimeObserver` fait un snapshot initial puis réagit aux
  vrais messages CELL_MESSAGE des composants. Il ne crée ni timer ni polling
  à vide ; ses propres publications hardware/process sont filtrées pour ne
  pas déclencher une boucle de collecte.

Cette composition explique pourquoi le test demandant à Scheduler de
démarrer/arrêter directement `KernelTelemetry` et
`LinuxHardwareCollector` ne décrit pas l'architecture 0289 actuelle.
Le collecteur matériel est consommé par l'observateur applicatif ; le
Scheduler ne pilote pas de boucle périodique de collecte. KernelTelemetry
reste créé par défaut comme `TelemetryRecorder` dans le noyau, mais son
import direct depuis `observability` reste une dépendance de couche
confirmée et non résolue. Il faut distinguer le port d'enregistrement de
télémétrie du rôle éventuel de producteur cellulaire, sans transférer à
Scheduler la propriété d'une collecte périodique qui n'existe pas dans ce
modèle.

Le Scheduler publie à l'initialisation l'inventaire des objets réellement
présents et des handlers enregistrés. Cette publication est construite
depuis `SCHEDULER_RUNTIME_COMPONENT_SPECS` et la composition réelle ; ce
n'est pas l'instanciation d'un registre de composants parallèle. Le registre
0257 demeure un plan déclaratif et ses étapes lifecycle ne prouvent pas
qu'un mécanisme générique de démarrage/arrêt des composants soit actif.

**Décision à conserver pour la suite :** OpenRC contrôle le processus ;
Scheduler demeure l'autorité d'orchestration et de dispatch ; la composition
applicative attache les observateurs passifs et l'intake Git ; aucune boucle
périodique de collecte n'est introduite par défaut. Le défaut d'import direct
de KernelTelemetry doit être corrigé via l'abstraction existante, pas par un
nouveau gestionnaire de cycle de vie.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.56 Immutabilité réelle des événements et métadonnées avancées

L'inspection de `src/contracts/event.py`, `src/kernel/event_bus.py` et
`src/contracts/data_handle.py` distingue les garanties réellement
appliquées des garanties seulement suggérées par les annotations.

- `Event` est une dataclass `frozen=True`, mais cette immutabilité est
  superficielle. `metadata` accepte toute `Mapping` sans copie défensive
  ni conversion en `MappingProxyType`. Le défaut est protégé par une
  mapping proxy vide, mais un dictionnaire fourni par l'appelant reste
  mutable après construction et peut changer pendant ou après publication.
- `payload` est typé `Any` et conservé tel quel. C'est une frontière
  volontairement opaque à ce niveau ; le gel générique de payloads arbitraires
  n'est pas une correction sûre. Les contrats de payload doivent être
  immuables ou sérialisables à leur propre frontière.
- `data_handles` bénéficie au contraire d'une normalisation défensive :
  liste ou tuple accepté, conversion en tuple et validation de chaque
  référence comme `DataHandle`. Le type `DataHandle` est lui-même frozen
  et valide explicitement ses champs, notamment les booléens exclus des
  entiers pour `size_bytes` et `ttl_seconds`.
- `EventBus.publish()` transporte l'objet Event sans le copier ; les
  abonnés observateurs et les boîtes de réception cellulaires reçoivent donc
  la même instance. Une mutation du dictionnaire `metadata` conservé par
  l'émetteur peut être observée par tous les destinataires. Ce n'est pas un
  problème de transport distinct : c'est une faiblesse du contrat de valeur
  à l'entrée de l'Event.
- Le bus ne route que `CELL_MESSAGE` vers les boîtes cellulaires ; les
  autres événements sont remis aux abonnés d'observation. Cela confirme la
  séparation actuelle entre transport cellulaire adressé et observation,
  sans rendre EventBus « observation-only ».

**Défaut confirmé :** la promesse d'événement immuable est contredite par
`metadata` mutable fournie par l'appelant. La correction devrait copier
la mapping à la construction puis en exposer une vue immuable, avec un test
qui mute le dictionnaire source après création et vérifie que l'Event ne
change pas. Le choix de normaliser ou non les payloads doit rester propre à
chaque contrat de payload ; ne pas appliquer un gel récursif arbitraire.

### Portée des attributs avancés

Les attributs `correlation_id`, `priority`, `request`, `metadata` et
`data_handles` ont des rôles distincts et ne doivent pas être fusionnés
dans un sac d'attributs générique :

- `correlation_id` relie les événements d'un même échange ;
- `priority` participe au classement de l'événement par la file/Scheduler ;
- `request` porte un canal de réponse optionnel, non une identité durable ;
- `metadata` transporte des références et annotations de contexte, sous
  réserve d'une allowlist/redaction aux frontières d'observation ;
- `data_handles` référence des blocs externes sans transférer leur
  propriété au message.

La phase 0249 décrit une allowlist cible (par exemple `intent_id`,
`result_id`, `sql_ref`, `qdrant_ref`, `payload_hash`, `priority`),
mais ne démontre pas à elle seule que ces clés sont toutes des champs
typés du contrat Event. Il faut conserver cette distinction : les
métadonnées sont extensibles mais doivent être validées/redactées aux
frontières ; les attributs de contrôle qui influencent réellement
l'exécution méritent des champs typés dédiés plutôt qu'une lecture
implicite depuis `metadata`.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.57 Certification des handlers — dernier contrôle à la frontière publique

La relecture du contrat complet `scheduler_handler_contract.py` et du
catalogue confirme deux contournements indépendants de la certification.

1. `SchedulerHandlerBinding.from_handler_type()` rejette une classe
   abstraite avec `inspect.isabstract()`. Mais le constructeur public de
   la dataclass `SchedulerHandlerBinding` reste directement appelable et
   `__post_init__()` ne répète pas ce contrôle. Une classe abstraite
   dérivée de `SchedulerHandler` peut donc être liée manuellement si elle
   possède un descripteur valide. Le catalogue n'est pas le seul point
   d'entrée public de ce type.
2. `SchedulerHandlerMeta` scelle les champs déclaratifs et
   `__handler_descriptor__`, mais ne scelle pas la méthode de classe
   `descriptor()`. Une classe concrète peut la redéfinir et faire retourner
   un autre `HandlerDescriptor`. Or `from_handler_type()` et
   `SchedulerHandlerBinding.__post_init__()` utilisent précisément cette
   méthode comme preuve que le descripteur est celui certifié par la
   métaclasse. L'identité certifiée est donc contournable par polymorphisme.

Ces deux points sont des défauts de frontière confirmés par lecture du
code, pas des échecs de test reproduits. La correction devra être centrée
sur une primitive d'accès au descripteur certifié qui ne dépende pas d'une
méthode surchargeable, et faire respecter la concrétude dans
`SchedulerHandlerBinding.__post_init__()` lui-même. Il faudra couvrir
séparément la construction directe avec classe abstraite et la surcharge
de `descriptor()` par une classe concrète.

### Ce qui est déjà correctement protégé

- `HandlerCapabilityKey.contract_version` rejette explicitement les
  booléens, malgré leur sous-typage de `int`, et exige un entier positif.
- Les notices de cycle de vie utilisent une copie récursive des mappings,
  listes, tuples, ensembles et bytearrays avant de publier des attributs
  immuables. Ce mécanisme est plus strict que le traitement actuel de
  `Event.metadata` relevé en 5.56.
- Le catalogue construit des index privés en `MappingProxyType`, refuse
  les collisions de capacité et de `handler_ref`, et scelle ses attributs
  après construction. Il reste une vue de résolution statique, sans
  instanciation ni cycle de vie parallèle.
- L'alias `SchedulerHandlerType = type[SchedulerHandler[Any, Any]]`
  et les `Any` de la clé/catalague sont une érosion de précision statique
  au niveau du stockage hétérogène des handlers. À ce stade, ce n'est pas
  une preuve de défaut runtime : chaque binding conserve le type concret
  et le descripteur. Une amélioration générique devra être évaluée avec
  Pyright strict sans rendre impossible le catalogue de commandes/résultats
  hétérogènes.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.58 Scheduler, télémétrie cellulaire et portée effective de memfd

La relecture conjointe de `Scheduler`, `KernelTelemetry`, `Launcher`,
`EventBus` et des adaptateurs memfd précise les frontières effectives.

### Couplage Scheduler / KernelTelemetry

- `Scheduler.__init__()` importe directement
  `observability.telemetry.KernelTelemetry` et l'instancie lorsqu'aucun
  `TelemetryRecorder` n'est injecté. Le protocole `contracts.telemetry`
  et son implémentation neutre `NullTelemetry` existent déjà.
- `KernelTelemetry` n'est pas seulement un enregistreur : il possède aussi
  une identité cellulaire et des méthodes de publication périodique
  `start(event_bus, interval_seconds)` / `stop()`. Il combine donc
  deux responsabilités : implémentation de la télémétrie du Scheduler et
  producteur d'état cellulaire.
- `Launcher` construit explicitement `KernelTelemetry` et l'injecte au
  Scheduler. Cette composition est cohérente, mais ne supprime pas le
  couplage du chemin de construction direct du Scheduler, qui conserve son
  import et son défaut concret.
- Le défaut d'import du Scheduler vers la couche `observability` est donc
  confirmé. La solution devra garder Scheduler dépendant de
  `TelemetryRecorder` et faire porter le choix de l'implémentation à la
  composition/Launcher, sans transformer `KernelTelemetry` en service
  d'orchestration ou lui donner une autorité de cycle de vie concurrente.
- Le démarrage/arrêt des publications périodiques reste une décision
  distincte : le Scheduler documente qu'il ne démarre aucun producteur
  périodique, tandis que le producteur expose explicitement ce cycle de vie.
  Il faut décider si le Launcher/composition le possède, si l'observation
  à la demande suffit, ou si ce producteur périodique est devenu redondant.
  Ne pas lancer simultanément collecte périodique et observation déclenchée
  sans définir leur complémentarité et leur coût.

### Portée réelle de memfd

- `DataHandle` est une référence de données externe, sans FD ni propriété
  de stockage. `MemfdDataBlock` crée un objet Linux memfd, écrit les octets,
  applique les seals requis, calcule la taille et le hash, puis expose une
  référence compacte.
- `EventBus` duplique les blocs pour chaque destinataire cellulaire local,
  les conserve en attente par événement et destinataire, puis transfère une
  nouvelle duplication au consommateur lors de `acquire_data_blocks()`.
  Les chemins d'annulation, de désabonnement et de fermeture libèrent les
  duplications possédées par le bus.
- `CellMessageMemfdConsumer` valide les références et crée des FD
  indépendants. Les modules déclarent explicitement que le transfert
  inter-processus est hors périmètre : c'est un transport local au
  processus, pas encore un pont entre processus ou entre Scheduler.
- Le raccord EventBus/memfd existe donc réellement pour les messages
  cellulaires locaux. Il ne prouve ni passage de FD entre processus, ni
  transport réseau, ni mécanisme memfd spécifique aux frontières d'entrée
  et de sortie du Scheduler. Ces extensions doivent rester des étapes
  distinctes et ne pas être déduites de la présence de `DataHandle`.

Aucune correction de code ou de test n'a été effectuée. Aucun test n'a été
exécuté dans le cadre de cette inspection.



## 5.59 EventBus : durée de vie des livraisons memfd et demandes expirées

La relecture du chemin `publish()` / `request()` / `reply()` révèle deux
cas limites qui ne sont pas couverts par la seule garantie de duplication
des descripteurs.

### Identité d'événement réutilisée

- Les livraisons memfd sont indexées par `event.id` dans
  `_memfd_deliveries`.
- `Event.id` est généré par défaut, mais reste un champ public que
  l'appelant peut fournir ou réutiliser.
- Lorsqu'un même identifiant est publié une seconde fois avec des blocs,
  `publish()` affecte le nouveau dictionnaire à la même clé sans fermer
  les duplications précédentes. Les FD du premier lot deviennent alors
  inaccessibles au mécanisme de libération du bus.
- C'est une fuite de ressources conditionnelle à la réutilisation d'un
  identifiant d'événement avec une livraison encore en attente. Le contrat
  devrait refuser une collision d'identité en attente, ou fermer explicitement
  l'ancien lot avant remplacement. Un identifiant d'événement ne doit pas
  devenir une clé de livraison réutilisable sans politique d'unicité.

### Expiration d'une demande avec livraison cellulaire

- `EventBus.request()` publie l'événement dans la boîte du destinataire,
  puis attend le Future de réponse.
- En cas de timeout ou d'annulation, il appelle
  `cancel_data_delivery(event, consumer_id=dest)`, qui ferme les duplications
  memfd en attente.
- La méthode ne retire cependant pas l'événement déjà placé dans la
  `asyncio.Queue` du destinataire et ne publie pas de notification
  d'annulation. Le destinataire peut donc recevoir ensuite un événement dont
  les `DataHandle` référencés ne sont plus attachables via
  `acquire_data_blocks()`.
- La libération des FD est correcte du point de vue du propriétaire bus,
  mais le contrat message/données n'est pas atomique vis-à-vis du timeout.
  Il faut définir le comportement attendu : événement consommable malgré
  l'expiration, annulation observable par le destinataire, ou suppression
  sûre de la livraison avant consommation. Ne pas prétendre que le timeout
  annule déjà l'événement cellulaire.
- Ce point concerne le cycle de vie d'une demande et la cohérence entre
  message et bloc externe ; il ne justifie pas un second bus ou un
  gestionnaire global de ressources.

Ces constats sont des défauts de robustesse à traiter dans le plan de
correction. Aucun code ni test n'a été modifié ou exécuté.



## 5.60 Composition OpenRC 0289 et fermeture du périmètre 0264

La relecture du code actif distingue désormais trois surfaces qui ne doivent
pas être confondues.

### 0264 : ResultFrame de rapports, pas runtime géré

- `compose_scheduler_managed_closed_result_frame_0264.py` lit quatre rapports
  déjà produits (écriture SQL, embedding E5/OpenVINO, projection Qdrant,
  rappel/réhydratation SQL), les corrèle et valide les références.
- Le module indique explicitement qu'il n'exécute ni SQL, ni OpenVINO, ni
  Qdrant, ne démarre aucun service et ne modifie pas `Scheduler.run()`.
- La valeur `scheduler_owned=True` signifie que le contrat de composition
  appartient au parcours Scheduler-managed ; elle ne prouve pas qu'un
  Scheduler est lancé ni que les quatre opérations sont exécutées par lui.
- Le CLI par défaut lit les chemins de rapports locaux puis imprime le cadre.
  Son mode `summary` est une validation/présentation de rapports, pas un
  point d'entrée de service permanent.
- Toute attente de test qui interprète 0264 comme démarrage effectif d'un
  runtime ou comme intégration de bout en bout au Scheduler est donc
  contractuellement excessive.

### 0289 : service autonome du Scheduler canonique

- `build_autonomous_scheduler()` compose EventBus, Dispatcher, PriorityQueue,
  Registry, Scheduler et LinuxHardwareCollector. Le Registry est neuf et
  aucun composant métier n'est chargé.
- Le reçu fixe explicitement `managed_services_loaded=False` et
  `managed_service_runtime_required=False`. C'est un démarrage autonome du
  noyau, pas le bootstrap général de tous les experts.
- Le runner compose séparément le pont Cell Lens passif et la surveillance
  GitHub. OpenRC ne possède que le processus Scheduler ; le watcher Git est
  une tâche applicative sœur et Cell Lens un observateur raccordé à l'EventBus
  canonique. Cela respecte la frontière OpenRC/Scheduler et n'ajoute pas
  d'orchestrateur parallèle.
- L'absence de chargement des experts est explicite et ne doit pas être
  « corrigée » en réintroduisant implicitement `load_components()` dans le
  service autonome. Si le déploiement doit activer des composants métier,
  cette composition doit être définie comme profil/application explicite,
  tout en conservant Scheduler comme autorité d'exécution.

### Défaut de nettoyage dans le service 0289

- `AutonomousSchedulerOpenRcService.run()` crée une tâche `stop_event.wait()`.
  Si `scheduler_task` se termine prématurément, le code lève
  `AutonomousSchedulerServiceError` sans annuler ni joindre cette tâche
  d'attente. La branche normale annule et joint bien `stop_task`.
- C'est une fuite potentielle de tâche asyncio sur le chemin d'échec
  inattendu, distincte du cycle de vie des composants. Le `finally` actuel
  joint le Scheduler mais ne possède pas de référence de nettoyage générale
  pour `stop_task`.
- La correction devra garantir l'annulation/jointure de la tâche d'attente
  dans tous les chemins, sans modifier la propriété du Scheduler par OpenRC.

Aucun code ni test n'a été modifié ou exécuté. Les constats ci-dessus sont
une inspection statique des compositions et de leurs chemins de sortie.



## 5.61 Runtime ComponentProxy, Registry et télémétrie cellulaire

Relecture croisée de `tests/runtime/test_component_proxy.py`,
`tests/observability/test_cellular_producers.py`,
`tests/observability/test_cell_lens_linux_runtime_observer.py` et des
implémentations actives.

### Contrat ComponentProxy confirmé

- Le proxy démarre une inbox cellulaire ciblée, émet LOAD, exécute
  `initialize()`, puis démarre la boucle coopérative `tick()` et émet START.
- Un échec d'initialisation est local : état ERROR, événement ERROR, aucune
  exécution de `tick()`, mais inbox conservée pour permettre les requêtes de
  contexte. Le test vérifie explicitement cette disponibilité et appelle
  ensuite `stop()`. Ce maintien temporaire n'est donc pas une fuite à corriger
  automatiquement.
- La terminaison/cancellation de `tick()` ferme l'inbox et émet STOP une seule
  fois. Les requêtes de contexte et les messages cellulaires réutilisent
  l'EventBus canonique ; aucun bus ou schéma secondaire n'est requis.
- Les compteurs de dispatch du proxy (succès, échec, annulation, en vol,
  durées) sont des métriques locales d'exécution. Ils ne constituent pas une
  autorité de scheduling ni une seconde télémétrie globale.

### Défaut confirmé dans Registry

- `Registry.register(name, proxy)` fait actuellement une affectation directe
  dans le dictionnaire, sans refuser un nom déjà enregistré.
- Un second proxy portant le même nom remplace silencieusement le premier dans
  le registre, alors que le premier peut continuer à exécuter sa tâche et à
  recevoir des messages via son inbox. Le Scheduler et ContextEngine ne voient
  alors plus que le second proxy : incohérence d'identité et composant actif
  orphelin.
- Le registre est bien l'unique index des proxies actifs ; il ne faut pas
  introduire un registre parallèle. La correction devra rendre l'enregistrement
  collision-safe (rejet explicite ou remplacement autorisé uniquement après
  arrêt/désenregistrement explicite) et définir le retrait symétrique.

### Producteurs cellulaires : test historique vs composition 0289

- `KernelTelemetry` combine toujours l'interface `TelemetryRecorder` et une
  publication cellulaire périodique optionnelle. `LinuxHardwareCollector`
  expose également `start/stop`, mais ces producteurs ne sont pas démarrés
  par `Scheduler.run()`.
- La composition 0289 choisit un observateur Cell Lens passif : snapshot
  matériel/processus au démarrage puis après une activité cellulaire
  pertinente. Les publications hardware/processus de l'observateur sont
  filtrées pour éviter une boucle de snapshots. Aucun timer de collecte
  autonome n'est nécessaire.
- Le test `test_scheduler_starts_and_stops_both_cellular_producers` attend
  l'ancien modèle où Scheduler démarre et arrête les deux producteurs. Il est
  incompatible avec la composition 0289 et ne doit pas conduire à transférer
  leur cycle de vie au Scheduler.
- Dans le runner 0289, le Scheduler par défaut possède bien une instance
  `KernelTelemetry` comme enregistreur, mais celle-ci n'est pas démarrée comme
  producteur périodique. L'inventaire runtime indique donc une instance prête,
  pas une boucle de publication active.
- La séparation de couche reste à traiter : le défaut d'import direct
  `observability.KernelTelemetry` depuis `kernel.scheduler` est déjà recensé
  en 5.58. La solution devra garder Scheduler dépendant du port
  `TelemetryRecorder` et sélectionner l'adaptateur à la composition.

Aucun code ni test n'a été modifié ou exécuté. Le conflit de nom Registry est
un défaut statique nouvellement confirmé ; le test de démarrage des producteurs
reste classé comme contrat historique incompatible avec 0289.



## 5.62 EventRecorder : abonnement conservé après arrêt

Inspection de `src/observability/recorder.py` et de
`tests/observability/test_event_recorder.py`.

- `EventRecorder.__init__()` appelle immédiatement
  `event_bus.subscribe(None)`. L'abonnement global est donc actif avant
  `start()` et reçoit tous les événements, y compris les événements qui
  précèdent le démarrage du consommateur.
- `stop()` annule et joint la tâche de lecture, mais ne retire jamais la
  queue avec `EventBus.unsubscribe()`. Après arrêt, chaque publication
  continue donc à alimenter une queue sans consommateur. La croissance est
  non bornée, même si `max_records` limite correctement la liste de records :
  cette limite ne s'applique pas à la queue EventBus.
- Le test de cycle nominal ne couvre pas l'arrêt suivi de publications. Le
  défaut est donc distinct de la capacité bornée du journal.
- La correction devra aligner l'abonnement sur le cycle de vie (abonner au
  démarrage, désabonner à l'arrêt, ou conserver explicitement un abonnement
  réutilisable sans accumulation). Elle devra aussi préciser si les événements
  publiés avant `start()` doivent être capturés ; le comportement actuel les
  met en attente implicitement.
- Cette correction reste passive : le recorder ne doit ni retirer des messages
  de la queue cellulaire, ni intervenir dans Scheduler, ni modifier la
  distribution EventBus.

Aucun code ni test n'a été modifié ou exécuté. Défaut de cycle de vie
d'abonnement confirmé statiquement.



## 5.63 Immutabilité des journaux de replay : métadonnées superficielles

Inspection de `contracts/replay.py`, `observability/recorder.py`,
`observability/replay_reader.py` et des tests reader/sandbox/scenario/export.

- `EventRecord` et `ReplayEvent` sont des dataclasses gelées, mais leurs
  champs `metadata` acceptent directement n'importe quel Mapping. Aucune
  copie défensive ni conversion en `MappingProxyType` n'est faite dans leurs
  `__post_init__` (qui n'existent pas).
- `EventRecorder._to_record()` et `ReplayReader._to_replay_event()`
  fabriquent une copie superficielle puis un `MappingProxyType`. La clé ne
  peut donc pas être remplacée via cette vue, mais une valeur imbriquée mutable
  reste modifiable. Les constructions directes de `EventRecord`/`ReplayEvent`
  peuvent en outre conserver le dictionnaire mutable d'origine.
- Le même risque concerne `ReplayScenario.allowed_types` et
  `denied_types` si un appelant fournit des ensembles mutables malgré les
  annotations, et les séquences de tags si elles ne sont pas normalisées.
  À ce stade, le défaut clairement établi et central est la frontière
  `metadata` des records/événements de replay ; les autres conteneurs
  nécessitent une décision de normalisation globale plutôt qu'une correction
  isolée.
- Les tests actuels vérifient l'immutabilité du conteneur `ReplayPlan`, pas
  l'immutabilité transitive des records et de leurs métadonnées. Le terme
  « immuable » dans les docstrings est donc plus fort que la garantie réelle.
- Il faut définir une politique cohérente de gel/copie des métadonnées de
  replay, sans tenter de sérialiser ou de reconstruire le payload vivant :
  `payload_repr` reste une chaîne opaque et le replay reste un sandbox sans
  publication dans l'EventBus ni exécution Scheduler.

La chaîne reader → sandbox → scénario → export reste une projection passive :
elle ne réinjecte aucun événement vivant. Le writer de bundle écrit ses exports
séquentiellement et place le manifeste en dernier ; aucune garantie atomique
de bundle n'est documentée ou testée, donc ne pas lui attribuer cette propriété.

Aucun code ni test n'a été modifié ou exécuté. L'écart entre immutabilité
annoncée et garantie réelle des métadonnées est confirmé statiquement.



## 5.64 LinuxProcessCollector : validation inégale du fournisseur dynamique

Inspection de `src/observability/linux_process_collector.py` et de
`tests/observability/test_linux_process_collector.py`.

- Le constructeur valide les clés PID de `component_refs_by_pid` :
  entiers positifs, booléens exclus, et références limitées aux préfixes
  `component:` ou `scheduler:`.
- Le chemin dynamique `component_refs_provider` ne réapplique pas ces
  validations. Il convertit les clés avec `int(pid)`, puis déduplique les
  valeurs, sans vérifier le type initial, la positivité, l'exclusion des
  booléens ni le format des références.
- Une source dynamique peut donc introduire des PID invalides ou des
  références arbitraires dans les interactions `virtual-process-component-binding`,
  alors que la même donnée serait refusée lorsqu'elle est passée au
  constructeur. C'est une incohérence de frontière de validation confirmée
  statiquement.
- Le fournisseur dynamique est précisément le chemin destiné à refléter les
  composants déclarés au fil du runtime. Il doit appliquer le même contrat de
  références typées que la configuration statique, sans déduire une identité
  depuis le nom du processus.
- Les erreurs de lecture procfs (processus disparu/inaccessible) restent
  volontairement ignorées pendant le scan : elles sont une condition normale
  de concurrence du système, et ne doivent pas devenir des échecs globaux de
  collecte.
- Le collecteur demeure one-shot et en lecture seule ; sa publication éventuelle
  reste une projection CELL_MESSAGE. Aucune commande de processus, découverte
  par nom ou autorité d'orchestration n'en découle.

Aucun code ni test n'a été modifié ou exécuté. Défaut d'alignement de validation
entre configuration statique et fournisseur dynamique confirmé.


## 5.65 GitOperationalReportPublisher : chemin racine accepté comme cible

Inspection de `src/observability/git_operational_report_publisher.py` et de
`tests/observability/test_git_operational_report_publisher.py`.

- Le constructeur refuse les chemins absolus et les segments `..`, mais
  accepte `relative_path=""` et `relative_path="."`. Dans les deux cas,
  `Path(...)` normalise la cible vers le répertoire racine du worktree.
- `publish()` utilise ensuite cette valeur comme argument de
  `git add -- <relative>`. Pour `.`, Git interprète la cible comme
  l'ensemble du worktree : des modifications non indexées sans rapport avec
  le rapport opérationnel peuvent donc être ajoutées à l'index.
- Le contrôle `staged_after != [relative]` empêche normalement le commit
  parasite, mais il intervient après le `git add` et ne restaure pas l'index.
  L'opération annoncée comme limitée au rapport a donc déjà modifié l'état
  Git de l'appelant avant de lever l'exception.
- Le contrat doit exiger un chemin de fichier relatif non vide, non racine,
  sans composant spécial, et vérifier que la cible effective reste dans le
  worktree si des liens symboliques sont possibles. Le contrôle post-stage
  reste une défense secondaire, pas un substitut à la validation préalable.
- Les tests consultés couvrent la publication nominale, les changements déjà
  indexés et la reprise après échec du push ; ils ne couvrent pas les chemins
  `""`/`."` ni l'absence de contamination de l'index après rejet.

### Revue complémentaire de la chaîne replay et du rapport opérationnel

- Les tests et implémentations consultés couvrent les projections
  `operational report → export → fichier/bundle`, la lecture d'un snapshot,
  le sandbox et l'agrégation de scénarios. Ces éléments restent passifs :
  aucune publication EventBus, réinjection d'Event ou prise de contrôle du
  Scheduler n'apparaît dans ces chemins.
- Les writers imposent explicitement l'écrasement et la création des parents ;
  le bundle pré-vérifie les cibles et écrit le manifeste en dernier. Cela ne
  fournit toutefois pas une transaction atomique : une erreur pendant les
  écritures peut laisser un bundle partiel.
- `ReplaySandboxConfig.max_events` vérifie seulement `<= 0` : une valeur
  booléenne `True` passe comme budget 1 en Python. Les champs typés
  `allowed_types` et `denied_types` ne sont pas normalisés en frozenset
  à la construction ; une collection mutable fournie à l'exécution peut
  contredire l'immutabilité suggérée par la dataclass gelée. Ces points
  nécessitent une politique commune de validation/normalisation des contrats
  replay, à rapprocher du défaut de métadonnées décrit en 5.63.

Aucun code ni test n'a été modifié ou exécuté. Le chemin racine accepté par
le publisher est un défaut statique confirmé ; la validation des contrats
replay reste à consolider au niveau des types et de leurs invariants.


## 5.66 Contrats Cell Observation et journaux : validation numérique incomplète

Inspection de `context/cell_observation_event.py`,
`context/cell_snapshot.py`, `context/cell_transport_event.py` et de leurs
tests de contrat.

- `CellSnapshot` rejette explicitement les booléens, les nombres non finis,
  les âges/coûts négatifs et les états de cycle inconnus.
- `CellObservationEvent` ne reprend pas ces garanties à sa propre frontière :
  `score`, `age` et `cost` ne sont pas validés comme nombres finis,
  `age < 0` et `cost < 0` laissent passer NaN, et les booléens passent
  les comparaisons numériques. Un `lifecycle_state` explicite inconnu est
  également accepté lors de la construction, puis rejeté seulement lors de
  `to_cell_snapshot()`. L'événement d'observation peut donc être créé et
  sérialisé alors qu'il est impossible à projeter en snapshot.
- La correction devra aligner les invariants de l'événement sur ceux du
  snapshot dès la construction, sans convertir silencieusement les valeurs
  invalides en valeurs par défaut. La conversion JSON actuelle transforme
  aussi les champs numériques avec `float(...)`, ce qui peut masquer le type
  d'origine (notamment booléen) avant validation.
- `CellTransportEvent` valide mieux ses champs de compte et de taille, mais
  `issue_number` et `cycle_ordinal` vérifient surtout l'ordre numérique :
  un type incorrect peut lever un `TypeError` au lieu du `ValueError`
  contractuel. Son lecteur `from_mapping` convertit en outre les entiers avec
  `int(...)`, acceptant des booléens et tronquant des flottants avant la
  validation. Ces frontières de désérialisation méritent la même politique
  stricte.
- Les tests consultés couvrent schémas, états, valeurs négatives, sérialisation
  et lecture incrémentale, mais pas les booléens, NaN/inf, état explicite
  inconnu dans l'événement, ni les types invalides des références Git.
- Les lecteurs JSONL incrémentaux utilisent des offsets de flux texte. Leur
  contrat doit préciser que l'offset est un cookie de position du même mode
  d'ouverture, ou passer à des offsets binaires en octets si les consommateurs
  fournissent des tailles de fichier/offsets externes. Les tests existants
  utilisent essentiellement du contenu ASCII et ne caractérisent pas ce cas.

### Limites confirmées du pont Cell Lens

- Le pont observe le flux EventBus complet, sépare les publications
  `CellState` des événements de transport et n'écrit les états de cellules
  qu'à partir des messages `CELL_MESSAGE` portant le schéma canonique.
- Son abonnement est retiré avant le drainage final, puis la tâche est arrêtée ;
  le chemin normal ne conserve donc pas l'abonnement après `stop()`.
- Les erreurs d'écriture du journal transport sont isolées du producteur, mais
  elles font échouer les statistiques du pont et incrémentent les pertes.
  C'est cohérent avec le rôle passif : le pont ne doit pas faire échouer
  `EventBus.publish()`.
- Aucun défaut de routage ou de création d'un bus secondaire n'a été établi
  dans cette tranche. Les anciens tests qui exigent un abonnement limité à
  `CELL_MESSAGE` restent incompatibles avec l'observation des événements
  opérationnels et ne doivent pas rétrécir le pont.

Aucun code ni test n'a été modifié ou exécuté. Les écarts de validation à la
frontière des contrats d'observation et de transport sont confirmés
statiquement ; le détail du mode d'offset reste un contrat à clarifier.


## 5.67 ContextEngine : détection de signature confondue avec erreur métier

Inspection de `context/engine.py` et des tests de compatibilité du
`ContextEngine`.

- `_build_context_helper()` tente plusieurs signatures de constructeur en
  capturant tout `TypeError`. `_call_context_helper()` fait de même pour
  les méthodes `collect` et `reduce`.
- Un `TypeError` levé à l'intérieur d'un constructeur ou d'une méthode
  compatible est donc interprété comme une incompatibilité de signature :
  l'appelant tente une autre arité, peut invoquer plusieurs fois le helper,
  et peut finalement masquer l'erreur d'origine. Si le helper a déjà produit
  un effet avant de lever l'exception, les tentatives suivantes peuvent
  répéter cet effet.
- Le mécanisme sert à conserver plusieurs formes historiques d'API, mais
  l'exception d'exécution n'est pas une preuve d'incompatibilité d'arité.
  Il faut déterminer la signature une seule fois (contrat/protocole explicite
  ou inspection de signature compatible avec les callables concernés), puis
  effectuer un appel unique et laisser remonter les erreurs internes.
- Les tests consultés verrouillent les deux formes de constructeur du
  ContextEngine, le remplacement explicite du contexte et le tick
  collect/reduce/build. Ils ne couvrent pas le cas où une implémentation
  compatible lève elle-même `TypeError`.
- Ce défaut concerne la frontière d'adaptation des helpers, pas une
  orchestration parallèle : le Scheduler demeure fourni au ContextEngine et
  aucun Scheduler/EventBus supplémentaire n'est construit ici.

Aucun code ni test n'a été modifié ou exécuté. Le risque de masquage et de
répétition d'appel est confirmé par inspection statique ; sa manifestation
dépend du helper injecté.


## 5.68 Journal JSONL : comptage erroné après écriture partielle

Inspection de `CellSnapshotJournalWriter.append_many()`.

- Le writer ouvre le fichier en append puis écrit les enregistrements un par un.
  Le compteur local `written` progresse après chaque ligne.
- Si une écriture ultérieure lève une exception, le gestionnaire ferme le
  fichier, mais le bloc `except` externe retourne systématiquement
  `written_count=0` et `dropped_count=attempted`.
- Les lignes déjà écrites restent pourtant dans le journal. Le résultat
  affirme donc à tort qu'aucun élément n'a été persisté ; un appelant qui
  retente le lot peut dupliquer les premiers enregistrements.
- Le mode strict propage l'exception mais n'annule pas non plus les lignes
  précédemment ajoutées. Le contrat est donc append partiel, pas transaction
  de lot. Le résultat best-effort doit refléter le nombre effectivement écrit
  avant l'erreur et distinguer les éléments non tentés des éléments rejetés.
- Les tests actuels couvrent un item invalide et un échec à l'ouverture du
  chemin, mais pas une erreur d'écriture après une première ligne réussie.

Défaut confirmé par inspection statique ; aucun code ni test modifié ou
exécuté.


## 5.69 CellSnapshot : immutabilité superficielle des métadonnées

Inspection de `context/cell_snapshot.py`.

- Le dataclass est gelé, mais `activity`, `load`, `freshness` et
  `provenance` conservent les mappings fournis par l'appelant. Aucun
  `MappingProxyType`, copie défensive ou gel récursif n'est appliqué.
- Les tuples `capabilities` et `needs` ne sont pas normalisés à la
  construction ; `interactions` peut contenir des mappings mutables.
- Un appelant peut donc modifier après construction les métadonnées d'un
  snapshot pourtant présenté comme immuable. `to_json_dict()` ne fait que
  copier superficiellement les mappings et ne neutralise pas les mutations
  imbriquées.
- C'est une frontière de contrat distincte de l'immutabilité d'`Event`,
  `EventRecord` et `ReplayEvent` déjà relevée : le gel du dataclass ne
  garantit pas celui de son graphe de données.
- Les tests consultés vérifient le gel de l'instance et les conversions
  JSONL, mais pas la mutation des mappings après construction.

Défaut confirmé statiquement ; aucun code ni test modifié ou exécuté.

## 5.70 Journaux Cell Lens : offsets texte présentés comme offsets octet

Les lecteurs `tail_cell_snapshot_jsonl()` et
`read_cell_transport_jsonl()` ouvrent les journaux en mode texte UTF-8,
puis exposent `tell()`/ `seek()` sous forme d'offsets documentés ou
utilisés comme offsets octet.

- En mode texte, `tell()` retourne un cookie de position opaque pour le
  flux, pas un contrat général d'offset octet portable.
- Les tests actuels utilisent des données dont les caractères sont
  essentiellement ASCII ; ils ne couvrent pas les titres ou métadonnées
  non-ASCII, pourtant autorisés et sérialisés avec `ensure_ascii=False`.
- Un offset issu de `Path.stat().st_size` est, lui, un nombre d'octets.
  Le mélanger à un cookie de flux texte n'est pas un contrat fiable.
- Le lecteur snapshot absorbe l'exception en best-effort et retourne une
  erreur ; le lecteur transport peut la propager directement. Une divergence
  de comportement existe donc aussi entre les deux surfaces.
- Le contrat doit choisir explicitement des offsets octet (lecture binaire,
  découpage des lignes puis décodage UTF-8) ou des cookies texte persistés
  sans les appeler offsets octet ni les mélanger à la taille fichier.

Défaut de contrat confirmé par inspection ; impact concret dépend des
caractères et des offsets utilisés. Aucun code ni test modifié ou exécuté.


## 5.71 R16-R28 à R16-R30 : tests de règles restés sur les anciens chemins documentaires

Inspection des tests :
- `tests/rules/test_scheduler_task_model_0287_r16_r28_rule.py` ;
- `tests/rules/test_scheduler_task_graph_0287_r16_r29_rule.py` ;
- `tests/rules/test_scheduler_task_admission_0287_r16_r30_rule.py`.

Les trois tests lisent d'abord les documents sous `doc/architecture/` et
`doc/code-rules/`. Ces six documents ne sont plus présents à ces chemins
actifs : les trois architectures sont conservées sous
`doc/history/architecture/` et les trois règles sous
`doc/history/code-rules/`. Les lectures historiques confirment que les
contenus attendus par les assertions existent bien dans l'archive.

Les modules Python correspondants existent toujours :
`src/kernel/scheduler_task_model.py`,
`src/kernel/scheduler_task_graph.py` et
`src/kernel/scheduler_task_admission.py`. Les assertions de pureté et de
structure source ne sont toutefois pas atteintes par ces tests lorsque la
lecture du premier document actif lève `FileNotFoundError`.

**Classement A2 : dérive de tests documentaires après archivage**, et non
preuve d'une absence des modules ni, à elle seule, d'un défaut de leur
implémentation. Ces tests vérifient des chemins documentaires historiques
qui ne correspondent plus à l'organisation active. La correction éventuelle
devra respecter la politique de consolidation documentaire : adapter les
tests à l'emplacement d'archive ou à un contrat documentaire actif, sans
restaurer automatiquement six fichiers historiques à la racine active.

Cette tranche couvre trois fonctions de test explicitement inspectées
(une dans r16-r30, deux dans r16-r29 et trois dans r16-r28). Aucun code ni
test n'a été modifié ou exécuté.


## 5.72 Publication du rapport Git : chemin racine et confinement effectif

Inspection de `GitOperationalReportPublisher` et de ses tests.

- Le constructeur rejette les chemins absolus et les composants `..`, mais accepte `""` et `"."` : `Path("")` et `Path(".")` désignent le worktree lui-même. `publish()` peut alors écrire un fichier temporaire à la racine puis exécuter `git add -- .`. Le contrôle `staged_after` détecte ensuite les chemins inattendus, mais seulement après avoir modifié l'index et potentiellement indexé des changements étrangers. Le contrôle tardif ne protège donc pas l'index.
- Un chemin contenant un répertoire symbolique peut également résoudre hors du worktree malgré l'absence de `..`. Le contrôle de confinement lexical n'établit pas le confinement de la cible effective ; les parents existants doivent être résolus et la cible finale contrôlée avant toute écriture.
- Le contrôle initial de l'index puis le `git add` ne sont pas atomiques. Une autre opération Git peut indexer un fichier entre les deux. Le contrôle post-stage évite alors le commit étranger, mais laisse cet index modifié ; le publisher doit au minimum restaurer uniquement les changements qu'il a lui-même introduits, ou documenter une exclusivité d'accès au worktree.
- Les tests actuels vérifient la publication nominale, le refus de changements déjà indexés et la reprise d'un push échoué. Ils ne couvrent ni les chemins vides/racine, ni l'évasion par lien symbolique, ni la préservation exacte de l'index après un rejet post-stage.

**Classement A2 : défaut confirmé de validation du chemin racine**, avec risques complémentaires de confinement symbolique et de concurrence sur l'index. Le publisher ne doit jamais pouvoir transformer un chemin de rapport en racine du worktree ; le rejet doit intervenir avant création de fichier, écriture ou staging. Aucun code ni test n'a été modifié ou exécuté.


## 5.73 Producteurs cellulaires : validation incomplète des intervalles

Inspection de `KernelTelemetry`, `LinuxHardwareCollector` et des tests de producteurs.

- Les deux méthodes `start(..., interval_seconds=...)` vérifient seulement `interval_seconds <= 0`. En Python, `True` est accepté comme 1 seconde, tandis que NaN et l'infini positif passent également ce contrôle. Un intervalle NaN peut entraîner une boucle de publication sans temporisation effective selon le comportement du loop asyncio ; l'infini peut immobiliser le cycle de publication. Les valeurs doivent être des nombres réels finis, strictement positifs, en excluant explicitement les booléens.
- `KernelTelemetry.to_cell_state()` et `publish_cell_state()` acceptent aussi un intervalle sans validation, puis l'exposent comme `sample_interval_seconds`. La garantie doit donc être portée par le contrat commun, pas seulement par `start()`.
- Les tests vérifient la publication d'un état et le cycle nominal start/stop attendu par une ancienne composition Scheduler. Ce dernier test est déjà classé comme incompatible avec la composition passive actuelle 0289 ; il ne justifie pas de transférer la gestion périodique au Scheduler. Les tests consultés ne couvrent pas les intervalles booléens, NaN ou infinis.
- Le collecteur matériel conserve explicitement l'état de capacité Scheduler à `unknown` et ne déduit pas la capacité d'exécution des métriques physiques. L'observateur Linux reste déclenché par l'activité cellulaire et ne doit pas être transformé en polling permanent pour satisfaire le test historique.

**Classement A2 : défaut confirmé de validation numérique des paramètres de publication**, distinct de la décision d'architecture sur la propriété du cycle de vie. Aucun code ni test n'a été modifié ou exécuté.


## 5.74 Contrats Replay : immutabilité superficielle et budget typé

Inspection des contrats `contracts.replay`, du lecteur, du sandbox et des tests associés.

- Plusieurs dataclasses `frozen=True` conservent directement les conteneurs reçus : `EventLogSnapshot.records`, `ReplayPlan.events`, `ReplayScenario.tags`, `ReplaySandboxConfig.allowed_types/denied_types` et les champs équivalents de `ReplayScenario`. Un appelant peut donc fournir une liste ou un set mutable puis modifier le contenu après construction. Le gel de l'attribut ne garantit pas l'immuabilité du graphe.
- `EventRecord.metadata` et `ReplayEvent.metadata` acceptent également une Mapping mutable sans copie défensive au niveau du contrat. Le lecteur enveloppe une copie superficielle dans MappingProxyType, mais les constructions directes restent mutables et les valeurs imbriquées restent partagées. Ce point prolonge le constat 5.71 : l'immutabilité est actuellement dépendante du chemin de construction.
- `ReplaySandboxConfig.max_events` et `ReplayScenario.max_events` ne vérifient que `<= 0`. Les booléens (notamment `True`) et les nombres non entiers positifs passent malgré l'annotation `int`. Le budget d'événements doit être un entier strictement positif, booléens exclus. Même contrôle dans les deux contrats pour éviter une divergence entre exécution directe et scénario.
- Les tests actuels vérifient le gel de l'affectation d'un champ ReplayPlan, mais pas la mutation des conteneurs fournis au constructeur, des métadonnées imbriquées ni les types invalides du budget.
- Le sandbox demeure une simulation synchrone et isolée : handlers explicites, représentation textuelle des payloads, aucun Event vivant reconstruit, aucune publication EventBus ni réinjection Scheduler. Ces frontières sont cohérentes et ne doivent pas être élargies par un correctif d'immutabilité.

**Classement A2 : défaut confirmé d'immuabilité transitive des contrats Replay et validation incomplète du budget.** Définir une politique cohérente de copie/freeze des conteneurs à la construction, sans prétendre rendre arbitrairement immuables les objets opaques imbriqués ; valider le budget comme entier strictement positif. Aucun code ni test n'a été modifié ou exécuté.


## 5.75 Correctif de portée — coercition PID avant validation

Relecture ciblée du chemin statique de `LinuxProcessCollector` après le constat 5.72.

- Le constructeur construit `component_refs_by_pid` avec `int(pid)` avant d'exécuter le contrôle `isinstance(pid, bool)`. La conversion transforme donc `True` en `1` et `False` en `0` : le contrôle booléen ultérieur ne peut plus reconnaître la valeur d'origine. Le chemin statique accepte ainsi `True` comme PID 1, contrairement à la conclusion initiale de 5.72.
- La coercition accepte aussi des clés chaînes numériques et tronque les flottants convertibles, au lieu d'exiger un PID entier strict. Le chemin dynamique `component_refs_provider` répète la conversion `int(pid)` sans validation préalable, puis omet aussi la validation des références typées déjà appliquée au constructeur.
- La validation doit porter sur les valeurs originales avant toute normalisation : type entier strict (booléen exclu), PID strictement positif, séquences de références textuelles et préfixes autorisés identiques pour les deux sources statique et dynamique.

**Rectification A2 : le défaut touche les deux chemins, statique et dynamique.** Le diagnostic précédent qui présentait le constructeur statique comme correctement protégé était erroné, car il ne tenait pas compte de l'ordre coercition/validation. Aucun code ni test n'a été modifié ou exécuté.


## 5.76 Service OpenRC — attente auxiliaire et enveloppe de reçu

Relecture de `AutonomousSchedulerOpenRcService.run()` et de son reçu.

- Le service crée une tâche auxiliaire `stop_task = create_task(stop_event.wait())` avant d'attendre la première fin entre cette tâche et `scheduler_task`. Le nettoyage de `stop_task` est placé uniquement sur le chemin nominal après `asyncio.wait()`. Une annulation externe pendant l'attente, ou une terminaison prématurée du Scheduler qui déclenche une exception, passe dans `finally` sans annuler ni joindre la tâche auxiliaire. Cela laisse une tâche d'attente orpheline. Le nettoyage doit couvrir tous les chemins de sortie, sans transférer à OpenRC l'autorité d'orchestration des composants.
- `AutonomousSchedulerReceipt` est une dataclass gelée et sa fabrique normale enveloppe `boundaries` dans `MappingProxyType`. Toutefois, le constructeur public accepte toute Mapping sans copie défensive, et `to_mapping()` retourne une vue externe gelée dont la valeur `boundaries` est un dictionnaire mutable. L'immuabilité annoncée n'est donc pas transitive, tant à la construction directe qu'à la conversion.
- Les tests actuels couvrent le démarrage/arrêt nominal et l'absence de polling ; ils ne couvrent pas l'annulation externe pendant l'attente, la terminaison prématurée avec tâche auxiliaire active, ni la mutation imbriquée du reçu.

**Classification :** défaut de nettoyage asynchrone confirmé ; défaut d'immuabilité superficielle confirmé. La correction doit rester locale au service et au contrat du reçu, sans nouveau gestionnaire de cycle de vie. Aucun code ni test n'a été modifié ou exécuté.


## 5.77 Télémétrie Scheduler — dénominateur des latences

Relecture croisée de `KernelTelemetry` et de la boucle `Scheduler.run()`.

- `record_dispatch_success()` et `record_dispatch_error()` ajoutent tous deux les latences de file et de dispatch aux totaux correspondants.
- Les propriétés `average_queue_latency_ns` et `average_dispatch_latency_ns` divisent pourtant ces totaux par `events_dispatched` uniquement. Les événements en échec contribuent donc au numérateur mais pas au dénominateur : dès qu'un dispatch échoue, les moyennes publiées ne représentent plus la moyenne des opérations mesurées.
- Le contrat doit choisir explicitement son périmètre : soit moyenne de toutes les tentatives (succès + échecs), soit moyenne des seuls succès avec des totaux séparés. Le choix doit être identique pour latence de file et latence de dispatch, et documenté dans `TelemetrySnapshot`.
- Ce point ne remet pas en cause la distinction entre compteurs Scheduler et métriques physiques ; `KernelTelemetry` reste un composant de télémétrie du noyau, sans déduction de capacité matérielle.

**Classification :** défaut de calcul confirmé lorsque des dispatchs échouent. Aucun code ni test n'a été modifié ou exécuté.


## 5.78 Cell Transport Event — validation stricte et immuabilité des séquences

Relecture du contrat `CellTransportEvent` utilisé par le journal de transport Cell Lens.

- `issue_number` et `cycle_ordinal` vérifient l'exclusion de booléens et la borne minimale, mais ne vérifient pas `isinstance(value, int)`. Une valeur flottante positive telle que `1.5` satisfait donc le contrôle alors que le contrat et la sérialisation les présentent comme des entiers. Une valeur d'un type non comparable peut au contraire déclencher un `TypeError` accidentel plutôt qu'une erreur de validation stable.
- Les champs annotés tuples (`data_handle_ids`, `component_refs`) sont consommés directement dans `__post_init__`, sans copie ni normalisation. Un appelant peut fournir une liste mutable au constructeur public d'une dataclass gelée ; la mutation ultérieure de cette liste modifie le contenu logique de l'événement après validation. Le chemin `from_mapping()` construit des tuples, mais ne protège pas la construction directe.
- La validation de `component_refs` contrôle le préfixe mais pas le type de conteneur, et la validation de doublons ne remplace pas une copie défensive. Il faut normaliser les séquences en tuples avant validation, puis appliquer les validations de types strictes sur les valeurs normalisées.

**Classification :** défaut de validation typée et défaut d'immuabilité superficielle confirmés sur le contrat public. Ce contrat reste une projection d'observation de métadonnées ; il ne transporte ni payload ni autorité d'exécution. Aucun code ni test n'a été modifié ou exécuté.


## 5.79 CellSnapshot et CellObservationEvent — immuabilité transitive et nombres finis

Relecture des contrats d'observation Cell Lens et de leur lecteur JSONL.

- `CellSnapshot` vérifie correctement que `score`, `age` et `cost` sont numériques finis (en rejetant bool), ainsi que les bornes non négatives de l'âge et du coût. En revanche, ses mappings `activity`, `load`, `freshness`, `provenance` sont conservés sans copie défensive ; les tuples annotés `capabilities`, `needs` et `interactions` ne sont pas normalisés. Des dictionnaires/listes fournis par l'appelant peuvent donc modifier après construction un snapshot pourtant déclaré gelé.
- `CellObservationEvent` vérifie les bornes de `age` et `cost` par simple comparaison, mais ne valide pas les types numériques ni leur finitude ; `score` n'est pas validé. Booléens, NaN et infinis peuvent donc passer la construction (ou produire des résultats incohérents lors de la conversion). Le champ facultatif `lifecycle_state` n'est pas validé à la création ; une valeur invalide ne sera rejetée qu'au moment de `to_cell_snapshot()`.
- Le lecteur JSONL accepte `limit`, `offset` et `max_lines` via des comparaisons de bornes seulement. Les booléens et les flottants positifs ne sont pas rejetés comme types inappropriés ; un flottant de limite peut en outre conduire à lire un nombre de lignes inattendu. La validation doit imposer les entiers stricts avant tout accès fichier/seek.

**Classification :** immuabilité transitive défectueuse pour `CellSnapshot`, validation numérique incomplète pour `CellObservationEvent`, et validation de paramètres de lecture trop permissive. Le journal reste une projection de lecture/visualisation, sans autorité d'orchestration. Aucun code ni test n'a été modifié ou exécuté.
