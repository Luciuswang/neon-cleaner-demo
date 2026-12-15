#include "RiverStyle.h"
#include "RiverGame.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/WorldSettings.h"
#include "Materials/MaterialInterface.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

bool FRiverStyle::IsPrint(UWorld* World)
{
    const auto* Style = World ? World->GetSubsystem<URiverStyleSubsystem>() : nullptr;
    return Style && Style->IsPrint();
}

void FRiverStyle::Toggle(UWorld* World)
{
    if (auto* Style = World ? World->GetSubsystem<URiverStyleSubsystem>() : nullptr)
        Style->SetPrint(!Style->IsPrint(), true);
}

void URiverStyleSubsystem::OnWorldBeginPlay(UWorld& World)
{
    Super::OnWorldBeginPlay(World);
    if (!World.IsGameWorld() || World.GetNetMode()==NM_DedicatedServer ||
        FParse::Param(FCommandLine::Get(),TEXT("nullrhi"))) return;

    auto* Ink = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/RiverPrint/M_Woodcut.M_Woodcut"));
    if (!Ink)
    {
        UE_LOG(LogTemp, Warning, TEXT("PRINT layer unavailable, keeping original look"));
        return;
    }
    Layer = NewObject<UPostProcessComponent>(World.GetWorldSettings());
    Layer->bUnbound = true;
    Layer->Priority = 500.f;
    Layer->bEnabled = false;
    Layer->Settings.AddBlendable(Ink,1.f);
    Layer->RegisterComponent();
    bool bSaved = true;
    GConfig->GetBool(TEXT("Riverfall.Visuals"), TEXT("Print"), bSaved, GGameUserSettingsIni);
    if (FParse::Param(FCommandLine::Get(),TEXT("RiverOriginal"))) bSaved = false;
    if (FParse::Param(FCommandLine::Get(),TEXT("RiverInk"))) bSaved = true;
    SetPrint(bSaved,false);
}

void URiverStyleSubsystem::SetPrint(bool bRequested, bool bSave)
{
    if (!Layer) return;
    Layer->bEnabled = bActive = bRequested;
    // Mark visible render geometry only. The material rejects silhouettes behind walls.
    int32 Marked = 0;
    for (TActorIterator<ARiverFighter> It(GetWorld()); It; ++It)
    {
        TInlineComponentArray<USkeletalMeshComponent*> Parts;
        It->GetComponents(Parts);
        for (auto* Mesh : Parts)
        {
            Mesh->SetRenderCustomDepth(bActive);
            ++Marked;
        }
    }
    if (bSave && !FParse::Param(FCommandLine::Get(),TEXT("RiverCheck")))
    {
        GConfig->SetBool(TEXT("Riverfall.Visuals"),TEXT("Print"),bActive,GGameUserSettingsIni);
        GConfig->Flush(false,GGameUserSettingsIni);
    }
    UE_LOG(LogTemp,Display,TEXT("PRINT active=%d parts=%d localChange=%d"),bActive,Marked,bSave);
}

void URiverStyleSubsystem::Deinitialize()
{
    if (IsValid(Layer)) Layer->DestroyComponent();
    Layer = nullptr;
    Super::Deinitialize();
}
