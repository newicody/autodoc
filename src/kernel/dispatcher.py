from __future__ import annotations

from typing import Any, Protocol

from runtime.memfd_data_block import MemfdDataBlock

from contracts.event import Event, EventType

from .event_bus import EventBus


class Handler(Protocol):
    """Contrat minimal d'un handler d'événement."""

    async def handle(self, event: Event) -> Any:
        """Traite un événement et retourne une réponse coopérative."""

        ...


class Dispatcher:
    """Route un Event vers son handler et publie une copie observable.

    Un événement sans handler reçoit normalement une réponse explicite
    ``handled=False``. Exception : une CELL_MESSAGE portant un canal Request
    est seulement transportée par l'EventBus ; le composant destinataire doit
    terminer la requête avec EventBus.reply(), ou le délai d'attente doit expirer.
    """

    def __init__(self, event_bus: EventBus) -> None:
        self.handlers: dict[EventType, Handler] = {}
        self.event_bus = event_bus

    def register(self, event_type: EventType, handler: Handler) -> None:
        """Associe un type d'événement à un handler."""

        self.handlers[event_type] = handler

    async def dispatch(
        self,
        event: Event,
        *,
        data_blocks: tuple[MemfdDataBlock, ...] = (),
    ) -> Any:
        """Publie puis route un événement avec ses blocs memfd admis."""

        await self.event_bus.publish(event, data_blocks=data_blocks)
        handler = self.handlers.get(event.type)

        try:
            if handler is None:
                result: Any = {
                    "ok": True,
                    "handled": False,
                    "event": event.type.name,
                    "source": event.source,
                }
            else:
                result = await handler.handle(event)

            # Une requête cellulaire sans handler métier est transportée :
            # seul le composant destinataire peut produire sa réponse corrélée.
            awaiting_component_reply = (
                handler is None
                and event.type is EventType.CELL_MESSAGE
                and event.request is not None
                and event.request.reply is not None
            )
            if not awaiting_component_reply:
                self._resolve_request(event, result)

            return result
        except BaseException as exc:
            self._reject_request(event, exc)
            raise

    @staticmethod
    def _resolve_request(event: Event, result: Any) -> None:
        if event.request and event.request.reply and not event.request.reply.done():
            event.request.reply.set_result(result)

    @staticmethod
    def _reject_request(event: Event, exc: BaseException) -> None:
        if event.request and event.request.reply and not event.request.reply.done():
            event.request.reply.set_exception(exc)
