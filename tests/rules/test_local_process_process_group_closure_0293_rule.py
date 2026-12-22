from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/local_process_component_0289.py"
TESTS = ROOT / "tests/context/test_local_process_component_0289.py"
ARCHITECTURE = ROOT / "doc/architecture/LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md"
RULE = ROOT / "doc/history/code-rules/0293_local_process_process_group_closure_rule.md"


def test_local_process_closes_owned_group_and_bounds_pipe_collection() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    tests = TESTS.read_text(encoding="utf-8")
    architecture = ARCHITECTURE.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    for token in (
        "start_new_session=True",
        "_process_group_exists",
        "_wait_for_process_group_exit",
        "signal.SIGTERM",
        "signal.SIGKILL",
        "_collect_output_readers",
        "LocalProcess process group remained alive after SIGKILL",
    ):
        assert token in source
    for token in (
        "test_local_process_terminates_group_when_leader_already_exited",
        "test_local_process_kills_group_when_descendants_ignore_sigterm",
        "test_local_process_fails_closed_when_group_survives_sigkill",
        "test_local_process_bounds_output_reader_drain",
    ):
        assert token in tests
    assert "ne couvre que le groupe initial" in architecture
    assert "Aucun cgroup par tâche" in rule
