# Frontière EventBus du contexte opérationnel du Scheduler

**Branche :** docs/unification-027x  
**Statut :** décision d'architecture et cible de migration ; le raccordement
général des publications d'état n'est pas encore réalisé.

## Décision

Le contexte opérationnel courant appartient au composant qui détient les
faits. Chaque composant maintient localement son état, ses activités, ses
capacités, ses besoins, ses tâches en cours, ses résultats provisoires et la
fraîcheur de ses informations. Il publie les changements utiles sur l'EventBus
canonique et répond à une demande de snapshot lorsqu'un consommateur rejoint
le flux ou doit se réconcilier.

Le Scheduler reçoit ces messages et conserve une vue opérationnelle dérivée
en mémoire. Cette vue lui permet de prendre ses décisions de sélection,
d'admission et de cadence sans interroger PostgreSQL pour découvrir à chaque
cycle l'état courant des autres composants. Le Scheduler ne devient pas pour
autant propriétaire de leurs faits : chaque producteur reste la source de son
propre état.

PostgreSQL est l'autorité durable, pas le mécanisme de communication
opérationnelle. Il conserve les commandes et leurs identités, les graphes
nécessaires à la reprise, les résultats et échecs validés, les transitions
durables, les budgets consommés, les réservations confirmées, les reçus et
les preuves transactionnelles. Il vérifie atomiquement les limites et
réservations lorsqu'une opération les engage. Il ne doit pas être interrogé
pour remplacer les messages de disponibilité, charge, capacité vivante,
activité ou contexte courant d'un composant.

Cette décision réutilise exclusivement Scheduler B, son EventBus, ses
ComponentProxy, ses contrats cellulaires, ses mécanismes de politique et
DataHandle/memfd. Elle n'ajoute ni EventBus, ni queue, ni registre, ni manager,
ni client SQL, ni connexion ni worker.

## État du raccordement constaté

Le transport cellulaire permet déjà les messages CELL_MESSAGE adressés et
diffusés. Les destinations *, all et broadcast livrent aux inbox des
composants abonnés, à l'exclusion du producteur. Les ComponentProxy exposent
des requêtes/réponses corrélées et une inbox propre à chaque composant. Les
gros payloads restent sur memfd et sont référencés par DataHandle.

Le contrat missipy.cell_state.v1 existe, mais il ne faut pas confondre son
existence avec un flux général d'évolution d'état :

- Le Scheduler publie ses observations de dispatch et l'inventaire de ses
  unités vers observer:cell-lens. Ces messages sont passifs et destinés à
  l'observation ; ils ne sont pas diffusés comme état métier aux autres
  composants.
- KernelTelemetry conserve les événements eBPF dans une mémoire bornée et
  expose des sélections par demandes cellulaires ciblées. Son tick ne publie
  pas automatiquement les états ou lots retenus.
- LinuxHardwareCollector met à jour ses échantillons dans sa mémoire locale
  et répond aux demandes de snapshot, métriques ou historique. Son tick ne
  diffuse pas automatiquement un état CellState.
- Les inbox des composants sont spécialisées (on_cell_message ou contrat
  équivalent). Il n'existe pas encore de raccord universel qui convertit
  chaque changement de contexte producteur en mise à jour versionnée de la
  vue opérationnelle du Scheduler et des composants abonnés.

Les appels à PostgreSQL passent eux aussi par le transport cellulaire
PostgreSqlCellClient → CELL_MESSAGE → EventBus → composant PostgreSQL.
Cela respecte la frontière de connexion et de worker SQL unique. Le problème
n'est donc pas que le Scheduler contourne EventBus pour parler à la base :
c'est que certaines opérations SQL servent à relire des faits opérationnels
qui devraient déjà être disponibles auprès de leurs composants propriétaires
ou dans la mémoire du Scheduler.

## Audit des opérations PostgreSQL du chemin Scheduler

Le client actuel expose les sept opérations de cycle et de transaction
ci-dessous, ainsi qu'une lecture distincte de la définition de commande :

| Opération | Rôle actuel | Orientation |
|---|---|---|
| get_command() | Hydrate la définition typée de la commande après son claim. | Lecture d'initialisation ; conserver l'objet en mémoire pendant la commande. |
| claim_or_resume_active() | Reprend une commande déjà active ou revendique la suivante. | Conserver au démarrage et lors d'une vraie reprise. |
| load_snapshot() | Reconstruit le graphe complet depuis les tables relationnelles. | Réduire les appels à l'initialisation/reprise et aux réconciliations nécessaires. |
| commit_promotion() | Valide durablement les promotions de tâches et leurs transitions. | Conserver le commit et son contrôle de révision ; éviter le rechargement complet après commit si le reçu suffit à actualiser la mémoire. |
| load_task_admission_inputs() | Lit budget de commande et inventaire de ressources pour l'admission. | Séparer limites durables et observations vivantes ; les changements de charge/disponibilité viennent des composants via EventBus. |
| commit_launch() | Valide tâche READY, budget, tentative et réservation dans une transaction. | Conserver comme barrière atomique d'autorité durable. |
| scan_running_attempts() | Lit un inventaire borné de tentatives en cours pour la récupération. | Conserver pour la reprise/récupération explicite ; ne pas en faire un poll de chaque tick. Son point d'appel exact doit être revalidé avant modification. |
| commit_outcome() | Persiste le résultat/échec, clôture l'état et libère conditionnellement la réservation après preuve de fermeture. | Conserver comme frontière durable, puis actualiser la mémoire et notifier les consommateurs sans recharger tout le graphe. |

### Redondances déjà établies dans le code

SchedulerCanonicalBoundedCycle.run() charge actuellement un snapshot complet
au début de chaque cycle. Après l'exécution d'une tâche, il relit encore le
snapshot complet pour constater la transition durable. La promotion du graphe
effectue, dans sa transaction, la lecture de version nécessaire à la
concurrence ; après le commit, le store appelle aussi load_snapshot() pour
reconstruire et vérifier le graphe complet une seconde fois.

Cette reconstruction charge les tâches et leurs dépendances, références de
contexte et preuves, puis les barrières, portes de branche, règles et résumé
des transactions. Le coût augmente avec le nombre de tâches et de relations.
Le snapshot passé au cycle et les reçus de commit contiennent déjà une partie
des données nécessaires à son actualisation en mémoire.

load_task_admission_inputs() est également appelé lors de la sélection des
candidats READY. Il fournit notamment les compteurs de budget et l'inventaire
de ressources. Les observations vivantes de charge et de disponibilité ne
doivent pas être recherchées dans PostgreSQL à chaque sélection. Le planner
peut utiliser une vue mémoire rafraîchie par événements ; la transaction
commit_launch() doit néanmoins revalider atomiquement l'état durable du
budget, la version de tâche et les réservations effectives.

### Répartition des responsabilités cible

| Information | Propriétaire / canal |
|---|---|
| État interne, activité, disponibilité et capacités vivantes d'un composant | Composant propriétaire ; mémoire locale et publications EventBus. |
| Contexte vivant partagé et dernière version connue des composants | Messages EventBus ; vue mémoire des consommateurs, dont le Scheduler. |
| Topologie et état durable du graphe, reprise de commande et historique des transitions | PostgreSQL, réhydraté à l'initialisation ou à la reprise. |
| Limites de budget, consommation engagée, réservations et concurrence | PostgreSQL ; validation transactionnelle au lancement et à la clôture. |
| Résultats, échecs, artefacts et preuves durables | PostgreSQL/CAS selon les contrats existants ; notifications cellulaires après validation. |
| Observation, statistiques et visualisation | Consommateurs passifs des événements ; aucune autorité de décision. |

La mémoire du Scheduler est donc une vue opérationnelle reconstruisible, pas
une base concurrente. La mémoire d'un composant reste la source de ses faits
vivants ; l'événement publié permet aux autres de réagir sans relire SQL.

## Contrat de publication à raccorder

Le raccordement doit rester minimal et réutiliser CELL_MESSAGE :

1. À son démarrage, un composant publie ou fournit son snapshot initial à ses
   abonnés/consommateurs concernés.
2. Lorsqu'un fait opérationnel significatif change, le composant publie une
   mise à jour sous sa propre identité.
3. Le message identifie le producteur et l'entité concernée, porte une révision
   monotone du producteur, l'heure d'observation, la fraîcheur et la
   provenance. La version du schéma ne doit pas être confondue avec la révision
   de l'état.
4. Le Scheduler et les autres consommateurs rejettent ou ignorent une
   révision plus ancienne que celle déjà appliquée. Une lacune ou un
   redémarrage déclenche une demande de snapshot au propriétaire.
5. Les données lourdes continuent d'utiliser memfd/DataHandle ; les messages
   d'état restent compacts. Les règles PolicyEngine et les autorisations
   existantes s'appliquent aux messages dirigés ou diffusés.

EventBus est un transport en mémoire, pas un journal durable ni une garantie
de replay après redémarrage. Un composant redémarré republie son snapshot
courant. Un Scheduler redémarré réhydrate les faits durables nécessaires puis
reconstruit sa vue vivante auprès des composants. La cohérence et la fraîcheur
sont vérifiées explicitement ; une absence de message ne prouve pas qu'un
composant est disponible.

Le contrat précis du message (ou l'évolution minimale de CellState) sera
figé dans une tranche de code après validation de cette frontière. Aucun
nouveau type d'événement global, protocole de diffusion ou journal SQL
d'observations n'est imposé par ce document.

## Ordre de réalisation

1. Définir les champs minimaux de révision/fraîcheur du message cellulaire et
   les règles de réception/idempotence.
2. Raccorder la publication initiale et les changements significatifs des
   composants producteurs prioritaires.
3. Faire recevoir ces messages par le Scheduler et maintenir sa vue mémoire
   sans dupliquer le Registry ou l'autorité du Scheduler.
4. Conserver le graphe courant dans le cycle Scheduler entre les ticks ; après
   chaque commit confirmé, actualiser la vue depuis les données et le reçu
   déjà disponibles plutôt que relire tout le graphe.
5. Remplacer les lectures d'observations de ressources vivantes par la vue
   événementielle, en maintenant les contrôles atomiques SQL du budget et des
   réservations.
6. Mesurer les requêtes SQL par tick, promotion, lancement, clôture, crash et
   reprise ; prouver l'idempotence et l'absence de perte de transition.

Aucune table ou migration n'est supprimée ou ajoutée dans cette étape de
conception. Les structures actuelles restent nécessaires tant que la
reconstruction après crash, l'audit ou les validations concurrentes n'ont pas
été démontrés autrement.
