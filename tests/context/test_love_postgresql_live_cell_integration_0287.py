"""Opt-in live PostgreSQL cellular integration test.

Set AUTODOC_RUN_POSTGRESQL_INTEGRATION=1 to use the protected installed
runtime configuration and the locally running PostgreSQL service. The test
writes and reads a deterministic, idempotent CAS artifact and the complete
project/campaign/experiment hierarchy through canonical Scheduler B.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
from collections.abc import Mapping

import pytest

from context.application_configuration_0293 import (
    load_application_configuration,
)
from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
    build_specialist_memory_qdrant_component,
)
from context.context_revision_sql_authority_0287 import (
    CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
    ContextArtifactDescriptor,
)
from context.correlated_research_work_package_0287 import (
    ORIENTATION_WORK_PACKAGE_SCHEMA,
    build_copilot_orientation_source_proposal_ref,
    build_copilot_source_proposal_ref,
)
from context.git_exchange_artifact_watcher import (
    GitExchangeCopilotOrientationArtifactContext,
)
from context.git_exchange_component_0289 import GitExchangeComponent
from context.git_exchange_server_plan_project_cellular_intake_0289 import (
    SOURCE_ISSUE_SNAPSHOT_SCHEMA,
)
from context.github_research_love_intake_persistence_0287 import (
    SUBJECT_CONTENT_SCHEMA,
    build_github_research_love_intake_bundle,
    load_github_research_love_intake_cellular,
    persist_github_research_love_intake_cellular,
)
from context.love_manual_runtime_configuration_0287 import (
    ManualInstalledRuntimeSettings,
)
from context.love_postgresql_authority_binding_0287 import (
    open_love_postgresql_authority,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from context.research_hierarchy_durable_0287 import (
    load_research_campaign_cellular,
    load_research_experiment_cellular,
    persist_research_campaign_cellular,
    persist_research_experiment_cellular,
)
from context.research_project_durable_snapshot_0287 import (
    ResearchProjectSnapshot,
    load_research_project_snapshot_cellular,
    persist_research_project_snapshot_cellular,
)
from context.research_scientist_durable_0287 import (
    load_research_scientist_cellular,
    load_research_scientist_experience_cellular,
    load_research_scientist_history_cellular,
    persist_research_scientist_cellular,
    persist_research_scientist_experience_cellular,
)
from context.research_scientist_qualification_durable_0287 import (
    load_research_scientist_qualification_history_cellular,
    persist_research_scientist_qualification_assessment_cellular,
    persist_research_scientist_qualification_request_cellular,
)
from context.sdf_intake_invocation_persistence_0301 import (
    load_sdf_intake_invocation_cellular,
)
from context.sdf_research_specialist_component_0301 import (
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
    SDFResearchSpecialistComponent,
)
from context.specialist_e5_component import SPECIALIST_SDF_E5_COMPONENT_REF
from context.specialist_memory_qdrant_component import (
    SPECIALIST_MEMORY_QDRANT_COMPONENT_REF,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_PLAN_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
)
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.git_artifact_exchange import (
    LINEAGE_PROOF_SCHEMA,
    build_git_exchange_artifact,
    build_git_exchange_artifact_v2,
)
from contracts.lifecycle import ComponentState
from contracts.research_hierarchy import (
    ResearchCampaign,
    ResearchExperiment,
    ResearchHierarchyRelation,
)
from contracts.research_scientist import (
    ResearchScientist,
    ResearchScientistExperience,
    ScientistExperienceOutcome,
)
from contracts.research_scientist_qualification import (
    ResearchScientistQualificationAssessment,
    ResearchScientistQualificationRequest,
    ScientistQualificationDecision,
)
from contracts.sdf_specialist import (
    SDF_CANDIDATE_SCHEMA,
    SDF_SEARCH_BUDGET_SCHEMA,
    SDFPlanCandidate,
    SDFSearchBudget,
)
from contracts.sdf_specialist_recovery import (
    build_sdf_run_identity,
    build_sdf_search_checkpoint,
)
from contracts.specialist_e5_profile import (
    E5EmbeddingSpace,
    SpecialistE5Profile,
)
from contracts.specialist_memory_space import SpecialistMemorySpace
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.lifecycle import LifecycleManager
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy
from runtime.component_proxy_base import ComponentCellAccess
from tools.run_autodoc_copilot_orientation import build_orientation_envelope

pytestmark = pytest.mark.skipif(
    os.environ.get("AUTODOC_RUN_POSTGRESQL_INTEGRATION") != "1",
    reason="set AUTODOC_RUN_POSTGRESQL_INTEGRATION=1 for the live PostgreSQL test",
)


def _installed_runtime_settings() -> ManualInstalledRuntimeSettings:
    """Load the canonical five-file application configuration for live tests."""
    return load_application_configuration().manual_runtime_settings


class _LiveCellRequester(Component):
    name = "component:postgresql-live-integration-requester"

    def __init__(self, specialist_ref: str | None = None) -> None:
        self.cell_access = None
        if specialist_ref is not None:
            self.specialist_ref = specialist_ref

    def bind_cell_access(self, access) -> None:
        self.cell_access = access

    async def context(self) -> dict[str, object]:
        return {"status": "ready"}

    async def tick(self):
        while True:
            await asyncio.sleep(60)
            yield Event(EventType.TICK, source=self.name)


@pytest.mark.asyncio
async def test_live_postgresql_read_and_cas_memfd_roundtrip() -> None:
    settings = _installed_runtime_settings()
    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    lifecycle = LifecycleManager()
    lifecycle.register_handlers(dispatcher)
    scheduler = Scheduler(
        PriorityQueue(),
        dispatcher,
        bus,
        registry,
        context_interval=60.0,
    )
    requester_component = _LiveCellRequester()
    requester = ComponentProxy(requester_component, scheduler)
    postgres_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    postgres = ComponentProxy(postgres_component, scheduler)
    registry.register(requester.name, requester)
    registry.register(postgres.name, postgres)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await requester.start()
        await postgres.start()
        client = PostgreSqlCellClient(requester_component.cell_access)

        revision_result = await client.execute(
            "context.revision.get",
            {"revision_ref": settings.base_revision_ref},
        )
        revision = revision_result.get("revision")
        assert isinstance(revision, dict)
        assert revision.get("revision_ref") == settings.base_revision_ref

        bundle = await client.execute(
            "context.revision.bundle.read",
            {"revision_ref": settings.base_revision_ref},
        )
        assert isinstance(bundle, dict)
        assert bundle

        # A fixed identity plus fixed bytes makes reruns safe: the SQL
        # descriptor write is idempotent and the CAS object is content-addressed.
        artifact_bytes = (
            b"Autodoc live PostgreSQL/CAS integration payload v1\n"
            b"Transport: EventBus JSON envelope + raw memfd block\n"
        )
        artifact_digest = "sha256:" + hashlib.sha256(artifact_bytes).hexdigest()
        artifact_ref = "artifact:postgresql-live-cas-integration-v1"
        content_schema = "missipy.integration.artifact_payload.v1"
        input_handle = requester_component.cell_access.data_blocks.create(
            artifact_bytes,
            content_schema=content_schema,
            zone="postgresql-integration-input",
        )
        try:
            put_result = await client.execute(
                "context.artifact.put",
                {
                    "schema": "missipy.context.artifact_descriptor.v1",
                    "artifact_ref": artifact_ref,
                    "content_schema_ref": content_schema,
                    "content_digest": artifact_digest,
                    "storage_ref": "cas:" + artifact_digest,
                    "media_type": "application/octet-stream",
                    "byte_count": len(artifact_bytes),
                    "created_at": "2026-12-15T00:00:00Z",
                    "metadata": {
                        "purpose": "live-postgresql-cas-integration",
                        "test_version": 1,
                    },
                    "input_handle_id": input_handle.handle_id,
                },
                data_handles=(input_handle,),
            )
            assert put_result.get("entity_ref") == artifact_ref
        finally:
            requester_component.cell_access.data_blocks.release(
                input_handle.handle_id
            )

        artifact_result = await client.execute(
            "context.artifact.get",
            {"artifact_ref": artifact_ref},
        )
        artifact = artifact_result.get("artifact")
        assert isinstance(artifact, dict)
        handle = artifact_result["artifact_data_handle"]
        try:
            chunks = client.iter_artifact_chunks(handle["handle_id"])
            digest = hashlib.sha256()
            byte_count = 0
            recovered = bytearray()
            for chunk in chunks:
                digest.update(chunk)
                byte_count += len(chunk)
                recovered.extend(chunk)
            assert bytes(recovered) == artifact_bytes
            assert byte_count == artifact["byte_count"] == len(artifact_bytes)
            assert "sha256:" + digest.hexdigest() == artifact["content_digest"]
            assert artifact["artifact_ref"] == artifact_ref
        finally:
            client.release_artifact(handle["handle_id"])
    finally:
        await requester.stop()
        await postgres.stop()
        await scheduler.shutdown()
        await scheduler_task
        bus.close()



@pytest.mark.asyncio
async def test_live_project_campaign_experiment_via_openrc_scheduler_b() -> None:
    """Persist the complete research hierarchy through the canonical Scheduler B."""
    application_configuration = load_application_configuration()
    settings = application_configuration.manual_runtime_settings
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        application_configuration=application_configuration,
    )
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running
        postgresql_proxy = scheduler.registry.get(
            "component:love-postgresql-authority"
        )
        assert postgresql_proxy is not None
        for _ in range(500):
            if postgresql_proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
                ComponentState.ERROR,
            }:
                break
            await asyncio.sleep(0.01)
        assert postgresql_proxy.state in {
            ComponentState.STARTED,
            ComponentState.RUNNING,
        }, f"PostgreSQL component did not start: {postgresql_proxy.last_error!r}"
        client = PostgreSqlCellClient(scheduler)

        snapshot = ResearchProjectSnapshot(
            repository="newicody/autodoc",
            root_issue_ref="github-frame:newicody/autodoc/issues/999999",
            project_id=None,
            cycle_ref=None,
            cycle_ordinal=1,
            initial_artifact_ref=(
                "git-artifact:newicody/autodoc:"
                "autodoc/exchanges/issues/999999/cycles/1/copilot-initial.json"
            ),
            initial_artifact_digest="a" * 64,
            copilot_artifact_ref=(
                "git-artifact:newicody/autodoc:"
                "autodoc/exchanges/issues/999999/cycles/1/copilot-server-plan.json"
            ),
            copilot_response_digest="b" * 64,
            source_revision="git-commit:" + "c" * 40,
            created_at="2026-12-15T00:00:00Z",
            approval_state="proposed",
            proposal={
                "purpose": "live-project-campaign-experiment-integration",
                # Keep the durable PostgreSQL fixture immutable across runs;
                # a new fixture version gets a new content-addressed snapshot.
                "version": 2,
            },
        )
        project_receipt = await persist_research_project_snapshot_cellular(
            snapshot,
            postgresql_client=client,
        )
        project_replay = await persist_research_project_snapshot_cellular(
            snapshot,
            postgresql_client=client,
        )
        assert project_replay.idempotent_replay
        assert await load_research_project_snapshot_cellular(
            project_receipt.snapshot_ref,
            postgresql_client=client,
        ) == snapshot

        campaign = ResearchCampaign(
            campaign_ref="research-campaign:postgresql-live-hierarchy-v1",
            project_ref=project_receipt.project_ref,
            title="PostgreSQL live hierarchy integration",
            objective="Verify the project-to-experiment durable lineage.",
            protocol_ref="research-protocol:postgresql-live-hierarchy-v1",
            created_at="2026-12-15T00:01:00Z",
        )
        campaign_relation = ResearchHierarchyRelation(
            relation_ref="context-relation:postgresql-live-project-campaign-v2",
            source_ref=project_receipt.project_ref,
            target_ref=campaign.campaign_ref,
            relation_kind="project_contains_campaign",
        )
        campaign_receipt = await persist_research_campaign_cellular(
            campaign,
            parent_revision_ref=project_receipt.revision_ref,
            relation=campaign_relation,
            postgresql_client=client,
        )
        campaign_replay = await persist_research_campaign_cellular(
            campaign,
            parent_revision_ref=project_receipt.revision_ref,
            relation=campaign_relation,
            postgresql_client=client,
        )
        assert campaign_replay.idempotent_replay
        loaded_campaign, loaded_campaign_revision = (
            await load_research_campaign_cellular(
                campaign.campaign_ref,
                relation_ref=campaign_relation.relation_ref,
                postgresql_client=client,
            )
        )
        assert loaded_campaign == campaign
        assert loaded_campaign_revision == campaign_receipt.revision_ref

        experiment = ResearchExperiment(
            experiment_ref="research-experiment:postgresql-live-hierarchy-v1",
            campaign_ref=campaign.campaign_ref,
            title="Project campaign experiment roundtrip",
            research_question="Does the live SQL hierarchy preserve all parent links?",
            protocol_ref="research-protocol:postgresql-live-hierarchy-v1",
            context_digest="d" * 64,
            created_at="2026-12-15T00:02:00Z",
        )
        experiment_relation = ResearchHierarchyRelation(
            relation_ref="context-relation:postgresql-live-campaign-experiment-v2",
            source_ref=campaign.campaign_ref,
            target_ref=experiment.experiment_ref,
            relation_kind="campaign_contains_experiment",
        )
        experiment_receipt = await persist_research_experiment_cellular(
            experiment,
            parent_revision_ref=campaign_receipt.revision_ref,
            relation=experiment_relation,
            postgresql_client=client,
        )
        experiment_replay = await persist_research_experiment_cellular(
            experiment,
            parent_revision_ref=campaign_receipt.revision_ref,
            relation=experiment_relation,
            postgresql_client=client,
        )
        assert experiment_replay.idempotent_replay
        loaded_experiment, loaded_experiment_revision = (
            await load_research_experiment_cellular(
                experiment.experiment_ref,
                relation_ref=experiment_relation.relation_ref,
                postgresql_client=client,
            )
        )
        assert loaded_experiment == experiment
        assert loaded_experiment_revision == experiment_receipt.revision_ref

        assert project_receipt.revision_ref != campaign_receipt.revision_ref
        assert campaign_receipt.revision_ref != experiment_receipt.revision_ref

        scientist = ResearchScientist(
            scientist_ref="research-scientist:postgresql-live-portable-v1",
            display_name="Live portable scientist",
            created_at="2026-12-15T00:03:00Z",
        )
        scientist_receipt = await persist_research_scientist_cellular(
            scientist, postgresql_client=client
        )
        scientist_replay = await persist_research_scientist_cellular(
            scientist, postgresql_client=client
        )
        assert scientist_replay.idempotent_replay
        loaded_scientist, loaded_scientist_revision = (
            await load_research_scientist_cellular(
                scientist.scientist_ref, postgresql_client=client
            )
        )
        assert loaded_scientist == scientist
        assert loaded_scientist_revision == scientist_receipt.revision_ref

        scientist_experience = ResearchScientistExperience(
            experience_ref="scientist-experience:postgresql-live-lab-b-v1",
            scientist_ref=scientist.scientist_ref,
            summary="The specialist reused knowledge acquired in another laboratory.",
            outcome=ScientistExperienceOutcome.PARTIAL,
            recorded_at="2026-12-15T00:04:00Z",
            originating_laboratory_ref="laboratory:postgresql-live-lab-b",
            project_ref=project_receipt.project_ref,
            experiment_ref=experiment.experiment_ref,
            task_ref="scheduler-task:postgresql-live-scientist-v1",
            method_refs=("research-method:live-validation",),
            evidence_refs=("research-experiment:postgresql-live-hierarchy-v1",),
        )
        scientist_experience_receipt = (
            await persist_research_scientist_experience_cellular(
                scientist_experience,
                parent_revision_ref=scientist_receipt.revision_ref,
                postgresql_client=client,
            )
        )
        loaded_experience, loaded_experience_revision = (
            await load_research_scientist_experience_cellular(
                scientist_experience.experience_ref,
                scientist_ref=scientist.scientist_ref,
                postgresql_client=client,
            )
        )
        assert loaded_experience == scientist_experience
        assert loaded_experience_revision == scientist_experience_receipt.revision_ref

        scientist_history = await load_research_scientist_history_cellular(
            scientist.scientist_ref, postgresql_client=client
        )
        assert scientist_history.scientist == scientist
        assert scientist_experience in scientist_history.records
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)


@pytest.mark.asyncio
async def test_live_scientist_qualification_history_via_openrc_scheduler_b() -> None:
    """Persist and reload task-scoped qualification history through Scheduler B."""
    application_configuration = load_application_configuration()
    settings = application_configuration.manual_runtime_settings
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        application_configuration=application_configuration,
    )
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running
        postgresql_proxy = scheduler.registry.get(
            "component:love-postgresql-authority"
        )
        assert postgresql_proxy is not None
        for _ in range(500):
            if postgresql_proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
                ComponentState.ERROR,
            }:
                break
            await asyncio.sleep(0.01)
        assert postgresql_proxy.state in {
            ComponentState.STARTED,
            ComponentState.RUNNING,
        }, f"PostgreSQL component did not start: {postgresql_proxy.last_error!r}"
        client = PostgreSqlCellClient(scheduler)

        request = ResearchScientistQualificationRequest(
            qualification_ref="scientist-qualification:postgresql-live-lab-a-task-v1",
            scientist_ref="research-scientist:postgresql-live-portable-v1",
            laboratory_ref="laboratory:postgresql-live-lab-a",
            task_ref="scheduler-task:postgresql-live-qualification-v1",
            component_capability_ref="component-capability:solver-run",
            context_revision_ref=settings.base_revision_ref,
            context_digest_sha256="d" * 64,
            laboratory_context_digest_sha256="e" * 64,
            required_operations=("solver.configure", "solver.execute"),
            evidence_refs=("scientist-experience:postgresql-live-lab-b-v1",),
            policy_ref="qualification-policy:postgresql-live-v1",
            requested_at="2026-12-15T00:05:00Z",
        )
        first = await persist_research_scientist_qualification_request_cellular(
            request, postgresql_client=client
        )
        replay = await persist_research_scientist_qualification_request_cellular(
            request, postgresql_client=client
        )
        assert replay.idempotent_replay

        assessment = ResearchScientistQualificationAssessment(
            assessment_ref="scientist-qualification-assessment:postgresql-live-v1",
            qualification_ref=request.qualification_ref,
            decision=ScientistQualificationDecision.APPROVED,
            assessor_ref="research-assessor:postgresql-live-reviewer",
            evaluated_evidence_refs=request.evidence_refs,
            rationale="The scoped evidence satisfies the required operations.",
            assessed_at="2026-12-15T00:06:00Z",
            valid_until="2027-01-15T00:06:00Z",
        )
        receipt = await persist_research_scientist_qualification_assessment_cellular(
            assessment, postgresql_client=client
        )
        assessment_replay = (
            await persist_research_scientist_qualification_assessment_cellular(
                assessment, postgresql_client=client
            )
        )
        assert assessment_replay.idempotent_replay
        history = await load_research_scientist_qualification_history_cellular(
            request.qualification_ref, postgresql_client=client
        )
        assert history.request == request
        assert history.assessments == (assessment,)
        assert history.revision_refs == (first.revision_ref, receipt.revision_ref)
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)


@pytest.mark.asyncio
async def test_live_specialist_memory_space_and_e5_profiles_via_postgresql() -> None:
    """Persist and verify a personal space and its complete E5 profile via SQL."""
    application_configuration = load_application_configuration()
    settings = application_configuration.manual_runtime_settings
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        application_configuration=application_configuration,
    )
    writer_component = _LiveCellRequester(
        specialist_ref="specialist:postgresql-live-memory-owner"
    )
    writer_proxy = ComponentProxy(writer_component, scheduler)
    scheduler.registry.register(writer_proxy.name, writer_proxy)
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running
        postgresql_proxy = scheduler.registry.get(
            "component:love-postgresql-authority"
        )
        for _ in range(500):
            if postgresql_proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
                ComponentState.ERROR,
            }:
                break
            await asyncio.sleep(0.01)
        assert postgresql_proxy.state in {
            ComponentState.STARTED,
            ComponentState.RUNNING,
        }, f"PostgreSQL component did not start: {postgresql_proxy.last_error!r}"

        for _ in range(500):
            if writer_proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
                ComponentState.ERROR,
            }:
                break
            await asyncio.sleep(0.01)
        assert writer_proxy.state in {
            ComponentState.STARTED,
            ComponentState.RUNNING,
        }, f"memory writer component did not start: {writer_proxy.last_error!r}"
        client = PostgreSqlCellClient(writer_component.cell_access)
        profile = SpecialistE5Profile(
            profile_ref=(
                "specialist-e5-profile:postgresql-live-memory-methods-v1"
            ),
            specialist_ref="specialist:postgresql-live-memory-owner",
            instance_ref="e5-instance:postgresql-live-memory-methods-v1",
            memory_type="methods",
            embedding_space=E5EmbeddingSpace(
                embedding_space_ref=(
                    "embedding-space:postgresql-live-e5-small-v1"
                ),
                model_id="intfloat/multilingual-e5-small",
                model_revision="sha256:" + "a" * 64,
                tokenizer_id="intfloat/multilingual-e5-small",
                tokenizer_revision="sha256:" + "b" * 64,
                preprocessing_revision="missipy-e5-preprocess-v1",
                pooling="mean",
                dimension=384,
                normalized=True,
                query_prefix="query:",
                passage_prefix="passage:",
                max_sequence_length=128,
            ),
        )
        memory_space = SpecialistMemorySpace(
            memory_space_ref=(
                "specialist-memory-space:postgresql-live-personal-e5-v1"
            ),
            scope="personal",
            profile_refs=(profile.profile_ref,),
            owner_specialist_ref=profile.specialist_ref,
        )
        provenance_refs = (
            "research-work-package:postgresql-live-memory-space-v1",
            "evidence:postgresql-live-memory-space-definition-v1",
        )
        first = await client.put_specialist_memory_space(
            memory_space,
            (profile,),
            created_at="2026-12-20T12:00:00Z",
            provenance_refs=provenance_refs,
        )
        replay = await client.put_specialist_memory_space(
            memory_space,
            (profile,),
            created_at="2026-12-20T12:00:00Z",
            provenance_refs=provenance_refs,
        )
        restored = await client.get_specialist_memory_space(
            memory_space.memory_space_ref
        )

        assert replay == first
        assert restored is not None
        assert restored.memory_space == memory_space
        assert restored.profiles == (profile,)
        assert restored.provenance_refs == provenance_refs
        assert restored.revision.validation_status == "accepted"
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)


@pytest.mark.asyncio
async def test_live_git_exchange_intake_provisions_sdf_memory_via_scheduler_b(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run the actual Git Exchange orientation handoff through SDF and live SQL."""
    application_configuration = load_application_configuration()
    settings = application_configuration.manual_runtime_settings
    qdrant_enabled = os.environ.get("AUTODOC_RUN_QDRANT_INTEGRATION") == "1"
    qdrant_component = None
    if qdrant_enabled:
        runtime_settings = application_configuration.runtime_factory_settings
        if (
            runtime_settings.qdrant_search_allowed is not True
            or runtime_settings.qdrant_point_write_allowed is not True
        ):
            pytest.skip(
                "installed runtime does not enable both Qdrant search and point-write effects"
            )
        qdrant_component = build_specialist_memory_qdrant_component(
            application_configuration
        )
    repository = "newicody/projects"
    root_number = 987660
    source_number = 987661
    result_number = 987662
    root_ref = f"github-frame:{repository}/issues/{root_number}"
    source_ref = f"github-frame:{repository}/issues/{source_number}"
    result_ref = f"github-frame:{repository}/issues/{result_number}"
    issue_url = f"https://github.com/{repository}/issues/{source_number}"
    request_timestamp = "2026-12-23T00:00:00Z"
    issue_title = "Live SDF personal memory intake"
    issue_body = (
        "### Question ou objectif\nValider le handoff cellulaire Git Exchange vers SDF.\n\n"
        "### Résultat attendu\nUn intake bloqué sans admission, avec mémoire personnelle acceptée.\n\n"
        "### Paramètres et précisions\nContraintes :\n"
        "Hypothèses :\nÉléments à exclure :\nFormat attendu :\n\n"
        "### Niveau de contexte\nComplet"
    )
    request_digest = hashlib.sha256(
        (
            repository
            + str(source_number)
            + request_timestamp
            + issue_title
            + issue_body
        ).encode("utf-8")
    ).hexdigest()[:16]
    request_artifact_ref = (
        f"github-request:{repository}:{source_number}:{request_digest}"
    )
    authoritative_issue = {
        "number": source_number,
        "title": issue_title,
        "body": issue_body,
        "html_url": issue_url,
        "repository_url": f"https://api.github.com/repos/{repository}",
        "created_at": request_timestamp,
        "updated_at": request_timestamp,
    }

    initial = build_git_exchange_artifact(
        repository=repository,
        issue_number=source_number,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"objective": "Valider le handoff Git Exchange vers SDF."},
        created_at=request_timestamp,
    ).to_mapping()
    result_parent = {
        "parent_issue_ref": root_ref,
        "child_issue_ref": result_ref,
        "verification_endpoint": (
            f"/repos/{repository}/issues/{result_number}/parent"
        ),
        "observed_at": "2026-12-23T00:05:00Z",
    }
    lineage_proof = {
        "schema": LINEAGE_PROOF_SCHEMA,
        "verified_at": "2026-12-23T00:05:00Z",
        "source_ancestry": [{
            "parent_issue_ref": root_ref,
            "child_issue_ref": source_ref,
            "verification_endpoint": (
                f"/repos/{repository}/issues/{source_number}/parent"
            ),
            "observed_at": "2026-12-23T00:05:00Z",
        }],
        "result_parent": result_parent,
    }
    server_context = build_git_exchange_artifact_v2(
        repository=repository,
        root_issue_ref=root_ref,
        source_issue_ref=source_ref,
        result_issue_ref=result_ref,
        cycle_ordinal=1,
        role="server_context",
        payload={
            "schema": "missipy.github.server_context.v1",
            "request": {
                "initial_artifact_ref": initial["artifact_ref"],
                "initial_payload_digest": initial["payload_digest"],
                "request_artifact_ref": request_artifact_ref,
                "request_revision_timestamp": request_timestamp,
            },
            "server_issue_marker": "autodoc:server-result:987660987660987660987660",
            "server_issue_number": result_number,
            "server_issue_url": (
                f"https://github.com/{repository}/issues/{result_number}"
            ),
        },
        created_at="2026-12-23T00:05:00Z",
        lineage_proof=lineage_proof,
    ).to_mapping()
    orientation = {
        "problem_formulation": "Valider les frontières cellulaires et les autorités SQL.",
        "guiding_axis": "Conserver la demande humaine comme seule autorité.",
        "target_solution_form": "Un intake SDF traçable, bloqué avant admission.",
        "architecture_elements": ["Git Exchange", "Scheduler B", "SDF", "E5", "PostgreSQL"],
        "component_responsibilities": [
            "Git Exchange valide et transmet l'intake.",
            "SDF provisionne sa mémoire personnelle.",
            "Scheduler B conserve l'autorité d'admission.",
        ],
        "interaction_model": ["CELL_MESSAGE via ComponentProxy et EventBus."],
        "expected_deliverables": ["Readback SQL accepté des six profils E5."],
        "success_criteria": ["Le handoff est corrélé et aucune admission n'est accordée."],
        "laboratory_candidates": ["Aucun laboratoire n'est admis par ce test."],
        "specialist_roles": ["specialist:sdf"],
        "capability_requirements": ["sdf.semantic_memory.profile_identity"],
        "alternatives_and_tradeoffs": [],
        "open_questions": [],
    }
    orientation_artifact = build_orientation_envelope(
        server_context=server_context,
        orientation=orientation,
        created_at="2026-12-23T00:10:00Z",
    )
    orientation_context = GitExchangeCopilotOrientationArtifactContext(
        artifact=orientation_artifact,
        server_context=server_context,
        source_revision="git-commit:" + "d" * 40,
    )

    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        specialist_memory_qdrant_component=qdrant_component,
        application_configuration=application_configuration,
        git_exchange_repository=repository,
        git_exchange_branch="master",
        git_exchange_interval_seconds=3600.0,
        git_exchange_base_revision_ref=settings.base_revision_ref,
    )
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    postgresql_proxy = scheduler.registry.get(
        "component:love-postgresql-authority"
    )
    git_exchange_proxy = scheduler.registry.get("component:git-exchange")
    sdf_proxy = scheduler.registry.get(SDF_RESEARCH_SPECIALIST_COMPONENT_REF)
    e5_proxy = scheduler.registry.get(SPECIALIST_SDF_E5_COMPONENT_REF)
    qdrant_proxy = (
        scheduler.registry.get(SPECIALIST_MEMORY_QDRANT_COMPONENT_REF)
        if qdrant_enabled else None
    )
    git_exchange_component = git_exchange_proxy._real
    assert isinstance(git_exchange_component, GitExchangeComponent)

    async def skip_external_scan() -> None:
        return None

    # Install deterministic external GitHub fixtures before Scheduler B starts
    # the Git Exchange tick loop, so no unrelated repository scan is launched.
    monkeypatch.setattr(
        git_exchange_component.watcher,
        "scan_once",
        skip_external_scan,
    )
    monkeypatch.setattr(
        git_exchange_component,
        "project_v2_reconciler",
        None,
    )

    class _LiveLineageResolver:
        def resolve_issue_root(
            self,
            issue_number: int,
        ) -> tuple[int, tuple[int, ...]]:
            if issue_number == source_number:
                return root_number, (source_number, root_number)
            if issue_number == result_number:
                return root_number, (result_number, root_number)
            raise KeyError(issue_number)

    publisher = git_exchange_component.project_intake
    monkeypatch.setattr(
        publisher,
        "lineage_resolver",
        _LiveLineageResolver(),
    )
    monkeypatch.setattr(
        publisher,
        "issue_reader",
        lambda _endpoint: authoritative_issue,
    )
    service_task = asyncio.create_task(service.run(stop_event))

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running

        startup_proxies = (
            postgresql_proxy,
            git_exchange_proxy,
            sdf_proxy,
            e5_proxy,
            *((qdrant_proxy,) if qdrant_proxy is not None else ()),
        )
        for proxy in startup_proxies:
            for _ in range(500):
                if proxy.state in {
                    ComponentState.STARTED,
                    ComponentState.RUNNING,
                    ComponentState.ERROR,
                }:
                    break
                await asyncio.sleep(0.01)
            assert proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
            }, f"component did not start: {proxy.name} {proxy.last_error!r}"

        # This is the real GitExchangeComponent entry method. The external
        # GitHub reads are deterministic fixtures; all persistence, component
        # identity checks and GitExchange -> SDF -> E5/SQL messages remain live.
        await git_exchange_component._handle_copilot_orientation_artifact(
            orientation_context
        )

        invocation_receipt = publisher.last_sdf_invocation_receipt
        assert invocation_receipt is not None
        dispatch = invocation_receipt.get("dispatch_result")
        assert isinstance(dispatch, Mapping)
        assert dispatch["status"] in {"started", "blocked"}
        assert dispatch["readback_verified"] is True
        if dispatch["status"] == "blocked":
            assert isinstance(dispatch.get("reason"), str)
            assert dispatch["reason"]
            assert dispatch["analysis_started"] is False
        else:
            assert dispatch["analysis_started"] is True
        assert dispatch["scheduler_admission_granted"] is False

        love_receipt = publisher.last_love_intake_receipt
        assert isinstance(love_receipt, Mapping)
        assert love_receipt["readback_verified"] is True
        assert isinstance(love_receipt["revision_ref"], str)

        sdf_component = sdf_proxy._real
        assert isinstance(sdf_component, SDFResearchSpecialistComponent)
        sdf_context = await sdf_component.context()
        assert sdf_context["memory_space_provision_status"] == "accepted"
        memory_space_ref = sdf_context["memory_space_ref"]
        assert isinstance(memory_space_ref, str)
        snapshot = await PostgreSqlCellClient(
            ComponentCellAccess(sdf_proxy)
        ).get_specialist_memory_space(memory_space_ref)
        assert snapshot is not None
        assert snapshot.memory_space.owner_specialist_ref == "specialist:sdf"
        assert snapshot.memory_space.scope == "personal"
        assert snapshot.revision.validation_status == "accepted"
        assert snapshot.provenance_refs == snapshot.revision.evidence_refs
        provisioning_receipt = dispatch["memory_space_provisioning"]
        assert isinstance(provisioning_receipt, Mapping)
        assert tuple(provisioning_receipt["provenance_refs"]) == (
            snapshot.provenance_refs
        )

        # The memory-space identity is derived from the runtime E5 identity,
        # so later intakes reuse its immutable first-creation provenance.
        # Each later intake keeps its own provenance in the durable invocation
        # child revision instead of mutating the shared personal space.
        invocation_ref = invocation_receipt["invocation_ref"]
        invocation = await load_sdf_intake_invocation_cellular(
            PostgreSqlCellClient(ComponentCellAccess(sdf_proxy)),
            str(invocation_ref),
        )
        assert invocation.intake_ref == love_receipt["intake_ref"]
        assert invocation.intake_revision_ref == love_receipt["revision_ref"]
        assert invocation.authoritative_request_ref == request_artifact_ref
        assert invocation.authoritative_request_digest == hashlib.sha256(
            issue_body.encode("utf-8")
        ).hexdigest()
        assert invocation.subject_artifact_ref.startswith("artifact:")
        assert invocation.work_package_ref.startswith("research-work-package:")
        assert invocation.source_proposal_ref.startswith("copilot-proposal:")
        assert len(snapshot.provenance_refs) >= 1
        if provisioning_receipt["created"] is True:
            assert snapshot.provenance_refs == (
                invocation.intake_revision_ref,
                invocation.authoritative_request_ref,
                invocation.subject_artifact_ref,
                invocation.work_package_ref,
                invocation.source_proposal_ref,
            )
        else:
            assert provisioning_receipt["idempotent_readback"] is True

        assert len(snapshot.profiles) == 6
        assert tuple(profile.profile_ref for profile in snapshot.profiles) == (
            snapshot.memory_space.profile_refs
        )

        # The first SDF memory passage is the human-authoritative study objective.
        # Its text is committed and read back from PostgreSQL before real E5 passage
        # inference; Copilot orientation is kept out of the embedding input.
        problem_receipt = dispatch.get("problem_memory_passage")
        assert isinstance(problem_receipt, Mapping)
        assert problem_receipt["schema"] == (
            "missipy.sdf.specialist_memory_passage_receipt.v1"
        )
        assert problem_receipt["memory_type"] == "problems"
        assert problem_receipt["source_field"] == "study.objective"
        assert problem_receipt["source_authority"] == "human"
        assert problem_receipt["copilot_orientation_embedded"] is False
        assert problem_receipt["sql_readback_verified"] is True
        assert problem_receipt["qdrant_projection_performed"] is qdrant_enabled
        assert problem_receipt["qdrant_projection_verified"] is qdrant_enabled
        projection_receipt = problem_receipt["qdrant_projection"]
        assert isinstance(projection_receipt, Mapping)
        assert projection_receipt["status"] == (
            "active" if qdrant_enabled else "not_composed"
        )
        embedding_receipt = problem_receipt["embedding"]
        assert isinstance(embedding_receipt, Mapping)
        assert embedding_receipt["role"] == "passage"
        assert embedding_receipt["dimension"] == 384
        assert embedding_receipt["normalized"] is True

        sql_client = PostgreSqlCellClient(ComponentCellAccess(sdf_proxy))
        intake_snapshot = await load_github_research_love_intake_cellular(
            sql_client,
            invocation.work_package_ref,
        )
        passage_bundle = await sql_client.execute(
            "context.revision.bundle.read",
            {"revision_ref": problem_receipt["revision_ref"]},
        )
        passage_revision = passage_bundle.get("revision")
        passage_objects = passage_bundle.get("objects")
        assert isinstance(passage_revision, Mapping)
        assert passage_revision["validation_status"] == "accepted"
        assert passage_revision["parent_revision_refs"] == [
            invocation.intake_revision_ref
        ]
        passage_revision_metadata = passage_revision["metadata"]
        assert isinstance(passage_revision_metadata, Mapping)
        assert passage_revision_metadata["embedding_state"] == "completed"
        assert passage_revision_metadata["embedding_request_ref"] == (
            embedding_receipt["request_ref"]
        )
        assert passage_revision_metadata["embedding_ref"] == (
            embedding_receipt["embedding_ref"]
        )
        assert passage_revision_metadata["embedding_vector_digest"] == (
            embedding_receipt["vector_digest"]
        )
        assert str(embedding_receipt["vector_digest"]).startswith("sha256:")
        assert passage_revision_metadata["tokenizer_truncation"] == "longest_first"
        assert passage_revision_metadata["embedding_role"] == "passage"
        assert passage_revision_metadata["embedding_space_ref"] == (
            embedding_receipt["embedding_space_ref"]
        )
        assert passage_revision_metadata["dimension"] == 384
        assert passage_revision_metadata["normalized"] is True
        assert isinstance(passage_objects, list)
        passage_projections = passage_bundle.get("projections")
        assert isinstance(passage_projections, list)
        if qdrant_enabled:
            assert projection_receipt["sql_readback_verified"] is True
            assert projection_receipt["collection_name"]
            assert projection_receipt["point_id"]
            assert len(passage_projections) == 1
            projection_metadata = passage_projections[0]
            assert isinstance(projection_metadata, Mapping)
            assert projection_metadata["projection_ref"] == (
                projection_receipt["projection_ref"]
            )
            assert projection_metadata["point_id"] == projection_receipt["point_id"]
            assert projection_metadata["projection_state"] == "active"
            assert projection_metadata["source_content_digest"] == (
                problem_receipt["content_digest"]
            )
            assert projection_metadata["embedding_profile_ref"] == (
                embedding_receipt["profile_ref"]
            )
            assert projection_metadata["dimension"] == 384
            assert projection_metadata["normalized"] is True
            assert projection_metadata["vector_values_stored"] is False
            assert "vector" not in projection_metadata
        else:
            assert passage_projections == []
        matching_passages = [
            item for item in passage_objects
            if isinstance(item, Mapping)
            and item.get("object_ref") == problem_receipt["passage_ref"]
        ]
        assert len(matching_passages) == 1
        passage_object = matching_passages[0]
        assert passage_object["body"] == intake_snapshot.study["objective"]
        passage_metadata = passage_object["metadata"]
        assert isinstance(passage_metadata, Mapping)
        assert passage_metadata["memory_type"] == "problems"
        assert passage_metadata["memory_profile_ref"] == embedding_receipt["profile_ref"]
        assert passage_metadata["source_field"] == "study.objective"
        assert passage_metadata["source_authority"] == "human"
        assert passage_metadata["copilot_orientation_embedded"] is False
        assert orientation["problem_formulation"] not in passage_object["body"]
        assert problem_receipt["content_digest"] == passage_object["content_digest"]

        sdf_context = await sdf_component.context()
        if qdrant_enabled:
            assert qdrant_proxy is not None
            qdrant_context = await qdrant_proxy._real.context()
            assert qdrant_context["status"] == "ready"
            assert "projection" in qdrant_context["requested_operations"]
            assert "recall" in qdrant_context["requested_operations"]
            query_suffix = hashlib.sha256(
                str(invocation_ref).encode("utf-8")
            ).hexdigest()[:20]
            query_ref = f"qdrant-query:sdf-live-{query_suffix}"
            query_request_ref = f"embedding-request:sdf-recall-{query_suffix}"
            recall = await sdf_component.recall_specialist_memory_passages(
                memory_space_ref=memory_space_ref,
                profile_ref=str(embedding_receipt["profile_ref"]),
                query_ref=query_ref,
                request_ref=query_request_ref,
                text=str(intake_snapshot.study["objective"]),
                limit=8,
            )
            assert recall["sql_rehydrated"] is True
            assert recall["qdrant_authoritative_content_included"] is False
            assert any(
                item["source_ref"] == problem_receipt["passage_ref"]
                and item["body"] == intake_snapshot.study["objective"]
                for item in recall["results"]
            )
            assert recall["candidate_count"] >= len(recall["results"])
            assert sdf_context["qdrant_memory_enabled"] is True
        else:
            assert sdf_context["problem_memory_passage_status"] == "embedded"
            assert sdf_context["qdrant_memory_enabled"] is False
        assert sdf_context["problem_memory_passage_status"] == (
            "projected" if qdrant_enabled else "embedded"
        )
        assert sdf_context["problem_memory_passage_receipt"] == problem_receipt
        e5_context = await e5_proxy._real.context()
        assert e5_context["runtime_status"] == "loaded"
        if qdrant_enabled:
            assert e5_context["last_role"] == "query"
            assert e5_context["last_request_ref"] == query_request_ref
            assert e5_context["completed_requests"] >= 3
        else:
            assert e5_context["last_role"] == "passage"
            assert e5_context["last_request_ref"] == embedding_receipt["request_ref"]
            assert e5_context["completed_requests"] >= 2
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)


@pytest.mark.asyncio
async def test_live_sdf_personal_memory_provisioning_via_openrc_scheduler_b() -> None:
    """Provision SDF's personal E5 space through its real Scheduler B cell access."""
    application_configuration = load_application_configuration()
    settings = application_configuration.manual_runtime_settings
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        application_configuration=application_configuration,
    )
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running

        postgresql_proxy = scheduler.registry.get(
            "component:love-postgresql-authority"
        )
        sdf_proxy = scheduler.registry.get(SDF_RESEARCH_SPECIALIST_COMPONENT_REF)
        e5_proxy = scheduler.registry.get(SPECIALIST_SDF_E5_COMPONENT_REF)
        for proxy in (postgresql_proxy, sdf_proxy, e5_proxy):
            for _ in range(500):
                if proxy.state in {
                    ComponentState.STARTED,
                    ComponentState.RUNNING,
                    ComponentState.ERROR,
                }:
                    break
                await asyncio.sleep(0.01)
            assert proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
            }, f"component did not start: {proxy.name} {proxy.last_error!r}"

        assert sdf_proxy.portable_specialist_ref == "specialist:sdf"
        assert e5_proxy.portable_specialist_ref == "specialist:sdf"
        assert (
            scheduler.registry.hierarchy.placement_for(
                SDF_RESEARCH_SPECIALIST_COMPONENT_REF
            ).component_ref
            == SDF_RESEARCH_SPECIALIST_COMPONENT_REF
        )

        # Provisioning is a component method invoked by SDF's verified intake
        # path. Exercise the instance owned by its real proxy; its bound
        # ComponentCellAccess still routes E5 and PostgreSQL over Scheduler B.
        sdf_component = sdf_proxy._real
        assert isinstance(sdf_component, SDFResearchSpecialistComponent)
        provenance = (
            "research-work-package:postgresql-live-sdf-personal-memory-v1",
            "evidence:postgresql-live-sdf-personal-memory-v1",
        )
        first = await sdf_component.provision_personal_memory_space(
            provenance_refs=provenance,
            created_at="2026-12-23T00:00:00Z",
        )
        replay = await sdf_component.provision_personal_memory_space(
            provenance_refs=provenance,
            created_at="2026-12-23T00:01:00Z",
        )

        assert first["validation_status"] == "accepted"
        assert first["profile_count"] == 6
        assert isinstance(first["memory_space_ref"], str)
        assert isinstance(first["revision_ref"], str)
        assert replay["created"] is False
        assert replay["memory_space_ref"] == first["memory_space_ref"]
        assert replay["revision_ref"] == first["revision_ref"]

        # Perform a second, explicit read through the SDF proxy identity.
        client = PostgreSqlCellClient(ComponentCellAccess(sdf_proxy))
        snapshot = await client.get_specialist_memory_space(
            str(first["memory_space_ref"])
        )
        assert snapshot is not None
        assert snapshot.memory_space.scope == "personal"
        assert snapshot.memory_space.owner_specialist_ref == "specialist:sdf"
        assert snapshot.memory_space.owner_scientist_ref is None
        assert snapshot.revision.validation_status == "accepted"
        assert snapshot.revision.producer_specialist_ref == "specialist:sdf"
        assert snapshot.provenance_refs
        assert snapshot.provenance_refs == snapshot.revision.evidence_refs
        assert tuple(
            profile.profile_ref for profile in snapshot.profiles
        ) == snapshot.memory_space.profile_refs
        assert tuple(profile.memory_type for profile in snapshot.profiles) == (
            "concepts",
            "methods",
            "evidence",
            "experiences",
            "problems",
            "evaluation",
        )
        first_profile = snapshot.profiles[0]
        assert first_profile.embedding_space.model_id == (
            "intfloat/multilingual-e5-small"
        )
        assert first_profile.embedding_space.tokenizer_id == (
            "intfloat/multilingual-e5-small"
        )
        assert first_profile.embedding_space.model_revision.startswith("sha256:")
        assert first_profile.embedding_space.tokenizer_revision.startswith("sha256:")
        assert first_profile.embedding_space.dimension == 384
        assert first_profile.embedding_space.pooling == "mean"
        assert first_profile.embedding_space.normalized is True
        assert first_profile.embedding_space.query_prefix == "query:"
        assert first_profile.embedding_space.passage_prefix == "passage:"
        assert all(
            profile.specialist_ref == "specialist:sdf"
            and profile.embedding_space == first_profile.embedding_space
            for profile in snapshot.profiles
        )

        # Exercise the real SDF -> E5 cellular inference path in both roles.
        # Text and float32 vectors cross the component boundary as memfd blocks.
        methods_profile = next(
            profile
            for profile in snapshot.profiles
            if profile.memory_type == "methods"
        )
        for role, query_ref, text in (
            (
                "query",
                "embedding-request:postgresql-live-sdf-memory-query-v1",
                "Comment vérifier l'autorisation SQL d'une mémoire personnelle ?",
            ),
            (
                "passage",
                "embedding-request:postgresql-live-sdf-memory-passage-v1",
                "La mémoire personnelle SDF conserve des profils E5 versionnés.",
            ),
        ):
            embedding = await sdf_component.embed_specialist_memory_text(
                memory_space_ref=snapshot.memory_space.memory_space_ref,
                profile_ref=methods_profile.profile_ref,
                request_ref=query_ref,
                text=text,
                role=role,
                timeout=30.0,
            )
            assert embedding.request_ref == query_ref
            assert embedding.role == role
            assert embedding.profile_ref == methods_profile.profile_ref
            assert embedding.embedding_space_ref == (
                methods_profile.embedding_space.embedding_space_ref
            )
            assert embedding.model_revision == (
                methods_profile.embedding_space.model_revision
            )
            assert embedding.tokenizer_revision == (
                methods_profile.embedding_space.tokenizer_revision
            )
            assert embedding.preprocessing_revision == (
                methods_profile.embedding_space.preprocessing_revision
            )
            assert embedding.dimension == 384
            assert len(embedding.values) == 384
            assert all(math.isfinite(value) for value in embedding.values)
            assert math.isclose(
                math.sqrt(sum(value * value for value in embedding.values)),
                1.0,
                rel_tol=1e-4,
                abs_tol=1e-4,
            )

        context = await sdf_component.context()
        assert context["memory_space_provision_status"] == "accepted"
        assert context["memory_space_ref"] == first["memory_space_ref"]
        assert context["memory_profile_refs"] == snapshot.memory_space.profile_refs
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)


@pytest.mark.asyncio
async def test_live_sdf_intake_provenance_and_subject_readback_via_openrc_scheduler_b() -> None:
    """Read the SDF source lineage and authoritative CAS body through Scheduler B memfd cells."""
    application_configuration = load_application_configuration()
    settings = application_configuration.manual_runtime_settings
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    exchange = application_configuration.components.get("git_exchange", {})
    exchange_scan = exchange.get("scan", {}) if isinstance(exchange, Mapping) else {}
    repository = str(exchange_scan.get("repository", "newicody/projects")).strip()
    branch = str(exchange_scan.get("branch", "master")).strip()
    project_v2_id = str(exchange_scan.get("project_v2_id", "")).strip() or None
    status_field_id = str(exchange_scan.get("status_field_id", "")).strip() or None
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        application_configuration=application_configuration,
        git_exchange_repository=repository,
        git_exchange_branch=branch,
        git_exchange_interval_seconds=float(exchange_scan.get("interval_seconds", 30)),
        git_exchange_project_v2_id=project_v2_id,
        git_exchange_project_v2_status_field_id=status_field_id,
        git_exchange_base_revision_ref=settings.base_revision_ref,
    )
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running
        postgresql_proxy = scheduler.registry.get(
            "component:love-postgresql-authority"
        )
        git_exchange_proxy = scheduler.registry.get("component:git-exchange")
        assert postgresql_proxy is not None
        assert git_exchange_proxy is not None
        for proxy in (postgresql_proxy, git_exchange_proxy):
            for _ in range(500):
                if proxy.state in {
                    ComponentState.STARTED,
                    ComponentState.RUNNING,
                    ComponentState.ERROR,
                }:
                    break
                await asyncio.sleep(0.01)
            assert proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
            }, f"component did not start: {proxy.name} {proxy.last_error!r}"

        client = PostgreSqlCellClient(ComponentCellAccess(git_exchange_proxy))
        parent_result = await client.execute(
            "context.revision.get",
            {"revision_ref": settings.base_revision_ref},
        )
        parent = parent_result.get("revision")
        assert isinstance(parent, dict)
        assert parent.get("validation_status") == "accepted"

        issue_number = 987654
        repository = "newicody/projects"
        origin_frame_id = f"github-frame:{repository}/issues/{issue_number}"
        ticket_revision_id = (
            "github-ticket-revision:postgresql-live-sdf-intake-v1"
        )
        request_artifact_ref = "github-request:postgresql-live-sdf-intake-v1"
        advisory_artifact_ref = "github-advisory:postgresql-live-sdf-intake-v1"
        request_sha256 = "1" * 64
        advisory_sha256 = "2" * 64
        response_digest = "3" * 64
        issue_url = f"https://github.com/{repository}/issues/{issue_number}"
        subject_text = (
            "Demande humaine source de validation SDF par le CAS PostgreSQL.\n"
        )
        request = {
            "schema": "missipy.github.authoritative_request.v1",
            "artifact_ref": request_artifact_ref,
            "repository": repository,
            "issue_number": issue_number,
            "issue_url": issue_url,
            "body": subject_text,
            "origin_frame_id": origin_frame_id,
            "ticket_revision_id": ticket_revision_id,
            "authoritative": True,
            "advisory_content_embedded": False,
        }
        advisory = {
            "schema": "missipy.github.copilot_advisory.v2",
            "artifact_ref": advisory_artifact_ref,
            "request_artifact_ref": request_artifact_ref,
            "origin_frame_id": origin_frame_id,
            "ticket_revision_id": ticket_revision_id,
            "response_digest": response_digest,
            "trusted": False,
            "usable_as_hint": True,
            "usable_as_authority": False,
        }
        manifest = {
            "schema": "missipy.github.dual_artifact_manifest.v1",
            "origin_frame_id": origin_frame_id,
            "ticket_revision_id": ticket_revision_id,
            "request_artifact_ref": request_artifact_ref,
            "request_sha256": request_sha256,
            "advisory_artifact_ref": advisory_artifact_ref,
            "advisory_sha256": advisory_sha256,
            "request_is_authority": True,
            "advisory_is_authority": False,
        }
        source_proposal_ref = build_copilot_source_proposal_ref(
            repository=repository,
            origin_frame_id=origin_frame_id,
            ticket_revision_id=ticket_revision_id,
            request_artifact_ref=request_artifact_ref,
            request_sha256=request_sha256,
            advisory_artifact_ref=advisory_artifact_ref,
            advisory_sha256=advisory_sha256,
            advisory_response_digest=response_digest,
        )
        work_package = {
            "schema": "missipy.research.correlated_work_package.v2",
            "work_package_ref": (
                "research-work-package:postgresql-live-sdf-intake-readback-v1"
            ),
            "repository": repository,
            "run_id": "postgresql-live-sdf-intake-readback-v1",
            "source_issue": {"number": issue_number, "url": issue_url},
            "origin_frame_id": origin_frame_id,
            "ticket_revision_id": ticket_revision_id,
            "source_candidate_ref": (
                "github-request-candidate:postgresql-live-sdf-intake-v1"
            ),
            "source_proposal_ref": source_proposal_ref,
            "conversation_ref": (
                "github-research-conversation:postgresql-live-sdf-intake-v1"
            ),
            "return_route_ref": (
                "github-issue-return:newicody-projects:postgresql-live-sdf-intake-v1"
            ),
            "context_generation": 1,
            "authoritative_request": request,
            "correlation_manifest": manifest,
            "copilot_advisory": advisory,
            "advisory_present": True,
            "request_authoritative": True,
            "advisory_used_as_hint_only": True,
            "evidence_refs": ["evidence:postgresql-live-sdf-intake-v1"],
            "context_refs": [settings.base_revision_ref],
        }
        input_handle = git_exchange_proxy.create_data_block(
            subject_text.encode("utf-8"),
            content_schema=SUBJECT_CONTENT_SCHEMA,
            zone="postgresql-live-sdf-intake",
        )
        try:
            bundle = build_github_research_love_intake_bundle(
                work_package=work_package,
                study={
                    "request_authoritative": True,
                    "global_synthesis_created": False,
                    "scheduler_route_created": False,
                    "subject_text": subject_text,
                },
                task={
                    "task_ref": (
                        "specialist-task:postgresql-live-sdf-intake-readback-v1"
                    ),
                    "scheduler_submission_required": True,
                    "scheduler_decision_embedded": False,
                    "specialist_can_launch_followups": False,
                },
                visit={
                    "visit_ref": (
                        "laboratory-visit:postgresql-live-sdf-intake-readback-v1"
                    ),
                },
                subject_handle=input_handle,
                parent_revision=parent,
                created_at="2026-12-21T00:00:00Z",
            )
            receipt = await persist_github_research_love_intake_cellular(
                client,
                bundle,
                input_handle,
            )
            assert receipt.readback_verified is True
            restored = await load_github_research_love_intake_cellular(
                client,
                bundle.work_package_ref,
            )
            assert restored.work_package_ref == bundle.work_package_ref
            assert restored.source_proposal_ref == source_proposal_ref
            assert restored.subject_artifact_ref == bundle.subject_artifact.artifact_ref
            assert restored.subject_text == subject_text
            assert restored.study["subject_text"] == subject_text
        finally:
            git_exchange_proxy.release_data_block(input_handle.handle_id)
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)


@pytest.mark.asyncio
async def test_live_sdf_checkpoint_roundtrip_via_openrc_scheduler_b() -> None:
    """Persist, replay and reload one SDF checkpoint through the installed SQL cell."""
    application_configuration = load_application_configuration()
    settings = application_configuration.manual_runtime_settings
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        application_configuration=application_configuration,
    )
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running
        postgresql_proxy = scheduler.registry.get(
            "component:love-postgresql-authority"
        )
        assert postgresql_proxy is not None
        for _ in range(500):
            if postgresql_proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
                ComponentState.ERROR,
            }:
                break
            await asyncio.sleep(0.01)
        assert postgresql_proxy.state in {
            ComponentState.STARTED,
            ComponentState.RUNNING,
        }, f"PostgreSQL component did not start: {postgresql_proxy.last_error!r}"

        client = PostgreSqlCellClient(scheduler)
        identity = build_sdf_run_identity(
            scheduler_command_ref=(
                "scheduler-command:postgresql-live-sdf-checkpoint-v2"
            ),
            work_package_ref=(
                "research-work-package:postgresql-live-sdf-checkpoint"
            ),
            source_proposal_ref=(
                "copilot-proposal:postgresql-live-sdf-checkpoint"
            ),
            provenance_root_digest="f" * 64,
            scientist_ref="research-scientist:sdf",
        )
        task_plan_ref = "specialist-task-plan:postgresql-live-sdf-checkpoint"
        mission_ref = "mission:postgresql-live-sdf-checkpoint"
        task = SpecialistTaskRequest(
            schema=SPECIALIST_TASK_REQUEST_SCHEMA,
            task_ref="specialist-task:postgresql-live-sdf-checkpoint",
            plan_ref=task_plan_ref,
            mission_ref=mission_ref,
            specialist_ref="specialist:sdf",
            task_type_ref="specialist-task-type:analysis",
            capability="analysis",
            objective="Vérifier la durabilité du checkpoint SDF.",
            input_contract_ref="contract:sdf-checkpoint-input.v1",
            expected_output_contract_ref="contract:sdf-checkpoint-output.v1",
            conversation_ref=(
                "laboratory-conversation:postgresql-live-sdf-checkpoint"
            ),
            return_route_ref="route:postgresql-live-sdf-checkpoint",
            constraints=("Rester au stade de cadrage pré-admission.",),
            success_criteria=("Relire exactement le checkpoint SQL.",),
            idempotency_key="postgresql-live-sdf-checkpoint-v1",
        )
        plan = SpecialistTaskPlan(
            schema=SPECIALIST_TASK_PLAN_SCHEMA,
            plan_ref=task_plan_ref,
            mission_ref=mission_ref,
            specialist_ref="specialist:sdf",
            tasks=(task,),
        )
        candidate = SDFPlanCandidate(
            schema=SDF_CANDIDATE_SCHEMA,
            candidate_ref="sdf-candidate:postgresql-live-checkpoint-root",
            source_proposal_ref=identity.source_proposal_ref,
            work_package_ref=identity.work_package_ref,
            created_at="2026-12-20T20:00:00Z",
            depth=0,
            plans=(plan,),
            rationale="Checkpoint de validation PostgreSQL installé.",
            context_refs=(settings.base_revision_ref,),
            evidence_refs=(
                "artifact:postgresql-live-sdf-checkpoint-source",
            ),
        )
        budget = SDFSearchBudget(
            schema=SDF_SEARCH_BUDGET_SCHEMA,
            max_candidates=1,
            max_depth=1,
            max_model_calls=1,
            max_consultations=1,
            max_tool_calls=1,
        )
        checkpoint = build_sdf_search_checkpoint(
            run_identity=identity,
            sequence=1,
            previous_revision_ref=None,
            budget=budget,
            stage="ready",
            frontier_candidate_refs=(candidate.candidate_ref,),
            candidates=(candidate,),
            completed_candidate_refs=(),
            consultations=(),
            assessments=(),
            operation_receipts=(),
            model_calls_used=0,
            consultations_used=0,
            tool_calls_used=0,
        )

        first = await client.put_sdf_checkpoint(checkpoint)
        replay = await client.put_sdf_checkpoint(checkpoint)
        restored = await client.get_sdf_checkpoint(
            run_ref=identity.run_ref,
            sequence=1,
        )

        assert replay == first
        assert first["idempotent_readback"] is True
        assert restored == checkpoint
        latest = await client.get_latest_sdf_checkpoint(
            run_ref=identity.run_ref
        )
        assert latest == checkpoint
        revision_result = await client.execute(
            "context.revision.get",
            {"revision_ref": first["revision_ref"]},
        )
        revision = revision_result.get("revision")
        assert isinstance(revision, dict)
        assert revision.get("producer_specialist_ref") is None
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)

@pytest.mark.asyncio
async def test_live_orientation_work_package_readback_via_openrc_scheduler_b() -> None:
    """Persist and reload a post-server orientation intake through the real Git Exchange cell."""
    application_configuration = load_application_configuration()
    settings = application_configuration.manual_runtime_settings
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    exchange = application_configuration.components.get("git_exchange", {})
    exchange_scan = exchange.get("scan", {}) if isinstance(exchange, Mapping) else {}
    repository = str(exchange_scan.get("repository", "newicody/projects")).strip()
    branch = str(exchange_scan.get("branch", "master")).strip()
    project_v2_id = str(exchange_scan.get("project_v2_id", "")).strip() or None
    status_field_id = str(exchange_scan.get("status_field_id", "")).strip() or None
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        application_configuration=application_configuration,
        git_exchange_repository=repository,
        git_exchange_branch=branch,
        git_exchange_interval_seconds=float(exchange_scan.get("interval_seconds", 30)),
        git_exchange_project_v2_id=project_v2_id,
        git_exchange_project_v2_status_field_id=status_field_id,
        git_exchange_base_revision_ref=settings.base_revision_ref,
    )
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running
        postgresql_proxy = scheduler.registry.get(
            "component:love-postgresql-authority"
        )
        git_exchange_proxy = scheduler.registry.get("component:git-exchange")
        assert postgresql_proxy is not None
        assert git_exchange_proxy is not None
        for proxy in (postgresql_proxy, git_exchange_proxy):
            for _ in range(500):
                if proxy.state in {
                    ComponentState.STARTED,
                    ComponentState.RUNNING,
                    ComponentState.ERROR,
                }:
                    break
                await asyncio.sleep(0.01)
            assert proxy.state in {
                ComponentState.STARTED,
                ComponentState.RUNNING,
            }, f"component did not start: {proxy.name} {proxy.last_error!r}"

        client = PostgreSqlCellClient(ComponentCellAccess(git_exchange_proxy))
        parent_result = await client.execute(
            "context.revision.get",
            {"revision_ref": settings.base_revision_ref},
        )
        parent = parent_result.get("revision")
        assert isinstance(parent, dict)
        assert parent.get("validation_status") == "accepted"

        repository = "newicody/projects"
        root_number = 987651
        source_number = 987652
        result_number = 987653
        root_issue_ref = f"github-frame:{repository}/issues/{root_number}"
        source_issue_ref = f"github-frame:{repository}/issues/{source_number}"
        result_issue_ref = f"github-frame:{repository}/issues/{result_number}"
        issue_url = f"https://github.com/{repository}/issues/{source_number}"
        request_body = (
            "### Question ou objectif\nVérifier le readback d'une orientation.\n\n"
            "### Résultat attendu\nUne preuve CAS relue depuis PostgreSQL.\n\n"
            "### Niveau de contexte\nComplet"
        )
        request_body_digest = hashlib.sha256(request_body.encode("utf-8")).hexdigest()
        request_revision_timestamp = "2026-12-21T00:00:00Z"
        source_issue_title = "Live orientation readback"
        request_revision_digest = hashlib.sha256(
            (
                repository
                + str(source_number)
                + request_revision_timestamp
                + source_issue_title
                + request_body
            ).encode("utf-8")
        ).hexdigest()[:16]
        request_artifact_ref = (
            f"github-request:{repository}:{source_number}:{request_revision_digest}"
        )
        source_issue_snapshot = {
            "schema": SOURCE_ISSUE_SNAPSHOT_SCHEMA,
            "repository": repository,
            "issue_number": source_number,
            "issue_ref": source_issue_ref,
            "request_artifact_ref": request_artifact_ref,
            "title": source_issue_title,
            "body": request_body,
            "html_url": issue_url,
            "created_at": request_revision_timestamp,
            "updated_at": request_revision_timestamp,
        }
        source_snapshot_bytes = json.dumps(
            source_issue_snapshot,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        source_snapshot_digest_hex = hashlib.sha256(
            source_snapshot_bytes
        ).hexdigest()
        source_snapshot_artifact_ref = (
            "artifact:github-source-issue-live-orientation-v1"
        )
        source_snapshot_descriptor = ContextArtifactDescriptor(
            schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
            artifact_ref=source_snapshot_artifact_ref,
            content_schema_ref=SOURCE_ISSUE_SNAPSHOT_SCHEMA,
            content_digest="sha256:" + source_snapshot_digest_hex,
            storage_ref="cas:sha256:" + source_snapshot_digest_hex,
            media_type="application/json",
            byte_count=len(source_snapshot_bytes),
            created_at=request_revision_timestamp,
            metadata={
                "repository": repository,
                "issue_ref": source_issue_ref,
                "request_artifact_ref": request_artifact_ref,
                "updated_at": request_revision_timestamp,
                "source": "live_orientation_integration",
                "copilot_content_is_authority": False,
            },
        )
        source_snapshot_handle = git_exchange_proxy.create_data_block(
            source_snapshot_bytes,
            content_schema=SOURCE_ISSUE_SNAPSHOT_SCHEMA,
            zone="live-orientation-source-issue",
        )
        try:
            await client.execute(
                "context.artifact.put",
                {
                    **source_snapshot_descriptor.to_mapping(),
                    "input_handle_id": source_snapshot_handle.handle_id,
                },
                data_handles=(source_snapshot_handle,),
            )
        finally:
            git_exchange_proxy.release_data_block(source_snapshot_handle.handle_id)

        server_context_artifact_ref = (
            f"git-artifact:{repository}:autodoc/exchanges/issues/"
            f"{root_number}/cycles/1/sources/{source_number}/server-context.json"
        )
        orientation_artifact_ref = (
            f"git-artifact:{repository}:autodoc/exchanges/issues/"
            f"{root_number}/cycles/1/sources/{source_number}/copilot-orientation.json"
        )
        server_context_digest = "a" * 64
        orientation_digest = "b" * 64
        orientation_body = {
            "problem_formulation": "Vérifier l'identité de la demande source.",
            "guiding_axis": "Conserver les digests et la provenance.",
            "target_solution_form": "Un readback SQL/CAS exact.",
            "architecture_elements": ["PostgreSQL", "CAS", "Git Exchange"],
            "component_responsibilities": ["Le serveur vérifie avant le handoff."],
            "interaction_model": ["Le client cellulaire relit les artefacts."],
            "expected_deliverables": ["Un snapshot vérifié."],
            "success_criteria": ["Le corps correspond au digest humain."],
            "laboratory_candidates": ["Aucun laboratoire n'est admis par ce test."],
            "specialist_roles": ["SDF en pré-admission."],
            "capability_requirements": ["Lecture SQL/CAS."],
            "alternatives_and_tradeoffs": [],
            "open_questions": ["La relecture reste-t-elle idempotente ?"],
        }
        source_proposal_ref = build_copilot_orientation_source_proposal_ref(
            repository=repository,
            root_issue_ref=root_issue_ref,
            source_issue_ref=source_issue_ref,
            result_issue_ref=result_issue_ref,
            cycle_ordinal=1,
            request_artifact_ref=request_artifact_ref,
            request_sha256=request_body_digest,
            source_issue_snapshot_artifact_ref=source_snapshot_artifact_ref,
            source_issue_snapshot_sha256=source_snapshot_digest_hex,
            orientation_artifact_ref=orientation_artifact_ref,
            orientation_sha256=orientation_digest,
            server_context_artifact_ref=server_context_artifact_ref,
            server_context_sha256=server_context_digest,
        )
        work_package_ref = (
            "research-work-package:live-orientation-postgresql-readback-v1"
        )
        work_package = {
            "schema": ORIENTATION_WORK_PACKAGE_SCHEMA,
            "work_package_ref": work_package_ref,
            "repository": repository,
            "source_issue": {
                "number": source_number,
                "url": issue_url,
            },
            "root_issue_ref": root_issue_ref,
            "source_issue_ref": source_issue_ref,
            "result_issue_ref": result_issue_ref,
            "cycle_ordinal": 1,
            "source_candidate_ref": "candidate:live-orientation-postgresql-v1",
            "run_id": "run:live-orientation-postgresql-v1",
            "commit_sha": "c" * 40,
            "context_generation": 1,
            "authoritative_request": {
                "schema": "missipy.github.authoritative_request.v1",
                "artifact_ref": request_artifact_ref,
                "repository": repository,
                "issue_number": source_number,
                "issue_url": issue_url,
                "body": request_body,
                "body_sha256": request_body_digest,
                "request_revision_timestamp": request_revision_timestamp,
                "authoritative": True,
                "advisory_content_embedded": False,
            },
            "correlation_manifest": {
                "schema": "missipy.github.copilot_orientation_correlation_manifest.v1",
                "request_artifact_ref": request_artifact_ref,
                "request_sha256": request_body_digest,
                "source_issue_snapshot_artifact_ref": source_snapshot_artifact_ref,
                "source_issue_snapshot_sha256": source_snapshot_digest_hex,
                "orientation_artifact_ref": orientation_artifact_ref,
                "orientation_sha256": orientation_digest,
                "server_context_artifact_ref": server_context_artifact_ref,
                "server_context_sha256": server_context_digest,
                "root_issue_ref": root_issue_ref,
                "source_issue_ref": source_issue_ref,
                "result_issue_ref": result_issue_ref,
                "cycle_ordinal": 1,
                "request_is_authority": True,
                "orientation_is_authority": False,
            },
            "copilot_orientation": {
                "schema": "missipy.github.copilot_orientation.v1",
                "artifact_ref": orientation_artifact_ref,
                "payload_digest": orientation_digest,
                "root_issue_ref": root_issue_ref,
                "source_issue_ref": source_issue_ref,
                "result_issue_ref": result_issue_ref,
                "cycle_ordinal": 1,
                "predecessor_ref": server_context_artifact_ref,
                "predecessor_digest": server_context_digest,
                "server_context_artifact_ref": server_context_artifact_ref,
                "server_context_digest": server_context_digest,
                "orientation": orientation_body,
                "proposal_only": True,
                "execution_authorized": False,
                "trusted": False,
                "usable_as_hint": True,
                "usable_as_authority": False,
            },
            "source_proposal_ref": source_proposal_ref,
            "request_authoritative": True,
            "orientation_used_as_hint_only": True,
            "context_refs": [settings.base_revision_ref],
            "evidence_refs": [source_snapshot_artifact_ref],
        }
        subject_handle = git_exchange_proxy.create_data_block(
            request_body.encode("utf-8"),
            content_schema=SUBJECT_CONTENT_SCHEMA,
            zone="live-orientation-subject",
        )
        try:
            bundle = build_github_research_love_intake_bundle(
                work_package=work_package,
                study={
                    "request_authoritative": True,
                    "global_synthesis_created": False,
                    "scheduler_route_created": False,
                    "subject_text": request_body,
                    "metadata": {
                        "request_revision_timestamp": request_revision_timestamp,
                    },
                },
                task={
                    "task_ref": "specialist-task:live-orientation-postgresql-v1",
                    "scheduler_submission_required": True,
                    "scheduler_decision_embedded": False,
                    "specialist_can_launch_followups": False,
                },
                visit={
                    "visit_ref": "laboratory-visit:live-orientation-postgresql-v1",
                },
                subject_handle=subject_handle,
                parent_revision=parent,
                created_at=request_revision_timestamp,
            )
            receipt = await persist_github_research_love_intake_cellular(
                client,
                bundle,
                subject_handle,
            )
            assert receipt.readback_verified is True
            restored = await load_github_research_love_intake_cellular(
                client,
                work_package_ref,
            )
            assert restored.subject_text == request_body
            assert restored.work_package["source_proposal_ref"] == source_proposal_ref
            assert restored.source_proposal_ref == source_proposal_ref
            assert source_snapshot_artifact_ref in work_package["evidence_refs"]
        finally:
            git_exchange_proxy.release_data_block(subject_handle.handle_id)
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)


