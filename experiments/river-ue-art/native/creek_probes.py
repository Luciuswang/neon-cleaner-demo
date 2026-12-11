"""Read only: compare the authored navigation anchors before and after creek work."""
import hashlib
import json
from pathlib import Path
import unreal as u


def snapshot():
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    level = '/Game/RiverNative/L_RiverVillage'
    assert world.get_path_name().split('.')[0] == level
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    protected = []
    sources = []
    for a in actors:
        label = a.get_actor_label()
        if label.startswith(('Deck_', 'Road_Cross', 'RF4_TimberHut', 'Road_Bank', 'Fieldstone_', 'Broken_', 'Walls_')):
            c = a.get_component_by_class(u.StaticMeshComponent)
            v, r, s = a.get_actor_location(), a.get_actor_rotation(), a.get_actor_scale3d()
            protected.append((label, [round(n, 5) for n in
               (v.x, v.y, v.z, r.pitch, r.yaw, r.roll, s.x, s.y, s.z)],
               str(c.get_collision_enabled()) if c else None))
        if label.startswith(('RF4_Sward', 'RF4_Sedges', 'RF5_BananaMargins', 'Ground_', 'Water_River', 'RF4_WetShore')):
            sources.append((label, str(a.get_actor_location()), str(a.get_actor_scale3d())))
    raw = json.dumps(sorted(protected), separators=(',', ':')).encode()
    assert any(row[0].startswith('Deck_') for row in protected)
    return {'map': level, 'protectedActorCount': len(protected),
            'transformCollisionDigest': hashlib.sha256(raw).hexdigest(), 'terrainSources': sorted(sources)}


def record(qa_path, stage):
    path = Path(qa_path) / ('creek-protection-' + str(stage) + '.json')
    data = snapshot()
    if str(stage) != 'before':
        base = json.loads((Path(qa_path) / 'creek-protection-before.json').read_text())
        assert base['transformCollisionDigest'] == data['transformCollisionDigest'], 'Protected game layout changed'
    with path.open('x', encoding='utf-8') as out:
        json.dump(data, out, indent=2)
    u.log('RIVER_CROSSING_PROBE %s protected=%d digest=%s' %
          (stage, data['protectedActorCount'], data['transformCollisionDigest']))


def trace_fords(components):
    """Test actual cooked geometry at both shallow crossings; not a player playthrough."""
    rows = []
    for y in (-2300, 1500):
        for x in (-740, -495, -320, 0, 320, 495, 740):
            tops = []
            for c in components:
                hit = c.line_trace_component(u.Vector(x, y, 500), u.Vector(x, y, -220), True, False, False)
                if hit:
                    tops.append(round(hit[0].z, 2))
            if not tops:
                raise RuntimeError('Missing terrain collision at %s,%s' % (x, y))
            z = max(tops)
            if not (-62 <= z <= 15):
                raise RuntimeError('Unexpected ford height at %s,%s: %s' % (x, y, z))
            rows.append([x, y, z])
    return rows
