# Règle 0293 — Fermeture bornée du groupe de processus LocalProcess

1. Chaque requête LocalProcess démarre son leader avec `start_new_session=True` ; le PID du leader identifie le groupe initial possédé par cette requête.
2. La fin du leader (`returncode`) ne prouve pas la disparition des descendants. Le propriétaire vérifie encore le groupe même lorsque le leader est déjà terminé.
3. Si le groupe existe, le propriétaire tente SIGTERM, attend une fenêtre bornée, puis SIGKILL et vérifie que le groupe a disparu. Une présence persistante après SIGKILL doit échouer fermement ; elle ne doit pas produire un reçu de fermeture positive.
4. La collecte stdout/stderr doit être bornée après la fermeture. Un descendant qui conserve un pipe ne doit jamais bloquer indéfiniment le handler ou le Scheduler.
5. Le résultat de cette vérification est limité au groupe initial et au processus vivant. Un descendant qui s'échappe avec `setsid` ou change de groupe n'est pas couvert ; aucune preuve durable après hard crash n'est créée par cette primitive.
6. Cette fermeture de groupe ne prouve pas le placement ou l'application des cgroups v2 et ne remplace pas le reçu provider durable exigé par Scheduler avant libération d'une réservation `local_process`.
7. Aucun cgroup par tâche, tentative ou PID n'est créé. Le propriétaire reste `LocalProcessComponent`, les commandes restent typées et allowlistées, et le routage demeure le chemin cellulaire Scheduler existant.
8. Les tests couvrent le leader déjà terminé avec descendants, SIGTERM, escalade SIGKILL, échec si le groupe survit et délai maximal de collecte des pipes.
