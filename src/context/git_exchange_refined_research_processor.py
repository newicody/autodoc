"""Turn one refined Git exchange artifact into a durable Scheduler command.

All semantic checks reuse the existing Actions ready-run assembly, scientific
framing validation, admissibility gate, Scheduler intake and PostgreSQL command
authority. This adapter never dispatches a task or starts a laboratory.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any, Mapping

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
if str(_REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "src"))

from context.github_ready_run_research_admissibility_0287 import (  # noqa: E402
    GitHubReadyRunResearchAdmissibilityCommand,
    assemble_ready_run_and_evaluate_research_admissibility,
)
from context.github_research_scheduler_intake_0287 import (  # noqa: E402
    GitHubResearchAutomaticSchedulerPolicy,
    GitHubResearchSchedulerIntakeCommand,
    build_authorized_scheduler_intake_for_admissible_research,
)
from context.github_research_scheduler_command_0287 import (  # noqa: E402
    ResearchExecutionBudget,
    build_typed_github_research_scheduler_command,
)
from context.love_manual_runtime_configuration_0287 import (  # noqa: E402
    load_manual_installed_runtime_settings,
)
from context.love_postgresql_authority_binding_0287 import (  # noqa: E402
    open_love_postgresql_authority,
)
from tools import assemble_fetched_github_research_admissibility_0287 as artifact_loader  # noqa: E402

class GitExchangeRefinedResearchProcessor:
    """Admit one refined request and persist it for the canonical Scheduler."""

    def __init__(
        self, *, repository: str, branch: str, project_config: Path,
        fetch_config: Path, runtime_config: Path,
        work_root: Path = Path(".var/git_exchange/refined-research"),
        max_runs: int = 50, max_artifacts: int = 150,
        max_scheduler_steps: int = 64, max_specialist_visits: int = 10,
        max_wall_time_s: float = 3600.0, priority: int = 60,
        run_process=subprocess.run,
    ) -> None:
        self.repository = repository
        self.branch = branch
        self.project_config = project_config
        self.fetch_config = fetch_config
        self.runtime_config = runtime_config
        self.work_root = work_root
        self.max_runs = max_runs
        self.max_artifacts = max_artifacts
        self.budget = ResearchExecutionBudget(
            max_scheduler_steps=max_scheduler_steps,
            max_specialist_visits=max_specialist_visits,
            max_wall_time_s=max_wall_time_s,
        )
        self.priority = priority
        self.run_process = run_process

    async def __call__(self, refined: Mapping[str, Any]) -> None:
        if refined.get("repository") != self.repository or refined.get("role") != "copilot_refined":
            raise ValueError("refined artifact identity mismatch")
        issue = _positive_int(refined.get("issue_number"), "issue_number")
        cycle = _positive_int(refined.get("cycle_ordinal"), "cycle_ordinal")
        artifact_ref = str(refined.get("artifact_ref", "")).strip()
        payload_digest = str(refined.get("payload_digest", "")).strip()
        created_at = str(refined.get("created_at", "")).strip()
        if not artifact_ref or not payload_digest or not created_at.endswith("Z"):
            raise ValueError("refined artifact must carry artifact_ref, payload_digest and UTC created_at")
        await asyncio.to_thread(
            self._process, issue, cycle, artifact_ref, payload_digest, created_at
        )

    def _process(self, issue: int, cycle: int, refined_artifact_ref: str,
                 refined_payload_digest: str, requested_at: str) -> None:
        run_root = self.work_root / f"issue-{issue}" / f"cycle-{cycle}"
        run_root.mkdir(parents=True, exist_ok=True)
        fetch_report = run_root / "fetch-cycle.json"
        command = [
            sys.executable,
            str(_REPO_ROOT / "tools/run_github_actions_artifact_fetch_once_0287.py"),
            "--project-config", str(self.project_config),
            "--fetch-config", str(self.fetch_config),
            "--report-root", str(run_root / "actions-fetch"),
            "--policy-decision-id", f"policy:git-exchange-refined:{issue}:{cycle}",
            "--max-runs", str(self.max_runs),
            "--max-artifacts", str(self.max_artifacts),
            "--execute", "--format", "json",
        ]
        child = self.run_process(command, cwd=_REPO_ROOT, env=dict(os.environ),
                                 text=True, capture_output=True, check=False)
        if child.returncode:
            raise RuntimeError("Actions artifact fetch failed: " +
                               (child.stderr.strip() or child.stdout.strip()))
        report = _json_object(child.stdout, "Actions fetch report")
        reports = report.get("reports")
        cycle_path = Path(str(reports.get("cycle", ""))) if isinstance(reports, Mapping) else fetch_report
        if not cycle_path.is_absolute():
            cycle_path = (_REPO_ROOT / cycle_path).resolve()
        cycle_data = _read_object(cycle_path, "fetch cycle")
        issues: list[str] = []
        scan_path = artifact_loader._scan_report_path(cycle_data, cycle_path, issues)
        if issues or scan_path is None:
            raise RuntimeError("; ".join(issues) or "artifact scan report missing")
        scan = _read_object(scan_path, "artifact scan")
        state_path = artifact_loader._resolve_state_path(None, scan, cycle_path)
        state = _read_object(state_path, "artifact fetch state") if state_path else {}
        ready_runs = artifact_loader._ready_runs(cycle_data, scan, (), issues)
        if issues:
            raise RuntimeError("; ".join(issues))

        matches: list[tuple[Mapping[str, Any], list[Any]]] = []
        for ready_run in ready_runs:
            loaded, load_issues = artifact_loader._load_ready_run_contents(
                ready_run, state=state, max_artifact_bytes=5 * 1024 * 1024
            )
            if load_issues:
                continue
            request = next((item for item in loaded if item.role == "authoritative_request"), None)
            if request is None:
                continue
            request_payload = _json_object(request.content.decode("utf-8"), "authoritative request")
            if request_payload.get("issue_number") == issue:
                matches.append((ready_run, loaded))
        if len(matches) != 1:
            raise RuntimeError(
                f"expected exactly one fetched ready_run for Issue {issue}, found {len(matches)}"
            )

        ready_run, loaded = matches[0]
        framing = artifact_loader._fetch_git_framing_exchange(
            ready_run=ready_run, artifact_contents=loaded, branch=self.branch,
            cycle_ordinal=cycle,
            work_dir=self.work_root / "framing" / f"issue-{issue}-cycle-{cycle}",
        )
        fetched_refined = framing.get("copilot_refined")
        if not isinstance(fetched_refined, Mapping):
            raise RuntimeError("refined Git exchange artifact is missing")
        if (
            fetched_refined.get("artifact_ref") != refined_artifact_ref
            or fetched_refined.get("payload_digest") != refined_payload_digest
        ):
            raise RuntimeError("refined artifact changed between detection and validation")
        assessment = assemble_ready_run_and_evaluate_research_admissibility(
            GitHubReadyRunResearchAdmissibilityCommand(
                ready_run=ready_run, artifact_contents=tuple(loaded),
                framing_exchange=framing,
                require_scientific_framing_exchange=True,
            )
        )
        assessed = assessment.to_mapping()
        if not assessed.get("valid") or not assessed.get("admissible"):
            raise RuntimeError(
                "refined research request rejected by admissibility: " +
                "; ".join(assessed.get("issues", ()))
            )
        intake = build_authorized_scheduler_intake_for_admissible_research(
            GitHubResearchSchedulerIntakeCommand(
                route_candidate=assessed["admissibility"]["route_candidate"],
                requested_at=requested_at,
                policy=GitHubResearchAutomaticSchedulerPolicy(priority=self.priority),
            )
        )
        intake_mapping = intake.to_mapping()
        if not intake.valid or not intake.authorized:
            raise RuntimeError("Scheduler intake rejected: " + "; ".join(intake.issues))
        intake_report = {
            "schema": "missipy.github.research_scheduler_intake_report.v1",
            "valid": True, "status": "scheduler-requests-ready",
            "issues": [], "results": [intake_mapping],
        }
        built = build_typed_github_research_scheduler_command(
            scheduler_intake_report=intake_report, execution_budget=self.budget
        )
        if not built.valid or built.command is None:
            raise RuntimeError("typed Scheduler command rejected: " + "; ".join(built.issues))

        settings = load_manual_installed_runtime_settings(self.runtime_config)
        binding = open_love_postgresql_authority(settings)
        try:
            store = binding.scheduler_command_store
            if store is None:
                raise RuntimeError("PostgreSQL binding has no Scheduler command store")
            stored = store.put_command(built.command)
            state = store.get_state(built.command.command_ref)
            if state is None:
                raise RuntimeError("persisted Scheduler command has no durable state")
            if state.state not in {"pending", "claimed", "running", "completed"}:
                raise RuntimeError(f"persisted Scheduler command entered unexpected state: {state.state}")
        finally:
            binding.close()

def _positive_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value

def _json_object(raw: str, label: str) -> dict[str, Any]:
    value = json.loads(raw)
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be a JSON object")
    return dict(value)

def _read_object(path: Path | None, label: str) -> dict[str, Any]:
    if path is None or not path.is_file():
        raise ValueError(f"{label} not found: {path}")
    return _json_object(path.read_text(encoding="utf-8"), label)

