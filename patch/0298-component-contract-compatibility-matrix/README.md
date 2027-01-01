# 0298-component-contract-compatibility-matrix — Cartographie de compatibilité des composants et contrats

## Base et portée
- Branche : `docs/unification-027x`
- Base : `5c3047931df6895bfe8f0fbcb5228d5eb835bf7b`
- Lot documentaire préparatoire à la reprise de la composition Gare/SDF et à la migration déclarative INI.

## Modifications
- Ajoute une matrice distinguant spécialistes, composants runtime, composition métier, providers, services d'autorité et contrats.
- Croise les contrats de cycle de vie, hiérarchie, communication cellulaire, DataHandle/memfd, configuration, mémoire et parcours vertical SDF.
- Signale explicitement les composants Relay, Kiosk, Metro Opera et Bibliothèque non retrouvés dans le chemin runtime audité, sans en inventer les factories.
- Distingue l'appartenance fonctionnelle SDF→Gare de la relation parent/enfant de ComponentHierarchy.
- Cadre l'étape suivante du compilateur INI et de sa consommation par ComponentMeta.

## Invariants conservés
Scheduler B unique ; Component/ComponentProxy/ComponentCellAccess existants ; aucune communication Python directe entre composants ; PostgreSQL autoritatif ; Qdrant reconstructible ; E5 distinct du LLM ; aucun runtime, registre, bus, gateway ou store parallèle.

## Validation
- Tests, Ruff et Pyright non exécutés par l'assistant : lot documentaire uniquement.
- Relecture source effectuée sur les contrats et fichiers indiqués dans la matrice.
- Validation locale du mainteneur requise avant application/clôture.
