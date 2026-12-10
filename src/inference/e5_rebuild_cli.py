from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TextIO

from .e5_cli_contracts import (
    E5CliModelPolicy,
    E5DiagnosticGatePolicy,
    E5RebuildCommand,
    E5SearchValidationPolicy,
    source_selection_policy_from_cli,
)
from .e5_corpus import (
    E5CorpusBuilder,
    E5CorpusDocument,
    E5CorpusIndex,
    E5CorpusJsonStore,
    E5CorpusPipelineBundle,
)
from .e5_corpus_inspect import (
    E5CorpusDiagnosticGateResult,
    evaluate_e5_corpus_diagnostic_gate,
    inspect_e5_corpus,
)
from .e5_corpus_lock import E5CorpusBuildLock
from .e5_incremental import E5IncrementalBuildStats, E5IncrementalCorpusBuilder
from .e5_pipeline import (
    MultilingualE5SmallPipelineConfig,
    build_multilingual_e5_small_pipeline,
)
from .e5_profile import MULTILINGUAL_E5_SMALL_ENV
from .e5_search_validation import (
    E5SearchValidationQueryResult,
    validate_e5_search_queries,
)
from .e5_sources import SUPPORTED_E5_SOURCE_EXTENSIONS
from .e5_text import E5Text
from .report_io import JsonReportWritePolicy, write_json_report_atomic


class E5CorpusRebuildDiagnosticGateError(ValueError):
    """Erreur contrôlée quand un candidat échoue au diagnostic gate."""


class E5CorpusRebuildSearchValidationError(ValueError):
    """Erreur contrôlée quand le jeu de validation recherche échoue."""


class E5RebuildPipelineBuilder(Protocol):
    """Factory injectable du bundle E5 local pour rebuild sûr."""

    def __call__(
        self,
        config: MultilingualE5SmallPipelineConfig,
    ) -> E5CorpusPipelineBundle:
        """Construit un bundle E5 depuis une configuration explicite."""
        ...


@dataclass(frozen=True, slots=True)
class E5CorpusRebuildValidation:
    """Résultat stable de validation recherche avant promotion."""

    query: str | None = None
    hit_count: int | None = None
    best_score: float | None = None
    query_results: tuple[E5SearchValidationQueryResult, ...] = ()
    min_score: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "query_results", tuple(self.query_results))

    @property
    def search_enabled(self) -> bool:
        return self.query is not None or bool(self.query_results)

    @property
    def query_count(self) -> int:
        if self.query_results:
            return len(self.query_results)
        return 1 if self.query is not None else 0

    @property
    def passed(self) -> bool:
        return all(item.passed for item in self.query_results)

    @property
    def total_hit_count(self) -> int | None:
        if self.query_results:
            return sum(item.hit_count for item in self.query_results)
        return self.hit_count

    @property
    def effective_best_score(self) -> float | None:
        if self.query_results:
            scores = [item.best_score for item in self.query_results if item.best_score is not None]
            return max(scores) if scores else None
        return self.best_score

    @classmethod
    def from_query_results(
        cls,
        query_results: tuple[E5SearchValidationQueryResult, ...],
        *,
        min_score: float | None = None,
    ) -> E5CorpusRebuildValidation:
        """Construit le résumé rebuild depuis un jeu de requêtes validées."""
        first = query_results[0] if len(query_results) == 1 else None
        return cls(
            query=first.query if first is not None else None,
            hit_count=sum(item.hit_count for item in query_results),
            best_score=max((item.best_score for item in query_results if item.best_score is not None), default=None),
            query_results=query_results,
            min_score=min_score,
        )

    def to_json_dict(self) -> dict[str, object | None]:
        return {
            "search_enabled": self.search_enabled,
            "query": self.query,
            "hit_count": self.total_hit_count,
            "best_score": self.effective_best_score,
            "query_count": self.query_count,
            "min_score": self.min_score,
            "passed": self.passed,
            "queries": [item.to_json_dict() for item in self.query_results],
        }

    def to_text_lines(self) -> tuple[str, ...]:
        if not self.search_enabled:
            return ("validation_search: False",)
        lines = ["validation_search: True", f"validation_query_count: {self.query_count}"]
        if self.query is not None:
            lines.append(f"validation_query: {self.query}")
        if self.min_score is not None:
            lines.append(f"validation_min_score: {self.min_score:.8f}")
        total_hit_count = self.total_hit_count
        if total_hit_count is not None:
            lines.append(f"validation_hit_count: {total_hit_count}")
        best_score = self.effective_best_score
        if best_score is not None:
            lines.append(f"validation_best_score: {best_score:.8f}")
        lines.append(f"validation_passed: {self.passed!s}")
        if len(self.query_results) > 1:
            lines.append("validation_queries:")
            for result in self.query_results:
                lines.append(f"  - query: {result.query}")
                lines.append(f"    hit_count: {result.hit_count}")
                lines.append(f"    passed: {result.passed!s}")
                if result.best_score is not None:
                    lines.append(f"    best_score: {result.best_score:.8f}")
        return tuple(lines)


@dataclass(frozen=True, slots=True)
class E5CorpusRebuildCliOutput:
    """Résumé stable d'un rebuild sûr de corpus E5."""

    index: str
    staging: str
    promoted: bool
    model: str
    backend: str
    tokenizer: str
    dimension: int
    size: int
    reused_count: int | None
    embedded_count: int | None
    removed_count: int | None
    validation: E5CorpusRebuildValidation
    diagnostic_gate: E5CorpusDiagnosticGateResult | None = None
    atomic_write: bool = True
    lock_enabled: bool = True
    lock_path: str | None = None

    def to_json_dict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "index": self.index,
            "staging": self.staging,
            "promoted": self.promoted,
            "model": self.model,
            "backend": self.backend,
            "tokenizer": self.tokenizer,
            "dimension": self.dimension,
            "size": self.size,
            "atomic_write": self.atomic_write,
            "lock_enabled": self.lock_enabled,
            "validation": self.validation.to_json_dict(),
        }
        if self.diagnostic_gate is not None:
            data["diagnostic_gate"] = self.diagnostic_gate.to_json_dict()
        if self.lock_path is not None:
            data["lock_path"] = self.lock_path
        if self.reused_count is not None:
            data["reused_count"] = self.reused_count
        if self.embedded_count is not None:
            data["embedded_count"] = self.embedded_count
        if self.removed_count is not None:
            data["removed_count"] = self.removed_count
        return data

    def to_text(self) -> str:
        lines = [
            f"index: {self.index}",
            f"staging: {self.staging}",
            f"promoted: {self.promoted}",
            f"model: {self.model}",
            f"backend: {self.backend}",
            f"tokenizer: {self.tokenizer}",
            f"dimension: {self.dimension}",
            f"size: {self.size}",
            f"atomic_write: {self.atomic_write}",
            f"lock_enabled: {self.lock_enabled}",
        ]
        if self.lock_path is not None:
            lines.append(f"lock_path: {self.lock_path}")
        if self.reused_count is not None:
            lines.append(f"reused_count: {self.reused_count}")
        if self.embedded_count is not None:
            lines.append(f"embedded_count: {self.embedded_count}")
        if self.removed_count is not None:
            lines.append(f"removed_count: {self.removed_count}")
        lines.extend(self.validation.to_text_lines())
        if self.diagnostic_gate is not None:
            lines.extend(_diagnostic_gate_text_lines(self.diagnostic_gate))
        return "\n".join(lines)


def build_rebuild_parser() -> argparse.ArgumentParser:
    """Parser pour le rebuild sûr d'un corpus local."""
    parser = argparse.ArgumentParser(
        prog="missipy-rebuild-e5-corpus",
        description="Reconstruit un corpus E5 via staging, validation puis promotion atomique.",
    )
    _add_common_model_args(parser)
    parser.add_argument("--index", required=True, help="Fichier JSON final du corpus local à reconstruire/promouvoir.")
    parser.add_argument("--staging", default=None, help="Fichier candidat temporaire. Par défaut: voisin caché de --index.")
    parser.add_argument("--passage", action="append", default=[], help="Passage à indexer. Peut être répété.")
    parser.add_argument("--passages-file", default=None, help="Fichier texte contenant un passage par ligne.")
    parser.add_argument("--source-file", action="append", default=[], help="Fichier .md/.markdown/.txt à découper en passages. Peut être répété.")
    parser.add_argument("--source-dir", action="append", default=[], help="Dossier contenant des sources .md/.markdown/.txt à indexer. Peut être répété.")
    parser.add_argument("--source-extensions", default=",".join(SUPPORTED_E5_SOURCE_EXTENSIONS), help="Extensions source séparées par des virgules.")
    parser.add_argument("--no-recursive", action="store_true", help="Ne parcourt pas récursivement les --source-dir.")
    parser.add_argument("--exclude-dir", action="append", default=[], help="Nom de répertoire supplémentaire à ignorer pendant l'ingestion source. Peut être répété.")
    parser.add_argument("--exclude-file-suffix", action="append", default=[], help="Suffixe de fichier supplémentaire à ignorer pendant l'ingestion source. Peut être répété.")
    parser.add_argument("--chunk-chars", type=int, default=1200, help="Taille cible maximale des chunks source en caractères.")
    parser.add_argument("--overlap-paragraphs", type=int, default=0, help="Nombre de paragraphes repris entre deux chunks.")
    parser.add_argument("--validation-query", action="append", default=[], help="Requête rapide exécutée sur le corpus candidat avant promotion. Peut être répétée.")
    parser.add_argument("--validation-queries-file", action="append", default=[], help="Fichier texte contenant une requête de validation par ligne. Peut être répété.")
    parser.add_argument("--validation-min-score", type=float, default=None, help="Score minimal inclusif requis pour chaque requête de validation.")
    parser.add_argument("--validation-limit", type=int, default=1, help="Nombre de hits demandés pendant la validation recherche.")
    parser.add_argument("--min-chunks", type=int, default=None, help="Nombre minimal de chunks requis avant promotion.")
    parser.add_argument("--max-missing-source-metadata", type=int, default=None, help="Nombre maximal de chunks sans métadonnée source_path avant promotion.")
    parser.add_argument("--max-empty-texts", type=int, default=None, help="Nombre maximal de chunks à texte vide tolérés.")
    parser.add_argument("--max-dimension-mismatches", type=int, default=None, help="Nombre maximal de vecteurs dont la dimension diffère de l'index.")
    parser.add_argument("--fail-on-warning", action="store_true", help="Échoue avant promotion si le diagnostic candidat contient des avertissements.")
    parser.add_argument("--dry-run", action="store_true", help="Construit et valide le staging sans le promouvoir vers --index.")
    parser.add_argument("--keep-staging", action="store_true", help="Conserve le staging après échec ou dry-run.")
    parser.add_argument("--no-lock", action="store_true", help="Désactive le verrou fichier du corpus final.")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Format de sortie CLI.")
    parser.add_argument("--report-file", default=None, help="Écrit un rapport JSON stable du rebuild vers ce fichier si le rebuild réussit.")
    return parser


async def run_rebuild_async(
    argv: Sequence[str],
    *,
    stdout: TextIO,
    stderr: TextIO,
    builder: E5RebuildPipelineBuilder = build_multilingual_e5_small_pipeline,
    store: E5CorpusJsonStore | None = None,
) -> int:
    """Reconstruit un corpus local en staging puis promotion contrôlée."""
    raw_args = build_rebuild_parser().parse_args(list(argv))
    try:
        command = _rebuild_command(raw_args)
    except ValueError as exc:
        stderr.write(f"{exc}\n")
        return 2

    target = command.index
    staging = command.staging if command.staging is not None else rebuild_staging_path(target)
    if target.resolve() == staging.resolve():
        stderr.write("--staging must be different from --index\n")
        return 2

    try:
        passages = command.sources.collect_passages()
    except OSError as exc:
        stderr.write(f"missipy-rebuild-e5-corpus failed to read passages: {exc}\n")
        return 1

    if not passages:
        stderr.write("at least one --passage, --passages-file, --source-file or --source-dir entry is required\n")
        return 2

    lock_path: str | None = None
    try:
        json_store = store or E5CorpusJsonStore()
        build_lock = E5CorpusBuildLock(target) if command.lock_enabled else None
        if build_lock is None:
            output = await _rebuild_candidate(command, passages, target, staging, json_store, builder)
        else:
            with build_lock:
                lock_path = str(build_lock.path)
                output = await _rebuild_candidate(command, passages, target, staging, json_store, builder, lock_path=lock_path)
    except E5CorpusRebuildDiagnosticGateError as exc:
        if not command.keep_staging:
            _cleanup_staging(staging)
        stderr.write(f"candidate diagnostic gate failed: {exc}\n")
        return 2
    except E5CorpusRebuildSearchValidationError as exc:
        if not command.keep_staging:
            _cleanup_staging(staging)
        stderr.write(f"candidate search validation failed: {exc}\n")
        return 2
    except Exception as exc:  # noqa: BLE001 - CLI boundary cleans staging and reports rebuild failures
        if not command.keep_staging:
            _cleanup_staging(staging)
        stderr.write(f"missipy-rebuild-e5-corpus failed: {exc}\n")
        return 1

    json_output = output.to_json_dict()
    try:
        write_json_report_atomic(command.report, json_output)
    except OSError as exc:
        stderr.write(f"missipy-rebuild-e5-corpus failed to write report: {exc}\n")
        return 1

    _write_output(stdout, command.output_format, json_output, output.to_text())
    return 0


async def _rebuild_candidate(
    command: E5RebuildCommand,
    passages: Sequence[str | E5Text | E5CorpusDocument],
    target: Path,
    staging: Path,
    json_store: E5CorpusJsonStore,
    builder: E5RebuildPipelineBuilder,
    *,
    lock_path: str | None = None,
) -> E5CorpusRebuildCliOutput:
    bundle = builder(command.model.to_pipeline_config())
    previous_index = json_store.read(target) if target.exists() else None
    index, stats = await _build_index(bundle, passages, previous_index)
    json_store.write_atomic(index, staging, overwrite=True)
    candidate = json_store.read(staging)
    diagnostic_gate = _evaluate_candidate_diagnostic_gate(candidate, command.diagnostic_gate)
    validation_queries = command.validation.collect_queries()
    validation = await _validate_candidate(
        bundle,
        candidate,
        validation_queries,
        command.validation.limit,
        command.validation.min_score,
    )
    promoted = False
    if not command.dry_run:
        staging.replace(target)
        promoted = True
    elif not command.keep_staging:
        _cleanup_staging(staging)
    return E5CorpusRebuildCliOutput(
        index=str(target),
        staging=str(staging),
        promoted=promoted,
        model=candidate.model,
        backend=candidate.backend,
        tokenizer=candidate.tokenizer,
        dimension=candidate.dimension,
        size=candidate.size,
        reused_count=stats.reused_count if stats is not None else None,
        embedded_count=stats.embedded_count if stats is not None else None,
        removed_count=stats.removed_count if stats is not None else None,
        validation=validation,
        diagnostic_gate=diagnostic_gate,
        atomic_write=True,
        lock_enabled=command.lock_enabled,
        lock_path=lock_path,
    )


async def _build_index(
    bundle: E5CorpusPipelineBundle,
    passages: Sequence[str | E5Text | E5CorpusDocument],
    previous_index: E5CorpusIndex | None,
) -> tuple[E5CorpusIndex, E5IncrementalBuildStats | None]:
    if previous_index is None:
        return await E5CorpusBuilder(bundle.pipeline).build(passages, metadata={"builder": "missipy-rebuild-e5-corpus"}), None
    result = await E5IncrementalCorpusBuilder(bundle.pipeline).build(
        passages,
        previous_index=previous_index,
        metadata={"builder": "missipy-rebuild-e5-corpus"},
    )
    return result.index, result.stats


async def _validate_candidate(
    bundle: E5CorpusPipelineBundle,
    index: E5CorpusIndex,
    queries: Sequence[str],
    limit: int,
    min_score: float | None,
) -> E5CorpusRebuildValidation:
    if not queries:
        return E5CorpusRebuildValidation()
    results = await validate_e5_search_queries(bundle.pipeline, index, queries, limit=limit, min_score=min_score)
    failed = tuple(item for item in results if not item.passed)
    if failed:
        failed_queries = ", ".join(item.query for item in failed)
        raise E5CorpusRebuildSearchValidationError(f"queries returned no hits: {failed_queries}")
    return E5CorpusRebuildValidation.from_query_results(results, min_score=min_score)


def _evaluate_candidate_diagnostic_gate(
    candidate: E5CorpusIndex,
    policy: E5DiagnosticGatePolicy,
) -> E5CorpusDiagnosticGateResult | None:
    """Inspecte le candidat et bloque la promotion si les seuils échouent."""
    config = policy.to_config()
    if not config.enabled:
        return None
    diagnostics = inspect_e5_corpus(candidate)
    gate = evaluate_e5_corpus_diagnostic_gate(diagnostics, config)
    if not gate.passed:
        raise E5CorpusRebuildDiagnosticGateError("; ".join(gate.violations))
    return gate


def _diagnostic_gate_text_lines(gate: E5CorpusDiagnosticGateResult) -> tuple[str, ...]:
    lines = [
        "diagnostic_gate:",
        f"  enabled: {gate.enabled!s}",
        f"  passed: {gate.passed!s}",
    ]
    if gate.violations:
        lines.append("  violations:")
        lines.extend(f"    - {item}" for item in gate.violations)
    else:
        lines.append("  violations: none")
    return tuple(lines)


def run_rebuild(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    builder: E5RebuildPipelineBuilder = build_multilingual_e5_small_pipeline,
    store: E5CorpusJsonStore | None = None,
) -> int:
    return asyncio.run(
        run_rebuild_async(
            tuple(argv if argv is not None else sys.argv[1:]),
            stdout=stdout or sys.stdout,
            stderr=stderr or sys.stderr,
            builder=builder,
            store=store,
        )
    )


def rebuild_main(argv: Sequence[str] | None = None) -> int:
    return run_rebuild(argv)


def rebuild_staging_path(index_path: str | Path) -> Path:
    """Chemin de staging voisin utilisé par rebuild sûr."""
    target = Path(index_path)
    if not target.name:
        raise ValueError("E5 rebuild target must have a filename")
    return target.with_name(f".{target.name}.rebuild.json")


def _rebuild_command(args: argparse.Namespace) -> E5RebuildCommand:
    diagnostic_gate = _rebuild_diagnostic_gate_policy(args)
    report_file = Path(args.report_file) if args.report_file is not None else None
    if report_file is not None and not report_file.name:
        raise ValueError("--report-file must target a filename")

    return E5RebuildCommand(
        model=E5CliModelPolicy(
            cli_name="missipy-rebuild-e5-corpus",
            model_dir=args.model_dir,
            device=args.device,
            max_length=args.max_length,
        ),
        sources=source_selection_policy_from_cli(
            passages=args.passage,
            passages_file=args.passages_file,
            source_files=args.source_file,
            source_dirs=args.source_dir,
            source_extensions=args.source_extensions,
            recursive=not args.no_recursive,
            chunk_chars=args.chunk_chars,
            overlap_paragraphs=args.overlap_paragraphs,
            excluded_dir_names=args.exclude_dir,
            excluded_file_suffixes=args.exclude_file_suffix,
        ),
        index=Path(args.index),
        staging=Path(args.staging) if args.staging is not None else None,
        dry_run=args.dry_run,
        keep_staging=args.keep_staging,
        lock_enabled=not args.no_lock,
        output_format=args.format,
        diagnostic_gate=diagnostic_gate,
        validation=E5SearchValidationPolicy(
            queries=tuple(args.validation_query),
            query_files=tuple(Path(item) for item in args.validation_queries_file),
            limit=args.validation_limit,
            min_score=args.validation_min_score,
        ),
        report=JsonReportWritePolicy(path=report_file),
    )


def _rebuild_diagnostic_gate_policy(args: argparse.Namespace) -> E5DiagnosticGatePolicy:
    try:
        return E5DiagnosticGatePolicy(
            min_chunks=args.min_chunks,
            max_missing_source_metadata=args.max_missing_source_metadata,
            max_empty_texts=args.max_empty_texts,
            max_dimension_mismatches=args.max_dimension_mismatches,
            fail_on_warning=args.fail_on_warning,
        )
    except ValueError as exc:
        raise ValueError(_rebuild_cli_error_message(str(exc))) from exc


def _rebuild_cli_error_message(message: str) -> str:
    field_to_option = {
        "min_chunks": "--min-chunks",
        "max_missing_source_metadata": "--max-missing-source-metadata",
        "max_empty_texts": "--max-empty-texts",
        "max_dimension_mismatches": "--max-dimension-mismatches",
    }
    for field, option in field_to_option.items():
        if message.startswith(f"{field} "):
            return option + message[len(field):]
    return message


def _add_common_model_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--model-dir",
        default=None,
        help=f"Dossier du modèle OpenVINO. Par défaut: {MULTILINGUAL_E5_SMALL_ENV} ou config locale.",
    )
    parser.add_argument("--device", default="CPU", help="Device OpenVINO, par exemple CPU ou GPU.")
    parser.add_argument("--max-length", type=int, default=128, help="Longueur maximale de tokenization.")


def _write_output(stdout: TextIO, fmt: str, json_data: dict[str, object], text: str) -> None:
    if fmt == "json":
        stdout.write(json.dumps(json_data, ensure_ascii=False, sort_keys=True))
        stdout.write("\n")
    else:
        stdout.write(text)
        stdout.write("\n")


def _cleanup_staging(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass
