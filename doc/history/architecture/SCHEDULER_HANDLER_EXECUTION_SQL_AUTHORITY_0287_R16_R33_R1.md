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


## Reprise après interruption — inventaire cohérent des tentatives actives

L'inventaire SQL des tentatives RUNNING est une photographie en lecture seule,
bornée et groupée : une seule requête joint le reçu de lancement, la tentative,
la tâche, la réservation et la commande. Il ne modifie aucun état et ne libère
aucune ressource.

Un candidat n'est exploitable pour la reprise que si les cinq identités
concordent : la tentative et la tâche sont toutes deux RUNNING, la réservation
est toujours active, la commande est RUNNING et son claim appartient au
Scheduler propriétaire. Toute divergence ferme l'inventaire au lieu de
masquer la ligne ou de proposer une relance. Les anciennes frontières
d'exécution `unknown` restent visibles pour permettre une réconciliation
explicite du provider ; elles ne constituent jamais une preuve de fermeture.

Le scan de plusieurs tentatives conserve un coût d'une lecture SQL, indépendant
du nombre de candidates dans la limite configurée. Cette étape ne décide ni
d'une reprise, ni d'une clôture, ni d'une libération : ces décisions nécessitent
encore le retour du provider propriétaire et l'autorité atomique du Scheduler.


## Contrat de retour du provider propriétaire

Le binding canonique expose une interrogation facultative du propriétaire via
le closer déjà injecté. Le retour est typé et corrélé à la référence de
tentative, au provider et à la frontière d'exécution. Les états possibles sont
`active`, `closed` et `unknown`. L'absence de capacité de réconciliation,
notamment pour les anciennes frontières `unknown`, produit `unknown` ; elle
n'est jamais interprétée comme une fermeture.

Un retour `closed` exige une référence et un digest de preuve durable du
provider. Les états `active` et `unknown` ne peuvent porter de preuve de
fermeture. Cette interrogation est strictement en lecture seule : elle ne
termine pas la tâche, ne modifie pas la tentative et ne libère aucune ressource.
Le raccordement du résultat prouvé à une transition terminale et à la
transaction SQL atomique reste l'étape suivante.
