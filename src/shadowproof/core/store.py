"""Unified SQLite WAL CaseStore (preserving backward-compatible CaseStore name)."""

from shadowproof.storage.sqlite_repo import SQLiteCaseRepository

CaseStore = SQLiteCaseRepository

__all__ = ["CaseStore", "SQLiteCaseRepository"]
