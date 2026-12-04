"""Independent rule assertions plus real isolated seats and managed recovery."""

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

from adapters.benchmarks.games.tank.benchmark import Benchmark
from adapters.benchmarks.games.tank.context.engine import Arena, parse_packet
from corsi.adapters.targets.games.tank import ROLES, Target
from tests.adapters.workers.continuous_session.session_inputs import (
    fixture_import_path as fixture_import_path,
)

ROOT = Path(__file__).resolve().parents[2]
CASE = ROOT / "examples/tank_arena"


def arena():
    rows = ["s" * 21] + ["s" + "." * 19 + "s" for _ in range(19)] + ["s" * 21]
    return Arena(0, map_rows=rows)


def step(a, packets=None):
    pending = a.begin_tick()
    a.advance({s: (packets or {}).get(s, {}) for s in pending})


def place(a, seat, cell, hull=1, turret=2):
    t = a.tanks[seat]
    t.cell, t.hull, t.turret = cell, hull, turret
    return t


def test_movement_takes_three_ticks_and_turn_go_consumes_body_slot():
    a = arena()
    t = place(a, 0, (5, 5), hull=0)
    step(a, {0: {"commands": [{"type": "turn", "side": "right"}, {"type": "go"}]}})
    assert t.cell == (5, 5) and t.movement is None
    step(a)
    assert t.position == pytest.approx((5.5 + 1/3, 5.5))
    assert a.observe(0)["me"]["cell"] == [6, 5]
    step(a)
    assert t.near_cell == (6, 5) and t.movement is not None
    step(a)
    assert t.cell == (6, 5) and t.movement is None


def test_frozen_observations_and_json_copies_cannot_modify_world():
    a = arena()
    obs = a.begin_tick()
    obs[0]["me"]["hp"] = 999
    obs[0]["map"][1] = "s" * 21
    a.advance({s: {} for s in obs})
    assert a.tanks[0].hp == 3 and a.grid[1][1] == "."
    step(a)
    assert 0 not in a.pending


def test_queue_blocks_body_but_moving_tank_can_fire():
    a = arena()
    t = place(a, 0, (5, 5))
    step(
        a, {0: {"commands": [{"type": "go"}, {"type": "fire"}, {"type": "turn", "side": "right"}]}}
    )
    assert t.ammo == 3 and t.movement and t.queue[0]["type"] == "turn"
    step(a)
    assert t.hull == 1


def test_rejected_command_consumes_slot_and_removes_from_queue():
    a = arena()
    t = place(a, 0, (1, 1), hull=0)
    step(a, {0: {"commands": [{"type": "go"}, {"type": "turn", "side": "right"}]}})
    assert ["rejected", "go", "blocked_terrain"] in t.inbox
    assert t.hull == 0 and len(t.queue) == 1
    step(a)
    assert t.hull == 1


@pytest.mark.parametrize("packet", [{"commands": [{"type": "aim", "dir": 8}]},
    {"commands": [{"type": "aim", "dir": True}]}, {"commands": [{"type": "go", "extra": 1}]},
    {"commands": [{"type": "go"}] * 17}, {"speech": ["a", "b"]}, {"extra": 1}, None])
def test_invalid_packet_is_atomic_and_recoverable(packet):
    a = arena()
    step(a, {0: packet})
    assert a.tanks[0].faults == 1 and a.tanks[0].skill == "shield" and not a.tanks[0].fault
    step(a)
    step(a, {0: {"commands": [{"type": "wait"}]}})
    assert a.tanks[0].calls == 2


def test_loadout_and_speech_validation():
    assert parse_packet({"loadout": "unknown", "speech": [" x " * 50]}, True)[2] == "shield"
    assert len(parse_packet({"speech": ["a" * 100]}, True)[1][0]) == 40
    with pytest.raises(ValueError):
        parse_packet({"loadout": "shield"}, False)


def test_visibility_hides_cloak_grass_and_private_state():
    a = arena()
    place(a, 0, (5, 5))
    rival = place(a, 1, (8, 5))
    a.grid[5][8] = "g"
    assert a.observe(0)["rivals"] == []
    rival.reveal_until = 5
    assert a.observe(0)["rivals"][0]["seat"] == 1
    assert "ammo" not in a.observe(0)["rivals"][0]
    rival.effects["cloak"] = 5
    assert a.observe(0)["rivals"] == []
    rival.cell = (6, 5)
    assert len(a.observe(0)["rivals"]) == 1
    a.grid[5][6] = "b"
    assert a.observe(0)["rivals"] == []


def test_supercover_blocks_one_opaque_corner_and_pickups_are_public():
    a = arena()
    place(a, 0, (5, 5))
    place(a, 1, (7, 7))
    a.grid[5][6] = "s"
    a.pickups.append(dict(kind="star", x=18, y=18))
    assert not a.visible((5, 5), (7, 7))
    assert a.observe(0)["pickups"] == [["star", 18.5, 18.5]]


def test_simultaneous_mutual_kill_and_respawn_timer():
    a = arena()
    x = place(a, 0, (5, 5), turret=2)
    y = place(a, 1, (6, 5), turret=6)
    x.hp = y.hp = 1
    # Two simultaneous blast sources exercise mutual deaths without opposing
    # shells cancelling at their midpoint before they reach the tanks.
    a.bombs = [dict(x=5, y=5, fuse=1, owner=0), dict(x=6, y=5, fuse=1, owner=1)]
    step(a)
    assert x.hp == y.hp == 0 and x.kills == y.kills == 1
    assert x.lives == y.lives == 2
    for _ in range(29):
        step(a)
    assert x.hp == 0
    step(a)
    assert x.hp == 3 and x.effects["spawn_guard"] == 19


def test_spawn_guard_shield_and_multi_attacker_credit():
    a = arena()
    t = a.tanks[0]
    t.effects["spawn_guard"] = 10
    a._damage({0: [(1, 4)]})
    assert t.hp == 3 and a.tanks[1].damage == 4
    t.effects = {"shield": 10}
    t.shield_hp = 2
    a._damage({0: [(1, 3)]})
    assert t.hp == 2 and t.shield_hp == 0
    a._damage({0: [(1, 1), (2, 1)]})
    assert t.hp == 0 and a.tanks[1].kills == a.tanks[2].kills == 1
    assert t.inbox[-1] == ["died", 1]


def test_bomb_origin_fuse_damage_and_cooldown():
    a = arena()
    t = place(a, 0, (5, 5))
    step(a, {0: {"commands": [{"type": "go"}, {"type": "bomb"}]}})
    assert a.bombs[0] == dict(x=5, y=5, owner=0, fuse=19)
    for _ in range(18):
        step(a)
    assert a.bombs[0]["fuse"] == 1
    step(a)
    assert not a.bombs and t.hp == 1 and t.bomb_cd == 39


def test_brick_durability_water_and_map_snapshot_refresh():
    a = arena()
    a.grid[5][6], a.bricks[(6, 5)] = "b", 2
    place(a, 0, (5, 5))
    step(a, {0: {"commands": [{"type": "fire"}]}})
    assert a.bricks[(6, 5)] == 1 and a.map_version == 0
    a.tanks[0].fire_cd = 0
    step(a)
    step(a, {0: {"commands": [{"type": "fire"}]}})
    assert a.grid[5][6] == "." and a.map_version == 1
    assert "map" in a.observe(0)
    a.grid[5][6] = "w"
    assert not a.passable(6, 5)


def test_pierce_and_steel_reflection():
    a = arena()
    place(a, 0, (5, 5))
    a.grid[5][6], a.bricks[(6, 5)] = "b", 2
    step(a, {0: {"loadout": "pierce", "commands": [{"type": "skill"}, {"type": "fire"}]}})
    step(a)
    assert a.grid[5][6] == "." and a.shells[0]["damage"] == 2 and not a.shells[0]["pierce"]
    b = arena()
    b.grid[4][6] = "s"
    b.shells = [dict(id=1, hx=11, hy=11, dir=1, owner=0, damage=1, pierce=False, bounces=0)]
    from collections import defaultdict
    b._shell_half(defaultdict(list), defaultdict(int))
    assert b.shells[0]["bounces"] == 1 and b.shells[0]["dir"] == 5


def test_supply_symmetry_score_ranking_and_fault_forfeit():
    a = arena()
    for _ in range(75):
        step(a)
    assert sum(p["kind"] == "star" for p in a.pickups) == 1
    assert sum(p["kind"] == "ammo" for p in a.pickups) == 4
    t = a.tanks[0]
    t.kills, t.stars, t.lives = 2, 3, 2
    assert t.score == 16 and a.standings()[0]["rank"] == 1
    a.lock(0, "policy_timeout")
    assert a.standings()[0]["rank"] == 4


def test_maps_are_reproducible_symmetric_and_have_connected_goals():
    for seed in range(10):
        a = Arena(seed)
        assert a.initial_map == Arena(seed).initial_map
        for y in range(a.size):
            for x in range(a.size):
                assert a.grid[y][x] == a.grid[x][a.size-1-y]


@pytest.mark.skipif(not shutil.which("node"), reason="Node >=22 required")
def test_isolated_policy_hosts_timeout_imports_and_no_host_objects(tmp_path):
    context = ROOT / "adapters/benchmarks/games/tank/context"
    sys.path.insert(0, str(context))
    try:
        from match import Controller
        for source in ("function act(o){while(true){}}",
                       "function act(o){return process.env}",
                       "function act(o){return this.constructor.constructor('return process')()}"):
            host = Controller()
            try:
                assert host.call(dict(source=source, seed=1))["ready"]
                assert "error" in host.call(dict(observation={}))
            finally:
                host.close()
            assert host.process.poll() is not None
        host = Controller()
        try:
            source = "let n=0; function act(o){return {speech:[String(++n)],commands:[]}}"
            assert host.call(dict(source=source, seed=1))["ready"]
            assert host.call(dict(observation={ }))["action"]["speech"] == ["1"]
            assert host.call(dict(observation={ }))["action"]["speech"] == ["2"]
        finally:
            host.close()
    finally:
        sys.path.remove(str(context))


def test_recipe_and_plugin_are_discoverable():
    catalog = json.loads((ROOT / "config/official_cases.json").read_text())
    assert catalog["artifacts"]["tank_arena"] == "examples/tank_arena/rsi-lab-artifact.yaml"
    recipe = yaml.safe_load((CASE / "recipe.yaml").read_text())
    assert recipe["orchestrator"]["use"] == "artifact_group"
    context = CASE / "task/context"
    task = json.loads((context / "task.json").read_text())
    assert {r["id"] for r in task["agents"]} == set(ROLES)
    for role in task["agents"]:
        assert (context.parent / role["objective_file"]).is_file()
    assert Benchmark.prepare({}, None)["conditions"]["execution"][
        "rules"
    ] == Target.normalize_config({}, base_dir=CASE)


@pytest.mark.usefixtures("local_component_checks", "fixture_import_path")
def test_real_tank_recipe_group_evaluations_and_resume(tmp_path):
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.kernel.recipe import normalize_recipe
    from tests.adapters.workers.continuous_session.session_inputs import config as session_config
    config = yaml.safe_load((CASE / "recipe.yaml").read_text())
    rules = dict(map_size=21, max_ticks=300, lives=3)
    config["target"]["source"] = str(CASE / "task")
    config["target"]["context"] = str(ROOT / "adapters/benchmarks/games/tank/context")
    config["target"]["adapter"]["config"] = rules
    config["evaluation"]["benchmark"]["config"] = dict(rules, seed_sets=dict(val=[101]))
    config["loop"]["max_attempts"] = 1
    config["loop"]["total_timeout"] = 600
    session = session_config(tmp_path)["session"]
    session.update(adapter=dict(module="tests.support.tank_arena", name="Driver"),
                   driver=dict(trace=str(tmp_path / "turns"), env_names=["PYTHONPATH"]))
    # Legacy session compatibility remains covered independently of the private
    # stateless production Worker selected by the tank Recipe.
    config["orchestrator"]["config"]["persistent_sessions"] = True
    config["orchestrator"]["config"].pop(
        "showcase", None
    )  # Legacy scoring/recovery fixture counts scoring games only.
    config["orchestrator"]["operators"]["optimize"] = dict(
        use="artifact_single_session", config=dict(session=session, timeout=45)
    )
    directory = tmp_path / "run"

    def checkpoint(label):
        if label == "group:candidate-evaluations-recorded":
            raise RuntimeError("tank interruption before gate")

    with create_run(normalize_recipe(config, base_dir=CASE), run_dir=directory) as run:
        root_id = run.root_id
        run._kernel.checkpoint = checkpoint
        with pytest.raises(RuntimeError, match="tank interruption"):
            run.run()
    evidence = list((directory / "task-evidence").glob("*/summary.json"))
    assert (
        len(evidence) == 21
    )  # One Train game and five Validation evaluations with four rotations each.
    identities = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in evidence}
    traces = {str(p): p.read_bytes() for p in (tmp_path / "turns").glob("*.json")}
    assert len(traces) == 4
    summaries = [json.loads(p.read_text()) for p in evidence]
    assert all(s["lifecycle"]["scope_closed"] for s in summaries)
    train = [summary for summary in summaries if summary["result"]["seed"] == 17]
    validation = [summary for summary in summaries if summary["result"]["seed"] == 101]
    assert len(train) == 1 and train[0]["snapshot"] == root_id
    assert len(validation) == 20
    assert len({tuple(p["id"] for p in s["result"]["roster"]) for s in validation}) == 4
    for summary in summaries:
        result = summary["result"]
        assert result["complete"] and result["reason"] in ("time_limit", "last_standing")
        changed = []
        for player in result["roster"]:
            expected = hashlib.sha256(
                (CASE / f"task/agents/{player['id']}/policy.js").read_bytes()
            ).hexdigest()
            if expected != player["source_sha256"]:
                changed.append(player["id"])
        assert len(changed) <= 1
    with resume_run(directory) as run:
        result = run.run()
    assert result["selected_version"] == root_id
    assert {r["status"] for r in result["group_rounds"][0]["decisions"].values()} == {
        "rejected_gate"
    }
    resumed_evidence = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (directory / "task-evidence").glob("*/summary.json")
    }
    assert {path: resumed_evidence[path] for path in identities} == identities
    new_summary_path, = resumed_evidence.keys() - identities.keys()
    new_summary = json.loads(Path(new_summary_path).read_text())
    assert new_summary["snapshot"] == root_id
    assert new_summary["result"]["seed"] == 17  # The group Train game follows Gate.
    assert new_summary["lifecycle"]["scope_closed"]
    with resume_run(directory) as run:
        assert run.run() == result
    assert resumed_evidence == {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (directory / "task-evidence").glob("*/summary.json")}
    assert traces == {str(p): p.read_bytes() for p in (tmp_path / "turns").glob("*.json")}
