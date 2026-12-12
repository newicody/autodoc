# Catalogue des logiciels scientifiques et techniques

## Statut

Inventaire de candidats open source à qualifier, non manifeste d'installation. Les logiciels sont classés par problème scientifique et capacité, puis différenciés lorsqu'ils couvrent un même thème avec une méthode ou un niveau distinct. Les licences du code, des modèles/poids et des jeux de données doivent être vérifiées séparément. La présence dans ce catalogue ne prouve ni disponibilité sur Gentoo, ni maintenance, ni compatibilité avec la version Python locale.

## 1. Optimisation mathématique et recherche opérationnelle

### Programmation linéaire, entière et quadratique
- **HiGHS** : LP, MILP et QP ; bon candidat généraliste léger et moderne.
- **SCIP** : MILP, MINLP, contraintes et branch-and-bound ; plus large et configurable, adapté aux problèmes combinatoires/non linéaires mixtes.
- **CBC / CLP** : CBC pour MILP, CLP pour LP ; pile COIN-OR classique, utile comme référence indépendante.
- **GLPK** : LP/MILP de taille modérée ; solution libre historique, souvent moins performante sur les grands cas.
- **SoPlex** : LP avec attention à la précision numérique et à l'arithmétique exacte.
- **GLOP** : LP, principalement via OR-Tools ; intégration pratique aux modèles de planification.
- **COPT / Gurobi / CPLEX** ne sont pas retenus dans le catalogue open source : propriétaires, même si leurs interfaces sont parfois gratuites sous conditions.

### Programmation par contraintes, SAT et SMT
- **OR-Tools CP-SAT** : planification, affectation, ordonnancement et contraintes entières ; très bon candidat pour les problèmes discrets.
- **MiniZinc** : langage de modélisation déclaratif ; permet de comparer plusieurs solveurs compatibles sans réécrire le modèle.
- **Gecode** : moteur de programmation par contraintes, utile pour contraintes globales et recherche combinatoire.
- **Choco Solver** : solveur Java CP ; alternative indépendante pour comparer les stratégies de propagation.
- **Chuffed** : CP avec apprentissage de conflits, particulièrement utile sur contraintes complexes.
- **Z3 / cvc5 / Yices / Boolector** : SMT, vérification de formules, arithmétique et logique ; pas des remplaçants directs d'un solveur LP/MILP.

### Optimisation convexe, conique et non linéaire
- **Clarabel** : solveur conique intérieur, adapté aux problèmes convexes modernes.
- **SCS** : solveur conique de premier ordre, utile pour très grands problèmes où une précision modérée suffit.
- **ECOS** : SOCP/convexe de taille petite à moyenne ; empreinte réduite.
- **COSMO** : optimisation conique avec structure exploitable et intégration Julia.
- **OSQP** : QP convexe, particulièrement intéressant pour contrôle et optimisation répétée.
- **ProxSuite** : méthodes proximales pour QP et optimisation structurée.
- **Ipopt** : NLP continu local ; excellent candidat pour problèmes lisses, ne garantit pas l'optimum global.
- **NLopt** : collection d'algorithmes locaux et globaux, gradients ou sans gradient ; API unifiée plutôt qu'un solveur unique.
- **GEKKO** : modélisation et optimisation dynamique, estimation et contrôle.
- **Couenne / Bonmin / Juniper / MindtPy / Alpine / MAiNGO / SHOT** : MINLP et/ou optimisation globale ; leurs hypothèses, licences et dépendances diffèrent, à qualifier au cas par cas.

### Modélisation et interfaces
- **Pyomo** : modélisation algébrique riche et multi-solveurs ; bon choix pour campagnes comparatives.
- **CVXPY** : modélisation convexe déclarative en Python ; vérifie les disciplines DCP/DQCP.
- **PuLP / python-mip / PySCIPOpt** : interfaces Python ciblées LP/MILP ; PySCIPOpt expose plus finement SCIP.
- **MathOpt** : interface unifiée OR-Tools vers plusieurs solveurs.
- **JuMP** : modélisation mathématique Julia, très expressive et performante.
- **CasADi** : graphes symboliques, dérivées automatiques et optimisation dynamique/contrôle.
- **PyOptInterface** : interface multi-solveurs bas niveau.
- **SciPy.optimize** : optimisation numérique générale, indispensable comme socle mais pas un moteur MILP complet.

## 2. Recherche stochastique, métaheuristiques et optimisation multiobjectif

- **Optuna** : optimisation d'hyperparamètres avec pruning et stockage d'études ; adapté au réglage de paramètres.
- **Nevergrad** : optimisation sans gradient et boîte noire ; large portefeuille d'algorithmes.
- **DEAP / inspyred / mealpy** : cadres d'algorithmes évolutionnaires et métaheuristiques ; plus de contrôle sur les opérateurs que les outils d'optimisation d'hyperparamètres.
- **pymoo** : optimisation multiobjectif, contraintes, NSGA-II/III, MOEA/D et analyse de fronts de Pareto.
- **scikit-optimize / Hyperopt / SMAC3 / ConfigSpace** : optimisation séquentielle et configuration d'expériences ; comparer leurs modèles de substitution et stratégies d'acquisition.
- **BoTorch / Ax / Trieste / GPyTorch** : optimisation bayésienne et modèles probabilistes ; utiles lorsque chaque évaluation coûte cher.
- **CMA-ES, differential evolution, PSO, algorithmes génétiques, recuit simulé, recherche tabou, GRASP et VNS** : familles d'algorithmes à exécuter via bibliothèques adaptées ; garder algorithme, paramètres et graines comme provenance.
- **Hyperband / ASHA / Ray Tune** : allocation adaptative de budget et arrêt anticipé ; ce sont des stratégies de campagne, pas des solveurs du problème mathématique.
- **MCTS / OpenSpiel** : recherche arborescente et jeux/décisions séquentielles ; distincts des optimisations continues.
- **Gymnasium, PettingZoo, RLlib, Stable-Baselines3, CleanRL** : environnements et apprentissage par renforcement ; à réserver aux problèmes où l'interaction séquentielle est justifiée.

## 3. Monte-Carlo, plans d'expérience, statistiques et incertitude

### Génération d'échantillons et calcul
- **NumPy Generator** : générateurs pseudo-aléatoires reproductibles, socle par défaut.
- **SciPy.stats / scipy.stats.qmc** : distributions, tests statistiques, quasi-Monte-Carlo, Sobol et Latin hypercube.
- **Numba** : compilation JIT de boucles numériques CPU ; utile si NumPy vectorisé ne suffit pas.
- **JAX** : calcul vectorisé, autodiff et accélération CPU/GPU ; PRNG fonctionnel explicite, adapté aux lots massifs.
- **CuPy** : API proche de NumPy sur GPU NVIDIA/CUDA ; ne pas supposer utilisable sans matériel et runtime compatibles.
- **PyTorch / TensorFlow Probability** : calcul tensoriel probabiliste et GPU ; plus lourds, à retenir si déjà nécessaires au laboratoire.

### UQ, sensibilité et fiabilité
- **OpenTURNS** : incertitude, fiabilité, sensibilité, propagation et plans d'expérience ; plateforme intégrée.
- **Dakota** : orchestration d'études paramétriques, UQ et optimisation autour de codes externes ; particulièrement adapté aux simulateurs natifs.
- **UQpy** : UQ Python modulaire, échantillonnage et fiabilité.
- **SALib** : analyse de sensibilité globale (Sobol, Morris, FAST) ; complément ciblé, pas un moteur de simulation.
- **chaospy / Uncertainpy / EasyVVUQ / MUQ** : chaos polynomial, propagation d'incertitude et couplage de modèles ; spécialités à comparer sur les besoins concrets.

### Inférence et plans expérimentaux
- **PyMC / Pyro / NumPyro / Stan-CmdStanPy / BlackJAX** : inférence bayésienne ; moteurs et écosystèmes distincts (NUTS/HMC, programmation probabiliste, JAX ou compilation).
- **emcee** : MCMC ensemble, utile pour postérieurs continus.
- **ArviZ** : diagnostic et comparaison de chaînes/postérieurs, complément d'analyse.
- **Bilby** : inférence bayésienne spécialisée notamment en astrophysique.
- **BoFire / Pyomo.DoE / SMT / pyDOE3 / OApackage** : conception optimale d'expériences, plans factoriels et plans orthogonaux.
- **OpenMC / Geant4 / ROOT-RooFit** : Monte-Carlo physique spécialisé (neutrons, transport de particules, analyse HEP) ; pas des bibliothèques statistiques génériques.

## 4. Algèbre numérique, calcul parallèle et données scientifiques

- **OpenBLAS / BLIS / FlexiBLAS** : implémentations BLAS ; comparer selon CPU et distribution.
- **LAPACK / SuiteSparse** : algèbre dense et familles de matrices creuses.
- **PETSc / Trilinos / hypre / SLEPc** : solveurs distribués, systèmes creux et problèmes aux valeurs propres ; adaptés au HPC.
- **MUMPS / SuperLU_DIST / PaStiX / STRUMPACK** : factorisations creuses directes ou hybrides, avec compromis mémoire/parallelisme.
- **UMFPACK / CHOLMOD / Eigen** : bibliothèques spécialisées ou C++ embarquables, plus ciblées.
- **FFTW / pocketfft** : transformées de Fourier ; FFTW pour plans optimisés, pocketfft comme backend léger.
- **OpenMP / Open MPI / MPICH / mpi4py** : parallélisme partagé et distribué ; MPI pour répartir les tâches sur plusieurs processus/nœuds.
- **Kokkos / RAJA / OpenCL / SYCL** : portabilité des kernels parallèles et accélérateurs.
- **Dask / Ray / joblib / Parsl** : exécution de tâches et calcul distribué ; à intégrer comme bibliothèques/providers, jamais comme ordonnanceur maître concurrent du Scheduler MissiPy.
- **HDF5 / h5py / Zarr / NetCDF / ADIOS2 / Arrow / Parquet / TileDB** : stockage tabulaire, multidimensionnel, distribué ou colonne ; choisir selon accès, compression et parallélisme.

## 5. Mathématiques symboliques, différentiation et géométrie

- **SymPy** : algèbre symbolique Python et dérivations ; interface naturelle.
- **SageMath** : environnement mathématique intégré, algèbre, théorie des nombres et géométrie.
- **Maxima / Giac-Xcas** : systèmes de calcul formel indépendants, utiles comme résultats croisés.
- **GNU Octave / R / Julia** : environnements numériques généralistes ; Julia se distingue par compilation JIT et calcul scientifique natif, R par statistiques.
- **mpmath / FLINT / Arb / GMP / MPFR / python-flint** : précision arbitraire, entiers et calcul certifié/ball arithmetic.
- **JAX / Enzyme / CasADi / PyTorch autograd** : différentiation automatique ; distinguer transformation de programmes, dérivées symboliques et graphes de calcul.
- **CGAL / Open CASCADE** : géométrie computationnelle et B-rep/CAO, rôles différents.
- **GUDHI / Ripser / Dionysus / Regina / polymake** : topologie computationnelle, homologie persistante et géométrie discrète.

## 6. Mécanique, structures, FEM et multiphysique

- **Code_Aster** : éléments finis structures, thermique et multiphysique ; environnement industriel complet.
- **CalculiX** : FEM structure/thermique, formats et workflows proches des solveurs classiques.
- **Elmer** : FEM multiphysique et thermique, solveur généraliste.
- **MOOSE** : framework multiphysique extensible pour simulations couplées ; infrastructure de développement de solveurs.
- **deal.II / MFEM / libMesh** : bibliothèques C++ FEM haute performance, demandent de construire l'application numérique.
- **FEniCSx-DOLFINx / Firedrake / FreeFEM / SfePy / scikit-fem / GetDP** : FEM pilotable par formulations ; Python pour FEniCSx, Firedrake et SfePy, langage/formulation propre pour FreeFEM.
- **Kratos Multiphysics / OpenSees** : multiphysique et ingénierie des structures/génie civil.
- **Project Chrono / Drake / MuJoCo / Newton / Siconos / ODE** : dynamique multicorps et simulation physique ; Drake/Pinocchio orientés robotique, MuJoCo dynamique rapide et contrôle.
- **SALOME / Gmsh / Netgen-NGSolve / meshio** : préparation, génération et conversion de maillages ; distincts des solveurs.
- **PyVista / VTK / ParaView / VisIt / OVITO** : visualisation et post-traitement, non solveurs.

## 7. Fluides, CFD, combustion et thermique

- **OpenFOAM** : CFD généraliste open source, large écosystème et nombreux modèles.
- **SU2** : CFD et optimisation aérodynamique/multidisciplinaire, fort intérêt pour l'optimisation de formes.
- **Code_Saturne** : CFD généraliste orientée ingénierie et thermique.
- **Nektar++ / Nek5000 / nekRS** : méthodes spectrales/spectral-element haute précision ; nekRS cible GPU.
- **PyFR** : flux d'ordre élevé et flux reconstruction, intéressant pour architectures accélérées.
- **Elmer** : CFD parmi ses capacités multiphysiques.
- **FDS** : dynamique des incendies et fumées, domaine spécialisé.
- **MFiX** : écoulements gaz-solide et lits fluidisés.
- **Basilisk / Palabos / OpenLB / waLBerla / XLB** : méthodes lattice-Boltzmann ou grilles adaptatives ; Basilisk pour interfaces libres/adaptation, XLB pour LBM accéléré JAX.
- **DualSPHysics / PySPH / SPHinXsys / SPHERA** : méthodes SPH sans maillage, fluides et interactions multiphysiques.
- **TELEMAC-MASCARET** : hydraulique, rivières, estuaires et côtes.
- **CoolProp / Cantera / ThermoPack** : propriétés thermophysiques, cinétique chimique et équilibres ; bibliothèques de modèles, pas CFD complètes.
- **AMReX / Pele** : infrastructure AMR et combustion réactive haute performance.

## 8. Particules, matériaux, chimie quantique et plasmas

- **LAMMPS / GROMACS / OpenMM / HOOMD-blue / DL_POLY** : dynamique moléculaire ; LAMMPS polyvalent, GROMACS biomoléculaire performant, OpenMM programmable GPU, HOOMD particules/soft matter.
- **Yade / LIGGGHTS / MercuryDPM / SPHERA** : éléments discrets et milieux granulaires.
- **ASE / pymatgen / matminer / atomate2 / AiiDA / jobflow / OPTIMADE** : construction, caractérisation, workflows et provenance des matériaux ; complémentaires aux solveurs électroniques.
- **GPAW / Psi4 / PySCF / CP2K / Quantum ESPRESSO / ABINIT / NWChem / OpenMolcas** : DFT et chimie quantique ; distinguer codes périodiques, moléculaires, ab initio et méthodes multiréférences.
- **WarpX / PIConGPU / Smilei / FBPIC / OPAL** : simulations plasma/PIC ; architectures et modèles physiques différents.
- **OpenMC / Geant4** : transport Monte-Carlo neutronique ou particulaire.
- **OVITO** : visualisation/analyse des trajectoires et microstructures ; post-traitement des simulations.

## 9. Chimie moléculaire, procédés et biologie computationnelle

- **RDKit** : chimio-informatique, fingerprints, sous-structures et propriétés moléculaires.
- **Open Babel** : conversion de formats chimiques et utilitaires moléculaires.
- **Avogadro** : construction et inspection interactive de molécules.
- **cclib** : extraction de résultats de codes de chimie quantique.
- **Packmol** : préparation de configurations moléculaires.
- **RMG-Py / ChemPy** : cinétique et réaction chimique.
- **DWSIM / BioSTEAM** : simulation de procédés, flowsheets et bioraffineries.
- **Biopython / MMseqs2 / HMMER / BLAST+ / MAFFT / IQ-TREE** : bioinformatique, alignement, recherche de séquences et phylogénie ; outils distincts à qualifier selon les licences et banques de données.

## 10. Électronique, circuits, logique et conception numérique

- **KiCad / SKiDL / xschem / Qucs-S** : CAO électronique, génération programmatique de schémas et capture.
- **ngspice / Xyce** : simulation SPICE ; Xyce vise les circuits de grande taille et le calcul parallèle.
- **Verilator / Icarus Verilog / GHDL** : simulation HDL, avec différences de langage et de performances.
- **Yosys / nextpnr / OpenROAD** : synthèse logique, placement-routage et flow numérique open source.
- **Magic / Netgen LVS / KLayout / FEMM** : layout, vérification, géométrie et simulation électromagnétique ciblée.

## 11. Recherche bibliographique, extraction et graphes de connaissances

- **Crossref / OpenAlex / arXiv / Semantic Scholar / Europe PMC / PubMed / CORE / Unpaywall / OpenAIRE / DOAJ** : découverte et métadonnées ; couverture et conditions d'accès différentes.
- **Zotero / JabRef** : gestion bibliographique locale et synchronisation.
- **GROBID / CERMINE / Docling / Marker / Apache Tika / PyMuPDF** : extraction structurée de documents ; PDF scientifiques, tableaux et mise en page diffèrent.
- **Scrapy** : crawl contrôlé ; **Playwright / Selenium** : navigateur automatisé ; **BeautifulSoup / lxml / selectolax** : parsing HTML ; **trafilatura / jusText / Readability / newspaper4k** : extraction de contenu principal.
- **Tesseract / PaddleOCR / OCRmyPDF** : OCR et préparation de PDF, avec compromis de langue, qualité et accélération.
- **NetworkX / igraph / graph-tool / rustworkx** : graphes en mémoire ; performances et ergonomie diffèrent.
- **RDFLib / Apache Jena / Oxigraph** : graphes RDF et requêtes sémantiques.
- **Graphviz / Gephi / Cytoscape / Neo4j Community** : rendu, exploration visuelle, analyse biologique/réseaux et base graphe ; rôles complémentaires.

## 12. IA, langage, embeddings, vision et génération d'images

- **PyTorch / JAX / TensorFlow-Keras** : frameworks de calcul et entraînement ; JAX se distingue par transformations fonctionnelles, PyTorch par écosystème, TensorFlow par stack déploiement.
- **ONNX Runtime / OpenVINO** : runtimes d'inférence ; OpenVINO prioritaire pour matériel Intel, ONNX Runtime pour portabilité des modèles ONNX.
- **Transformers / tokenizers / sentence-transformers / spaCy / Stanza / Flair / Gensim** : modèles et traitements linguistiques ; usages NLP différents.
- **E5 / BGE / GTE / ColBERT / FlagEmbedding / FlashRank** : embeddings denses, embeddings spécialisés et reranking ; les modèles et poids ont leurs propres licences.
- **llama.cpp / vLLM / SGLang** : inférence LLM ; llama.cpp pour quantification locale CPU/GPU, vLLM/SGLang pour service haute concurrence.
- **Diffusers / ComfyUI / InvokeAI / AUTOMATIC1111 / Krita AI Diffusion** : pipelines et interfaces de génération d'images ; interfaces, extensions et licences à examiner séparément.
- **OpenCV / Pillow / scikit-image / Kornia / Albumentations** : traitement d'image, vision et augmentation.
- **Detectron2 / MMDetection / Segment Anything / MONAI** : détection, segmentation et imagerie médicale.
- **Blender / Open3D / Kaolin / Nerfstudio / COLMAP / Meshroom** : création 3D, géométrie, reconstruction et NeRF.

## 13. Vidéo, montage, animation, capture et analyse

- **FFmpeg** : conversion, codecs, filtres, mux/demux et traitement batch ; brique centrale d'automatisation.
- **GStreamer** : pipelines multimédias temps réel et intégration de flux/capture ; plus modulaire que FFmpeg pour les graphes de streaming.
- **MLT** : moteur de montage non linéaire utilisé par Kdenlive.
- **Kdenlive / Shotcut / OpenShot / Olive** : montage non linéaire ; Kdenlive/Shotcut s'appuient sur MLT, OpenShot privilégie une API simple, Olive reste à qualifier selon maturité.
- **Blender VSE / Natron** : montage et compositing/effets ; Blender est intégré à la 3D, Natron vise le compositing nodal.
- **HandBrake / MKVToolNix / LosslessCut / Avidemux** : transcodage, multiplexage, découpe sans réencodage et édition simple.
- **OBS Studio / PipeWire / v4l2loopback / mpv / VLC** : capture, routage de périphériques, périphériques vidéo virtuels et lecture.
- **MediaInfo** : inspection des métadonnées et caractéristiques des flux.
- **PyAV / Decord / OpenCV / VapourSynth** : accès programmatique, lecture batch et filtres vidéo.
- **PySceneDetect** : détection de scènes ; **Whisper / faster-whisper / whisper.cpp / WhisperX / stable-ts** : transcription et alignement ; **Aegisub / Subtitle Edit** : édition de sous-titres.
- **RIFE / Real-ESRGAN / BasicVSR++ / Video2X** : interpolation, super-résolution et restauration ; dépendances et poids à vérifier.

## 14. Audio, musique, voix et traitement du signal

- **Audacity / Tenacity** : édition audio multipiste et restauration simple ; Tenacity est un fork, pas un moteur DSP distinct.
- **Ardour / Qtractor / Zrythm / LMMS** : stations audio ; Ardour orienté enregistrement/mixage, Qtractor MIDI/audio, Zrythm composition moderne, LMMS production MIDI/électronique.
- **Rosegarden / MuseScore / Denemo / LilyPond / Frescobaldi / TuxGuitar** : notation et composition ; MuseScore et LilyPond couvrent des workflows distincts (éditeur graphique vs notation textuelle).
- **Hydrogen / Giada / SooperLooper / Mixxx / xwax** : boîtes à rythmes, performance/live, boucles et DJ.
- **SuperCollider / Pure Data / Csound / Faust / Sonic Pi / Bespoke Synth** : synthèse et programmation audio ; Faust décrit des DSP compilables, Pure Data est visuel, SuperCollider/Csound sont des environnements de composition/synthèse.
- **Carla / Surge XT / Yoshimi / Fluidsynth / TiMidity++** : hôtes/plugins et synthétiseurs logiciels.
- **PipeWire / JACK / ALSA / LV2 / LADSPA / PortAudio / RtAudio / libsndfile** : infrastructure audio, pilotes, interfaces plugin et I/O ; ce ne sont pas des DAW.
- **Rubber Band / SoundTouch** : time-stretch et pitch-shift.
- **librosa / Essentia / Sonic Visualiser** : analyse, caractéristiques et inspection de signaux.
- **Piper / Kokoro / Mimic 3 / eSpeak NG / RHVoice / Festival / MaryTTS** : synthèse vocale ; qualité, langues, modèles et licences varient.
- **Whisper / Vosk / Kaldi / sherpa-onnx / NeMo** : reconnaissance vocale ; Whisper robuste multilingue, Kaldi toolkit classique, Vosk/sherpa-onnx déploiement local léger, NeMo stack entraînement.
- **MusicGen-AudioCraft / Riffusion / Magenta / DDSP / ACE-Step** : génération musicale/audio ; vérifier licences et restrictions des poids/données.
- **Demucs / Spleeter** : séparation de sources ; **DeepFilterNet / RNNoise / noisereduce** : réduction de bruit et restauration, méthodes et latence différentes.

## 15. Visualisation, interaction et observabilité

- **VisPy** : visualisation scientifique interactive 2D/3D accélérée GPU ; cible pour vues de populations, nuages, champs et trajectoires, avec agrégats bornés.
- **PyVista / VTK / ParaView / VisIt** : visualisation volumique et post-traitement scientifique ; ParaView/VisIt adaptés aux gros résultats et pipelines.
- **napari** : exploration d'images multidimensionnelles et segmentation.
- **JupyterLab / ipykernel / ipywidgets / Voilà** : exploration et notebooks ; pas le runtime d'ordonnancement.
- **Panel / Dash / Bokeh** : tableaux de bord et interfaces analytiques.
- **Matplotlib / Plotly / Vega-Altair / Datashader / HoloViews** : graphiques statiques, interactifs, déclaratifs ou rendus de grands volumes.
- **Prometheus / Grafana / Apache Superset** : métriques opérationnelles et tableaux de bord ; ne remplacent pas le stockage des résultats scientifiques.

## 16. Reproductibilité et gestion des campagnes

- **MLflow / Aim / Sacred / ClearML** : suivi d'expériences et métriques ; leur rôle est la traçabilité, pas l'autorité d'ordonnancement MissiPy.
- **DVC / lakeFS / Quilt / Pachyderm** : versionnement de données et artefacts ; évaluer le recouvrement avec l'autorité SQL et le stockage d'artefacts existant.
- **Snakemake / Nextflow / CWL / REANA** : description de workflows scientifiques ; à utiliser comme formats/providers ou outils de laboratoire, jamais comme second Scheduler maître.
- **DuckDB / pandas / Polars / xarray / Arrow** : analyse locale, colonnes et tableaux ; DuckDB est moteur analytique, PostgreSQL demeure l'autorité transactionnelle du projet.

## 17. Qualification et sélection

Pour chaque candidat retenu, conserver : thème/capacité, méthode, cas d'usage, licence du code, licences des modèles et données, version, maintenance, API/CLI, exécution locale, parallélisme, déterminisme, graines, checkpoints, reprise, formats, métriques, consommation CPU/RAM/GPU, dépendances natives, compatibilité Gentoo/Python et tests de validation.

Une famille peut avoir plusieurs implémentations concurrentes : les lancer en parallèle est pertinent si le même cas de test, les mêmes données et des critères comparables permettent une mesure scientifique. La sélection ne doit pas être faite uniquement sur une promesse de performance ou une popularité. Le Scheduler applique les budgets et décide des tentatives ; aucun logiciel externe ne devient une autorité de workflow.
