# Admission des tâches Scheduler — 0287 r16-r30

Cette unité ajoute le calcul pur des budgets, priorités effectives, ressources,
échéances et reprises. Elle se place après le modèle de tâches r16-r28 et le
graphe r16-r29, mais avant toute exécution réelle de handler.

## Frontière

```text
SchedulerTask ready
+ budget global de commande
+ budget de tâche
+ politique d’équité
+ politique de retry
+ profil de ressources résolu
+ photographie de disponibilité
    ↓
SchedulerTaskAdmissionPlan immuable
    ↓
aucun effet appliqué dans r16-r30
```

PostgreSQL reste l’autorité durable des commandes, tâches, budgets, états et
réservations réellement appliquées. `/dev/shm` et ControlProxy resteront le plan
de données rapide. Cette unité n’ajoute aucune file JSON ou JSONL.

## Responsabilités couvertes

- budget maximal d’étapes Scheduler par commande ;
- budget maximal de visites de spécialistes ;
- budget de tentatives et timeout par tâche ;
- échéance de commande et échéance calculée de tentative ;
- backoff de retry entier, déterministe et borné ;
- priorité effective avec vieillissement contrôlé pour la prévention de famine ;
- boost d’échéance explicite ;
- profils de ressources typés ;
- réservation proposée, immuable et digestée ;
- ordre stable entre tâches de même priorité ;
- motifs typés `admitted`, `deferred` et `rejected`.

## Première photographie des autorités SQL — 17 décembre 2026

Le composant PostgreSQL existant expose maintenant l'opération cellulaire
`scheduler.task.admission.inputs.read`, consommée par
`PostgreSqlCellClient.load_task_admission_inputs()`. Elle retourne un
`SchedulerTaskAdmissionSqlSnapshot` immuable contenant :

- les plafonds SQL de la commande (étapes, visites de spécialistes et durée) ;
- la consommation déjà persistée et la référence de budget ;
- l'horodatage durable de claim/démarrage ;
- la photographie triée de l'inventaire de ressources
  (`resource_ref`, `capacity`, `reserved`), bornée à 256 entrées.

La lecture exige que la commande soit `claimed` ou `running` et que
`claimed_by` corresponde au Scheduler demandeur. Elle est read-only : aucun
état de budget, inventaire, réservation ou plan n'est modifié. Les réservations
réelles restent vérifiées atomiquement au commit du lancement.

**Cette photographie ne constitue pas encore une admission.** Elle ne fournit
pas les valeurs des politiques timeout/retry/fairness ni les besoins détaillés
des profils de ressources. Le cycle READY ne peut pas fabriquer ces valeurs
depuis de simples références `timeout-policy:`, `retry-policy:` ou
`resource-profile:`. Les contrats/descripteurs ou la configuration déjà
autorisée doivent devenir leur source explicite avant de construire le
`SchedulerTaskAdmissionCandidate` et d'appeler le planner dans le cycle
Scheduler canonique.

## Exclusions

Le planificateur ne démarre pas le Scheduler, ne modifie pas `Scheduler.run()`,
ne réclame rien dans PostgreSQL, ne réserve aucune ressource réelle, ne publie
aucun événement et aucun handler n’est exécuté. Le Dispatcher historique n’est
pas appelé. Le laboratoire et les spécialistes ne sont pas lancés.

L’EventBus et PassiveSupervisor restent des surfaces d’observation.
VisPy reste observation-only. La future mémoire temporelle VisPy pourra
conserver ou agréger les apparitions et disparitions d’objets, mais elle ne
modifiera jamais une décision d’admission.
