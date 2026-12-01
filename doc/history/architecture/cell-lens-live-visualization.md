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


## Identité fonctionnelle et zones Cell Lens

Les composants peuvent enrichir leur `CellState.activity` avec un objet descriptif facultatif `cell_lens` :

```json
{
  "cell_lens": {
    "component_name": "Nom fonctionnel lisible",
    "zone_id": "core",
    "zone_label": "Noyau d'orchestration"
  }
}
```

Ces champs sont des métadonnées d'observation, pas des commandes ni des règles d'affectation. Les noms explicites sont prioritaires. À défaut, l'interface affiche une identité dérivée de l'activité ou de l'identifiant technique ; elle ne prétend pas connaître un nom fonctionnel absent.

Les zones sont déclaratives et restent non classées si aucune zone fiable n'est publiée. Les processus Linux restent dans « Infrastructure hôte » sauf liaison explicite à un composant ; les familles d'exécutables ne sont que des regroupements d'observation. Les cellules matérielles sont distinguées des composants applicatifs.

La disposition utilise une ancre déterministe par zone et par groupe. L'arrivée d'un groupe dans une autre zone ne déplace pas les groupes existants. La vue dessine les limites des zones, leur nom et leur population. Les frontières et libellés n'ont aucune fonction dans le Scheduler et ne créent aucune relation qui ne soit déjà observée.


L'exploration est progressive : la carte globale montre les zones et les groupes nommés ; un clic gauche sur un groupe ouvre son identité et un échantillon de ses cellules dans le panneau de détails. La sélection est purement locale à la vue. Elle ne publie aucun message, ne déclenche aucune action applicative et ne modifie aucun état du Scheduler.
