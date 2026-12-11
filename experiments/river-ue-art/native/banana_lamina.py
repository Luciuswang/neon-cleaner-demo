"""Leaf midrib, oblique wax veins and transmitted sun; never affects stems."""
import unreal as u
def run():
    e=u.EditorAssetLibrary;m=u.MaterialEditingLibrary;d='/Game/RiverNative/Materials';name='M_RiverBananaLamina'
    mat=e.load_asset(d+'/'+name) if e.does_asset_exist(d+'/'+name) else None
    if not mat:
        mat=u.AssetToolsHelpers.get_asset_tools().create_asset(name,d,u.Material,u.MaterialFactoryNew())
        mat.set_editor_property('two_sided',True);mat.set_editor_property('used_with_instanced_static_meshes',True)
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        def node(key):return m.create_material_expression(mat,getattr(u,'MaterialExpression'+key))
        uv=node('TextureCoordinate')
        def fx(code,src,pin='UV'):
            c=node('Custom');c.set_editor_property('code',code);c.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
            i=u.CustomInput();i.set_editor_property('input_name',pin);c.set_editor_property('inputs',[i]);assert m.connect_material_expressions(src,'',c,pin);return c
        col=fx('''float x=abs(UV.x-.5)*2.;float s=(UV.y-.13*x+.023*sin(14.*x+UV.y*39.))*58.;
float v=1.-smoothstep(.04,.25,abs(frac(s)-.5));float rib=1.-smoothstep(.009,.035,x);
float mottle=.52+.19*sin(61.*UV.y+7.*x)+.12*sin(17.*UV.x+UV.y*23.);
float3 g=lerp(float3(.027,.058,.012),float3(.113,.161,.035),mottle);
return lerp(g*(1.+.30*v)+float3(.017,.007,.002)*x*x,float3(.18,.218,.064),rib);''',uv)
        subs=fx('return C*float3(.63,.83,.38);',col,'C')
        assert m.connect_material_property(col,'',u.MaterialProperty.MP_BASE_COLOR)
        assert m.connect_material_property(subs,'',u.MaterialProperty.MP_SUBSURFACE_COLOR)
        r=node('Constant');r.set_editor_property('r',.49);m.connect_material_property(r,'',u.MaterialProperty.MP_ROUGHNESS)
        m.recompile_material(mat);assert e.save_loaded_asset(mat,False)
    count=0
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            if not c.static_mesh or c.static_mesh.get_name()!='VillageBanana':continue
            for i,slot in enumerate(c.get_material_slot_names()):
                if any(s in str(slot).lower() for s in ('blades','new_growth')):
                    c.modify();c.set_material(i,mat);count+=1
    assert count;return count
