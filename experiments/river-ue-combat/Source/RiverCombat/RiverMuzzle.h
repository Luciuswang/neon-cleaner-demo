#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RiverMuzzle.generated.h"

class FRiverMuzzleExposure;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UProceduralMeshComponent;
class USkeletalMeshComponent;

/** Local presentation only. The socket follows the animated model, the trail stays in world space. */
UCLASS()
class RIVERCOMBAT_API URiverMuzzle : public UActorComponent
{
    GENERATED_BODY()

public:
    URiverMuzzle();
    void Pulse(USkeletalMeshComponent* Model, FVector End, bool bViewing);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

protected:
    virtual void BeginPlay() override;

private:
    void StopPulse();

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Glow;
    UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> Fire;
    UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> Trail;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> Bounce;
    TWeakObjectPtr<USkeletalMeshComponent> Source;
    TSharedPtr<FRiverMuzzleExposure, ESPMode::ThreadSafe> Exposure;
    FVector TrailStart = FVector::ZeroVector;
    FVector TrailEnd = FVector::ZeroVector;
    float Age = 0.f;
    int32 Pattern = 0;
    bool bFirstPerson = false;
    bool bFresh = false;
};
