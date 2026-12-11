"""Fresh-process readback of the serialized map; never saves packages."""
import json
import os
from pathlib import Path
import unreal as u

level = '/Game/RiverNative/L_RiverVillage'
world = u.EditorLoadingAndSavingUtils.load_map(level)
assert world and world.get_path_name().split('.')[0] == level
actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
water = []
terrain = []
for a in actors:
    for c in a.get_components_by_class(u.ProceduralMeshComponent):
        indices = list(range(c.get_num_sections()))
        mats = [c.get_material(i).get_name() if c.get_material(i) else None for i in indices]
        rec = {'actor': a.get_actor_label(), 'sections': len(indices), 'materials': mats,
               'collision': str(c.get_collision_enabled())}
        if 'M_RiverBendSurface' in mats:
            water.append(rec)
        if 'M_AlluvialShallows01' in mats or (
              c.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION and indices):
            terrain.append(rec)
assert water and terrain, (water, terrain)
assert any(a.actor_has_tag('RF_CreekBendIntegrated') for a in actors)
target = Path(os.environ['RIVER_BEND_READBACK'])
with target.open('x', encoding='utf-8') as out:
    json.dump({'map': level, 'mode': 'independent load, no package saves',
               'water': water, 'terrain': terrain}, out, indent=2)
u.log('RIVER_BEND_COLD_READBACK_OK: %s' % target)
