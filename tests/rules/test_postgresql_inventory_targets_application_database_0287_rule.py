from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_postgresql_inventory_targets_the_application_database() -> None:
    script = (
        ROOT / "tools/introspect_postgresql_readonly.sh"
    ).read_text()
    runbook = (
        ROOT / "doc/runbooks/POSTGRESQL_RESET_AND_REINSTALL.md"
    ).read_text()

    assert "AUTODOC_POSTGRESQL_DATABASE" in script
    assert "${AUTODOC_POSTGRESQL_DATABASE:-autodoc}" in script
    assert "--dbname='$APPLICATION_DATABASE'" in script
    assert "--dbname=postgres" not in script
    assert "le script cible `autodoc` par défaut" in runbook
    assert "read-only SQL" in script
