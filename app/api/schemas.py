"""API-facing request/response models — deliberately separate from the internal
MigrationRunConfig TypedDict, since the API surface and the graph's internal
state schema have different concerns (the caller never supplies
local_checkout_path/target_workspace_path, for instance — those are computed
server-side by repo_prep)."""

from __future__ import annotations

import os

from pydantic import BaseModel, Field, field_validator, model_validator

from app.adapters.profiles import PROFILES
from app.adapters.registry import get_source_adapter
from app.adapters.target_registry import get_target_synthesis_adapter, get_target_test_adapter


class MigrationRequest(BaseModel):
    source_repo_url: str
    source_ref: str = "main"
    source_stack: str = Field(description="Source adapter registry key, e.g. 'springboot'")
    target_stack: str = Field(description="Target adapter registry key, e.g. 'fastapi'")
    scope_description: str = Field(description="e.g. 'migrate the OrderController module only'")
    github_target_repo: str | None = Field(default=None, description="'owner/repo' to open the PR against")
    target_repo_url: str | None = Field(
        default=None, description="Base checkout for the target workspace; omit to scaffold a fresh skeleton"
    )
    require_human_approval_before_pr: bool = True
    max_usd: float = Field(default_factory=lambda: float(os.environ.get("DEFAULT_MAX_USD_PER_RUN", "5.00")))
    max_llm_calls: int = Field(default_factory=lambda: int(os.environ.get("DEFAULT_MAX_LLM_CALLS_PER_RUN", "500")))
    max_wall_clock_seconds: int = Field(
        default_factory=lambda: int(os.environ.get("DEFAULT_MAX_WALL_CLOCK_SECONDS", "3600"))
    )
    max_retry_rounds: int = 5


    @field_validator("source_stack")
    @classmethod
    def source_supported(cls, key: str) -> str:
        get_source_adapter(key)
        return key

    @field_validator("target_stack")
    @classmethod
    def target_supported(cls, key: str) -> str:
        get_target_test_adapter(key)
        get_target_synthesis_adapter(key)
        return key


    @model_validator(mode="after")
    def custom_target_has_tests(self):
        if self.target_stack in PROFILES.targets and not self.target_repo_url:
            raise ValueError("A custom target requires target_repo_url with a compatible test suite")
        return self


class MigrationSubmitResponse(BaseModel):
    run_id: str
    status: str = "queued"


class TaskSummary(BaseModel):
    id: str
    status: str
    target_files: list[str]
    retry_count: int


class PRDraftSummary(BaseModel):
    title: str
    branch_name: str


class PendingApproval(BaseModel):
    """What a reviewer needs to decide on a run that is paused at the approval gate."""

    title: str
    body: str
    branch_name: str
    files: list[str]


class DecisionRequest(BaseModel):
    feedback: str | None = Field(default=None, description="Optional note recorded with the decision")


class MigrationStatusResponse(BaseModel):
    run_id: str
    phase: str | None
    tasks: list[TaskSummary]
    budget_spent_usd: float | None
    budget_max_usd: float | None
    budget_llm_calls_made: int | None = None
    budget_max_llm_calls: int | None = None
    budget_max_wall_clock_seconds: int | None = None
    full_suite_outcome: str | None
    pr_draft: PRDraftSummary | None
    pr_url: str | None
    approval_status: str | None = None
    human_feedback: str | None = None
    pending_approval: PendingApproval | None = None
    error_log_tail: list[str]


class ApproveResponse(BaseModel):
    """Result of approving OR rejecting: `phase` is `done`/`failed` after an approval, `rejected` after a rejection."""

    run_id: str
    phase: str
    pr_url: str | None
