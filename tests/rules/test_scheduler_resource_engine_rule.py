from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_initial_resource_engine_does_not_claim_predictive_success() -> None:
    source = (ROOT / "src/kernel/scheduler_resource_engine.py").read_text(
        encoding="utf-8"
    )
    assert "predictive_score: float | None = None" in source
    assert "predictive score is not enabled" in source
    assert "capacity-exhausted" in source
    assert "inventory-missing" in source


def test_scheduler_ini_uses_exponential_retry_and_capacity_only_mode() -> None:
    config = (ROOT / "config/scheduler.ini").read_text(encoding="utf-8")
    assert "base_delay_seconds = 2" in config
    assert "multiplier = 2" in config
    assert "max_delay_seconds = 300" in config
    assert "mode = capacity-only" in config
    assert "require_inventory = true" in config



def test_openrc_launcher_loads_and_passes_scheduler_settings() -> None:
    source = (
        ROOT / "tools/run_github_research_love_openrc_scheduler_0287.py"
    ).read_text(encoding="utf-8")
    assert "load_scheduler_runtime_settings(scheduler_config_path)" in source
    assert '"scheduler_settings": scheduler_settings' in source
    assert 'if "scheduler_settings" not in supported:' in source
