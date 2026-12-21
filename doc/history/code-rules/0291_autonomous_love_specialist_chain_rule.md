# Règle 0291 — Composition Gare des spécialistes et exécutants Love du SDF

1. **Gare est le point de composition générique des spécialistes.** Elle construit
   un groupe par spécialiste : son composant racine, porteur de son
   `PortableSpecialistDescriptor`, puis ses composants exécutants existants.
   Elle n'est ni un composant runtime, ni un proxy, ni un registre, ni un
   routeur. Le catalogue contient un descripteur par spécialiste effectivement
   implémenté ; aujourd'hui, le seul spécialiste racine présent dans cette
   composition est `specialist:sdf`.

2. La fabrique canonique est
   `build_specialist_gare_components()`. Elle retourne les composants dans
   l'ordre de composition du spécialiste puis de ses exécutants. Le Scheduler B
   enregistre chacun derrière le `ComponentProxy` existant. Ajouter un autre
   spécialiste consiste à ajouter son descripteur et son groupe de composants à
   cette composition, pas à ajouter une Gare runtime, un proxy, un Registry,
   un bus ou un Scheduler.

3. Le groupe SDF est composé de
   `component:sdf-research-specialist`,
   `component:specialist-love-concept-affect` et
   `component:specialist-love-relational-dynamics`. Le descripteur SDF porte
   quatre instances `SpecialistCapabilityContract` : deux capacités d'intake
   et deux contrats de délégation, un par composant Love. Les deux contrats
   de délégation regroupent les capacités déjà exposées par chaque
   composant via les métadonnées `executor_capabilities`. Ils ne créent ni
   huit sous-spécialistes ni huit entrées de capacité autonomes. Chaque contrat
   de délégation porte explicitement `capability_owner_ref=specialist:sdf`,
   `executor_component_ref`, `dispatch_boundary=scheduler.cell_message`,
   ses contrats I/O et, lorsque nécessaire,
   `executor_laboratory_ref`.

4. Les deux intakes successifs sont des étapes du parcours fonctionnel SDF.
   Ils ne sont pas affectés chacun à un composant Love et ne constituent pas
   des règles d'activation des exécutants. Le SDF décide, selon le contexte et
   les résultats du premier traitement, quand mobiliser l'un ou l'autre des
   deux composants existants. Un intake, un avis ou une proposition ne confère
   jamais à lui seul une admission ; l'autorité humaine et les contrôles
   durables existants restent applicables, et Scheduler B demeure seul
   propriétaire de l'admission et du lancement.

5. Un composant exécutant Love ne reçoit aucun
   `PortableSpecialistDescriptor` et n'expose aucun `specialist_ref`
   autonome dans son contexte. Il expose
   `capability_owner_ref=specialist:sdf`, les capacités réellement exécutées
   et, si nécessaire, `execution_laboratory_ref`. Les références de
   spécialiste encore présentes dans les anciens contrats métier sont des
   identifiants historiques du moteur Love ; elles ne créent pas d'identité
   spécialiste supplémentaire dans la Gare ou le Registry.

6. Scheduler B résout une capacité depuis le descripteur du spécialiste
   propriétaire. Pour une capacité regroupée, il retrouve son contrat de
   délégation à partir de `executor_capabilities`, vérifie les contrats I/O,
   lit le `executor_component_ref`, exige que le proxy exécutant soit
   `RUNNING`, puis vérifie son contexte cellulaire, son propriétaire, toutes
   les capacités annoncées et son laboratoire éventuel. Une cible déclarée
   mais arrêtée, un contrat différent, un propriétaire divergent ou un
   laboratoire incompatible échoue fermé. Cette résolution n'accorde aucune
   admission et ne déclenche pas seule l'exécution.

7. Toute invocation d'un composant exécutant passe par Scheduler B,
   `ComponentProxy`, `CELL_MESSAGE`, EventBus et DataHandle/memfd existants.
   Les exécutants Love ne possèdent ni Scheduler, ni Dispatcher, ni EventBus,
   ni Registry, ni accès SQL/Qdrant directs. Ils ne déterminent pas le plan
   global, ne choisissent pas les autres composants et ne s'envoient pas de
   résultats directement.

8. Le SDF reste responsable du raisonnement, de l'ordre des capacités, de la
   lecture des preuves et de l'interprétation de leurs résultats. Les résultats
   qui doivent survivre sont archivés et relus par le runner/Scheduler B via
   `PostgreSqlCellClient` et le composant PostgreSQL existants ; les
   références sont rattachées aux preuves du résultat Scheduler. Un relais en
   mémoire entre les deux anciens composants Love n'est pas le modèle de
   continuation SDF et ne peut pas servir de preuve durable.

9. Le pipeline groupé historique et le resolver collaboratif natif Love ne
   constituent pas le runtime d'orchestration du SDF. Ne pas les réactiver
   comme chaîne autonome « premier spécialiste Love → deuxième spécialiste
   Love ». Les fonctions et contrats historiques ne peuvent être réutilisés
   que comme implémentation bornée d'un composant exécutant, après validation
   de leurs contrats d'entrée/sortie, de leur admission et de leur readback
   durable.

10. Aucune nouvelle table, queue, worker, store, connexion SQL, registry,
    proxy, EventBus, DataBus ou Scheduler n'est créé pour cette relation.
    Scheduler B conserve le cycle de vie, l'admission, l'idempotence, la
    corrélation, l'annulation, la persistance opérationnelle et la reprise.
    Les profils E5/OpenVINO et les backends génératifs restent non configurés
    tant qu'une implémentation réelle n'est pas composée et vérifiée.
