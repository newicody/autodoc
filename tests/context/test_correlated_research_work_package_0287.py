from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from copy import deepcopy
from typing import TypedDict, Unpack

from context.correlated_research_work_package_0287 import (
    ORIENTATION_WORK_PACKAGE_SCHEMA,
    CorrelatedResearchWorkPackageCommand,
    CorrelatedResearchWorkPackageError,
    build_copilot_orientation_source_proposal_ref,
    build_copilot_source_proposal_ref,
    build_correlated_research_work_package,
    verified_copilot_source_proposal_ref_from_work_package,
)

REQUEST_SHA = "1" * 64
ADVISORY_SHA = "2" * 64
ATTACHMENT_SHA = "3" * 64


def _run_assembly(*, advisory: bool = True) -> dict[str, object]:
    request = {
        "schema": "missipy.github.authoritative_request.v1",
        "origin_frame_id": "github-frame:newicody/projects/issues/17",
        "ticket_revision_id": "github-ticket-revision:rev-17",
        "artifact_ref": "github-request:req-17",
        "repository": "newicody/projects",
        "issue_number": 17,
        "title": "Étudier différentes dimensions de l'amour",
        "body": "Comparer affection, réciprocité et dynamique relationnelle.",
        "issue_url": "https://github.com/newicody/projects/issues/17",
        "labels": ["research"],
        "actor": "eric",
        "event_name": "issues",
        "metadata": {},
        "authoritative": True,
        "advisory_content_embedded": False,
        "remote_mutation_requested": False,
    }
    advisory_payload: dict[str, object] = {}
    if advisory:
        advisory_payload = {
            "schema": "missipy.github.copilot_advisory.v2",
            "origin_frame_id": request["origin_frame_id"],
            "ticket_revision_id": request["ticket_revision_id"],
            "artifact_ref": "github-advisory:adv-17",
            "request_artifact_ref": request["artifact_ref"],
            "prompt_digest": "4" * 64,
            "response_digest": "5" * 64,
            "concrete_objective": "Analyser les dimensions exprimées.",
            "expected_result": "Deux analyses spécialisées puis une synthèse.",
            "provided_constraints": ["Rester fondé sur les éléments fournis."],
            "success_criteria": ["Conserver les incertitudes."],
            "producer_kind": "github_copilot_cli",
            "trusted": False,
            "usable_as_hint": True,
            "usable_as_authority": False,
        }
    manifest = {
        "schema": "missipy.github.dual_artifact_manifest.v1",
        "manifest_ref": "github-dual-manifest:manifest-17",
        "origin_frame_id": request["origin_frame_id"],
        "ticket_revision_id": request["ticket_revision_id"],
        "request_artifact_ref": request["artifact_ref"],
        "request_filename": "authoritative_request.json",
        "request_sha256": REQUEST_SHA,
        "advisory_artifact_ref": (
            advisory_payload.get("artifact_ref") if advisory else None
        ),
        "advisory_filename": "copilot_advisory.json" if advisory else None,
        "advisory_sha256": ADVISORY_SHA if advisory else None,
        "request_is_authority": True,
        "advisory_is_authority": False,
    }
    intake = {
        "schema": "missipy.github.dual_artifact_source_candidate_intake.v1",
        "valid": True,
        "issues": [],
        "request": request,
        "advisory": advisory_payload,
        "manifest": manifest,
        "source_candidate": {
            "schema": "missipy.source_candidate.v1",
            "candidate_id": "github-request-candidate-17",
            "title": request["title"],
            "body": request["body"],
            "origin": {
                "kind": "github",
                "reference": request["artifact_ref"],
                "repository": request["repository"],
            },
            "status": "new",
            "terminal": False,
            "actionable": True,
            "labels": ["github-request", "research"],
            "metadata": {},
            "decision": None,
        },
        "request_authoritative": True,
        "advisory_used_as_hint_only": True,
        "scheduler_route_created": False,
        "sql_write_performed": False,
        "qdrant_write_performed": False,
        "github_mutation_performed": False,
    }
    return {
        "schema": "missipy.github.dual_artifact_run_assembly.v1",
        "valid": True,
        "issues": [],
        "repository": request["repository"],
        "run_id": "9001",
        "member_count": 3 if advisory else 2,
        "recognized_member_count": 3 if advisory else 2,
        "ignored_member_count": 0,
        "advisory_present": advisory,
        "request_member": {},
        "advisory_member": {},
        "manifest_member": {},
        "intake": intake,
        "advisory_payload_retained": advisory,
        "advisory_content_authoritative": False,
        "filesystem_write_performed": False,
        "scheduler_route_created": False,
        "sql_write_performed": False,
        "qdrant_write_performed": False,
        "github_mutation_performed": False,
    }


def _attachment_manifest() -> dict[str, object]:
    return {
        "schema": "missipy.github_issue.attachment_manifest.v1",
        "repository": "newicody/projects",
        "issue": {
            "number": 17,
            "url": "https://github.com/newicody/projects/issues/17",
        },
        "origin_frame_id": "github-frame:newicody/projects/issues/17",
        "ticket_revision_id": "github-ticket-revision:rev-17",
        "attachments": [
            {
                "schema": "missipy.github_issue.attachment_reference.v1",
                "url": "https://github.com/user-attachments/files/love-notes.txt",
                "filename": "love-notes.txt",
                "kind": "text",
                "source": "github_issue_attachment_reference",
                "label": "notes",
                "raw_text": "[notes](...)",
                "processed": False,
            }
        ],
        "counts": {"attachment_count": 1},
    }


def _fetch_report() -> dict[str, object]:
    return {
        "schema": "missipy.github_attachment.reference_fetch_report.v1",
        "status": "completed",
        "repository": "newicody/projects",
        "run_id": "9001",
        "artifact_id": "artifact-attachments-17",
        "origin_frame_id": "github-frame:newicody/projects/issues/17",
        "ticket_revision_id": "github-ticket-revision:rev-17",
        "counts": {
            "reference_count": 1,
            "fetched_count": 1,
            "queued_count": 1,
            "failed_count": 0,
        },
        "records": [
            {
                "schema": "missipy.github_attachment.reference_fetch_record.v1",
                "reference": {
                    "schema": "missipy.github_attachment.reference.v1",
                    "url": (
                        "https://github.com/user-attachments/files/"
                        "love-notes.txt"
                    ),
                    "filename": "love-notes.txt",
                    "kind": "text",
                    "source": "github_issue_attachment_reference",
                    "content_type": "text/plain",
                    "expected_sha256": ATTACHMENT_SHA,
                    "metadata": {},
                },
                "repository": "newicody/projects",
                "run_id": "9001",
                "artifact_id": "artifact-attachments-17",
                "origin_frame_id": "github-frame:newicody/projects/issues/17",
                "ticket_revision_id": "github-ticket-revision:rev-17",
                "raw_dataset_ref": "dataset:github-attachment:love-notes",
                "local_path": "/srv/autodoc/raw/love-notes.txt",
                "sha256": ATTACHMENT_SHA,
                "byte_count": 321,
                "status": "fetched",
                "message": "",
            }
        ],
        "queue_records": [],
        "vispy_event_path": "",
    }


class _CommandOverrides(TypedDict, total=False):
    run_assembly: Mapping[str, object]
    attachment_manifest: Mapping[str, object]
    attachment_fetch_report: Mapping[str, object]
    conversation_ref: str
    return_route_ref: str
    context_generation: int
    context_refs: Sequence[str]
    evidence_refs: Sequence[str]
    require_advisory: bool
    require_fetched_attachments: bool
    copilot_refined_request: Mapping[str, object]
    execute: bool


def _command(
    **overrides: Unpack[_CommandOverrides],
) -> CorrelatedResearchWorkPackageCommand:
    return CorrelatedResearchWorkPackageCommand(
        run_assembly=overrides.get("run_assembly", _run_assembly()),
        attachment_manifest=overrides.get(
            "attachment_manifest", _attachment_manifest()
        ),
        attachment_fetch_report=overrides.get(
            "attachment_fetch_report", _fetch_report()
        ),
        conversation_ref=overrides.get(
            "conversation_ref", "conversation:love-study:17"
        ),
        return_route_ref=overrides.get(
            "return_route_ref", "return-route:github-issue:17"
        ),
        context_generation=overrides.get("context_generation", 3),
        context_refs=overrides.get(
            "context_refs", ("context:operator-approved:17",)
        ),
        evidence_refs=overrides.get(
            "evidence_refs", ("evidence:issue-body:17",)
        ),
        require_advisory=overrides.get("require_advisory", True),
        require_fetched_attachments=overrides.get(
            "require_fetched_attachments", True
        ),
        copilot_refined_request=overrides.get("copilot_refined_request", {}),
        execute=overrides.get("execute", False),
    )


def test_builds_deterministic_correlated_work_package() -> None:
    first = build_correlated_research_work_package(_command())
    second = build_correlated_research_work_package(_command())

    assert first.valid is True
    assert first.issues == ()
    assert first.work_package == second.work_package
    package = first.work_package
    assert package["schema"] == "missipy.research.correlated_work_package.v2"
    assert str(package["work_package_ref"]).startswith("research-work-package:")
    assert package["request_authoritative"] is True
    assert package["advisory_used_as_hint_only"] is True
    assert package["ready_for_laboratory_route"] is True
    assert package["scheduler_route_created"] is False
    assert package["authoritative_request"]["body"].startswith("Comparer")
    assert package["copilot_advisory"]["schema"].endswith("advisory.v2")
    source_proposal_ref = package["source_proposal_ref"]
    assert isinstance(source_proposal_ref, str)
    assert source_proposal_ref.startswith("copilot-proposal:")
    assert verified_copilot_source_proposal_ref_from_work_package(package) == (
        source_proposal_ref
    )
    assert package["attachment_refs"] == [
        "dataset:github-attachment:love-notes"
    ]
    attachment = package["attachments"][0]
    assert attachment["sha256"] == ATTACHMENT_SHA
    assert attachment["raw_bytes_embedded"] is False
    assert attachment["local_path_exposed"] is False
    assert "local_path" not in attachment


def test_rejects_invalid_issue_number_types_and_ranges() -> None:
    invalid_cases: tuple[tuple[object, str], ...] = (
        (True, "request issue_number must be an integer"),
        ("17", "request issue_number must be an integer"),
        (None, "request issue_number must be an integer"),
        (0, "request issue_number must be > 0"),
        (-1, "request issue_number must be > 0"),
    )

    for issue_number, expected_issue in invalid_cases:
        run = _run_assembly()
        intake_value = run.get("intake")
        assert isinstance(intake_value, dict)
        request_value = intake_value.get("request")
        assert isinstance(request_value, dict)
        request_value["issue_number"] = issue_number

        result = build_correlated_research_work_package(
            _command(run_assembly=run)
        )

        assert result.valid is False
        assert expected_issue in result.issues
        assert result.work_package == {}


def test_rejects_run_authority_or_mutation_boundary_drift() -> None:
    run = _run_assembly()
    run["github_mutation_performed"] = True
    result = build_correlated_research_work_package(
        _command(run_assembly=run)
    )

    assert result.valid is False
    assert "github_mutation_performed must be False" in result.issues
    assert result.work_package == {}


def test_rejects_request_and_attachment_correlation_mismatch() -> None:
    attachment_manifest = _attachment_manifest()
    attachment_manifest["ticket_revision_id"] = "github-ticket-revision:other"
    result = build_correlated_research_work_package(
        _command(attachment_manifest=attachment_manifest)
    )

    assert result.valid is False
    assert "attachment ticket_revision_id mismatch" in result.issues


def test_referenced_attachment_must_have_completed_fetch() -> None:
    result = build_correlated_research_work_package(
        _command(attachment_fetch_report={})
    )

    assert result.valid is False
    assert "referenced attachments require a fetch report" in result.issues


def test_fetch_report_cannot_smuggle_unlisted_attachment() -> None:
    report = _fetch_report()
    records_value = report["records"]
    assert isinstance(records_value, list)
    first_record = records_value[0]
    assert isinstance(first_record, dict)
    extra = deepcopy(first_record)
    reference_value = extra["reference"]
    assert isinstance(reference_value, dict)
    reference_value["url"] = (
        "https://github.com/user-attachments/files/extra.txt"
    )
    extra["raw_dataset_ref"] = "dataset:github-attachment:extra"
    extra["sha256"] = "6" * 64
    reference_value["expected_sha256"] = "6" * 64
    records_value.append(extra)
    result = build_correlated_research_work_package(
        _command(attachment_fetch_report=report)
    )

    assert result.valid is False
    assert any(
        issue.startswith("fetch report contains attachments absent from manifest")
        for issue in result.issues
    )


def test_source_proposal_ref_binds_exact_request_and_advisory_digests() -> None:
    base = build_copilot_source_proposal_ref(
        repository="newicody/projects",
        origin_frame_id="github-frame:newicody/projects/issues/17",
        ticket_revision_id="github-ticket-revision:rev-17",
        request_artifact_ref="github-request:req-17",
        request_sha256=REQUEST_SHA,
        advisory_artifact_ref="github-advisory:adv-17",
        advisory_sha256=ADVISORY_SHA,
        advisory_response_digest="5" * 64,
    )
    changed_advisory = build_copilot_source_proposal_ref(
        repository="newicody/projects",
        origin_frame_id="github-frame:newicody/projects/issues/17",
        ticket_revision_id="github-ticket-revision:rev-17",
        request_artifact_ref="github-request:req-17",
        request_sha256=REQUEST_SHA,
        advisory_artifact_ref="github-advisory:adv-17",
        advisory_sha256="7" * 64,
        advisory_response_digest="5" * 64,
    )
    changed_request = build_copilot_source_proposal_ref(
        repository="newicody/projects",
        origin_frame_id="github-frame:newicody/projects/issues/17",
        ticket_revision_id="github-ticket-revision:rev-17",
        request_artifact_ref="github-request:req-17",
        request_sha256="8" * 64,
        advisory_artifact_ref="github-advisory:adv-17",
        advisory_sha256=ADVISORY_SHA,
        advisory_response_digest="5" * 64,
    )

    assert base.startswith("copilot-proposal:")
    assert base != changed_advisory
    assert base != changed_request


def test_work_package_rejects_tampered_source_proposal_reference() -> None:
    result = build_correlated_research_work_package(_command())
    assert result.valid is True
    package = dict(result.work_package)
    package["source_proposal_ref"] = "copilot-proposal:" + "0" * 64

    try:
        verified_copilot_source_proposal_ref_from_work_package(package)
    except ValueError as exc:
        assert "does not match" in str(exc)
    else:
        raise AssertionError("tampered source proposal identity was accepted")


def test_source_proposal_rejects_a_different_issue_url() -> None:
    result = build_correlated_research_work_package(_command())
    assert result.valid is True
    package = dict(result.work_package)
    source_issue = dict(package["source_issue"])
    source_issue["url"] = "https://github.com/newicody/projects/issues/18"
    package["source_issue"] = source_issue

    try:
        verified_copilot_source_proposal_ref_from_work_package(package)
    except ValueError as exc:
        assert "work-package Issue identity" in str(exc)
    else:
        raise AssertionError("source proposal for another Issue URL was accepted")


def test_missing_advisory_can_be_explicitly_allowed() -> None:
    result = build_correlated_research_work_package(
        _command(
            run_assembly=_run_assembly(advisory=False),
            require_advisory=False,
        )
    )

    assert result.valid is True
    assert result.work_package["advisory_present"] is False
    assert result.work_package["source_proposal_ref"] is None
    assert result.work_package["copilot_advisory"] == {}


def test_missing_advisory_fails_closed_when_required() -> None:
    result = build_correlated_research_work_package(
        _command(run_assembly=_run_assembly(advisory=False))
    )

    assert result.valid is False
    assert "Copilot advisory is required by work-package command" in result.issues


def test_command_is_read_only_and_rejects_string_reference_collections() -> None:
    try:
        _command(execute=True)
    except ValueError as exc:
        assert "execute must remain false" in str(exc)
    else:
        raise AssertionError("execute=True must fail")

    try:
        _command(context_refs="context:not-a-sequence")
    except ValueError as exc:
        assert "sequence of strings" in str(exc)
    else:
        raise AssertionError("string context_refs must fail")


def test_includes_validated_refined_request_as_non_authoritative_hint():
    refined = {
        "schema": "missipy.github.copilot_refined_research_request.v1",
        "handshake_ref": "copilot-framing:handshake-17",
        "request_artifact_ref": "github-request:req-17",
        "initial_advisory_ref": "github-advisory:adv-17",
        "server_response_digest": "6" * 64,
        "concrete_objective": "Analyse les dimensions relationnelles.",
        "expected_result": "Deux analyses et une synthèse.",
        "provided_constraints": ["Rester fondé sur les preuves."],
        "success_criteria": ["Conserver les incertitudes."],
        "scientific_representations": ["Tableau", "Courbe"],
        "trusted": False,
        "usable_as_authority": False,
    }
    result = build_correlated_research_work_package(
        _command(copilot_refined_request=refined)
    )
    assert result.valid is True
    package = result.work_package
    assert package["copilot_refined_request"] == refined
    assert package["refined_request_present"] is True
    assert package["refined_request_used_as_hint_only"] is True
    assert package["request_authoritative"] is True


def test_rejects_refined_request_bound_to_another_authoritative_request():
    refined = {
        "schema": "missipy.github.copilot_refined_research_request.v1",
        "handshake_ref": "copilot-framing:handshake-17",
        "request_artifact_ref": "github-request:other",
        "initial_advisory_ref": "github-advisory:adv-17",
        "server_response_digest": "6" * 64,
        "concrete_objective": "Analyse.",
        "expected_result": "Rapport.",
        "provided_constraints": [],
        "success_criteria": ["Evidence"],
        "scientific_representations": ["Tableau"],
        "trusted": False,
        "usable_as_authority": False,
    }
    result = build_correlated_research_work_package(
        _command(copilot_refined_request=refined)
    )
    assert result.valid is False
    assert "refined request request_artifact_ref mismatch" in result.issues

def test_post_server_orientation_work_package_binds_request_context_and_orientation():
    body = "Question humaine exacte."
    request_sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
    root_issue_ref = "github-frame:newicody/projects/issues/41"
    source_issue_ref = "github-frame:newicody/projects/issues/42"
    result_issue_ref = "github-frame:newicody/projects/issues/108"
    request_artifact_ref = "github-request:newicody/projects:42:request"
    orientation_artifact_ref = (
        "git-artifact:newicody/projects:"
        "autodoc/exchanges/issues/41/cycles/1/sources/42/copilot-orientation.json"
    )
    server_context_artifact_ref = (
        "git-artifact:newicody/projects:"
        "autodoc/exchanges/issues/41/cycles/1/sources/42/server-context.json"
    )
    orientation_sha = "4" * 64
    server_context_sha = "5" * 64
    orientation_body = {
        "problem_formulation": "Reformuler la question à partir du contexte serveur.",
        "guiding_axis": "Conserver les inconnues explicitement.",
        "target_solution_form": "Une proposition vérifiable.",
        "architecture_elements": ["Scheduler observé"],
        "component_responsibilities": ["Le Scheduler observe et décide séparément."],
        "interaction_model": ["La proposition revient par Git."],
        "expected_deliverables": ["Une demande reformulée à relire."],
        "success_criteria": ["La source humaine reste traçable."],
        "laboratory_candidates": ["Aucun laboratoire n'est confirmé par la seule déclaration."],
        "specialist_roles": ["Spécialiste à sélectionner après validation."],
        "capability_requirements": ["Capacité réelle à vérifier."],
        "alternatives_and_tradeoffs": [],
        "open_questions": ["La formulation est-elle acceptée ?"],
    }
    source_proposal_ref = build_copilot_orientation_source_proposal_ref(
        repository="newicody/projects",
        root_issue_ref=root_issue_ref,
        source_issue_ref=source_issue_ref,
        result_issue_ref=result_issue_ref,
        cycle_ordinal=1,
        request_artifact_ref=request_artifact_ref,
        request_sha256=request_sha,
        source_issue_snapshot_artifact_ref="artifact:github-source-issue-snapshot42",
        source_issue_snapshot_sha256="8" * 64,
        orientation_artifact_ref=orientation_artifact_ref,
        orientation_sha256=orientation_sha,
        server_context_artifact_ref=server_context_artifact_ref,
        server_context_sha256=server_context_sha,
    )
    package = {
        "schema": ORIENTATION_WORK_PACKAGE_SCHEMA,
        "work_package_ref": "research-work-package:orientation-42-cycle-1",
        "repository": "newicody/projects",
        "source_issue": {
            "number": 42,
            "url": "https://github.com/newicody/projects/issues/42",
        },
        "root_issue_ref": root_issue_ref,
        "source_issue_ref": source_issue_ref,
        "result_issue_ref": result_issue_ref,
        "cycle_ordinal": 1,
        "authoritative_request": {
            "schema": "missipy.github.authoritative_request.v1",
            "artifact_ref": request_artifact_ref,
            "repository": "newicody/projects",
            "issue_number": 42,
            "issue_url": "https://github.com/newicody/projects/issues/42",
            "body": body,
            "body_sha256": request_sha,
            "request_revision_timestamp": "2026-12-01T10:00:00Z",
            "authoritative": True,
            "advisory_content_embedded": False,
        },
        "correlation_manifest": {
            "schema": "missipy.github.copilot_orientation_correlation_manifest.v1",
            "request_artifact_ref": request_artifact_ref,
            "request_sha256": request_sha,
            "source_issue_snapshot_artifact_ref": "artifact:github-source-issue-snapshot42",
            "source_issue_snapshot_sha256": "8" * 64,
            "orientation_artifact_ref": orientation_artifact_ref,
            "orientation_sha256": orientation_sha,
            "server_context_artifact_ref": server_context_artifact_ref,
            "server_context_sha256": server_context_sha,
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
            "payload_digest": orientation_sha,
            "root_issue_ref": root_issue_ref,
            "source_issue_ref": source_issue_ref,
            "result_issue_ref": result_issue_ref,
            "cycle_ordinal": 1,
            "predecessor_ref": server_context_artifact_ref,
            "predecessor_digest": server_context_sha,
            "server_context_artifact_ref": server_context_artifact_ref,
            "server_context_digest": server_context_sha,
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
    }

    assert verified_copilot_source_proposal_ref_from_work_package(package) == (
        source_proposal_ref
    )
    # SQL provenance omits the body bytes but retains the digest needed for
    # deterministic proposal verification after readback.
    persisted_provenance = deepcopy(package)
    persisted_provenance["authoritative_request"] = {
        key: value
        for key, value in package["authoritative_request"].items()
        if key != "body"
    }
    assert verified_copilot_source_proposal_ref_from_work_package(
        persisted_provenance
    ) == source_proposal_ref

    tampered = deepcopy(persisted_provenance)
    tampered["copilot_orientation"] = {
        **tampered["copilot_orientation"],
        "server_context_digest": "6" * 64,
    }
    try:
        verified_copilot_source_proposal_ref_from_work_package(tampered)
    except CorrelatedResearchWorkPackageError as exc:
        assert "orientation" in str(exc) or "manifest" in str(exc)
    else:
        raise AssertionError("an orientation detached from its server_context was accepted")

    changed_orientation = build_copilot_orientation_source_proposal_ref(
        repository="newicody/projects",
        root_issue_ref=root_issue_ref,
        source_issue_ref=source_issue_ref,
        result_issue_ref=result_issue_ref,
        cycle_ordinal=1,
        request_artifact_ref=request_artifact_ref,
        request_sha256=request_sha,
        source_issue_snapshot_artifact_ref="artifact:github-source-issue-snapshot42",
        source_issue_snapshot_sha256="8" * 64,
        orientation_artifact_ref=orientation_artifact_ref,
        orientation_sha256="7" * 64,
        server_context_artifact_ref=server_context_artifact_ref,
        server_context_sha256=server_context_sha,
    )
    assert changed_orientation != source_proposal_ref

