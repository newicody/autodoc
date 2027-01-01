# Cadrage scientifique Copilot–serveur et reprise de recherche

## Flux Git courant v2

Les échanges Copilot–serveur passent par des artefacts versionnés dans
`newicody/projects`. GitHub Actions relie les Issues à Copilot ; MissiPy ne
communique pas directement avec une session Copilot. La demande humaine reste
l'autorité et Copilot ne produit qu'un avis consultatif.

1. L'Issue humaine déclenche le workflow initial, qui publie
   `copilot-initial.json`.
2. GitExchange collecte les contextes des composants propriétaires, crée ou
   retrouve une Issue de réponse enfant directe de la racine, puis publie
   `server-context.json` avec les références et la filiation vérifiées.
3. GitHub Actions relit le contexte serveur exact et l'Issue de réponse ;
   Copilot affine son orientation et publie un candidat non autoritatif.
4. GitExchange vérifie le candidat, son digest, son prédécesseur
   `server_context` et la filiation GitHub, puis publie
   `copilot-orientation.json` comme artefact canonique append-only.
5. Au scan suivant, GitExchange relit l'orientation canonique et son
   `server_context` exact et transmet à Poubelle une requête d'intake typée
   par `CELL_MESSAGE`.
6. Poubelle vérifie l'Issue humaine exacte et la hiérarchie GitHub, persiste le
   snapshot de projet et l'intake dans PostgreSQL, puis vérifie les données et
   références par readback. Elle retourne un reçu corrélé à GitExchange.
7. Après le readback, Poubelle émet la commande durable `sdf.intake.invoke`
   au SDF. Le SDF vérifie l'identité de Poubelle, relit l'invocation et la
   demande humaine depuis PostgreSQL, puis commence son analyse scientifique
   initiale pré-admission.

Le trajet d'intake est strictement
**GitExchange → Poubelle → SDF**. Le SDF ne reçoit pas directement les
candidatures GitExchange et ne sert pas de relais vers Poubelle. Le Scheduler B
assure le transport cellulaire canonique ; il n'est pas destinataire d'un
rapport ou d'un reçu scientifique à cette étape et n'admet aucune tâche sur la
seule réception d'une orientation Copilot.

## Contenu et confiance

Le contexte serveur décrit l'activité et les services effectivement observés,
les limites, les inconnues et les références d'Issue. L'orientation Copilot
peut proposer des problèmes, axes, méthodes, laboratoires, spécialistes,
capacités, interactions, livrables et critères de réussite. Ces propositions
ne constituent ni des ressources affectées ni des capacités disponibles.

L'intake Poubelle lie le candidat au digest du `server_context`, au commit Git,
à la racine, à l'Issue source, à l'Issue de réponse et au cycle. Le reçu
d'intake confirme uniquement la persistance et le readback. Il ne prouve pas
l'identité cryptographique de Copilot : la vérification de signature doit être
traitée séparément.

## Séparation cadrage / décision scientifique / admission / exécution

Copilot ne réserve aucune ressource, ne modifie pas les capacités observées et
ne lance aucun logiciel. Après vérification de l'intake, le SDF est le
spécialiste scientifique qui évalue la demande humaine, confronte l'orientation
Copilot aux connaissances et services disponibles, puis décide de la
proposition scientifique à préparer ou à faire évoluer.

Le Scheduler B demeure l'unique autorité pour l'admission des tâches,
l'allocation des ressources, le lancement et l'orchestration des exécutions.
Le démarrage de l'analyse initiale SDF est une étape pré-admission ; il ne vaut
pas admission d'un graphe de recherche ni réservation d'un laboratoire.

## Compatibilité historique

Les cycles historiques `server-response.json` → `copilot-refined.json` et
`copilot-server-plan.json` restent lisibles. Le récepteur de plans historiques
conserve le passage par Poubelle ; il ne rétablit pas un transfert direct
GitExchange → SDF. Ces chemins ne doivent pas être confondus avec le protocole
v2 root-scoped `server_context` puis `copilot_orientation`.

Voir [Échange des artefacts par Git](GIT_ARTIFACT_EXCHANGE.md) et
[Laboratoires spécialisés et exécution des recherches](LABORATORIES_AND_RESEARCH_EXECUTION.md).
