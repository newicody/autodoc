from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from typing import Any

from .event import Event
from .execution import ObservableObject


class Component(ObservableObject, ABC):
    """Contrat minimal d'un expert ou service piloté par MissiPy."""

    name: str

    def _bind_data_blocks_access(self, access: Any) -> None:
        """Bind the component's private proxy-backed persistent block facade."""
        current = getattr(self, "_data_blocks_access", None)
        if current is not None and current is not access:
            raise RuntimeError("component data block access is already bound")
        self._data_blocks_access = access

    @property
    def data_blocks(self) -> Any:
        """Access this component's persistent memfd resources through its proxy."""
        access = getattr(self, "_data_blocks_access", None)
        if access is None:
            raise RuntimeError(
                "component data block access is unavailable before proxy binding"
            )
        return access

    async def initialize(self) -> None:
        """Vérifie les dépendances propres au composant avant son activation.

        Les composants qui dépendent de services OpenRC, de configurations ou
        de répertoires accessibles en écriture redéfinissent ce hook et
        conservent la responsabilité de leurs propres contrôles. Une erreur
        rend ce composant indisponible sans empêcher le Scheduler de démarrer.
        """

    async def finalize(self) -> None:
        """Libère les ressources acquises pendant initialize()."""

    @abstractmethod
    def tick(self) -> AsyncGenerator[Event, Any]:
        """Boucle coopérative principale.

        Un composant n'appelle pas directement une action. Il émet une intention
        via ``yield Event(...)`` et reçoit éventuellement une réponse via
        ``asend(result)``.
        """

        raise NotImplementedError

    @abstractmethod
    async def context(self) -> dict[str, Any]:
        """Retourne l'état observable du composant."""

        raise NotImplementedError
