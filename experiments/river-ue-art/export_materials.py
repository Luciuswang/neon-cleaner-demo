# River art GLB re-export: copies the authored UE material constants into the glTF PBR factors.
# Run in UE 5.8 editor Python with RIVER_ART_GLB=<absolute NEW .glb path>. Read-only for the world.
# The build script must require a zero exit code, the final "SOURCE_UE_MATERIALS_OK" log line and the file.
import json, math, os, struct, tempfile, unreal

LEVEL = "/Game/RiverArt/L_BridgeBankPorch"
PREFIXES = ("RF_Bridge_", "RF_Bank_", "RF_Porch_")
N_ACTORS, N_MATS, MARK = 87, 12, "SOURCE_UE_MATERIALS_OK"
GLB_MAGIC, CH_JSON, CH_BIN = 0x46546C67, 0x4E4F534A, 0x004E4942
MEL, MP = unreal.MaterialEditingLibrary, unreal.MaterialProperty

def die(msg):
    raise RuntimeError("RIVER_ART_REEXPORT_FAILED: " + msg)

def input_node(mat, prop, cls, what):
    node = MEL.get_material_property_input_node(mat, prop)
    if node is None or not isinstance(node, cls):
        die("%s: %s input is %r, expected %s" % (mat.get_path_name(), what, node, cls.__name__))
    return node

def read_material(mat):
    if not isinstance(mat, unreal.Material):
        die("%s is not a native Material asset" % mat.get_path_name())
    c = input_node(mat, MP.MP_BASE_COLOR, unreal.MaterialExpressionConstant3Vector, "BaseColor").get_editor_property("constant")
    rough = input_node(mat, MP.MP_ROUGHNESS, unreal.MaterialExpressionConstant, "Roughness").get_editor_property("r")
    # This author's nonmetals leave the input disconnected (UE's default 0).
    metal = (0.0 if MEL.get_material_property_input_node(mat, MP.MP_METALLIC) is None
             else input_node(mat, MP.MP_METALLIC, unreal.MaterialExpressionConstant, "Metallic").get_editor_property("r"))
    vals = [float(c.r), float(c.g), float(c.b), float(rough), float(metal)]
    if not all(math.isfinite(v) and 0.0 <= v <= 1.0 for v in vals):
        die("%s has a value outside linear 0-1 (not clamped): %r" % (mat.get_path_name(), vals))
    return {"name": mat.get_name(), "base": vals[:3] + [1.0], "rough": vals[3], "metal": vals[4]}

def read_glb(path):
    chunks = []
    with open(path, "rb") as f:
        head = f.read(12)
        magic, ver, total = struct.unpack("<III", head) if len(head) == 12 else (0, 0, 0)
        if magic != GLB_MAGIC or ver != 2 or total != os.path.getsize(path):
            die("bad GLB header in " + path)
        while f.tell() < total:
            n, kind = struct.unpack("<II", f.read(8))
            data = f.read(n)
            if len(data) != n or n % 4:
                die("truncated or unaligned chunk in " + path)
            chunks.append((kind, data))
    if len(chunks) < 2 or chunks[0][0] != CH_JSON or chunks[1][0] != CH_BIN or not chunks[1][1]:
        die("expected a JSON chunk followed by a non-empty BIN chunk in " + path)
    return json.loads(chunks[0][1].decode("utf-8")), chunks

def build_glb(doc, chunks):
    js = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode("utf-8")
    js += b" " * (-len(js) % 4)
    body = b"".join(struct.pack("<II", len(d), k) + d for k, d in [(CH_JSON, js)] + chunks[1:])
    return struct.pack("<III", GLB_MAGIC, 2, 12 + len(body)) + body

def non_material(doc):  # everything except the materials array and asset.extras
    d = json.loads(json.dumps(doc))
    d.pop("materials", None)
    d.get("asset", {}).pop("extras", None)
    return d

def main():
    target = os.environ.get("RIVER_ART_GLB", "").strip()
    if not target or not os.path.isabs(target) or not target.lower().endswith(".glb"):
        die("RIVER_ART_GLB must be a non-blank absolute .glb path, got %r" % target)
    if os.path.lexists(target) or not os.path.isdir(os.path.dirname(target)):
        die("target already exists (never overwritten) or its directory is missing: " + target)
    world = unreal.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        die("could not load " + LEVEL)
    actors = [a for a in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.StaticMeshActor)
              if a.get_actor_label().startswith(PREFIXES)]
    by_label, mats = {}, {}
    for a in actors:
        label, comp = a.get_actor_label(), a.static_mesh_component
        if label in by_label or comp.get_num_materials() != 1 or comp.get_material(0) is None:
            die("%s: duplicate label, multi-material mesh or empty slot 0" % label)
        mat = comp.get_material(0)
        path = mat.get_path_name()
        if path not in mats:
            mats[path] = read_material(mat)
        by_label[label] = path
    if len(by_label) != N_ACTORS or len(mats) != N_MATS:
        die("expected %d actors / %d materials, found %d / %d" % (N_ACTORS, N_MATS, len(by_label), len(mats)))
    opts = unreal.GLTFExportOptions()
    opts.set_editor_property("bake_material_inputs", unreal.GLTFMaterialBakeMode.DISABLED)
    saved = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
    raw = os.path.join(tempfile.mkdtemp(prefix="river_art_raw_", dir=saved), "raw.glb")
    result = unreal.GLTFExporter.export_to_gltf(world, raw, opts, set(actors))
    if result is None or result is False or not os.path.isfile(raw):
        die("GLTFExporter.export_to_gltf failed for " + raw)
    doc, chunks = read_glb(raw)
    index_src, seen = {}, set()
    for node in doc.get("nodes", []):
        if "mesh" not in node:
            continue
        name = node.get("name")
        if name not in by_label or name in seen:
            die("mesh node %r is not exactly one expected actor label" % name)
        seen.add(name)
        prims = doc["meshes"][node["mesh"]]["primitives"]
        if len(prims) != 1 or "material" not in prims[0]:
            die("%s: exported mesh needs exactly one primitive with a material" % name)
        if index_src.setdefault(prims[0]["material"], by_label[name]) != by_label[name]:
            die("glTF material %d is used by actors with different UE materials (%s)" % (prims[0]["material"], name))
    if seen != set(by_label):
        die("actors missing from export: %s" % sorted(set(by_label) - seen))
    if sorted(index_src) != list(range(N_MATS)) or len(doc.get("materials", [])) != N_MATS \
            or len(set(index_src.values())) != N_MATS:
        die("glTF material indices do not map one-to-one onto the %d UE materials: %r" % (N_MATS, index_src))
    before = non_material(doc)
    for idx, path in index_src.items():
        v, m = mats[path], doc["materials"][idx]
        m["name"] = v["name"]
        m["pbrMetallicRoughness"] = {"baseColorFactor": v["base"], "roughnessFactor": v["rough"], "metallicFactor": v["metal"]}
        m.setdefault("extras", {})["ueMaterial"] = path
    doc.setdefault("asset", {}).setdefault("extras", {})["riverArtProvenance"] = {
        "marker": MARK, "level": LEVEL, "actors": N_ACTORS, "materials": N_MATS,
        "method": "PBR factors copied from UE material constant nodes; geometry from GLTFExporter, baking disabled"}
    tmp = "%s.tmp-%d" % (target, os.getpid())
    with open(tmp, "xb") as f:
        f.write(build_glb(doc, chunks))
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(tmp, target)  # atomic; fails if the target appeared meanwhile
    finally:
        os.remove(tmp)
    vdoc, vchunks = read_glb(target)
    if vchunks[1:] != chunks[1:] or non_material(vdoc) != before:
        die("final file changed geometry/binary data: " + target)
    for idx, path in index_src.items():
        v, m = mats[path], vdoc["materials"][idx]
        p = m["pbrMetallicRoughness"]
        if m["name"] != v["name"] or [p["baseColorFactor"], p["roughnessFactor"], p["metallicFactor"]] != [v["base"], v["rough"], v["metal"]]:
            die("read-back mismatch for material %d (%s)" % (idx, path))
        unreal.log("RIVER_ART material %d %s base=%r rough=%r metal=%r" % (idx, path, v["base"], v["rough"], v["metal"]))
    n_base = len({tuple(v["base"]) for v in mats.values()})
    n_rough = len({v["rough"] for v in mats.values()})
    if n_base < 2:
        die("all materials share one base colour; refusing to mark as diverse")
    unreal.log("%s actors=%d materials=%d distinct_base=%d distinct_rough=%d bytes=%d file=%s raw=%s"
               % (MARK, len(seen), N_MATS, n_base, n_rough, os.path.getsize(target), target, raw))

main()
