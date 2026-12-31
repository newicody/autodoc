# Règle 0307 — première interprétation scientifique SDF par LLM cellulaire

## Portée

Cette règle raccorde la première interprétation d'une demande de recherche par le SDF. Après validation de la filiation, de l'Issue humaine, de l'intake et de leurs readbacks, l'orientation Copilot v2 déclenche automatiquement une invocation SDF pré-admission. Aucun accord humain explicite supplémentaire n'est requis. La valeur de suivi approval_state=proposed ne constitue pas une barrière d'entrée. Cette règle ne prétend pas raccorder le gateway scientifique complet, les consultations de laboratoire avec exécution réelle, la validation scientifique complète, l'admission Scheduler ou la publication finale dans Git.

## Autorité des entrées

- La demande humaine vérifiée et son digest restent l'autorité de l'analyse.
- L'orientation Copilot est une indication consultative distincte. Le SDF peut la suivre, la compléter ou la contredire ; elle ne devient ni autorité ni validation humaine.
- Le contexte inclut les tâches et capacités réellement déclarées, les catalogues cellulaires des laboratoires/exécutants et les blueprints pré-admission. Les inventaires partiels, sondes logicielles, capacités déclarées et composants absents ne prouvent jamais une disponibilité exécutable.
- E5/mémoire, Qdrant et les catalogues sont des enrichissements. Leur absence ou échec est tracé et ne bloque pas la génération initiale.
- Lorsque l'espace personnel SDF, le profil E5 `problems` et le client Qdrant existent, le SDF peut rappeler au plus quatre expériences antérieures. E5 produit la requête ; Qdrant fournit seulement les candidats ; PostgreSQL réhydrate les contenus faisant autorité. Le passage de l'invocation courante est exclu du rappel. Les passages et textes transmis au prompt sont bornés.
- Un rappel absent, vide, en erreur ou omis parce que le prompt atteindrait sa limite reste un état distinct. Les références réellement injectées sont inscrites dans l'intention durable et les preuves de sa révision. L'échec de ce rappel ne bloque jamais l'analyse.

## Ressources facultatives

- Relay peut être sollicité lorsqu'il est effectivement composé et qu'un contrat cellulaire valide permet de découvrir les possibilités d'équipement et d'environnement d'apprentissage, notamment pour le premier laboratoire Gare.
- Metro Opera peut être sollicité pour ses services lorsqu'il est effectivement composé et accessible.
- Kiosk peut être consulté pour son catalogue immuable/versionné lorsqu'il est effectivement composé et accessible.
- Ces trois composants restent indépendants. Le SDF ne les instancie ni ne les possède ; Gare ne les compose pas et n'en possède pas les proxies.
- Aucun identifiant, endpoint, capacité ou résultat n'est inventé en l'absence de composant/contrat configuré. Une absence, indisponibilité, erreur ou réponse partielle réduit l'information disponible mais ne bloque jamais une proposition SDF.

## Activation LLM

- L'activation est explicitement configurée sous `[specialists][sdf][initial_analysis]` dans `config/components.ini`.
- Quand il est composé, le `model_ref` doit correspondre à un `LLMAccessComponent` activé et autorisé pour le SDF. Si la liaison est absente, le Scheduler et le SDF restent démarrables ; l'analyse expose `waiting_model_binding` et ne prétend pas avoir généré de proposition. Aucun accès direct au runtime LLM n'est permis.
- La qualification expérimentale doit recevoir un opt-in explicite `allow_experimental = true`. La qualification ne se déduit jamais du chargement ou du succès d'un appel.
- Le timeout et la limite de prompt viennent de la configuration ; le nombre d'appels par invocation est strictement un. Cette première tranche n'ajoute ni retry automatique, ni budget implicite.
- L'appel utilise le client cellulaire déjà lié au proxy SDF, via Scheduler B, CELL_MESSAGE et DataHandle/memfd.

## Contrat de sortie

Le LLM doit produire exclusivement un objet JSON conforme à `missipy.research.sdf_initial_analysis.v1` :
- compréhension de la demande humaine ;
- évaluation consultative de l'orientation Copilot ;
- un à six axes de recherche (titre, objectif, justification) ;
- hypothèses, inconnues, questions, prochaines étapes et besoins en ressources.

Le parseur refuse les champs inconnus, les champs manquants, les types incorrects, les listes hors limites et les réponses entourées de Markdown. Le besoin en ressource ne prouve pas sa disponibilité. Un résultat correctement structuré reste une proposition, pas une preuve de justesse scientifique.

## Intention, résultat et reprise

- Avant tout appel, le SDF persiste par le composant PostgreSQL un objet d'intention immuable lié à l'invocation, au modèle, au composant LLM, à la qualification, au digest du prompt, au timeout, à l'horodatage et à l'état/références du rappel mémoire réellement utilisé.
- Le SDF vérifie le readback de cette intention avant la génération.
- Après la réponse, il persiste le texte brut, son digest, l'analyse structurée (ou l'erreur de validation / l'issue indéterminée), le backend, la révision du modèle et la qualification. Il vérifie ensuite le readback.
- Une intention durable sans résultat durable signifie que l'appel peut avoir eu lieu. Le SDF n'effectue donc jamais un nouvel appel silencieux pour la même invocation ; il expose un état ambigu à réconcilier.
- Les objets/révisions sont append-only et idempotents. Une collision immuable est une erreur, jamais un écrasement.

## Autorités conservées

- La proposition est persistée dans PostgreSQL sous une révision pré-admission liée à l'intention. Cette tranche ne publie pas encore le résultat final dans Git.
- Le statut `started` signifie que l'interprétation structurée est disponible ; il ne signifie ni validation scientifique achevée, ni admission Scheduler, ni exécution.
- Une sortie invalide, une erreur LLM ou une reprise ambiguë est persistée et signalée, sans être transformée en succès.
- Scheduler B reste seul autorité de création du graphe exécutable, de l'admission, des réservations, du lancement, de l'exécution, de la reprise et de l'annulation.
- Une étape ultérieure confronte explicitement l'analyse à l'intelligence propre du SDF, à ses connaissances/mémoires récupérées et aux preuves/capacités observées avant toute proposition scientifique consolidée.

## Preuves attendues

- tests du parseur JSON strict et des limites du contrat ;
- tests PostgreSQL cellulaires d'intention/résultat, readback, replay et collision ;
- tests de configuration : opt-in expérimental, timeout explicite, un seul appel, modèle lié ou liaison absente sans échec de démarrage ;
- tests du rappel mémoire facultatif, de la réhydratation SQL et de la provenance des passages ;
- tests du chemin d'intake confirmant que l'orientation Copilot vérifiée déclenche une invocation après readback, que l'analyse reste pré-admission et que Scheduler n'accorde aucune admission.
