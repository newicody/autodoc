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


## Catalogue des dépendances scientifiques candidates

Les familles ci-dessous sont des candidats par laboratoire, pas des dépendances
globales ni une déclaration d'installation. Le catalogue d'usage et les
frontières d'exécution sont maintenus dans
[Laboratoires spécialisés et exécution des recherches](architecture/LABORATORIES_AND_RESEARCH_EXECUTION.md).

| Famille | Candidats à évaluer |
|---|---|
| Calcul numérique / mathématiques | NumPy, SciPy, SymPy, mpmath, pandas, Polars, xarray, statsmodels |
| Recherche et optimisation | CVXPY, Pyomo, CasADi, OR-Tools, HiGHS, CBC, IPOPT, Optuna |
| Monte-Carlo / incertitude | NumPy Generator, Numba, JAX, PyMC, emcee, SALib |
| Sources scientifiques | Crossref, OpenAlex, arXiv, Semantic Scholar, Zotero |
| Scraping | Scrapy, BeautifulSoup, lxml, trafilatura, selectolax, Playwright |
| Langage / recherche sémantique | OpenVINO E5, tokenizers, Transformers, sentence-transformers, spaCy |
| Deep learning | PyTorch, JAX, ONNX Runtime, OpenVINO |
| Image / voix | Diffusers, ComfyUI, OpenCV, Pillow, Piper, Kokoro, Whisper |
| Interactif | JupyterLab, ipykernel, ipywidgets, Panel, Dash |
| Graphes | NetworkX, igraph, graph-tool, Graphviz, Gephi, Cytoscape |
| CAO / électronique | FreeCAD, Open CASCADE, CadQuery, KiCad, SKiDL, xschem, ngspice |
| Maillage / mécanique / CFD | SALOME, Gmsh, Code_Aster, CalculiX, OpenFOAM, SU2, Elmer, FEniCSx, PETSc, ParaView |
| Chimie / matériaux | RDKit, Open Babel, ASE, pymatgen, matminer, Psi4, PySCF, CP2K, Quantum ESPRESSO, LAMMPS, OVITO |
| Monte-Carlo physique | OpenMC, Geant4 |

Aucun de ces candidats ne doit être ajouté à un manifeste global par simple
présence dans le tableau. La dépendance est déclarée dans le profil du
laboratoire concerné, avec justification, version, licence, API, coût,
compatibilité Gentoo, ressources et tests. Les applications natives et
solveurs sont des providers `local_process`; les bibliothèques sont chargées
dans un adaptateur `in_process` lorsque cela est sûr et adapté.
