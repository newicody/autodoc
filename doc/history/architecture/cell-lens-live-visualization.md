# Cell Lens — visualisation du runtime vivant

## Raccordement

La composition installée active Cell Lens lorsque l'une des variables suivantes est définie :

- `AUTODOC_CELL_LENS_JOURNAL_PATH` : chemin du journal des états cellulaires ;
- `AUTODOC_ROOT` : racine du dépôt, avec journal par défaut dans `.var/state/cell-lens/cells.jsonl`.

Le pont `EventBusCellLensLiveBridge` et l'observateur Linux sont démarrés par le runtime applicatif, sur l'EventBus déjà possédé par le Scheduler. Le lanceur OpenRC ne connaît pas ces observateurs : il ne fait que démarrer et arrêter le service principal.

Le journal de transport est créé à côté du journal des cellules sous le nom `cell-transport.jsonl`.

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
