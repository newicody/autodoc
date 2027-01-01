# Règle 0310 — enrichissement facultatif du contexte machine SDF

## Périmètre

Le SDF complète son interprétation scientifique initiale avec les observations
des composants matériels et de télémétrie déjà enregistrés dans le Scheduler B.
Il ne construit, n'instancie ni ne possède ces composants. La découverte passe
exclusivement par le `ComponentCellAccess` existant.

## Sources et requêtes autorisées

- Le composant `component:linux-hardware-collector` reçoit
  `hardware.snapshot.request`. Le SDF ne collecte que le dernier échantillon,
  ses références, son horodatage, son état, ses métriques normalisées et les
  types d'erreurs bornés.
- Le composant `component:kernel-telemetry` reçoit
  `kernel.telemetry.status.request`. Le SDF ne reçoit que le statut et les
  compteurs agrégés d'événements retenus et de processus actifs.
- Les deux requêtes sont ponctuelles, liées à l'invocation et exécutées en
  parallèle. Le délai n'est pas redéfini par le SDF : il reste celui de la
  façade `ComponentCellAccess.request_cell()` existante. Aucune sélection
  d'événements, lecture de snapshot de processus, ligne de commande, PID ou
  identité de processus n'est transmise au LLM.
- Les enveloppes `CELL_MESSAGE`, l'identité source/destination et les formes
  des réponses sont vérifiées. Les descripteurs inattendus sont libérés et la
  source concernée est marquée indisponible.

## Sémantique et défaillances

- Les mesures CPU, mémoire et température sont des observations physiques.
  Elles ne représentent ni capacité logique Scheduler, ni réservation,
  disponibilité d'un handler, ni admission. Le champ
  `scheduler_capacity_inferred` reste strictement faux.
- La télémétrie noyau reste une observation opérationnelle résumée ; les
  enregistrements bruts et identités des processus ne sont pas ajoutés au
  contexte scientifique.
- Une source absente, en erreur, mal formée ou sans échantillon est
  représentée explicitement comme indisponible/unknown. Elle ne bloque pas
  l'analyse SDF et ne modifie pas les budgets, profils ou décisions Scheduler.
- Le contexte inclut les références des sources, l'horodatage de collecte et
  un digest canonique. Il est ajouté au prompt LLM, dont le digest est conservé
  dans l'intention durable d'analyse initiale.
- Le contexte machine ne confère aucune autorité, ne crée aucune tâche ou
  graphe, et ne déclenche aucune admission, réservation ou exécution.

## Invariants

Aucun nouveau composant, manager, worker, queue, boucle de collecte, connexion
SQL, store ou transport n'est introduit. Les collecteurs matériels et noyau
restent les propriétaires de leurs données ; le SDF ne fait qu'une lecture
cellulaire bornée. Aucun composant optionnel non localisé n'est simulé ou
réinstancié. L'admission et l'exécution restent exclusivement sous l'autorité
du Scheduler B.
