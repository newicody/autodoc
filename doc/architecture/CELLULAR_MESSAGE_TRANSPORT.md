# Cellular message transport

Status: active runtime contract.

## Single canonical EventBus

`kernel.event_bus.EventBus` is the existing in-process cellular message
transport and the observation surface. These are two roles of the same bus,
not two buses.

A component registers its inbox with `subscribe_component(component_ref)`.
A `CELL_MESSAGE` is delivered to its named destination, or to every registered
component except its source when the destination is `broadcast`, `all`, or
`*`. Observer subscriptions receive copies of published events and do not
participate in delivery decisions.

The EventBus transports messages. It does not admit work, select handlers,
assign priorities, schedule tasks, or execute component logic.

## Component communication and Scheduler admission

Two existing paths have distinct responsibilities. They both use the same
EventBus and the same JSON/memfd envelope contract; neither creates a second
bus or a second Scheduler.

### Service request between registered components

`ComponentCellAccess.request_cell()` delegates to
`ComponentProxyBase.request_cell()`. That method evaluates the request with
the Scheduler's `PolicyEngine`, then calls `EventBus.publish()` directly and
waits for the correlated response. It does **not** enter
`PriorityQueue` or `Dispatcher`: it is a component service exchange, not a
new Scheduler task or handler dispatch. The nested `Scheduler.request_cell()`
uses the same policy-then-EventBus pattern for Scheduler-owned service calls
and deliberately does not enqueue a second dispatch while the current handler
is waiting for the result.

The standard proxy encodes the JSON request body in a sealed memfd and
attaches optional binary blocks separately through their `DataHandle`
references. For a registered component requester, the receiving proxy sends
its correlated response through `Scheduler.emit()`; the Scheduler admits it
and sends it through PriorityQueue → Dispatcher → EventBus. A response to a
non-Registry endpoint such as the Scheduler's own cell identity uses the
EventBus correlated reply path directly. Both paths resolve the original
request Future and preserve the correlation id and
`metadata["in_reply_to"]`.

### Event/handler dispatch through Scheduler

Le composant utilise la façade déjà liée par son proxy :
`ComponentCellAccess.emit_event()` délègue à `ComponentProxyBase.emit_event()`
sans donner au sous-objet un accès au Scheduler. La source et les métadonnées
restent régies par le contrat propre à l'événement ; certains événements
Scheduler ont un émetteur métier explicite.

`ComponentCellAccess.publish_observation()` est une surface distincte et
strictement passive. Elle n'accepte ni Request ni DataHandle ; les
`CELL_MESSAGE` doivent viser `observer:cell-lens`, les
`OPERATIONAL_REPORT` sont publiés à l'observation EventBus, et l'identité
source doit être celle du composant propriétaire. Cette méthode ne peut pas
servir à adresser un composant ni à soumettre une commande.

When a component emits an event for normal Scheduler processing,
`ComponentProxyBase.emit_event()` delegates to `Scheduler.emit()`:

```text
component proxy
  -> Scheduler.emit(event)
  -> PolicyEngine
  -> PriorityQueue
  -> Scheduler.run()
  -> Dispatcher
  -> EventBus publication / Handler
```

This is the path for events requiring queue ordering, handler selection or
Scheduler dispatch. The PriorityQueue is independent of EventBus as a
mechanism, but retains the admitted memfd descriptor references until
`get_with_data()`; Dispatcher then passes those blocks to EventBus.

`EventBus.request()` and `EventBus.reply()` remain low-level correlated
transport compatibility APIs for callers outside the registered component
proxy path. They use the same sealed JSON/memfd envelope; they do not form a
second component communication architecture. Broadcast is a one-to-many
publication, not a request/reply operation; use `publish()` for broadcasts.

A broadcast query that expects multiple component results uses a fan-out/fan-in
message pattern rather than a shared Request future:

- the requester publishes one `CELL_MESSAGE` to `broadcast` with a
  `correlation_id` identifying the collection cycle;
- each responding component sends its own directed `CELL_MESSAGE` to the
  requester, preserving that `correlation_id` and identifying the broadcast
  event in `metadata["in_reply_to"]`;
- the requester correlates responses by cycle and component identity;
- `component.correlation.selection.request` is answered by the
  `ComponentCorrelation` component as
  `component.correlation.selection`; the selection uses the existing
  cursor, recency, pending-state, ordering and byte-budget contract;
- a response is not an acknowledgement of the selected records. The producer
  retains them until a separate, explicit acknowledgement follows recipient
  acceptance.

These individual replies are admitted through `Scheduler.emit()` and its
PolicyEngine. The broadcast itself remains a publication, not a collective
request/reply operation.

Direct cellular communication does not imply that a component is being
scheduled to execute a task. When work requires admission, priority, selection,
or orchestration, it enters through the Scheduler:

```text
Scheduler.emit()
  -> PolicyEngine
  -> PriorityQueue
  -> Scheduler.run()
  -> Dispatcher
  -> EventBus publication / Handler
```

The Scheduler remains the sole orchestration authority. The EventBus does not
become a second Scheduler, dispatcher, queue, or policy engine.

## Cellular state and observation

A component may publish its own `CellState` as the payload of a
`CELL_MESSAGE`. The source identity must match the owning component identity.
The existing Cell Lens bridge subscribes to the EventBus and observes these
messages; it does not route, authorize, or alter them. The Scheduler also
publishes compact `CellState` observations directly to the reserved
`observer:cell-lens` destination. These observer-only notifications may carry
the small state object without a memfd body: they are not component-to-component
business messages and do not create an alternate cellular data path.

The bridge records transport metadata for every observed `CELL_MESSAGE`, but
adds a cell-population record only when that message carries a valid
`missipy.cell_state.v1` payload. Other EventBus event types and ordinary
`CELL_MESSAGE` payloads are not promoted to synthetic task/component cells.
Task lifecycle, when needed, must be represented by its own explicit contract
rather than inferred from arbitrary bus traffic.

## Data boundary

An `Event` may carry compact `DataHandle` references in `data_handles`.
The EventBus preserves these references on targeted delivery, broadcast,
request, and reply.

A `DataHandle` is metadata describing a data block. It is not itself an open
file descriptor and cannot reopen a memfd. For process-local memfd delivery,
the producer supplies the actual `MemfdDataBlock` objects separately through
the EventBus `data_blocks` argument. The EventBus duplicates descriptors for
each registered recipient; the message payload remains compact and contains
no large data bytes.

## Inter-process memfd descriptor handoff

`runtime.memfd_fd_transport` adds a narrow data-plane adapter using Python's
standard-library `socket.send_fds()` and `socket.recv_fds()` helpers. It
requires an already-connected `AF_UNIX/SOCK_SEQPACKET` socket and transfers
the sealed memfd descriptors together with their serialized `DataHandle`
metadata and the originating Event identity.

The adapter deliberately does not create/listen on sockets, authenticate or
authorize peers, route Events, or admit work. The caller must establish the
authorized process connection and deliver the correlated cellular control
message through the existing control path. The receiver validates the packet,
descriptor count, handle metadata, memfd type, size and seals, then owns the
received descriptors through a `MemfdFdDelivery` that must be closed
explicitly. The producer retains its original descriptors.

For ControlProxy route-bound transfers, `runtime.route_memfd_binding` wraps
this generic receive path. Its binding identifies the expected
`route_id@generation`, lease and Unix peer; it checks that the same generation
and `task_id` are still active in `RouteRuntimeManager`. Its `consumer_id`
names one unique live generation reference, so concurrent receives use distinct
identifiers. The route-bound
`recv_route_memfd_fds()` then acquires a `RouteGenerationMemfdConsumer`,
closes the temporary delivery descriptors and returns the consumer-owned
duplicates together with the generation reference. The receiver revalidates
the supplied lease snapshot (including its TTL), peer credentials and live
generation table after receiving the packet, so TTL expiry or a generation
transition during a blocking receive fails closed and closes the received
descriptors. The helper does not reload `lease.json`; its caller must supply
a freshly loaded ControlFS lease before the receive call. This is a helper-level contract only: no
SCM_RIGHTS endpoint/worker is yet wired into the installed Scheduler/OpenRC
composition, and the historical Scheduler route handshake still uses its
separate legacy materializer and route lease.

This is an inter-process descriptor handoff primitive, not a second EventBus.
It does not yet wire external processes into Scheduler registration, inbox
delivery, lifecycle management, or crash recovery.

## Boundaries and limitations

- EventBus queues remain process-local `asyncio.Queue` instances.
- The new adapter transfers only the memfd data plane; it does not make the
  EventBus itself inter-process.
- It currently requires an already-connected `AF_UNIX/SOCK_SEQPACKET` socket.
- It does not provide peer authentication, authorization, durable delivery,
  crash recovery, or process lifecycle management. Those remain at the
  existing authorized process/route boundary.
- The component inboxes are currently unbounded queues; this contract does
  not claim bounded backpressure.
- Route mmap/eventfd primitives remain a separate route data plane. They do
  not replace the cellular EventBus or create a parallel message bus.
- OpenRC is not part of message delivery; it is limited to initial system
  startup.

## Existing implementation surfaces

- `src/kernel/event_bus.py`: component inboxes, observation subscriptions,
  targeted delivery, broadcast, request and reply.
- `src/contracts/event.py`: immutable Event and Request contracts.
- `src/contracts/cell.py`: component-owned CellState contract.
- `src/contracts/data_handle.py`: transport-neutral DataHandle metadata.
- `src/runtime/memfd_fd_transport.py`: standard-library SCM_RIGHTS handoff
  for sealed memfd blocks over an existing Unix seqpacket connection.
- `src/context/event_bus_cell_lens_live_bridge_0284.py`: passive observation
  of the existing EventBus.


### Task-scoped memfd resources and ownership

A memfd block is an immutable transport resource associated with the work that
needs its contents. It is not a general-purpose persistent shared-memory
registry. The laboratory or specialist defines the functional data and task
scope; Scheduler admits and coordinates the task but does not manage file
descriptors. The runtime/proxy creates the physical memfd, duplicates the
descriptor for recipients, and releases the references it owns.

The default cleanup rule is tied to actual use: task-associated blocks are
closed when the task completes or is cancelled; blocks owned by a component
are closed when that component stops. Cancellation must not close a descriptor
while a worker thread or process is still reading it. The runtime waits for
effective completion/quiescence before releasing the corresponding reference.
This is a resource-safety condition, not a separate lifetime manager or
registry.

Each recipient owns only its received descriptor reference. Delivery cleanup
closes unclaimed recipient copies; a component releases a claimed data block
when its task/use is finished. Closing one reference does not invalidate
independent duplicates held by other recipients or the producer. EventBus
manages only its temporary delivery duplicates, not the lifetime of task data.

The JSON envelope is also transported in a sealed memfd. Once decoded, its
received descriptor is closed because the compact Python mapping is now the
message representation. This does not change the lifetime of additional
binary blocks attached to the same message. The direct EventBus request
compatibility API uses the same JSON memfd envelope for control requests and
responses; it does not retain binary response blocks. Bulk result consumers
use ComponentCellAccess/PostgreSqlCellClient, which can retain and explicitly
release the returned data handle.

Direct block access remains an explicit component capability, not part of the
universal `Component` contract. Components that need binary task data opt in
through the existing proxy data-block facade. No new block manager, registry,
or parallel transport is introduced.

A CELL_MESSAGE carries its JSON envelope in one JSON-schema memfd and may
carry additional raw binary memfd blocks alongside it. The envelope is decoded
for dispatch; attached data blocks remain available to the receiving component
for the associated task/use and are released at task completion or
cancellation, subject to worker quiescence. Component-owned blocks are
released at component shutdown.


### EventBus handoff of process-local memfd blocks

For a local data-bearing cellular publication, the producer may call
`EventBus.publish(event, data_blocks=(...))`. The Event must be a
`CELL_MESSAGE`, and the supplied sealed `MemfdDataBlock` objects must match
all of its `DataHandle` references exactly. The EventBus snapshots the current
registered recipients and creates an independently owned FD duplicate for
each recipient. The event queue still carries only the Event and compact
metadata; the bytes are never copied into the message payload.

After receiving the Event, a component calls
`EventBus.acquire_data_blocks(event, consumer_id=...)`. The bus-side
per-recipient duplicate is attached through `CellMessageMemfdConsumer`; the
consumer receives its own duplicate and the bus closes its temporary copy.
For broadcasts, each recipient gets an independent descriptor reference.
The producer's original descriptor remains independently owned by the
producer.

If a recipient declines or drops a pending message, it can be removed with
`cancel_data_delivery(event, consumer_id=...)`; unsubscribing a component
also closes its unclaimed pending deliveries. `EventBus.close()` closes all
remaining bus-owned pending references during composition teardown. A
consumer must close its own attachment when finished.

This is process-local descriptor sharing only. It does not cross an OS process
boundary, and it does not yet provide crash recovery for a component that
vanishes without unsubscribing or closing its own descriptor. The composition
must call the explicit cleanup path when retiring components.


Both `EventBus.request()` and `EventBus.reply()` accept the same optional
`data_blocks` argument, so request and response messages use the identical
per-recipient attachment and cleanup rules. The requester and responder must
have registered component inboxes if they need to attach the corresponding
data-bearing message.


## Cell Lens transport observation and VisPy animation

The passive Cell Lens bridge records every observed `CELL_MESSAGE` in a
separate `missipy.cell_transport_event.v1` JSONL journal. The record contains
the event identity, source, destination, monotonic timestamp, observation time,
correlation id, and compact DataHandle identifiers/count/known byte total.
It deliberately excludes payload contents, DataHandle URIs, and file
descriptors.

The cell journal reader accepts both `missipy.cell.v1` snapshots and
component-owned `missipy.cell_state.v1` records. VisPy projects the latter
using their reported component identity, activity, freshness, interactions,
and load. For the currently standardized load keys `active_jobs` and
`queue_depth`, the marker size provides a compact visual indication; the
full producer-defined load mapping remains available for inspection. Missing
metrics remain unknown and are not inferred as zero-valued hardware capacity.

The VisPy viewer can tail both journals. Directed messages animate along an
edge only when both endpoint components have observed positions. Broadcasts
and messages with an unobserved destination are shown as source pulses rather
than invented recipient links. The animation uses the Event's monotonic
timestamp; it is a visual replay of observed transport, not a simulation.

A transport event proves publication/observation by the Cell Lens tap. It does
not prove recipient processing or a resulting state change. Reception,
processing, and incidence must be established by subsequent component-owned
CellState or other explicit lifecycle observations. VisPy remains read-only;
it does not subscribe as a cellular recipient, consume memfd descriptors, or
affect EventBus delivery.

Cell positions are stable logical clusters grouped by observed `source_class`;
they are not physical coordinates or inferred hardware topology. The marker
size uses only the explicitly reported `active_jobs` and `queue_depth`
counts as a compact visual index. It is not Scheduler capacity, a resource
reservation, or a physical utilization estimate. Full load values remain
available in the projected cell record.

For an incidence highlight, the viewer requires an exact match between the
message `correlation_id`, the component cell's reported `task_id`, and either
the message source or destination matching the cell's component identity.
The component timestamp may precede the passive tap timestamp by at most one
second because a component can timestamp its own state immediately before
publishing it. The highlight means temporally correlated state change, not
proof that the message alone caused that change. Without all matching
evidence, the viewer shows transport without an incidence claim.


## Hardware, process and inference cells

The Linux hardware collector retains stable component identities for the
host CPU and memory resources in its bounded Python history. Its cell IDs
remain stable across samples; each state carries the host/resource references,
physical metrics, source provenance and an explicitly unknown Scheduler
snapshot unless the Scheduler itself supplied one. Samples and cells are
retrieved by targeted bounded requests, not published automatically.
Physical utilization is never converted into logical Scheduler capacity.

A read-only Linux process collector emits one `CellState` per observed
process. Its identity combines host, Linux boot ID, PID and process start ticks, so PID
reuse and host reboot do not merge unrelated process lifetimes. CPU utilization is unknown
until two valid samples exist; RSS, virtual size and thread count are reported
when procfs exposes them. The collector does not signal, stop, reprioritize or
otherwise control a process. It is a one-shot observation/publisher; callers
decide when an observation is requested.

Process-to-component association is emitted only when an exact process
reference is explicitly bound to a component. Process-to-host CPU/memory
resource references are visible associations, not per-process hardware
attribution. Aggregate host CPU and memory metrics must not be presented as
the measured utilization of an individual process.

Cell Lens projects hardware, process and logical component cells as distinct
source classes. Marker size is a category-specific visual index derived from
the producer's explicit metrics; sizes across categories are not a common
physical unit and must not be summed. Process and hardware cells are linked
only through their explicit resource/component references. Host references are retained for inspection and future grouping,
not interpreted as physical topology.

The generic inference handler publishes its own compact component
`CellState` after an inference result, including model/backend identity,
dimension and workload counters. It deliberately omits prompt text, raw
tensors and embedding vectors. An E5 model is labelled as an embedding cell
when the request model identifies the E5 model. This covers inference
requests routed through that handler; the separate async hybrid-retrieval
embedder remains an injected pure adapter and is not instrumented by this
handler.

These observations use the existing EventBus and `CELL_MESSAGE` contract.
They add no manager, process supervisor, queue, parallel bus or orchestration
authority. VisPy remains a read-only projection.


## Result storage and explicit publication

ComponentProxy execution observations, kernel process events, hardware
samples, correlation candidates and inference state cells are retained in
component/handler-owned Python memory. A producer does not publish each result
as it appears and does not periodically flush its history. Consumers request
bounded selections by recency, pending status, cursor or time window. Selection
is non-destructive; only an explicit acknowledgement after recipient acceptance
marks selected references as transmitted.

Storage capacity, selection count and transmission bytes are separate limits.
A full store reports saturation rather than evicting old results. An explicit
end-of-treatment batch may be enabled for a specific destination, but is
disabled by default and remains bounded. EventBus transports the request/reply
and selected structured batch; large payloads continue to use DataHandle and
the existing memfd path. Scheduler admission and PolicyEngine remain in force.


## Common per-component proxy contract

Each component has its own proxy instance. The instances share the
`ComponentProxy` base contract; this is one common proxy architecture, not a
separate gateway or message bus per component.

The shared proxy boundary owns the component inbox and common transport
concerns: receiving cellular messages, preserving correlation and
`in_reply_to` metadata, routing replies through the Scheduler where
admission is required, execution instrumentation, and lifecycle integration.
The Scheduler remains the admission/orchestration authority and the EventBus
remains the canonical transport.

The real component owns its domain behavior. It interprets its own request
kind, selects its own locally retained records, enforces its domain selection
contract, and constructs the domain response. The shared proxy must not grow
branches for individual business payload kinds such as correlation,
hardware, or Python-observation selections. It may add only generic transport
envelopes and shared infrastructure validation.

Specialized proxy subclasses are optional adapters, not the default for
business behavior. If introduced, they must inherit the common contract and
must not create a second inbox, bus, scheduler, or access-control policy.

**Migration note:** the current `ComponentProxy` already has one instance
and inbox per component, but still contains specialized broadcast-selection
branches. Those branches are transitional and must be moved behind the
respective component message handlers before this separation is considered
complete.


## Shared component-proxy base

Each registered component has its own proxy instance. The concrete
`ComponentProxy` inherits the shared `ComponentProxyBase`; this is a common
implementation boundary, not a singleton proxy or a new runtime manager.

The base class owns only cross-component mechanisms:

- component identity and references to the real component and Scheduler;
- common lifecycle state, task handles and execution recorder;
- attachment and release of the component inbox on the canonical EventBus;
- the common Scheduler emission path and EventBus request/reply path;
- shared dispatch counters.

The concrete proxy retains component-facing adaptation and message handling.
The base class does not inspect component-specific payload schemas, collect
business data, or decide scheduling policy. Component data remains owned by
its producer. The Scheduler remains responsible for admission and
orchestration.

The common emission and reply methods are explicit shared transport
boundaries. They are the integration points for a future common security
check, once the existing message-security module and its actual contract have
been identified. This extraction does not claim that such message-level
authorization is already implemented. Artifact-signature security and the
minimal Scheduler PolicyEngine are not substitutes for that missing contract.


## Chemin de données memfd unifié — contrat implémenté

Les échanges utilisent deux plans complémentaires, pas deux bus concurrents :

- **Enveloppe EventBus :** type, source, destination, corrélation, métadonnées
  de routage et références DataHandle.
- **Blocs memfd :** contenu de chaque échange de données métier, quelle que
  soit sa taille.

Les messages métier `CELL_MESSAGE` émis par les proxies cellulaires,
y compris les commandes, les requêtes et les réponses corrélées, transportent
leur enveloppe JSON UTF-8 dans un bloc memfd scellé. Le chemin de compatibilité
`EventBus.request/reply` utilise le même format. Les notifications compactes
`CellState` adressées uniquement à `observer:cell-lens` constituent
l'exception d'observation : le Scheduler peut les publier directement sans
bloc memfd, car elles ne transportent aucun corps métier ni donnée binaire.

Les blocs de données métier volumineux restent des memfd bruts séparés,
référencés par DataHandle ; ils ne sont pas sérialisés dans l'enveloppe,
encodés en Base64 ou transformés arbitrairement en JSON. Les paramètres
simples et les noms d'opérations restent lisibles dans l'enveloppe afin que le
composant destinataire puisse valider l'opération et construire ses appels
métier/SQL typés. Les formats structurés binaires utilisent un schéma typé et
versionné ; Pickle n'est pas un format de communication inter-composants.

Pour les messages métier, Event.payload ne contient pas une seconde copie du
corps : il conserve uniquement le marqueur d'enveloppe et les références des
blocs. L'exception Cell Lens reste une notification d'observation compacte,
pas un chemin métier sans memfd ni un transport parallèle.

## Relations logiques entre blocs

Un DataHandle identifie un bloc concret. Les relations entre blocs sont des
références logiques typées vers d'autres DataHandle, jamais des pointeurs
processus, des descripteurs ou des mappings implicites. Un producteur peut
décrire un résultat multi-blocs cohérent au moyen d'un manifeste JSON compact
indiquant schéma, version, rôles des blocs et liens typés. Lorsqu'il fait
partie d'un échange métier, ce manifeste est lui-même un bloc memfd.

Ne pas introduire de service graphe, registre central de blocs ou gestionnaire
mémoire. Le producteur possède ses blocs et leurs relations. Un contrat
BlockLink/BlockSet dédié ne sera ajouté que si un usage réel exige une
validation que les métadonnées DataHandle existantes ne fournissent pas.

## Permissions, immuabilité et propriété

Le producteur écrit le bloc avant publication et le scelle contre écriture,
agrandissement et réduction. Les consommateurs lisent ou mappent les blocs
publiés comme données immuables ; toute modification crée un nouveau bloc ou
une nouvelle version. Le producteur conserve son descripteur initial et
chaque destinataire ferme sa propre référence. dup() ne crée pas une
capacité lecture seule : le descripteur dupliqué conserve le mode d'accès
de la description de fichier ouverte.

L'admission du PolicyEngine précède la transmission. ControlProxy vérifie la
route autorisée et RouteProxy porte la remise du plan de données. L'identité
du processus et les permissions Unix complètent la frontière sans remplacer
la décision de politique. L'acquittement explicite n'intervient qu'après
acceptation par le destinataire ; lire, mapper, sélectionner ou attacher ne
l'acquitte jamais.

## État d'implémentation

Les proxies créent et conservent des blocs memfd scellés. Les corps JSON des
messages métier CELL_MESSAGE sont placés dans un bloc dédié ; des blocs
binaires préexistants peuvent être joints au même message. Sur le chemin
`Scheduler.emit()`, Scheduler/PolicyEngine/PriorityQueue/Dispatcher/EventBus
conservent les références pendant l'admission et la livraison. Les requêtes
de service `ComponentProxyBase.request_cell()` et `Scheduler.request_cell()`
passent par PolicyEngine puis EventBus sans traverser PriorityQueue/Dispatcher.
Le proxy destinataire conserve ensuite ses propres références jusqu'à leur
libération explicite. Le chemin EventBus reste intra-processus. Une primitive
SCM_RIGHTS interprocessus est disponible sur socket Unix SOCK_SEQPACKET déjà
connectée ; le raccordement au contrôle de route est décrit ci-dessous.


## Appartenance au groupe Core

Le Scheduler, PolicyEngine, EventBus, PriorityQueue, Dispatcher, ComponentProxyBase, ComponentProxy, ControlProxy et RouteProxy relèvent du groupe architectural Core. Les primitives MemfdDataBlock, CellMessageMemfdConsumer et DataHandle en constituent l'infrastructure de transfert. Les messages métier émis par les proxies utilisent l'EventBus canonique et les enveloppes memfd ; les blocs volumineux restent des pièces jointes brutes référencées par DataHandle. Les notifications compactes Cell Lens sont des événements d'observation, pas des messages métier. Voir [Groupe architectural Core](KERNEL_AND_SCHEDULER.md#groupe-architectural-core).


## Initial issue response: system availability and load

The first issue-response deliverable is a focused system snapshot. It brings
together the availability and status of configured services, the detected
hardware and its availability, and the observed occupation/load of the
relevant resources. The response is assembled from Scheduler-owned context collection over
the registered component proxies; it must distinguish unavailable, unknown
and zero values rather than treating missing measurements as zero. The
processor submits one `CONTEXT_REQUEST` through `Scheduler.emit()` to the
existing `ContextRequestHandler`. It does not call `EventBus.request()`,
invoke component methods directly, or trigger a second hardware collection.
Each component contributes its own `context()` result; the hardware collector
exposes its latest retained sample in that context, while KernelTelemetry
reports its tracked-process and retained-event counts. Hardware freshness is
derived from the sample timestamp and the collector's declared sampling
interval: a sample remains fresh for at most two intervals (one missed sample
is tolerated); older samples are stale, and missing/invalid timestamps or
intervals remain unknown. Partial hardware samples with usable metrics report
constrained availability rather than full availability. The Scheduler's own
queue and dispatch counters remain sourced from its telemetry recorder.

For this deliverable, a component receives the optional
`bind_data_blocks_access(access)` capability only when its concrete role in
producing or assembling this response requires direct block manipulation.
This is an implementation scope for the first issue response, not an
architectural restriction on which component types may use memfd later.
Components that do not need direct block access continue to exchange their
typed request/response contracts through their proxies and the Scheduler.

The common proxy already encodes every component-originated `CELL_MESSAGE`
body as JSON in a memfd block. Additional binary or structured data blocks
are attached by an opted-in component through its facade. The EventBus carries
the compact envelope and DataHandle references; the Scheduler and PolicyEngine
remain in the admission path. A component's opt-in controls direct block
creation, reading, duplication and release; it does not bypass Scheduler
admission or grant access to another component's owned resources.


### Liaison SCM_RIGHTS avec le bail ControlProxy

Le module `runtime.route_memfd_binding` ajoute la vérification à effectuer
avant chaque transfert interprocessus. L'appelant fournit le bail ControlProxy
courant, relu depuis ControlFS, ainsi qu'une attente de liaison établie par le
côté de confiance après décision du Scheduler : `route_id`,
`route_handle`, `lease_id`, `holder`, `scope`, `event_id` et les
identifiants du processus attendu.

Le module lit les véritables identifiants du pair avec Linux
`SO_PEERCRED` (PID, UID, GID), exige une socket AF_UNIX/SOCK_SEQPACKET,
compare les champs de route et de bail, vérifie que le bail est actif et
n'a pas dépassé son TTL, puis compare les credentials du pair. Les fonctions
`send_route_memfd_fds()` et `recv_route_memfd_fds()` effectuent ce contrôle
avant d'appeler le transport SCM_RIGHTS existant ; la réception impose aussi
l'identité d'événement attendue.

`holder` reste une identité logique MissiPy : elle n'est jamais assimilée
implicitement à un UID, PID ou GID. La correspondance avec le processus
attendu doit être fournie par le lanceur ou la frontière de confiance qui a
déjà autorisé la route. Cette vérification ponctuelle ne verrouille pas le
bail : une transition concurrente après le contrôle reste possible. La
relecture du bail immédiatement avant chaque transfert réduit cette fenêtre,
mais une révocation atomique avec le transfert nécessitera un mécanisme de
synchronisation au niveau de la connexion/route existante.
