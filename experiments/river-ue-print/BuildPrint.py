"""UE 5.8 editor commandlet. Bake the dual-palette HLSL into a portable cooked material."""
from pathlib import Path
import hashlib
import unreal as u

E, G = u.EditorAssetLibrary, u.MaterialEditingLibrary
src = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Woodcut.ush'
code = src.read_text(encoding='utf-8-sig')
version = hashlib.sha256(code.encode()).hexdigest()
folder, name = '/Game/RiverPrint', 'M_Woodcut'
path = folder + '/' + name
if E.does_asset_exist(path):
    m = E.load_asset(path)
    if not E.get_metadata_tag(m, 'RiverPrintSource'):
        raise RuntimeError('Preserving unrecognized material')
    G.delete_all_material_expressions(m)
else:
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.Material,u.MaterialFactoryNew())
if not m:
    raise RuntimeError('Could not create '+path)
m.set_editor_property('material_domain',u.MaterialDomain.MD_POST_PROCESS)
m.set_editor_property('blendable_location',u.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
m.set_editor_property('blendable_priority',10)
expr = G.create_material_expression(m,u.MaterialExpressionCustom,-470,0)
expr.set_editor_property('description','Riverfall | two inks / visible figures')
expr.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
expr.set_editor_property('code',code)
nodes = [('Paper','PPI_POST_PROCESS_INPUT0'),('EyeZ','PPI_SCENE_DEPTH'),('FigureZ','PPI_CUSTOM_DEPTH')]
inputs=[]
for socket,_ in nodes:
    pin=u.CustomInput()
    pin.set_editor_property('input_name',socket)
    inputs.append(pin)
expr.set_editor_property('inputs',inputs)
for i,(socket,channel) in enumerate(nodes):
    n=G.create_material_expression(m,u.MaterialExpressionSceneTexture,-1000,320*i-300)
    n.set_editor_property('scene_texture_id',getattr(u.SceneTextureId,channel))
    if not G.connect_material_expressions(n,'',expr,socket):
        raise RuntimeError(socket)
if not G.connect_material_property(expr,'',u.MaterialProperty.MP_EMISSIVE_COLOR):
    raise RuntimeError('Could not connect material output')
G.recompile_material(m)
E.set_metadata_tag(m,'RiverPrintSource',version)
if not E.save_loaded_asset(m,False):
    raise RuntimeError('Material save failed')
u.log('RiverPrint material ready '+version)
