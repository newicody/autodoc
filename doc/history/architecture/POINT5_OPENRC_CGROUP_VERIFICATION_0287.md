# Point 5 — procédure de validation OpenRC et cgroups v2

Cette procédure valide le service déjà présent dans le dépôt. Elle ne modifie
pas la politique de ressources : les limites absolues CPU/mémoire/I/O/PIDs
restent non configurées tant qu'une politique explicite n'a pas été décidée.

## Préconditions

- Le checkout est à jour sur `docs/unification-027x`.
- Les cinq fichiers applicatifs canoniques existent sous `config/` et sont
  lisibles par `eric` : `components.ini`, `scheduler.ini`,
  `language_models.ini`, `paths.ini` et `config.ini`.
- Les paramètres PostgreSQL sont dans `config/config.ini`, sous
  `[love_installed_runtime]` / `[[postgresql]]`. Le champ mot de passe du
  fichier versionné est vide. Si un mot de passe est renseigné localement,
  restreindre `config.ini` à `eric` (mode `0600`) et ne pas commiter sa
  valeur.
- Aucun fichier séparé `.var/config/love_installed_runtime.ini` n'est attendu
  ni lu.
- Le service OpenRC PostgreSQL `postgresql-18` est démarré.
- `gh auth status` réussit sous l'identité `eric` avec
  `/home/eric/.config/gh`.
- Le compte `eric` appartient au groupe `eric` utilisé pour la délégation
  des deux fichiers `cgroup.procs`.

Contrôle préliminaire :

```sh
for name in components.ini scheduler.ini language_models.ini paths.ini config.ini; do
    sudo -u eric test -r "/home/eric/projet/git/autodoc/config/$name" || exit 1
done
sudo rc-service postgresql-18 status
sudo stat -c '%U:%G %a %n' /home/eric/projet/git/autodoc/config/config.ini
sudo -u eric env GH_CONFIG_DIR=/home/eric/.config/gh gh auth status
```

Si le mot de passe PostgreSQL local n'est pas vide, `config.ini` doit être
privé à `eric` ; le fichier versionné conserve le champ vide.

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
Le runner Python du Scheduler appelle `load_application_configuration()`
au démarrage et charge les cinq fichiers canoniques avant de composer le
runtime. OpenRC construit seulement les deux feuilles attendues
`/missipy.autodoc/scheduler` et `/missipy.autodoc/local-process`, puis
place le Scheduler avant de perdre les privilèges root. Il ne configure aucun
quota absolu implicite.

Après une première validation réussie, l'ajout au runlevel peut être activé :

```sh
sudo rc-update add autodoc default
```

## Vérifier le Scheduler sous l'identité réelle

Le PID file est root-owned ; on le lit avec sudo, puis on passe le PID à l'audit
en exécutant Python sous l'identité `eric` :

```sh
pid="$(sudo cat /run/autodoc/autodoc.pid)"
grep -Fqx '0::/missipy.autodoc/scheduler' "/proc/$pid/cgroup"
sudo -u eric /home/eric/python/bin/python \
  /home/eric/projet/git/autodoc/tools/audit_local_process_cgroup_v2.py \
  --pid "$pid"
```

Le rapport doit indiquer notamment :

- `scheduler_process_in_expected_cgroup: true` ;
- `target_process_listed_in_scheduler_cgroup: true` ;
- `ready_for_component_child: true` ;
- absence de blockers de permissions et de contrôleurs.

L'audit est read-only. Il doit être exécuté par `eric`, pas par root, et
`--pid` doit désigner le processus Scheduler OpenRC, pas le processus Python
éphémère qui lance le diagnostic.

## Vérifier un enfant LocalProcess réel

Pendant une opération GitExchange réelle (lecture ou publication déjà prévue
par le watcher), observer la feuille :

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
simple fait que le répertoire existe ou que le fichier `cgroup.procs` soit
inscriptible ne démontre pas à lui seul un lancement LocalProcess. Si aucune
opération réelle ne génère un enfant observable, ce critère reste non validé ;
ne pas créer un processus arbitraire hors du composant pour simuler cette
preuve.

## Arrêt et nettoyage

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

## Portée de la preuve

Cette procédure valide le Scheduler, les droits de migration et le cycle de
vie LocalProcess sur la machine. Elle ne prouve pas l'endpoint de réception
SCM_RIGHTS des routes ; celui-ci reste un reliquat distinct tant qu'aucun
endpoint interprocessus existant n'est raccordé à `recv_route_memfd_fds()`.
