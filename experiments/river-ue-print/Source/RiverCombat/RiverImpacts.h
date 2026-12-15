#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RiverSurface.h"
#include "RiverImpacts.generated.h"

class UProceduralMeshComponent;
struct FRiverImpactState;

/** Local presentation of confirmed contacts. No simulation or network state. */
UCLASS()
class RIVERCOMBAT_API URiverImpacts : public UActorComponent
{
    GENERATED_BODY()

public:
    URiverImpacts();
    void Burst(FVector Point, FVector Normal, ERiverSurface Surface);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    UPROPERTY(Transient) TObjectPtr<UProceduralMeshComponent> Batch;
    TSharedPtr<FRiverImpactState> State;
};
