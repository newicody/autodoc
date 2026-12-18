# ControlProxy pump/tick

Status: 0084 legacy observation seam; route mutation delegated to the Scheduler adapter.

This module remains an explicit importable function:

```text
tick_controlproxy(controlfs_root, runtime_root)
```

It is not a service, daemon, watcher, poll loop, OpenRC unit or CLI.

## Locked ownership after Scheduler generation integration

The pump is **read-only with respect to route lifecycle**. It may read desired and active manifests and report the RouteProxy plan. It must not create rings, write active manifests/status, issue leases, resize, drain, close or clean a route.

The only route-mutation path is:

```text
authorized SCHEDULER_ROUTE_REQUEST
  → ControlProxySchedulerRouteRequestHandler
  → controlproxy_scheduler_adapter
  → existing RouteRuntimeManager
  → generation table / per-generation lease / consumer lifecycle
```

RouteRuntimeManager remains a runtime façade; admission, authorization and priority remain Scheduler decisions. The pump cannot turn a desired manifest into an authorization.

## Tick behavior

| Plan action | Pump behavior |
|---|---|
| create | Report skipped; wait for the authorized Scheduler route request. |
| update | Report skipped; only a new authorized request may allocate a successor generation. |
| delete | Report skipped; lease drainage and cleanup remain with the manager lifecycle. |
| noop | Report that desired and active manifests already match. |
| error | Preserve the error in the returned observation. |

Every tick returns an immutable structured result. The legacy materialized_count, active_records, bus_event_count and bus_context_count result fields remain for compatibility; the observer reports zero materializations and zero file-bus publications.

## Transport boundary

The publish_bus parameter is retained only for source compatibility and is a no-op. The pump no longer appends event.bus.jsonl or context.bus.jsonl: those files are not the canonical EventBus and must not become a second transport. Runtime notifications use the Scheduler existing EventBus/CELL_MESSAGE path.

## Explicit non-responsibilities

- no Scheduler construction or admission decision;
- no independent route writer or materializer;
- no lease or generation state mutation;
- no mmap creation, replacement, drainage or cleanup;
- no file-backed bus, daemon, watcher, OpenRC or CLI.

The pump is an observation helper, not a second route runtime.
