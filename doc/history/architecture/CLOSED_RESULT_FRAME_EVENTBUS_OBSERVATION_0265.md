# Closed ResultFrame EventBus observation - 0265

## Intent

0265 attaches observation facts to the 0264 closed ResultFrame:

```text
closed ResultFrame -> EventBus observation facts
```

The EventBus is the canonical local cellular transport and observation surface.
0265 publishes observation-only facts to that shared bus; those events are facts,
not commands. This local observation use does not reduce the EventBus to an
observation-only component or grant 0265 orchestration authority.

## Boundary

0265 does not execute SQL, OpenVINO, or Qdrant. It does not start PostgreSQL,
OpenVINO, or Qdrant. It does not modify Scheduler.run and it does not introduce
a RuntimeManager.

0265 uses the EventBus publication and observer-subscription surfaces to
publish and inspect fact-only events. These events have no Request and no reply
path; the EventBus itself remains the shared cellular transport and observation
surface, while Scheduler retains orchestration authority.

## Existing surfaces reused

```text
contracts.event.Event
contracts.event.EventType
kernel.event_bus.EventBus
```

The smoke path creates an in-memory EventBus, subscribes an observer queue,
publishes fact-only events, and drains the observer queue. It does not affect the
scheduler.

## Next step

0266 can attach PassiveSupervisor observation to these facts without making the
supervisor a command source.
