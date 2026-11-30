# Automate cellulaire

L'automate cellulaire est le modèle global d'Autodoc/MissiPy. Les cellules sont des unités logiques portant état, relations, provenance et observations ; elles ne sont pas nécessairement des processus, threads, machines ou modules Python. Les composants peuvent s'interroger directement par les messages cellulaires ciblés et les réponses corrélées déjà fournis par EventBus ; aucune couche de protocole supplémentaire n'est requise.

## Fondations présentes
- Contrats et événements de cycle de vie `missipy.cell.v1`.
- `CellObservationEvent`, snapshots et journal append-only.
- Pont passif EventBus→journal Cell Lens.
- Projections et read-model visuel passif.
- Contrats matériels versionnés `missipy.hardware_sample.v1` et `missipy.hardware_cell.v1`.

Ces briques assurent une base de représentation, de communication et d'observation. `ComponentProxy` s'abonne désormais à sa boîte de réception cellulaire et répond aux demandes corrélées ciblées avec le contexte réel du composant ; les erreurs de contexte sont renvoyées explicitement et les demandes expirées ne bloquent pas son cycle de vie. Les messages cellulaires ciblés ou diffusés non réservés au contexte sont remis au composant via son éventuel `on_cell_message(event)` ; le composant reste propriétaire de leur interprétation et de ses réponses. Le moteur adaptatif qui combine états cellulaires, dépendances et pression matérielle pour ordonner les lancements reste à raccorder.

| Terme | Sens |
|---|---|
| Cellule | Unité logique du modèle |
| Tâche | Travail admis et géré par le Scheduler |
| Handler | Exécuteur spécialisé d'une tâche |
| Observation | Fait daté, sourcé, éventuellement incomplet |
| Projection | Vue dérivée, reconstruisible et non autoritaire |
| Ressource physique | CPU, mémoire, stockage, GPU, réseau… |

Le Scheduler décide des transitions et priorités de tâches à partir des états cellulaires, des dépendances déclarées et des observations matérielles fraîches. L'utilisation CPU/mémoire décrit la pression physique, jamais la capacité logique réservée par le Scheduler. PostgreSQL conserve l'état métier durable et les décisions qui doivent survivre au processus ; EventBus transporte les messages cellulaires et les observations ; les modèles visuels ne décident pas. Le futur graphe de recherche permettra de réévaluer les pistes, mesurer la couverture et abandonner une branche peu intéressante sans interrompre les tâches indépendantes.
