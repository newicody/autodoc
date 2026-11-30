from __future__ import annotations

import pytest

from context.git_exchange_refined_research_processor import (
    GitExchangeRefinedResearchProcessor,
)


@pytest.mark.asyncio
async def test_refined_artifact_timestamp_is_forwarded_as_stable_intake_time(
    tmp_path,
) -> None:
    processor = GitExchangeRefinedResearchProcessor(
        repository="newicody/projects",
        branch="master",
        project_config=tmp_path / "project.ini",
        fetch_config=tmp_path / "fetch.ini",
        runtime_config=tmp_path / "runtime.ini",
    )
    calls = []

    def capture(issue, cycle, artifact_ref, digest, requested_at):
        calls.append((issue, cycle, artifact_ref, digest, requested_at))

    processor._process = capture
    await processor({
        "repository": "newicody/projects",
        "role": "copilot_refined",
        "issue_number": 17,
        "cycle_ordinal": 2,
        "artifact_ref": "git-artifact:newicody/projects:refined",
        "payload_digest": "a" * 64,
        "created_at": "2026-11-30T12:05:00Z",
    })
    assert calls == [(
        17, 2, "git-artifact:newicody/projects:refined",
        "a" * 64, "2026-11-30T12:05:00Z",
    )]


@pytest.mark.asyncio
async def test_refined_artifact_without_utc_timestamp_fails_closed(tmp_path) -> None:
    processor = GitExchangeRefinedResearchProcessor(
        repository="newicody/projects",
        branch="master",
        project_config=tmp_path / "project.ini",
        fetch_config=tmp_path / "fetch.ini",
        runtime_config=tmp_path / "runtime.ini",
    )
    with pytest.raises(ValueError, match="UTC created_at"):
        await processor({
            "repository": "newicody/projects",
            "role": "copilot_refined",
            "issue_number": 17,
            "cycle_ordinal": 2,
            "artifact_ref": "git-artifact:newicody/projects:refined",
            "payload_digest": "a" * 64,
            "created_at": "2026-11-30T12:05:00+01:00",
        })
