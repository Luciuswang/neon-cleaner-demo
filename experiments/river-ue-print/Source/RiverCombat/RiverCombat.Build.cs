using UnrealBuildTool;

public class RiverCombat : ModuleRules
{
    public RiverCombat(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        bUseUnity = false;
        PrivateDependencyModuleNames.AddRange(new[] { "Chaos", "Sockets", "Networking", "ApplicationCore" });
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "NetCore", "PhysicsCore",
            "AIModule", "NavigationSystem", "EnhancedInput", "ProceduralMeshComponent",
            "RenderCore", "SlateCore", "Slate", "UMG"
        });
    }
}
