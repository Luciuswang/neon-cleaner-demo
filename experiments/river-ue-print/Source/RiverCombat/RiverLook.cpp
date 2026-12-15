#include "RiverLook.h"
#include "RiverStyle.h"

#include "RiverGame.h"
#include "RiverMuzzle.h"
#include "RiverRoster.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ReferenceSkeleton.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWaveProcedural.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
const FName GripSocket(TEXT("HandGrip_R"));
const FName PalmSocket(TEXT("HandGrip_L"));
const FName SupportSocket(TEXT("GripPoint_002"));
const FName Pelvis(TEXT("pelvis"));
const FName Head(TEXT("head"));
const FVector BodyOffset(0., 0., -88.);
const FRotator BodyFacing(0., -90., 0.);
constexpr float DeathHandoff = .16f;
constexpr float HitDuration = .18f;
constexpr int32 SampleRate = 24000;

FLinearColor TeamColor(int32 Seat)
{
    return (Seat & 1) ? FLinearColor(1.f, .29f, .018f) : FLinearColor(.012f, .72f, 1.f);
}

void Cosmetic(UPrimitiveComponent* Mesh)
{
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetGenerateOverlapEvents(false);
    Mesh->SetCanEverAffectNavigation(false);
}

USkeletalMeshComponent* AddMesh(ARiverFighter* Owner, USkeletalMesh* Asset,
    USceneComponent* Parent, FName Socket, bool bFirstPerson)
{
    auto* Mesh = NewObject<USkeletalMeshComponent>(Owner);
    Cosmetic(Mesh);
    Mesh->SetupAttachment(Parent, Socket);
    Mesh->SetOnlyOwnerSee(bFirstPerson);
    Mesh->SetOwnerNoSee(!bFirstPerson);
    Mesh->SetCastShadow(!bFirstPerson);
    Mesh->SetCastHiddenShadow(!bFirstPerson);
    Mesh->SetFirstPersonPrimitiveType(bFirstPerson ? EFirstPersonPrimitiveType::FirstPerson
        : EFirstPersonPrimitiveType::WorldSpaceRepresentation);
    Mesh->SetDisablePostProcessBlueprint(true);
    Mesh->SetSkeletalMesh(Asset);
    if (auto* Style = Owner->GetWorld()->GetSubsystem<URiverStyleSubsystem>()) Style->ApplyMesh(Mesh);
    Mesh->RegisterComponent();
    return Mesh;
}

// Mesh-only sockets do not travel with the shared skeleton. Reuse the template's
// bone-local transform without changing any asset or duplicating a skeletal mesh.
struct FGripBinding
{
    FName Anchor;
    FTransform Offset = FTransform::Identity;

    FTransform InPose(const USkeletalMeshComponent& Mesh) const
    {
        return Offset * Mesh.GetSocketTransform(Anchor, RTS_Component);
    }
};

FGripBinding ResolveGrip(const USkeletalMeshComponent& Mesh, const USkeletalMesh* Template, FName Socket)
{
    if (Mesh.DoesSocketExist(Socket)) return { Socket };
    const auto* Source = Template ? Template->FindSocket(Socket) : nullptr;
    if (Source && Mesh.GetBoneIndex(Source->BoneName) != INDEX_NONE)
        return { Source->BoneName, Source->GetSocketLocalTransform() };
    return {};
}

// A socket inside a closed hand is a poor center for this clip's cupped palm.
FVector PalmCenter(const USkeletalMeshComponent& Mesh, const FGripBinding& Left)
{
    const FVector Grip = Left.InPose(Mesh).GetLocation();
    const FVector Wrist = Mesh.GetSocketTransform(TEXT("hand_l"), RTS_Component).GetLocation();
    const FVector Across = Mesh.GetSocketTransform(TEXT("middle_01_l"), RTS_Component).GetLocation() - Wrist;
    return Across.SizeSquared() > 16. && Across.SizeSquared() < 225.
        ? FMath::Lerp(Grip, Wrist + Across * .67, .8) : Grip;
}

// Only the frozen first-person pose is adjusted. Never modify the world animation buffers.
void FitViewArm(USkeletalMeshComponent& Mesh, const USkeletalMeshComponent& Model,
    const FGripBinding& Right, const FGripBinding& Left, bool bLocalSleeves)
{
    // Finish evaluation with standard buffering. Once ticking has stopped, seed
    // both slots from the final pose before selecting slot zero for the static edit.
    if (Mesh.IsRunningParallelEvaluation() || Mesh.GetNumComponentSpaceTransforms() == 0 ||
        Mesh.GetNumComponentSpaceTransforms() != Mesh.GetBoneVisibilityStates().Num()) return;
    Mesh.GetEditableComponentSpaceTransforms() = Mesh.GetComponentSpaceTransforms();
    Mesh.GetEditableBoneVisibilityStates() = Mesh.GetBoneVisibilityStates();
    Mesh.SetComponentSpaceTransformsDoubleBuffering(false);
    TArray<FTransform>& Pose = Mesh.GetEditableComponentSpaceTransforms();
    const int32 Upper = Mesh.GetBoneIndex(TEXT("upperarm_l"));
    const FReferenceSkeleton& Skeleton = Mesh.GetSkeletalMeshAsset()->GetRefSkeleton();
    const int32 Count = FMath::Min(Pose.Num(), Skeleton.GetNum());
    const int32 Lower = Mesh.GetBoneIndex(TEXT("lowerarm_l"));
    const int32 Hand = Mesh.GetBoneIndex(TEXT("hand_l"));
    if (!Pose.IsValidIndex(Upper) || !Pose.IsValidIndex(Lower) || !Pose.IsValidIndex(Hand)
        || Pose.GetData() != Mesh.GetComponentSpaceTransforms().GetData()
        || Left.Anchor.IsNone() || !Model.DoesSocketExist(SupportSocket)) return;

    const FTransform PropToBody = Right.InPose(Mesh);
    const FVector Support = Model.GetSocketTransform(SupportSocket, RTS_Component).GetLocation();
    const FVector Shoulder = Pose[Upper].GetLocation();
    const FVector Elbow = Pose[Lower].GetLocation();
    const FVector Wrist = Pose[Hand].GetLocation();
    const FVector Palm = PalmCenter(Mesh, Left);
    const FVector Pad = bLocalSleeves ? FVector(2., 1., -3.5) : FVector(0., 0., -1.1);
    const FVector Goal = Wrist + PropToBody.TransformPosition(Support + Pad) - Palm;
    const double A = FVector::Distance(Shoulder, Elbow);
    const double B = FVector::Distance(Elbow, Wrist);
    const double Reach = FVector::Distance(Goal, Shoulder);
    if (A < 1. || B < 1. || Reach < 1.) return;
    const FVector Axis = (Goal - Shoulder) / Reach;
    const double D = FMath::Clamp(Reach, FMath::Abs(A - B) + .01, A + B - .01);
    const double Along = (D * D + A * A - B * B) / (2. * D);
    // Keep the sleeve opening below the view while retaining both segment lengths.
    const FVector Bend = Elbow - Shoulder + FVector::DownVector * (bLocalSleeves ? 14. : 0.);
    FVector Pole = FVector::VectorPlaneProject(Bend, Axis);
    if (!Pole.Normalize())
    {
        Pole = FVector::VectorPlaneProject(FVector::DownVector, Axis);
        if (!Pole.Normalize()) return;
    }
    const FVector NewElbow = Shoulder + Axis * Along + Pole * FMath::Sqrt(FMath::Max(0., A * A - Along * Along));
    const FVector NewWrist = Shoulder + Axis * D;
    const FQuat ArmTurn = FQuat::FindBetweenNormals((Elbow - Shoulder) / A, (NewElbow - Shoulder) / A);
    const FQuat ForeTurn = FQuat::FindBetweenNormals((Wrist - Elbow) / B, (NewWrist - NewElbow) / B);

    // Move twist bones with their segment. Translating the entire hand subtree
    // preserves the animated wrist orientation and finger curl.
    TArray<uint8, TInlineAllocator<256>> Segment;
    Segment.SetNumZeroed(Count);
    for (int32 I = Upper; I < Count; ++I)
    {
        const int32 Parent = Skeleton.GetParentIndex(I);
        Segment[I] = I == Upper ? 1 : I == Lower ? 2 : I == Hand ? 3 :
            (Parent >= Upper ? Segment[Parent] : 0);
        if (Segment[I] == 0) continue;
        FTransform& Bone = Pose[I];
        if (Segment[I] == 3)
        {
            Bone.AddToTranslation(NewWrist - Wrist);
            continue;
        }
        const bool bUpper = Segment[I] == 1;
        const FQuat& Turn = bUpper ? ArmTurn : ForeTurn;
        Bone.SetLocation((bUpper ? Shoulder : NewElbow) +
            Turn.RotateVector(Bone.GetLocation() - (bUpper ? Shoulder : Elbow)));
        Bone.SetRotation((Turn * Bone.GetRotation()).GetNormalized());
    }
}

enum class ECue : uint8 { Pulse, Confirm, Load, Hurt };

// Short, deterministic electronic cues. Cache the samples, never a shared audio read cursor.
TArray<int16> BuildCue(ECue Cue)
{
    TArray<int16> Data;
    Data.SetNumUninitialized(SampleRate / 5);
    FRandomStream Noise(371);
    float Low = 0.f;
    for (int32 I = 0; I < Data.Num(); ++I)
    {
        const float T = float(I) / SampleRate;
        const float Phase = 2.f * PI * T;
        const float White = Noise.FRandRange(-1.f, 1.f);
        Low += .27f * (White - Low);
        float Signal;
        switch (Cue)
        {
        case ECue::Confirm:
            Signal = (.42f * FMath::Sin(Phase * 1175.f) + .32f * FMath::Sin(Phase * 1760.f))
                * FMath::Exp(-29.f * T);
            break;
        case ECue::Load:
            Signal = (.5f * White + .4f * FMath::Sin(Phase * 630.f))
                * FMath::Exp(-110.f * FMath::Abs(T - (T < .06f ? .012f : .114f)));
            break;
        case ECue::Hurt:
            Signal = (Low + .5f * FMath::Sin(Phase * (121.f - T * 251.f))) * FMath::Exp(-18.f * T);
            break;
        default:
            Signal = White * .65f * FMath::Exp(-180.f * T) + Low * 1.4f * FMath::Exp(-28.f * T)
                + .52f * FMath::Sin(Phase * 78.f + 15.f * (1.f - FMath::Exp(-85.f * T))) * FMath::Exp(-21.f * T);
            break;
        }
        const float Envelope = FMath::Min(1.f, FMath::Min(T * 1600.f, (.2f - T) * 100.f));
        Data[I] = int16(30000.f * Envelope * FMath::Clamp(Signal, -1.f, 1.f));
    }
    return Data;
}

void PlayCue(ARiverFighter* Source, ECue Cue, float Volume, USoundAttenuation* Spatial = nullptr)
{
    if (!FApp::CanEverRenderAudio() || !Source->GetWorld()->AllowAudioPlayback()) return;
    static const TArray<int16> Sounds[] = { BuildCue(ECue::Pulse), BuildCue(ECue::Confirm),
        BuildCue(ECue::Load), BuildCue(ECue::Hurt) };
    const TArray<int16>& Samples = Sounds[static_cast<uint8>(Cue)];
    auto* Wave = NewObject<USoundWaveProcedural>();
    Wave->SetSampleRate(SampleRate);
    Wave->NumChannels = 1;
    Wave->Duration = float(Samples.Num()) / SampleRate;
    Wave->QueueAudio(reinterpret_cast<const uint8*>(Samples.GetData()), Samples.Num() * sizeof(int16));
    UAudioComponent* Audio = Spatial
        ? UGameplayStatics::SpawnSoundAtLocation(Source, Wave, Source->GetActorLocation(),
            FRotator::ZeroRotator, Volume, 1.f, 0.f, Spatial)
        : UGameplayStatics::SpawnSound2D(Source, Wave, Volume);
    // Procedural sources otherwise continue supplying silence after their FIFO drains.
    if (Audio) Audio->StopDelayed(Wave->Duration + .025f);
}
}

URiverLook::URiverLook()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
    if (IsRunningDedicatedServer()) return;

    // Hard references keep the template assets in cooked builds without loading template BPs.
    Manny = ConstructorHelpers::FObjectFinder<USkeletalMesh>(
        TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")).Object;
    Quinn = ConstructorHelpers::FObjectFinder<USkeletalMesh>(
        TEXT("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple")).Object;
    Prop = ConstructorHelpers::FObjectFinder<USkeletalMesh>(TEXT("/Game/Weapons/Rifle/Meshes/SKM_Rifle")).Object;
    MannequinPhysics = ConstructorHelpers::FObjectFinder<UPhysicsAsset>(
        TEXT("/Game/Characters/Mannequins/Rigs/PA_Mannequin")).Object;

    auto Clip = [](const FString& Name) -> UAnimSequence*
    {
        const FString Path = TEXT("/Game/Characters/Mannequins/Anims/") + Name;
        return ConstructorHelpers::FObjectFinder<UAnimSequence>(*Path).Object.Get();
    };
    LobbyIdle = Clip(TEXT("Unarmed/MM_Idle"));
    Idle = Clip(TEXT("Rifle/MF_Rifle_Idle_ADS"));
    Reload = Clip(TEXT("Rifle/MM_Rifle_Reload"));
    Death = Clip(TEXT("Death/MM_Death_Back_01"));
    Fall = Clip(TEXT("Rifle/Jump/MM_Rifle_Jump_Fall_Loop"));
    for (const TCHAR* Gait : { TEXT("Walk"), TEXT("Jog") })
    {
        for (const TCHAR* Dir : { TEXT("Fwd"), TEXT("Fwd_Right"), TEXT("Right"), TEXT("Bwd_Right"),
            TEXT("Bwd"), TEXT("Bwd_Left"), TEXT("Left"), TEXT("Fwd_Left") })
        {
            Strides.Add(Clip(FString::Printf(TEXT("Rifle/%s/MF_Rifle_%s_%s"), Gait, Gait, Dir)));
        }
    }
}

void URiverLook::BeginPlay()
{
    Super::BeginPlay();
    ARiverFighter* OwnerPawn = Cast<ARiverFighter>(GetOwner());
    if (!OwnerPawn || GetNetMode() == NM_DedicatedServer)
    {
        SetComponentTickEnabled(false);
        return;
    }

    Fighter = OwnerPawn;
    USkeletalMeshComponent* Body = Fighter->GetMesh();
    Cosmetic(Body);
    Body->bCastDynamicShadow = true;
    Body->SetCastShadow(true);
    Body->SetOwnerNoSee(true);
    Body->SetCastHiddenShadow(true);
    Body->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::WorldSpaceRepresentation);
    Body->SetDisablePostProcessBlueprint(true);
    Body->SetRelativeLocationAndRotation(BodyOffset, BodyFacing);
    Fighter->CacheInitialMeshOffset(BodyOffset, BodyFacing);
    bJoinedDead = !Fighter->IsAlive();
    LastHealth = Fighter->HP + Fighter->Shield;
    SetSeatAppearance();
    UpdatePreview();
    // Keep the same character assets and single-node state for headless game checks.
    if (!FApp::CanEverRender()) return;
    MuzzleFX = NewObject<URiverMuzzle>(Fighter);
    MuzzleFX->RegisterComponent();
    Attenuation = NewObject<USoundAttenuation>(this);
    Attenuation->Attenuation.AttenuationShapeExtents = FVector(250.f, 0.f, 0.f);
    Attenuation->Attenuation.FalloffDistance = 4200.f;
    UpdateView(0.f, 0.f);
}

void URiverLook::SetSeatAppearance()
{
    if (DeathAge >= 0.f) RestoreBody();
    DisplaySeat = Fighter->Seat;
    DisplayAppearance = Fighter->Appearance;
    auto* Body = Fighter->GetMesh();
    USkeletalMesh* Model = RiverRoster::Mesh(DisplayAppearance);
    bRosterMesh = Model != nullptr;
    if (!Model) Model = (DisplaySeat & 2) ? Quinn.Get() : Manny.Get();
    if (Held)
    {
        Held->DestroyComponent();
        Held = nullptr;
    }
    // Retire the previous costume's overrides only when the underlying mesh
    // actually changes. Seat changes can reuse the same body.
    if (Body->GetSkeletalMeshAsset() != Model) Body->EmptyOverrideMaterials();
    Body->SetSkeletalMesh(Model);
    if (auto* Style = GetWorld()->GetSubsystem<URiverStyleSubsystem>()) Style->ApplyMesh(Body);
    Body->SetPhysicsAsset(bRosterMesh ? MannequinPhysics.Get() : nullptr);
    const FGripBinding Right = ResolveGrip(*Body, Manny.Get(), GripSocket);
    GripOffset = Right.Offset;
    if (Prop && !Right.Anchor.IsNone())
    {
        Held = AddMesh(Fighter, Prop, Body, Right.Anchor, false);
        Held->SetVisibility(!bPreview);
        Held->SetCastHiddenShadow(!bPreview);
    }
    Current = nullptr;
    UpdatePose(0.f);
    if (ViewHands)
    {
        ViewHands->DestroyComponent();
        ViewHands = nullptr;
    }
    if (ViewProp) CreateViewModel();
    TintSuit(false);
    CheckAppearance();
}

void URiverLook::TintSuit(bool bDamaged)
{
    bHitTint = bDamaged;
    if (bRosterMesh) return;
    const FVector Paint = bDamaged ? FVector(4., .065, .035) : FVector(TeamColor(DisplaySeat)) * 1.3;
    for (USkeletalMeshComponent* Mesh : { Fighter->GetMesh(), ViewHands.Get() })
    {
        if (!Mesh) continue;
        Mesh->SetVectorParameterValueOnMaterials(TEXT("Paint Tint"), Paint);
        Mesh->SetVectorParameterValueOnMaterials(TEXT("LogoTint"), Paint);
        Mesh->SetScalarParameterValueOnMaterials(TEXT("EmissivePower"), bDamaged ? 7.f : 1.6f);
    }
}

void URiverLook::CreateViewModel()
{
    UCameraComponent* Camera = Fighter->Camera.Get();
    Camera->SetEnableFirstPersonFieldOfView(true);
    // tan(84 / 2) / tan(90 / 2) = 0.9004 projected scale, independent of world FOV.
    Camera->SetFirstPersonFieldOfView(90.f);
    Camera->SetEnableFirstPersonScale(true);
    Camera->SetFirstPersonScale(.46f);
    if (!ViewProp)
    {
        ViewProp = AddMesh(Fighter, Prop, Camera, NAME_None, true);
    }

    // Lock an evaluated grip to the camera prop, independent of network smoothing,
    // lower-body motion and the world animation's playback phase.
    const FGripBinding Right = ResolveGrip(*Fighter->GetMesh(), Manny.Get(), GripSocket);
    if (!Idle || Right.Anchor.IsNone()) return;
    auto* Arms = RiverRoster::ViewArms(DisplayAppearance);
    const bool bLocalSleeves = Arms != nullptr;
    if (!Arms) Arms = bRosterMesh ? Manny.Get() : Fighter->GetMesh()->GetSkeletalMeshAsset();
    ViewHands = AddMesh(Fighter, Arms, ViewProp, NAME_None, true);
    if (FParse::Param(FCommandLine::Get(), TEXT("RiverCheck")))
        UE_LOG(LogTemp,Display,TEXT("RiverLook firstPerson=%s seat=%d"),*GetNameSafe(Arms),DisplaySeat);
    ViewHands->SetForcedLOD(1);
    ViewHands->HideBoneByName(TEXT("neck_01"), PBO_None);
    ViewHands->HideBoneByName(TEXT("thigh_l"), PBO_None);
    ViewHands->HideBoneByName(TEXT("thigh_r"), PBO_None);
    ViewHands->PlayAnimation(Idle, true);
    ViewHands->SetPlayRate(0.f);
    ViewHands->TickAnimation(0.f, false);
    ViewHands->RefreshBoneTransforms();
    ViewHands->SetComponentTickEnabled(false);
    FitViewArm(*ViewHands, *ViewProp, Right, ResolveGrip(*ViewHands, Manny.Get(), PalmSocket), bLocalSleeves);
    ViewHands->SetComponentSpaceTransformsDoubleBuffering(true);
    ViewHands->MarkRenderDynamicDataDirty();
    ViewHands->SetRelativeTransform(Right.InPose(*ViewHands).Inverse());
    ViewHands->SetVisibility(bViewing);
    TintSuit(bHitTint);
}

void URiverLook::UpdatePose(float Speed)
{
    auto* Body = Fighter->GetMesh();
    const bool bAlive = Fighter->IsAlive();
    const float Remaining = bAlive ? Fighter->ReloadLeft : 0.f;
    if (Remaining > 0.f && ReloadDuration <= 0.f && bViewing)
    {
        PlayCue(Fighter, ECue::Load, .47f);
    }
    ReloadDuration = Remaining > 0.f ? FMath::Max(Remaining, ReloadDuration) : 0.f;

    UAnimSequence* Next = Idle;
    float Rate = 1.f;
    bool bLoop = true;
    bMoving = bAlive && Speed > (bMoving ? 12.f : 25.f);
    bJog = Speed > (bJog ? 202.f : 245.f);
    if (!bAlive)
    {
        Next = Death;
        bLoop = false;
    }
    else if (bPreview)
    {
        Next = LobbyIdle;
    }
    else if (ReloadDuration > 0.f && Reload)
    {
        Next = Reload;
        bLoop = false;
        Rate = FMath::Clamp(Reload->GetPlayLength() / ReloadDuration, .5f, 3.f);
    }
    else if (Fighter->GetCharacterMovement()->IsFalling())
    {
        Next = Fall;
    }
    else if (bMoving)
    {
        const FVector Local = Fighter->GetActorQuat().UnrotateVector(Fighter->GetVelocity());
        const float Angle = FMath::RadiansToDegrees(float(FMath::Atan2(Local.Y, Local.X)));
        // A small dead band keeps AI steering near a sector boundary from restarting a loop.
        if (FMath::Abs(FMath::FindDeltaAngleDegrees(Direction * 45.f, Angle)) > 27.f)
        {
            Direction = (FMath::RoundToInt(Angle / 45.f) + 8) % 8;
        }
        Next = Strides[(bJog ? 8 : 0) + Direction];
        Rate = FMath::Clamp(Speed / (bJog ? 400.f : 160.f), .65f, 1.6f);
    }
    if (!Next) Next = Idle;
    if (Next && Current != Next)
    {
        const bool bCarryStride = Current && Strides.Contains(Current) && Strides.Contains(Next);
        const float Cycle = bCarryStride ? Body->GetPosition() / FMath::Max(.01f, Current->GetPlayLength()) : 0.f;
        Body->PlayAnimation(Next, bLoop);
        if (bCarryStride) Body->SetPosition(Cycle * Next->GetPlayLength(), false);
        Current = Next;
    }
    if (Current && Body->GetPlayRate() != Rate) Body->SetPlayRate(Rate);

    // Fire and hit clips in this set are additive. Preserve the full-body single-node
    // pose, and layer the impulse on the attached prop and suit instead.
    if (Held)
    {
        const float Pitch = bAlive && ReloadDuration <= 0.f ? FMath::Clamp(Fighter->AimPitch, -32.f, 32.f) : 0.f;
        const float Tilt = Pitch * .32f + Kick * 3.5f - HitLeft * 44.f;
        FQuat Rotation(FVector::ForwardVector, FMath::DegreesToRadians(Tilt));
        if (bRosterMesh && bAlive && !bPreview && ReloadDuration <= 0.f && Held->DoesSocketExist(SupportSocket))
        {
            // Keep the authored hand animation. Orient the visual prop between the animated
            // hands, limiting the correction on transitions to unrelated poses.
            const auto Left = ResolveGrip(*Body, Manny.Get(), PalmSocket);
            const auto Right = ResolveGrip(*Body, Manny.Get(), GripSocket);
            if (!Left.Anchor.IsNone() && !Right.Anchor.IsNone())
            {
                const FVector Relative = Right.InPose(*Body).InverseTransformPosition(PalmCenter(*Body, Left));
                const FVector Pivot = Held->GetSocketTransform(SupportSocket, RTS_Component).GetLocation()
                    + FVector(.5, 0., -2.25);
                const FQuat Fit = FQuat::FindBetweenVectors(Pivot, Relative);
                const double Angle = Fit.GetAngle();
                if (Angle < .85)
                    Rotation = Rotation * FQuat::Slerp(FQuat::Identity, Fit, FMath::Min(1., .24 / FMath::Max(.001,Angle)));
            }
        }
        const FTransform Motion(Rotation,
            FVector(0., -Kick * 1.6f, 0.));
        Held->SetRelativeTransform(Motion * GripOffset);
    }
}

void URiverLook::UpdatePreview()
{
    auto* Camera = Fighter->Camera.Get();
    if (!Camera) return;
    const auto* Player = GetWorld()->GetFirstPlayerController();
    const auto* State = GetWorld()->GetGameState<ARiverState>();
    const bool bWanted = State && State->Phase == ERiverPhase::Waiting && Player
        && Player->IsLocalController() && Player->GetPawn() == Fighter && Player->GetViewTarget() == Fighter
        && Fighter->IsAlive() && State->AvailableAppearances() > 0;
    auto* Body = Fighter->GetMesh();
    const bool bChanged = bPreview != bWanted;
    if (bChanged)
    {
        bPreview = bWanted;
        Body->SetFirstPersonPrimitiveType(bPreview ? EFirstPersonPrimitiveType::None
            : EFirstPersonPrimitiveType::WorldSpaceRepresentation);
        Body->SetOwnerNoSee(!bPreview);
        if (Held)
        {
            Held->SetVisibility(!bPreview);
            Held->SetCastHiddenShadow(!bPreview);
        }
        if (bPreview)
        {
            SavedCamera = Camera->GetRelativeTransform();
            SavedFOV = Camera->FieldOfView;
            bSavedControlRotation = Camera->bUsePawnControlRotation;
            bSavedAxisOverride = Camera->bOverrideAspectRatioAxisConstraint;
            SavedAxis = Camera->AspectRatioAxisConstraint.GetValue();
            Camera->bUsePawnControlRotation = false;
            Camera->bOverrideAspectRatioAxisConstraint = true;
            Camera->SetAspectRatioAxisConstraint(AspectRatio_MaintainXFOV);
            // Local soft bounce for the shaded spawn. Remove it before the countdown.
            if (FApp::CanEverRender())
            {
                LobbyBounce = NewObject<UPointLightComponent>(Fighter);
                LobbyBounce->SetupAttachment(Fighter->GetRootComponent());
                LobbyBounce->SetRelativeLocation(FVector(128., -84., 137.));
                LobbyBounce->SetIntensityUnits(ELightUnits::Candelas);
                LobbyBounce->SetIntensity(32000.f);
                LobbyBounce->SetAttenuationRadius(355.f);
                LobbyBounce->SetSourceRadius(42.f);
                LobbyBounce->SetLightColor(FLinearColor(1.f,.937f,.856f));
                LobbyBounce->SetCastShadows(false);
                LobbyBounce->RegisterComponent();
            }
        }
        else
        {
            if (LobbyBounce) { LobbyBounce->DestroyComponent(); LobbyBounce = nullptr; }
            Camera->SetRelativeTransform(SavedCamera);
            Camera->SetFieldOfView(SavedFOV);
            Camera->bUsePawnControlRotation = bSavedControlRotation;
            Camera->bOverrideAspectRatioAxisConstraint = bSavedAxisOverride;
            Camera->SetAspectRatioAxisConstraint(SavedAxis);
        }
        if (Fighter->IsAlive()) UpdatePose(0.f);
    }
    if (bPreview)
    {
        // Frame the imported silhouette, independent of ragdoll bounds or idle sway.
        // Leave breathing room at both ends, including the leading foot on the idle pose.
        int32 Width = 0, Height = 0;
        Player->GetViewportSize(Width, Height);
        const double Aspect = Width > 0 && Height > 0 ? double(Width) / Height : 16. / 9.;
        const auto Bounds = Body->GetSkeletalMeshAsset()->GetImportedBounds();
        const double Stature = FMath::Clamp(Bounds.Origin.Z + Bounds.BoxExtent.Z, 150., 225.);
        constexpr double HalfTan = .443;
        constexpr double Pitch = -6.;
        const double Top = FMath::Tan(FMath::DegreesToRadians(Pitch) + FMath::Atan(.87 * HalfTan));
        const double Bottom = FMath::Tan(FMath::DegreesToRadians(Pitch) - FMath::Atan(.42 * HalfTan));
        const double Distance = Stature / (Top - Bottom);
        const FRotator View(Pitch, 204., 0.);
        const FVector Eye = BodyOffset - FRotator(0., View.Yaw, 0.).Vector() * Distance
            - FVector::UpVector * (Bottom * Distance);
        Camera->SetRelativeLocationAndRotation(Eye, View);
        Camera->SetFieldOfView(float(2. * FMath::RadiansToDegrees(FMath::Atan(Aspect * HalfTan))));
    }
    if (bChanged) CheckAppearance();
}

void URiverLook::CheckAppearance() const
{
    static const bool bCheck = FParse::Param(FCommandLine::Get(), TEXT("RiverCheck"));
    if (!bCheck) return;
    const auto* Body = Fighter->GetMesh();
    const auto* Material = Body->GetMaterial(0);
    const auto Right = ResolveGrip(*Body, Manny.Get(), GripSocket);
    const auto Left = ResolveGrip(*Body, Manny.Get(), PalmSocket);
    UE_LOG(LogTemp, Display, TEXT("RiverLook seat=%d appearance=%d mesh=%s bones=%d materials=%d defaultLit=%d physics=%s socketR=%s socketL=%s preview=%d idle=%d held=%d"),
        DisplaySeat, DisplayAppearance, *GetNameSafe(Body->GetSkeletalMeshAsset()), Body->GetNumBones(),
        Body->GetNumMaterials(), Material && Material->GetShadingModels().HasShadingModel(MSM_DefaultLit),
        *GetNameSafe(Body->GetPhysicsAsset()), *Right.Anchor.ToString(), *Left.Anchor.ToString(),
        bPreview, Current == LobbyIdle, Held && Held->IsVisible());
}

void URiverLook::UpdateView(float DeltaTime, float Speed)
{
    if (!FApp::CanEverRender()) return;
    const auto* Player = GetWorld()->GetFirstPlayerController();
    const bool bShow = !bPreview && Fighter->IsAlive() && Fighter->Camera && Prop && Player
        && Player->IsLocalController() && Player->GetViewTarget() == Fighter;
    if (bViewing != bShow)
    {
        bViewing = bShow;
        if (bViewing && !ViewProp) CreateViewModel();
        if (ViewProp) ViewProp->SetVisibility(bViewing, true);
    }
    if (!bViewing || !ViewProp) return;

    const float Zoom = FMath::Clamp((90.f - Fighter->Camera->FieldOfView) / 32.f, 0.f, 1.f);
    const float Motion = Fighter->GetCharacterMovement()->IsFalling() ? 0.f :
        FMath::Min(1.f, Speed / 450.f) * (1.f - .72f * Zoom);
    Bob = FMath::FInterpTo(Bob, Motion, DeltaTime, 9.f);
    Stride = FMath::Fmod(Stride + DeltaTime * (6.f + 5.f * Bob), 2.f * PI);
    const float Sway = FMath::Sin(Stride) * Bob;
    const float Lift = FMath::Sin(2.f * Stride) * Bob;
    const float Breath = FMath::Sin(float(GetWorld()->GetTimeSeconds()) * 1.9f);
    const float Progress = ReloadDuration > 0.f ? 1.f - Fighter->ReloadLeft / ReloadDuration : 0.f;
    const float Dip = FMath::Sin(PI * FMath::Clamp(Progress, 0.f, 1.f));
    const float Hit = HitLeft / HitDuration;
    // The template mesh points along local +Y. Rotate into camera +X before canting.
    const FQuat Aim = FRotator(3.f + 3.6f * Kick - 13.f * Dip - 3.f * Hit,
        -6.f + Sway - 9.f * Dip + 3.f * Zoom, -2.f + 34.f * Dip + 5.f * Hit).Quaternion();
    const FVector Grip(28.f - 3.8f * Kick - 3.f * Dip, 19.f + .65f * Sway - 3.f * Dip - 12.2f * Zoom,
        -23.8f + .16f * Breath + .48f * Lift + .65f * Kick - 2.2f * Dip + 3.3f * Zoom);
    ViewProp->SetRelativeLocationAndRotation(Grip, Aim * FRotator(0., -90., 0.).Quaternion());
}

void URiverLook::OnShot(FVector End, bool bHitFighter)
{
    if (!Fighter || !FApp::CanEverRender()) return;
    Kick = 1.f;
    PlayCue(Fighter, ECue::Pulse, bViewing ? .72f : .36f, bViewing ? nullptr : Attenuation.Get());
    if (bViewing && bHitFighter) PlayCue(Fighter, ECue::Confirm, .44f);
    if (MuzzleFX) MuzzleFX->Pulse(bViewing ? ViewProp.Get() : Held.Get(), End, bViewing);
}

void URiverLook::CheckBody(const TCHAR* Stage) const
{
    static const bool bCheck = FParse::Param(FCommandLine::Get(), TEXT("RiverCheck"));
    if (!bCheck) return;
    const auto* Body = Fighter->GetMesh();
    const FVector Hip = Body->GetSocketLocation(Pelvis);
    const FVector Skull = Body->GetSocketLocation(Head);
    UE_LOG(LogTemp, Display, TEXT("RiverDeath seat=%d stage=%s age=%.2f pelvisZ=%.1f headZ=%.1f floorZ=%.1f pelvisHeight=%.1f headHeight=%.1f sim=%d fallback=%d attached=%d"),
        Fighter->Seat, Stage, DeathAge, Hip.Z, Skull.Z, FloorPoint.Z,
        FVector::DotProduct(Hip - FloorPoint, FloorNormal), FVector::DotProduct(Skull - FloorPoint, FloorNormal),
        Body->IsSimulatingPhysics(Pelvis), bGroundedPose, Body->GetAttachParent() == Fighter->GetCapsuleComponent());
}

void URiverLook::StopRagdoll()
{
    if (!bRagdoll) return;
    auto* Body = Fighter->GetMesh();
    Body->SetSimulatePhysics(false);
    Body->SetAllBodiesSimulatePhysics(false);
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetCollisionObjectType(LivingChannel);
    Body->SetCollisionResponseToChannels(LivingResponses);
    bRagdoll = false;
}

void URiverLook::RestoreBody()
{
    auto* Body = Fighter->GetMesh();
    StopRagdoll();
    if (Body->GetAttachParent() != Fighter->GetCapsuleComponent())
    {
        Body->AttachToComponent(Fighter->GetCapsuleComponent(), FAttachmentTransformRules::SnapToTargetNotIncludingScale);
    }
    Body->SetRelativeLocationAndRotation(BodyOffset, BodyFacing, false, nullptr, ETeleportType::TeleportPhysics);
    Body->SetOwnerNoSee(true);
    Body->VisibilityBasedAnimTickOption = LivingTickOption;
    if (Held)
    {
        Held->SetVisibility(true);
        Held->SetCastHiddenShadow(true);
        Held->SetRelativeTransform(GripOffset);
    }
    DeathAge = -1.f;
    FloorPoint = Fighter->GetActorLocation() + BodyOffset;
    FloorNormal = FVector::UpVector;
    bGroundedPose = bJoinedDead = false;
    bMoving = bJog = false;
    HitLeft = Kick = ReloadDuration = Bob = Stride = 0.f;
    Current = nullptr;
    if (auto* Style = GetWorld()->GetSubsystem<URiverStyleSubsystem>()) Style->ApplyActor(Fighter);
}

void URiverLook::GroundBody()
{
    // Query-only surfaces and a wedged ragdoll still need a stable end pose.
    // Align the actual animated spine to the floor, independent of the clip's root.
    StopRagdoll();
    auto* Body = Fighter->GetMesh();
    if (Current)
    {
        Body->SetPosition(DeathHandoff, false);
        Body->SetPlayRate(0.f);
        Body->TickAnimation(0.f, false);
        Body->RefreshBoneTransforms();
    }
    const FVector Hip = Body->GetSocketTransform(Pelvis, RTS_Component).GetLocation();
    const FVector Skull = Body->GetSocketTransform(Head, RTS_Component).GetLocation();
    const FVector Back = FVector::VectorPlaneProject(-DeathFacing.GetForwardVector(), FloorNormal).GetSafeNormal();
    const FQuat Facing = DeathFacing * BodyFacing.Quaternion();
    const FVector Axis = Facing.RotateVector(Skull - Hip).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
    const FQuat Flat = FQuat::FindBetweenNormals(Axis, Back) * Facing;
    const FVector Center = FloorPoint + FloorNormal * 12. + Back * 24.;
    LocalHip = Hip;
    FallStart = Body->GetComponentTransform();
    RestTransform = FTransform(Flat, Center - Flat.RotateVector(Hip));
    bGroundedPose = true;
}

void URiverLook::UpdateDeath(float DeltaTime)
{
    constexpr float CheckTime = 1.6f;
    auto* Body = Fighter->GetMesh();
    if (DeathAge < 0.f)
    {
        DeathAge = 0.f;
        LivingTickOption = Body->VisibilityBasedAnimTickOption;
        Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        Body->SetOwnerNoSee(false);
        if (Held)
        {
            Held->SetCastHiddenShadow(false);
            Held->SetVisibility(false);
        }

        const FVector Origin = Fighter->GetActorLocation();
        DeathFacing = Fighter->GetActorQuat();
        FloorPoint = Origin + BodyOffset;
        FloorNormal = FVector::UpVector;
        bPhysicsFloor = true;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(RiverDeathFloor), false, Fighter);
        FCollisionResponseParams Responses;
        Responses.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
        FHitResult Ground;
        if (GetWorld()->LineTraceSingleByChannel(Ground, Origin, Origin - FVector(0., 0., 3000.),
            ECC_Pawn, Query, Responses) && Ground.ImpactNormal.Z > .55)
        {
            FloorPoint = Ground.ImpactPoint;
            FloorNormal = Ground.ImpactNormal;
            bPhysicsFloor = Ground.GetComponent() && Ground.GetComponent()->IsPhysicsCollisionEnabled()
                && Ground.GetComponent()->GetCollisionObjectType() == ECC_WorldStatic
                && Ground.GetComponent()->GetCollisionResponseToChannel(ECC_PhysicsBody) == ECR_Block;
        }
        // Evaluate even off camera or in NullRHI before sampling the living pose.
        Body->RefreshBoneTransforms();
        CheckBody(TEXT("before"));
        UpdatePose(0.f);
        if (!bJoinedDead) return;
    }

    if (DeathAge >= CheckTime)
    {
        // A remote movement correction can still try to smooth a non-simulating mesh.
        if (bGroundedPose && !Body->GetComponentTransform().Equals(RestTransform))
            Body->SetWorldTransform(RestTransform, false, nullptr, ETeleportType::TeleportPhysics);
        return;
    }
    DeathAge += DeltaTime;
    if (!bRagdoll && !bGroundedPose && (DeathAge >= DeathHandoff || bJoinedDead))
    {
        // Character movement owns the capsule, including network smoothing and the
        // round reset. Only the local visual mesh leaves that hierarchy.
        Body->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
        if (!bJoinedDead && bPhysicsFloor && Body->GetPhysicsAsset() && GetWorld()->GetPhysicsScene())
        {
            Body->SetPlayRate(0.f);
            LivingChannel = Body->GetCollisionObjectType();
            LivingResponses = Body->GetCollisionResponseToChannels();
            Body->SetCollisionObjectType(ECC_PhysicsBody);
            Body->SetCollisionResponseToAllChannels(ECR_Ignore);
            Body->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
            Body->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
            Body->SetSimulatePhysics(true);
            Body->SetAllBodiesSimulatePhysics(true);
            bRagdoll = true;
            if (Body->IsSimulatingPhysics(Pelvis))
            {
                const double Side = (DisplaySeat & 1) ? 1. : -1.;
                const FVector Drift = DeathFacing.RotateVector(FVector(-88., Side * 36., -30.));
                Body->SetAllPhysicsLinearVelocity(Drift);
                Body->SetAllBodiesBelowLinearVelocity(TEXT("spine_02"), Drift * 1.7);
                Body->WakeAllRigidBodies();
            }
        }
        if (!Body->IsSimulatingPhysics(Pelvis)) GroundBody();
    }
    if (bRagdoll)
    {
        const double Hip = FVector::DotProduct(Body->GetSocketLocation(Pelvis) - FloorPoint, FloorNormal);
        const double Skull = FVector::DotProduct(Body->GetSocketLocation(Head) - FloorPoint, FloorNormal);
        if (Hip < -12. || Skull < -12. || (DeathAge >= 1.3f && (Hip > 42. || Skull > 48.)))
        {
            GroundBody();
            FallStart = RestTransform;
        }
    }
    if (bGroundedPose)
    {
        // With no physical floor, tip the sampled pose around the hips, keeping
        // the feet down as the upper body accelerates. Late joins start at rest.
        const double T = bJoinedDead ? 1. : FMath::Clamp((DeathAge - DeathHandoff) / .62, 0., 1.);
        FTransform Pose = RestTransform;
        if (T < 1.)
        {
            const double Turn = T * (.4 + .6 * T);
            const FQuat Rotation = FQuat::Slerp(FallStart.GetRotation(), RestTransform.GetRotation(), Turn);
            const FVector Travel = RestTransform.TransformPosition(LocalHip) - FallStart.TransformPosition(LocalHip);
            const FVector Center = FallStart.TransformPosition(LocalHip) + Travel * Turn
                + FloorNormal * (FVector::DotProduct(Travel, FloorNormal) * (1. - FMath::Cos(Turn * UE_HALF_PI) - Turn));
            Pose = FTransform(Rotation, Center - Rotation.RotateVector(LocalHip));
        }
        Body->SetWorldTransform(Pose, false, nullptr, ETeleportType::TeleportPhysics);
    }
    if (DeathAge >= CheckTime)
    {
        CheckBody(TEXT("settled"));
        Body->VisibilityBasedAnimTickOption = LivingTickOption;
    }
}

void URiverLook::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (!Fighter) return;
    if (DisplaySeat != Fighter->Seat || DisplayAppearance != Fighter->Appearance) SetSeatAppearance();
    const bool bRespawn = Fighter->IsAlive() && DeathAge >= 0.f;
    if (bRespawn) RestoreBody();
    UpdatePreview();
    const int32 Health = Fighter->HP + Fighter->Shield;
    HitLeft = FMath::Max(0.f, HitLeft - DeltaTime);
    if (Health < LastHealth)
    {
        HitLeft = HitDuration;
        if (bViewing) PlayCue(Fighter, ECue::Hurt, .6f);
    }
    LastHealth = Health;
    if (bHitTint != (HitLeft > 0.f)) TintSuit(HitLeft > 0.f);

    const float Speed = float(Fighter->GetVelocity().Size2D());
    if (Fighter->IsAlive())
    {
        UpdatePose(Speed);
        if (bRespawn)
        {
            Fighter->GetMesh()->TickAnimation(0.f, false);
            Fighter->GetMesh()->RefreshBoneTransforms();
            CheckBody(TEXT("respawn"));
        }
    }
    else
    {
        UpdateDeath(DeltaTime);
    }
    UpdateView(DeltaTime, Speed);
    Kick *= FMath::Exp(-24.f * DeltaTime);
    if (Kick < .002f || !Fighter->IsAlive()) Kick = 0.f;
}
