"""Optional skeletal asset studies. Content/RiverStudies is excluded from all cooks."""
import unreal as u
from pathlib import Path
import re

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
E=u.EditorAssetLibrary
pairs=dict(re.findall(r'TEXT\("([^"]+)"\),TEXT\("([^"]+)"\)',(root/'Source/RiverCombat/RiverSurfacePairs.inl').read_text()))
count=0
for part in 'RV':
    for i in (1,2,3):
        name='SK_'+part+'0'+str(i)
        original=E.load_asset('/Game/LocalRoster/'+name)
        dest='/Game/RiverStudies/Characters/'+name+'_Print'
        source=original.get_editor_property('materials')
        make=not E.does_asset_exist(dest)
        study=E.duplicate_loaded_asset(original,dest) if make else E.load_asset(dest)
        assert study and study.get_editor_property('skeleton')==original.get_editor_property('skeleton')
        slots=list(study.get_editor_property('materials'))
        assert len(source)==len(slots)
        for i_slot,(old,new) in enumerate(zip(source,slots)):
            expected=pairs[old.material_interface.get_path_name()]
            if make:
                new.set_editor_property('material_interface',E.load_asset(expected))
                slots[i_slot]=new
            assert new.material_interface.get_path_name()==expected
            count+=1
        if make:
            study.set_editor_property('materials',slots)
            E.set_metadata_tag(study,'RiverStudy',original.get_path_name())
            assert E.save_loaded_asset(study,False)
        assert all(x.material_interface.get_path_name().startswith('/Game/RiverPrint/Surfaces/Character/') for x in study.get_editor_property('materials'))
u.log('COSTUME STUDIES OK models=6 slots='+str(count))
