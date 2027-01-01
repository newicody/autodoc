# Compilation des définitions déclaratives des composants

## Objet

`config/components.ini` reste le fichier de référence des composants. Il porte
les déclarations de types et de modèles, tandis que le code Python conserve
les mécanismes génériques de validation et d'exécution.

Le compilateur `context.component_definition_compiler` transforme les sections
déclaratives en contrats immuables déjà présents dans le projet :

- `ComponentTypeSpec` et `ComponentTypeGraphSpec` ;
- `ComponentPropertySpec`, `ComponentIOContractSpec` et
  `ComponentModelSpec`.

Il ne crée ni classe Python, ni instance, ni proxy, ni placement runtime. Il
n'attribue aucune permission et ne prend aucune décision d'admission.

## Sections prises en charge

### Graphes de types

Chaque entrée de `[component_type_graphs]` est un graphe versionné. Ses nœuds
sont décrits dans la sous-section `types` :

```ini
[component_type_graphs]
    [[laboratory]]
        graph_ref = type-graph:missipy.laboratory.v1
        [[[types]]]
            [[[[identifier]]]]
                type_ref = type:missipy.laboratory.identifier.v1
                kind = scalar
                scalar_type = string
                description = Normalized laboratory identifier.
                min_length = 1
                max_length = 128
```

Le compilateur prend en charge les formes définies par
`ComponentTypeKind` : scalar, enum, array, tuple, map, struct et union.
Les références de chaque nœud sont résolues dans le graphe ; une référence
inconnue, une forme incohérente ou une limite invalide fait échouer le
chargement.

Pour une énumération, `enum_values` déclare une liste de valeurs textuelles.
`enum_values_json` permet de déclarer des scalaires JSON typés, un élément par
valeur ConfigObj (par exemple `enum_values_json = 1, 2, true`). Pour préserver
les guillemets d'une chaîne JSON, la valeur JSON est entourée de guillemets
simples INI, par exemple `enum_values_json = '"active"', '"ready"'`.

Les champs `default_json` et `inheritance_constraint_json` attendent du JSON
canonique. Pour éviter que les virgules internes soient interprétées comme une
liste ConfigObj, le texte JSON complet doit être entouré de guillemets simples
INI, par exemple `default_json = '{"labels":["a","b"]}'`.

### Modèles de composants

Chaque entrée de `[component_models]` déclare l'identité, la version, la
métaclasse, la finalité, le graphe de types associé, les capacités, les profils,
la provenance et, le cas échéant, le parent exact :

```ini
[component_models]
    [[laboratory]]
        model_ref = model:missipy.laboratory.configured
        version = 1
        metaclass_ref = missipy.component.meta
        type_graph_ref = type-graph:missipy.laboratory.v1
        capability_refs = capability:laboratory.configuration
        communication_profile_refs = communication:cell.message
        lifecycle_profile_ref = lifecycle:cooperative.message-driven
        [[[properties]]]
            [[[[laboratory_id]]]]
                type_ref = type:missipy.laboratory.identifier.v1
                description = Stable laboratory catalogue identifier.
                scope = instance
                mutability = immutable
                visibility = internal
                inheritance = default
                transmission = local_only
                provenance_refs = source:config.components.ini
```

Les propriétés utilisent les énumérations canoniques des contrats Python :
portée, mutabilité, visibilité, opérations, héritage, transmission et
observation. Les contrats d'entrée et de sortie utilisent chacun une
sous-section avec `contract_ref` et `type_ref`.

Les liens parentaux sont résolus par le couple exact
`parent_model_ref` / `parent_model_version`. Les cycles, les parents absents,
les versions différentes et les propriétés incompatibles sont refusés.

## Chargement applicatif

`load_application_configuration()` continue de charger les cinq INI
applicatifs. Après lecture de `components.ini`, il compile les deux sections
et expose les tables immuables suivantes :

- `ApplicationConfiguration.component_type_graphs`, indexée par
  `graph_ref` ;
- `ApplicationConfiguration.component_models`, indexée par `model_ref`.

Le digest de `components.ini` couvre naturellement les nouvelles déclarations.
Les sections opérationnelles historiques `laboratories`, `specialists` et
les paramètres des intégrations restent distinctes et continuent d'être
transmises à leurs consommateurs existants.

## Frontières

Les INI contiennent des données déclaratives et des références. Ils ne
contiennent pas :

- de code Python, d'expression exécutable ou d'import dynamique ;
- de secret ou de valeur privée d'installation ;
- de client, connexion, handle, proxy ou identité runtime ;
- de décision Scheduler, de réservation, de permission ou de politique
  d'admission implicite.

La compilation n'est pas une nouvelle autorité runtime. Toute création
d'instance, tout accès intercomposants et toute admission restent sous les
mécanismes canoniques et le Scheduler B.

## État de migration

Le graphe du laboratoire, le modèle commun du laboratoire et la spécialisation
de la Gare sont maintenant déclarés dans `components.ini`. Les tests vérifient
que leur compilation produit les mêmes contrats immuables que les déclarations
Python actuellement employées par les classes de laboratoire.

Cette égalité est une garde de migration, pas une double source cible. La
prochaine étape consiste à relier la classe générée et ses métadonnées à ces
spécifications compilées, puis à migrer les autres modèles déclaratifs. Cette
étape doit réutiliser `ComponentMeta` et les fabriques existantes ; elle ne doit
pas ajouter une fabrique de runtime ou un registre supplémentaire.
