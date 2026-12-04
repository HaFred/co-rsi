# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Prepare each registered user QA format using an installed wheel."""

import json
import os
import subprocess

import pytest
import yaml

from corsi.adapters.benchmarks.registration import registration
from tests.integration.experiments.test_user_qa_inputs import _config
from tests.support.paths import PROJECT


@pytest.mark.skipif(
    not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected"
)
def test_wheel_discovers_official_benchmarks_and_loads_only_selected_implementations(tmp_path):
    subprocess.run(
        [os.environ["CORSI_INSTALLED_PYTHON"], "-I", "-c", """
import sys
from importlib.resources import files
from importlib.util import find_spec

from corsi.adapters.benchmarks.binding import resolve_type

assert "adapters.benchmarks.registry" not in sys.modules
assert resolve_type({"module": "pathlib", "name": "Path"}).__name__ == "Path"
assert "adapters.benchmarks.registry" not in sys.modules

from adapters.benchmarks.registry import BENCHMARKS

expected = {
    "aime": (None,),
    "cannbench": ("operator-split", "fixed-operator"),
    "hello_world": (None,),
    "hotpotqa": (None,),
    "kitchen": ("team", "self-play"),
    "musique": (None,),
    "nq": (None,),
    "paper": (None,),
    "searchqa": ("skillopt-hard-f1", "text-em-f1"),
    "tank": (None,),
    "tetris": (None,),
    "triviaqa": (None,),
    "werewolf": (None,),
}
assert set(expected) == set(BENCHMARKS)
assert not any(
    module.startswith("adapters.benchmarks.") and module != "adapters.benchmarks.registry"
    for module in sys.modules
)
resolve_type({"use": "hello_world"})
assert "adapters.benchmarks.cannbench.benchmark" not in sys.modules
for name, variants in expected.items():
    entry = BENCHMARKS[name]
    assert (tuple(entry) if isinstance(entry, dict) else (None,)) == variants
    for variant in variants:
        reference = {"use": name}
        if variant is not None:
            reference["variant"] = variant
        if name in {"aime", "hotpotqa", "musique", "nq", "searchqa", "triviaqa"}:
            reference["config"] = {"manifest": "dataset/manifest.json"}
        component = resolve_type(reference)
        assert component.__module__.startswith("adapters.benchmarks.")
        assert "site-packages" in sys.modules[component.__module__].__file__
assert find_spec("library.benchmarks") is None
assert find_spec("registry") is None
for game, resource in (
    ("kitchen", "action.schema.json"),
    ("tank", "game.json"),
    ("tetris", "game.json"),
    ("werewolf", "runtime.json"),
):
    assert files("adapters.benchmarks.games").joinpath(game, "context", resource).is_file()
"""],
        cwd=tmp_path, check=True, timeout=30,
    )


@pytest.mark.skipif(
    not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected"
)
@pytest.mark.parametrize("name", ("searchqa", "hotpotqa", "nq", "triviaqa", "musique"))
def test_user_qa_registration_and_sources_from_wheel(name, tmp_path):
    python = os.environ["CORSI_INSTALLED_PYTHON"]
    environment = dict(
        os.environ, PYTHONPATH="", OPENAI_API_KEY="local-fixture",
        OPENAI_BASE_URL="https://example.invalid/v1", MODEL_NAME="fixture",
    )
    environment.pop("PYTHONHOME", None)
    fixture = PROJECT / "tests/fixtures/experiment-composition/datasets/local"
    spec = yaml.safe_load((fixture / f"{name}.yaml").read_text())["benchmark"]
    registered = registration(name, spec.get("variant"))
    scoring = registered.dataset_provider().scoring
    lines = (fixture / spec["config"]["splits"]["test"]).read_text().splitlines()
    config = _config(tmp_path, name, scoring, dict(test=[json.loads(line) for line in lines]))
    # The published CLI prepares an external configuration without a source checkout.
    directory = tmp_path / "example"
    command = subprocess.run(
        [python, "-m", "corsi", "prepare", "--config", str(config), "--output", str(directory),
         "--offline", "--format", "json"],
        cwd=tmp_path, env=environment, text=True, capture_output=True, timeout=60,
    )
    assert command.returncode == 0, command.stdout + command.stderr
    manifest = json.loads((directory / "input/dataset/manifest.json").read_text())
    assert manifest["members"] == {"test": ["test-0", "test-1"]}
    assert manifest["scoring"] == scoring
    checked = subprocess.run(
        [python, "-c", """
from importlib import import_module
from importlib.metadata import files
import sys
import corsi
from corsi.adapters.benchmarks.registration import registration

name, variant = sys.argv[1:]
assert 'site-packages' in corsi.__file__
registered = registration(name, variant or None)
assert registered.dataset_provider().local
assert getattr(import_module(registered.module), registered.name)
source = registered.dataset_provider().data.definition()
assert source['benchmark'].lower() == name
if name in ('nq', 'triviaqa'):
    assert source['input_format'].startswith('MRQA v2')
assert any(str(path).endswith('licenses/Third_Party_Open_Source_Software_Notice.txt')
           for path in files('corsi'))
""", name, spec.get("variant", "")],
        cwd=tmp_path, env=environment, text=True, capture_output=True, timeout=30,
    )
    assert checked.returncode == 0, checked.stdout + checked.stderr
