#include "Modules/ModuleManager.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

#if WITH_EDITOR || (PLATFORM_WINDOWS && UE_BUILD_DEVELOPMENT)
void TickRiverVerification(UWorld* World, ELevelTick TickType, float DeltaSeconds);
#endif

class FRiverCombatModule final : public FDefaultGameModuleImpl
{
#if WITH_EDITOR || (PLATFORM_WINDOWS && UE_BUILD_DEVELOPMENT)
    FDelegateHandle Probe;
    void StartupModule() override
    {
        FDefaultGameModuleImpl::StartupModule();
        // Development builds only. No operating-system input or window capture.
        if (FParse::Param(FCommandLine::Get(),TEXT("RiverCheck")) &&
            (FParse::Param(FCommandLine::Get(),TEXT("nullrhi")) ||
             FParse::Param(FCommandLine::Get(),TEXT("RenderOffscreen"))))
        {
            Probe = FWorldDelegates::OnWorldPostActorTick.AddStatic(&TickRiverVerification);
        }
    }
    void ShutdownModule() override
    {
        if (Probe.IsValid()) FWorldDelegates::OnWorldPostActorTick.Remove(Probe);
        FDefaultGameModuleImpl::ShutdownModule();
    }
#endif
};

IMPLEMENT_PRIMARY_GAME_MODULE(FRiverCombatModule, RiverCombat, "RiverPrint");
