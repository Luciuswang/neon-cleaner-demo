using UnrealBuildTool;

public class RiverCombatEditorTarget : TargetRules
{
    public RiverCombatEditorTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V7;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
        ExtraModuleNames.Add("RiverCombat");
    }
}
