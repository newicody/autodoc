from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_point5_runbook_uses_the_five_canonical_configuration_files() -> None:
    document = (
        ROOT
        / "doc/history/architecture/POINT5_OPENRC_CGROUP_VERIFICATION_0287.md"
    ).read_text(encoding="utf-8")
    expected = (
        "components.ini",
        "love_installed_runtime.ini",
        "scheduler.ini",
        "language_models.ini",
        "paths.ini",
    )

    for name in expected:
        assert name in document
    assert "Aucun `.var/config/love_installed_runtime.ini` et aucun" in document
    assert "`config/config.ini` ne sont attendus." in document
    assert ".var/config/love_installed_runtime.ini" in document
    assert "config/love_installed_runtime.ini" in document
    assert "section racine" in document
    assert "[postgresql]" in document


def test_point5_runbook_matches_the_installed_openrc_and_cgroup_paths() -> None:
    document = (
        ROOT
        / "doc/history/architecture/POINT5_OPENRC_CGROUP_VERIFICATION_0287.md"
    ).read_text(encoding="utf-8")
    paths = (ROOT / "config/paths.ini").read_text(encoding="utf-8")
    openrc = (ROOT / "contrib/openrc/init.d/autodoc").read_text(
        encoding="utf-8"
    )
    conf = (ROOT / "contrib/openrc/conf.d/autodoc").read_text(
        encoding="utf-8"
    )

    assert "scheduler_cgroup_path = /missipy.autodoc" in paths
    assert "proc_mount_point = /proc" in paths
    assert 'AUTODOC_CGROUP_PATH="/missipy.autodoc"' in conf
    assert 'AUTODOC_CGROUP_MOUNT_POINT="/sys/fs/cgroup"' in conf
    assert 'parent="${mount}${AUTODOC_CGROUP_PATH}"' in openrc
    assert "/sys/fs/cgroup/missipy.autodoc/scheduler" in document
    assert "/sys/fs/cgroup/missipy.autodoc/local-process" in document
    assert "audit_local_process_cgroup_v2.py" in document
    assert "--pid" in document


def test_point5_runbook_preserves_real_evidence_and_resource_boundaries() -> None:
    document = (
        ROOT
        / "doc/history/architecture/POINT5_OPENRC_CGROUP_VERIFICATION_0287.md"
    ).read_text(encoding="utf-8")
    rule = (
        ROOT
        / "doc/history/code-rules/0287_point5_openrc_cgroup_verification_rule.md"
    ).read_text(encoding="utf-8")

    assert "ready_for_component_child: true" in document
    assert "resource_limits_configured: false" in document
    assert "read-only" in document
    assert "processus arbitraire" in document
    assert "populated=0" in document
    assert "ne clôt pas" in document
    assert "Aucun quota absolu" in rule
    assert "Aucun cgroup par tâche" in rule
    assert "aucun effacement manuel" in rule



def test_point5_runbook_requires_explicit_postgresql_schema_migration() -> None:
    document = (
        ROOT
        / "doc/history/architecture/POINT5_OPENRC_CGROUP_VERIFICATION_0287.md"
    ).read_text(encoding="utf-8")
    binding = (
        ROOT / "src/context/love_postgresql_authority_binding_0287.py"
    ).read_text(encoding="utf-8")

    assert "tools/install_postgresql_schema_0287.py" in document
    assert "rc-service autodoc stop" in document
    assert "install_love_postgresql_schema()" in document
    normalized = " ".join(document.split())
    assert "n'exécute aucun DDL" in normalized
    assert "def install_love_postgresql_schema(" in binding
    assert "task_launch_store.initialize_schema()" in binding
