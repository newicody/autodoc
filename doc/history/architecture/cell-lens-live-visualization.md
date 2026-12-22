## Identité des composants et zones cellulaires

Une zone de représentation correspond à un composant réel. Il n'existe pas de taxonomie de zones architecturales prédéfinies. L'identité stable du composant détermine son ancre spatiale et sa zone ; les cellules publiées par ce composant constituent le contenu de cette zone.

Le nom fonctionnel publié dans `activity.cell_lens.component_name` est prioritaire pour l'affichage. À défaut, l'interface humanise la référence du composant sans inventer de fonction. Les anciens champs `zone_id` et `zone_label` ne déterminent plus le regroupement.

Chaque cellule de composant conserve son identité, son type d'activité, son état de cycle de vie, sa charge, ses capacités, ses besoins, ses relations et sa provenance. Les anciennes cellules processus restent éventuellement présentes dans les journaux historiques, mais elles sont exclues de la population Cell Lens : elles ne sont ni projetées, ni regroupées, ni dessinées, ni comptabilisées. Le collecteur conserve les références typées et les associations explicites utiles aux diagnostics ; elles ne réintroduisent pas les 1 747 processus historiques dans la carte. Les cellules CPU et mémoire appartiennent au Collecteur matériel Linux et conservent leurs `resource_ref` distinctes.

La disposition utilise une ancre déterministe par composant. L'arrivée de cellules dans un autre composant ne déplace pas les zones déjà présentes. Les limites et libellés de zone sont purement visuels et ne créent aucune relation opérationnelle.

## Cycle de vie des cellules

Les publications `CellState` décrivent le cycle de vie de la cellule qu'elles représentent. La projection reconnaît les états créés, en attente, en exécution, suspendus, terminés, échoués, annulés et abandonnés. Les vocabulaires producteurs courants (`active`, `dispatching`, `success`, `stopped`, etc.) sont normalisés sans transformer un état inconnu en activité ou en mort.

Une tâche en exécution est une cellule vivante, affichée en vert. Une tâche terminée ou arrêtée reste dans le journal et devient une cellule terminale atténuée ; un échec conserve une couleur distincte. La mort visuelle n'efface donc ni l'identité ni l'historique de la cellule. La dernière publication reçue pour un `cell_id` détermine son état affiché.

L'animation des échanges écoute le flux complet de l'EventBus canonique du Scheduler : événements opérationnels publiés par le Scheduler et messages cellulaires `CELL_MESSAGE`. Chaque enregistrement de transport conserve le type d'événement, sa source et sa destination réelles. Les liens issus d'une interaction partent de la cellule qui la publie et rejoignent la cellule cible lorsqu'elle est connue, ou le centre du composant cible pour une référence de composant. Lorsqu'un endpoint EventBus n'a pas encore publié de `CellState`, il apparaît comme participant transport identifié, sans cellule fictive. Un broadcast ne crée aucune destination artificielle. Les échanges Git sont regroupés par dépôt, issue et cycle dans une zone dédiée. Chaque issue est un nœud distinct ; ses liens rejoignent le serveur d'échange et les références `component_refs` réellement rapportées à la fin de la collecte de contexte, donc les groupes de composants présents sur la carte. Les étapes terminées restent visibles en bleu-gris ; un cycle encore en cours utilise une couleur orange et des particules animées ; un échec est rouge. Les événements gardent leur historique, plutôt que d'être réduits à un unique message EventBus.

## Publications fonctionnelles des composants réels

La carte Cell Lens est alimentée par les publications `CellState` des propriétaires réels, transportées sur l'EventBus canonique du Scheduler. Aucun bus, registre, gestionnaire ou ordonnanceur d'observation supplémentaire n'est introduit.

Les publications présentes dans cette évolution sont :

| Producteur | Identité | Zone déterminée par le composant | Activité et charge |
|---|---|---|---|
| Scheduler canonique | `scheduler:main` | zone Scheduler | état de dispatch, compteurs de dispatch, profondeur de queue, composants enregistrés |
| Handlers spécialisés | leur `handler_ref` | une zone par handler | phase du cycle de vie, capacité, tâche, tentative et résultat |
| Handler d'inférence | nom de l'adapter | une zone par composant | démarrage, réussite/échec, modèle, backend, travaux actifs, durée |
| Embedder OpenVINO E5 des requêtes | `openvino:e5-async-query` | zone OpenVINO E5 | requêtes en cours, modèle/révision, dimension, durée et erreurs |
| Collecteur matériel Linux | `component:linux-hardware-collector:<hôte>` | une zone du collecteur contenant les cellules CPU et mémoire | métriques physiques et provenance procfs |
| Collecteur de processus Linux | références processus stables | hors population visuelle Cell Lens | associations explicites conservées pour les diagnostics, sans matérialiser la population complète des processus |
| Persistance des observations PostgreSQL | `postgresql:handler-observation-store` | zone PostgreSQL | observations réellement insérées et erreurs de projection |
| Projection Qdrant des analyses | `qdrant:live-analysis-projection` | zone Qdrant | embeddings E5, collection, points, opérations actives et résultats d’upsert |

Le nom fonctionnel est une métadonnée descriptive dans `activity.cell_lens.component_name`. L'identité technique du composant détermine toujours sa zone. Les identités techniques restent les références de composants. Les relations vers le Scheduler, les requêtes, les processus et les ressources sont émises uniquement lorsqu'elles sont connues.

Le Scheduler publie ses états au démarrage, pendant les dispatchs et à l'arrêt ; il ne lance aucun rapport périodique. Les handlers et les adaptateurs publient aux transitions réelles. Le collecteur Linux reste déclenché par le démarrage et les événements de composants observés ; il ne déduit jamais la capacité logique du Scheduler depuis l'utilisation matérielle.

La persistance PostgreSQL décrite ici est précisément la projection relationnelle passive des notices de cycle de vie des handlers. Elle ne prétend pas représenter toutes les opérations de l'autorité SQL métier. Qdrant publie uniquement son activité de projection ; il reste une projection vectorielle et un outil de rappel, jamais une autorité durable. Une publication d'observation manquante ou en échec ne change aucune décision ni transaction métier.

Cell Lens utilise ces informations pour nommer les composants, construire une zone par composant, afficher ses cellules et colorer celles-ci selon leur cycle de vie. Le transport reste animé à partir des événements réels du flux EventBus complet, en distinguant leur type et leurs endpoints ; les `CELL_MESSAGE` gardent leur sémantique de communication cellulaire. Les publications `CellState` des composants, processus et ressources alimentent le journal cellulaire, mais ne sont pas interprétées comme des échanges de transport. Seuls les événements réels du Scheduler et les messages cellulaires non assimilables à une publication d'état alimentent l'animation des échanges. Les instantanés de processus ne produisent donc pas une impulsion de transport par processus Linux.

## Densité, agitation et relecture temporelle

La charge visuelle d'un composant n'est pas un compteur de CPU, de RAM, de jobs ou de capacité logique. Elle émerge de la population de cellules du groupe : leur nombre et leur proximité donnent sa densité. Les cellules conservent une taille homogène afin que la taille ne masque pas cette lecture. Leur couleur décrit leur cycle de vie ou leur fraîcheur ; une agitation légère apparaît uniquement lorsqu'un trafic EventBus réel récent implique le composant. Aucun trafic ne signifie aucune agitation. Ces signaux sont des projections de l'activité observée, jamais des entrées du Scheduler.

La sélection d'un groupe révèle son identité technique, son nom fonctionnel, son rôle et sa description lorsqu'ils sont publiés, puis ses cellules, capacités, besoins et relations. Les titres d'issues GitHub sont propagés depuis les métadonnées de l'artefact initial lorsqu'ils existent ; sinon, une lecture seule de l'API GitHub récupère le titre officiel, au plus une fois par cycle. Aucun titre n'est reconstruit ou deviné à partir du numéro.

La timeline partage l'axe temporel des journaux de cellules et de transport. Elle permet le retour au direct avec la touche L, la lecture/pause avec Espace, le déplacement pas à pas avec les flèches, le début/fin avec Home/End et le déplacement du curseur à la souris. La relecture reconstruit le dernier état connu de chaque cellule à l'instant choisi et ne montre que les événements de transport déjà survenus. Le suivi des fichiers continue en arrière-plan ; en pause, la vue reste à l'instant sélectionné, et le retour au direct réintègre les publications accumulées. La caméra et le zoom restent indépendants de la relecture.

Les instantanés processus ne rejoignent jamais la population principale. Lorsqu'un `virtual-process-component-binding` explicite relie un processus à un composant visible, le processus est représenté uniquement comme un petit satellite périphérique relié à ce groupe. Sans référence typée résolue, il reste absent de la carte. Les associations hôte/ressource et les références processus restent disponibles dans les journaux pour les diagnostics, sans produire de groupe de processus ni de charge CPU/RAM affichée.

## Participants, contrôles et filtres VisPy

Les points issus des extrémités réelles des transports sont visibles même lorsqu'aucun CellState n'a encore été publié par leur propriétaire. Ils restent identifiés comme participants observés, distincts des groupes de cellules. Les préfixes typés distinguent notamment les handlers, les composants, le Scheduler et les participants externes ; une extrémité observée n'est jamais présentée comme un composant enregistré.

La barre de lecture VisPy expose le début, le recul de cinq secondes, lecture/pause, avance de cinq secondes, fin, vitesse (0,25× à 4×) et retour au direct. Les flèches du clavier conservent le pas d'une seconde ; Home/End et Espace restent disponibles. Le curseur est déplaçable à la souris ; les clics sur la timeline et les commandes sont consommés avant toute propagation à la caméra. Les commandes ne répondent que dans leur zone horizontale réelle, ce qui évite qu'un clic voisin déclenche le premier ou le dernier bouton.

Les filtres indépendants portent sur les groupes de cellules, les messages CELL_MESSAGE, les autres événements EventBus, les échanges Git, les relations et le panneau de métriques/diagnostic. Le filtre d'isolement limite la carte au groupe sélectionné ; Maj-clic permet de sélectionner plusieurs groupes avant d'activer l'isolement. Les filtres sont purement visuels et ne modifient ni les journaux ni le Scheduler.

Le catalogue immuable des dix handlers du cycle de recherche groupé (SchedulerHandlerCatalog) est une déclaration distincte du Registry des ComponentProxy et des handlers du Dispatcher. La vue ne doit pas les confondre : pour afficher les dix déclarations et leur cycle d'exécution, le catalogue et ses notices de cycle de vie doivent être raccordés explicitement à la projection Cell Lens depuis leur composition réelle. Les seuls endpoints de transport ne prouvent pas qu'un handler est actuellement instancié ou en cours d'exécution.


## Rendu métallique et lecture des états

Les cellules observées sont rendues par couches de marqueurs : liseré sombre, surface teintée par la famille du composant et reflet spéculaire. Ce rendu sphérique est une simulation lumineuse en espace écran qui conserve la projection 2D et la caméra existantes ; il ne prétend pas être une scène 3D physique. Un premier anneau bleu indique qu'un état de cellule a été instancié et publié. Un anneau ambre supplémentaire indique un état dont le cycle de vie est explicitement actif (running/active/busy/executing) ou qui participe à des échanges EventBus réels récents. Une simple association à une tâche ne suffit pas à déclarer le composant en travail.

Les liaisons de transport reçoivent un halo large et diffus sous leur trait central, pour donner un aspect de tube lumineux. Les particules de communication sont renforcées par un halo cyan diffus autour de leur cœur lumineux. Leur trajectoire et leur durée restent calculées depuis les horodatages des messages réels ; aucun flux n'est synthétisé.

La zone « Architecture déclarée » affiche désormais les six entrées de `CANONICAL_COMPONENT_SPECS` du registre Scheduler-owned 0257 et les dix types du catalogue groupé. La liste des handlers est une constante partagée par le bootstrap qui construit le véritable `SchedulerHandlerCatalog` et par la vue ; aucun second catalogue ni registre d'exécution n'est créé. Ces marqueurs sont une projection de déclaration uniquement : ils ne sont pas injectés dans CellState, le Registry actif ou EventBus. Un disque métallique discret signifie « déclaré » ; un anneau bleu indique qu'une publication CellState ou un endpoint de transport réel a prouvé une instanciation/participation ; un anneau ambre indique un cycle de vie actif explicite ou une communication réelle dans les trois secondes à l'instant de lecture. En pause, cette qualification est évaluée à l'instant du curseur. La zone représente précisément ces six composants et ces dix handlers connus, pas l'intégralité supposée de l'architecture.
