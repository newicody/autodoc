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

## 6. Plan d'analyse et progression

| Étape | Travail | État | Critère de sortie |
|---|---|---|---|
| A | Établir le HEAD, les références normatives et les premières surfaces du runtime | Terminé pour le premier périmètre | Sources et commit de base identifiés |
| B | Reconstituer l'historique du modèle objet, de `ComponentProxy`, du loader et de la composition Scheduler/Launcher | En cours | Évolution documentée par commits et différences vérifiables |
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

Poursuivre l'étape B : reconstruire l'évolution historique de `ComponentProxy`,
du chargement et de l'instanciation des composants, puis confronter chaque
changement aux règles et décisions applicables.

Ne pas commencer les corrections avant que les étapes B à F aient produit une
matrice de conformité et que le plan de remise en conformité ait été validé.
