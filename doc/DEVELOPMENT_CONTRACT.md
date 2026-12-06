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

### Jusqu'où Ruff et Pyright doivent faire respecter le modèle

Ruff et Pyright sont des contrôles généraux de qualité Python. Ils ne remplacent
pas les règles architecturales propres au projet. La conformité doit être
obtenue par trois niveaux complémentaires, sans créer un framework parallèle :

1. **Ruff** : formatage uniforme, imports, erreurs Python courantes, règles de
   qualité et conventions sélectionnées. Les règles doivent rester cohérentes
   avec le style documenté ; éviter les exclusions globales qui masqueraient
   des problèmes.
2. **Pyright en mode strict** : annotations explicites, types de paramètres et
   retours, contrôle des valeurs optionnelles, inférence et génériques,
   détection des types inconnus et limitation des `Any`. Toute exception doit
   être locale, motivée et aussi étroite que possible.
3. **Tests de règles du dépôt** : conserver et étendre les tests AST/contrats
   existants, notamment `tests/rules/test_code_rule_compliance.py`, pour
   exprimer les invariants que Ruff/Pyright ne comprennent pas.

Les règles MissiPy à rendre exécutables comprennent notamment :

- frontières d'import entre noyau, contrats, runtime, composants et adaptateurs ;
- Scheduler sans dépendance directe vers les domaines ou backends interdits ;
- contrats de données immuables lorsque la règle l'exige ;
- dépendances externes autorisées uniquement aux frontières déclarées ;
- hooks Python limités à l'instrumentation et aux mécanismes explicitement prévus ;
- usage ciblé et cohérent des accesseurs/mutateurs, propriétés, descripteurs,
  proxys et hooks d'accès, conformément aux responsabilités décrites dans
  `code_rule.md` ;
- absence d'accès direct entre composants lorsque le contrat impose un passage
  par le mécanisme cellulaire/événementiel ;
- effets de bord confinés aux adaptateurs et frontières prévues ;
- séparation Command / Policy / use-case / Result lorsque cette structure est
  prescrite par la règle concernée.

Ne pas demander à Ruff ou Pyright de décider de la propriété du cycle de vie,
de l'autorité du Scheduler ou de la sémantique de l'EventBus : ces règles
nécessitent des contrôles architecturaux spécifiques et des tests de contrat.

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


## 6. Plan d'analyse et progression

| Étape | Travail | État | Critère de sortie |
|---|---|---|---|
| A | Établir le HEAD, les références normatives et les premières surfaces du runtime | Terminé pour le premier périmètre | Sources et commit de base identifiés |
| A2 | Identifier les tâches délégables à des bibliothèques ou applications existantes, en comparant aussi les mécanismes natifs Python et le modèle objet | Arbitrages initiaux effectués ; matrice détaillée et audit Ruff/Pyright/tests AST à compléter | Matrice par tâche : solution actuelle, alternative, bénéfice, coût, risques, décision et critères d'adoption |
| B | Reconstituer l'historique du modèle objet, de `ComponentProxy`, du loader et de la composition Scheduler/Launcher | En attente de clôture A2 | Évolution documentée par commits et différences vérifiables |
| C | Réconcilier les règles historiques, les décisions récentes et les diagrammes | À faire | Matrice des règles applicables, obsolètes ou contradictoires |
| D | Inventorier dans le code les hooks, propriétés, descripteurs, métaclasses, accès dynamiques, fabriques et instanciations | À faire | Inventaire par fichier/classe avec preuves |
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

Poursuivre A2 en examinant les tâches réelles et les mécanismes déjà présents
dans le dépôt : compléter la comparaison des alternatives, cartographier les
règles AST/contrats, préciser la stratégie Ruff/Pyright et auditer le modèle
objet natif (accès aux attributs/propriétés, descripteurs, hooks, proxys et
délégation). Pour chaque tâche, conclure : conserver, déléguer, remplacer ou
écarter, avec preuves et limites. Aucune modification du code ni dépendance
nouvelle avant clôture de l'audit et validation du plan global. Après validation
de la matrice A2, reprendre B.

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
