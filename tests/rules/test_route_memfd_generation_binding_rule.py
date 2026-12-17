from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "src" / "runtime" / "route_memfd_binding.py"
TEST = ROOT / "tests" / "runtime" / "test_route_memfd_binding.py"
ROADMAP = ROOT / "doc" / "ROADMAP.md"
ARCHITECTURE = ROOT / "doc" / "architecture" / "LOCAL_COMMUNICATION_AND_SHARED_MEMORY.md"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_route_memfd_binding_requires_the_exact_active_generation() -> None:
    source = _read(MODULE)
    required = [
        "generation: int",
        "manager: RouteRuntimeManager",
        "consumer_id: str",
        "route_handle_for_generation(",
        "self.route_id",
        "self.generation",
        "_validate_active_generation(binding, lease=lease)",
        'table.get("active_generation") != binding.generation',
        'matching[0].get("state") != "active"',
        'matching[0].get("route_handle") != binding.route_handle',
        'matching[0].get("task_id") != lease.task_id',
    ]
    for phrase in required:
        assert phrase in source


def test_route_memfd_receive_owns_the_generation_reference_until_close() -> None:
    source = _read(MODULE)
    receive = source[source.index("def recv_route_memfd_fds"):]

    receive_at = receive.index("delivery = recv_memfd_fds")
    revalidate_at = receive.index(
        "validate_route_memfd_binding(sock, lease=lease, binding=binding, now=now)",
        receive_at + 1,
    )
    acquire_at = receive.index("RouteGenerationMemfdConsumer.acquire(")
    assert receive_at < revalidate_at < acquire_at

    required = [
        ") -> RouteGenerationMemfdConsumer:",
        "RouteGenerationMemfdConsumer.acquire(",
        "blocks=delivery.blocks",
        "delivery.close()",
        "return consumer",
    ]
    for phrase in required:
        assert phrase in source


def test_route_memfd_generation_binding_covers_drain_and_fd_cleanup() -> None:
    tests = _read(TEST)
    required = [
        "test_route_binding_rejects_lease_for_generation_that_is_no_longer_active",
        "test_route_binding_rejects_lease_for_another_task_on_same_route_generation",
        "test_scm_rights_receive_acquires_generation_until_consumer_closes",
        "test_scm_rights_receive_closes_descriptors_when_drain_wins_acquisition_race",
        "test_scm_rights_receive_revalidates_lease_after_receipt_and_closes_fds",
        "manager.mark_draining(",
        "manager.mark_closed(",
        "os.fstat(received_fds[0])",
    ]
    for phrase in required:
        assert phrase in tests


def test_route_generation_receive_is_documented_without_claiming_openrc_wiring() -> None:
    roadmap = _read(ROADMAP)
    architecture = _read(ARCHITECTURE)
    assert "réception SCM_RIGHTS liée à une génération" in roadmap
    assert "ne construit pas encore ce" in roadmap
    assert "recv_route_memfd_fds()" in architecture
    assert "aucun endpoint/worker" in architecture
