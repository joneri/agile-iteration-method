#!/usr/bin/env python3
"""Independent Sokoban rule oracle and shortest-move solver, for evaluators only."""
import collections
import json
from pathlib import Path
DIRECTIONS={'U':(0,-1),'D':(0,1),'L':(-1,0),'R':(1,0)}

def parse(rows):
    if not rows or len(set(map(len,rows)))!=1: raise ValueError('Non-rectangular board')
    width,height=len(rows[0]),len(rows)
    if not 3<=width<=20 or not 3<=height<=20: raise ValueError('Board dimensions')
    floors=set();goals=set();boxes=set();players=[]
    for y,row in enumerate(rows):
        for x,tile in enumerate(row):
            if tile not in '# .$@*+': raise ValueError('Unknown tile')
            if tile!='#': floors.add((x,y))
            if tile in '.*+': goals.add((x,y))
            if tile in '$*': boxes.add((x,y))
            if tile in '@+': players.append((x,y))
    if len(players)!=1 or not boxes or len(boxes)!=len(goals): raise ValueError('Player/box/goal count')
    if any(x in (0,width-1) or y in (0,height-1) for x,y in floors): raise ValueError('Board must be enclosed')
    return frozenset(floors),frozenset(goals),(players[0],frozenset(boxes))

def step(floors,state,direction):
    if direction not in DIRECTIONS: raise ValueError('Unknown direction')
    (x,y),boxes=state; dx,dy=DIRECTIONS[direction]; target=(x+dx,y+dy)
    if target not in floors: return state
    if target in boxes:
        behind=(target[0]+dx,target[1]+dy)
        if behind not in floors or behind in boxes: return state
        boxes=(boxes-{target})|{behind}
    return target,frozenset(boxes)

def replay(rows,moves):
    floors,goals,state=parse(rows); history=[state]
    for direction in moves:
        result=step(floors,state,direction)
        if result==state: raise ValueError('Replay includes blocked move')
        history.append(result);state=result
    return {'won':state[1]==goals,'moves':len(moves),'states':history}

def solve(rows,limit=250000):
    floors,goals,start=parse(rows)
    queue=collections.deque([start]);seen={start:None}
    while queue:
        state=queue.popleft()
        if state[1]==goals:
            moves=[]
            while seen[state] is not None:
                state,direction=seen[state];moves.append(direction)
            return ''.join(reversed(moves)),len(seen)
        for direction in DIRECTIONS:
            nxt=step(floors,state,direction)
            if nxt not in seen:
                if len(seen)>=limit: raise ValueError('Solver search bound exceeded')
                seen[nxt]=(state,direction);queue.append(nxt)
    raise ValueError('Unsolvable board')

if __name__=='__main__':
    levels=json.loads((Path(__file__).parent/'levels.json').read_text())['levels']
    print(json.dumps([{'id':v['id'],'shortestMoves':len(solve(v['rows'])[0]),'solution':solve(v['rows'])[0]} for v in levels],indent=2))
