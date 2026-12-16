# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate shipped and historical Paper Recipe bindings."""

import pytest
import yaml

from corsi.kernel.recipe import normalize_recipe
from tests.support.paths import PROJECT

SCENARIO = PROJECT / "examples" / "paper_refinement"


pytestmark = pytest.mark.unit


def test_recipe_normalizes_as_shipped():
    text = (SCENARIO / "recipe.yaml").read_text()
    assert "api_key:" not in text  # keys via env only
    assert yaml.safe_load(text)["evaluation"]["pairwise"]["name"] == "PaperPairwiseEvaluator"
    recipe = normalize_recipe(yaml.safe_load(text), base_dir=SCENARIO)
    operators = recipe.config["orchestrator"]["operators"]
    expected = {"diagnose": "task", "optimize": "task", "filter": "checks", "gate": "gate"}
    assert {
        stage: operators[stage]["config"]["function"]["module"] for stage in expected
    } == {stage: f"examples.paper_refinement.src.{module}" for stage, module in expected.items()}


def test_frozen_paper_bindings_load_current_functions(local_component_checks):
    raw = yaml.safe_load((SCENARIO / "recipe.yaml").read_text())
    value = normalize_recipe(raw, base_dir=SCENARIO, components=False).config
    recipe = normalize_recipe(value, base_dir=SCENARIO, frozen=True)
    operators = recipe.config["orchestrator"]["operators"]
    for stage in ("diagnose", "optimize", "filter", "gate"):
        assert operators[stage]["config"]["function"] == value["orchestrator"]["operators"][stage]["config"]["function"]
