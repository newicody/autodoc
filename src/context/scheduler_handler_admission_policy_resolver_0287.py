"""Résolution stricte des politiques d'admission du catalogue Scheduler Love.

Les références proviennent des descripteurs Handler réels. Les valeurs sont
fournies par une configuration explicite ; ce module ne contient aucun défaut
opérationnel ni valeur de repli.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from context.scheduler_handler_admission_manifest_0287 import (
    SchedulerHandlerAdmissionPolicyRefs,
    load_scheduler_handler_admission_manifest,
)
from kernel.scheduler_task_admission import (
    SchedulerBudgetCharge,
    SchedulerResourceProfile,
    SchedulerResourceRequirement,
    SchedulerRetryPolicy,
)


class SchedulerHandlerAdmissionPolicyResolutionError(ValueError):
    """Les politiques fournies ne couvrent pas exactement le manifeste."""


@dataclass(frozen=True, slots=True)
class SchedulerResolvedHandlerAdmissionPolicy:
    """Politiques concrètes résolues pour une capacité Handler."""

    refs: SchedulerHandlerAdmissionPolicyRefs
    timeout_seconds: int
    retry_policy: SchedulerRetryPolicy
    resource_profile: SchedulerResourceProfile
    budget_charge: SchedulerBudgetCharge

    def __post_init__(self) -> None:
        if not isinstance(self.refs, SchedulerHandlerAdmissionPolicyRefs):
            raise TypeError("refs doit être SchedulerHandlerAdmissionPolicyRefs")
        _require_positive_integer("timeout_seconds", self.timeout_seconds)
        if not isinstance(self.retry_policy, SchedulerRetryPolicy):
            raise TypeError("retry_policy doit être SchedulerRetryPolicy")
        if self.retry_policy.policy_ref != self.refs.retry_policy_ref:
            raise SchedulerHandlerAdmissionPolicyResolutionError(
                "retry_policy ne correspond pas à la référence du handler"
            )
        if not isinstance(self.resource_profile, SchedulerResourceProfile):
            raise TypeError("resource_profile doit être SchedulerResourceProfile")
        if self.resource_profile.profile_ref != self.refs.resource_profile_ref:
            raise SchedulerHandlerAdmissionPolicyResolutionError(
                "resource_profile ne correspond pas à la référence du handler"
            )
        if not isinstance(self.budget_charge, SchedulerBudgetCharge):
            raise TypeError("budget_charge doit être SchedulerBudgetCharge")


_HANDLER_FIELDS = frozenset(
    {
        "timeout_policy_ref",
        "timeout_seconds",
        "retry_policy_ref",
        "retry_base_delay_seconds",
        "retry_multiplier",
        "retry_max_delay_seconds",
        "resource_profile_ref",
        "budget_scheduler_steps",
        "budget_specialist_visits",
    }
)


def resolve_scheduler_handler_admission_policies(
    *,
    handler_settings: Mapping[str, Mapping[str, object]],
    resource_profile_settings: Mapping[
        str, Mapping[str, Mapping[str, object]]
    ],
) -> Mapping[str, SchedulerResolvedHandlerAdmissionPolicy]:
    """Résout exactement dix handlers et neuf profils depuis des mappings explicites.

    handler_settings est indexé par handler_ref. Chaque entrée porte les
    paramètres timeout/retry, la référence du profil et la charge budgétaire.
    resource_profile_settings est indexé par resource_profile_ref puis par
    resource_ref ; les profils partagés ne sont déclarés qu'une seule fois.
    """
    if not isinstance(handler_settings, Mapping):
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            "handler_settings doit être un mapping"
        )
    if not isinstance(resource_profile_settings, Mapping):
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            "resource_profile_settings doit être un mapping"
        )

    manifest = load_scheduler_handler_admission_manifest()
    handler_refs = {entry.handler_ref for entry in manifest}
    profile_refs = {entry.resource_profile_ref for entry in manifest}
    _require_exact_keys(
        "handlers",
        handler_settings,
        handler_refs,
        expected_count=10,
    )
    _require_exact_keys(
        "resource_profiles",
        resource_profile_settings,
        profile_refs,
        expected_count=9,
    )

    profiles: dict[str, SchedulerResourceProfile] = {}
    for profile_ref, settings in resource_profile_settings.items():
        try:
            profiles[profile_ref] = _resolve_resource_profile(
                profile_ref,
                settings,
            )
        except (TypeError, ValueError, OverflowError) as exc:
            if isinstance(exc, SchedulerHandlerAdmissionPolicyResolutionError):
                raise
            raise SchedulerHandlerAdmissionPolicyResolutionError(
                f"profil invalide {profile_ref}: {exc}"
            ) from exc
    resolved: dict[str, SchedulerResolvedHandlerAdmissionPolicy] = {}
    for refs in manifest:
        settings = handler_settings[refs.handler_ref]
        _require_exact_fields(
            f"handler {refs.handler_ref}",
            settings,
            _HANDLER_FIELDS,
        )
        timeout_ref = _required_string(settings, "timeout_policy_ref")
        retry_ref = _required_string(settings, "retry_policy_ref")
        profile_ref = _required_string(settings, "resource_profile_ref")
        if timeout_ref != refs.timeout_policy_ref:
            raise SchedulerHandlerAdmissionPolicyResolutionError(
                f"timeout_policy_ref diverge pour {refs.handler_ref}"
            )
        if retry_ref != refs.retry_policy_ref:
            raise SchedulerHandlerAdmissionPolicyResolutionError(
                f"retry_policy_ref diverge pour {refs.handler_ref}"
            )
        if profile_ref != refs.resource_profile_ref:
            raise SchedulerHandlerAdmissionPolicyResolutionError(
                f"resource_profile_ref diverge pour {refs.handler_ref}"
            )

        try:
            retry_policy = SchedulerRetryPolicy(
                policy_ref=retry_ref,
                base_delay_seconds=_integer(
                    settings, "retry_base_delay_seconds", minimum=0
                ),
                multiplier=_integer(settings, "retry_multiplier", minimum=1),
                max_delay_seconds=_integer(
                    settings, "retry_max_delay_seconds", minimum=0
                ),
            )
            budget_charge = SchedulerBudgetCharge(
                scheduler_steps=_integer(
                    settings, "budget_scheduler_steps", minimum=1
                ),
                specialist_visits=_integer(
                    settings, "budget_specialist_visits", minimum=0
                ),
            )
            resolved[refs.handler_ref] = SchedulerResolvedHandlerAdmissionPolicy(
                refs=refs,
                timeout_seconds=_integer(settings, "timeout_seconds", minimum=1),
                retry_policy=retry_policy,
                resource_profile=profiles[profile_ref],
                budget_charge=budget_charge,
            )
        except (TypeError, ValueError, OverflowError) as exc:
            if isinstance(exc, SchedulerHandlerAdmissionPolicyResolutionError):
                raise
            raise SchedulerHandlerAdmissionPolicyResolutionError(
                f"politique invalide pour {refs.handler_ref}: {exc}"
            ) from exc

    return MappingProxyType(resolved)


def _resolve_resource_profile(
    profile_ref: str,
    settings: Mapping[str, Mapping[str, object]],
) -> SchedulerResourceProfile:
    if not isinstance(settings, Mapping):
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{profile_ref} doit contenir un mapping de ressources"
        )
    requirements: list[SchedulerResourceRequirement] = []
    for resource_ref, values in settings.items():
        _require_exact_fields(
            f"ressource {resource_ref} du profil {profile_ref}",
            values,
            frozenset({"amount", "exclusive"}),
        )
        requirements.append(
            SchedulerResourceRequirement(
                resource_ref=resource_ref,
                amount=_integer(values, "amount", minimum=1),
                exclusive=_boolean(values, "exclusive"),
            )
        )
    return SchedulerResourceProfile(
        profile_ref=profile_ref,
        requirements=tuple(requirements),
    )


def _require_exact_keys(
    name: str,
    value: Mapping[str, object],
    expected: set[str],
    *,
    expected_count: int,
) -> None:
    if any(not isinstance(key, str) for key in value):
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name} contient une clé non textuelle"
        )
    actual = set(value)
    if len(actual) != expected_count or actual != expected:
        missing = sorted(expected - actual)
        unexpected = sorted(actual - expected)
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name} incomplets ou inattendus; manquants={missing}, "
            f"inconnus={unexpected}"
        )


def _require_exact_fields(
    name: str,
    value: Mapping[str, object],
    expected: frozenset[str],
) -> None:
    if not isinstance(value, Mapping):
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name} doit être un mapping"
        )
    if any(not isinstance(key, str) for key in value):
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name} contient un champ non textuel"
        )
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        unexpected = sorted(actual - expected)
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name}: champs manquants={missing}, inconnus={unexpected}"
        )


def _required_string(settings: Mapping[str, object], name: str) -> str:
    value = settings[name]
    if not isinstance(value, str) or not value.strip():
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name} doit être une chaîne non vide"
        )
    return value.strip()


def _integer(
    settings: Mapping[str, object],
    name: str,
    *,
    minimum: int,
) -> int:
    value = settings[name]
    if isinstance(value, bool):
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name} doit être un entier"
        )
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value.strip().isdigit():
        parsed = int(value.strip())
    else:
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name} doit être un entier"
        )
    if parsed < minimum:
        raise SchedulerHandlerAdmissionPolicyResolutionError(
            f"{name} doit être supérieur ou égal à {minimum}"
        )
    return parsed


def _boolean(settings: Mapping[str, object], name: str) -> bool:
    value = settings[name]
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized == "true":
            return True
        if normalized == "false":
            return False
    raise SchedulerHandlerAdmissionPolicyResolutionError(
        f"{name} doit être explicitement true ou false"
    )


def _require_positive_integer(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise TypeError(f"{name} doit être un entier strictement positif")


__all__ = (
    "SchedulerHandlerAdmissionPolicyResolutionError",
    "SchedulerResolvedHandlerAdmissionPolicy",
    "resolve_scheduler_handler_admission_policies",
)
