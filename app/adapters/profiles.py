"""Operator configuration only. Never load profiles from a checkout or request."""

from __future__ import annotations

import os
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.adapters.scoped import ScopedSourceAdapter
from app.adapters.target_synthesis_base import TargetSynthesisAdapter
from app.adapters.target_test_base import TargetTestAdapter
from app.core.text import slugify
from app.graph.state import SemanticUnit, SemanticUnitKind, TestOutcome

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,47}$")]
Extension = Annotated[str, Field(pattern=r"^\.[a-z0-9]{1,12}$")]
Text = Annotated[str, Field(min_length=1, max_length=4000)]


class SourceProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    extensions: list[Extension] = Field(min_length=1)
    guidance: Text

    def reader(self, key: str) -> ScopedSourceAdapter:
        return ScopedSourceAdapter(
            key, key, tuple(self.extensions),
            self.guidance + " Use kind behavior for other modules. Describe the public interface, "
            "state changes, side effects and dependency names in the behavior payload.",
        )


class TargetProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    directory: str = Field(pattern=r"^[a-zA-Z0-9_][a-zA-Z0-9_-]*(/[a-zA-Z0-9_][a-zA-Z0-9_-]*)*$")
    extension: Extension
    guidance: Text
    image: str = Field(pattern=r"^[a-z0-9][a-z0-9./:_-]*(:[A-Za-z0-9_.-]+|@sha256:[0-9a-f]{64})$")
    command: list[Text] = Field(min_length=1, max_length=64)
    success_marker: str = Field(min_length=1, max_length=128)


class Profiles(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sources: dict[Key, SourceProfile] = Field(default_factory=dict)
    targets: dict[Key, TargetProfile] = Field(default_factory=dict)


class ProfileSynthesis(TargetSynthesisAdapter):
    def __init__(self, key: str, profile: TargetProfile):
        self.stack_key = self.display_name = key
        self.profile = profile

    def suggest_target_path(self, unit: SemanticUnit) -> str:
        name = slugify(getattr(unit.payload, "name", "") or unit.id)
        if not name or name[0].isdigit():
            name = "unit_" + name
        return f"{self.profile.directory}/{name}{self.profile.extension}"

    def convention_notes(self, kind: SemanticUnitKind) -> str:
        return f"Implement {kind.value} in {self.stack_key}. {self.profile.guidance}"


class ProfileTests(TargetTestAdapter):
    """Dependencies must already be in a trusted image. No setup network."""

    manifest = None

    def __init__(self, key: str, profile: TargetProfile):
        self.stack_key = self.display_name = key
        self.base_docker_image = profile.image
        self.profile = profile

    def install_command(self) -> list[str]:
        return []

    def test_command(self) -> list[str]:
        return list(self.profile.command)

    def parse_test_output(self, stdout: str, exit_code: int) -> tuple[TestOutcome, list[str]]:
        if exit_code:
            return TestOutcome.FAILED, []
        if self.profile.success_marker not in stdout.splitlines():
            return TestOutcome.ERROR, []
        return TestOutcome.PASSED, []


PROFILES = Profiles.model_validate_json(os.getenv("STACKMIGRATE_PROFILES_JSON") or "{}")
