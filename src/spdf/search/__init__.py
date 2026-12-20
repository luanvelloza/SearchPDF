"""Pipes / orchestrator: assembles the pipeline of each subcommand."""

from spdf.discovery import ListFormatError, read_list
from spdf.matching import build_matcher
from spdf.search.config_admin import (
    ConfigFileError,
    ConfigUsageError,
    ExtractRequest,
    ExtractSettings,
    SettingsListing,
    SettingView,
    UpdateOutcome,
    effective_extract_settings,
    get_setting,
    list_settings,
    reset_all,
    reset_setting,
    update_setting,
)
from spdf.search.extract_pipeline import run_extract
from spdf.search.fill_pipeline import (
    NOT_KEPT_MESSAGE,
    FillCapacityError,
    FillNotKeptError,
    FillUsageError,
    run_fill,
    suggested_cap_gb,
)
from spdf.search.find_pipeline import blocking_file, list_file, run_find
from spdf.search.legacy_data import clean_legacy_data
from spdf.search.list_pipeline import (
    list_engines,
    list_guard,
    needs_ocr,
    run_extract_list,
    typed_engine,
)
from spdf.search.list_plan import (
    ListPlan,
    ListUsageError,
    build_list_plan,
    plan_from_rows,
    save_find_list,
)
from spdf.search.ocr_admin import (
    CacheInUseError,
    clear_ocr_cache,
    engine_list,
    engine_name,
    kept_pages,
    ocr_cache_usage,
    ocr_status,
    validate_ocr,
)
from spdf.search.page_view import Highlight, PageView, page_view
from spdf.search.requests import (
    PreparedRun,
    SearchRequest,
    SearchUsageError,
    prepare_extract,
    prepare_fill,
    prepare_find,
)
from spdf.search.workers import default_workers
from spdf.shared import MatchMode


def validate_target(mode: MatchMode, target: str) -> None:
    """Raise ValueError if ``target`` is unusable in ``mode`` (e.g. invalid regex).

    Lets the CLI validate before starting without importing the matching filter.
    """
    build_matcher(mode, target)


__all__ = [
    "CacheInUseError",
    "ConfigFileError",
    "ConfigUsageError",
    "ExtractRequest",
    "ExtractSettings",
    "FillCapacityError",
    "FillNotKeptError",
    "FillUsageError",
    "NOT_KEPT_MESSAGE",
    "Highlight",
    "ListFormatError",
    "ListPlan",
    "ListUsageError",
    "PageView",
    "PreparedRun",
    "SearchRequest",
    "SearchUsageError",
    "SettingView",
    "SettingsListing",
    "UpdateOutcome",
    "blocking_file",
    "build_list_plan",
    "clean_legacy_data",
    "clear_ocr_cache",
    "effective_extract_settings",
    "engine_list",
    "engine_name",
    "get_setting",
    "list_file",
    "list_guard",
    "list_settings",
    "list_engines",
    "needs_ocr",
    "typed_engine",
    "kept_pages",
    "ocr_cache_usage",
    "ocr_status",
    "page_view",
    "plan_from_rows",
    "prepare_extract",
    "prepare_fill",
    "default_workers",
    "prepare_find",
    "read_list",
    "reset_all",
    "reset_setting",
    "run_extract",
    "run_extract_list",
    "run_fill",
    "run_find",
    "save_find_list",
    "suggested_cap_gb",
    "update_setting",
    "validate_ocr",
    "validate_target",
]
