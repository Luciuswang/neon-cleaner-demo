"""Run only on a disposable Windows cook copy, never on artist source assets."""
from pathlib import Path
import unreal as u

project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if not (project/'Saved/IsolatedPrintCook.flag').exists() or (project/'Content/RiverStudies').exists():
    raise RuntimeError('Use a disposable cook copy without editor study assets')
E,G=u.EditorAssetLibrary,u.MaterialEditingLibrary
usage=u.MaterialUsage.MATUSAGE_NANITE
for path in ('/Game/RiverConcept/Canopy/M_ForestCrown_5d77c1e05c58',
             '/Game/RiverPrint/Surfaces/Canopy/MI_M_ForestCrown_5d77c1e05c58_8de4c393'):
    asset=E.load_asset(path)
    parent=asset
    while isinstance(parent,u.MaterialInstance):
        parent=parent.get_editor_property('parent')
    assert parent.get_path_name().startswith('/Game/')
    G.set_base_material_usage(parent,usage,True)
    G.recompile_material(parent)
    assert E.save_loaded_asset(parent,False)
    if parent!=asset:
        G.update_material_instance(asset)
        assert E.save_loaded_asset(asset,False)
    assert G.has_material_usage(asset,usage)
    u.log("NANITE VERIFIED "+path)
