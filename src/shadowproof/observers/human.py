"""Human auditor override observer wrapper."""

from pathlib import Path
from typing import Any

from shadowproof.core.models import Evidence, SlipFields
from shadowproof.observers.protocol import Observer
from shadowproof.observers.schemas import SceneAnalysis, SceneRead, SlipRead


class HumanReviewObserver:
    """Applies persisted human auditor overrides before delegating to the AI/OCR observer."""

    def __init__(self, inner: Observer, store: Any | None = None):
        self.inner = inner
        self.store = store

    def _find_override(self, case_id: str, evidence_id: str, kind: str) -> dict[str, Any] | None:
        if self.store is None or not hasattr(self.store, "get_overrides"):
            return None
        overrides: list[dict[str, Any]] = self.store.get_overrides(case_id)
        for ovr in overrides:
            if ovr.get("evidence_id") == evidence_id and ovr.get("check_id") == kind:
                return ovr
        return None

    async def read_scene(self, evidence: Evidence, path: Path) -> SceneRead:
        ovr = self._find_override(evidence.case_id, evidence.id, "sun_scene")
        if ovr:
            obs = SceneAnalysis.model_validate(ovr["observed"])
            return SceneRead(
                analysis=obs,
                source="human_override",
                model=f"auditor:{ovr.get('auditor_name', 'reviewer')}",
            )
        return await self.inner.read_scene(evidence, path)

    async def read_slip(self, evidence: Evidence, path: Path) -> SlipRead:
        ovr = self._find_override(evidence.case_id, evidence.id, "slip_math")
        if ovr:
            fields = SlipFields.model_validate(ovr["observed"])
            return SlipRead(
                fields=fields,
                source="human_override",
                model=f"auditor:{ovr.get('auditor_name', 'reviewer')}",
            )
        return await self.inner.read_slip(evidence, path)
