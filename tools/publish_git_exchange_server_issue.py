"""Create the server response Issue and publish its verified context artifact."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.server_scientific_framing_assessment_0287 import (
    build_server_scientific_framing_assessment,
)
from contracts.copilot_scientific_framing import validate_initial_advisory
from contracts.git_artifact_exchange import (
    LINEAGE_PROOF_SCHEMA,
    artifact_path_v2,
    build_git_exchange_artifact_v2,
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
)
from contracts.server_component_state import ServerComponentStateSnapshot


def _github_cli_environment() -> dict[str, str]:
    allowed = ("PATH", "HOME", "XDG_CONFIG_HOME", "GH_CONFIG_DIR", "GH_HOST", "LANG", "LC_ALL", "TMPDIR", "GH_TOKEN", "GITHUB_TOKEN")
    return {key: os.environ[key] for key in allowed if key in os.environ}


_MAX_ANCESTRY_DEPTH = 32


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _gh_json(
    gh_command: str,
    arguments: Sequence[str],
    *,
    allow_404: bool = False,
) -> Mapping[str, Any] | None:
    completed = subprocess.run(
        [gh_command, "api", *arguments],
        text=True,
        capture_output=True,
        check=False,
        env=_github_cli_environment(),
    )
    if completed.returncode:
        detail = completed.stderr.strip() or "unknown GitHub CLI failure"
        if allow_404 and ("404" in detail or "Not Found" in detail):
            return None
        raise RuntimeError("GitHub API request failed: " + detail)
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub API returned invalid JSON") from exc
    if not isinstance(payload, Mapping):
        raise TypeError("GitHub API response must be an object")
    return payload


def _issue_ref(repository: str, number: int) -> str:
    return "github-frame:" + repository + "/issues/" + str(number)


def _server_issue_marker(
    repository: str,
    root_issue_number: int,
    source_issue_number: int,
    cycle_ordinal: int,
    initial_digest: str,
) -> str:
    identity = ":".join((
        repository,
        str(root_issue_number),
        str(source_issue_number),
        str(cycle_ordinal),
        initial_digest,
    ))
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
    return "autodoc:server-result:" + digest


def _resolve_lineage(
    gh_command: str,
    repository: str,
    source_issue_number: int,
) -> tuple[int, list[dict[str, str]], dict[str, Any]]:
    if "/" not in repository or source_issue_number <= 0:
        raise ValueError("repository and source Issue identity must be valid")
    source = _gh_json(
        gh_command,
        ["repos/" + repository + "/issues/" + str(source_issue_number)],
    )
    if (
        source is None
        or isinstance(source.get("number"), bool)
        or source.get("number") != source_issue_number
    ):
        raise RuntimeError("source Issue could not be verified in the requested repository")
    expected_url = "https://api.github.com/repos/" + repository
    source_url = source.get("repository_url")
    if source_url is not None and str(source_url).rstrip("/") != expected_url:
        raise RuntimeError("source Issue belongs to a different repository")
    owner, name = repository.split("/", 1)
    current = source_issue_number
    visited = {current}
    reverse_edges: list[dict[str, str]] = []
    while True:
        endpoint = "/repos/" + owner + "/" + name + "/issues/" + str(current) + "/parent"
        parent = _gh_json(
            gh_command,
            ["repos/" + repository + "/issues/" + str(current) + "/parent"],
            allow_404=True,
        )
        if parent is None:
            root_number = current
            break
        parent_number = parent.get("number")
        if (
            isinstance(parent_number, bool)
            or not isinstance(parent_number, int)
            or parent_number <= 0
        ):
            raise RuntimeError("GitHub returned an invalid parent Issue identity")
        parent_url = parent.get("repository_url")
        if parent_url is not None and str(parent_url).rstrip("/") != expected_url:
            raise RuntimeError("parent Issue belongs to a different repository")
        if parent_number == current or parent_number in visited:
            raise RuntimeError("GitHub Issue ancestry contains a cycle")
        if len(reverse_edges) >= _MAX_ANCESTRY_DEPTH:
            raise RuntimeError("GitHub Issue ancestry exceeds maximum depth")
        reverse_edges.append({
            "parent_issue_ref": _issue_ref(repository, parent_number),
            "child_issue_ref": _issue_ref(repository, current),
            "verification_endpoint": endpoint,
            "observed_at": _utc_now(),
        })
        visited.add(parent_number)
        current = parent_number
    ancestry = list(reversed(reverse_edges))
    proof = {
        "schema": LINEAGE_PROOF_SCHEMA,
        "verified_at": _utc_now(),
        "source_ancestry": ancestry,
        "result_parent": None,
    }
    return root_number, ancestry, proof


def _format_server_issue_body(
    *,
    source_issue_number: int,
    cycle_ordinal: int,
    marker: str,
    initial_payload: Mapping[str, Any],
    snapshots: tuple[ServerComponentStateSnapshot, ...],
    assessment: Mapping[str, Any],
    artifact_path: str,
) -> str:
    lines = [
        "## Retour du serveur MissiPy",
        "",
        f"Demande source : [#{source_issue_number}]",
        f"Cycle initial : `{cycle_ordinal}`",
        f"Objectif : {initial_payload.get('concrete_objective', 'non précisé')}",
        f"Résultat attendu : {initial_payload.get('expected_result', 'non précisé')}",
        "",
        "Référence d’échange : `" + marker + "`",
        "",
        "Cette Issue est la réponse serveur rattachée à l'Issue racine du projet. "
        "Elle décrit un état observé à la date de collecte ; les propositions "
        "Copilot restent consultatives et ne valent ni admission ni autorisation "
        "d'exécution.",
        "",
        "### État et activité des composants",
    ]
    if not snapshots:
        lines.append("- Aucun instantané de composant n'a été retourné.")
    for snapshot in snapshots:
        lines.extend((
            "",
            f"#### `{snapshot.component_ref}`",
            f"- État : `{snapshot.status}`",
            f"- Disponibilité : `{snapshot.availability}`",
            f"- Fraîcheur : `{snapshot.freshness}`",
            f"- Communication : `{snapshot.communication_status}`",
            f"- Cohérence : `{snapshot.coherence_status}`",
            f"- Observé à : `{snapshot.observed_at}` (source `{snapshot.source_ref}`)",
        ))
        if snapshot.capabilities:
            lines.append("- Capacités déclarées/observées : " + ", ".join(
                f"`{value}`" for value in snapshot.capabilities
            ))
        if snapshot.interfaces:
            lines.append("- Interfaces : " + ", ".join(
                f"`{value}`" for value in snapshot.interfaces
            ))
        if snapshot.reservations:
            lines.append("- Réservations : " + "; ".join(snapshot.reservations))
        if snapshot.supported_representations:
            lines.append("- Représentations prises en charge : " + ", ".join(
                snapshot.supported_representations
            ))
        if snapshot.unsupported_representations:
            lines.append("- Représentations non prises en charge : " + ", ".join(
                snapshot.unsupported_representations
            ))
        if snapshot.report_outline:
            lines.append("- Structure de rapport exposée : " + "; ".join(
                snapshot.report_outline
            ))
        if snapshot.usage_statistics:
            lines.append("- Statistiques : `" + json.dumps(
                dict(snapshot.usage_statistics),
                ensure_ascii=False,
                sort_keys=True,
            ) + "`")
        if snapshot.available_data:
            lines.append("- Données disponibles : " + ", ".join(snapshot.available_data))
        if snapshot.missing_data:
            lines.append("- Données manquantes : " + ", ".join(snapshot.missing_data))
        if snapshot.constraints:
            lines.append("- Contraintes : " + "; ".join(snapshot.constraints))
        if snapshot.assessment:
            lines.append("- Observation : " + snapshot.assessment)
        if snapshot.errors:
            lines.append("- Erreurs : " + "; ".join(snapshot.errors))
    lines.extend((
        "",
        "### Évaluation du cadrage scientifique",
        "",
        str(assessment.get("assessment", "Évaluation non disponible.")),
    ))
    for field, label in (
        ("verified_capabilities", "Capacités vérifiées"),
        ("available_data", "Données disponibles"),
        ("missing_data", "Données manquantes"),
        ("unsupported_representations", "Représentations non prises en charge"),
        ("constraints", "Contraintes et limites"),
    ):
        values = assessment.get(field)
        if isinstance(values, list) and values:
            lines.extend(("", f"**{label}**", *[f"- {value}" for value in values]))
    lines.extend((
        "",
        "### Référence Git Exchange",
        "",
        f"- Artefact canonique : `{artifact_path}`",
        "- Transport : commit Git append-only ; GitHub Actions consomme l'artefact "
        "publié et dépose sa proposition dans Git.",
        "",
        "Les capacités simplement déclarées, les disponibilités inconnues et les "
        "mesures périmées ne sont pas assimilées à des ressources disponibles. "
        "Le Scheduler reste l'autorité d'admission et d'exécution.",
    ))
    return "\n".join(lines) + "\n"


def _ensure_server_issue(
    *,
    gh_command: str,
    repository: str,
    root_issue_number: int,
    source_issue_number: int,
    cycle_ordinal: int,
    initial_digest: str,
    body: str,
) -> Mapping[str, Any]:
    marker = _server_issue_marker(
        repository,
        root_issue_number,
        source_issue_number,
        cycle_ordinal,
        initial_digest,
    )
    query = quote(
        f'repo:{repository} is:issue in:body "{marker}"',
        safe=":/",
    )
    search = _gh_json(
        gh_command,
        [f"search/issues?q={query}&per_page=100"],
    )
    assert search is not None
    items = search.get("items")
    if not isinstance(items, list):
        raise RuntimeError("GitHub Issue search returned no items array")
    matches = [
        item for item in items
        if isinstance(item, Mapping)
        and isinstance(item.get("body"), str)
        and item["body"].count(marker) == 1
        and item.get("repository_url") == (
            "https://api.github.com/repos/" + repository
        )
    ]
    if len(matches) > 1:
        raise RuntimeError("multiple server response Issues share the same idempotency marker")
    if matches:
        issue = matches[0]
    else:
        created = _gh_json(
            gh_command,
            [
                "--method", "POST",
                "repos/" + repository + "/issues",
                "-f", "title=" + (
                    f"[MissiPy] Retour serveur — #{source_issue_number} / cycle {cycle_ordinal}"
                ),
                "-f", "body=" + body,
            ],
        )
        if created is None:
            raise RuntimeError("GitHub did not return the created server response Issue")
        issue = created
    number = issue.get("number")
    database_id = issue.get("id")
    if (
        isinstance(number, bool)
        or not isinstance(number, int)
        or number <= 0
        or isinstance(database_id, bool)
        or not isinstance(database_id, int)
        or database_id <= 0
        or not isinstance(issue.get("html_url"), str)
    ):
        raise RuntimeError("server response Issue has an invalid GitHub identity")
    if issue.get("body") is not None and (
        not isinstance(issue.get("body"), str)
        or issue["body"].count(marker) != 1
    ):
        raise RuntimeError("server response Issue marker is missing or duplicated")
    parent_endpoint = (
        "repos/" + repository + "/issues/" + str(number) + "/parent"
    )
    parent = _gh_json(gh_command, [parent_endpoint], allow_404=True)
    if parent is None:
        _gh_json(
            gh_command,
            [
                "--method", "POST",
                "repos/" + repository + "/issues/" + str(root_issue_number) + "/sub_issues",
                "-F", "sub_issue_id=" + str(database_id),
            ],
        )
        parent = _gh_json(gh_command, [parent_endpoint])
    if parent is None or parent.get("number") != root_issue_number:
        raise RuntimeError("server response Issue is not a direct child of the verified root Issue")
    return issue


def _publish_v2(
    *,
    repository: str,
    branch: str,
    envelope: Mapping[str, Any],
) -> Mapping[str, Any]:
    validate_git_exchange_artifact_v2(envelope)
    if envelope.get("repository") != repository:
        raise ValueError("server_context repository does not match publication request")
    temporary = _REPO_ROOT / ".var" / "state" / "server-context-envelope.json"
    temporary.parent.mkdir(parents=True, exist_ok=True)
    temporary.write_text(
        json.dumps(dict(envelope), ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        completed = subprocess.run(
            [
                sys.executable,
                str(_REPO_ROOT / "tools" / "publish_git_exchange_artifact.py"),
                "--repository", repository,
                "--branch", branch,
                "--v2-envelope", str(temporary),
            ],
            cwd=_REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
            env=_github_cli_environment(),
        )
    finally:
        temporary.unlink(missing_ok=True)
    if completed.returncode:
        raise RuntimeError(
            "server_context Git publication failed: "
            + (completed.stderr.strip() or completed.stdout.strip())
        )
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Git transport returned invalid publication JSON") from exc
    if not isinstance(result, Mapping) or result.get("valid") is not True:
        raise RuntimeError("Git transport did not confirm server_context publication")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--issue-number", type=int, required=True)
    parser.add_argument("--cycle-ordinal", type=int, required=True)
    parser.add_argument("--initial-envelope", type=Path, required=True)
    parser.add_argument("--component-snapshots", type=Path, required=True)
    parser.add_argument("--gh-command", default="gh")
    args = parser.parse_args(argv)
    initial = json.loads(args.initial_envelope.read_text(encoding="utf-8"))
    if not isinstance(initial, Mapping):
        raise TypeError("initial envelope must contain a JSON object")
    validate_git_exchange_artifact(initial)
    if (
        initial.get("repository") != args.repository
        or initial.get("issue_number") != args.issue_number
        or initial.get("cycle_ordinal") != args.cycle_ordinal
        or initial.get("role") != "copilot_initial"
    ):
        raise ValueError("initial artifact identity does not match publication request")
    advisory = initial["payload"]
    validate_initial_advisory(
        {"artifact_ref": advisory.get("request_artifact_ref")},
        advisory,
    )
    raw_snapshots = json.loads(args.component_snapshots.read_text(encoding="utf-8"))
    if not isinstance(raw_snapshots, list):
        raise TypeError("component snapshots must contain an array")
    snapshots = tuple(
        ServerComponentStateSnapshot.from_mapping(item) for item in raw_snapshots
    )
    assessment = build_server_scientific_framing_assessment(snapshots)
    root_number, _ancestry, proof = _resolve_lineage(
        args.gh_command,
        args.repository,
        args.issue_number,
    )
    marker = _server_issue_marker(
        args.repository,
        root_number,
        args.issue_number,
        args.cycle_ordinal,
        str(initial["payload_digest"]),
    )
    result_path = artifact_path_v2(
        root_number,
        args.cycle_ordinal,
        args.issue_number,
        "server_context",
    )
    issue_body = _format_server_issue_body(
        source_issue_number=args.issue_number,
        cycle_ordinal=args.cycle_ordinal,
        marker=marker,
        initial_payload=advisory,
        snapshots=snapshots,
        assessment=assessment,
        artifact_path=result_path,
    )
    server_issue = _ensure_server_issue(
        gh_command=args.gh_command,
        repository=args.repository,
        root_issue_number=root_number,
        source_issue_number=args.issue_number,
        cycle_ordinal=args.cycle_ordinal,
        initial_digest=str(initial["payload_digest"]),
        body=issue_body,
    )
    server_issue_number = int(server_issue["number"])
    server_issue_url = str(server_issue["html_url"])
    payload = {
        "schema": "missipy.github.server_context.v1",
        "request": {
            "initial_artifact_ref": initial.get("artifact_ref"),
            "initial_payload_digest": initial.get("payload_digest"),
            "request_artifact_ref": advisory.get("request_artifact_ref"),
            "request_revision_timestamp": advisory.get("request_revision_timestamp"),
            "objective": advisory.get("concrete_objective"),
            "expected_result": advisory.get("expected_result"),
        },
        "server_issue_number": server_issue_number,
        "server_issue_url": server_issue_url,
        "server_issue_marker": marker,
        "scheduler_component_snapshots": [
            item.to_mapping() for item in snapshots
        ],
        "scientific_framing_assessment": assessment,
        "authority": {
            "context_source": "scheduler_and_registered_components",
            "copilot_is_authority": False,
            "execution_authorized": False,
        },
    }
    parent_endpoint = (
        "/repos/" + args.repository.split("/", 1)[0] + "/"
        + args.repository.split("/", 1)[1]
        + "/issues/" + str(server_issue_number) + "/parent"
    )
    proof["result_parent"] = {
        "parent_issue_ref": _issue_ref(args.repository, root_number),
        "child_issue_ref": _issue_ref(args.repository, server_issue_number),
        "verification_endpoint": parent_endpoint,
        "observed_at": _utc_now(),
    }
    envelope = build_git_exchange_artifact_v2(
        repository=args.repository,
        root_issue_ref=_issue_ref(args.repository, root_number),
        source_issue_ref=_issue_ref(args.repository, args.issue_number),
        result_issue_ref=_issue_ref(args.repository, server_issue_number),
        cycle_ordinal=args.cycle_ordinal,
        role="server_context",
        payload=payload,
        created_at=_utc_now(),
        lineage_proof=proof,
    ).to_mapping()
    validate_git_exchange_artifact_v2(envelope)
    report = _publish_v2(
        repository=args.repository,
        branch=args.branch,
        envelope=envelope,
    )
    sys.stdout.write(json.dumps({
        "schema": "missipy.github.server_context_publication.v1",
        "valid": True,
        "status": report.get("status"),
        "artifact_ref": envelope["artifact_ref"],
        "artifact_path": envelope["artifact_path"],
        "payload_digest": envelope["payload_digest"],
        "root_issue_ref": envelope["root_issue_ref"],
        "source_issue_ref": envelope["source_issue_ref"],
        "result_issue_ref": envelope["result_issue_ref"],
        "server_issue_number": server_issue_number,
        "server_issue_url": server_issue_url,
        "server_issue_marker": marker,
    }, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
