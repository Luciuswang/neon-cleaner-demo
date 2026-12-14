#include "RiverLook.h"

#include "RiverGame.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/App.h"
#include "ReferenceSkeleton.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWaveProcedural.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
const FName GripSocket(TEXT("HandGrip_R"));
const FName PalmSocket(TEXT("HandGrip_L"));
const FName SupportSocket(TEXT("GripPoint_002"));
const FName FlashSocket(TEXT("Muzzle"));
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
    Mesh->RegisterComponent();
    return Mesh;
}

// Only the frozen first-person pose is adjusted. Never modify the world animation buffers.
void FitViewArm(USkeletalMeshComponent& Mesh, const USkeletalMeshComponent& Model)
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
    const int32 Lower = Mesh.GetBoneIndex(TEXT("lowerarm_l"));
    const int32 Hand = Mesh.GetBoneIndex(TEXT("hand_l"));
    if (!Pose.IsValidIndex(Upper) || !Pose.IsValidIndex(Lower) || !Pose.IsValidIndex(Hand)
        || Pose.GetData() != Mesh.GetComponentSpaceTransforms().GetData()
        || !Mesh.DoesSocketExist(PalmSocket) || !Model.DoesSocketExist(SupportSocket)) return;

    const FTransform PropToBody = Mesh.GetSocketTransform(GripSocket, RTS_Component);
    const FVector Support = Model.GetSocketTransform(SupportSocket, RTS_Component).GetLocation();
    const FVector Shoulder = Pose[Upper].GetLocation();
    const FVector Elbow = Pose[Lower].GetLocation();
    const FVector Wrist = Pose[Hand].GetLocation();
    const FVector Grip = Mesh.GetSocketTransform(PalmSocket, RTS_Component).GetLocation();
    // HandGrip_L sits inside a closed grip. This clip has an open, cupped hand.
    // Seat the palm pad on the underside, keeping the thumb and fingers on either side.
    FVector Palm = Grip;
    const int32 Knuckle = Mesh.GetBoneIndex(TEXT("middle_01_l"));
    if (Pose.IsValidIndex(Knuckle))
    {
        const FVector Across = Pose[Knuckle].GetLocation() - Wrist;
        if (Across.SizeSquared() > 16. && Across.SizeSquared() < 225.)
        {
            Palm = FMath::Lerp(Grip, Wrist + Across * .67, .8);
        }
    }
    const FVector Goal = Wrist + PropToBody.TransformPosition(Support - FVector(0., 0., 1.1)) - Palm;
    const double A = FVector::Distance(Shoulder, Elbow);
    const double B = FVector::Distance(Elbow, Wrist);
    const double Reach = FVector::Distance(Goal, Shoulder);
    if (A < 1. || B < 1. || Reach < 1.) return;
    const FVector Axis = (Goal - Shoulder) / Reach;
    const double D = FMath::Clamp(Reach, FMath::Abs(A - B) + .01, A + B - .01);
    const double Along = (D * D + A * A - B * B) / (2. * D);
    FVector Pole = FVector::VectorPlaneProject(Elbow - Shoulder, Axis);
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
    const FReferenceSkeleton& Skeleton = Mesh.GetSkeletalMeshAsset()->GetRefSkeleton();
    const int32 Count = FMath::Min(Pose.Num(), Skeleton.GetNum());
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
    Sphere = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Engine/BasicShapes/Sphere")).Object;
    Glow = ConstructorHelpers::FObjectFinder<UMaterialInterface>(
        TEXT("/Engine/EngineMaterials/EmissiveMeshMaterial")).Object;

    auto Clip = [](const FString& Name) -> UAnimSequence*
    {
        const FString Path = TEXT("/Game/Characters/Mannequins/Anims/") + Name;
        return ConstructorHelpers::FObjectFinder<UAnimSequence>(*Path).Object.Get();
    };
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
    Body->SetOwnerNoSee(true);
    Body->SetCastHiddenShadow(true);
    Body->SetFirstPersonPrimitiveType(EFirstPersonPrimitiveType::WorldSpaceRepresentation);
    Body->SetDisablePostProcessBlueprint(true);
    const FVector Offset(0., 0., -88.);
    const FRotator Facing(0., -90., 0.);
    Body->SetRelativeLocationAndRotation(Offset, Facing);
    Fighter->CacheInitialMeshOffset(Offset, Facing);
    LastHealth = Fighter->HP + Fighter->Shield;
    SetSeatAppearance();
    if (Prop && Body->DoesSocketExist(GripSocket))
    {
        Held = AddMesh(Fighter, Prop, Body, GripSocket, false);
    }
    // Keep the same character assets and single-node state for headless game checks.
    if (!FApp::CanEverRender()) return;
    CreateEffects();
    Attenuation = NewObject<USoundAttenuation>(this);
    Attenuation->Attenuation.AttenuationShapeExtents = FVector(250.f, 0.f, 0.f);
    Attenuation->Attenuation.FalloffDistance = 4200.f;
    UpdateView(0.f, 0.f);
}

void URiverLook::SetSeatAppearance()
{
    DisplaySeat = Fighter->Seat;
    auto* Body = Fighter->GetMesh();
    USkeletalMesh* Model = (DisplaySeat & 2) ? Quinn.Get() : Manny.Get();
    Body->EmptyOverrideMaterials();
    Body->SetSkeletalMesh(Model);
    Current = nullptr;
    UpdatePose(0.f);
    if (ViewHands)
    {
        ViewHands->DestroyComponent();
        ViewHands = nullptr;
    }
    if (ViewProp) CreateViewModel();
    TintSuit(false);
    if (Trace)
    {
        Trace->SetVectorParameterValueOnMaterials(TEXT("Color"), FVector(TeamColor(DisplaySeat)) * 6.);
    }
}

void URiverLook::TintSuit(bool bDamaged)
{
    bHitTint = bDamaged;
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
    if (!Idle || !Fighter->GetMesh()->DoesSocketExist(GripSocket)) return;
    ViewHands = AddMesh(Fighter, Fighter->GetMesh()->GetSkeletalMeshAsset(), ViewProp, NAME_None, true);
    ViewHands->SetForcedLOD(1);
    ViewHands->HideBoneByName(TEXT("neck_01"), PBO_None);
    ViewHands->HideBoneByName(TEXT("thigh_l"), PBO_None);
    ViewHands->HideBoneByName(TEXT("thigh_r"), PBO_None);
    ViewHands->PlayAnimation(Idle, true);
    ViewHands->SetPlayRate(0.f);
    ViewHands->TickAnimation(0.f, false);
    ViewHands->RefreshBoneTransforms();
    ViewHands->SetComponentTickEnabled(false);
    FitViewArm(*ViewHands, *ViewProp);
    ViewHands->SetComponentSpaceTransformsDoubleBuffering(true);
    ViewHands->MarkRenderDynamicDataDirty();
    ViewHands->SetRelativeTransform(ViewHands->GetSocketTransform(GripSocket, RTS_Component).Inverse());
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
        Held->SetRelativeLocationAndRotation(FVector(0., -Kick * 1.6f, 0.),
            FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Tilt)));
    }
}

void URiverLook::UpdateView(float DeltaTime, float Speed)
{
    if (!FApp::CanEverRender()) return;
    const auto* Player = GetWorld()->GetFirstPlayerController();
    const bool bShow = Fighter->IsAlive() && Fighter->Camera && Prop && Player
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

void URiverLook::CreateEffects()
{
    if (!Glow || !Sphere) return;
    auto MakeEffect = [this](FLinearColor Color)
    {
        auto* Part = NewObject<UStaticMeshComponent>(Fighter);
        Cosmetic(Part);
        Part->SetMobility(EComponentMobility::Movable);
        Part->SetCastShadow(false);
        Part->SetStaticMesh(Sphere);
        Part->SetVisibility(false);
        Part->SetMaterial(0, Glow);
        Part->RegisterComponent();
        auto* Mat = Part->CreateDynamicMaterialInstance(0);
        Mat->SetVectorParameterValue(TEXT("Color"), Color);
        return Part;
    };
    Flash = MakeEffect(FLinearColor(22.f, 10.f, 2.f));
    Trace = MakeEffect(TeamColor(DisplaySeat) * 6.f);
    Impact = MakeEffect(FLinearColor::White);
    ImpactColor = Cast<UMaterialInstanceDynamic>(Impact->GetMaterial(0));
}

void URiverLook::OnShot(FVector End, bool bHitFighter)
{
    if (!Fighter || !FApp::CanEverRender()) return;
    Kick = 1.f;
    PlayCue(Fighter, ECue::Pulse, bViewing ? .72f : .36f, bViewing ? nullptr : Attenuation.Get());
    if (bViewing && bHitFighter) PlayCue(Fighter, ECue::Confirm, .44f);
    if (!Flash || !(bViewing ? ViewProp.Get() : Held.Get())) return;

    TraceEnd = End;
    ImpactColor->SetVectorParameterValue(TEXT("Color"),
        bHitFighter ? FLinearColor(14.f, .55f, .12f) : FLinearColor(8.f, 5.f, 2.f));
    // Keep the first frame visible even at low frame rates.
    EffectAge = -1.f;
}

void URiverLook::UpdateEffects(float DeltaTime)
{
    constexpr float Life = .115f;
    if (EffectAge >= Life || !Flash) return;
    EffectAge = EffectAge < 0.f ? 0.f : EffectAge + DeltaTime;
    const auto* Model = bViewing ? ViewProp.Get() : Held.Get();
    Flash->SetVisibility(EffectAge < .045f && Model);
    if (Flash->IsVisible())
    {
        const FVector Origin = Model->GetSocketLocation(FlashSocket);
        const FVector Ray = (TraceEnd - Origin).GetSafeNormal();
        if (EffectAge == 0.f)
        {
            TraceOrigin = Origin;
            Impact->SetWorldLocation(TraceEnd - Ray * 2.);
        }
        Flash->SetFirstPersonPrimitiveType(bViewing ? EFirstPersonPrimitiveType::FirstPerson
            : EFirstPersonPrimitiveType::None);
        Flash->SetWorldLocationAndRotation(Origin + Ray * 3., Ray.Rotation());
        Flash->SetWorldScale3D(FVector(.19, .065, .065) * (1.f - EffectAge / .05f));
    }

    const FVector Span = TraceEnd - TraceOrigin;
    const double Distance = Span.Size();
    Trace->SetVisibility(EffectAge < .075f && Distance > 55.);
    if (Trace->IsVisible())
    {
        const double Length = FMath::Min(330., Distance * .72);
        const double Travel = Length * .5 + (Distance - Length) * (EffectAge / .075f);
        Trace->SetWorldLocationAndRotation(TraceOrigin + Span * (Travel / Distance), Span.Rotation());
        Trace->SetWorldScale3D(FVector(Length * .01, .013, .013));
    }
    Impact->SetVisibility(EffectAge < Life);
    if (Impact->IsVisible())
    {
        Impact->SetWorldScale3D(FVector(.105f * (1.f - EffectAge / Life)));
    }
}

void URiverLook::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (!Fighter) return;
    if (DisplaySeat != Fighter->Seat) SetSeatAppearance();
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
    UpdatePose(Speed);
    UpdateView(DeltaTime, Speed);
    UpdateEffects(DeltaTime);
    Kick *= FMath::Exp(-24.f * DeltaTime);
    if (Kick < .002f || !Fighter->IsAlive()) Kick = 0.f;
}
