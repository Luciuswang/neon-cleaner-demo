#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "RiverStyle.generated.h"

class AActor;
class ULevel;
class UMaterialInterface;
class UMeshComponent;
class UPostProcessComponent;

struct FRiverSurfacePair
{
    const TCHAR* Original;
    const TCHAR* Print;
};

UCLASS()
class URiverStyleSubsystem final : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual void OnWorldBeginPlay(UWorld& World) override;
    virtual void Deinitialize() override;
    void SetPrint(bool bRequested, bool bSave);
    bool IsPrint() const { return bActive; }
    void ApplyMesh(UMeshComponent* Mesh);
    int32 ApplyActor(AActor* Actor);
private:
    friend struct FRiverStyleProbe;
    struct FSlot
    {
        const FRiverSurfacePair* Pair = nullptr;
        bool bOriginalOverride = false;
    };

    void OnLevelAdded(ULevel* Level, UWorld* World);
    UMaterialInterface* ResolveMaterial(const TCHAR* Path);

    // Paths are immutable. Only this world's game objects and material cache change.
    TMap<FString, const FRiverSurfacePair*> ByPath;
    TMap<TWeakObjectPtr<UMeshComponent>, TArray<FSlot>> Slots;
    UPROPERTY(Transient) TMap<FString, TObjectPtr<UMaterialInterface>> Materials;
    UPROPERTY(Transient) TObjectPtr<UPostProcessComponent> Layer;
    FDelegateHandle SpawnHandle;
    FDelegateHandle LevelHandle;
    bool bReady = false;
    bool bMappingError = false;
    bool bActive = false;
};

struct FRiverStyle
{
    static bool IsPrint(UWorld* World);
    static void Toggle(UWorld* World);
};
