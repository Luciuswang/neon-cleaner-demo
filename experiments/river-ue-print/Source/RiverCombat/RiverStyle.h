#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "RiverStyle.generated.h"

class UPostProcessComponent;

UCLASS()
class URiverStyleSubsystem final : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual void OnWorldBeginPlay(UWorld& World) override;
    virtual void Deinitialize() override;
    void SetPrint(bool bRequested, bool bSave);
    bool IsPrint() const { return bActive; }
private:
    UPROPERTY(Transient) TObjectPtr<UPostProcessComponent> Layer;
    bool bActive = false;
};

struct FRiverStyle
{
    static bool IsPrint(UWorld* World);
    static void Toggle(UWorld* World);
};
