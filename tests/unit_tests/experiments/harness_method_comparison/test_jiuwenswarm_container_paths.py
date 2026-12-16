# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Keep published Linux container paths absolute in authored study configurations."""

import yaml

from tests.support.paths import PROJECT

STUDY = PROJECT / "examples/searchqa_harness/variants/jiuwenswarm-sampled"


def test_published_linux_container_paths_remain_absolute_after_migration():
    paths = sorted(STUDY.glob("jiuwenswarm-*.yaml"))
    assert paths
    for path in paths:
        authored = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert "schema_version" not in authored
        target = authored["target"]
        assert target["kind"] == "agent"
        if target["backend"] == "jiuwenswarm-source":
            assert target["runtime"]["source_environment"] == "/opt/corsi-backends/jiuwenswarm-source/source"
        else:
            assert target["backend"] == "jiuwenswarm"
            assert target["environment"] == "/opt/corsi-backends/jiuwenswarm"
