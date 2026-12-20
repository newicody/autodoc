# Règle r16-r33-r1

1. Persister l’issue du handler et l’état durable de la réservation dans une transaction atomique.
2. Comparer le lancement, les versions de tâche et tentative, le Scheduler propriétaire et les digests.
3. Enregistrer séparément résultat, échec ou interruption dans des tables relationnelles.
4. Rendre le rejeu exact idempotent et rollbacker toute divergence.
5. Ne pas choisir la tâche suivante avant le commit durable.
6. N’utiliser ni JSON/JSONL, ni Dispatcher, ni EventBus comme autorité.
7. VisPy reste observation-only.
8. Lorsque `close_succeeded=false`, persister l’issue terminale sans appeler la libération des ressources ; conserver la réservation active et le compteur d’inventaire inchangé.
9. Dans ce cas, le reçu porte `released_at=''` ; ce champ vide signifie qu’aucune libération n’a eu lieu. Le rejeu restitue ce même reçu et ne libère rien.
10. Ne libérer ultérieurement qu’après preuve de fermeture/réconciliation du provider propriétaire et décision atomique du Scheduler. Timeout, échéance ou annulation ne constituent pas cette preuve.

11. Charger en une lecture groupée la réservation, ses exigences et les lignes d'inventaire ; conserver la validation de chaque ligne et les UPDATE conditionnels atomiques.
12. Le nombre de SELECT de préparation de libération ne doit pas croître avec le nombre de ressources réservées.
