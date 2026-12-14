#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RiverLook.generated.h"

class ARiverFighter;
class UAnimSequence;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USkeletalMesh;
class USkeletalMeshComponent;
class USoundAttenuation;
class UStaticMesh;
class UStaticMeshComponent;

/** Client-side presentation. Never changes gameplay state or the camera's aim. */
UCLASS()
class RIVERCOMBAT_API URiverLook : public UActorComponent
{
    GENERATED_BODY()

public:
    URiverLook();
    void OnShot(FVector End, bool bHitFighter);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

protected:
    virtual void BeginPlay() override;

private:
    void SetSeatAppearance();
    void CreateViewModel();
    void UpdatePose(float Speed);
    void UpdateView(float DeltaTime, float Speed);
    void CreateEffects();
    void UpdateEffects(float DeltaTime);
    void TintSuit(bool bDamaged);

    UPROPERTY() TObjectPtr<USkeletalMesh> Manny;
    UPROPERTY() TObjectPtr<USkeletalMesh> Quinn;
    UPROPERTY() TObjectPtr<USkeletalMesh> Prop;
    UPROPERTY() TObjectPtr<UAnimSequence> Idle;
    UPROPERTY() TObjectPtr<UAnimSequence> Reload;
    UPROPERTY() TObjectPtr<UAnimSequence> Fall;
    UPROPERTY() TObjectPtr<UAnimSequence> Death;
    UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Strides;
    UPROPERTY() TObjectPtr<UStaticMesh> Sphere;
    UPROPERTY() TObjectPtr<UMaterialInterface> Glow;

    UPROPERTY(Transient) TObjectPtr<ARiverFighter> Fighter;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Held;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> ViewProp;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> ViewHands;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> Current;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Flash;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Trace;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Impact;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ImpactColor;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Attenuation;

    int32 DisplaySeat = INDEX_NONE;
    int32 LastHealth = 0;
    int32 Direction = 0;
    bool bViewing = false;
    bool bMoving = false;
    bool bJog = false;
    bool bHitTint = false;
    float ReloadDuration = 0.f;
    float HitLeft = 0.f;
    float Kick = 0.f;
    float Stride = 0.f;
    float Bob = 0.f;
    float EffectAge = 1.f;
    FVector TraceOrigin = FVector::ZeroVector;
    FVector TraceEnd = FVector::ZeroVector;
};
