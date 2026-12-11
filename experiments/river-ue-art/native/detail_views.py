"""Locked detail cameras and read-only source inventory, in UE cm."""
import json
import unreal as u
REFERENCE=((-585,1240,239),(-94,-1820,8),82.)
def bookmark(set_editor_view=False):
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    xyz,aim,fov=REFERENCE
    p=u.Vector(*xyz);rot=u.MathLibrary.find_look_at_rotation(p,u.Vector(*aim))
    cam=next((a for a in actors.get_all_level_actors() if a.get_actor_label()=='RF_SunnyBankReference'),None)
    if cam is None:
        cam=actors.spawn_actor_from_class(u.CameraActor,p,rot);cam.set_actor_label('RF_SunnyBankReference');cam.set_folder_path('Reference cameras')
    cam.set_actor_location_and_rotation(p,rot,False,False);cam.camera_component.set_field_of_view(fov)
    if set_editor_view:u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(p,rot)
    return cam.get_actor_label()

def inventory(qa):
    rows=[]
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        for c in a.get_components_by_class(u.StaticMeshComponent):
            sm=c.static_mesh
            if not sm or 'palm' not in sm.get_name().lower():continue
            points=[]
            if isinstance(c,u.InstancedStaticMeshComponent):
                for i in range(c.get_instance_count()):
                    t=c.get_instance_transform(i,world_space=True);v=t.translation
                    if abs(v.x)<3800 and abs(v.y)<3800:points.append([v.x,v.y,v.z,t.scale3d.z])
            else:
                v=a.get_actor_location();points.append([v.x,v.y,v.z,a.get_actor_scale3d().z])
            rows.append(dict(actor=a.get_actor_label(),mesh=sm.get_name(),slots=[str(x) for x in c.get_material_slot_names()],
                             mats=[c.get_material(i).get_name() for i in range(c.get_num_materials())],points=points))
    (qa/'surface-source-inventory.json').write_text(json.dumps(rows,indent=2))

def views(qa):
    # Deterministic near-bank coconut visible in both versions.
    points=[p for row in json.loads((qa/'surface-source-inventory.json').read_text()) for p in row['points']]
    x,y,z,s=min(points,key=lambda p:(p[0]-1150)**2+(p[1]+610)**2)
    return {'bank':((175,-470,194),(746,-907,103),63),
            'house':((870,-1060,400),(1660,-270,193),59),
            'bark':((x-125,y-145,z+164),(x,y,z+178),46),
            'wide':((-780,850,750),(130,-1780,145),78)}
