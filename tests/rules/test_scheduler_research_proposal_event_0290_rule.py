from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVENT = ROOT / "src/contracts/event.py"
SCHEDULER = ROOT / "src/kernel/scheduler.py"
RECEIVER = ROOT / "src/context/git_exchange_server_plan_artifact_receiver.py"
ARCH = ROOT / "doc/architecture/GIT_ARTIFACT_EXCHANGE.md"
RULE = ROOT / "doc/history/code-rules/0290_scheduler_research_proposal_event_rule.md"


def test_research_proposal_is_separate_from_controlproxy_route_request() -> None:
    event = EVENT.read_text(encoding="utf-8")
    scheduler = SCHEDULER.read_text(encoding="utf-8")
    receiver = RECEIVER.read_text(encoding="utf-8")
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert "SCHEDULER_RESEARCH_PROPOSAL" in event
    assert "SCHEDULER_ROUTE_REQUEST" in event
    assert "received_research_proposals" in scheduler
    assert "_SchedulerResearchProposalHandler" in scheduler
    assert "SCHEDULER_RESEARCH_PROPOSAL" in receiver
    assert "SCHEDULER_ROUTE_REQUEST" not in receiver

    for source in (scheduler, receiver, architecture, rule):
        assert "proposal_only" in source
        assert "execution_authorized" in source

    for token in (
        "durable_project_ref",
        "durable_snapshot_ref",
        "durable_revision_ref",
        "scheduler_admission_performed",
        "specialist_execution_started",
    ):
        assert token in scheduler or token in receiver or token in rule


def test_research_proposal_payload_does_not_carry_the_copilot_body() -> None:
    receiver = RECEIVER.read_text(encoding="utf-8")
    assert '"research_proposal":' not in receiver
    assert "payload=proposal" in receiver
