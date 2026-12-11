"""rf_cumulus_sky.py — UE 5.8 editor Python. import rf_cumulus_sky; rf_cumulus_sky.run()"""
import json
import unreal

WORLD = "/Game/RiverNative/L_RiverVillage"
STOCK = "/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst"
MI_DIR, MI_NAME = "/Game/RiverNative/Materials", "MI_RF_CumulusCloud"
LABEL = "RF_VolumetricCloud"
EXPECTED = ("RF_SkyAtmosphere", "RF_Sun", "RF_SkyBounce", "RF_FixedExposure")
# Only these exact names count as a "known" coverage parameter; anything else is left stock.
COVERAGE_NAMES = ("Coverage", "CloudCoverage", "Cloud Coverage")
COVERAGE_SCALE, COVERAGE_MAX = 0.8, 0.45   # lighter than stock, never denser
LAYER = {"layer_bottom_altitude": 2.6,     # km: small, distant-looking puffs
         "layer_height": 1.1,              # km: thin layer keeps cumulus soft, not towering
         "tracing_max_distance": 50.0}

MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary


def _owned_mi(parent, m):
    path = f"{MI_DIR}/{MI_NAME}"
    mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
    m["mi_created"] = mi is None
    if mi is None:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            MI_NAME, MI_DIR, unreal.MaterialInstanceConstant,
            unreal.MaterialInstanceConstantFactoryNew())
    if mi is None:
        return None
    if mi.get_editor_property("parent") != parent:
        MEL.set_material_instance_parent(mi, parent)
    names = [str(n) for n in MEL.get_scalar_parameter_names(parent)]
    m["stock_scalar_params"] = names
    hits = [n for n in names if n in COVERAGE_NAMES]
    m["coverage_param"] = hits[0] if len(hits) == 1 else None
    if len(hits) == 1:
        stock = MEL.get_material_instance_scalar_parameter_value(parent, hits[0])
        value = round(min(stock * COVERAGE_SCALE, COVERAGE_MAX, stock), 4)
        current = MEL.get_material_instance_scalar_parameter_value(mi, hits[0])
        m["coverage_stock"], m["coverage_value"] = stock, value
        if abs(current - value) > 1e-4:
            MEL.set_material_instance_scalar_parameter_value(mi, hits[0], value)
            MEL.update_material_instance(mi)
    return mi


def run(save=False):
    m = {"ok": False, "world": WORLD, "errors": []}
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if not world or world.get_path_name().split(".")[0] != WORLD:
        m["errors"].append(f"open {WORLD} first; current={world.get_path_name() if world else None}")
        return m

    ad = EAL.find_asset_data(STOCK)
    parent = ad.get_asset() if ad and ad.is_valid() else None
    m["stock_material_verified"] = isinstance(parent, unreal.MaterialInterface)
    if not m["stock_material_verified"]:
        m["errors"].append(f"registry could not verify {STOCK}")
        return m

    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = eas.get_all_level_actors()
    labels = {a.get_actor_label() for a in actors}
    m["missing_existing_rig"] = [n for n in EXPECTED if n not in labels]
    clouds = [a for a in actors if isinstance(a, unreal.VolumetricCloud)]
    m["cloud_actors_before"] = len(clouds)

    with unreal.ScopedEditorTransaction("RF cumulus volumetric cloud"):
        mi = _owned_mi(parent, m)
        if mi is None:
            m["errors"].append("could not create owned material instance")
            return m
        cloud = next((a for a in clouds if a.get_actor_label() == LABEL),None)
        if not cloud and clouds:raise RuntimeError("Unowned cloud layer present; refusing to stack/overwrite.")
        m["cloud_spawned"] = cloud is None
        if cloud is None:
            cloud = eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0))
            cloud.set_actor_label(LABEL)
        cloud.set_folder_path("RF_Sky")
        comp = cloud.get_component_by_class(unreal.VolumetricCloudComponent)
        comp.modify()
        applied = {}
        for prop, val in LAYER.items():
            try:
                if abs(comp.get_editor_property(prop) - val) > 1e-4:
                    comp.set_editor_property(prop, val)
                applied[prop] = comp.get_editor_property(prop)
            except Exception as e:  # property renamed in this engine build: report, don't guess
                m["errors"].append(f"{prop}: {e}")
        if comp.get_editor_property("material") != mi:
            comp.set_editor_property("material", mi)
        assert not m["missing_existing_rig"]
        sun=next(a for a in actors if a.get_actor_label()=="RF_Sun")
        sun.modify();sun.set_actor_rotation(unreal.Rotator(pitch=-51,yaw=-121),False)
        sun.light_component.modify();sun.light_component.set_intensity(68500.)
        sun.light_component.set_light_color(unreal.LinearColor(1.,.943,.836,1.))
        sun.light_component.set_editor_property("light_source_angle",1.35)
        sun.light_component.set_editor_property("cast_cloud_shadows",False)
        m["sunLux"]=sun.light_component.get_editor_property("intensity")

    m.update(cloud_actor=cloud.get_actor_label(), layer=applied,
             material=mi.get_path_name(),
             cloud_actors_after=len([a for a in eas.get_all_level_actors()
                                     if isinstance(a, unreal.VolumetricCloud)]))
    if save:
        m["mi_saved"] = EAL.save_loaded_asset(mi, only_if_is_dirty=True)
        m["level_saved"] = unreal.get_editor_subsystem(
            unreal.LevelEditorSubsystem).save_current_level()
    m["ok"] = not m["errors"]
    unreal.log(json.dumps(m))
    return m
