"""Structural repository protocol for SHADOWPROOF persistence."""

import asyncio
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from shadowproof.core.models import Case, Evidence


@runtime_checkable
class CaseRepository(Protocol):
    """Persistence contract for cases, evidence, reports, pHash pool, slips, and overrides."""

    def get_lock(self, case_id: str) -> asyncio.Lock:
        ...

    def save_case(self, case: Case) -> None:
        ...

    def get_case(self, case_id: str) -> Case | None:
        ...

    def list_cases(self) -> list[Case]:
        ...

    def save_evidence_list(self, case_id: str, evidence_list: list[Evidence]) -> None:
        ...

    def get_evidence_list(self, case_id: str) -> list[Evidence]:
        ...

    def save_file(self, case_id: str, evidence_id: str, ext: str, file_bytes: bytes) -> Path:
        ...

    def get_file_path(self, case_id: str, evidence_id: str) -> Path | None:
        ...

    def get_thumbnail_path(self, case_id: str, evidence_id: str) -> Path | None:
        ...

    def save_report(self, case_id: str, report_data: dict[str, Any], report_hash: str) -> None:
        ...

    def get_report(self, case_id: str) -> dict[str, Any] | None:
        ...

    def get_report_by_hash(self, report_hash: str) -> dict[str, Any] | None:
        ...

    def get_pool(self) -> list[dict[str, Any]]:
        ...

    async def append_to_pool(self, new_entries: list[dict[str, Any]]) -> None:
        ...

    def register_slips(self, case_id: str, origin: str, entries: list[dict[str, Any]]) -> None:
        ...

    def find_slip_conflicts(self, slip_no_norm: str, exclude_case_id: str) -> list[dict[str, Any]]:
        ...

    def save_override(self, override: dict[str, Any]) -> None:
        ...

    def get_overrides(self, case_id: str) -> list[dict[str, Any]]:
        ...
