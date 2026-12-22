from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULE = ROOT / "doc/history/code-rules/0302_llm_access_component_rule.md"
CODE_RULE = ROOT / "doc/history/code-rules/code_rule.md"
COMPONENT = ROOT / "src/context/llm_access_component_0302.py"
CONTRACT = ROOT / "src/contracts/llm_access.py"
SDF = ROOT / "src/context/sdf_research_specialist_component_0301.py"
COMPOSITION = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
RUNTIME = ROOT / "src/inference/openvino_genai_runtime.py"
MODELS = ROOT / "config/language_models.ini"
PATHS = ROOT / "config/paths.ini"
ARCHITECTURE = ROOT / "doc/architecture/DATA_INFERENCE_OBSERVABILITY.md"


def test_llm_access_is_one_cell_component_per_model() -> None:
    rule = RULE.read_text(encoding="utf-8")
    index = CODE_RULE.read_text(encoding="utf-8")
    component = COMPONENT.read_text(encoding="utf-8")
    contract = CONTRACT.read_text(encoding="utf-8")
    sdf = SDF.read_text(encoding="utf-8")
    composition = COMPOSITION.read_text(encoding="utf-8")
    runtime = RUNTIME.read_text(encoding="utf-8")
    models = MODELS.read_text(encoding="utf-8")
    paths = PATHS.read_text(encoding="utf-8")
    architecture = ARCHITECTURE.read_text(encoding="utf-8")

    for token in (
        "Il y a un `LLMAccessComponent` par modèle génératif activé.",
        "son propre `BackendRegistry`",
        "son propre `InferenceAdapter`",
        "ComponentProxy",
        "`model_ref`",
        "spécialistes racines",
        "CELL_MESSAGE",
        "premier consommateur",
        "DataHandle",
        "qualification",
        "experimental",
        "production_qualified",
    ):
        assert token in rule
    assert "0302_llm_access_component_rule.md" in index

    for token in (
        "class LLMAccessComponent(Component)",
        "class LLMAccessModelBinding",
        "BackendRegistry()",
        "InferenceAdapter(",
        "on_cell_message",
        "allowed_caller_component_refs",
        "command.model_ref",
        "build_llm_access_components",
        "cell_binding",
        "LLM_PROMPT_TEXT_SCHEMA",
        "LLM_RESULT_TEXT_SCHEMA",
        "finally:",
        "model_revision",
        "production_qualified",
    ):
        assert token in component
    for token in (
        "class LLMAccessCommand",
        "class LLMAccessResult",
        "LLM_ACCESS_COMMAND_SCHEMA",
        "LLM_ACCESS_RESULT_SCHEMA",
    ):
        assert token in contract
    for token in (
        "LLMAccessCellClient",
        "llm_access_bindings",
        "generate_with_llm",
        "allow_experimental",
        "seen_components",
    ):
        assert token in sdf
    for token in (
        "build_llm_access_components",
        "llm_access_components",
        "ComponentProxy(component, scheduler)",
        "allowed_caller_component_refs=tuple(specialist_descriptors)",
    ):
        assert token in composition
    assert "def name(self) -> str" in runtime
    assert "component_ref = component:llm-access" in models
    assert "qualification = experimental" in models
    assert "model_revision = local-installation-unpinned" in models
    assert "allowed_callers =" not in models
    assert "qwen3_model_dir =" in paths
    assert "LLMAccessComponent" in architecture
    assert "sdf_gateway_not_composed" in architecture
