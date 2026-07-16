import json
from pathlib import Path

from app.core.contracts import (
    BrandInput,
    CompetitorCandidate,
    FactCandidate,
    SourceRecord,
)
from app.core.prompts import generate_prompt_universe, select_baseline_prompts


FIXTURE = Path(__file__).parents[2] / "fixtures" / "geo_core" / "unseen_brand.json"


def _inputs():
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    brand = BrandInput.model_validate(payload["brand"])
    sources = [SourceRecord.model_validate(item) for item in payload["sources"]]
    facts = [
        FactCandidate(
            subject=brand.name,
            predicate="产品",
            value=product,
            source_ids=["src-own-001"],
            status="approved",
            confidence=0.9,
        )
        for product in brand.products
    ]
    competitors = [
        CompetitorCandidate(
            name="净水品牌A",
            origin="seeded",
            relationship="direct",
            review_status="confirmed",
        )
    ]
    return brand, sources, facts, competitors


def test_unseen_brand_generates_a_sourced_multi_intent_prompt_universe() -> None:
    brand, sources, facts, competitors = _inputs()

    prompts = generate_prompt_universe(brand, facts, competitors, sources)

    assert len(prompts) >= 24
    assert len({item.intent for item in prompts}) >= 6
    assert len({item.stable_key for item in prompts}) == len(prompts)
    assert all(item.rationale for item in prompts)
    assert all(item.source_refs for item in prompts)
    assert sum(not item.brand_leakage for item in prompts) >= len(prompts) // 2
    assert all((brand.name in item.text) == item.brand_leakage for item in prompts)


def test_baseline_selection_keeps_twelve_prompts_and_six_intents() -> None:
    brand, sources, facts, competitors = _inputs()
    candidates = generate_prompt_universe(brand, facts, competitors, sources)

    selected = select_baseline_prompts(candidates, limit=12, minimum_intents=6)

    assert len(selected) == 12
    assert len({item.intent for item in selected}) >= 6
    assert any(item.brand_leakage for item in selected)
    assert any(not item.brand_leakage for item in selected)


def test_prompt_generation_does_not_invent_search_volume() -> None:
    brand, sources, facts, competitors = _inputs()

    prompts = generate_prompt_universe(brand, facts, competitors, sources)

    assert all("search_volume" not in item.model_dump() for item in prompts)

