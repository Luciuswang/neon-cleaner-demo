"""Editor-only native materials for local roster meshes. No import-time editing."""

import hashlib
from pathlib import Path
import re
import shutil
import tempfile

import unreal as ue


_assets = ue.EditorAssetLibrary
_edit = ue.MaterialEditingLibrary
_tools = ue.AssetToolsHelpers.get_asset_tools()

# Dielectric roughness and UE specular level (0.5 corresponds to 4% F0).
_surface = {
    "hair": (0.43, 0.50), "head": (0.53, 0.36), "body": (0.57, 0.36),
    "top": (0.77, 0.31), "bottom": (0.73, 0.32), "hat": (0.70, 0.33),
    "shoe": (0.50, 0.44),
}


def _set(obj, **props):
    for key, value in props.items():
        obj.set_editor_property(key, value)
    return obj


def _save(asset):
    if not _assets.save_loaded_asset(asset, False):
        raise RuntimeError("Roster save failed: " + asset.get_name())


def _existing(folder, name, cls):
    path = folder + "/" + name
    if not _assets.does_asset_exist(path):
        return None
    asset = _assets.load_asset(path)
    if not isinstance(asset, cls):
        raise RuntimeError("Unexpected or unreadable roster asset: " + name)
    return asset


def _texture(folder, channel, source):
    # Interchange may ignore destination_name. Stage an anonymous copy so even
    # import metadata and engine logs use a generic basename. Deduplicate by role.
    path = Path(source)
    if not path.is_absolute() or not path.is_file():
        raise ValueError("Missing absolute texture source for " + channel)
    digest = hashlib.blake2b(digest_size=10)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    name = "T_" + channel + "_" + digest.hexdigest()
    texture = _existing(folder, name, ue.Texture2D)
    if texture:
        return texture
    with tempfile.TemporaryDirectory(prefix="Roster_") as temp:
        staged = Path(temp) / (name + path.suffix.lower())
        shutil.copyfile(path, staged)
        task = _set(ue.AssetImportTask(), filename=str(staged), automated=True,
                    destination_path=folder, destination_name=name,
                    replace_existing=False, save=False)
        _tools.import_asset_tasks([task])
        texture = next((obj for obj in task.get_objects()
                        if isinstance(obj, ue.Texture2D) and obj.get_name() == name), None)
        if not texture:
            raise RuntimeError("Texture import failed for " + channel)
        c = ue.TextureCompressionSettings
        compression = {"base": c.TC_DEFAULT, "normal": c.TC_NORMALMAP, "spec": c.TC_MASKS}
        _set(texture, compression_settings=compression[channel], srgb=channel == "base",
             compression_no_alpha=False, virtual_texture_streaming=False)
        _save(texture)
    return texture


def _master(folder, textures, masked, double_sided):
    # One graph per required permutation. Omit absent samples entirely.
    name = "M_Lit_" + ("Mask" if masked else "Two" if double_sided else "Opaque")
    name += ("_N" if "normal" in textures else "") + ("_S" if "spec" in textures else "")
    mat = _existing(folder, name, ue.Material)
    if mat:
        return mat
    mat = _tools.create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Cannot create " + name)
    _set(mat, shading_model=ue.MaterialShadingModel.MSM_DEFAULT_LIT,
         blend_mode=ue.BlendMode.BLEND_MASKED if masked else ue.BlendMode.BLEND_OPAQUE,
         two_sided=double_sided, opacity_mask_clip_value=0.33)
    usage = ue.MaterialUsage.MATUSAGE_SKELETAL_MESH
    _edit.set_base_material_usage(mat, usage, True)

    def node(cls, x, y, **props):
        return _set(_edit.create_material_expression(mat, cls, x, y), **props)

    def sample(channel, sampler, y):
        return node(ue.MaterialExpressionTextureSampleParameter2D, -850, y,
                    parameter_name=channel, texture=textures[channel], sampler_type=sampler)

    def output(expr, prop, pin=""):
        if not _edit.connect_material_property(expr, pin, prop):
            raise RuntimeError(f"{name}: cannot connect {prop}")

    p, s = ue.MaterialProperty, ue.MaterialSamplerType
    base = sample("base", s.SAMPLERTYPE_COLOR, -400)
    output(base, p.MP_BASE_COLOR, "RGB")
    if masked:
        output(base, p.MP_OPACITY_MASK, "A")
    if "normal" in textures:
        output(sample("normal", s.SAMPLERTYPE_NORMAL, 600), p.MP_NORMAL, "RGB")
    rough = node(ue.MaterialExpressionScalarParameter, -410, 330,
                 parameter_name="Roughness", default_value=0.6)
    output(rough, p.MP_ROUGHNESS)
    level = node(ue.MaterialExpressionScalarParameter, -850, 350,
                 parameter_name="SpecLevel", default_value=0.4)
    if "spec" in textures:
        # Treat the red channel as a linear, normalized specular intensity.
        mask = sample("spec", s.SAMPLERTYPE_MASKS, 0)
        product = node(ue.MaterialExpressionMultiply, -410, 40)
        if not (_edit.connect_material_expressions(mask, "R", product, "A") and
                _edit.connect_material_expressions(level, "", product, "B")):
            raise RuntimeError(name + ": cannot wire specular mask")
        level = product
    output(level, p.MP_SPECULAR)
    errors = _edit.recompile_material(mat)
    if errors:
        raise RuntimeError(f"{name}: shader compilation failed: {list(errors)}")
    if not _edit.has_material_usage(mat, usage):
        raise RuntimeError(name + ": missing skeletal mesh usage")
    _save(mat)
    return mat


def _instance(folder, index, entry, cache):
    textures = {}
    for channel in ("base", "normal", "spec"):
        source = entry.get(channel)
        if not source:
            if channel == "base":
                raise ValueError("Required base texture missing")
            continue
        key = (channel, str(source))
        if key not in cache:
            cache[key] = _texture(folder, channel, source)
        textures[channel] = cache[key]
    kind = str(entry.get("kind", "")).lower()
    masked = bool(entry.get("masked", False))
    parent = _master(folder, textures, masked, masked or kind == "hair")
    name = f"MI_P{index + 1:02d}"
    cls = ue.MaterialInstanceConstant
    mi = _existing(folder, name, cls)
    if not mi:
        mi = _tools.create_asset(name, folder, cls, ue.MaterialInstanceConstantFactoryNew())
    if not mi:
        raise RuntimeError("Cannot create " + name)
    if mi.get_editor_property("parent") != parent:
        _edit.set_material_instance_parent(mi, parent)
        _edit.clear_all_material_instance_parameters(mi)
    for key, value in textures.items():
        _edit.set_material_instance_texture_parameter_value(mi, key, value)
        if _edit.get_material_instance_texture_parameter_value(mi, key) != value:
            raise RuntimeError(f"{name}: failed to bind {key}")
    rough, spec = _surface.get(kind, (0.62, 0.4))
    for key, value in (("Roughness", rough), ("SpecLevel", spec)):
        _edit.set_material_instance_scalar_parameter_value(mi, key, value)
        if abs(_edit.get_material_instance_scalar_parameter_value(mi, key) - value) > 0.00001:
            raise RuntimeError(f"{name}: failed to set {key}")
    _edit.update_material_instance(mi)
    _save(mi)
    return mi


def assign(mesh, slot, mapping):
    """Bind all slots by name, preserving section indices and imported slot metadata."""
    if not re.fullmatch(r"R0[1-8]", slot) or not isinstance(mesh, ue.SkeletalMesh):
        raise ValueError("Expected a roster skeletal mesh and R01 through R08")
    folder = "/Game/LocalRoster/" + slot
    entries = {str(k).casefold(): v for k, v in mapping.items()}
    materials = list(mesh.get_editor_property("materials"))
    if not materials or len(entries) != len(mapping):
        raise ValueError(slot + ": empty mesh material list or ambiguous mapping")
    keys = []
    for index, material in enumerate(materials):
        names = [str(material.get_editor_property(k)).casefold()
                 for k in ("imported_material_slot_name", "material_slot_name")]
        # Prefer exact matches before stripping Blender duplicate or FBX skin suffixes.
        names += [re.sub(r"(?:[._]\d{3}|_skin\d+)$", "", n) for n in names]
        key = next((n for n in names if n in entries), None)
        if key is None:
            raise ValueError(f"{slot}: no mapping for mesh material index {index}")
        keys.append(key)
    cache, instances = {}, {}
    for index, key in enumerate(keys):
        if key not in instances:
            ue.log(f"ROSTER {slot}: preparing material index {index}")
            instances[key] = _instance(folder, index, entries[key], cache)
    for material, key in zip(materials, keys):
        _set(material, material_interface=instances[key])
    _set(mesh, materials=materials)
    _save(mesh)
    ue.log(f"ROSTER {slot}: bound {len(keys)} material slots, {len(instances)} instances, "
           f"{len(cache)} texture inputs, {len(entries) - len(instances)} unused mappings")
    return len(keys)
