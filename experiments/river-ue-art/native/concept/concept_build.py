import unreal as u
import creek_probes

DST = '/Game/RiverConcept/L_RiverVillage_Concept'
KEYS = ('protectedActorCount', 'transformCollisionDigest', 'terrainSources')

def _snapshot(pkg):
    s=creek_probes.snapshot(pkg)
    # Unreal's str(Vector) includes its temporary struct address. Compare numbers.
    s['terrainSources']=sorted((a.get_actor_label(),tuple(round(getattr(vec,k),5)
           for vec in (a.get_actor_location(),a.get_actor_scale3d()) for k in 'xyz'))
        for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
        if a.get_actor_label().startswith(('RF4_Sward','RF4_Sedges','RF5_BananaMargins','Ground_','Water_River','RF4_WetShore')))
    return s


def _world_pkg():
    w = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    return w.get_path_name().split('.')[0]

def _decorations():
    return {(a.get_actor_label(),c.get_name()):c
            for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
            for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh}


def build(src, dst, passes):
    assert dst == DST, 'Wrong destination: %s' % dst
    assert src != dst and src.startswith('/Game/'), 'Bad baseline: %s' % src
    assert u.EditorAssetLibrary.does_asset_exist(src), 'Missing baseline: %s' % src
    assert not u.EditorAssetLibrary.does_asset_exist(dst), 'Destination already exists'
    les = u.get_editor_subsystem(u.LevelEditorSubsystem)

    # Load the saved baseline and capture its protected anchors in memory.
    assert les.load_level(src), 'Could not load baseline'
    assert _world_pkg() == src, 'Baseline world mismatch: %s' % _world_pkg()
    before = _snapshot(src)
    nonblocking={k for k,c in _decorations().items() if c.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION}

    # Save sibling copy, then reload it from disk so edits target only the copy.
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    assert u.EditorLoadingAndSavingUtils.save_map(world, dst), 'Save-as failed'
    assert u.EditorAssetLibrary.does_asset_exist(dst), 'Destination not on disk'
    assert les.load_level(dst), 'Could not reload destination'
    assert _world_pkg() == dst, 'Destination world mismatch: %s' % _world_pkg()
    components=_decorations()
    assert nonblocking.issubset(components)
    for key in nonblocking:
        c=components[key]
        c.modify(); c.set_collision_profile_name('NoCollision')
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    # The untouched copy must match the baseline on essential keys (map differs).
    copied = _snapshot(dst)
    for k in KEYS:
        assert copied[k] == before[k], 'Copy differs from baseline on %s' % k

    reports = []
    for p in passes:
        assert _world_pkg() == dst, 'World changed before pass %s' % getattr(p, '__name__', p)
        result=p()
        if isinstance(result,dict) and result.get('ok') is False:raise RuntimeError(str(result))
        reports.append({'pass': p.__module__, 'report': result})
        assert _world_pkg() == dst, 'Pass left the destination world'

    # Protected anchors must be unchanged; terrain sources may legitimately move.
    after = _snapshot(dst)
    for k in ('protectedActorCount', 'transformCollisionDigest'):
        assert after[k] == before[k], 'Protected game layout changed: %s' % k

    assert _world_pkg() == dst
    assert les.save_current_level(), 'Final save failed'
    assert u.EditorAssetLibrary.does_asset_exist(dst)
    return {'source': src, 'destination': dst, 'passes': reports,
            'protection': {'before': before, 'after': after,
                           'terrainSourcesChanged': after['terrainSources'] != before['terrainSources']}}
