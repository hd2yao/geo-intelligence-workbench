from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter
from pydantic import Field

from app.core.contracts import (
    BrandInput,
    CaptureEnvelope,
    CompetitorCandidate,
    DemandSignal,
    FactCandidate,
    RetestContract,
    SourceRecord,
    StrictModel,
)
from app.core.demand import assess_prompt_demand
from app.core.diagnostic_contracts import SourceDocument
from app.services.geo_diagnostic_pipeline import run_diagnostic_pipeline
from app.services.geo_core_pipeline import analyze_core_samples, plan_core_analysis


router = APIRouter(prefix="/api/v1/core", tags=["GEO Core"])


class CorePlanRequest(StrictModel):
    brand: BrandInput
    sources: list[SourceRecord] = Field(default_factory=list)
    facts: list[FactCandidate] = Field(default_factory=list)
    competitors: list[CompetitorCandidate] = Field(default_factory=list)
    baseline_limit: Annotated[int, Field(ge=8, le=48)] = 12


class CoreAnalyzeRequest(StrictModel):
    brand: BrandInput
    competitors: list[CompetitorCandidate] = Field(default_factory=list)
    captures: list[CaptureEnvelope] = Field(min_length=1)
    demand_validated: bool = True
    retest_repetitions: Annotated[int, Field(ge=1, le=10)] = 3


class CoreRetestRequest(StrictModel):
    prompt_keys: list[str] = Field(min_length=1)
    platforms: list[str] = Field(min_length=1)
    repetitions: Annotated[int, Field(ge=1, le=10)] = 3


class CoreDemandRequest(StrictModel):
    prompt_keys: list[str] = Field(min_length=1)
    signals: list[DemandSignal] = Field(default_factory=list)


class CoreDiagnosticRequest(StrictModel):
    brand: BrandInput
    competitors: list[CompetitorCandidate] = Field(default_factory=list)
    captures: list[CaptureEnvelope] = Field(min_length=1)
    source_documents: list[SourceDocument] = Field(default_factory=list)
    retest_repetitions: Annotated[int, Field(ge=1, le=10)] = 5


@router.post("/plan")
def create_core_plan(request: CorePlanRequest) -> dict[str, object]:
    return plan_core_analysis(
        brand=request.brand,
        sources=request.sources,
        facts=request.facts,
        competitors=request.competitors,
        baseline_limit=request.baseline_limit,
    )


@router.post("/analyze")
def create_core_analysis(request: CoreAnalyzeRequest) -> dict[str, object]:
    return analyze_core_samples(
        brand=request.brand,
        competitors=request.competitors,
        captures=request.captures,
        demand_validated=request.demand_validated,
        retest_repetitions=request.retest_repetitions,
    )


@router.post("/retest-contract", response_model=RetestContract)
def create_retest_contract(request: CoreRetestRequest) -> RetestContract:
    return RetestContract(
        prompt_keys=sorted(set(request.prompt_keys)),
        platforms=sorted(set(request.platforms)),
        repetitions=request.repetitions,
    )


@router.post("/demand-assess")
def create_demand_assessment(request: CoreDemandRequest) -> dict[str, object]:
    return {
        "assessments": [
            assess_prompt_demand(prompt_key, request.signals)
            for prompt_key in sorted(set(request.prompt_keys))
        ]
    }


@router.post("/diagnose")
def create_diagnostic_analysis(request: CoreDiagnosticRequest) -> dict[str, object]:
    return run_diagnostic_pipeline(
        brand=request.brand,
        competitors=request.competitors,
        captures=request.captures,
        source_documents=request.source_documents,
        retest_repetitions=request.retest_repetitions,
    )
