# Règle — catalogue Scheduler de handlers 0287 r16-r27

## Réutilisation et séparation

- Ne pas étendre `kernel.Registry` avec des classes de handlers : ce registre reste réservé aux `ComponentProxy` actifs.
- Ne pas créer de `HandlerManager` ou de registre global rempli à l'import.
- Construire `SchedulerHandlerCatalog` explicitement au bootstrap et l'injecter.
- Considérer le catalogue comme une valeur immuable de composition, sans cycle de vie propre.

## Résolution

La résolution exige exactement :

```text
command_type + capability_ref + contract_version
```

Le catalogue ne choisit jamais automatiquement la version la plus récente, une priorité, un laboratoire ou une politique de retry.

## Doublons

Refuser :

- deux handlers pour la même clé exacte ;
- un `handler_ref` réutilisé pour une autre capacité ;
- un binding divergent du `HandlerDescriptor` certifié ;
- une classe qui n'hérite pas de `SchedulerHandler`.

## Effets de bord interdits

La construction et la résolution du catalogue ne doivent :

- instancier aucun handler ;
- démarrer aucun Scheduler ;
- appeler aucun Dispatcher ;
- ouvrir aucune ressource ;
- publier aucun fait EventBus ;
- afficher aucun texte automatiquement.

Les informations avancées restent accessibles dans le descripteur pour l'exécuteur Scheduler futur.


## Composition canonique

Le bootstrap OpenRC construit explicitement le catalogue depuis les types
concrets déclarés dans `HANDLER_TYPES`, puis l'injecte au Scheduler B par
`handler_catalog`. Le Scheduler expose la résolution stricte par
`resolve_handler_binding(command_type, capability_ref, contract_version)`.
Cette frontière ne crée aucune instance et n'ouvre pas l'admission. La fabrique
explicite et le cycle de vie ne sont composés que lorsque leurs providers,
politiques et transactions durables sont eux-mêmes vérifiés.
