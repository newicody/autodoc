from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from typing import Any, ClassVar

from .component_meta import ComponentMeta
from .component_model import ComponentModelSpec
from .event import Event
from .execution import ObservableObject


class Component(ObservableObject, ABC, metaclass=ComponentMeta):
    """Contrat minimal d'un expert ou service piloté par MissiPy."""

    __component_model_spec__: ClassVar[ComponentModelSpec | None] = None
    name: str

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
