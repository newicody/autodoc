from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol, TextIO

from .e5_pipeline import (
    MultilingualE5SmallPipelineBundle,
    MultilingualE5SmallPipelineConfig,
    build_multilingual_e5_small_pipeline,
)
from .e5_profile import MultilingualE5SmallLocalConfig
from .e5_text import ensure_e5_text
from .embedding_pipeline import OpenVINOEmbeddingPipelineResult


class E5PipelineBuilder(Protocol):
    """Fonction injectable qui construit un bundle E5 exécutable."""

    def __call__(self, config: MultilingualE5SmallPipelineConfig) -> MultilingualE5SmallPipelineBundle:
        """Construit le pipeline depuis une configuration explicite."""
        ...


E5EmbedRole = Literal["auto", "query", "passage"]
E5EmbedOutputFormat = Literal["text", "json"]


@dataclass(frozen=True, slots=True)
class E5EmbedPolicy:
    """Politique immuable d'embedding E5 local."""

    role: E5EmbedRole = "auto"
    model_dir: str | None = None
    device: str = "CPU"
    max_length: int = 128
    preview: int = 8
    output_format: E5EmbedOutputFormat = "text"
    include_full_vector: bool = False

    def __post_init__(self) -> None:
        if self.role not in ("auto", "query", "passage"):
            raise ValueError("--role must be auto, query or passage")
        if not self.device.strip():
            raise ValueError("--device must not be empty")
        if self.max_length <= 0:
            raise ValueError("--max-length must be positive")
        if self.preview < 0:
            raise ValueError("--preview must be >= 0")
        if self.output_format not in ("text", "json"):
            raise ValueError("--format must be text or json")
    def to_pipeline_config(self) -> MultilingualE5SmallPipelineConfig:
        """Construit la configuration déclarative du runtime E5."""
        if not self.model_dir or not self.model_dir.strip():
            raise ValueError(
                "--model-dir is required; supply it from paths.ini or an explicit operator path"
            )
        return MultilingualE5SmallPipelineConfig(
            local=MultilingualE5SmallLocalConfig(
                model_dir=self.model_dir,
                device=self.device,
                max_length=self.max_length,
            ),
            require_model_exists=True,
            metadata={"cli": "missipy-embed-e5"},
        )


@dataclass(frozen=True, slots=True)
class E5EmbedCommand:
    """Intention typée d'embedding après parsing CLI."""

    text: str
    policy: E5EmbedPolicy = E5EmbedPolicy()

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError("text must not be empty")


@dataclass(frozen=True, slots=True)
class E5CliOutput:
    """Projection stable d'un résultat embedding vers la CLI."""

    text: str
    model: str
    backend: str
    tokenizer: str
    dimension: int
    normalized: bool
    l2_norm: float
    values_preview: tuple[float, ...]
    values: tuple[float, ...] | None
    model_path: str
    device: str

    @classmethod
    def from_result(
        cls,
        result: OpenVINOEmbeddingPipelineResult,
        bundle: MultilingualE5SmallPipelineBundle,
        *,
        preview_size: int,
        include_values: bool,
    ) -> E5CliOutput:
        """Construit une sortie CLI depuis le résultat pipeline."""

        if preview_size < 0:
            raise ValueError("preview_size must be >= 0")
        values = result.vector.values
        return cls(
            text=result.text,
            model=result.model,
            backend=result.backend,
            tokenizer=result.tokenizer_name,
            dimension=result.vector.dimension,
            normalized=result.vector.normalized,
            l2_norm=result.vector.l2_norm,
            values_preview=tuple(values[:preview_size]),
            values=values if include_values else None,
            model_path=bundle.summary.model_path,
            device=bundle.summary.device,
        )

    def to_json_dict(self) -> dict[str, object]:
        """Convertit la sortie vers un objet JSON stable."""

        payload: dict[str, object] = {
            "text": self.text,
            "model": self.model,
            "backend": self.backend,
            "tokenizer": self.tokenizer,
            "dimension": self.dimension,
            "normalized": self.normalized,
            "l2_norm": self.l2_norm,
            "values_preview": list(self.values_preview),
            "model_path": self.model_path,
            "device": self.device,
        }
        if self.values is not None:
            payload["values"] = list(self.values)
        return payload

    def to_text(self) -> str:
        """Produit une sortie texte lisible pour le développement."""

        preview = ", ".join(f"{value:.8f}" for value in self.values_preview)
        return "\n".join(
            (
                f"model: {self.model}",
                f"backend: {self.backend}",
                f"tokenizer: {self.tokenizer}",
                f"device: {self.device}",
                f"model_path: {self.model_path}",
                f"dimension: {self.dimension}",
                f"normalized: {self.normalized}",
                f"l2_norm: {self.l2_norm:.8f}",
                f"values_preview: [{preview}]",
            )
        )


def build_parser() -> argparse.ArgumentParser:
    """Construit le parser CLI du test embedding E5 local."""

    parser = argparse.ArgumentParser(
        prog="missipy-embed-e5",
        description="Calcule un embedding local multilingual-e5-small via OpenVINO.",
    )
    parser.add_argument(
        "text",
        help=(
            "Texte à encoder. Si le préfixe E5 'query:' ou 'passage:' est absent, "
            "--role est appliqué."
        ),
    )
    parser.add_argument(
        "--role",
        choices=("auto", "query", "passage"),
        default="auto",
        help=(
            "Rôle E5 à appliquer au texte brut. 'auto' respecte un préfixe existant "
            "et applique 'query:' par défaut."
        ),
    )
    parser.add_argument(
        "--model-dir",
        required=True,
        help="Dossier du modèle OpenVINO exporté, fourni par paths.ini ou explicitement.",
    )
    parser.add_argument("--device", default="CPU", help="Device OpenVINO, par exemple CPU ou GPU.")
    parser.add_argument("--max-length", type=int, default=128, help="Longueur maximale de tokenization.")
    parser.add_argument("--preview", type=int, default=8, help="Nombre de valeurs du vecteur à afficher.")
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Format de sortie.",
    )
    parser.add_argument(
        "--full-vector",
        action="store_true",
        help="Inclure le vecteur complet en JSON. Ignoré en sortie text.",
    )
    return parser


async def run_async(
    argv: Sequence[str],
    *,
    stdout: TextIO,
    stderr: TextIO,
    builder: E5PipelineBuilder = build_multilingual_e5_small_pipeline,
) -> int:
    """Exécute la CLI avec une factory injectable pour les tests."""

    parser = build_parser()
    args = parser.parse_args(list(argv))

    try:
        command = E5EmbedCommand(
            text=args.text,
            policy=E5EmbedPolicy(
                role=args.role,
                model_dir=args.model_dir,
                device=args.device,
                max_length=args.max_length,
                preview=args.preview,
                output_format=args.format,
                include_full_vector=args.full_vector,
            ),
        )
    except ValueError as exc:
        stderr.write(f"{exc}\n")
        return 2

    try:
        output = await _run_embed_command(command, builder)
    except Exception as exc:  # noqa: BLE001 - CLI boundary reports local model/runtime dependency failures
        stderr.write(f"missipy-embed-e5 failed: {exc}\n")
        return 1

    if command.policy.output_format == "json":
        stdout.write(json.dumps(output.to_json_dict(), ensure_ascii=False, sort_keys=True))
        stdout.write("\n")
    else:
        stdout.write(output.to_text())
        stdout.write("\n")
    return 0


async def _run_embed_command(
    command: E5EmbedCommand,
    builder: E5PipelineBuilder,
) -> E5CliOutput:
    """Use-case d'embedding indépendant d'argparse et des flux CLI."""
    role = "query" if command.policy.role == "auto" else command.policy.role
    e5_text = ensure_e5_text(command.text, default_role=role)
    bundle = builder(command.policy.to_pipeline_config())
    result = await bundle.pipeline.embed_text(e5_text.prefixed)
    return E5CliOutput.from_result(
        result,
        bundle,
        preview_size=command.policy.preview,
        include_values=(
            command.policy.include_full_vector and command.policy.output_format == "json"
        ),
    )


def run(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    builder: E5PipelineBuilder = build_multilingual_e5_small_pipeline,
) -> int:
    """Point d'entrée testable synchrone."""

    return asyncio.run(
        run_async(
            tuple(argv if argv is not None else sys.argv[1:]),
            stdout=stdout or sys.stdout,
            stderr=stderr or sys.stderr,
            builder=builder,
        )
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Point d'entrée console."""

    return run(argv)


if __name__ == "__main__":  # pragma: no cover - délégation CLI.
    raise SystemExit(main())
