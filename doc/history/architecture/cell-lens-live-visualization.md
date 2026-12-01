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


## Publications fonctionnelles des composants réels

La carte Cell Lens est alimentée par les publications `CellState` des propriétaires réels, transportées sur l'EventBus canonique du Scheduler. Aucun bus, registre, gestionnaire ou ordonnanceur d'observation supplémentaire n'est introduit.

Les publications présentes dans cette évolution sont :

| Producteur | Identité | Zone déclarée | Activité et charge |
|---|---|---|---|
| Scheduler canonique | `scheduler:main` | `orchestration` | état de dispatch, compteurs de dispatch, profondeur de queue, composants enregistrés |
| Handlers spécialisés | leur `handler_ref` | `scheduler-handlers` | phase du cycle de vie, capacité, tâche, tentative et résultat |
| Handler d'inférence | nom de l'adapter | `inference` | démarrage, réussite/échec, modèle, backend, travaux actifs, durée |
| Embedder OpenVINO E5 des requêtes | `openvino:e5-async-query` | `inference` | requêtes en cours, modèle/révision, dimension, durée et erreurs |
| Collecteur matériel Linux | ressources CPU et mémoire | `host-observation` | métriques physiques et provenance procfs |
| Collecteur de processus Linux | références processus stables | `host-observation` | CPU, RSS, mémoire virtuelle, threads et associations explicites |
| Persistance des observations PostgreSQL | `postgresql:handler-observation-store` | `persistence` | observations réellement insérées et erreurs de projection |
| Projection Qdrant des analyses | `qdrant:live-analysis-projection` | `vector-projection` | embeddings E5, collection, points, opérations actives et résultats d’upsert |

Les zones et noms sont des métadonnées descriptives dans `activity.cell_lens`. Les identités techniques restent les références de composants. Les relations vers le Scheduler, les requêtes, les processus et les ressources sont émises uniquement lorsqu'elles sont connues.

Le Scheduler publie ses états au démarrage, pendant les dispatchs et à l'arrêt ; il ne lance aucun rapport périodique. Les handlers et les adaptateurs publient aux transitions réelles. Le collecteur Linux reste déclenché par le démarrage et les événements de composants observés ; il ne déduit jamais la capacité logique du Scheduler depuis l'utilisation matérielle.

La persistance PostgreSQL décrite ici est précisément la projection relationnelle passive des notices de cycle de vie des handlers. Elle ne prétend pas représenter toutes les opérations de l'autorité SQL métier. Qdrant publie uniquement son activité de projection ; il reste une projection vectorielle et un outil de rappel, jamais une autorité durable. Une publication d'observation manquante ou en échec ne change aucune décision ni transaction métier.

Cell Lens utilise ces informations pour nommer et regrouper les cellules, distinguer les zones et colorer les familles de handlers et de persistance. Le transport reste animé à partir des événements réels `CELL_MESSAGE` entre composants. Les publications CPU/mémoire et les instantanés de processus mettent à jour les cellules et leurs charges sans produire une impulsion de transport par processus Linux ; les échanges inter-composants restent ainsi lisibles.
