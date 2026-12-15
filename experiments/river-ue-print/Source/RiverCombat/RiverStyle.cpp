#include "RiverStyle.h"
#include "RiverGame.h"
#include "Components/MeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Level.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/WorldSettings.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"

namespace
{
constexpr FRiverSurfacePair SurfacePairs[] = {
#include "RiverSurfacePairs.inl"
};

// A preview map has already baked the print overrides. Infer whether removing
// one exposes the correct source, or whether the source itself is an override.
UMaterialInterface* AssetDefault(UMeshComponent* Mesh, int32 Index)
{
    if (auto* Static = Cast<UStaticMeshComponent>(Mesh))
        return Static->GetStaticMesh() ? Static->GetStaticMesh()->GetMaterial(Index) : nullptr;
    if (auto* Skel = Cast<USkeletalMeshComponent>(Mesh))
    {
        const auto* Asset = Skel->GetSkeletalMeshAsset();
        if (Asset && Asset->GetMaterials().IsValidIndex(Index))
            return Asset->GetMaterials()[Index].MaterialInterface.Get();
    }
    return nullptr; // Procedural sections have no backing asset.
}
}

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
    if (!World.IsGameWorld() || World.GetNetMode()==NM_DedicatedServer || !FApp::CanEverRender() ||
        FParse::Param(FCommandLine::Get(),TEXT("nullrhi"))) return;

    ByPath.Reserve(2 * UE_ARRAY_COUNT(SurfacePairs));
    for (const auto& Pair : SurfacePairs)
    {
        if (ByPath.Contains(Pair.Original) || ByPath.Contains(Pair.Print) || !FCString::Stricmp(Pair.Original, Pair.Print))
        {
            UE_LOG(LogTemp, Error, TEXT("PRINT ambiguous surface mapping %s -> %s"), Pair.Original, Pair.Print);
            bMappingError = true;
            continue;
        }
        ByPath.Add(Pair.Original, &Pair);
        ByPath.Add(Pair.Print, &Pair);
    }
    if (!FParse::Param(FCommandLine::Get(), TEXT("RiverSurfaceOnly")))
    {
        if (auto* Ink = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/RiverPrint/M_Woodcut.M_Woodcut")))
        {
            Layer = NewObject<UPostProcessComponent>(World.GetWorldSettings());
            Layer->bUnbound = true;
            Layer->Priority = 500.f;
            Layer->bEnabled = false;
            Layer->Settings.AddBlendable(Ink,1.f);
            Layer->RegisterComponent();
        }
        else UE_LOG(LogTemp, Warning, TEXT("PRINT optional grade missing, using surfaces only"));
    }
    bReady = true;
    SpawnHandle = World.AddOnActorSpawnedHandler(FOnActorSpawned::FDelegate::CreateWeakLambda(
        this, [this](AActor* Actor) { ApplyActor(Actor); }));
    LevelHandle = FWorldDelegates::LevelAddedToWorld.AddUObject(this, &URiverStyleSubsystem::OnLevelAdded);
    bool bSaved = true;
    GConfig->GetBool(TEXT("Riverfall.Visuals"), TEXT("Print"), bSaved, GGameUserSettingsIni);
    if (FParse::Param(FCommandLine::Get(),TEXT("RiverOriginal"))) bSaved = false;
    if (FParse::Param(FCommandLine::Get(),TEXT("RiverInk"))) bSaved = true;
    SetPrint(bSaved,false);
}

UMaterialInterface* URiverStyleSubsystem::ResolveMaterial(const TCHAR* Path)
{
    if (const auto* Cached = Materials.Find(Path)) return Cached->Get();
    auto* Asset = LoadObject<UMaterialInterface>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
    Materials.Add(Path, Asset); // Cache failed lookups too, once per path per world.
    if (!Asset)
    {
        bMappingError = true;
        UE_LOG(LogTemp, Warning, TEXT("PRINT missing surface %s, retaining current slot"), Path);
    }
    return Asset;
}

void URiverStyleSubsystem::ApplyMesh(UMeshComponent* Mesh)
{
    if (!bReady || !IsValid(Mesh) || Mesh->GetWorld() != GetWorld()) return;
    // Static includes ISM/HISM. Procedural sections use component overrides for
    // the creek, building finishes and vegetation. Leave unrelated FX alone.
    if (!Mesh->IsA<USkeletalMeshComponent>() && !Mesh->IsA<UStaticMeshComponent>() &&
        !Mesh->IsA<UProceduralMeshComponent>()) return;

    const int32 Count = Mesh->GetNumMaterials();
    TArray<FSlot>* Known = Slots.Find(Mesh);
    if (Known) Known->SetNum(Count);
    for (int32 Index = 0; Index < Count; ++Index)
    {
        // Read the actual component override even when GetMaterial redirects to
        // an asset's Nanite variant. Never overwrite an unrelated runtime MID.
        UMaterialInterface* Override = Mesh->OverrideMaterials.IsValidIndex(Index)
            ? Mesh->OverrideMaterials[Index].Get() : nullptr;
        UMaterialInterface* Current = Override ? Override : Mesh->GetMaterial(Index);
        if (!Current) continue;
        const FString Path = Current->GetPathName();
        const FRiverSurfacePair* Pair = ByPath.FindRef(Path);
        if (!Pair) continue;

        if (!Known)
        {
            Known = &Slots.Add(Mesh);
            Known->SetNum(Count);
        }
        FSlot& Slot = (*Known)[Index];
        const bool bFromPrint = Path == Pair->Print;
        if (!bFromPrint)
            Slot.bOriginalOverride = Override != nullptr;
        else if (Slot.Pair != Pair)
        {
            const auto* Default = AssetDefault(Mesh, Index);
            Slot.bOriginalOverride = !Default || Default->GetPathName() != Pair->Original;
        }
        Slot.Pair = Pair;
        if (bFromPrint == bActive) continue;

        // Pin displaced overrides through GC. A null override restores inheritance,
        // including future asset changes, without clearing neighboring slots.
        Materials.FindOrAdd(Path) = Current;
        if (!bActive && !Slot.bOriginalOverride)
            Mesh->SetMaterial(Index, nullptr);
        else if (auto* Target = ResolveMaterial(bActive ? Pair->Print : Pair->Original))
            Mesh->SetMaterial(Index, Target);
    }
}

int32 URiverStyleSubsystem::ApplyActor(AActor* Actor)
{
    if (!bReady || !IsValid(Actor) || Actor->GetWorld() != GetWorld()) return 0;
    TInlineComponentArray<UMeshComponent*> Parts;
    Actor->GetComponents(Parts);
    int32 CharacterParts = 0;
    for (auto* Mesh : Parts)
    {
        ApplyMesh(Mesh);
        if (IsValid(Mesh) && Mesh->IsA<USkeletalMeshComponent>()) ++CharacterParts;
    }
    return Actor->IsA<ARiverFighter>() ? CharacterParts : 0;
}

void URiverStyleSubsystem::OnLevelAdded(ULevel* Level, UWorld* World)
{
    if (Level && World == GetWorld())
        for (AActor* Actor : Level->Actors) ApplyActor(Actor);
}

void URiverStyleSubsystem::SetPrint(bool bRequested, bool bSave)
{
    if (!bReady) return;
    bActive = bRequested;
    if (IsValid(Layer)) Layer->bEnabled = bActive;
    for (auto It = Slots.CreateIterator(); It; ++It)
        if (!It.Key().IsValid()) It.RemoveCurrent();
    // One traversal on startup or user input, never a world scan on tick.
    int32 Marked = 0;
    for (TActorIterator<AActor> It(GetWorld()); It; ++It) Marked += ApplyActor(*It);
    if (bSave && !FParse::Param(FCommandLine::Get(),TEXT("RiverCheck")))
    {
        GConfig->SetBool(TEXT("Riverfall.Visuals"),TEXT("Print"),bActive,GGameUserSettingsIni);
        GConfig->Flush(false,GGameUserSettingsIni);
    }
    UE_LOG(LogTemp,Display,TEXT("PRINT active=%d parts=%d localChange=%d grade=%d meshes=%d cached=%d mappingError=%d"),
        bActive, Marked, bSave, IsValid(Layer) && Layer->bEnabled, Slots.Num(), Materials.Num(), bMappingError);
}

void URiverStyleSubsystem::Deinitialize()
{
    bReady = bActive = false;
    if (SpawnHandle.IsValid() && GetWorld()) GetWorld()->RemoveOnActorSpawnedHandler(SpawnHandle);
    FWorldDelegates::LevelAddedToWorld.Remove(LevelHandle);
    if (IsValid(Layer)) Layer->DestroyComponent();
    Layer = nullptr;
    Slots.Reset();
    Materials.Reset();
    ByPath.Reset();
    Super::Deinitialize();
}
