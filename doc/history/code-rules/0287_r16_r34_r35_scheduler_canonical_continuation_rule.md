# Règle 0287 r16-r34/r16-r35 — continuation du Scheduler canonique

- Exiger un Scheduler canonique déjà actif ; ne jamais en créer un dans le tick.
- Relire l’autorité PostgreSQL après chaque commit de fin de handler.
- Promouvoir les tâches `ready` par le graphe typé et committer la promotion
  avant l’exécution.
- Borner chaque tick par un nombre explicite d’étapes compris entre 1 et 64.
- Réutiliser le pipeline injecté admission→lancement→handler→fin ; ne pas le
  dupliquer dans la boucle.
- Ne pas appeler un Dispatcher applicatif, ne pas ajouter de manager, daemon,
  file JSON ou JSONL.
- Refuser une étape qui ne fait pas avancer durablement la tâche exécutée.
- Laisser au Scheduler seul le choix de la prochaine tâche.
- Garder EventBus, PassiveSupervisor et VisPy observation-only.

- Examiner l'ensemble des tâches READY via le sélecteur d'admission injecté ;
  ne jamais substituer la première priorité persistée au résultat fairness.
- Autoriser exactement une admission par tick ; ne pas lancer plusieurs handlers
  en parallèle ni réutiliser un plan après un commit de lancement.
- Transmettre au runner la sélection et le plan exacts ; ne pas recalculer
  l'admission dans le pipeline transactionnel.
- Une sélection sans tâche admise termine le tick au repos ; elle ne lève pas
  d'exception et ne répète pas la même tâche en boucle.
- Relire PostgreSQL après l'unique exécution et conserver le digest du plan
  d'admission dans le rapport de cycle.


- Regrouper les lectures de dépendances, contextes et preuves pour toutes les
  tâches du graphe ; ne pas effectuer trois SELECT par tâche.
- Charger en une fois les membres des barrières et les règles des portes de
  branche ; le nombre de lectures ne doit pas croître avec leur cardinalité.
- Agréger en une lecture les transactions de promotion, lancement et clôture.
- Conserver sans changement le contrôle de version/digest avant promotion,
  les mutations conditionnelles, le reçu transactionnel et le readback après
  commit. Une réduction des SELECT ne justifie pas de relâcher le CAS.
- Couvrir le coût de lecture par un test de comptage qui vérifie un nombre
  constant de SELECT pour un graphe avec plusieurs tâches et relations.


- Conserver au plus un snapshot immuable du graphe pour la commande active
  dans l'instance du cycle canonique ; le réutiliser au tick suivant plutôt
  que recharger le même snapshot.
- Remplacer le cache après chaque promotion validée et après la relecture SQL
  réussie qui suit une exécution.
- Invalider le cache au changement de commande/Scheduler, à l'arrêt du
  Scheduler et après toute erreur de commit, d'exécution ou de relecture.
- Une nouvelle instance ou un redémarrage repart sans cache et réhydrate
  PostgreSQL. Le cache ne devient jamais une autorité de reprise.
- Garder la relecture SQL complète après exécution et les contrôles atomiques
  des transactions d'admission, de lancement et de clôture ; cette tranche
  supprime uniquement la relecture immédiate au début du tick suivant.

- Fusionner l'enregistrement du graphe et le résumé des transactions dans
  une seule requête SQL de reconstruction ; conserver le comptage global et
  le tri exact par horodatage puis référence de transaction décroissants.
- Le readback complet après promotion reste obligatoire : il réconcilie le
  graphe durable, la révision et la transaction source ; ne pas le remplacer
  par une reconstruction locale des seules mutations.
- Couvrir le budget maximal de neuf SELECT d'un snapshot avec relations,
  ainsi que le comptage et le départage déterministe des transactions.

