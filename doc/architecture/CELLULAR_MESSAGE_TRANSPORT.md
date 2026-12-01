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

## Direct cellular exchange

A direct cell-to-cell exchange uses the existing Event API:

```text
component A
  -> EventBus.request(source=A, dest=B, payload, correlation_id)
  -> component B inbox
  -> EventBus.reply(request, source=B, payload)
  -> component A correlated response
```

A request/reply has one destination and one response channel. Broadcast is a
one-to-many publication, not a request/reply operation; use `publish()` for
broadcast messages.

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
messages; it does not route, authorize, or alter them.

## Data boundary

An `Event` may carry compact `DataHandle` references in `data_handles`.
The EventBus preserves these references on targeted delivery, broadcast,
request, and reply.

A `DataHandle` is metadata describing a data block. It is not an open file
descriptor and does not transfer, duplicate, reopen, or release a memfd.
Large payload bytes do not belong in the message payload. Their storage and
descriptor ownership are a separate data-lifecycle concern to be connected
after the cellular message path is established.

## Boundaries and limitations

- EventBus queues are process-local `asyncio.Queue` instances.
- This implementation does not transfer file descriptors between processes.
- It does not provide durable delivery, crash recovery, or inter-process
  transport.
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
- `src/context/event_bus_cell_lens_live_bridge_0284.py`: passive observation
  of the existing EventBus.


## Process-local memfd attachment for cellular messages

`runtime.cell_message_memfd.CellMessageMemfdConsumer` is the receiving-side
primitive for a local `CELL_MESSAGE` carrying `Event.data_handles`. The
receiver supplies the corresponding producer-side `MemfdDataBlock` objects
from the existing in-process composition. The adapter verifies that the
complete set of handles matches exactly, duplicates each FD, and returns
independently owned consumer references. Closing the consumer closes only
those duplicates; it does not close the producer's descriptors.

This is deliberately not a URI reopen mechanism or a data-block registry.
A `DataHandle` alone cannot recover a memfd descriptor. The current EventBus
still queues only the Event and its compact references: it does not yet carry
the actual block objects to the receiving component. The producer-to-receiver
handoff of those local objects, including broadcast fan-out and the point at
which the producer may release its original FD, remains the next integration
step. No inter-process FD transfer is implemented.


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
