"""Blender 5.x background job. Transform supplied A-pose meshes into the reference bind pose.

RF_STAGE is a private folder with ref.fbx, binder/binder.exe and private.json.
Blender reads the sources. The SDK writer preserves the native joint axes.
"""
import json
import math
import os
from pathlib import Path
import subprocess
from collections import defaultdict

import bpy
from mathutils import Matrix, Vector

root = Path(os.environ["RF_STAGE"])
V = Vector


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def read_fbx(path):
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=False, use_image_search=False)
    bpy.context.view_layer.update()
    arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    return {b.name: arm.matrix_world @ b.head_local for b in arm.data.bones}


def smooth(x, a, b):
    t = min(1., max(0., (x-a)/(b-a)))
    return t*t*(3-2*t)


def frame(axis, width):
    y = axis.normalized()
    z = width.cross(y).normalized()
    return Matrix((y.cross(z), y, z)).transposed()


def make_binding(reference, joints):
    # Map endpoints before rotating a segment. Blending transformed points
    # with the original weights preserves seams on adjacent garment parts.
    bind = {}
    for side, tag in (("Left", "_l"), ("Right", "_r")):
        prefix = "bone_"+side
        def limb(key, nxt, bone, end):
            a, b = joints[prefix+key], joints[prefix+nxt]
            c, d = reference[bone+tag], reference[end+tag]
            v, w = b-a, d-c
            turn = v.rotation_difference(w).to_matrix()
            stretch = (w-turn@v) / v.length_squared
            bind[prefix+key] = (bone+tag, lambda p: c + turn@(p-a) + stretch*((p-a).dot(v)))
        limb("Arm", "ForeArm", "upperarm", "lowerarm")
        limb("ForeArm", "Hand", "lowerarm", "hand")
        limb("LegUpper", "Leg", "thigh", "calf")
        limb("Leg", "Ankle", "calf", "foot")
        for key, name in (("Ankle", "foot"), ("Toe", "ball")):
            shift = reference["foot"+tag]-joints[prefix+"Ankle"]
            shift.z = 0.
            bind[prefix+key] = (name+tag, lambda p, t=shift: p+t)
        a, b = joints[prefix+"Hand"], reference["hand"+tag]
        finger = prefix+"_Finger"
        if finger+"11" in joints and finger+"41" in joints:
            src = frame(joints[finger+"21"]-a, joints[finger+"11"]-joints[finger+"41"])
            dst = frame(reference["middle_01"+tag]-b, reference["index_01"+tag]-reference["pinky_01"+tag])
            turn = dst@src.transposed()
        else:
            turn = (a-joints[prefix+"ForeArm"]).rotation_difference(b-reference["lowerarm"+tag]).to_matrix()
        def hand(p, a=a, b=b, m=turn):
            return b + m@(p-a)
        bind[prefix+"Hand"] = ("hand"+tag, hand)
        for f, name in enumerate(("thumb", "index", "middle", "ring", "pinky")):
            for j in (1, 2):
                src = finger+str(f)+str(j)
                key = name+"_0"+str(j)+tag
                offset = reference[key]-hand(joints[src]) if src in joints else V()
                bind[src] = (key, lambda p, t=offset, op=hand: op(p)+t*.76)
        shift = reference["upperarm"+tag]-joints[prefix+"Arm"]
        bind[prefix+"Clav"] = ("clavicle"+tag, lambda p, t=shift: p+t)
    return bind


def unrigged(p, part):
    # Optional Y-up OBJ adapter. Its landmarks are in the same units as
    # the mesh, converted to metres by the configured scale at import.
    x, y, z = p
    s = 'Left' if x > 0 else 'Right'
    side = 'bone_'+s
    a = abs(x)
    if part in ('head', 'hat', 'hair'):
        return {'bone_Head': 1.}
    if part in ('bottom', 'shoe'):
        leg = 1.-smooth(z, .895, 1.065)
        ankle = 1.-smooth(z, .074, .19)
        toe = 1.-smooth(y, -.12, -.035)
        lower = 1.-smooth(z, .46, .616)
        return {'bone_Hips': 1.-leg, side+'LegUpper': leg*(1.-lower),
                side+'Leg': leg*lower*(1.-ankle), side+'Ankle': ankle*(1-toe), side+'Toe': ankle*toe}
    if part == 'top' and a > .15 and z > .83:
        arm = smooth(a, .143, .242) * (1.-smooth(z, 1.41, 1.52))
        reach = .65*(a-.176) + .76*(1.407-z)
        fore = smooth(reach, .178, .339)
        hand = smooth(reach, .445, .552)
        return {'bone_Spine1': 1-arm, side+'Arm': arm*(1-fore),
                side+'ForeArm': arm*fore*(1-hand), side+'Hand': arm*fore*hand}
    return {'bone_Spine1': 1.}


def torso(p, part, reference, joints):
    z = p.z
    offset = reference["pelvis"] - joints['bone_Hips']
    head = reference["head"] - joints["bone_Head"]
    pos = p + offset.lerp(head, smooth(z, joints['bone_Hips'].z, joints["bone_Neck"].z))
    if part in ('head', 'hair', 'hat') or z >= joints["bone_Head"].z:
        return "head", p + head
    for name in ("neck_02", "neck_01", "spine_05", "spine_04", "spine_03", "spine_02", "spine_01"):
        if pos.z >= reference[name].z:
            return name, pos
    return "pelvis", pos


def skin(pos, weights, part, bind, ref, joints):
    result = defaultdict(float)
    point = V()
    torso_chain = ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"]
    for name, w in weights.items():
        if w <= .0001: continue
        if name in bind:
            key, op = bind[name]
            result[key] += w
            point += op(pos)*w
        else:
            key, dest = torso(pos, part, ref, joints)
            if name.lower().startswith("head_") or name == "bone_Head":
                key, dest = "head", pos + ref["head"] - joints["bone_Head"]
            point += dest*w
            i = torso_chain.index(key)
            if i < len(torso_chain)-1:
                nxt = torso_chain[i+1]
                alpha = smooth(dest.z, ref[key].z, ref[nxt].z)
                result[nxt] += w*alpha
                w *= 1.-alpha
            result[key] += w
    total = sum(result.values())
    if total < .0001: raise RuntimeError("Unweighted vertex in "+part)
    weights = sorted(((k,v) for k,v in result.items() if v>.0001), key=lambda kv:-kv[1])[:6]
    return point/total, weights


def export_mesh(slot, vertices, triangles, kinds):
    out = root/(slot+'.txt')
    out.write_text(f'{len(vertices)} {len(triangles)} {len(kinds)}\n'+'\n'.join(vertices+triangles)+'\n', encoding='ascii')
    subprocess.run([str(root/'binder/binder.exe'),str(root/'ref.fbx'),str(out),str(root/(slot+'.fbx'))],check=True)
    print(slot, len(vertices), len(triangles), kinds)


def view_mesh(slot, vertices, triangles, kinds):
    # An explicit cut above the elbow prevents torso triangles stretching into the
    # near plane. Retain UVs, normals and the source skeletal weights on both arms.
    arms = {}
    for i, vertex in enumerate(vertices):
        p = vertex.split()
        links = [(key, float(w)) for key,w in zip(p[4::2], p[5::2])
                 if key.startswith(('upperarm_', 'lowerarm_', 'hand_', 'thumb_', 'index_', 'middle_', 'ring_', 'pinky_'))]
        if sum(w for _,w in links) > .72:
            arms[i] = ' '.join([*p[:3], str(len(links)), *(f'{key} {w}' for key,w in links)])
    selected, indices, faces, parts = [], {}, [], []
    for tri in triangles:
        p = tri.split()
        if not all(int(p[j]) in arms for j in (1,7,13)): continue
        for j in (1,7,13):
            i = int(p[j])
            if i not in indices:
                indices[i] = len(selected)
                selected.append(arms[i])
            p[j] = str(indices[i])
        k = int(p[0])
        if k not in parts: parts.append(k)
        p[0] = str(parts.index(k))
        faces.append(' '.join(p))
    view = 'V'+slot[1:]
    export_mesh(view, selected, faces, [kinds[k] for k in parts])
    mapping = {f'p{i+1:02}':f'p{k+1:02}' for i,k in enumerate(parts)}
    (root/(view+'.json')).write_text(json.dumps(mapping), encoding='utf8')


def extract(config, ref, slot):
    reset()
    path = Path(config['input'])
    obj = path.suffix.lower()=='.obj'
    if obj:
        bpy.ops.wm.obj_import(filepath=str(path), use_split_objects=True)
        joints = {k:V(v) for k,v in config['joints'].items()}
    else:
        joints = read_fbx(path)
    fix = Matrix.Identity(3)
    if not obj:
        head = next(o for o in bpy.context.scene.objects if o.type=='MESH' and '_head_' in o.name.lower())
        if (head.matrix_world@head.data.vertices[0].co).y > 1.:
            fix = Matrix.Rotation(math.pi/2, 3, 'X')
    bind = make_binding(ref, joints)
    vertices, triangles, kinds = [], [], []
    for o in sorted(bpy.context.scene.objects, key=lambda obj: obj.name):
        if o.type != 'MESH' or 'lobby' not in o.name.lower(): continue
        part = next((p for p in config['parts'] if '_'+p+'_' in o.name.lower()), None)
        if not part: continue
        mesh = o.data
        offset = len(vertices)
        for v in mesh.vertices:
            pos = fix@(o.matrix_world@v.co)*config['units']
            weights = {o.vertex_groups[g.group].name:g.weight for g in v.groups if g.weight>0}
            if obj: weights=unrigged(pos, part)
            if not weights: weights = {'bone_Head':1.} if part in ('hair','head','hat') else {'bone_Hips':1.}
            dest, links = skin(pos, weights, part, bind, ref, joints)
            vertices.append(' '.join([*(f'{c*100:.6f}' for c in dest),str(len(links)),*(f'{k} {w:.7f}' for k,w in links)]))
            v.co = dest
        if mesh.has_custom_normals:
            mesh.normals_split_custom_set([(0.,0.,0.)]*len(mesh.loops))
        mesh.update()
        mesh.calc_loop_triangles()
        uv = mesh.uv_layers.active.data
        normals = mesh.corner_normals
        for tri in mesh.loop_triangles:
            if obj:
                m = mesh.materials[tri.material_index].name.lower()
                kind = part if part=='hair' else next((k for k in config['materials'] if '_'+k+'_' in m),part)
            else:
                kind=config['parts'][part][tri.material_index]
            if kind=='-':continue
            if kind not in kinds: kinds.append(kind)
            line=[str(kinds.index(kind))]
            for i in tri.loops:
                line.append(str(offset+mesh.loops[i].vertex_index))
                line.extend(f'{v:.7f}' for v in (*normals[i].vector,*uv[i].uv))
            triangles.append(' '.join(line))
    if not {'head','top','bottom','shoe'}.issubset(kinds): raise RuntimeError((slot,kinds))
    export_mesh(slot, vertices, triangles, kinds)
    view_mesh(slot, vertices, triangles, kinds)
    (root/(slot+'.json')).write_text(json.dumps({f'p{i+1:02}':config['materials'][k] for i,k in enumerate(kinds)},indent=2),encoding='utf8')


reset()
target = read_fbx(root/'ref.fbx')
for index, config in enumerate(json.loads((root/'private.json').read_text(encoding='utf8'))):
    extract(config, target, f'R{index+1:02d}')
