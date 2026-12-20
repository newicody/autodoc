# Règle 0298 — Persistance SQL et autorisation des mémoires spécialisées

1. Un `SpecialistMemorySpace` reste une frontière logique de propriété/portée. Il ne crée ni composant E5, ni runtime OpenVINO, ni collection Qdrant, ni connexion ou magasin PostgreSQL dédié.
2. Persister l'espace et ses `SpecialistE5Profile` via le `PostgreSqlCellClient` existant et les opérations génériques `context.object.put`, `context.revision.put`, `context.revision.get` et `context.revision.bundle.read`.
3. Ne créer aucune table, migration, store, worker SQL, connexion PostgreSQL ou autorité parallèle pour les mémoires spécialisées.
4. Conserver les mappings complets et versionnés de `SpecialistMemorySpace`, `SpecialistE5Profile` et `E5EmbeddingSpace`. La compatibilité E5 ne se réduit jamais à la dimension du vecteur.
5. Les objets de définition et de profil sont immuables. Une référence déjà utilisée avec un autre mapping, un autre digest ou une autre provenance est une collision bloquante ; une nouvelle définition utilise une nouvelle identité d'espace.
6. Écrire les objets avant la révision-manifeste. La révision est le marqueur durable du lot, mais le lot entier n'est pas une transaction atomique : une écriture partielle doit être détectée et un rejeu exact doit être idempotent.
7. Après l'écriture, relire la révision et son bundle depuis SQL. Vérifier les références/memberships exacts, les schémas, les corps JSON canoniques, les tailles, les digests, les profils E5 reconstruits, le statut et les références de provenance. Ne jamais considérer un succès d'écriture seul comme un readback.
8. PostgreSQL reste l'autorité des définitions, contenus, relations, statuts et provenances. Qdrant ne reçoit que les vecteurs et métadonnées de projection et ne retourne que des candidats/références.
9. Le service Qdrant doit recevoir un `SpecialistMemoryScopeAuthorizer` concret. L'absence de vérificateur, d'accès cellulaire, de définition SQL relue ou de source présente dans le `Registry` ferme l'opération.
10. L'autoriseur relit l'espace et ses profils à travers le `PostgreSqlCellClient` et le `ComponentCellAccess` injectés. Il ne lit pas directement PostgreSQL et ne crée pas de connexion.
11. Les métadonnées `CELL_MESSAGE` sont des déclarations à comparer aux objets SQL relus, jamais un jeton ni une preuve d'identité.
12. L'identité de la source est établie par le composant réellement enregistré dans le `Registry` et son `ComponentHierarchy`. L'accès personnel exige que le composant appelant ou un de ses ancêtres porte l'identité `specialist_ref` propriétaire.
13. Ne jamais assimiler `specialist:` et `research-scientist:` par suffixe ou convention de nommage. En l'absence d'un binding explicite et vérifié entre ces identités, refuser une mémoire portant `owner_scientist_ref`.
13. Les composants qui ne sont pas enregistrés, les descendants d'un autre spécialiste, les profils détachés, les portées incohérentes et les opérations inattendues sont refusés avant tout appel à l'exécuteur Qdrant.
14. Pendant la finalisation du service minimum, seul le scope `personal` est autorisé. Les scopes `project` et `shared` sont refusés jusqu'à l'implémentation et la validation de leurs politiques/membres en phase 2.
15. Le composant Qdrant attend les vérificateurs asynchrones avant d'invoquer l'exécuteur. Un refus ou une erreur d'autorisation ne doit produire ni recherche ni projection ; les handles memfd d'entrée sont libérés dans tous les cas.
16. Les commandes et corrélations restent sur EventBus/`CELL_MESSAGE`; les vecteurs et corps volumineux restent sur `DataHandle`/memfd. Aucun appel Python direct entre composants n'est introduit.
17. Les tests de persistance sur double SQL en mémoire, les tests de l'autoriseur avec Registry simulé et les tests Qdrant avec exécuteur simulé ne prouvent pas à eux seuls PostgreSQL, Qdrant ou OpenRC réels.
18. Le test opt-in `AUTODOC_RUN_POSTGRESQL_INTEGRATION=1` doit vérifier le cycle d'écriture/relecture sur le service PostgreSQL installé. Son passage doit être rapporté séparément des tests unitaires.
19. Ne déclarer la mémoire personnelle opérationnelle sur `bareaux` qu'après raccord du binding Qdrant réel, du vérificateur PostgreSQL, de la hiérarchie réelle des enfants spécialistes et des preuves de cycle OpenRC.
20. Préserver l'autorité unique de Scheduler B, le EventBus existant, le même composant PostgreSQL et la même abstraction `PostgreSqlCellClient`. Ne pas ajouter de Scheduler, bus, registry, manager ou transport supplémentaire.
