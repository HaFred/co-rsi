"""Public-rule behavior, team promotion and common game contract."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTEXT = ROOT / 'examples/kitchen_coop/task/context'
spec = importlib.util.spec_from_file_location('kitchen_engine', CONTEXT / 'engine.py')
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)


def test_complete_shift_and_observation_schema():
    k = engine.Kitchen(0)
    schema = json.loads((CONTEXT / 'observation.schema.json').read_bytes())
    for tick in range(6300):
        if tick in (0, 1799, 1800, 3899, 3900, 4201):
            observation = k.observation(0)
            assert set(observation) == set(schema['required'])
            assert set(observation['level']) == set(schema['$defs']['level']['required'])
            assert 'act_ok' not in observation['me'] and 'seed' not in observation
        k.advance({})
    assert k.reason == 'shift_complete' and k.tick == 6300
    assert k.level_scores == [0, 0, 0]
    assert {row['score'] for row in k.standings()} == {0}


def test_public_observations_remain_independent_snapshots():
    k=engine.Kitchen(17)
    first=k.observation(0)
    second=k.observation(1)
    frozen=copy.deepcopy(first)
    second['chefs'][0]['x']=999
    second['items'][0]['contents'].append('not-a-real-ingredient')
    assert first==frozen and k.chefs[0]['x']!=999 and not k.items['i1']['contents']
    k.advance({0:dict(move=[1,0])})
    assert first==frozen


def test_movement_dash_contest_and_fault_latch():
    k = engine.Kitchen(2)
    k.chefs[0].update(x=3.5, y=4.5)
    for expected in ((2, 15), (1, 14), (0, 13)):
        k.advance({0: dict(move=[1, 0], dash=True)})
        assert (k.chefs[0]['dash_ticks'], k.chefs[0]['dash_cooldown']) == expected
    k = engine.Kitchen(2)
    k.chefs[0].update(x=3.2,y=1.3)
    k.chefs[1].update(x=3.8,y=1.3)
    k.advance({0:dict(act='grab',target=[3,0]),1:dict(act='grab',target=[3,0])})
    assert k.chefs[0]['held'] is None and k.chefs[1]['held'] is None
    assert any(e['type']=='contest' for e in k.events)
    k.advance({0:dict(move=[float('nan'),0])})
    assert k.faults[0] == 'invalid_action'
    assert 0 not in k.begin_tick()


def test_event_batch_signals_fault_and_contested_resource():
    k = engine.Kitchen(2)
    assert [e['type'] for e in k.events] == ['level_start', 'order_new']
    assert k.observation(0)['signals'] == []
    k.chefs[0].update(x=3.2, y=1.3)
    k.chefs[1].update(x=3.8, y=1.3)
    k.advance({0:dict(act='grab', target=[3,0], signal=0), 1:dict(act='grab', target=[3,0])})
    contests = [e for e in k.events if e['type'] == 'contest']
    assert contests == [dict(tick=0, level=0, type='contest', act='grab', seats=[0,1],
                             tile=[3,0], resource=dict(kind='tile', id=[3,0]))]
    assert k.observation(0)['signals'] == [dict(seat=0, signal=0)]
    k.lock(2, 'host_timeout')
    k.lock(2, 'second_error')
    k.advance({2:dict(signal=7)})
    assert k.observation(0)['signals'] == []
    assert [e for e in k.events if e['type'] == 'fault'] == [dict(tick=1, level=0, type='fault', seat=2)]
    assert dict(tick=1, level=0, type='signal', seat=0, signal=None) in k.events
    assert not any(e['type'] == 'contest' for e in k.events)
    k.events = []
    for n in range(70):
        k.emit('order_new', order=n, recipe='garden_salad', patience_ticks=700)
        k.emit('belt_move', item='i1', to=[2,2], **{'from':[1,2]})
    visible = k.observation(0)['events']
    assert len(visible) == 64 and visible[0]['order'] == 6 and visible[-1]['order'] == 69
    assert len(k.frame()['events']) == 140


def test_interaction_event_payloads_and_copied_contents():
    k = engine.Kitchen(1)
    chef = k.chefs[0]
    # Invoke successful interactions directly to isolate event payloads from navigation.
    def interaction(verb, tile):
        k.interact(chef, dict(act=verb, target=tile), ('tile', *tile, verb))
    interaction('grab', [3,0])
    food = k.held(chef)
    interaction('grab', [0,2])
    for _ in range(25): interaction('use', [0,2])
    assert [e['progress'] for e in k.events if e['type']=='chop'] == [5,10,15,20,25]
    assert [e for e in k.events if e['type']=='chop'][-1]['done'] is True
    plate = next(i for i in k.items.values() if i['kind']=='plate')
    assert k.combine(food, plate)
    k.take(chef, plate)
    interaction('grab', [12,1])
    rejected = k.events[-1]
    assert rejected['type']=='serve_rejected' and rejected['plate']==plate['id']
    plate['contents'].append('cabbage:chopped')
    assert rejected['contents']==['tomato:chopped']
    k.orders=[dict(id=7,recipe='garden_salad',remaining_ticks=700,patience_ticks=700)]
    interaction('grab', [12,1])
    served = k.events[-1]
    assert {key:served[key] for key in ('order','plate','recipe','points','tip','streak')} == dict(
        order=7,plate=plate['id'],recipe='garden_salad',points=26,tip=6,streak=1)
    for _ in range(100): k.environment()
    assert any(e['type']=='plate_return' and e['plate']==plate['id'] for e in k.events)
    k.take(chef, plate)
    interaction('grab', [12,6])
    for _ in range(25): interaction('use', [12,6])
    washes=[e for e in k.events if e['type']=='wash']
    assert [e['progress'] for e in washes]==[5,10,15,20,25]
    assert washes[-1]['done'] and plate['clean'] and 'wash' not in plate
    assert any(e['type']=='place' and e['to']==dict(sink=[12,6]) for e in k.events)
    assert any(e['type']=='grab' and e['from']==dict(crate=[3,0]) for e in k.events)
    interaction('grab', [3,0])
    discarded=k.held(chef)['id']
    interaction('grab', [2,8])
    assert discarded not in k.items
    assert k.events[-1]==dict(tick=0,level=0,type='bin',item=discarded,seat=0,waste='tomato')
    jsonschema=pytest.importorskip('jsonschema')
    schema=json.loads((CONTEXT/'observation.schema.json').read_bytes())
    event_validator=jsonschema.Draft202012Validator({'$defs':schema['$defs'],'$ref':'#/$defs/event'})
    # The documented payload table is stricter than the union-shaped event schema.
    import re
    reference=(CONTEXT/'PUBLIC_RULES.md').read_text(encoding='utf-8')
    payloads={kind:set(re.findall(r'`([^`]+)`',fields)) for kind,fields in
              re.findall(r'^\|`(\w+)`\|([^\n]+)\|$',reference,re.M)
              if kind in {e['type'] for e in k.events}}
    for event in k.events:
        event_validator.validate(event)
        assert set(event)=={'tick','level','type'}|payloads[event['type']]


def test_level_boundary_events_keep_their_level_and_final_score():
    k=engine.Kitchen(1)
    k.lt=k.map['duration_ticks']-1
    k.advance({})
    assert [(e['type'],e['level']) for e in k.events[-3:]] == [('level_end',0),('level_start',1),('order_new',1)]
    assert k.events[-3]['delivered']==0 and k.events[-3]['expired']==0
    k.index=2
    k.reset()
    k.lt=k.map['duration_ticks']-1
    k.points=1080
    k.advance({})
    assert k.reason=='shift_complete'
    assert k.events[-2]['stars']==3
    assert k.events[-1]['type']=='end' and k.events[-1]['score']==1080
    assert k.events[-1]['service_ratio']==1080/2400


def test_environment_flight_and_fire_events_match_public_schema():
    jsonschema = pytest.importorskip('jsonschema')
    schema = json.loads((CONTEXT/'observation.schema.json').read_bytes())
    validator = jsonschema.Draft202012Validator(schema)
    collected=[]
    def collect(k):
        validator.validate(k.observation(0))
        for event in k.events:
            jsonschema.Draft202012Validator({'$defs':schema['$defs'], '$ref':'#/$defs/event'}).validate(event)
        collected.extend(k.events)
        k.events=[]
    k=engine.Kitchen(1)
    pot=k.at([5,3])
    food=k.new('ingredient',dict(floor=[2.5,2.5]),name='rice')
    k.combine(food,pot,seat=2)
    for _ in range(80): k.environment()
    assert any(e['type']=='cooked' and e['product']=='rice:cooked' for e in k.events)
    plate=next(i for i in k.items.values() if i['kind']=='plate')
    k.combine(pot,plate,seat=1)
    assert any(e['type']=='pour' and e['from']==pot['id'] and e['into']==plate['id'] for e in k.events)
    pot.update(state='done',done_age=99,contents=['rice'])
    for _ in range(61): k.environment()
    assert any(e['type']=='warning' for e in k.events)
    assert any(e['type']=='burnt' for e in k.events)
    for _ in range(40): k.environment()
    assert any(e['type']=='fire_spread' for e in k.events)
    chef=k.chefs[0]
    extinguisher=next(i for i in k.items.values() if i['kind']=='extinguisher')
    k.take(chef,extinguisher)
    chef.update(x=5.5,y=2.5)
    for _ in range(4): k.interact(chef,dict(act='use',target=[5,3]),('free',0))
    assert any(e['type']=='fire_out' and e['tile']==[5,3] for e in k.events)
    collect(k)
    k=engine.Kitchen(1)
    chef=k.chefs[0];chef.update(x=2.5,y=4.5)
    k.chefs[1].update(x=3.5,y=4.5)
    food=k.new('ingredient',dict(floor=[2.5,4.5]),name='tomato')
    k.take(chef,food)
    k.interact(chef,dict(act='throw',target=[6.,4.5]),('free',0))
    k.flights()
    assert food['loc']==dict(chef=1)
    assert not k.flight_left
    k.chefs[1]['held']=None
    for c in k.chefs[1:]: c.update(x=10.5,y=1.5+c['seat'])
    k.take(chef,food)
    k.interact(chef,dict(act='throw',target=[2.5,8.5]),('free',0))
    for _ in range(5): k.flights()
    assert any(e['type']=='land' for e in k.events) and not k.flight_left
    for _ in range(25): k.new('ingredient',dict(floor=[2.5,4.5]),name='tomato')
    k.flights()
    assert any(e['type']=='despawn' for e in k.events)
    k.orders[0]['remaining_ticks']=1
    k.environment()
    assert any(e['type']=='order_expired' and e['penalty']==10 for e in k.events)
    collect(k)
    k=engine.Kitchen(1);k.index=2;k.reset()
    k.chefs[0].update(x=2.5,y=5.5)
    k.lt=300;k.hatch()
    assert any(e['type']=='hatch_push' for e in k.events)
    k.lt=500;k.hatch()
    collect(k)
    k=engine.Kitchen(1);k.index=1;k.reset()
    rows=k.map['rows']
    x,y=next((x,y) for y,row in enumerate(rows) for x,code in enumerate(row)
             if code in engine.BELTS and k.tile(x+engine.BELTS[code][0],y+engine.BELTS[code][1]) in engine.BELTS)
    k.new('ingredient',dict(tile=[x,y]),name='tomato')
    k.environment()
    assert any(e['type']=='belt_move' for e in k.events)
    assert not any(e['type']=='belt_move' for e in k.observation(0)['events'])
    collect(k)
    assert {'combine','cooked','pour','warning','burnt','fire_start','fire_spread','spray','fire_out',
            'throw','catch','land','despawn','order_expired','hatch','hatch_push','belt_move'} <= {e['type'] for e in collected}


def test_cooking_retains_progress_and_burns_only_on_stove():
    k = engine.Kitchen(1)
    pot=k.at([5,3])
    a=k.new('ingredient',dict(floor=[2.5,2.5]),name='tomato');a['state']='chopped'
    assert k.combine(a,pot)
    for _ in range(30): k.environment()
    assert pot['progress']==30
    b=k.new('ingredient',dict(floor=[2.5,2.5]),name='tomato');b['state']='chopped'
    assert k.combine(b,pot) and pot['progress']==30 and pot['required']==120
    for _ in range(90): k.environment()
    assert pot['state']=='done' and pot['done_age']==0
    pot['loc']=dict(tile=[4,3])
    for _ in range(200): k.environment()
    assert pot['state']=='done' and pot['done_age']==0
    pot['loc']=dict(tile=[5,3])
    for _ in range(160): k.environment()
    assert pot['state']=='burnt' and (5,3) in k.fires


def test_serving_exact_recipe_and_plate_conservation():
    k=engine.Kitchen(1)
    k.orders=[dict(id=0,recipe='garden_salad',remaining_ticks=700,patience_ticks=700)]
    chef=k.chefs[0];chef.update(x=11.5,y=1.5)
    plate=next(i for i in k.items.values() if i['kind']=='plate')
    k.take(chef,plate);plate['contents']=['cabbage:chopped','tomato:chopped']
    k.advance({0:dict(act='grab',target=[12,1])})
    assert k.points==26 and k.streak==1 and not chef['held']
    assert not plate['clean'] and plate['loc']==dict(dining=True)
    for _ in range(99): k.advance({})
    assert plate['loc']==dict(stack='return',tile=[12,7])
    assert sum(i['kind']=='plate' for i in k.items.values())==4


def test_grab_precedes_use_and_action_validation():
    k=engine.Kitchen(1)
    k.chefs[0].update(x=1.3,y=2.2);k.chefs[1].update(x=1.3,y=2.8)
    item=k.new('ingredient',dict(floor=[2.5,2.5]),name='tomato');k.take(k.chefs[0],item)
    k.advance({0:dict(act='grab',target=[0,2]),1:dict(act='use',target=[0,2])})
    assert item['loc']==dict(tile=[0,2]) and item['chop']==1
    assert not engine.validate_action(dict(act='grab',target=[True,0]))
    assert not engine.validate_action(dict(target=[1,1]))




def test_agents_share_neutral_objective_seed_and_method_reference():
    from library.common.operators._artifact_task import roles
    files={str(p.relative_to(CONTEXT.parent)).replace('\\','/'):p.read_bytes()
           for p in CONTEXT.parent.rglob('*') if p.is_file()}
    entries=roles(files,4)
    assert [r['id'] for r in entries]==[f'player_{i}' for i in range(1,5)]
    assert len({r['objective'] for r in entries})==1
    task=json.loads(files['context/task.json'])
    assert {r['objective_file'] for r in task['agents']}=={'context/OBJECTIVE.md'}
    sources=[files[f'agents/{r["id"]}/policy.js'] for r in entries]
    assert len(set(sources))==1
    assert len({files[f'agents/{r["id"]}/metadata.json'] for r in entries})==1




@pytest.fixture
def kitchen_controller(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules,'engine',engine)
    spec=importlib.util.spec_from_file_location('kitchen_match_test',CONTEXT/'match.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    controller=module.Controller()
    try:
        yield controller
    finally:
        controller.close()


def test_fast_input_uses_private_json_and_cannot_invoke_policy_setter(kitchen_controller):
    controller=kitchen_controller
    source="""
    Object.defineProperty(globalThis,'__input',{
      set(){while(true){}},get(){throw new Error('not the lexical slot');}
    });
    export function act(o){
      if(typeof process!=='undefined'||typeof assignInput!=='undefined')throw new Error('Host leaked');
      const value=o.value;o.value=99;
      return {action:{signal:value}};
    }
    """
    assert controller.call(dict(source=source,seed=1))['ready']
    observation=dict(value=7)
    assert controller.call(dict(observation=observation))['action']==dict(signal=7)
    assert observation==dict(value=7)
    assert controller.call(dict(observation=dict(value=11)))['action']==dict(signal=11)


def test_fast_policy_execution_still_times_out(kitchen_controller):
    controller=kitchen_controller
    assert controller.call(dict(source='export function act(o){while(true){}}',seed=1))['ready']
    assert controller.call(dict(observation={}))['error']=='policy_timeout'


def test_fast_policy_microtasks_remain_inside_timeout(kitchen_controller):
    controller=kitchen_controller
    assert controller.call(dict(source='export function act(o){Promise.resolve().then(()=>{while(true){}});return {action:{}}}',seed=1))['ready']
    assert controller.call(dict(observation={}))['error']=='policy_timeout'


def test_fast_policy_cannot_import_host_modules(kitchen_controller):
    assert 'error' in kitchen_controller.call(dict(
        source="import fs from 'node:fs';export function act(o){return {action:{}}}",seed=1))
