"""Registry for TargetTestAdapters and TargetSynthesisAdapters — mirrors app/adapters/registry.py."""

from __future__ import annotations

from app.adapters.fastapi_target.synthesis_adapter import FastAPITargetSynthesisAdapter
from app.adapters.fastapi_target.test_adapter import FastAPITargetAdapter
from app.adapters.profiles import PROFILES, ProfileSynthesis, ProfileTests
from app.adapters.target_synthesis_base import TargetSynthesisAdapter
from app.adapters.target_test_base import TargetTestAdapter
from app.adapters.web_targets import ExpressSynthesis, ExpressTests, FlaskSynthesis, FlaskTests

TARGET_TEST_ADAPTERS: dict[str, TargetTestAdapter] = {
    "fastapi": FastAPITargetAdapter(),
    "flask": FlaskTests(),
    "express": ExpressTests(),
}

TARGET_SYNTHESIS_ADAPTERS: dict[str, TargetSynthesisAdapter] = {
    "fastapi": FastAPITargetSynthesisAdapter(),
    "flask": FlaskSynthesis(),
    "express": ExpressSynthesis(),
}


for key, profile in PROFILES.targets.items():
    if key in TARGET_TEST_ADAPTERS or key in TARGET_SYNTHESIS_ADAPTERS:
        raise ValueError(f"Cannot replace built-in target {key}")
    TARGET_SYNTHESIS_ADAPTERS[key] = ProfileSynthesis(key, profile)
    TARGET_TEST_ADAPTERS[key] = ProfileTests(key, profile)


def get_target_test_adapter(stack_key: str) -> TargetTestAdapter:
    try:
        return TARGET_TEST_ADAPTERS[stack_key]
    except KeyError:
        available = ", ".join(sorted(TARGET_TEST_ADAPTERS)) or "(none registered)"
        raise ValueError(
            f"No target test adapter registered for stack '{stack_key}'. Available: {available}"
        )


def get_target_synthesis_adapter(stack_key: str) -> TargetSynthesisAdapter:
    try:
        return TARGET_SYNTHESIS_ADAPTERS[stack_key]
    except KeyError:
        available = ", ".join(sorted(TARGET_SYNTHESIS_ADAPTERS)) or "(none registered)"
        raise ValueError(
            f"No target synthesis adapter registered for stack '{stack_key}'. Available: {available}"
        )
