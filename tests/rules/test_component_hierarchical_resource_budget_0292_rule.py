from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "src/contracts/component_hierarchy.py"
REGISTRY = ROOT / "src/kernel/registry.py"
SCHEDULER = ROOT / "src/kernel/scheduler.py"
ARCHITECTURE = ROOT / "doc/architecture/KERNEL_AND_SCHEDULER.md"
AUDIT = ROOT / "tools/audit_local_process_cgroup_v2.py"
RULE = (
    ROOT
    / "doc/history/code-rules/0292_component_hierarchical_resource_budget_rule.md"
)


def test_hierarchical_budget_is_calculated_by_the_existing_registry() -> None:
    contract = CONTRACT.read_text(encoding="utf-8")
    registry = REGISTRY.read_text(encoding="utf-8")
    scheduler = SCHEDULER.read_text(encoding="utf-8")
    architecture = ARCHITECTURE.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    audit = AUDIT.read_text(encoding="utf-8")

    assert "class ComponentResourceBudget" in contract
    assert "effective_resource_budget_for" in contract
    assert "resource_budget" in registry
    assert "effective_component_resource_budget" in scheduler
    assert "cpu_share" in contract
    assert "memory_share" in contract
    assert "io_share" in contract
    assert "pids_share" in contract
    assert "cpu.max" in architecture
    assert "aucun cgroup par tâche" in rule.lower()
    assert "openrc.autodoc" in rule
    assert "missipy.autodoc" in rule
    assert "ancêtre commun" in rule
    assert "delegated_parent_cgroup_procs_not_writable_by_scheduler" in audit
    assert "resource_limits_configured" in audit
    assert "audit_must_run_as_scheduler_user" in audit
    assert "read_only" in audit
    assert "no_internal_process_constraint" in audit
    assert "delegated_parent_procs_readable" in audit
    assert "scheduler_cgroup_procs_readable" in audit
    assert "local_process_cgroup_procs_readable" in audit

    local_process = (
        ROOT / "src/context/local_process_component_0289.py"
    ).read_text(encoding="utf-8")
    launcher = (
        ROOT / "src/context/local_process_cgroup_launcher.py"
    ).read_text(encoding="utf-8")
    assert "_wait_for_cgroup_placement" in local_process
    assert "preexec_fn" not in local_process
    assert "move_process_to_cgroup" in launcher
    assert "os.execvpe" in launcher
    assert "même identité Unix" in rule



def test_openrc_cgroup_lifecycle_places_scheduler_before_privilege_drop() -> None:
    service = (ROOT / "contrib/openrc/init.d/autodoc").read_text(
        encoding="utf-8"
    )
    configuration = (ROOT / "contrib/openrc/conf.d/autodoc").read_text(
        encoding="utf-8"
    )
    runner = (
        ROOT / "tools/run_autonomous_scheduler_openrc_0289.py"
    ).read_text(encoding="utf-8")

    assert 'AUTODOC_CGROUP_PATH="/missipy.autodoc"' in configuration
    assert "autodoc_cgroup_prepare()" in service
    assert "autodoc_cgroup_cleanup()" in service
    assert service.count("autodoc_protect_pidfile_directory || return 1") == 2
    assert 'printf "%s\\n" "$$"' in service
    assert "scheduler/cgroup.procs" in service
    assert "setpriv --reuid=" in service
    assert service.index('printf "%s\\n" "$$"') < service.index(
        "setpriv --reuid="
    )
    assert "stop_post()" in service
    assert "cgroup.kill" in service
    assert "chmod 0660" in service
    assert "PID file must be a root-owned regular file without hard links" in service
    assert 'if [ -L "$pidfile" ]' in service
    assert 'chown root:root "${AUTODOC_RUN_DIR}"' in service
    assert "export AUTODOC_USER AUTODOC_GROUP AUTODOC_PYTHON AUTODOC_ROOT" in service
    assert 'id -u "${AUTODOC_USER}"' in service
    assert 'id -G "$AUTODOC_USER"' in service
    assert 'chown "${AUTODOC_USER}:${AUTODOC_GROUP}" "${AUTODOC_RUN_DIR}"' not in service
    assert "unexpected nested cgroup" in service
    assert "_verify_scheduler_cgroup(delegated_cgroup_path)" in runner
    for control_file in ("cpu.max", "memory.max", "io.max", "pids.max"):
        assert f' > "$parent/{control_file}"' not in service
