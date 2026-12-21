"""Open the private project without saving any transient changes back to its assets."""
for part in ('portrait','model','wardrobe_stage','bake'):runpart(part)

def start_stage():
    global ch,prepared
    registry=u.AssetRegistryHelpers.get_asset_registry()
    report={}
    for path in A.list_assets('/Game/LinXia',recursive=True,include_folder=False):
        load(str(path))
        deps=registry.get_dependencies(str(path).split('.')[0],u.AssetRegistryDependencyOptions(
            include_hard_package_references=True,include_soft_package_references=True))
        report[str(path)]=[str(s) for s in deps if str(s).startswith('/Game/') and not str(s).startswith('/Game/LinXia/')]
    write('asset_check.json',report)
    if any(report.values()):raise RuntimeError('Unexpected project dependencies')
    ch=load('/Game/LinXia/LinXia_V03')
    assert C.try_add_object_to_edit(ch)
    identify(ch,'reopened')
    # Regenerate all preview LODs from the saved shape. On a cold load the
    # archetype mesh can still be active even though the landmarks are correct.
    # Deliberately don't save the transient edit or change any controls.
    C.commit_face_state(ch)
    identify(ch,'applied')
    if (O/'reopened.json').read_bytes()!=(O/'applied.json').read_bytes():
        raise RuntimeError('Refreshing the preview changed saved parameters')
    log('Build enabled '+str(C.can_build_meta_human(ch)))
    stage_lights()
    cyclorama()
    # UE preview bindings are transient. Regenerate the hair binding after cold load.
    C.assemble_for_preview(ch)
    yield from wait(60)
    restyle(ch,'S_LowPonytail')
    show(ch)
    face=next(m for m in actor.get_components_by_class(u.SkeletalMeshComponent) if m.get_name()=='Face')
    task=u.AssetExportTask()
    task.object=face.get_editor_property('skeletal_mesh_asset')
    task.filename=str(O/'Head.fbx')
    task.automated=True
    task.prompt=False
    task.options=u.FbxExportOption()
    task.options.level_of_detail=False
    task.options.ascii=False
    if not u.Exporter.run_asset_export_task(task) or not (O/'Head.fbx').is_file():
        raise RuntimeError('Cannot verify the rendered head')
    log('Exported preview head for geometry validation')
    prepared={n:load(_LX_ROOT+'/Meshes/'+n+'/SM_LX_'+n) for n in ('jacket','rider','fitted','tattoo','braid','fringe')}
    _lx_mount(actor,prepared,180.,True)
    portrait_stance(prepared,actor)
    yield from wait(250)
    yield from wait(32)
    yield from deliver()
work=start_stage()
