# Composant E5 cellulaire dédié au SDF

État du code : composant et client cellulaires composés par la Gare ; modèle OpenVINO chargé à la première demande. Sur bareaux, le runtime local multilingual-e5-small a été chargé et les rôles query/passage ont produit des vecteurs float32 de dimension 384, normalisés. Le chargement et l'inférence locale sont donc validés ; le transport cellulaire E5 avec le serveur PostgreSQL et Qdrant réels reste à valider.

## Frontière runtime

Le SDF possède un client SpecialistE5CellClient et appelle son composant pair component:specialist-sdf-e5 par ComponentCellAccess.request_cell. Le transport utilise le CELL_MESSAGE du Scheduler B. Le texte UTF-8 entre et le vecteur float32 little-endian ressortent par DataHandle/memfd ; ni texte ni vecteur ne sont placés dans le payload JSON.

La Gare compose le composant E5 comme pair indépendant du SDF et des deux exécutants Love. Il ne fait pas partie du catalogue des exécutants de laboratoire du SDF : E5 est un service d'embedding query/passage, pas un fournisseur de visite de laboratoire. Son identité reste dédiée au spécialiste SDF ; aucun E5 global n'est mutualisé.

## Pipeline et rôles

Le composant réutilise MultilingualE5SmallPipelineFactory, MultilingualE5SmallLocalConfig, le tokenizer Transformers local et RealOpenVINORuntime. Il n'exécute pas de génération de texte. Il respecte les préfixes query: et passage: et refuse un rôle déclaré qui contredit un préfixe explicite.

Le runtime est chargé de façon paresseuse lors de la première requête E5. Le chargement exige les fichiers locaux openvino_model.xml et .bin, ainsi que les artefacts tokenizer identifiables dans le même répertoire. Le tokenizer est forcé en mode local_files_only ; aucun téléchargement ni fallback cloud n'est prévu. Une erreur de modèle installé ne bloque donc pas le démarrage du cœur Scheduler, mais bloque la requête E5 elle-même.

## Compatibilité du profil SQL

Le profil SQL est l'autorité. Avant inférence, le composant relit la mémoire personnelle acceptée via PostgreSQL cellulaire, vérifie le demandeur avec PostgreSqlSpecialistMemoryScopeAuthorizer, puis compare l'identité complète du profil au runtime chargé :
- identifiant du modèle et SHA-256 combiné XML/poids OpenVINO ;
- identifiant du tokenizer et SHA-256 de ses artefacts locaux ;
- révision de prétraitement, stratégie de pooling, dimension, normalisation ;
- préfixes query/passage, longueur maximale et métrique de distance.

La valeur model_revision = installed de la configuration manuelle ne constitue pas un identifiant immuable et n'est pas utilisée comme empreinte. Les espaces SQL antérieurs qui contiennent des révisions de démonstration ou des empreintes différentes échouent volontairement en mode fermé ; ils doivent être provisionnés avec les empreintes exactes exposées par context() après chargement local.

## Autorisation et mémoire

L'autorisation existante de mémoire personnelle PostgreSQL/Registry accepte maintenant l'opération embed avec data_operation=e5.specialist_memory.embed. Les espaces project/shared restent refusés. Le client SDF charge un profil accepté depuis SQL avant d'envoyer le texte au composant E5. Qdrant reste indépendant et mutualisé ; le composant E5 ne connaît pas Qdrant et ne crée aucun vecteur sparse.

Le chemin embed_specialist_memory_text() est disponible au niveau SDF. Il n'est pas encore invoqué par le traitement d'intake ; l'intake reste bloqué avec sdf_gateway_not_composed tant que le gateway de recherche complet, les reçus durables et les connexions mémoire nécessaires ne sont pas finalisés.



## Bootstrap idempotent de la mémoire personnelle SDF

À la réception d'un intake validé par Git Exchange, le SDF demande l'identité runtime au composant E5 pair par CELL_MESSAGE. Cette opération est réservée au composant dont l'identité enregistrée dans la hiérarchie du Scheduler correspond à specialist:sdf ; elle charge paresseusement le même runtime local et ne révèle que son identité de compatibilité.

Le SDF calcule une version à partir de l'identité complète, puis construit un espace personal dédié et ses six profils sémantiques (concepts, methods, evidence, experiences, problems, evaluation). Chaque profil garde sa propre référence et son instance logique, tout en partageant la même identité d'espace vectoriel, puisque les artefacts et le prétraitement sont identiques.

La persistance est effectuée exclusivement par PostgreSqlCellClient.put_specialist_memory_space() depuis l'identité cellulaire du SDF. Le composant relit ensuite l'espace accepté ; un rejeu identique est idempotent. Une incompatibilité ou une erreur de provisionnement maintient l'intake bloqué avec sdf_memory_provisioning_failed. Aucun espace d'un autre spécialiste n'est réaffecté.

L'autorité PostgreSQL répète le contrôle à sa propre frontière CELL_MESSAGE : les objets de définition specialist_memory_space et specialist_e5_profile sont validés et leur propriétaire est comparé à l'identité réelle de event.source et à son ascendance Registry/ComponentHierarchy. La révision-manifeste est ensuite vérifiée contre les objets SQL déjà écrits : espace exact, profils complets, owner, digest, provenance et statut accepted. Le contrôle dans PostgreSqlCellClient reste une défense en profondeur ; les opérations génériques context.object.put et context.revision.put ne contournent plus l'autorisation serveur.

Le premier chargement OpenVINO étant paresseux, le handshake d'identité E5 dispose d'un timeout borné de 180 secondes. L'invocation Git Exchange vers SDF dispose de 300 secondes au total pour couvrir ce chargement puis les opérations PostgreSQL et les découvertes de contexte. Les timeouts par défaut des autres appels cellulaires ne sont pas globalement modifiés.

Ce bootstrap n'autorise toujours pas l'analyse ni l'admission Scheduler : le gateway reste explicitement non composé.


## Vérification

Le test cellulaire compose deux ComponentProxy réels sous Scheduler B, échange le texte puis le vecteur par EventBus/memfd et vérifie la restitution et la libération des handles. Le pipeline du test est un faux pipeline déterministe : ce test valide le contrat cellulaire, pas l'installation OpenVINO réelle ni le serveur Qdrant local.

Aucune modification de doc/history/code-rules/code_rule.md n'est requise : la règle existante prescrit déjà un composant E5 indépendant dédié par spécialiste, et un Qdrant partagé.
