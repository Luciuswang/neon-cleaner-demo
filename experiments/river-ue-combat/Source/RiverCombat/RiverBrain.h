#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Subsystems/WorldSubsystem.h"
#include "RiverBrain.generated.h"

class AAIController;
class ARiverFighter;

// One immutable walk graph per match world. No actors or hits survive a query.
UCLASS()
class RIVERCOMBAT_API URiverRouteGrid final : public UWorldSubsystem
{
    GENERATED_BODY()

public:
    bool Prepare();
    void FindRoute(FVector Start, FVector Goal, TArray<FVector>& Out);
    bool ClearStep(FVector A, FVector B) const;

private:
    int32 Nearest(FVector Position) const;
    TArray<FVector> Centers;
    TArray<uint8> Links;
    TArray<int32> Queue;
    TArray<int32> Parent;
    double LastBuildTime = -1.0;
    int32 Cursor = 0;
};

UCLASS()
class RIVERCOMBAT_API URiverBrain final : public UActorComponent
{
    GENERATED_BODY()

public:
    URiverBrain();
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

protected:
    virtual void BeginPlay() override;

private:
    void ResetRound(ARiverFighter& Bot, int32 Round);
    FVector Navigate(ARiverFighter& Bot, URiverRouteGrid& Grid, float DeltaTime);
    FVector PatrolPoint(int32 Seat) const;

    TWeakObjectPtr<AAIController> Driver;
    TWeakObjectPtr<ARiverFighter> Contact;
    TArray<FVector> Route;
    FVector LastSeen = FVector::ZeroVector;
    FVector ProgressPoint = FVector::ZeroVector;
    FVector Escape = FVector::ZeroVector;
    FRotator View = FRotator::ZeroRotator;
    int32 ActiveRound = INDEX_NONE;
    int32 Leg = 0;
    int32 Recoveries = 0;
    float Clock = 0;
    float SeenTime = 0;
    float Memory = 0;
    float LegTime = 0;
    float StallTime = 0;
    float EscapeTime = 0;
    float StrafeSign = 1;
    float ChangeSide = 0;
};
