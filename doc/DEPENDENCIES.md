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

## Catalogue étendu — solveurs, simulation, recherche et médias

Cette liste est volontairement large et constitue un inventaire de candidats à qualifier. Elle regroupe solveurs, langages de modélisation, bibliothèques et outils de pré/post-traitement. Elle ne signifie ni installation sur Gentoo, ni compatibilité de version, ni autorisation de licence.

### Optimisation, recherche opérationnelle et contraintes
- LP/MILP/QP : HiGHS, SCIP, CBC, CLP, GLPK, SoPlex, GLOP, OR-Tools.
- CP/SAT/SMT : OR-Tools CP-SAT, MiniZinc, Gecode, Choco Solver, Chuffed, Z3, cvc5, Boolector, Yices.
- Conique/convexe : Clarabel, SCS, ECOS, COSMO, ProxSuite, OSQP, CVXOPT, CSDP, SDPA, DSDP.
- Non linéaire : Ipopt, NLopt, SciPy optimize, COBYLA, SLSQP, GEKKO.
- MINLP/global : SCIP, Couenne, Bonmin, Juniper, MindtPy, Alpine, MAiNGO, SHOT.
- Modélisation/interfaces : Pyomo, CVXPY, PuLP, python-mip, PySCIPOpt, MathOpt, JuMP, CasADi, PyOptInterface.
- Routage/ordonnancement : OR-Tools, jsprit, VROOM, Timefold Solver, OptaPlanner, MiniZinc.

### Optimisation stochastique, heuristiques et métaheuristiques
- Optuna, Nevergrad, DEAP, pymoo, inspyred, mealpy, scikit-optimize, Hyperopt, Ray Tune, BoTorch, Ax, Trieste, SMAC3, ConfigSpace.
- CMA-ES, differential evolution, algorithmes génétiques, essaim particulaire, recuit simulé, recherche tabou, GRASP, VNS, NSGA-II/III, MOEA/D, Hyperband/ASHA.
- MCTS, OpenSpiel, RLlib, PettingZoo, Gymnasium, Stable-Baselines3, CleanRL.
- Surrogates/DoE : OpenTURNS, Dakota, SALib, SMT, UQpy, BoFire, PyDOE3, OApackage, OpenMDAO, GPyTorch.

### Monte-Carlo, statistiques et incertitude
- Calcul/échantillonnage : NumPy Generator, SciPy.stats/qmc, Numba, JAX, CuPy, PyTorch, TensorFlow Probability.
- UQ/fiabilité/sensibilité : OpenTURNS, Dakota, UQpy, SALib, chaospy, Uncertainpy, EasyVVUQ, MUQ.
- Inférence : PyMC, emcee, ArviZ, Stan/CmdStanPy, NumPyro, BlackJAX, Pyro, TensorFlow Probability, Bilby.
- Simulation spécialisée : OpenMC, Geant4, MOOSE modules, ROOT/RooFit.
- Plans d'expérience : BoFire, Pyomo.DoE, OpenTURNS, SciPy QMC, SMT, pyDOE3, OApackage.
- Analyse : pandas, Polars, xarray, Dask, DuckDB, Apache Arrow, Zarr, HDF5/h5py, NetCDF, Parquet, statsmodels.

### Algèbre numérique et calcul haute performance
- BLAS/LAPACK : OpenBLAS, BLIS, FlexiBLAS, LAPACK, SuiteSparse.
- Solveurs creux : PETSc, SLEPc, Trilinos, hypre, SuperLU, SuperLU_DIST, MUMPS, PaStiX, STRUMPACK, UMFPACK, CHOLMOD, Eigen.
- FFT/tableaux : FFTW, NumPy, SciPy, pocketfft.
- Parallélisme : OpenMP, Open MPI, MPICH, hwloc, Kokkos, RAJA, OpenCL, SYCL, mpi4py.
- Exécution/campagnes : Dask, Ray, joblib, Parsl, Snakemake, Nextflow, CWL.
- Stockage : HDF5, Zarr, NetCDF, ADIOS2, Arrow, Parquet, TileDB.

### Mathématiques symboliques et calcul formel
- SymPy, SageMath, Maxima, Giac/Xcas, GNU Octave, R, Julia, mpmath, FLINT, Arb, GMP, MPFR, python-flint.
- Différentiation automatique : JAX, Enzyme, CasADi, PyTorch autograd, TensorFlow autodiff.
- Géométrie/topologie : CGAL, Open CASCADE, GUDHI, Ripser, Dionysus, Regina, polymake.

### Mécanique, FEM, multiphysique et structures
- Code_Aster, CalculiX, Code_Saturne, Elmer, MOOSE, deal.II, MFEM, libMesh, FEniCSx/DOLFINx, Firedrake, FreeFEM, SfePy, scikit-fem, GetDP, Kratos Multiphysics, OpenSees, OpenModelica.
- Dynamique multicorps/robotique : Project Chrono, Drake, Pinocchio, MuJoCo, Newton, Siconos, Open Dynamics Engine, RBDL, Orocos KDL.
- Maillage/visualisation : SALOME, Gmsh, Netgen/NGSolve, meshio, MeshLab, PyVista, VTK, ParaView, VisIt.

### Fluides, CFD, combustion et thermique
- OpenFOAM, SU2, Code_Saturne, Nektar++, PyFR, Nek5000, nekRS, Elmer, FDS, MFiX, Basilisk, Palabos, OpenLB, waLBerla, XLB, JAX-Fluids, Trixi.jl, MFC, AMReX/Pele, DualSPHysics, PySPH, SPHinXsys, TELEMAC-MASCARET.
- Thermodynamique/propriétés : CoolProp, Cantera, ThermoPack.

### Particules, matériaux, atomistique et plasmas
- LAMMPS, GROMACS, OpenMM, HOOMD-blue, DL_POLY, Yade, LIGGGHTS, MercuryDPM, SPHERA.
- Matériaux : ASE, pymatgen, matminer, atomate2, AiiDA, jobflow, OPTIMADE clients, OVITO, GPAW.
- Chimie quantique/DFT : Psi4, PySCF, CP2K, Quantum ESPRESSO, ABINIT, GPAW, NWChem, OpenMolcas.
- Plasmas/PIC : WarpX, PIConGPU, Smilei, FBPIC, OPAL.
- Électromagnétisme/acoustique : openEMS, Meep, gprMax, scuff-em, Bempp, Palace, k-Wave.

### Chimie, molécules et procédés
- RDKit, Open Babel, Avogadro, cclib, ASE, Cantera, ChemPy, Packmol, RMG-Py, DWSIM, BioSTEAM.

### Électronique, circuits et systèmes
- KiCad, ngspice, Xyce, Qucs-S, xschem, SKiDL, Verilator, Icarus Verilog, GHDL, Yosys, nextpnr, OpenROAD, Magic, Netgen LVS, KLayout, OpenEMS, FEMM.

### Recherche documentaire, scraping et connaissances
- Crossref, OpenAlex, arXiv API, Semantic Scholar API, Europe PMC, PubMed, CORE, Unpaywall, OpenAIRE, DOAJ, Zotero, JabRef, GROBID, CERMINE.
- Scrapy, Playwright, Selenium, BeautifulSoup, lxml, selectolax, trafilatura, newspaper4k, jusText, Readability, Apache Tika, PyMuPDF, OCRmyPDF, Tesseract, PaddleOCR, docling, Marker.
- Graphes : NetworkX, igraph, graph-tool, rustworkx, RDFLib, Apache Jena, Oxigraph, Graphviz, Gephi, Cytoscape, Neo4j Community.

### IA, langage, deep learning, vision et images
- PyTorch, JAX, Keras, TensorFlow, ONNX Runtime, OpenVINO, llama.cpp, vLLM, SGLang, Transformers, tokenizers, sentence-transformers, spaCy, Stanza, Flair, Gensim.
- Embeddings/reranking : multilingual-e5, BGE, GTE, ColBERT, FlagEmbedding, sentence-transformers, FlashRank.
- Images/vision : Diffusers, ComfyUI, InvokeAI, AUTOMATIC1111, Krita AI Diffusion, OpenCV, Pillow, scikit-image, Kornia, Albumentations, Detectron2, MMDetection, Segment Anything, MONAI.
- Génération 3D : Blender, Open3D, Kaolin, Nerfstudio, COLMAP, Meshroom/AliceVision.

### Vidéo, montage, animation et diffusion
- FFmpeg, GStreamer, MLT, MediaInfo, HandBrake, MKVToolNix, LosslessCut, Avidemux, Shotcut, Kdenlive, OpenShot, Blender VSE, Natron, Olive.
- Capture/diffusion : OBS Studio, GStreamer, v4l2loopback, PipeWire, mpv, VLC, libplacebo.
- Sous-titres/OCR/transcription : Whisper/faster-whisper, whisper.cpp, Subtitle Edit, Aegisub, Tesseract, PaddleOCR, WhisperX, stable-ts.
- Traitement vidéo IA : OpenCV, PyAV, Decord, PySceneDetect, VapourSynth, RIFE, Real-ESRGAN, BasicVSR++, Video2X.

### Audio, musique, voix et DSP
- Édition : Audacity, Tenacity, Ardour, Qtractor, Rosegarden, Sonic Visualiser, Sonic Pi.
- DAW/synthèse : LMMS, Hydrogen, Zrythm, Carla, Bespoke Synth, SuperCollider, Pure Data, Csound, Faust, Fluidsynth, TiMidity++, Yoshimi, Surge XT.
- Composition/notation : MuseScore Studio, LilyPond, Frescobaldi, TuxGuitar, Rosegarden, Denemo.
- DJ/live : Mixxx, xwax, SooperLooper, Giada.
- Audio système/DSP : PipeWire, JACK, ALSA, LV2, LADSPA, libsndfile, PortAudio, RtAudio, Rubber Band, SoundTouch, librosa, Essentia.
- Voix/TTS : Piper, Kokoro, Mimic 3, eSpeak NG, RHVoice, Festival, MaryTTS.
- Reconnaissance : Whisper, whisper.cpp, faster-whisper, Vosk, Kaldi, sherpa-onnx, NeMo.
- Génération musicale : MusicGen/AudioCraft, Riffusion, Magenta, DDSP, ACE-Step. Vérifier séparément les licences des poids, corpus et sorties.
- Séparation/restauration : Demucs, Spleeter, DeepFilterNet, RNNoise, noisereduce.

### Interactivité, notebooks et visualisation
- JupyterLab, JupyterHub, ipykernel, ipywidgets, Voilà, Panel, Dash, Bokeh, napari, VisPy, PyVista, ParaView, VisIt, Blender.
- Séries/observabilité : Prometheus, Grafana, Apache Superset, Vega/Altair, Matplotlib, Plotly, Datashader, HoloViews.

### Gestion de campagnes et reproductibilité
- MLflow, DVC, Aim, Sacred, ClearML, Pachyderm, Quilt, lakeFS, Snakemake, Nextflow, CWL, REANA.
- Ces outils ne deviennent pas un second Scheduler : ne retenir que des bibliothèques ou adaptateurs compatibles avec l'autorité MissiPy.

### Qualification obligatoire
Pour chaque candidat, enregistrer catégorie, licence exacte du code et des modèles, version/maintenance, API/CLI, exécution locale, parallélisme, déterminisme, checkpoints, reprise, métriques, formats, ressources, dépendances natives, compatibilité Gentoo/Python et preuve de test. Séparer open source, source-available, freeware et propriétaire. Les licences des poids et jeux de données sont évaluées séparément du code.