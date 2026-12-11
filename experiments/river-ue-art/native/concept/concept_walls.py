"""Concept-only display shell replacements. The orchestrator owns the level save."""
import hashlib
import tempfile
from pathlib import Path

from bake_fieldstone import glb
from sculpt_conceptwall import shape

WORLD = '/Game/RiverConcept/L_RiverVillage_Concept'
ROOT = '/Game/RiverConcept/WallStone'
TAG = 'RF_FittedBankWalls'
# Local long axis, thickness, and signed height in cm (independent of actor yaw).
TARGETS = {
    'RN_Fitted_cover--1-8': (1211, (360, 65, 130)),
    'RN_Fitted_cover-1-8': (1212, (360, 65, 130)),
    'RN_Fitted_bank-screen-west-mid': (1213, (470, 85, 200)),
    'RN_Fitted_bank-screen-east-mid': (1214, (470, 85, 200)),
    'RN_Fitted_bank-screen-west-north': (1215, (660, 85, 200)),
    'RN_Fitted_bank-screen-east-north': (1216, (660, 85, 200)),
}


def _bounds(mesh):
    box = mesh.get_bounding_box()
    return [(getattr(box.min, k), getattr(box.max, k)) for k in 'xyz']


def _check_bounds(old, new, dims):
    before, after = _bounds(old), _bounds(new)
    xlong = before[0][1]-before[0][0] > before[1][1]-before[1][0]
    L, D, H = dims
    signed = (L, D, H) if xlong else (D, L, H)
    for i, ((lo, hi), (a, b), nominal) in enumerate(zip(before, after, signed)):
        # The original component transform is retained, so check local pivot AND
        # extrema in the same frame, including Interchange's horizontal basis.
        want_lo = 0. if i == 2 else -nominal/2
        want_hi = want_lo + nominal
        if (a < want_lo-.2 or b > want_hi+.2 or
                a-want_lo > 3.5 or want_hi-b > 3.5 or
                max(abs(a-lo), abs(b-hi)) > max(6., nominal*.15)):
            raise RuntimeError('Concept wall bounds or local origin changed: %s -> %s' % (before, after))
    return after


def _asset(u, seed, dims):
    eal = u.EditorAssetLibrary
    parts = shape(seed, *dims)
    groups = parts[3]
    stone = sum(g.startswith('course') for g in groups)
    chock = groups.count('chock')
    feet = groups.count('footstone')
    if not (stone and chock and feet):
        raise ValueError('Missing courses, chocks or footstones: %s' % seed)
    name = 'SM_ConceptWall_%d' % seed
    class Buffer:
        def write_bytes(self, data):
            self.data = data
    buffer = Buffer()
    glb(buffer, name, parts)
    folder = ROOT + '/' + name + '_' + hashlib.sha256(buffer.data).hexdigest()[:12]
    def meshes():
        if not eal.does_directory_exist(folder):
            return []
        return [m for p in eal.list_assets(folder, True, False)
                if isinstance((m := eal.load_asset(p)), u.StaticMesh)]
    hits = meshes()
    created = False
    if not hits:
        with tempfile.TemporaryDirectory(prefix='river_conceptwall_') as tmp:
            source = Path(tmp) / (name + '.glb')
            source.write_bytes(buffer.data)
            task = u.AssetImportTask()
            for k, v in dict(filename=str(source), destination_path=folder, automated=True,
                             replace_existing=False, save=True).items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            hits = meshes()
            created = True
    if len(hits) != 1 or not hits[0].get_path_name().startswith(folder + '/'):
        raise RuntimeError('Expected one concept-only imported mesh in ' + folder)
    return hits[0], dict(seed=seed, mesh=hits[0].get_path_name(), created=created,
                         nominal_cm=dims, stone_triangles=stone,
                         chock_triangles=chock, footstone_triangles=feet)


def apply():
    """Return a JSON-safe report; fail before the orchestrator can save a partial pass."""
    import unreal as u
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split('.')[0] != WORLD:
        raise RuntimeError('Concept walls require ' + WORLD)
    prefix = world.get_path_name() + ':PersistentLevel.'
    targets = {}
    for actor in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        label = actor.get_actor_label()
        if label not in TARGETS or not actor.get_path_name().startswith(prefix):
            continue
        if label in targets or not isinstance(actor, u.StaticMeshActor) or not actor.actor_has_tag(TAG):
            raise RuntimeError('Unexpected concept wall identity: '+label)
        c = actor.static_mesh_component
        if (not c.static_mesh or not c.is_visible() or
                c.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION):
            raise RuntimeError('Expected visible, non-colliding shell: '+label)
        mat = c.get_material(0)
        if not mat or mat.get_name() not in ('M_FittedBankLimestone', 'M_SplitFieldstoneDamp'):
            raise RuntimeError('Unexpected inherited stone material: '+label)
        targets[label] = (c, c.static_mesh, mat)
    if targets.keys() != TARGETS.keys():
        raise RuntimeError('Missing concept wall(s): '+str(TARGETS.keys()-targets.keys()))

    report = {}
    plan, done = [], []
    for label, (seed, dims) in TARGETS.items():
        comp, old, mat = targets[label]
        new, row = _asset(u, seed, dims)
        row.update(bounds=_check_bounds(old, new, dims), changed=(old != new), material=mat.get_path_name())
        report[label] = row
        if old != new:
            plan.append((comp, old, new, mat))
    try:
        for comp, old, new, mat in plan:
            overrides = list(comp.get_editor_property('override_materials'))
            comp.modify()
            done.append((comp, old, overrides))
            comp.set_static_mesh(new)
            comp.set_material(0, mat)
            if comp.static_mesh != new or comp.get_material(0) != mat:
                raise RuntimeError('Concept wall mesh or slot 0 assignment failed')
    except Exception:
        for comp, old, overrides in reversed(done):
            comp.set_static_mesh(old)
            comp.set_editor_property('override_materials', overrides)
        raise
    u.log('RF_CONCEPT_WALLS_READY shells=%d changed=%d collision=unchanged' % (len(report), len(plan)))
    return dict(ok=True, world=WORLD, shells=len(report), changed=len(plan), actors=report,
                collision='unchanged', map_saved=False)
