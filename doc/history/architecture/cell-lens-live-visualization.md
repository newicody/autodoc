from __future__ import annotations

from visualization.cell_lens_layout import cluster_cell_points
from visualization.cell_lens_projection import CellRenderPoint


def _point(
    cell_id: str,
    *,
    component_id: str,
    source_class: str = "process",
    activity_type: str = "process",
    host_ref: str = "host:bareaux",
    activity: dict[str, object] | None = None,
    provenance: dict[str, object] | None = None,
) -> CellRenderPoint:
    return CellRenderPoint(
        cell_id=cell_id,
        source_class=source_class,
        lifecycle_state="observed",
        x=0.0,
        y=0.0,
        z=0.0,
        size=6.0,
        health_score=None,
        status="fresh",
        age=None,
        cost=None,
        component_id=component_id,
        activity_type=activity_type,
        host_ref=host_ref,
        activity=activity or {},
        provenance=provenance or {},
    )


def test_processes_are_grouped_by_host_and_executable_family() -> None:
    points = (
        _point("p1", component_id="process:a", activity={"name": "python"}),
        _point("p2", component_id="process:b", activity={"name": "python"}),
        _point("p3", component_id="process:c", activity={"name": "firefox"}),
    )

    positioned, clusters = cluster_cell_points(points)

    assert len(positioned) == 3
    assert {cluster.cell_count for cluster in clusters} == {1, 2}
    assert {cluster.family for cluster in clusters} == {"process"}
    assert all(cluster.center_x != 0.0 or cluster.center_y != 0.0 for cluster in clusters)


def test_explicit_process_component_binding_joins_component_cluster() -> None:
    process = _point(
        "p1",
        component_id="process:a",
        activity={"name": "python"},
        provenance={"component_binding": "component:inference"},
    )
    component = _point(
        "c1",
        component_id="component:inference",
        source_class="openvino",
        activity_type="embedding",
    )

    _, clusters = cluster_cell_points((process, component))

    assert len(clusters) == 1
    assert clusters[0].label == "inference"
    assert clusters[0].cell_count == 2


def test_component_clusters_have_stable_positions() -> None:
    point = _point(
        "c1",
        component_id="component:scheduler",
        source_class="scheduler",
        activity_type="scheduler",
    )
    first, first_clusters = cluster_cell_points((point,))
    second, second_clusters = cluster_cell_points((point,))

    assert (first[0].x, first[0].y) == (second[0].x, second[0].y)
    assert (first_clusters[0].center_x, first_clusters[0].center_y) == (
        second_clusters[0].center_x,
        second_clusters[0].center_y,
    )


## Identité des composants et zones cellulaires

Une zone de représentation correspond à un composant réel. Il n'existe pas de taxonomie de zones architecturales prédéfinies. L'identité stable du composant détermine son ancre spatiale et sa zone ; les cellules publiées par ce composant constituent le contenu de cette zone.

Le nom fonctionnel publié dans `activity.cell_lens.component_name` est prioritaire pour l'affichage. À défaut, l'interface humanise la référence du composant sans inventer de fonction. Les anciens champs `zone_id` et `zone_label` ne déterminent plus le regroupement.

Chaque cellule conserve son identité, son type d'activité, son état de cycle de vie, sa charge, ses capacités, ses besoins, ses relations et sa provenance. Les cellules de processus ne rejoignent une zone applicative que lorsqu'un `component_binding` explicite existe ; aucun rapprochement par nom de processus ou PID n'est supposé. Les ressources matérielles gardent leurs propres identités de ressource et leurs relations explicites vers l'hôte.

La disposition utilise une ancre déterministe par composant. L'arrivée de cellules dans un autre composant ne déplace pas les zones déjà présentes. Les limites et libellés de zone sont purement visuels et ne créent aucune relation opérationnelle.

## Cycle de vie des cellules

Les publications `CellState` décrivent le cycle de vie de la cellule qu'elles représentent. La projection reconnaît les états créés, en attente, en exécution, suspendus, terminés, échoués, annulés et abandonnés. Les vocabulaires producteurs courants (`active`, `dispatching`, `success`, `stopped`, etc.) sont normalisés sans transformer un état inconnu en activité ou en mort.

Une tâche en exécution est une cellule vivante, affichée en vert. Une tâche terminée ou arrêtée reste dans le journal et devient une cellule terminale atténuée ; un échec conserve une couleur distincte. La mort visuelle n'efface donc ni l'identité ni l'historique de la cellule. La dernière publication reçue pour un `cell_id` détermine son état affiché.

L'animation des échanges utilise les événements `CELL_MESSAGE` réels du même EventBus que celui du Scheduler actif. Les liens de transport sont ancrés sur le centre de la zone du composant, pas sur la dernière cellule rencontrée. Les relations déclarées dans les cellules sont dessinées uniquement lorsque leurs références cibles sont connues. Aucune destination n'est inventée pour un broadcast.

## Publications fonctionnelles des composants réels

La carte Cell Lens est alimentée par les publications `CellState` des propriétaires réels, transportées sur l'EventBus canonique du Scheduler. Aucun bus, registre, gestionnaire ou ordonnanceur d'observation supplémentaire n'est introduit.

Les publications présentes dans cette évolution sont :

| Producteur | Identité | Zone déclarée | Activité et charge |
|---|---|---|---|
| Scheduler canonique | `scheduler:main` | zone Scheduler | état de dispatch, compteurs de dispatch, profondeur de queue, composants enregistrés |
| Handlers spécialisés | leur `handler_ref` | une zone par handler | phase du cycle de vie, capacité, tâche, tentative et résultat |
| Handler d'inférence | nom de l'adapter | une zone par composant | démarrage, réussite/échec, modèle, backend, travaux actifs, durée |
| Embedder OpenVINO E5 des requêtes | `openvino:e5-async-query` | zone OpenVINO E5 | requêtes en cours, modèle/révision, dimension, durée et erreurs |
| Collecteur matériel Linux | ressources CPU et mémoire | une zone par ressource | métriques physiques et provenance procfs |
| Collecteur de processus Linux | références processus stables | une zone par processus, sauf liaison explicite | CPU, RSS, mémoire virtuelle, threads et associations explicites |
| Persistance des observations PostgreSQL | `postgresql:handler-observation-store` | zone PostgreSQL | observations réellement insérées et erreurs de projection |
| Projection Qdrant des analyses | `qdrant:live-analysis-projection` | zone Qdrant | embeddings E5, collection, points, opérations actives et résultats d’upsert |

Le nom fonctionnel est une métadonnée descriptive dans `activity.cell_lens.component_name`. L'identité technique du composant détermine toujours sa zone. Les identités techniques restent les références de composants. Les relations vers le Scheduler, les requêtes, les processus et les ressources sont émises uniquement lorsqu'elles sont connues.

Le Scheduler publie ses états au démarrage, pendant les dispatchs et à l'arrêt ; il ne lance aucun rapport périodique. Les handlers et les adaptateurs publient aux transitions réelles. Le collecteur Linux reste déclenché par le démarrage et les événements de composants observés ; il ne déduit jamais la capacité logique du Scheduler depuis l'utilisation matérielle.

La persistance PostgreSQL décrite ici est précisément la projection relationnelle passive des notices de cycle de vie des handlers. Elle ne prétend pas représenter toutes les opérations de l'autorité SQL métier. Qdrant publie uniquement son activité de projection ; il reste une projection vectorielle et un outil de rappel, jamais une autorité durable. Une publication d'observation manquante ou en échec ne change aucune décision ni transaction métier.

Cell Lens utilise ces informations pour nommer les composants, construire une zone par composant, afficher ses cellules et colorer celles-ci selon leur cycle de vie. Le transport reste animé à partir des événements réels `CELL_MESSAGE` entre composants. Les publications CPU/mémoire et les instantanés de processus mettent à jour les cellules et leurs charges sans produire une impulsion de transport par processus Linux ; les échanges inter-composants restent ainsi lisibles.
