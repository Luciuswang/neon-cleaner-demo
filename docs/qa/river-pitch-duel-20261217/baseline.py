"""Read-only timing and distance audit for the Riverfall paper pitch. No UE runtime."""
from math import ceil, hypot, isclose
from pathlib import Path
import re

root = Path(__file__).resolve().parents[3]
src = root / 'experiments/river-ue-print/Source/RiverCombat'
game = (src / 'RiverGame.cpp').read_text(encoding='utf-8')
brain = (src / 'RiverBrain.cpp').read_text(encoding='utf-8')


def num(pattern):
    return float(re.search(pattern, game).group(1))


interval = num(r'ShotInterval = ([\d.]+);')
hp = num(r'HP = (\d+);')
damage = num(r'HP - \((\d+) - Absorbed')
shield = num(r'int32 MaxShield = (\d+);')
reload_s = num(r'ReloadLeft = ([1-9][\d.]+)f;')
assert reload_s == 2.25
sprint = num(r'bSprinting \? (\d+)\.f') / 100
normal = num(r'bSprinting \? \d+\.f : (\d+)\.f') / 100
bot = num(r'bBot \? (\d+)\.f : \(bSprinting') / 100
lanes = sorted(set(int(s)/100 for s in re.search(r'Crossing\[\] = \{(.*?)\}', brain)[1].split(',')))
opening = game.split('Opening[SeatCount][4] = {')[1].split('};')[0]
seats = [tuple(int(s)/100 for s in row.split(',')[:2]) for row in re.findall(r'\{([^{}]+)\}', opening)]
assert len(seats) == 8 and lanes == [-23, -4, 15]
assert [sprint, normal, bot] == [7.2, 4.6, 4.2]
for extra, expected in [(0, .315), (shield, .42)]:
    elapsed = (ceil((hp+extra)/damage)-1)*interval
    assert isclose(elapsed, expected)
    print(f'First to last hit, {extra:g} shield: {elapsed:.3f}s')
print(f'Reload: {reload_s:.2f}s. Crossings along Y: {lanes}m')
vz = num(r'JumpZVelocity = (\d+)\.f') / 100
g = num(r'GravityScale = (\d+)\.f / 980\.f') / 100
airtime = 2*vz/g
assert isclose(airtime,.68)
print(f'Level, g={g}m/s^2, airtime={airtime:.3f}s, sprint range={sprint*airtime:.3f}m')
print(f'Proposed +6m/s: extra {6*airtime:.3f}m, total {(sprint+6)*airtime:.3f}m')
dy = lanes[1] - lanes[0]
for speed in [sprint, normal, bot]:
    print(f'Cover {dy:g}m at {speed:.1f}m/s: {dy/speed:.2f}s')
for i in [0, 1]:
    best = [min(hypot(x, y-z) for x,y in seats[i::2])/sprint for z in lanes]
    print('West' if i == 0 else 'East', 'fastest direct sprint to each (0,Y):', [round(t,2) for t in best])
print('Travel times are lower bounds. Flight assumes constant horizontal speed and equal heights.')
print('No aim, tick, acceleration, collision, real paths, network or human results.')
