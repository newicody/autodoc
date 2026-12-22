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
    assert "AUTODOC_REMOTE_MUTATION_ALLOWED" not in captured["env"]
    assert "AUTODOC_PROJECT_CONFIGURATION_ALLOWED" not in captured["env"]
    assert "--execute" not in captured["arguments"]
    assert "--allow-remote-mutation" not in captured["arguments"]
    assert "--allow-project-configuration" not in captured["arguments"]
    assert captured["arguments"][captured["arguments"].index("--token-env") + 1] == "CUSTOM_PROJECT_TOKEN"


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

    assert "AUTODOC_REMOTE_MUTATION_ALLOWED" not in captured["env"]
    assert "AUTODOC_PROJECT_CONFIGURATION_ALLOWED" not in captured["env"]
    assert "--execute" in captured["arguments"]
    assert "--allow-remote-mutation" in captured["arguments"]
    assert "--allow-project-configuration" in captured["arguments"]
    assert captured["arguments"][-1] == "confirmed-digest"
