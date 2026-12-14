"""Export the installed UE template's reference pose for a private, local conversion."""

import os
from pathlib import Path

import unreal as ue


stage = Path(os.environ["RF_STAGE"])
if not stage.is_absolute() or not stage.is_dir():
    raise RuntimeError("RF_STAGE must be an absolute path to a private working folder")
mesh = ue.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
if not isinstance(mesh, ue.SkeletalMesh):
    raise RuntimeError("Prepare the native template assets before exporting")
job = ue.AssetExportTask()
job.object = mesh
job.filename = str(stage / "ref.fbx")
job.automated = True
job.prompt = False
job.replace_identical = True
job.exporter = ue.SkeletalMeshExporterFBX()
options = ue.FbxExportOption()
options.set_editor_property("level_of_detail", False)
options.set_editor_property("collision", False)
job.options = options
if not ue.Exporter.run_asset_export_task(job):
    raise RuntimeError(str(job.errors))
ue.log("ROSTER template pose exported")
