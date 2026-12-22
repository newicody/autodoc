"""Manifeste vérifiable des politiques déclarées par les handlers Love.

Le manifeste ne définit aucune valeur runtime de timeout, retry, ressource ou
budget. Il expose les descripteurs réellement déclarés par les dix handlers
afin que les audits et la future configuration puissent détecter toute dérive.
"""

from __future__ import annotations

from dataclasses import dataclass

from context.github_research_love_grouped_publication_closure_0287 import (
    GitHubResearchLovePreparePublicationHandler,
    GitHubResearchLovePublishRemoteAndCloseHandler,
    GitHubResearchLoveVerifyClosedCycleHandler,
)
from context.github_research_love_grouped_recall_synthesis_deliverable_0287 import (
    GitHubResearchLoveBuildFinalDeliverableHandler,
    GitHubResearchLoveRecallTwoAnalysesHandler,
    GitHubResearchLoveSynthesizeLiaisonHandler,
)
from context.github_research_love_grouped_specialist_pipeline_0287 import (
    GitHubResearchLoveExecuteFirstSpecialistHandler,
    GitHubResearchLoveExecuteSecondSpecialistHandler,
    GitHubResearchLovePersistProjectPairHandler,
)
from context.github_research_love_scheduler_bootstrap_0287 import (
    GitHubResearchLovePrepareFirstVisitHandler,
)
from kernel.scheduler_handler_contract import HandlerDescriptor


class SchedulerHandlerAdmissionManifestError(ValueError):
    """Le catalogue statique de politiques handler est incomplet ou incohérent."""


HANDLER_TYPES = (
    GitHubResearchLovePrepareFirstVisitHandler,
    GitHubResearchLoveExecuteFirstSpecialistHandler,
    GitHubResearchLoveExecuteSecondSpecialistHandler,
    GitHubResearchLovePersistProjectPairHandler,
    GitHubResearchLoveRecallTwoAnalysesHandler,
    GitHubResearchLoveSynthesizeLiaisonHandler,
    GitHubResearchLoveBuildFinalDeliverableHandler,
    GitHubResearchLovePreparePublicationHandler,
    GitHubResearchLovePublishRemoteAndCloseHandler,
    GitHubResearchLoveVerifyClosedCycleHandler,
)


@dataclass(frozen=True, slots=True)
class SchedulerHandlerAdmissionPolicyRefs:
    """Références déclarées d'un handler, sans paramètres d'exécution inventés."""

    handler_ref: str
    timeout_policy_ref: str
    retry_policy_ref: str
    resource_profile_ref: str


def load_scheduler_handler_admission_manifest() -> tuple[
    SchedulerHandlerAdmissionPolicyRefs, ...
]:
    """Lit les dix descripteurs concrets et vérifie leur couverture structurelle."""
    entries: list[SchedulerHandlerAdmissionPolicyRefs] = []
    for handler_type in HANDLER_TYPES:
        descriptor: HandlerDescriptor = handler_type.descriptor()
        policy = descriptor.execution_policy
        values = (
            descriptor.handler_ref,
            policy.timeout_policy_ref,
            policy.retry_policy_ref,
            policy.resource_profile_ref,
        )
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise SchedulerHandlerAdmissionManifestError(
                f"politique d'admission incomplète pour {descriptor.handler_ref}"
            )
        entries.append(SchedulerHandlerAdmissionPolicyRefs(*values))

    handler_refs = tuple(entry.handler_ref for entry in entries)
    if len(set(handler_refs)) != 10:
        raise SchedulerHandlerAdmissionManifestError(
            "les dix handlers doivent avoir des références distinctes"
        )
    timeout_refs = {entry.timeout_policy_ref for entry in entries}
    retry_refs = {entry.retry_policy_ref for entry in entries}
    resource_refs = {entry.resource_profile_ref for entry in entries}
    if len(timeout_refs) != 10 or len(retry_refs) != 10 or len(resource_refs) != 9:
        raise SchedulerHandlerAdmissionManifestError(
            "la cardinalité des politiques doit être 10 timeout, 10 retry et 9 profils"
        )
    if any(not ref.startswith("timeout-policy:") for ref in timeout_refs):
        raise SchedulerHandlerAdmissionManifestError("référence timeout invalide")
    if any(not ref.startswith("retry-policy:") for ref in retry_refs):
        raise SchedulerHandlerAdmissionManifestError("référence retry invalide")
    if any(not ref.startswith("resource-profile:") for ref in resource_refs):
        raise SchedulerHandlerAdmissionManifestError("référence de profil invalide")
    return tuple(entries)


__all__ = (
    "HANDLER_TYPES",
    "SchedulerHandlerAdmissionManifestError",
    "SchedulerHandlerAdmissionPolicyRefs",
    "load_scheduler_handler_admission_manifest",
)
