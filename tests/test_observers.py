"""Tests for Sovereign Observer adapters (Ollama, OpenAI-compat, RapidOCR parsing, HumanOverride)."""

import asyncio
import json
from pathlib import Path
from PIL import Image
import httpx

from shadowproof.core.models import Case, Evidence
from shadowproof.observers.cache import DiskAICache
from shadowproof.observers.factory import ObserverChainFactory
from shadowproof.observers.human import HumanReviewObserver
from shadowproof.observers.ollama import OllamaObserver
from shadowproof.observers.openai_compat import OpenAICompatObserver
from shadowproof.observers.rapidocr_slip import parse_slip_ocr_text
from shadowproof.storage import SQLiteCaseRepository
from datetime import datetime, timezone


def test_parse_slip_ocr_text_high_and_low_confidence():
    lines = [
        "GREEN WEIGHBRIDGE SYSTEMS",
        "SLIP NO: WB-2026-88",
        "DATE: 12/09/2026  TIME: 14:30",
        "VEHICLE: KA 01 EA 4912",
        "GROSS WT: 12,500 KG",
        "TARE WT: 4,500 KG",
        "NET WT: 8,000 KG",
    ]
    fields = parse_slip_ocr_text(lines, confidence=0.91)
    assert fields.legible is True
    assert fields.slip_no == "WB-2026-88"
    assert fields.date == "2026-09-12"
    assert fields.time == "14:30"
    assert fields.vehicle_no == "KA01EA4912"
    assert fields.gross_kg == 12500.0
    assert fields.tare_kg == 4500.0
    assert fields.net_kg == 8000.0

    noisy = parse_slip_ocr_text(["GARBLED TEXT"], confidence=0.35)
    assert noisy.legible is False


def test_ollama_and_openai_compat_mocked_transport(tmp_path, monkeypatch):
    img_p = tmp_path / "photo.jpg"
    Image.new("RGB", (64, 64), (180, 200, 240)).save(img_p, format="JPEG")
    ev = Evidence(id="P1", case_id="c1", kind="photo", filename="photo.jpg", sha256="abcsha1")
    cache = DiskAICache(cache_dir=tmp_path / "cache")

    async def fake_post(self, url, **kwargs):
        if "/api/chat" in str(url):
            return httpx.Response(
                200,
                json={
                    "message": {
                        "content": json.dumps(
                            {
                                "time_of_day": "daylight",
                                "sky_visible": True,
                                "hard_shadows_visible": True,
                                "confidence": 0.92,
                            }
                        )
                    }
                },
                request=httpx.Request("POST", url),
            )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "time_of_day": "night",
                                    "sky_visible": False,
                                    "hard_shadows_visible": False,
                                    "confidence": 0.88,
                                }
                            )
                        }
                    }
                ]
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    ol = OllamaObserver(base_url="http://127.0.0.1:11434", offline_mode=False, cache=cache)
    res_ol = asyncio.run(ol.read_scene(ev, img_p))
    assert res_ol.source == "ai_live"
    assert res_ol.analysis.time_of_day == "daylight"

    # Second call hits disk cache
    res_ol_cached = asyncio.run(ol.read_scene(ev, img_p))
    assert res_ol_cached.source == "ai_cached"

    ev2 = Evidence(id="P2", case_id="c1", kind="photo", filename="photo.jpg", sha256="abcsha2")
    oai = OpenAICompatObserver(base_url="http://127.0.0.1:8080/v1", offline_mode=False, cache=cache)
    res_oai = asyncio.run(oai.read_scene(ev2, img_p))
    assert res_oai.source == "ai_live"
    assert res_oai.analysis.time_of_day == "night"


def test_human_override_observer_and_factory(tmp_path):
    repo = SQLiteCaseRepository(data_dir=tmp_path)
    repo.save_case(
        Case(
            id="c_ovr",
            name="Override Case",
            recycler="Plant",
            plant_lat=13.0,
            plant_lon=77.5,
            capacity_t_per_month=100.0,
            claimed_monthly_t=50.0,
            claimed_bundle_t=5.0,
            period="2026-09",
            origin="user",
            created_at=datetime.now(timezone.utc),
        )
    )
    repo.save_override(
        {
            "case_id": "c_ovr",
            "evidence_id": "P1",
            "check_id": "sun_scene",
            "auditor_name": "Dr. Rao",
            "observed": {
                "time_of_day": "night",
                "sky_visible": False,
                "hard_shadows_visible": False,
                "confidence": 1.0,
            },
            "rationale": "Verified indoor bay lighting manually.",
        }
    )
    img_p = tmp_path / "p1.jpg"
    Image.new("RGB", (64, 64), (200, 200, 200)).save(img_p, format="JPEG")
    ev = Evidence(id="P1", case_id="c_ovr", kind="photo", filename="p1.jpg", sha256="p1sha")

    obs = ObserverChainFactory.from_env(store=repo, offline_mode=True)
    res = asyncio.run(obs.read_scene(ev, img_p))
    assert res.source == "human_override"
    assert res.analysis.time_of_day == "night"
    assert "Dr. Rao" in (res.model or "")
