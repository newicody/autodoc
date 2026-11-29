from __future__ import annotations

import subprocess

from tools import install_github_projectv2 as installer


def test_reconciler_preview_never_enables_remote_mutations(monkeypatch, tmp_path):
    captured = {}

    def fake_run(arguments, **kwargs):
        captured["arguments"] = arguments
        captured["env"] = kwargs["env"]
        return subprocess.CompletedProcess(arguments, 0, stdout="{}", stderr="")

    monkeypatch.setattr(installer.subprocess, "run", fake_run)
    installer._run_reconciler(
        config=tmp_path / "projectv2_views.json",
        token="secret-value",
        execute=False,
        token_env="CUSTOM_PROJECT_TOKEN",
    )

    assert captured["env"]["CUSTOM_PROJECT_TOKEN"] == "secret-value"
    assert captured["env"]["AUTODOC_REMOTE_MUTATION_ALLOWED"] == "false"
    assert captured["env"]["AUTODOC_PROJECT_CONFIGURATION_ALLOWED"] == "false"
    assert "--execute" not in captured["arguments"]


def test_reconciler_apply_requires_digest_and_enables_only_project_configuration(monkeypatch, tmp_path):
    captured = {}

    def fake_run(arguments, **kwargs):
        captured["arguments"] = arguments
        captured["env"] = kwargs["env"]
        return subprocess.CompletedProcess(arguments, 0, stdout="{}", stderr="")

    monkeypatch.setattr(installer.subprocess, "run", fake_run)
    installer._run_reconciler(
        config=tmp_path / "projectv2_views.json",
        token="secret-value",
        execute=True,
        digest="confirmed-digest",
    )

    assert captured["env"]["AUTODOC_REMOTE_MUTATION_ALLOWED"] == "true"
    assert captured["env"]["AUTODOC_PROJECT_CONFIGURATION_ALLOWED"] == "true"
    assert "--execute" in captured["arguments"]
    assert captured["arguments"][-1] == "confirmed-digest"
