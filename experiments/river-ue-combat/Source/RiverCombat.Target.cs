using UnrealBuildTool;

public class RiverCombatTarget : TargetRules
{
    public RiverCombatTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V7;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
        ExtraModuleNames.Add("RiverCombat");
    }
}
