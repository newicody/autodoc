from __future__ import annotations

from .adapter import InferenceAdapter
from .backend import DummyInferenceBackend
from .e5_cli import (
    E5CliOutput,
)
from .e5_cli import (
    build_parser as build_e5_cli_parser,
)
from .e5_cli import (
    main as e5_cli_main,
)
from .e5_cli import (
    run as run_e5_cli,
)
from .e5_cli import (
    run_async as run_e5_cli_async,
)
from .e5_corpus import (
    E5CorpusBuilder,
    E5CorpusDocument,
    E5CorpusEmbedding,
    E5CorpusIndex,
    E5CorpusJsonStore,
    E5CorpusSearcher,
    E5CorpusSearchHit,
    E5CorpusSearchResults,
    make_corpus_document_id,
)
from .e5_corpus_cli import (
    E5CorpusBuildCliOutput,
    E5CorpusSearchCliOutput,
)
from .e5_corpus_cli import (
    build_build_parser as build_e5_corpus_cli_parser,
)
from .e5_corpus_cli import (
    build_main as e5_corpus_build_main,
)
from .e5_corpus_cli import (
    build_search_parser as search_e5_corpus_cli_parser,
)
from .e5_corpus_cli import (
    run_build as run_e5_corpus_build_cli,
)
from .e5_corpus_cli import (
    run_search as run_e5_corpus_search_cli,
)
from .e5_corpus_cli import (
    search_main as e5_corpus_search_main,
)
from .e5_corpus_lock import (
    E5CorpusBuildLock,
    E5CorpusBuildLockError,
    E5CorpusBuildLockInfo,
    build_e5_corpus_lock_path,
)
from .e5_incremental import (
    E5IncrementalBuildResult,
    E5IncrementalBuildStats,
    E5IncrementalCorpusBuilder,
    embedding_matches_document,
    make_e5_document_hash,
    reuse_embedding,
)
from .e5_pipeline import (
    MultilingualE5SmallPipelineBuildSummary,
    MultilingualE5SmallPipelineBundle,
    MultilingualE5SmallPipelineConfig,
    MultilingualE5SmallPipelineFactory,
    build_multilingual_e5_small_pipeline,
)
from .e5_profile import (
    MULTILINGUAL_E5_SMALL_DEFAULT_DIR,
    MULTILINGUAL_E5_SMALL_ENV,
    MULTILINGUAL_E5_SMALL_PROFILE_NAME,
    MULTILINGUAL_E5_SMALL_TOKENIZER_NAME,
    MultilingualE5SmallLocalConfig,
)
from .e5_rank_cli import (
    E5RankCliOutput,
    E5RankCliPassageOutput,
)
from .e5_rank_cli import (
    build_parser as build_e5_rank_cli_parser,
)
from .e5_rank_cli import (
    main as e5_rank_cli_main,
)
from .e5_rank_cli import (
    run as run_e5_rank_cli,
)
from .e5_rank_cli import (
    run_async as run_e5_rank_cli_async,
)
from .e5_ranker import (
    E5LocalRanker,
    E5RankedPassage,
    E5RankedResults,
    E5Similarity,
    dot_product,
)
from .e5_rebuild_cli import (
    E5CorpusRebuildCliOutput,
    E5CorpusRebuildValidation,
    rebuild_staging_path,
)
from .e5_rebuild_cli import (
    build_rebuild_parser as rebuild_e5_corpus_cli_parser,
)
from .e5_rebuild_cli import (
    rebuild_main as e5_corpus_rebuild_main,
)
from .e5_rebuild_cli import (
    run_rebuild as run_e5_corpus_rebuild_cli,
)
from .e5_search_report import (
    E5SearchReport,
    E5SearchReportConfig,
    E5SearchReportHit,
    E5SearchSourceContext,
    make_excerpt,
)
from .e5_sources import (
    SUPPORTED_E5_SOURCE_EXTENSIONS,
    E5SourceDocument,
    E5TextChunk,
    chunk_e5_source_document,
    chunk_e5_sources,
    discover_e5_source_files,
    load_e5_corpus_documents_from_sources,
    load_e5_source_documents,
)
from .e5_text import (
    E5_PASSAGE_PREFIX,
    E5_PASSAGE_ROLE,
    E5_QUERY_PREFIX,
    E5_QUERY_ROLE,
    SUPPORTED_E5_TEXT_ROLES,
    E5Text,
    detect_e5_role,
    ensure_e5_text,
)
from .embedding_pipeline import (
    OpenVINOEmbeddingPipeline,
    OpenVINOEmbeddingPipelineConfig,
    OpenVINOEmbeddingPipelineResult,
)
from .embedding_profile import (
    DEFAULT_EMBEDDING_INPUT_NAMES,
    DEFAULT_EMBEDDING_OUTPUT_NAMES,
    SUPPORTED_EMBEDDING_POOLING,
    OpenVINOEmbeddingProfileConfig,
    register_openvino_embedding_profile,
)
from .embedding_raw import (
    OpenVINOEmbeddingOutputAdapter,
    OpenVINOEmbeddingOutputConfig,
    OpenVINOEmbeddingRawInputs,
    OpenVINOEmbeddingVector,
)
from .handlers import InferenceRequestHandler
from .model_profile import (
    SUPPORTED_OPENVINO_TASKS,
    OpenVINOModelProfile,
    OpenVINOModelProfileRegistry,
    OpenVINOModelProfileRegistrySnapshot,
)
from .openvino_backend import (
    OpenVINOBackend,
    OpenVINOBackendConfig,
    OpenVINOBackendError,
    OpenVINOBackendState,
    OpenVINORuntime,
)
from .openvino_factory import (
    OpenVINOBackendBuildResult,
    OpenVINOBackendFactory,
    OpenVINORuntimeFactory,
)
from .openvino_runtime import (
    RealOpenVINORuntime,
    RealOpenVINORuntimeError,
    RealOpenVINORuntimeState,
    RealOpenVINORuntimeUnavailable,
)
from .registry import BackendRegistry, BackendRegistrySnapshot
from .simple_tokenizer import (
    DeterministicTokenizer,
    register_deterministic_test_tokenizer,
)
from .tokenizer_contract import (
    SUPPORTED_TOKENIZER_PADDING,
    SUPPORTED_TOKENIZER_TRUNCATION,
    TextTokenizer,
    TokenizationRequest,
    TokenizationResult,
    TokenizerConfig,
    TokenizerRegistry,
    TokenizerRegistrySnapshot,
)
from .transformers_tokenizer import (
    TransformersAutoTokenizer,
    TransformersTokenizerAdapterConfig,
)

__all__ = [
    "DEFAULT_EMBEDDING_INPUT_NAMES",
    "DEFAULT_EMBEDDING_OUTPUT_NAMES",
    "E5_PASSAGE_PREFIX",
    "E5_PASSAGE_ROLE",
    "E5_QUERY_PREFIX",
    "E5_QUERY_ROLE",
    "MULTILINGUAL_E5_SMALL_DEFAULT_DIR",
    "MULTILINGUAL_E5_SMALL_ENV",
    "MULTILINGUAL_E5_SMALL_PROFILE_NAME",
    "MULTILINGUAL_E5_SMALL_TOKENIZER_NAME",
    "SUPPORTED_E5_SOURCE_EXTENSIONS",
    "SUPPORTED_E5_TEXT_ROLES",
    "SUPPORTED_EMBEDDING_POOLING",
    "SUPPORTED_OPENVINO_TASKS",
    "SUPPORTED_TOKENIZER_PADDING",
    "SUPPORTED_TOKENIZER_TRUNCATION",
    "BackendRegistry",
    "BackendRegistrySnapshot",
    "DeterministicTokenizer",
    "DummyInferenceBackend",
    "E5CliOutput",
    "E5CorpusBuildCliOutput",
    "E5CorpusBuildLock",
    "E5CorpusBuildLockError",
    "E5CorpusBuildLockInfo",
    "E5CorpusBuilder",
    "E5CorpusDocument",
    "E5CorpusEmbedding",
    "E5CorpusIndex",
    "E5CorpusJsonStore",
    "E5CorpusRebuildCliOutput",
    "E5CorpusRebuildValidation",
    "E5CorpusSearchCliOutput",
    "E5CorpusSearchHit",
    "E5CorpusSearchResults",
    "E5CorpusSearcher",
    "E5IncrementalBuildResult",
    "E5IncrementalBuildStats",
    "E5IncrementalCorpusBuilder",
    "E5LocalRanker",
    "E5RankCliOutput",
    "E5RankCliPassageOutput",
    "E5RankedPassage",
    "E5RankedResults",
    "E5SearchReport",
    "E5SearchReportConfig",
    "E5SearchReportHit",
    "E5SearchSourceContext",
    "E5Similarity",
    "E5SourceDocument",
    "E5Text",
    "E5TextChunk",
    "InferenceAdapter",
    "InferenceRequestHandler",
    "MultilingualE5SmallLocalConfig",
    "MultilingualE5SmallPipelineBuildSummary",
    "MultilingualE5SmallPipelineBundle",
    "MultilingualE5SmallPipelineConfig",
    "MultilingualE5SmallPipelineFactory",
    "OpenVINOBackend",
    "OpenVINOBackendBuildResult",
    "OpenVINOBackendConfig",
    "OpenVINOBackendError",
    "OpenVINOBackendFactory",
    "OpenVINOBackendState",
    "OpenVINOEmbeddingOutputAdapter",
    "OpenVINOEmbeddingOutputConfig",
    "OpenVINOEmbeddingPipeline",
    "OpenVINOEmbeddingPipelineConfig",
    "OpenVINOEmbeddingPipelineResult",
    "OpenVINOEmbeddingProfileConfig",
    "OpenVINOEmbeddingRawInputs",
    "OpenVINOEmbeddingVector",
    "OpenVINOModelProfile",
    "OpenVINOModelProfileRegistry",
    "OpenVINOModelProfileRegistrySnapshot",
    "OpenVINORuntime",
    "OpenVINORuntimeFactory",
    "RealOpenVINORuntime",
    "RealOpenVINORuntimeError",
    "RealOpenVINORuntimeState",
    "RealOpenVINORuntimeUnavailable",
    "TextTokenizer",
    "TokenizationRequest",
    "TokenizationResult",
    "TokenizerConfig",
    "TokenizerRegistry",
    "TokenizerRegistrySnapshot",
    "TransformersAutoTokenizer",
    "TransformersTokenizerAdapterConfig",
    "build_e5_cli_parser",
    "build_e5_corpus_cli_parser",
    "build_e5_corpus_lock_path",
    "build_e5_rank_cli_parser",
    "build_multilingual_e5_small_pipeline",
    "chunk_e5_source_document",
    "chunk_e5_sources",
    "detect_e5_role",
    "discover_e5_source_files",
    "dot_product",
    "e5_cli_main",
    "e5_corpus_build_main",
    "e5_corpus_rebuild_main",
    "e5_corpus_search_main",
    "e5_rank_cli_main",
    "embedding_matches_document",
    "ensure_e5_text",
    "load_e5_corpus_documents_from_sources",
    "load_e5_source_documents",
    "make_corpus_document_id",
    "make_e5_document_hash",
    "make_excerpt",
    "rebuild_e5_corpus_cli_parser",
    "rebuild_staging_path",
    "register_deterministic_test_tokenizer",
    "register_openvino_embedding_profile",
    "reuse_embedding",
    "run_e5_cli",
    "run_e5_cli_async",
    "run_e5_corpus_build_cli",
    "run_e5_corpus_rebuild_cli",
    "run_e5_corpus_search_cli",
    "run_e5_rank_cli",
    "run_e5_rank_cli_async",
    "search_e5_corpus_cli_parser",
]
