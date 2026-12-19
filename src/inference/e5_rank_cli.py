from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, TextIO

from .e5_pipeline import (
    MultilingualE5SmallPipelineBundle,
    MultilingualE5SmallPipelineConfig,
    build_multilingual_e5_small_pipeline,
)
from .e5_profile import MultilingualE5SmallLocalConfig
from .e5_ranker import E5LocalRanker, E5RankedResults
from .e5_text import ensure_e5_text

E5RankOutputFormat = Literal["text", "json"]
DEFAULT_E5_RANK_LIMIT = 10


class E5RankPipelineBuilder(Protocol):
    """Fonction injectable qui construit un bundle E5 exécutable."""

    def __call__(self, config: MultilingualE5SmallPipelineConfig) -> MultilingualE5SmallPipelineBundle:
        """Construit le pipeline E5 depuis une configuration explicite."""
        ...


@dataclass(frozen=True, slots=True)
class E5RankPolicy:
    """Politique immuable de ranking E5 local."""

    model_dir: str | None = None
    device: str = "CPU"
    max_length: int = 128
    limit: int = DEFAULT_E5_RANK_LIMIT
    output_format: E5RankOutputFormat = "text"

    def __post_init__(self) -> None:
        if not self.device.strip():
            raise ValueError("--device must not be empty")
        if self.max_length <= 0:
            raise ValueError("--max-length must be positive")
        if not isinstance(self.limit, int) or isinstance(self.limit, bool) or self.limit <= 0:
            raise ValueError("--limit must be a positive integer")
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
            metadata={"cli": "missipy-rank-e5"},
        )


@dataclass(frozen=True, slots=True)
class E5RankCommand:
    """Intention typée de ranking après parsing et lecture des sources CLI."""

    query: str
    passages: tuple[str, ...]
    policy: E5RankPolicy = E5RankPolicy()

    def __post_init__(self) -> None:
        object.__setattr__(self, "passages", tuple(self.passages))
        if not self.query.strip():
            raise ValueError("query must not be empty")
        if not self.passages:
            raise ValueError("at least one --passage or --passages-file line is required")


@dataclass(frozen=True, slots=True)
class E5RankCliPassageOutput:
    """Projection stable d'un passage classé vers la CLI."""

    rank: int
    score: float
    text: str
    prefixed_text: str
    dimension: int
    normalized: bool
    l2_norm: float

    def to_json_dict(self) -> dict[str, object]:
        """Convertit le passage classé vers un objet JSON stable."""

        return {
            "rank": self.rank,
            "score": self.score,
            "text": self.text,
            "prefixed_text": self.prefixed_text,
            "dimension": self.dimension,
            "normalized": self.normalized,
            "l2_norm": self.l2_norm,
        }


@dataclass(frozen=True, slots=True)
class E5RankCliOutput:
    """Projection stable d'un ranking local vers la CLI."""

    query: str
    prefixed_query: str
    model: str
    backend: str
    tokenizer: str
    model_path: str
    device: str
    result_count: int
    passages: tuple[E5RankCliPassageOutput, ...]

    @classmethod
    def from_results(
        cls,
        results: E5RankedResults,
        bundle: MultilingualE5SmallPipelineBundle,
    ) -> E5RankCliOutput:
        """Construit une sortie CLI depuis un résultat de ranking."""

        query_embedding = results.query_embedding
        passages = tuple(
            E5RankCliPassageOutput(
                rank=item.rank,
                score=item.score,
                text=item.passage.content,
                prefixed_text=item.passage.prefixed,
                dimension=item.embedding.vector.dimension,
                normalized=item.embedding.vector.normalized,
                l2_norm=item.embedding.vector.l2_norm,
            )
            for item in results.passages
        )
        return cls(
            query=results.query.content,
            prefixed_query=results.query.prefixed,
            model=query_embedding.model,
            backend=query_embedding.backend,
            tokenizer=query_embedding.tokenizer_name,
            model_path=bundle.summary.model_path,
            device=bundle.summary.device,
            result_count=len(passages),
            passages=passages,
        )

    def to_json_dict(self) -> dict[str, object]:
        """Convertit le ranking vers un objet JSON stable."""

        return {
            "query": self.query,
            "prefixed_query": self.prefixed_query,
            "model": self.model,
            "backend": self.backend,
            "tokenizer": self.tokenizer,
            "model_path": self.model_path,
            "device": self.device,
            "result_count": self.result_count,
            "passages": [item.to_json_dict() for item in self.passages],
        }

    def to_text(self) -> str:
        """Produit une sortie texte lisible pour le développement."""

        lines = [
            f"query: {self.query}",
            f"prefixed_query: {self.prefixed_query}",
            f"model: {self.model}",
            f"backend: {self.backend}",
            f"tokenizer: {self.tokenizer}",
            f"device: {self.device}",
            f"model_path: {self.model_path}",
            f"result_count: {self.result_count}",
        ]
        for passage in self.passages:
            lines.extend(
                (
                    "",
                    f"#{passage.rank} score={passage.score:.8f}",
                    f"text: {passage.text}",
                    f"prefixed: {passage.prefixed_text}",
                    f"dimension: {passage.dimension}",
                    f"normalized: {passage.normalized}",
                    f"l2_norm: {passage.l2_norm:.8f}",
                )
            )
        return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Construit le parser CLI du ranking local E5."""

    parser = argparse.ArgumentParser(
        prog="missipy-rank-e5",
        description="Classe des passages locaux avec multilingual-e5-small via OpenVINO.",
    )
    parser.add_argument(
        "query",
        help=(
            "Requête à encoder. Si le préfixe E5 'query:' ou 'passage:' est absent, "
            "le rôle query est appliqué."
        ),
    )
    parser.add_argument(
        "--passage",
        action="append",
        default=[],
        help=(
            "Passage candidat. Peut être répété. Si le préfixe E5 est absent, "
            "le rôle passage est appliqué."
        ),
    )
    parser.add_argument(
        "--passages-file",
        default=None,
        help="Fichier texte contenant un passage par ligne. Les lignes vides sont ignorées.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_E5_RANK_LIMIT,
        help=f"Nombre maximal de passages à afficher (défaut : {DEFAULT_E5_RANK_LIMIT}).",
    )
    parser.add_argument(
        "--model-dir",
        default=None,
        help="Dossier du modèle OpenVINO, fourni par paths.ini ou explicitement.",
    )
    parser.add_argument("--device", default="CPU", help="Device OpenVINO, par exemple CPU ou GPU.")
    parser.add_argument("--max-length", type=int, default=128, help="Longueur maximale de tokenization.")
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Format de sortie.",
    )
    return parser


async def run_async(
    argv: Sequence[str],
    *,
    stdout: TextIO,
    stderr: TextIO,
    builder: E5RankPipelineBuilder = build_multilingual_e5_small_pipeline,
) -> int:
    """Exécute la CLI de ranking avec une factory injectable pour les tests."""

    parser = build_parser()
    args = parser.parse_args(list(argv))

    try:
        passages = _collect_passages(args.passage, args.passages_file)
        command = E5RankCommand(
            query=args.query,
            passages=passages,
            policy=E5RankPolicy(
                model_dir=args.model_dir,
                device=args.device,
                max_length=args.max_length,
                limit=args.limit,
                output_format=args.format,
            ),
        )
        if not command.policy.model_dir or not command.policy.model_dir.strip():
            raise ValueError(
                "--model-dir is required; supply it from paths.ini or an explicit operator path"
            )
    except OSError as exc:
        stderr.write(f"missipy-rank-e5 failed to read passages: {exc}\n")
        return 1
    except ValueError as exc:
        stderr.write(f"{exc}\n")
        return 2

    try:
        output = await _run_rank_command(command, builder)
    except Exception as exc:  # noqa: BLE001 - CLI boundary reports local model/runtime dependency failures
        stderr.write(f"missipy-rank-e5 failed: {exc}\n")
        return 1

    if command.policy.output_format == "json":
        stdout.write(json.dumps(output.to_json_dict(), ensure_ascii=False, sort_keys=True))
        stdout.write("\n")
    else:
        stdout.write(output.to_text())
        stdout.write("\n")
    return 0


async def _run_rank_command(
    command: E5RankCommand,
    builder: E5RankPipelineBuilder,
) -> E5RankCliOutput:
    """Use-case de ranking indépendant d'argparse et des flux CLI."""
    query = ensure_e5_text(command.query, default_role="query")
    bundle = builder(command.policy.to_pipeline_config())
    results = await E5LocalRanker(bundle.pipeline).rank(
        query,
        command.passages,
        limit=command.policy.limit,
    )
    return E5RankCliOutput.from_results(results, bundle)


def run(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    builder: E5RankPipelineBuilder = build_multilingual_e5_small_pipeline,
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


def _collect_passages(cli_passages: Sequence[str], passages_file: str | None) -> tuple[str, ...]:
    passages = [item for item in cli_passages if item.strip()]
    if passages_file is not None:
        passages.extend(_read_passages_file(Path(passages_file)))
    return tuple(passages)


def _read_passages_file(path: Path) -> tuple[str, ...]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return tuple(line.strip() for line in lines if line.strip())


if __name__ == "__main__":  # pragma: no cover - délégation CLI.
    raise SystemExit(main())
