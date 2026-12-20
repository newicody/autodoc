# Autorité SQL de fin d’exécution — 0287 r16-r33-r1

L’issue typée du handler est persistée avec la tentative terminale, la tâche,
la transition et le résultat/échec/interruption dans une transaction unique.
La réservation est libérée dans cette transaction **uniquement lorsque le reçu
de fermeture confirme `closed=true`**. PostgreSQL reste l’autorité durable.
Le Scheduler décide seulement après commit de la suite du graphe.

En cas d’échec de fermeture ou d’incertitude (`close_succeeded=false`),
l’issue métier peut être enregistrée, mais la réservation reste active, le
compteur `reserved` de l’inventaire n’est pas décrémenté et le reçu porte
`released_at=''`. Le rejeu restitue ce même reçu sans libération implicite.
Cette conservation bloque une réadmission concurrente sur des ressources dont
la libération physique n’est pas prouvée. Une libération ultérieure exige une
preuve de fermeture/réconciliation fournie par le propriétaire de la frontière,
puis une décision atomique du Scheduler ; une expiration ou un timeout ne suffit
pas.

Aucun JSON ou JSONL interne. Aucun Dispatcher, EventBus, laboratoire ou handler
supplémentaire. VisPy reste observation-only et projettera ultérieurement les
apparitions/disparitions persistantes.


## Réduction SQL — libération groupée des ressources

La clôture charge la réservation, toutes ses exigences et les lignes
correspondantes de l'inventaire par un SELECT avec jointures externes. Le coût
de lecture de la phase de libération est constant (un SELECT), y compris pour
une réservation sans exigence ou avec plusieurs ressources. Une exigence sans
ligne d'inventaire reste une incohérence bloquante. Les mises à jour
conditionnelles de chaque ressource et le changement d'état de la réservation
restent distincts et atomiques dans la transaction de clôture.
