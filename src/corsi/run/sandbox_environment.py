# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Declarative sandbox configuration resolver and shared managed session lifecycle."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from corsi.substrate.sandbox.backends.protocol import IsolationLevel, MountSpec, NetworkMode, SandboxBackend
from corsi.substrate.sandbox.backends.registry import create_backend, isolation_level_for_backend
from corsi.substrate.sandbox.control.ledger import ExecutionLedger
from corsi.substrate.sandbox.control.mailbox import HostMailbox
from corsi.substrate.sandbox.control.runner import SandboxRunner
from corsi.substrate.sandbox.control.session import (
    ManagedSandboxSession,
    active_sandbox_session,
    reset_active_sandbox_session,
    set_active_sandbox_session,
)
from corsi.substrate.sandbox.egress.vault import EgressVaultServer

ImagePolicy = Literal["standard", "audited"]


@dataclass(frozen=True)
class SandboxEnvironmentConfig:
    """Validated user-facing sandbox configuration."""

    backend: str = "os_light"
    runtime: Literal["runc", "runsc"] | None = None
    isolation_level: IsolationLevel = "os_light"
    network: NetworkMode = "egress-gateway"
    image_policy: ImagePolicy = "standard"
    allow_loopback_model: bool = False
    dev_mount_source: bool = False
    source_root: str | None = None

    def dev_mounts(self, target_dir: str = "/project") -> tuple[MountSpec, ...]:
        """Build read-only source mounts when dev_mount_source=True."""
        if not self.dev_mount_source or not self.source_root:
            return ()
        resolved = Path(self.source_root).resolve()
        if not resolved.is_dir():
            raise ValueError(f"Sandbox dev_mount_source root does not exist: {self.source_root!r}")
        return (MountSpec(source=str(resolved), target=target_dir, read_only=True, kind="bind"),)


def resolve_sandbox_environment(
    raw_config: Mapping[str, Any] | None,
    *,
    source_root: str | Path | None = None,
) -> SandboxEnvironmentConfig:
    """Parse and fail-closed validate declarative `sandbox:` configuration."""
    cfg = dict(raw_config or {})
    allowed_keys = {
        "backend",
        "runtime",
        "network",
        "image_policy",
        "allow_loopback_model",
        "dev_mount_source",
    }
    unknown = set(cfg) - allowed_keys
    if unknown:
        raise ValueError(f"Unknown sandbox configuration keys: {sorted(unknown)}")

    backend = str(cfg.get("backend", "os_light")).strip()
    if not backend:
        raise ValueError("sandbox.backend must be a non-empty string")

    raw_runtime = cfg.get("runtime")
    runtime: Literal["runc", "runsc"] | None = None
    if raw_runtime is not None:
        if raw_runtime not in ("runc", "runsc"):
            raise ValueError(f"sandbox.runtime must be 'runc' or 'runsc', got {raw_runtime!r}")
        runtime = raw_runtime

    isolation_level = isolation_level_for_backend(backend, runtime=runtime)

    network = cfg.get("network", "egress-gateway")
    if network not in ("no-network", "egress-gateway"):
        raise ValueError(f"sandbox.network must be 'no-network' or 'egress-gateway', got {network!r}")

    image_policy = cfg.get("image_policy", "standard")
    if image_policy not in ("standard", "audited"):
        raise ValueError(f"sandbox.image_policy must be 'standard' or 'audited', got {image_policy!r}")

    allow_loopback = cfg.get("allow_loopback_model", False)
    if not isinstance(allow_loopback, bool):
        raise ValueError("sandbox.allow_loopback_model must be a boolean")

    dev_mount_source = cfg.get("dev_mount_source", False)
    if not isinstance(dev_mount_source, bool):
        raise ValueError("sandbox.dev_mount_source must be a boolean")

    if image_policy == "audited" and (allow_loopback or dev_mount_source):
        raise ValueError("image_policy='audited' forbids dev fast-lane flags (allow_loopback_model / dev_mount_source)")

    return SandboxEnvironmentConfig(
        backend=backend,
        runtime=runtime,
        isolation_level=isolation_level,
        network=network,
        image_policy=image_policy,
        allow_loopback_model=allow_loopback,
        dev_mount_source=dev_mount_source,
        source_root=str(source_root) if source_root is not None else None,
    )


@contextmanager
def managed_sandbox_session(
    config: SandboxEnvironmentConfig,
    *,
    ledger_path: str | Path,
    backend: SandboxBackend | None = None,
    backend_options: Mapping[str, Any] | None = None,
    vault_host: str | None = None,
    event_log: Any = None,
    mailbox: HostMailbox | None = None,
) -> Iterator[ManagedSandboxSession]:
    """Run one shared ExecutionLedger + EgressVaultServer + SandboxRunner session across executions."""
    options = dict(backend_options or {})
    if config.backend == "docker" and "default_level" not in options:
        options["default_level"] = config.isolation_level
    resolved_backend = backend or create_backend(config.backend, **options)
    ledger = ExecutionLedger(ledger_path)
    vault: EgressVaultServer | None = None
    if config.network == "egress-gateway":
        bind_host = vault_host if vault_host is not None else ("0.0.0.0" if config.backend == "docker" else "127.0.0.1")
        vault = EgressVaultServer(host=bind_host, event_log=event_log)
        vault.start()
    runner = SandboxRunner(resolved_backend, ledger, vault=vault, mailbox=mailbox)
    session = ManagedSandboxSession(
        backend_name=config.backend,
        backend=resolved_backend,
        ledger=ledger,
        vault=vault,
        runner=runner,
        config=config,
    )
    token = set_active_sandbox_session(session)
    try:
        yield session
    finally:
        reset_active_sandbox_session(token)
        if vault is not None:
            vault.stop()
        ledger.close()


__all__ = [
    "ImagePolicy",
    "ManagedSandboxSession",
    "SandboxEnvironmentConfig",
    "active_sandbox_session",
    "managed_sandbox_session",
    "resolve_sandbox_environment",
]
