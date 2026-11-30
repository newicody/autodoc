# État des composants et cadrage scientifique serveur

## Responsabilité

Chaque composant reste propriétaire de son état. Les informations sont
obtenues par ses interfaces ; une liste de composants configurés ne prouve pas
qu'ils sont disponibles ou interrogeables.

Le contrat `missipy.server.component_state_snapshot.v1` représente notamment :

- disponibilité et état de collecte ;
- fraîcheur et date d'observation ;
- état de communication ;
- capacités déclarées et vérifiées ;
- réservations et interfaces ;
- statistiques d'utilisation propres au composant ;
- données disponibles et manquantes ;
- représentations scientifiques supportées ou non ;
- contraintes, erreurs et provenance.

Les valeurs inconnues, indisponibles, partielles ou périmées restent explicites.
Une information absente n'est jamais transformée en zéro.

À l'initialisation, chaque composant vérifie lui-même les applications OpenRC,
configurations, accès et répertoires dont il dépend. Les résultats sont exposés
dans son contexte et ses états cellulaires. Un échec local ne doit pas empêcher
le Scheduler ni les composants indépendants de démarrer. Le hook
`Component.initialize()` fournit le point de cycle de vie pour ces contrôles ;
il ne définit pas un protocole de dépendances supplémentaire.

## Agrégation

`build_server_scientific_framing_assessment` agrège uniquement les
instantanés qui lui sont fournis. Il ne consulte pas lui-même les backends et
n'invente aucune observation. Il conserve les références de source et les
dates, sépare les statistiques d'utilisation, et dégrade la cohérence globale
si un état est partiel, inconnu, périmé, indisponible ou en erreur.

L'agrégateur ne déduit jamais la capacité d'admission du Scheduler depuis les
mesures CPU/GPU/RAM. La capacité logique relève des données du Scheduler ;
la télémétrie matérielle reste une observation distincte.

## Raccordement runtime et Git

La composition runtime accepte un fournisseur d'instantanés injecté et expose
une opération d'évaluation. Le contrat et l'agrégateur ne prouvent cependant
pas que toutes les interfaces concrètes des composants sont implémentées ni
que le fournisseur est effectivement raccordé à toutes les compositions
installées.

`tools/publish_git_exchange_server_response.py` accepte une évaluation
structurée ou un fichier d'instantanés fourni. Il récupère l'avis initial,
valide la corrélation et publie la réponse serveur dans Git. Il ne déclenche
pas lui-même la collecte des états. Le traitement vivant qui détecte l'arrivée
de l'avis initial, interroge les composants, construit l'évaluation et appelle
le publisher reste à raccorder et à valider.

## Autorité

- L'avis Copilot et sa reformulation restent non autoritatifs.
- La réponse serveur décrit cohérence, données, capacités, contraintes,
  provenance et fraîcheur ; elle n'autorise jamais l'exécution.
- La transition ProjectV2 vers `En cours`, les contrôles d'admissibilité et
  le Scheduler conservent l'autorité d'exécution.
- EventBus et les projections d'observation ne deviennent pas des canaux de
  commande.
