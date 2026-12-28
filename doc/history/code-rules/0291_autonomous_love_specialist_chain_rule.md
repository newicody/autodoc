# Règle 0291 — Gare et composition des composants standards (corrigée)

**Statut :** cette version remplace les anciennes prescriptions de ce fichier
qui plaçaient les exécutants Love sous la propriété du SDF. Ces prescriptions
étaient incompatibles avec le modèle commun des composants et avec la
composition canonique de Scheduler B.

1. **La Gare est le point de composition générique des spécialistes racines et
   des composants standards.** Elle conserve les instances effectivement
   composées et les descripteurs des spécialistes racines. Elle n'est ni un
   composant runtime, ni un ComponentProxy, ni un Registry, ni un routeur ou
   un ordonnanceur.

2. Chaque spécialiste et chaque composant standard possède sa propre identité,
   sa propre instance Component, son propre contexte, sa propre inbox et son
   propre ComponentProxy. Un composant standard n'est pas transformé en
   sous-spécialiste parce qu'un spécialiste le consomme.

3. Un spécialiste peut composer ou instancier des objets Component standards
   pour les besoins de ses laboratoires lorsque les contrats existants le
   permettent. Cela ne lui donne jamais la propriété du cycle de vie, du proxy,
   du Registry, de l'EventBus, de l'admission ou des ressources OS. Les
   instances destinées au runtime sont intégrées à la composition canonique
   par la Gare et enregistrées par Scheduler B. Le spécialiste ne crée pas de
   proxy, de Registry ou de runtime parallèle.

4. Les deux composants Love existants,
   component:specialist-love-concept-affect et
   component:specialist-love-relational-dynamics, sont des composants
   standards indépendants. Ils ne sont ni des composants enfants possédés par
   le SDF, ni des instances conservées dans SDFResearchSpecialistComponent.
   Ils sont composés comme des composants standards indépendants dans la Gare
   et enregistrés chacun derrière leur propre ComponentProxy.

5. Le descripteur d'un spécialiste peut déclarer une capacité nécessaire à sa
   mission et indiquer son exécutant standard via executor_component_ref.
   declaring_specialist_ref indique quel descripteur déclare cette capacité ;
   il ne signifie pas que le spécialiste possède le composant exécutant. Le
   composant exécutant publie uniquement son identité component_ref, ses
   capacités propres et, si nécessaire, son execution_laboratory_ref.

6. Un composant exécutant n'expose pas dans son contexte un
   capability_owner_ref pointant vers le spécialiste demandeur. Il n'a pas
   à déclarer le specialist_ref de son consommateur. Les identifiants
   spécialistes présents dans d'anciens contrats métier restent des données
   métier historiques ; ils ne changent pas la propriété runtime.

7. Scheduler B résout une capacité depuis le descripteur du spécialiste
   demandeur. Il vérifie les contrats I/O, le executor_component_ref, l'état
   ComponentProxy.RUNNING, l'identité propre du composant cible, ses
   capacités réellement annoncées et son laboratoire éventuel. Il ne demande
   pas au composant exécutant de prétendre être possédé par le spécialiste.

8. La résolution d'une capacité n'accorde aucune admission. Toute exécution
   exige une tâche, une réservation et une admission explicites de Scheduler B.
   Un laboratoire ou un composant descriptif ne prouve pas qu'un provider est
   prêt.

9. Toute communication intercomposants utilise les interfaces cellulaires
   communes : ComponentCellAccess.request_cell(), CELL_MESSAGE, EventBus,
   corrélation et DataHandle/memfd pour les données. Aucun appel direct à la
   méthode Python d'un autre composant n'est permis.

10. L'EventBus reste le transport cellulaire canonique et la surface
    d'observation. Il ne remplace ni Scheduler B, ni son PolicyEngine, ni sa
    PriorityQueue, ni son Dispatcher. Les requêtes de service cellulaires
    gardent leur chemin de politique et de réponse corrélée ; les événements
    nécessitant dispatch passent par Scheduler.

11. Les budgets de ressources sont attachés aux composants et calculés par
    Scheduler B depuis le Registry canonique. Les cgroups v2 ne sont créés que
    pour de véritables frontières de processus. Deux objets Python co-localisés
    dans le processus Scheduler ne bénéficient pas de quotas cgroup indépendants.

12. Aucun composant, spécialiste ou laboratoire ne crée son propre Scheduler,
    EventBus, Registry, ComponentProxy, queue, Dispatcher, gestionnaire de
    cycle de vie ou transport parallèle.

13. Cette règle interdit également un port ou protocole Gateway particulier
    au SDF. Le SDF doit consommer les composants standards par les mêmes
    interfaces cellulaires que tous les autres spécialistes.
