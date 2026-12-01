# Cell Lens — visualisation du runtime vivant

## Raccordement

Le runner réellement utilisé par le service OpenRC, `tools/run_autonomous_scheduler_openrc_0289.py`, active Cell Lens par défaut. Il construit le Scheduler canonique, puis raccorde les deux observateurs à son `scheduler.event_bus` existant, avant le démarrage du cycle de vie du Scheduler. Aucun second EventBus n'est créé.

Configuration :

- `AUTODOC_CELL_LENS_ENABLED=false` désactive explicitement l'observation ;
- `AUTODOC_CELL_LENS_JOURNAL_PATH` définit le chemin du journal des états cellulaires ;
- `AUTODOC_CELL_LENS_TRANSPORT_JOURNAL_PATH` définit le chemin du journal de transport ;
- à défaut, les journaux sont créés sous `$AUTODOC_ROOT/.var/state/cell-lens/` (ou sous la racine du dépôt si `AUTODOC_ROOT` est absent).

Le pont `EventBusCellLensLiveBridge` démarre avant l'observateur Linux afin de capter son instantané initial. À l'arrêt, le producteur est arrêté avant le drainage du pont. Les erreurs d'observation sont consignées sans empêcher le Scheduler de fonctionner. Le lanceur OpenRC ne connaît pas ces observateurs : il ne fait que démarrer et arrêter le service principal.

La composition installée 0287 conserve également son raccordement passif, mais elle n'est pas le chemin d'exécution du runner 0289.

## Observations publiées

- Les `CellState` publiés par les composants sur `CELL_MESSAGE` sont enregistrés avec leur identité, activité, charge déclarée, interactions et provenance.
- À l'activation, l'observateur Linux publie un instantané des cellules CPU/mémoire et des processus visibles dans `/proc`.
- Un nouveau `CellState` de composant déclenche un nouvel instantané matériel/processus. Les messages issus de ces propres instantanés ne déclenchent pas de nouvelle collecte.
- Aucun timer de collecte n'est démarré par cet observateur ; au repos, il ne produit pas de rapports périodiques.
- Les mesures physiques restent distinctes de la capacité logique du Scheduler. Une valeur inconnue reste inconnue.

L'observateur Linux est en lecture seule. Il ne démarre, n'arrête ni ne contrôle aucun processus.

## Démarrer VisPy

Avec un chemin explicite :

```bash
PYTHONPATH=src python tools/visualize_cell_population_vispy.py \
  --journal "$AUTODOC_CELL_LENS_JOURNAL_PATH" \
  --tail
```

Avec `AUTODOC_ROOT` :

```bash
PYTHONPATH=src python tools/visualize_cell_population_vispy.py \
  --journal "$AUTODOC_ROOT/.var/state/cell-lens/cells.jsonl" \
  --transport-journal "$AUTODOC_ROOT/.var/state/cell-lens/cell-transport.jsonl" \
  --tail
```

Le visualiseur lit les journaux sans intervenir dans le runtime. Les points représentent les cellules observées ; les particules animées représentent les messages dont les extrémités sont connues. Un broadcast sans destinataire individuel observé est rendu comme une impulsion à la source, pas comme une liaison inventée.

## Limites d'instrumentation

L'activité E5 est visible lorsqu'elle traverse `InferenceRequestHandler`, qui publie un état cellulaire après l'inférence. L'embedder E5 injecté directement dans le moteur hybride n'est pas encore instrumenté par cette voie ; il devra publier son propre `CellState` au même format, sans exposer prompts, tenseurs ou vecteurs. Les composants qui ne publient pas encore leur état sur `CELL_MESSAGE` ne deviennent pas visibles par simple activation de Cell Lens.
