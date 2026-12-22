# Réinitialisation de la base PostgreSQL Autodoc

## Périmètre et précautions

Cette procédure réinitialise uniquement la base applicative `autodoc` sur
l'installation Gentoo inventoriée (PostgreSQL 18.6, service OpenRC
`postgresql-18`, rôle applicatif `autodoc`). Elle ne supprime jamais les
bases système `postgres`, `template0` ou `template1`.

La suppression de la base détruit définitivement ses données, tables,
schémas et révisions. Effectuer et vérifier une sauvegarde avant de continuer.
Ne pas intégrer cette procédure au démarrage OpenRC ni à une mise à jour
ordinaire du Scheduler.

## 1. Vérifier l'instance et sauvegarder

En root :

```sh
rc-service postgresql-18 status
su - postgres -c 'psql -d postgres -c "\\l"'
su - postgres -c 'pg_dump -Fc autodoc' > /root/autodoc-before-reset.dump
test -s /root/autodoc-before-reset.dump
```

Conserver la sauvegarde hors du répertoire de données PostgreSQL. Vérifier
qu'elle est lisible et non vide avant la suppression. Pour examiner son
contenu :

```sh
su - postgres -c 'pg_restore --list /root/autodoc-before-reset.dump'
```

## 2. Supprimer uniquement la base applicative

La commande suivante ferme les connexions restantes à cette base puis la
supprime. Elle est à exécuter explicitement en root :

```sh
su - postgres -c "psql -v ON_ERROR_STOP=1 -d postgres -c 'DROP DATABASE IF EXISTS autodoc WITH (FORCE);'"
```

Ne pas exécuter `DROP DATABASE postgres`, `DROP DATABASE template0` ou
`DROP DATABASE template1`.

## 3. Recréer la base avec le rôle existant

L'inventaire indique que le rôle `autodoc` existe déjà et possède la base
applicative. Le conserver évite de changer inutilement le mot de passe SCRAM
déjà placé dans le fichier de configuration protégé.

```sh
su - postgres -c "psql -v ON_ERROR_STOP=1 -d postgres -c \"CREATE DATABASE autodoc OWNER autodoc ENCODING 'UTF8' TEMPLATE template0 LC_COLLATE 'fr_FR.UTF-8' LC_CTYPE 'fr_FR.UTF-8';\""
```

Si PostgreSQL signale que la locale n'existe pas, ne pas choisir une autre
locale au hasard : inspecter les locales disponibles et reprendre les valeurs
effectivement utilisées par l'installation existante.

La suppression du rôle `autodoc` n'est pas nécessaire pour réinitialiser la
base. Ne pas exécuter `DROP ROLE autodoc` sans avoir vérifié qu'il ne possède
aucun objet ni privilège utile dans une autre base.

## 4. Installer le schéma Autodoc

Avec le fichier INI installé et protégé (propriétaire `eric`, mode `0600`) :

```sh
su - eric -c 'cd /home/eric/projet/git/autodoc && /home/eric/python/bin/python tools/install_postgresql_schema_0287.py'
```

Cette commande crée le schéma et les tables applicatives déclarées, puis
insère/rejoue la révision racine. Elle ne crée ni rôle PostgreSQL ni base.

## 5. Vérifier

```sh
su - postgres -c "psql -d autodoc -c '\\dn+'"
su - postgres -c "psql -d autodoc -c \"SELECT schemaname, tablename FROM pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema') ORDER BY schemaname, tablename;\""
```

Le contrôle fonctionnel final est l'ouverture du composant PostgreSQL depuis
le runtime Python : connexion psycopg, authentification du rôle `autodoc`
et vérification du schéma installé. Le statut OpenRC seul ne valide pas
l'authentification SQL.

## Restauration de la sauvegarde

La restauration n'est pas automatique. Après avoir recréé la base vide et
son propriétaire, une sauvegarde complète peut être restaurée avec :

```sh
su - postgres -c 'pg_restore --no-owner --role=autodoc -d autodoc /root/autodoc-before-reset.dump'
```

Ne pas restaurer cette sauvegarde si l'objectif est une installation
totalement vierge.


## Inventaire PostgreSQL en lecture seule

Pour inspecter l'instance et la base applicative, exécuter depuis la racine du
dépôt :

```sh
sudo ./tools/introspect_postgresql_readonly.sh
```

Le script cible `autodoc` par défaut. Les paramètres globaux, rôles, bases et
règles HBA restent des informations d'instance ; les schémas, tables, colonnes
et extensions sont lus dans la base applicative sélectionnée. Pour une autre
base :

```sh
sudo AUTODOC_POSTGRESQL_DATABASE=autodoc ./tools/introspect_postgresql_readonly.sh
```

La commande ne lit pas le fichier INI protégé, n'affiche aucun hash de mot de
passe et ne modifie ni paramètres, ni rôles, ni schémas, ni tables.
