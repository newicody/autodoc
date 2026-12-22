# Point 5 — procédure de validation OpenRC et cgroups v2

Cette procédure valide sur la machine le service OpenRC, le placement du
Scheduler B et celui d'un véritable sous-processus LocalProcess. Elle ne
modifie pas la politique de ressources : les limites absolues
CPU/mémoire/I/O/PIDs restent non configurées tant qu'une politique explicite
n'a pas été décidée.

Elle ne suffit pas, à elle seule, à clôturer le point 5 global : les critères
d'admission READY, de persistance/réhydratation, de reprise et de transport
interprocessus restent suivis séparément dans `doc/ROADMAP.md`.

## Préconditions

- Le checkout est à jour sur `docs/unification-027x`.
- Les cinq fichiers applicatifs canoniques existent sous `config/` et sont
  lisibles par `eric` : `components.ini`,
  `love_installed_runtime.ini`, `scheduler.ini`,
  `language_models.ini` et `paths.ini`.
- Les paramètres PostgreSQL sont dans
  `config/love_installed_runtime.ini`, sous la section racine
  `[postgresql]`. Le mot de passe reste vide dans le fichier versionné.
  Si un mot de passe local non vide est nécessaire, le fichier doit être
  privé à `eric` (mode `0600`) et sa valeur ne doit jamais être commise.
- Aucun `.var/config/love_installed_runtime.ini` et aucun
  `config/config.ini` ne sont attendus.
- Le service OpenRC PostgreSQL `postgresql-18` est démarré.
- `gh auth status` réussit sous l'identité `eric` avec
  `/home/eric/.config/gh`.
- Le compte `eric` appartient au groupe `eric` utilisé pour la délégation
  des deux fichiers `cgroup.procs`.

Contrôle préliminaire, depuis la racine du checkout et sous l'identité `eric` :

```sh
for name in components.ini love_installed_runtime.ini scheduler.ini language_models.ini paths.ini; do
    test -r "config/$name" || exit 1
done
grep -Fqx 'cgroup_mount_point = /sys/fs/cgroup' config/paths.ini
grep -Fqx 'scheduler_cgroup_path = /missipy.autodoc' config/paths.ini
stat -c '%U:%G %a %n' config/love_installed_runtime.ini
sudo rc-service postgresql-18 status
env GH_CONFIG_DIR=/home/eric/.config/gh gh auth status
```

Si le mot de passe PostgreSQL local n'est pas vide,
`config/love_installed_runtime.ini` doit être en mode `0600`, appartenir à
`eric` et ne doit pas être ajouté à un commit. Ne pas afficher ni copier sa
valeur pendant la validation.

## Migration explicite du schéma PostgreSQL

Après avoir vérifié que PostgreSQL est démarré, arrêter une éventuelle
instance Autodoc déjà lancée avec l'ancienne version, puis appliquer les
migrations additives déclarées par le code depuis l'identité `eric`, avec la
configuration locale actuelle :

```sh
if sudo rc-service autodoc status >/dev/null 2>&1; then
    sudo rc-service autodoc stop
fi
/home/eric/python/bin/python tools/install_postgresql_schema_0287.py
```

L'installateur charge `config/love_installed_runtime.ini` et appelle
`install_love_postgresql_schema()`. Cette opération explicite ajoute notamment
les colonnes d'identité du processus Scheduler dans
`scheduler_task_launch_transactions`, tout en conservant les anciens reçus
avec des valeurs vides/zéro. Elle est idempotente et ne supprime pas les
données existantes.

Cette migration doit précéder le démarrage du nouveau runtime. L'ouverture
normale de la liaison PostgreSQL vérifie le schéma installé mais n'exécute
aucun DDL. Ne pas remplacer cette étape par un démarrage du service en espérant
que le runtime crée les colonnes.

## Installation du service root-owned

Depuis la racine du checkout :

```sh
sudo install -o root -g root -m 0755 \
  contrib/openrc/init.d/autodoc /etc/init.d/autodoc
sudo install -o root -g root -m 0644 \
  contrib/openrc/conf.d/autodoc /etc/conf.d/autodoc
sudo rc-service autodoc start
sudo rc-service autodoc status
```

Le script OpenRC vérifie le service PostgreSQL, le binaire Python,
`setpriv`, le PID file root-owned, cgroups v2 et ses contrôleurs
`cpu/io/memory/pids`. Il ne lit ni ne valide les fichiers INI applicatifs.
Le bootstrap Python appelle `load_application_configuration()` et charge les
cinq fichiers canoniques avant de composer le runtime.

OpenRC construit uniquement l'arbre réservé
`/sys/fs/cgroup/missipy.autodoc`, avec les deux chemins complets
`/sys/fs/cgroup/missipy.autodoc/scheduler` et
`/sys/fs/cgroup/missipy.autodoc/local-process`. Il place le Scheduler dans
sa feuille avant de perdre les privilèges root. Il ne configure aucun quota
absolu implicite.

Après une première validation réussie, l'ajout au runlevel peut être effectué
séparément, uniquement si le démarrage automatique est souhaité :

```sh
sudo rc-update add autodoc default
```

Cette activation n'est pas nécessaire pour valider le cycle start/stop.

## Vérifier le Scheduler sous l'identité réelle

Le PID file est root-owned ; on le lit avec sudo, puis on vérifie le processus
et son placement :

```sh
pid="$(sudo cat /run/autodoc/autodoc.pid)"
test -n "$pid"
grep -Fqx '0::/missipy.autodoc/scheduler' "/proc/$pid/cgroup"
ps -o pid,ppid,user,args -p "$pid"
sudo -u eric /home/eric/python/bin/python \
  /home/eric/projet/git/autodoc/tools/audit_local_process_cgroup_v2.py \
  --pid "$pid"
```

Le rapport doit notamment indiquer :

- `scheduler_process_in_expected_cgroup: true` ;
- `target_process_listed_in_scheduler_cgroup: true` ;
- `ready_for_component_child: true` ;
- aucun élément dans `blockers`.

`resource_limits_configured: false` et les éléments
`finite_limit_not_configured` de `resource_limit_blockers` sont attendus :
ils indiquent que les quotas absolus n'ont pas été décidés. Ils ne sont pas
des blockers de placement.

L'audit est strictement read-only et refuse de vérifier les permissions s'il
est lancé en root. Il doit être exécuté sous l'identité `eric`, avec le PID
du Scheduler OpenRC passé par `--pid`, et non le PID du processus Python
éphémère qui lance le diagnostic.

## Vérifier un enfant LocalProcess réel

Pendant une opération GitExchange réelle déjà prévue par le watcher (lecture
ou publication autorisée), observer la feuille :

```sh
cat /sys/fs/cgroup/missipy.autodoc/local-process/cgroup.procs
```

Pour chaque PID présent pendant son exécution :

```sh
pid_child=PID_OBSERVE
grep -Fqx '0::/missipy.autodoc/local-process' "/proc/$pid_child/cgroup"
ps -o pid,ppid,user,args -p "$pid_child"
```

Il faut conserver une preuve pendant qu'un enfant est réellement vivant. Le
simple fait que le répertoire existe ou que `cgroup.procs` soit inscriptible
ne démontre pas à lui seul un lancement LocalProcess. Ne pas créer un
processus arbitraire hors du composant pour simuler cette preuve. Si aucune
opération réelle ne génère un enfant observable, ce critère reste non validé.

## Arrêt, nettoyage et redémarrage

Après la preuve de l'enfant LocalProcess :

```sh
sudo rc-service autodoc stop
test ! -e /sys/fs/cgroup/missipy.autodoc
sudo rc-service autodoc status
```

Le `stop_post` root-owned envoie `cgroup.kill` uniquement dans l'arbre
dédié et attend `populated=0` avant de supprimer les deux feuilles et leur
parent. Une anomalie, une feuille inattendue ou un arbre encore peuplé doit
faire échouer le nettoyage ; ne pas supprimer manuellement un cgroup contenant
un processus.

Vérifier ensuite qu'un nouveau démarrage recrée uniquement l'arbre attendu et
replace le nouveau PID Scheduler :

```sh
sudo rc-service autodoc start
pid="$(sudo cat /run/autodoc/autodoc.pid)"
grep -Fqx '0::/missipy.autodoc/scheduler' "/proc/$pid/cgroup"
sudo -u eric /home/eric/python/bin/python \
  /home/eric/projet/git/autodoc/tools/audit_local_process_cgroup_v2.py \
  --pid "$pid"
sudo rc-service autodoc stop
test ! -e /sys/fs/cgroup/missipy.autodoc
```

## Portée de la preuve

Cette procédure valide le service OpenRC installé, le placement réel du
Scheduler, la délégation permettant le placement d'un enfant LocalProcess et
le nettoyage de l'arbre au stop/restart. Elle ne prouve pas l'endpoint de
réception SCM_RIGHTS des routes ; celui-ci reste un critère distinct tant
qu'aucun endpoint interprocessus existant n'est raccordé à
`recv_route_memfd_fds()`.

Elle ne clôt pas non plus les critères du parcours scientifique complet
(admission READY, fabrique des dix handlers, persistance/réhydratation,
récupération transactionnelle et transport interprocessus) décrits dans la
roadmap.
