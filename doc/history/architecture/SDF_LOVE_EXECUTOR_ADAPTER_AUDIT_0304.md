# Audit 0304 — contrats cellulaires réels des exécutants Love pour l'adaptateur SDF

Date de l'audit : 1er janvier 2027. Référence du code : commit
`00f13dd4f8cd5f562f334d55c5149e71cb4b4f72`.

## Conclusion

Les deux composants Love sont de vrais composants indépendants de la Gare et
peuvent recevoir des visites adressées par Scheduler B. Ils ne constituent
cependant pas des handlers du catalogue Scheduler et leur protocole ne se
réduit pas à transmettre un `SpecialistTaskRequest`.

Leur contexte live expose actuellement les capacités, l'identité, le
laboratoire, le backend et l'autorité d'admission. Il n'expose pas un binding
I/O complet par capability. Le descripteur racine Gare regroupe des contrats
de capacités, mais ce contrat groupé n'est pas à lui seul la description du
payload cellulaire, du bloc memfd ni du résultat retourné par chaque composant.

## 1. Composant concept / affect

Source : `src/context/love_concept_affect_specialist_component_0289.py`.

- Destinataire : `component:specialist-love-concept-affect`.
- Commande : `kind=specialist.visit.execute` et
  `LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA`.
- La source doit être `scheduler:main`.
- Les métadonnées doivent contenir `scheduler_admission_status=admitted`,
  une référence `scheduler-reservation:` et une référence
  `scheduler-task:`, ainsi que les références de tâche spécialiste enfant
  et de visite.
- La commande transporte les mappings `visit`, `study` et `task`.
  Le texte sujet est séparé : exactement un DataHandle dont le
  `content_schema` vaut `LOVE_STUDY_TEXT_SCHEMA`. Le composant vérifie
  taille, digest et décodage UTF-8 strict.
- Le composant retourne un DataHandle de résultat dont le
  `content_schema` vaut `LOVE_CONCEPT_AFFECT_RESULT_SCHEMA`. Les octets
  contiennent une enveloppe JSON dont le champ `schema` vaut
  `LOVE_SPECIALIST_RESULT_SCHEMA` et dont le champ `result` porte le
  résultat de visite sérialisé.
- Le code marque explicitement `durable_write_performed=false`,
  `admission_granted=false` et `openvino_used=false`. Le backend déclaré
  est `stdlib_lexical_v1`.

Il faut donc un adaptateur qui construit la visite enfant et ses mappings,
place le texte dans le DataHandle attendu, puis décode l'enveloppe retournée
et établit la correspondance avec le contrat de sortie de la tâche SDF. Le
nom du schéma de DataHandle ne dispense pas de valider le schéma JSON interne.

## 2. Composant dynamique relationnel

Source : `src/context/love_relational_dynamics_specialist_component_0290.py`.

- Destinataire : `component:specialist-love-relational-dynamics`.
- Commande : `kind=specialist.visit.execute` et
  `LOVE_RELATIONAL_DYNAMICS_COMMAND_SCHEMA`.
- La source doit être `scheduler:main`, avec les mêmes garanties
  d'admission/réservation et de références Scheduler.
- La commande transporte les mappings `study`, `visit` et `task`.
  Exactement un DataHandle porte `LOVE_RELATIONAL_DYNAMICS_INPUT_DATA_SCHEMA`.
  Après vérification du digest et de la taille, le JSON décodé doit avoir
  `LOVE_RELATIONAL_DYNAMICS_INPUT_SCHEMA` et exactement trois clés :
  `schema`, `subject_text`, `first_visit_result`.
- Le résultat est retourné dans un DataHandle de schéma
  `LOVE_RELATIONAL_DYNAMICS_RESULT_DATA_SCHEMA`, contenant une enveloppe
  JSON de schéma `LOVE_RELATIONAL_DYNAMICS_OUTPUT_SCHEMA`.
- Le composant construit son analyse depuis le résultat de visite concept /
  affect précédent. Il marque `durable_write_performed=false`,
  `admission_granted=false`, `global_synthesis_created=false` et
  `openvino_used=false`. Le backend est `stdlib_lexical_v1`.

Le contrat de tâche doit donc exprimer une dépendance et une conversion
d'entrée qui réunissent le texte sujet et le résultat précédent, tout en
préservant la provenance du premier visit et les références du second. Le
champ unique `SpecialistTaskRequest.input_contract_ref` ne représente pas
directement cette entrée composite. Un wrapper versionné est requis ; il ne
faut pas cacher cette conversion dans une convention implicite.

## 3. Écart avec la tâche Scheduler

`SpecialistTaskRequest` porte un `input_contract_ref` et un
`expected_output_contract_ref`. Il ne porte pas la classe de commande
Scheduler ni la version de contrat Handler. Les tâches d'un plan SDF
conservent `specialist:sdf`, alors que chaque visite enfant doit porter
l'identité du spécialiste exécutant attendu par le provider. La conversion
doit donc produire une identité enfant déterministe et garder le lien durable
vers la tâche SDF source.

Les deux composants exigent une admission et une réservation déjà accordées
par Scheduler B. Le SDF ne peut ni les appeler directement ni déclencher une
visite au stade blueprint. La réponse cellulaire ne persiste pas elle-même le
résultat durable ; la réconciliation et l'écriture doivent passer par les
composants cellulaires existants sous l'autorité du Scheduler.

## 4. Séquence de réalisation obligatoire

1. Définir un contrat versionné d'adaptateur qui distingue la commande, le
   mapping de visite, la tâche enfant, les DataHandles d'entrée et de sortie,
   les schémas JSON internes et le résultat métier normalisé.
2. Définir les règles de traduction des tâches SDF vers les capacités Love
   réellement implémentées. Refuser toute capability sans contrat I/O exact.
3. Définir la dépendance de la tâche relationnelle au résultat concept /
   affect, son paquet d'entrée composite et la validation de la provenance.
4. Définir l'idempotence, les références de tentative/visite, les digests, les
   limites de taille, la libération des DataHandles et la réconciliation d'une
   réponse perdue.
5. Persister le résultat et son reçu via PostgreSQL cellulaire ; ne pas
   introduire de store ou de connexion SQL dans les spécialistes.
6. Seulement après cela, composer le Handler, sa fabrique, les politiques
   timeout/retry et le profil de ressources dans Scheduler B, puis valider le
   parcours réel.

Les dix handlers historiques de `HANDLER_TYPES` restent inchangés.
`handler_admission.enabled=false` reste obligatoire. La présence d'un proxy
RUNNING, d'une capability déclarée ou d'un backend lexical ne prouve ni
provider scientifique prêt, ni admission, ni résultat durable. Aucun nouveau
Scheduler, EventBus, dispatcher, registry, queue, manager, runtime ou boucle
n'est introduit par cet adaptateur.
