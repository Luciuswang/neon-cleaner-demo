"""UE 5.8 editor script. Build only Riverfall's original vertex-driven FX materials."""
import unreal as ue

DEST = "/Game/RiverFX"
EDITOR = ue.EditorAssetLibrary
GRAPH = ue.MaterialEditingLibrary
PROPERTY = ue.MaterialProperty
BLEND = ue.BlendMode
VERSION = "RiverFX-01"


def build(name, mode, intensity):
    path = DEST + "/" + name
    if EDITOR.does_asset_exist(path):
        old = EDITOR.load_asset(path)
        if not isinstance(old, ue.Material) or EDITOR.get_metadata_tag(old, "RiverFX") != VERSION:
            raise RuntimeError("Preserving unknown local asset " + path)
        return
    mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, DEST, ue.Material, ue.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(path)
    mat.set_editor_property("blend_mode", mode)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    def node(kind, x, y, **params):
        result = GRAPH.create_material_expression(mat, getattr(ue, "MaterialExpression" + kind), x, y)
        for key, val in params.items():
            result.set_editor_property(key, val)
        return result

    def link(src, dst, socket):
        if not GRAPH.connect_material_expressions(src, "", dst, socket):
            raise RuntimeError("Pin error " + socket)

    # Keep vertex color values legible at the outdoor manual exposure. Preserve
    # relative material hue and allow the scene's tonemapper and bloom to operate.
    color = node("VertexColor", -970, -40)
    scale = node("Multiply", -665, -90, const_b=intensity)
    link(color, scale, "A")
    exposure = node("EyeAdaptation", -960, 320)
    safe = node("Max", -660, 260, const_b=0.00001)
    link(exposure, safe, "A")
    exposed = node("Divide", -340, -45)
    link(scale, exposed, "A")
    link(safe, exposed, "B")
    if not GRAPH.connect_material_property(exposed, "", PROPERTY.MP_EMISSIVE_COLOR):
        raise RuntimeError("Missing RGB")
    if mode != BLEND.BLEND_OPAQUE and not GRAPH.connect_material_property(color, "A", PROPERTY.MP_OPACITY):
        raise RuntimeError("Missing alpha")
    GRAPH.layout_material_expressions(mat)
    GRAPH.recompile_material(mat)
    EDITOR.set_metadata_tag(mat, "RiverFX", VERSION)
    if not EDITOR.save_loaded_asset(mat, False):
        raise RuntimeError("Could not save " + path)
    ue.log("RiverFX saved " + path)


for args in (("M_Chips", BLEND.BLEND_OPAQUE, 1.0), ("M_Mist", BLEND.BLEND_TRANSLUCENT, 1.0),
             ("M_Sparks", BLEND.BLEND_ADDITIVE, 5.0)):
    build(*args)
ue.log("RiverFX finished " + VERSION)
