# Règle 0302 — Accès cellulaire aux modèles LLM

1. Il y a un `LLMAccessComponent` par modèle génératif activé. Chaque modèle
   possède sa propre instance, déclarée comme racine du Registry canonique de
   Scheduler B. C'est un composant ordinaire qui communique par
   `CELL_MESSAGE` sur l'EventBus partagé. Le `ComponentProxy` est un adaptateur
   de dispatch géré par Scheduler B, pas un proxy possédé par le composant.
   Le composant LLM n'est jamais enfant d'un spécialiste.
2. Une instance ne possède qu'un seul modèle et son runtime. Elle possède son
   propre `BackendRegistry` et son propre `InferenceAdapter`, tous deux
   limités à ce modèle. Il n'existe aucun routeur multi-modèles dans une
   instance LLM.
3. `config/language_models.ini [models]` porte les paramètres communs
   d'accès, dont `max_prompt_chars`. Chaque entrée de modèle porte sa propre
   `component_ref`, sa référence modèle, son backend, son activation, sa
   qualification, sa révision et son `path_key`. Les chemins physiques
   proviennent de `config/paths.ini`. Deux modèles activés ne peuvent partager
   ni `model_ref` ni `component_ref`.
4. L'allowlist de chaque instance est construite depuis les références des
   spécialistes racines réellement décrits par la Gare. Tout spécialiste
   racine composé peut adresser chaque composant LLM par EventBus ; aucun
   appelant n'est ajouté manuellement à chaque section modèle. Les composants
   non spécialistes et appelants non composés restent refusés.
5. Les demandes arrivent exclusivement par `CELL_MESSAGE` via Scheduler
   B/EventBus. Le `model_ref` de la commande identifie le modèle unique servi
   par le composant destinataire ; il ne sélectionne pas un runtime parmi
   plusieurs. Le prompt UTF-8 transite par `DataHandle`/memfd avec schéma,
   taille et digest vérifiés.
6. Le résultat texte revient dans un DataHandle distinct. La réponse contient
   la corrélation, les références, digests, modèle servi, backend, révision et
   qualification. Le composant n'effectue aucune persistance métier PostgreSQL
   et ne décide ni de la validité scientifique ni de l'admission.
7. Chaque spécialiste consommateur utilise un adaptateur/client cellulaire
   léger par modèle, associant `model_ref` à la `component_ref` de son
   instance. Ce client n'est ni un composant runtime, ni un runtime de modèle,
   ni un `BackendRegistry`.
8. La qualification `experimental` ou `qualified` est attachée au modèle.
   Un consommateur doit explicitement autoriser l'usage expérimental ; un
   modèle expérimental n'est jamais traité comme `production_qualified`.
9. Le LLM est un fournisseur de génération, jamais une autorité de preuve, de
   validation, d'identité spécialiste ou d'admission. Toute sortie reste une
   proposition à valider.
10. OpenVINO GenAI est le premier backend concret, non une dépendance du noyau.
    Ajouter un autre modèle ajoute une instance LLM indépendante, sans créer
    de bus, Scheduler, Dispatcher, transport ou orchestrateur parallèle.

Le SDF est le premier consommateur actuellement raccordé. Il ne possède aucun
composant LLM : il adresse par EventBus l'instance correspondant au modèle
choisi. Aucun composant ne possède de proxy ; Scheduler B assure l'enregistrement
et le dispatch cellulaire. Son gateway scientifique, ses prompts métier, l'évaluation structurée,
les budgets et les reçus durables restent spécifiés séparément dans le plan SDF.
