# Aptitudes techniques des scientifiques

## Portée

Une aptitude technique décrit la capacité durable d'un scientifique à utiliser
une capacité fonctionnelle fournie par un composant MissiPy. Elle complète les
compétences scientifiques (domaines, méthodes, mathématiques, physique,
statistiques) sans les confondre avec elles.

Exemples d'opérations : produire un rendu avec VisPy, construire ou contrôler
un maillage, préparer un calcul dans SALOME, configurer et lancer un solveur,
exploiter un outil de calcul mathématique ou analyser une sortie de simulation.

## Référence stable et indépendance du laboratoire

Le contrat `ResearchScientistComponentAptitude` référence
`component-capability:`, identifiant fonctionnel stable du contrat de capacité
d'un composant. Il ne référence ni une instance `component:` installée, ni un
laboratoire, ni une session d'exécution. Le catalogue formel de ces capacités
reste à définir dans son propre périmètre ; le contrat scientifique ne crée pas
un registre parallèle.

L'aptitude enregistre :
- les opérations maîtrisées, sous forme d'identifiants stables ;
- un niveau de pratique (basic, intermediate, advanced, expert) ;
- les preuves et l'évaluation éventuelle ;
- les versions compatibles lorsqu'une aptitude dépend de différences de
  versions significatives.

Le niveau décrit une aptitude documentée, pas une autorisation d'exécution.
L'absence de version contrainte signifie que le contrat ne formule pas de
restriction de version ; elle ne garantit pas une compatibilité universelle.

## Disponibilité, accès et qualification

Trois questions restent séparées :

1. **Aptitude portable** : le scientifique sait-il effectuer les opérations
   demandées sur cette capacité fonctionnelle, au vu de ses preuves ?
2. **Disponibilité locale** : le laboratoire possède-t-il une instance
   opérationnelle et compatible, avec les données et ressources requises ?
3. **Qualification pour la tâche** : l'évaluation à la demande confirme-t-elle
   que ce scientifique peut effectuer cette tâche dans ce laboratoire, avec
   ces contraintes et ces preuves ?

Une aptitude n'installe pas un composant, ne lui donne pas accès et ne vaut
jamais qualification locale. Le laboratoire fournit l'environnement, les
instances, les autorisations et les ressources. Le Scheduler B conserve
l'admission et l'orchestration ; les échanges des composants continuent
d'utiliser l'EventBus existant et le transport cellulaire memfd.

## État du contrat

Le contrat pur est ajouté à `src/contracts/research_scientist.py`.
Il reste stdlib-only, immuable, sans IO ni orchestration. Le préfixe
`component-capability:` constitue ici une référence typée vers le futur
descripteur fonctionnel stable ; il ne prétend pas qu'un catalogue universel
de capacités de composants est déjà implémenté.

## Revue Code Rules

Revue effectuée : `code_rule_review: done`.
Mise à jour normative : `code_rule_update_required: false`.

Le contrat suit les règles existantes : bibliothèque standard uniquement,
dataclass immuable à slots, références typées, validation à la construction,
mapping explicite et absence d'IO, de dépendance runtime ou d'orchestration.
Les tests de contrat vérifient la référence fonctionnelle stable, les
opérations uniques et la séparation avec l'instance locale et la qualification.

## Qualification à la demande

La qualification est distincte de l'aptitude portable et de la disponibilité
locale. Une demande `ResearchScientistQualificationRequest` lie explicitement
un scientifique, un laboratoire, une tâche Scheduler, une capacité
fonctionnelle stable, les opérations exigées, les preuves, une politique
d'évaluation versionnée, une révision et un digest du contexte, ainsi que le
digest du contexte local du laboratoire.

L'évaluation produit un enregistrement immuable
`ResearchScientistQualificationAssessment`, lié à la demande. Elle conserve
la décision (approved, rejected, conditional ou inconclusive), l'évaluateur,
les preuves effectivement évaluées, la justification, la date et une
éventuelle échéance. Une nouvelle évaluation peut superséder la précédente
sans réécrire l'historique.

La qualification est bornée au triplet scientifique / laboratoire / tâche,
à la capacité et au contexte évalués. Elle ne se transfère pas automatiquement
à un autre laboratoire, une autre tâche, une autre capacité ou une nouvelle
révision de contexte. Les connaissances et expériences portables du
scientifique peuvent alimenter l'évaluation, mais ne la remplacent pas.

Une décision de qualification n'est pas une autorisation d'exécution. La
disponibilité du logiciel, les droits d'accès, les ressources et la politique
d'admission restent des faits et décisions distincts sous l'autorité du
laboratoire et du Scheduler B.

## État de réalisation — lots 3A et 3B

Les contrats purs sont définis dans
`src/contracts/research_scientist_qualification.py`. Leur persistance est
implémentée dans `src/context/research_scientist_qualification_durable_0287.py` :
la demande est la racine d'un contexte de qualification, les évaluations sont
des objets immuables liés par révisions parentes et relations. La relecture
reconstruit l'historique complet à partir de la référence de demande. Ces
fonctions passent exclusivement par le client PostgreSQL cellulaire existant ;
elles n'ajoutent ni table, ni store, ni EventBus, ni Scheduler. Le parcours
live opt-in utilise le Scheduler B/OpenRC canonique.

Code Rules : revue effectuée ; aucune mise à jour normative requise
(`code_rule_review: done`, `code_rule_update_required: false`). Le lot
réutilise les dataclasses immuables, références typées, validation à la
construction et mappings explicites déjà prescrits.
