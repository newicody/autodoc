# Transport Git des artefacts Copilot–serveur

## Principe

Les échanges de cadrage sont asynchrones et passent par des artefacts versionnés
dans le dépôt de gestion `newicody/projects`. Aucun RPC ni canal direct de
messages Copilot–serveur n'est prévu. Chaque producteur publie un nouvel
artefact par commit/push ; le consommateur le récupère depuis Git.

Git assure le transport et la traçabilité des artefacts. PostgreSQL reste
l'autorité durable de l'état métier. Les artefacts GitHub Actions sont des
supports temporaires du workflow et ne remplacent pas le dépôt Git.

## Chemins canoniques

Pour une Issue et un cycle :

- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/copilot-initial.json`
- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/server-response.json`
- `autodoc/exchanges/issues/<issue>/cycles/<cycle>/copilot-refined.json`

## État présent et limites

### Premier avis — validé

Le workflow source
`templates/github/projects-repository/.github/workflows/autodoc-controlled-research.yml`
réagit à `issues.opened` dans `newicody/projects`. Pour une Issue de recherche,
il construit la demande autoritative, demande le premier avis Copilot v2,
publie l'artefact initial dans Git avec `AUTODOC_EXCHANGE_GIT_TOKEN`, puis
publie un commentaire consultatif avec `AUTODOC_ISSUE_COMMENT_TOKEN`.

Le périmètre validé comprend le déclenchement initial, la publication Git,
la validation/restauration de l'enveloppe, le rejeu identique sans écrasement
et le commentaire. La validation est conservée comme statut fonctionnel, pas
comme numéro de run ou Issue de démonstration.

### Réponse serveur — adaptateur présent, raccordement vivant non démontré

`tools/publish_git_exchange_server_response.py` récupère l'avis initial,
valide sa corrélation et publie `server-response.json` à partir d'une
évaluation structurée ou d'instantanés fournis. Il ne collecte pas lui-même
les capacités des composants. Le fournisseur concret d'instantanés et l'appel
de cet adaptateur dans le traitement serveur vivant restent à raccorder.

### Reformulation Copilot — workflow source présent, chaîne non validée

Le workflow source
`autodoc-copilot-refinement.yml` réagit uniquement au push de
`server-response.json`, récupère l'avis initial et la réponse serveur, demande
une seule reformulation puis publie `copilot-refined.json`. Le push de cet
artefact ne déclenche pas une nouvelle reformulation.

La présence du workflow dans le bundle source ne prouve pas qu'il est installé
et activé dans le dépôt cible ni que la chaîne serveur → Copilot a été validée
en exploitation.

### Consommation par l'admission

`tools/assemble_fetched_github_research_admissibility_0287.py` sait exiger
la chaîne Git via `--git-exchange-branch` et
`--require-scientific-framing-exchange`. Cette option n'est pas déclarée
comme automatiquement active dans le parcours vivant déclenché par la
transition ProjectV2 vers `En cours`.

La présence ou la publication d'un artefact ne déclenche jamais une tâche.
L'exécution reste soumise à l'intention opérateur, aux contrôles de politique
et à l'admission du Scheduler.

## Intégrité et sécurité

Le contrat `missipy.github.git_artifact_exchange_envelope.v1` lie le dépôt,
l'Issue, le cycle, le rôle, le producteur, l'horodatage, le payload, son digest
SHA-256, le chemin canonique et les références/digests de l'artefact précédent.

- Même chemin et même digest : rejeu idempotent.
- Même chemin et contenu différent : collision, écrasement interdit.
- Correction : nouveau cycle/révision avec filiation explicite.

Les artefacts Copilot restent non fiables et non autoritatifs. L'avis initial
exprime les besoins de représentation scientifique ; il ne certifie pas la
présence des données ou capacités. La réponse serveur doit rendre explicites
les capacités vérifiées, les limites, les données manquantes, la provenance et
la fraîcheur. Aucun artefact n'autorise l'exécution.

## Authentification

Dans le dépôt cible `newicody/projects`, sous
**Settings → Secrets and variables → Actions → Repository secrets** :

- `AUTODOC_EXCHANGE_GIT_TOKEN` : PAT limité à ce dépôt, Contents read/write,
  utilisé uniquement pour restaurer ou publier les artefacts Git ;
- `AUTODOC_ISSUE_COMMENT_TOKEN` : PAT limité à ce dépôt, Issues read/write,
  utilisé uniquement pour publier le commentaire consultatif.

Le jeton automatique `github.token` est fourni par Actions et borné par le
bloc `permissions` du workflow. `GH_TOKEN` et `GITHUB_TOKEN` sont des noms
d'environnement de réception, pas des secrets supplémentaires. Aucun jeton
n'est versionné.

## Validation à fournir

Un script d'acceptation fonctionnelle reste à créer. Il devra, après demande
explicite de l'opérateur, créer une Issue de test identifiée comme telle,
attendre le workflow, puis relire et valider l'enveloppe Git, son digest,
le comportement de rejeu et le commentaire. Il devra distinguer ce test
initial du test complet de la chaîne A1 → A2 → A3, qui attend le raccordement
vivant du serveur et du workflow de reformulation.

Le script de préparation
`templates/github/projects-repository/scripts/check_projects_bundle_readiness.py`
est un diagnostic en lecture seule ; il ne remplace pas ce test fonctionnel.
