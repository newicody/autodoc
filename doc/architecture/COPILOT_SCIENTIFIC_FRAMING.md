# Cadrage scientifique Copilot–serveur et reprise de recherche

## Flux Git courant

Le cadrage initial et la demande de recherche sont deux étapes distinctes. Les échanges Copilot–serveur sont asynchrones et passent par des artefacts versionnés dans le dépôt de gestion `newicody/projects`, jamais par un RPC direct.

Pour une Issue initiale et un cycle :

1. Le workflow initial produit `copilot-initial.json`.
2. `GitExchangeServerProcessor` collecte les contextes via le Scheduler et publie le résultat opérationnel sous forme d'Issue enfant, rattachée à l'Issue initiale et au ProjectV2 `newicody/projects` n° 3.
3. Le serveur ne publie pas de `server-response.json` dans le flux courant.
4. Le workflow `autodoc-copilot-server-plan.yml` se déclenche sur l'Issue résultat marquée par le serveur. Il relit l'artefact initial et l'Issue enfant, puis publie `copilot-server-plan.json` dans le même répertoire Git du cycle initial.
5. Le watcher reconnaît ce rôle, vérifie le contrat et la filiation, puis appelle le callback `on_server_plan_artifact`.
6. `GitExchangeServerPlanArtifactReceiver` soumet le plan au Scheduler comme entrée consultative.

L'Issue enfant est le rapport opérationnel du serveur. L'artefact Copilot est une proposition de plan de recherche qui répond précisément à cette Issue.

## Contenu et confiance

Le plan lie :
- l'Issue initiale et son cycle ;
- le numéro, l'URL et le marqueur idempotent de l'Issue résultat ;
- le digest exact de l'artefact initial ;
- un objectif, un résultat attendu, les ressources et composants candidats ;
- les sources, méthodes, étapes et critères de réussite.

Les enveloppes, chemins, rôles, digests et références sont validés par `contracts.git_artifact_exchange`. Le plan reste non fiable et non autoritatif : `proposal_only=true`, `execution_authorized=false`, `trusted=false` et `usable_as_authority=false`. L'intégrité de la filiation ne prouve pas l'identité cryptographique de Copilot ; la vérification de signature doit être considérée séparément.

## Séparation cadrage / admission / exécution

Le plan Copilot ne réserve aucune ressource, ne modifie pas les capacités observées et ne lance aucun logiciel. Il fournit une proposition à évaluer.

Le Scheduler demeure l'unique autorité pour :
- transformer une intention retenue en commande durable ;
- construire et vérifier le graphe de tâches ;
- appliquer les politiques et budgets ;
- admettre et lancer les tentatives ;
- dispatcher les handlers et reprendre le graphe.

Le handler de routage par défaut conserve actuellement les demandes dans `received_route_requests`. Le récepteur valide et soumet le plan, mais un handler métier doit être lié par `Scheduler.bind_route_request_handler()` pour créer ou alimenter le travail durable. Tant que ce raccordement n'est pas activé dans la composition installée, aucune recherche ne démarre du seul fait de la réception du plan.

## Actualisation ultérieure

Après lecture d'un résultat, Copilot peut proposer une actualisation. Celle-ci constitue une nouvelle révision ou un nouveau cycle de la même recherche, avec filiation vers les sources et résultats précédents. Elle repasse par les contrôles d'admission du Scheduler. Elle ne modifie pas silencieusement une tâche en cours et ne déclenche pas directement l'annulation d'un processus.

Le flux historique `server-response.json` → `copilot-refined.json` reste uniquement pour les anciens cycles. Il n'est pas le protocole courant. Voir [Échange des artefacts par Git](GIT_ARTIFACT_EXCHANGE.md) et [Laboratoires spécialisés et exécution des recherches](LABORATORIES_AND_RESEARCH_EXECUTION.md).
