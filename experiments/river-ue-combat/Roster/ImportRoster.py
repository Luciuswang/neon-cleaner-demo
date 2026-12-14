"""UE editor Python commandlet. RF_STAGE contains paired FBX and JSON files."""

import json
import os
from pathlib import Path
import sys

import unreal as ue

_here = (Path(__file__).resolve().parent if globals().get("__file__") else
         Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())) / "Roster")
sys.path.insert(0, str(_here))
try:
    import Materials
finally:
    sys.path.pop(0)

ROOT = "/Game/LocalRoster"
SKELETON = "/Game/Characters/Mannequins/Meshes/SK_Mannequin.SK_Mannequin"
PHYSICS = "/Game/Characters/Mannequins/Rigs/PA_Mannequin.PA_Mannequin"
SLOTS = tuple(f"R{i:02d}" for i in range(1, 9))
BONES = ("root", "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head",
         "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
         "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
         "thigh_l", "calf_l", "foot_l", "thigh_r", "calf_r", "foot_r")


def _inputs():
    stage = Path(os.environ.get("RF_STAGE", ""))
    if not stage.is_absolute() or not stage.is_dir():
        raise ValueError("ROSTER RF_STAGE must be an absolute staging directory")
    only = os.environ.get("RF_ONLY", "").strip()
    selected = {s.strip().upper() for s in only.split(",")} if only else set()
    if selected.difference(SLOTS):
        raise ValueError("ROSTER RF_ONLY expects comma-separated R01 through R08")
    jobs = {}
    for slot in SLOTS:
        if selected and slot not in selected:
            continue
        fbx, manifest = stage / (slot + ".fbx"), stage / (slot + ".json")
        if not selected and not (fbx.exists() or manifest.exists()):
            continue
        if not fbx.is_file() or not manifest.is_file():
            raise ValueError(f"ROSTER {slot} requires both FBX and JSON")
        mapping = json.loads(manifest.read_text(encoding="utf-8-sig"))
        if not isinstance(mapping, dict) or not mapping:
            raise ValueError(f"ROSTER {slot} expected a nonempty material mapping")
        jobs[slot] = fbx, mapping
    if not jobs:
        raise ValueError("ROSTER no staged pairs found")
    return jobs


def _set(obj, **values):
    for key, value in values.items():
        obj.set_editor_property(key, value)
    return obj


def _import(fbx, name, skeleton, physics, replace):
    kind = ue.FBXImportType.FBXIT_SKELETAL_MESH
    options = _set(ue.FbxImportUI(), automated_import_should_detect_type=False,
                   original_import_type=kind, mesh_type_to_import=kind,
                   import_as_skeletal=True, import_mesh=True, override_full_name=True,
                   import_animations=False, import_materials=False, import_textures=False,
                   skeleton=skeleton, create_physics_asset=False, physics_asset=physics)
    _set(options.get_editor_property("skeletal_mesh_import_data"),
         update_skeleton_reference_pose=False, import_mesh_lods=False,
         import_morph_targets=False, import_meshes_in_bone_hierarchy=True)
    task = _set(ue.AssetImportTask(), filename=str(fbx), destination_path=ROOT,
                destination_name=name, factory=ue.FbxFactory(), options=options,
                automated=True, replace_existing=replace, replace_existing_settings=replace,
                save=False)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    objects = list(task.get_objects())
    if len(objects) != 1 or not isinstance(objects[0], ue.SkeletalMesh):
        raise RuntimeError(f"ROSTER {name} expected one skeletal mesh, got {len(objects)} objects")
    mesh = objects[0]
    if mesh.get_path_name() != f"{ROOT}/{name}.{name}":
        raise RuntimeError(f"ROSTER {name} unexpected FBX output name or package")
    if mesh.get_editor_property("physics_asset") != physics:
        _set(mesh, physics_asset=physics)
    return mesh


def _verify(mesh, name, skeleton, physics):
    if not isinstance(mesh, ue.SkeletalMesh) or mesh.get_path_name() != f"{ROOT}/{name}.{name}":
        raise RuntimeError(f"ROSTER {name} invalid mesh target")
    if mesh.get_editor_property("skeleton") != skeleton:
        raise RuntimeError(f"ROSTER {name} skeleton mismatch")
    if mesh.get_editor_property("physics_asset") != physics:
        raise RuntimeError(f"ROSTER {name} physics asset mismatch")
    probe = ue.SkeletalMeshComponent()
    probe.set_skeletal_mesh_asset(mesh)
    missing = [bone for bone in BONES if probe.get_bone_index(bone) < 0]
    if missing:
        raise RuntimeError(f"ROSTER {name} missing required bones: {', '.join(missing)}")
    ue.log(f"ROSTER {name} skeleton and physics verified, {probe.get_num_bones()} bones")


def view_arms(slot, body, source, skeleton, physics, update):
    view = "V" + slot[1:]
    fbx, mapping = source.with_stem(view), source.with_name(view + ".json")
    if not fbx.exists() and not mapping.exists():
        return
    remap = json.loads(mapping.read_text(encoding="utf8"))
    name = "SK_" + view
    path = ROOT + "/" + name
    exists = ue.EditorAssetLibrary.does_asset_exist(path)
    mesh = ue.load_asset(path) if exists else None
    if exists:
        _verify(mesh, name, skeleton, physics)
        if not update:
            return
    mesh = _import(fbx, name, skeleton, physics, exists)
    _verify(mesh, name, skeleton, physics)
    def key(mat):
        return str(mat.get_editor_property("imported_material_slot_name")).casefold()
    originals = {key(m): m.get_editor_property("material_interface")
                 for m in body.get_editor_property("materials")}
    targets = list(mesh.get_editor_property("materials"))
    for m in targets:
        _set(m, material_interface=originals[remap[key(m)]])
    _set(mesh, materials=targets)
    if not ue.EditorAssetLibrary.save_loaded_asset(mesh, False):
        raise RuntimeError(f"ROSTER {view}: cannot save view arms")
    ue.log(f"ROSTER {view} shares {len(targets)} body materials")


def main():
    jobs = _inputs()
    update = os.environ.get("RF_UPDATE") == "1"
    skeleton, physics = ue.load_asset(SKELETON), ue.load_asset(PHYSICS)
    if not isinstance(skeleton, ue.Skeleton) or not isinstance(physics, ue.PhysicsAsset):
        raise RuntimeError("ROSTER missing shared skeleton or physics template")
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, "Interchange.FeatureFlags.Import.FBX 0")
    for slot, (fbx, mapping) in jobs.items():
        name = "SK_" + slot
        path = ROOT + "/" + name
        exists = ue.EditorAssetLibrary.does_asset_exist(path)
        if exists:
            mesh = ue.load_asset(path)
            if not isinstance(mesh, ue.SkeletalMesh) or mesh.get_path_name() != path + "." + name:
                raise RuntimeError(f"ROSTER {slot} refusing to replace unrelated asset")
        if exists and not update:
            _verify(mesh, name, skeleton, physics)
            ue.log(f"ROSTER {slot} preserved existing mesh; RF_UPDATE=1 enables reimport")
            view_arms(slot, mesh, fbx, skeleton, physics, update)
            continue
        ue.log(f"ROSTER {slot} starting {'update' if exists else 'import'}")
        mesh = _import(fbx, name, skeleton, physics, exists)
        _verify(mesh, name, skeleton, physics)
        # assign saves only its generated assets and this verified roster mesh.
        count = Materials.assign(mesh, slot, mapping)
        view_arms(slot, mesh, fbx, skeleton, physics, update)
        ue.log(f"ROSTER {slot} saved {mesh.get_path_name()} with {count} material slots")
    ue.log(f"ROSTER completed {len(jobs)} selected slots")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        ue.log_error(f"ROSTER import failed ({type(exc).__name__}): {exc}")
        raise
