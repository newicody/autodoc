# Dépendances

Le dépôt ne fournit pas à sa racine un manifeste Python standard unique permettant d'énumérer et verrouiller toutes les dépendances. Les versions doivent être établies à partir des environnements déployés et des configurations dédiées.

| Composant | Rôle | État |
|---|---|---|
| Python | Runtime | Présent |
| PostgreSQL | Autorité durable | Utilisé par les chemins de contexte/recherche concernés |
| Qdrant | Projection vectorielle et rappel | Adaptateurs et chemins présents |
| OpenVINO | Inférence locale / embeddings | Adaptateurs présents |
| multilingual-e5-small | Embeddings E5 384-D | Profil canonique |
| GitHub API, Actions, Projects v2 | Workflow, revue et projection externes | Intégrations présentes selon configuration |
| ControlFS / POSIX SHM | Transport local explicite | Adaptateurs présents, environnement requis |
| Graphviz | Rendu des graphes .dot | Dépendance documentaire |
| VisPy | Visualisation | Ne pas présumer un renderer runtime complet |

Le dépôt contient `config/requirements-qdrant-client-0271.txt`, qui n'est pas un manifeste global. Les bibliothèques Python runtime, test et développement doivent être inventoriées depuis les imports et compositions réellement utilisées avant de créer un verrou. Les services externes ne sont pas des packages Python.

Règles : dépendances rattachées à leur unité ; extras optionnels séparés ; versions verrouillées dans un manifeste maintenu ; profil E5 384-D contractuel ; aucune dépendance d'observation ne doit introduire une autorité de commande parallèle.

## Catalogue logiciel par thèmes de recherche

Le catalogue détaillé est désormais séparé pour éviter de confondre dépendances effectivement utilisées et candidats d'étude :

- [Catalogue des logiciels scientifiques et techniques](architecture/RESEARCH_SOFTWARE_CATALOGUE.md) : capacités, méthodes, recouvrements et nuances entre outils open source.
- [Contrat de données des campagnes et expériences](architecture/RESEARCH_EXPERIMENT_DATA_MODEL.md) : identité des campagnes, solveurs parallèles, échantillons, statistiques, résultats non optimaux, SQL, Qdrant, OpenVINO, VisPy et événements.

Ces catalogues ne constituent pas des listes d'installation. Pour chaque candidat retenu, vérifier la licence du code, des poids et des données, la version, la maintenance, la disponibilité Gentoo, les dépendances natives, les interfaces, le parallélisme, la reproductibilité, les checkpoints et le coût matériel. Les bibliothèques sont confinées dans les providers de laboratoire ; les solveurs natifs sont lancés comme processus liés à une tentative Scheduler.


## Ressources Linux et isolation d'exécution

- cgroups v2 (noyau Linux) : infrastructure privilégiée pour les budgets CPU, mémoire, I/O et processus. Ce n'est pas une dépendance Python. Vérifier le montage unifié, les contrôleurs disponibles, la délégation à l'utilisateur du service, les droits d'écriture et les limites imposées par l'environnement OpenRC.
- PSI (/proc/pressure) : mesure de pression CPU, mémoire et I/O à considérer avec les compteurs cgroups et les échantillons matériels. PSI décrit la contention subie ; il ne remplace ni les budgets ni les décisions Scheduler.
- Aucun démon ou gestionnaire externe de ressources n'est ajouté. L'accès cgroups est encapsulé dans un adaptateur utilisé par le chemin d'exécution sous contrôle Scheduler.
