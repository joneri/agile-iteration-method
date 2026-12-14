"""Whitelist material supplied to builders; evaluator answers stay outside mounts."""
import copy
import json
from pathlib import Path

def public_rubric(rubric, phase):
    if phase not in ('phase1','phase2'): raise ValueError('Unknown phase')
    result=copy.deepcopy(rubric)
    if phase=='phase1':
        del result['phase2']
        result['requirementMatrix']=[x for x in result['requirementMatrix'] if x['phase']=='phase1']
        result['requirementIDs']=[x for x in result['requirementIDs'] if not x.startswith('P2-')]
        result['criticalFailures']=[x for x in result['criticalFailures'] if not x.startswith('Replay ')]
        for d in result['codeQuality']['dimensions']:
            if d['id']=='CQ-TESTS':d['anchors']['15']='Focused checks detect relevant incorrect behavior and cover important game, persistence and editor invariants.'
    return result

def stage_inputs(spec, destination, phase):
    spec,destination=Path(spec),Path(destination)
    if phase not in ('phase1','phase2'): raise ValueError('Unknown phase')
    if destination.exists() and any(destination.iterdir()): raise ValueError('Input destination must be fresh and empty')
    destination.mkdir(parents=True,exist_ok=True)
    for name in ('brief.md','levels.json'):
        (destination/name).write_bytes((spec/name).read_bytes())
    (destination/'rubric.json').write_text(json.dumps(public_rubric(json.loads((spec/'rubric.json').read_text()),phase),indent=2)+'\n')
    if phase=='phase2':(destination/'follow-up.md').write_bytes((spec/'follow-up.md').read_bytes())
    return sorted(p.name for p in destination.iterdir())
