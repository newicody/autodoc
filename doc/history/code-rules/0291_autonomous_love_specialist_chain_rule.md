# Règle 0291 — Capacités Love du spécialiste unique SDF

1. Le seul spécialiste de cette architecture est `specialist:sdf`, porté par
   `component:sdf-research-specialist`. Les composants Love ne sont pas des
   spécialistes autonomes : ils sont des exécutants cellulaires de capacités
   appartenant au SDF.

2. La Gare reste le point de composition `build_specialist_station_components()`.
   Elle instancie les exécutants Love, mais ne crée ni composant runtime Gare,
   ni proxy distinct, ni registre, ni bus. Le catalogue
   `build_specialist_station_descriptors()` ne contient qu'un seul
   `PortableSpecialistDescriptor`, celui du SDF.

3. Les `SpecialistCapabilityContract` du descripteur SDF portent les capacités
   SDF et Love. Chaque capacité déclare dans ses métadonnées :
   - `capability_owner_ref=specialist:sdf` ;
   - `executor_component_ref`, référence explicite du composant exécutant ;
   - `dispatch_boundary=scheduler.cell_message` ;
   - `activation_intake=first` pour les capacités d'accueil SDF ou
     `activation_intake=second` pour les capacités Love ;
   - `executor_laboratory_ref` lorsque l'exécution dépend du laboratoire Love.
   Les contrats I/O sont déclarés exactement dans le contrat de capacité et
   agrégés dans le descripteur SDF. Aucun executor n'est choisi par suffixe,
   nom supposé ou ordre d'enregistrement.

4. Le premier intake métier de cette séquence est issu du premier avis SDF.
   Le deuxième intake est le déclencheur métier à partir duquel le SDF peut
   mobiliser ses capacités Love. Un intake, un avis ou une proposition ne
   confère jamais à lui seul une admission : l'autorité humaine et les contrôles
   durables existants restent applicables, et Scheduler B demeure seul
   propriétaire de l'admission et du lancement.

5. Un composant Love ne reçoit aucun `PortableSpecialistDescriptor` et
   n'expose aucun `specialist_ref` autonome dans son contexte. Il expose
   `capability_owner_ref=specialist:sdf`, ses capacités exécutées et, si
   nécessaire, `execution_laboratory_ref`. Les références de spécialiste
   encore présentes dans les anciens contrats métier sont des identifiants
   historiques du moteur Love ; elles ne créent pas d'identité spécialiste
   supplémentaire dans la Gare ou le Registry.

6. Scheduler B résout une capacité depuis le descripteur du SDF, vérifie
   l'unicité de la capacité et ses contrats I/O exacts, lit son
   `executor_component_ref`, exige que le proxy exécutant soit RUNNING, puis
   vérifie son contexte cellulaire et son `capability_owner_ref`. Une cible
   déclarée mais arrêtée, un contrat différent, un propriétaire divergent ou
   un laboratoire incompatible échoue fermé. Cette résolution n'accorde
   aucune admission et ne déclenche pas seule l'exécution.

7. Toute invocation d'une capacité Love passe par Scheduler B,
   `ComponentProxy`, `CELL_MESSAGE`, EventBus et DataHandle/memfd existants.
   Les exécutants Love ne possèdent ni Scheduler, ni Dispatcher, ni EventBus,
   ni Registry, ni accès SQL/Qdrant directs. Ils ne déterminent pas le plan
   global, ne choisissent pas les autres capacités et ne s'envoient pas de
   résultats directement.

8. Le SDF reste responsable du raisonnement, de l'ordre des capacités, de la
   lecture des preuves et de l'interprétation de leurs résultats. Les résultats
   qui doivent survivre sont archivés et relus par le runner/Scheduler B via
   `PostgreSqlCellClient` et le composant PostgreSQL existants ; les références
   sont rattachées aux preuves du résultat Scheduler. Un relais en mémoire
   entre deux anciens spécialistes Love n'est pas le modèle de continuation
   SDF et ne peut pas servir de preuve durable.

9. Le pipeline groupé historique et le resolver collaboratif natif Love ne
   constituent pas le runtime d'orchestration du SDF. Ne pas les réactiver
   comme chaîne autonome « premier spécialiste Love → deuxième spécialiste
   Love ». Les fonctions et contrats historiques ne peuvent être réutilisés
   que comme implémentation bornée d'une capacité, après validation de leurs
   contrats d'entrée/sortie, de leur admission et de leur readback durable.

10. Aucune nouvelle table, queue, worker, store, connexion SQL, registry,
    proxy, EventBus, DataBus ou Scheduler n'est créé pour cette relation.
    Scheduler B conserve le cycle de vie, l'admission, l'idempotence, la
    corrélation, l'annulation, la persistance opérationnelle et la reprise.
    Les profils E5/OpenVINO et les backends génératifs restent non configurés
    tant qu'une implémentation réelle n'est pas composée et vérifiée.
