# Première interprétation LLM du SDF — état 0307

> **Portée supersédée pour le déclenchement.** Ce document décrit l'étape LLM antérieure. La règle 0300, section 18, et le plan `SDF_FIRST_JET_FINALIZATION_PLAN_0307.md` prévalent : un snapshot `proposed` ne crée aucune invocation SDF. L'analyse décrite ici ne peut être déclenchée qu'après une approbation humaine explicite, authentifiée et liée à la révision exacte. Tant que ce raccord n'est pas implémenté, le chemin reste fermé.

## Raccordement

Le chemin Poubelle → SDF peut amorcer une première interprétation scientifique pré-admission à partir de la demande humaine vérifiée et de l'orientation Copilot consultative.

Le SDF utilise le client CELL_MESSAGE déjà construit pour chaque composant LLM. Le modèle est choisi explicitement dans `config/components.ini`, section `[specialists][sdf][initial_analysis]`. Le modèle actuellement configuré est expérimental ; la configuration l'autorise explicitement et fixe un timeout de 180 secondes, une limite de prompt provenant de `language_models.ini` et une seule tentative par invocation.

Le prompt borné rassemble la source humaine, l'orientation Copilot (simple indice), la tâche issue de l'intake, les catalogues de laboratoires et d'exécutants, les blueprints pré-admission et les souvenirs E5 disponibles. Lorsque Qdrant est composé et que le profil personnel `problems` est disponible, le SDF rappelle au plus quatre candidats, puis réhydrate leur contenu depuis PostgreSQL ; Qdrant ne fournit jamais le contenu faisant autorité. Le passage de l'invocation courante est exclu. Les extraits sont plafonnés à 3 000 caractères chacun et retirés du prompt si nécessaire pour respecter la taille maximale. Les références réellement retenues sont liées à l'intention durable.

Relay, Metro Opera et Kiosk sont explicitement marqués comme facultatifs et non observés dans ce runtime. Aucun composant, identifiant ou service n'est inventé. Leur absence, une panne E5/Qdrant, un rappel mémoire vide/indisponible ou un catalogue partiel ne doit pas empêcher la proposition structurée. Relay reste une source potentielle d'informations sur les équipements et l'environnement de développement/apprentissage du premier laboratoire Gare, uniquement lorsque son interface runtime sera réellement disponible.

## Contrat de sortie

La réponse JSON suit `missipy.research.sdf_initial_analysis.v1`. Elle décrit la compréhension de la demande, l'évaluation de l'orientation Copilot, un à six axes de recherche, les hypothèses, inconnues, questions, prochaines étapes et besoins en ressources.

Le parseur refuse les champs inconnus ou manquants, les types incorrects, les listes hors limites et les réponses entourées de Markdown. Le besoin en ressource ne prouve pas sa disponibilité. Un résultat correctement structuré reste une proposition, pas une preuve de justesse scientifique.

## Intention, résultat et reprise

Avant l'inférence, le SDF persiste par le composant PostgreSQL une intention append-only contenant l'identité de l'invocation, du modèle et du composant LLM, la qualification, le digest du prompt, le timeout, la limite d'un appel, l'horodatage et la provenance du rappel mémoire (statut et références effectivement injectées). La génération n'est lancée qu'après readback confirmé.

Le résultat brut et son digest, la proposition analysée ou l'erreur de contrat, le backend, la révision du modèle et la qualification sont ensuite persistés sous une nouvelle révision et relus. Le statut `started` n'est écrit qu'après le readback vérifié d'une proposition structurée valide.

Une interruption après l'écriture de l'intention mais avant le résultat est traitée comme une issue ambiguë : pas de deuxième appel automatique. Une sortie invalide, une erreur LLM ou une provenance de réponse incomplète est enregistrée comme issue non valide/indéterminée et ne devient pas un succès.

## Limites explicites

Cette validation est structurelle (JSON, schéma, identité et provenance du modèle). Elle ne vérifie pas encore la justesse scientifique de l'analyse par rapport à l'intelligence propre du SDF. Une étape ultérieure confrontera explicitement la proposition à ses connaissances et mémoires, aux preuves et aux capacités réellement observées avant la formulation d'une proposition scientifique consolidée.

La proposition est persistée dans PostgreSQL et présente dans le résultat cellulaire du SDF ainsi que dans son contexte runtime. Poubelle reçoit un accusé corrélé de statut et d'avancement ; il ne reçoit pas le corps de la proposition dans cet ACK. Cette tranche ne publie pas encore un nouvel artefact/proposal dans Git et ne compose pas le gateway scientifique complet.

Scheduler B conserve intégralement l'admission et l'exécution. Aucun `scheduler_admission_granted` n'est produit par cette étape.
