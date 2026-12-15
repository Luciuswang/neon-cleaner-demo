#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/EngineTypes.h"
#include "RiverLook.generated.h"

class ARiverFighter;
class UAnimSequence;
class UPhysicsAsset;
class UPointLightComponent;
class URiverMuzzle;
class USkeletalMesh;
class USkeletalMeshComponent;
class USoundAttenuation;
enum class EVisibilityBasedAnimTickOption : uint8;

/** Client-side presentation. Only the local waiting preview takes over the camera. */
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
    void UpdatePreview();
    void CheckAppearance() const;
    void CreateViewModel();
    void UpdatePose(float Speed);
    void UpdateView(float DeltaTime, float Speed);
    void UpdateDeath(float DeltaTime);
    void StopRagdoll();
    void RestoreBody();
    void GroundBody();
    void CheckBody(const TCHAR* Stage) const;
    void TintSuit(bool bDamaged);

    UPROPERTY() TObjectPtr<USkeletalMesh> Manny;
    UPROPERTY() TObjectPtr<USkeletalMesh> Quinn;
    UPROPERTY() TObjectPtr<USkeletalMesh> Prop;
    UPROPERTY() TObjectPtr<UPhysicsAsset> MannequinPhysics;
    UPROPERTY() TObjectPtr<UAnimSequence> LobbyIdle;
    UPROPERTY() TObjectPtr<UAnimSequence> Idle;
    UPROPERTY() TObjectPtr<UAnimSequence> Reload;
    UPROPERTY() TObjectPtr<UAnimSequence> Fall;
    UPROPERTY() TObjectPtr<UAnimSequence> Death;
    UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Strides;

    UPROPERTY(Transient) TObjectPtr<ARiverFighter> Fighter;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Held;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> ViewProp;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> ViewHands;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> LobbyBounce;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> Current;
    UPROPERTY(Transient) TObjectPtr<URiverMuzzle> MuzzleFX;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Attenuation;

    int32 DisplaySeat = INDEX_NONE;
    int32 DisplayAppearance = INDEX_NONE;
    bool bRosterMesh = false;
    bool bPreview = false;
    bool bSavedControlRotation = false;
    bool bSavedAxisOverride = false;
    EAspectRatioAxisConstraint SavedAxis = AspectRatio_MaintainXFOV;
    float SavedFOV = 90.f;
    FTransform SavedCamera = FTransform::Identity;
    FTransform GripOffset = FTransform::Identity;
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
    float DeathAge = -1.f;
    bool bRagdoll = false;
    bool bGroundedPose = false;
    bool bJoinedDead = false;
    bool bPhysicsFloor = true;
    EVisibilityBasedAnimTickOption LivingTickOption{};
    ECollisionChannel LivingChannel = ECC_Pawn;
    FCollisionResponseContainer LivingResponses;
    FVector FloorPoint = FVector::ZeroVector;
    FVector FloorNormal = FVector::UpVector;
    FQuat DeathFacing = FQuat::Identity;
    FTransform RestTransform = FTransform::Identity;
    FTransform FallStart = FTransform::Identity;
    FVector LocalHip = FVector::ZeroVector;
};
