"""
Docker-backed sandbox runner.

Threat model: the code being run here was written by an LLM against an
LLM-generated plan, applied to disk by our own code — untrusted in the
same sense as any user-submitted code would be. Two containers are run
per task, not one, specifically to separate a step that legitimately
needs network access (installing dependencies) from the step that must
not have it (running the migrated code's test suite):

  1. INSTALL container — network enabled (has to reach PyPI), otherwise
     identically hardened to the test container.
  2. TEST container — network disabled entirely (`network_disabled=True`).
     Migrated application code has no legitimate reason to make outbound
     network calls during a unit-test run, and disabling it closes off
     an entire class of exfiltration/SSRF concerns from a misbehaving
     or adversarially-prompted editor output.

Both containers additionally run: as a non-root uid, with all Linux
capabilities dropped, with `no-new-privileges`, with a hard memory/CPU/
pids ceiling, and a read-only workspace visible only during tests.
An ephemeral dependency directory bridges the two containers.

`_build_container_kwargs` is deliberately pure (no docker import, no
I/O) so its correctness — the actual security-relevant configuration —
is unit-testable without a Docker daemon. `_run_container` and `run`
are the thin, untested-by-unit-tests layer that actually calls the
Docker SDK.
"""

from __future__ import annotations

import logging
import os
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from app.adapters.target_test_base import TargetTestAdapter
from app.graph.state import TestOutcome, TestResult
from app.sandbox.interface import SandboxRunResult
from app.sandbox.manifests import stage_manifest

# Docker mount destination inside each isolated container. No host temp
# path is opened or shared here. Each invocation gets its own fresh tmpfs.
_CONTAINER_SCRATCH = "/tmp"  # nosec B108
_MAX_CAPTURED_OUTPUT_CHARS = 20_000  # truncate before it ever reaches an LLM prompt or gets stored


class SandboxTimeoutError(RuntimeError):
    pass


@dataclass(frozen=True)
class SandboxLimits:
    memory_limit: str = "512m"
    nano_cpus: int = 1_000_000_000  # 1.0 CPU
    pids_limit: int = 256
    install_timeout_seconds: int = 180
    test_timeout_seconds: int = 300


def _truncate(output: str) -> str:
    if len(output) <= _MAX_CAPTURED_OUTPUT_CHARS:
        return output
    return output[:_MAX_CAPTURED_OUTPUT_CHARS] + "\n... [truncated]"


def _build_container_kwargs(
    *,
    workspace_root: str,
    image: str,
    command: list[str],
    network_disabled: bool,
    limits: SandboxLimits,
) -> dict:
    """
    Pure function: given inputs, returns the exact kwargs dict that
    would be passed to `docker_client.containers.run(**kwargs)`. No
    Docker SDK import, no side effects — safe to unit test directly.
    """
    return {
        "image": image,
        "command": command,
        "working_dir": "/workspace",
        "volumes": {os.path.realpath(workspace_root): {"bind": "/workspace", "mode": "ro"}},
        "network_disabled": network_disabled,
        "mem_limit": limits.memory_limit,
        "nano_cpus": limits.nano_cpus,
        "pids_limit": limits.pids_limit,
        "user": "1000:1000",
        "environment": {"HOME": _CONTAINER_SCRATCH, "PYTHONDONTWRITEBYTECODE": "1"},
        "cap_drop": ["ALL"],
        "security_opt": ["no-new-privileges"],
        "read_only": True,
        "tmpfs": {_CONTAINER_SCRATCH: "rw,nosuid,nodev,size=256m"},
        "detach": True,
        "stdout": True,
        "stderr": True,
    }


class DockerSandboxRunner:
    def __init__(self, limits: SandboxLimits | None = None) -> None:
        self._limits = limits or SandboxLimits()
        self._client = None  # lazily constructed, see _get_client

    def _get_client(self):
        if self._client is None:
            import docker  # lazy import: only needed when actually running a sandbox

            self._client = docker.from_env()
        return self._client

    def _run_container(self, kwargs: dict, timeout_seconds: int) -> tuple[str, int, float]:
        """Runs one container to completion, returns (combined_output, exit_code, duration_seconds)."""
        client = self._get_client()
        start = time.monotonic()
        container = client.containers.run(**kwargs)
        try:
            try:
                result = container.wait(timeout=timeout_seconds)
            except Exception as exc:  # docker-py raises a requests timeout on wait() expiry
                container.kill()
                raise SandboxTimeoutError(f"Sandbox container exceeded {timeout_seconds}s timeout") from exc

            exit_code = result.get("StatusCode", -1)
            output = container.logs(stdout=True, stderr=True).decode("utf-8", errors="replace")
            duration = time.monotonic() - start
            return _truncate(output), exit_code, duration
        finally:
            try:
                container.remove(force=True)
            except Exception:  # noqa: BLE001 — cleanup best-effort, never masks the real result/error
                logging.getLogger(__name__).warning("Could not remove sandbox container %s", container.id)

    def run(
        self, *, workspace_root: str, adapter: TargetTestAdapter, task_id: str | None = None
    ) -> SandboxRunResult:
        if adapter.manifest is None:
            return self._test(workspace_root, adapter, task_id)
        workspace = Path(workspace_root).resolve()
        # Keep the mount within STACKMIGRATE_WORK_DIR, at the same path on
        # both sides of the Docker socket. Never reuse dependencies on retry.
        try:
            with tempfile.TemporaryDirectory(dir=workspace.parent, prefix="deps-") as directory:
                deps = Path(directory)
                stage_manifest(workspace, deps, adapter.manifest)
                uid = getattr(os, "getuid", lambda: 1000)()
                if uid == 0:
                    os.chown(deps, 1000, 1000)
                    uid = 1000
                return self._run_staged(workspace_root, adapter, task_id, directory, uid)
        except (OSError, ValueError) as exc:
            return SandboxRunResult(
                test_result=TestResult(
                    task_id=task_id, outcome=TestOutcome.ERROR,
                    raw_output=f"Dependency setup failed: {exc}", duration_seconds=0.0,
                ),
                setup_output="", setup_succeeded=False,
            )

    def _run_staged(self, workspace_root, adapter, task_id, directory, uid) -> SandboxRunResult:
        install_kwargs = _build_container_kwargs(
            workspace_root=workspace_root,
            image=adapter.base_docker_image,
            command=adapter.install_command(),
            network_disabled=False,
            limits=self._limits,
        )

        install_kwargs["working_dir"] = "/deps"
        install_kwargs["volumes"] = {directory: {"bind": "/deps", "mode": "rw"}}
        install_kwargs["user"] = f"{uid}:{uid}"

        try:
            install_output, install_exit, install_duration = self._run_container(
                install_kwargs, self._limits.install_timeout_seconds
            )
        except SandboxTimeoutError as exc:
            return SandboxRunResult(
                test_result=TestResult(
                    task_id=task_id, outcome=TestOutcome.TIMEOUT, raw_output=str(exc), duration_seconds=0.0
                ),
                setup_output="",
                setup_succeeded=False,
            )

        if install_exit != 0:
            return SandboxRunResult(
                test_result=TestResult(
                    task_id=task_id,
                    outcome=TestOutcome.ERROR,
                    raw_output=install_output,
                    duration_seconds=install_duration,
                ),
                setup_output=install_output,
                setup_succeeded=False,
            )

        return self._test(workspace_root, adapter, task_id, directory, uid, install_output)

    def _test(self, workspace_root, adapter, task_id, directory=None, uid=1000, install_output=""):
        test_kwargs = _build_container_kwargs(
            workspace_root=workspace_root,
            image=adapter.base_docker_image,
            command=adapter.test_command(),
            network_disabled=True,
            limits=self._limits,
        )

        if directory is not None:
            test_kwargs["volumes"][directory] = {"bind": "/deps", "mode": "ro"}
            test_kwargs["user"] = f"{uid}:{uid}"
            test_kwargs["environment"].update({"PYTHONPATH": "/deps/site", "NODE_PATH": "/deps/node_modules"})

        try:
            test_output, test_exit, test_duration = self._run_container(
                test_kwargs, self._limits.test_timeout_seconds
            )
        except SandboxTimeoutError as exc:
            return SandboxRunResult(
                test_result=TestResult(
                    task_id=task_id, outcome=TestOutcome.TIMEOUT, raw_output=str(exc), duration_seconds=0.0
                ),
                setup_output=install_output,
                setup_succeeded=True,
            )

        outcome, failing = adapter.parse_test_output(test_output, test_exit)
        return SandboxRunResult(
            test_result=TestResult(
                task_id=task_id,
                outcome=outcome,
                raw_output=test_output,
                failing_tests=failing,
                duration_seconds=test_duration,
            ),
            setup_output=install_output,
            setup_succeeded=True,
        )
