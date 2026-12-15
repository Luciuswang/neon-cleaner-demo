#include "RiverMuzzle.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"
#include "SceneView.h"
#include "SceneViewExtension.h"
#include <atomic>

// Share the renderer's existing exposure readback. Never access a UObject on the render thread.
class FRiverMuzzleExposure final : public FWorldSceneViewExtension
{
public:
    FRiverMuzzleExposure(const FAutoRegister& AutoReg, UWorld* World)
        : FWorldSceneViewExtension(AutoReg, World) {}

    static TSharedPtr<FRiverMuzzleExposure, ESPMode::ThreadSafe> ForWorld(UWorld* World)
    {
        static TWeakPtr<FRiverMuzzleExposure, ESPMode::ThreadSafe> Last;
        auto Meter = Last.Pin();
        if (!Meter || Meter->GetWorld() != World)
        {
            Meter = FSceneViewExtensions::NewExtension<FRiverMuzzleExposure>(World);
            Last = Meter;
        }
        return Meter;
    }

    virtual void PreRenderView_RenderThread(FRDGBuilder&, FSceneView& View) override
    {
        if (View.bIsSceneCapture || View.bIsReflectionCapture || View.bIsPlanarReflection) return;
        const float Value = View.GetLastEyeAdaptationExposure();
        if (Value > 0.f && FMath::IsFinite(Value)) LastExposure.store(Value);
    }

    std::atomic<float> LastExposure{1.f};
};

namespace
{
const FName SocketName(TEXT("Muzzle"));
constexpr float Lifetime = .114f;
constexpr float TrailLife = .093f;

bool Checking()
{
    static const bool bCheck = FParse::Param(FCommandLine::Get(), TEXT("RiverCheck"));
    return bCheck;
}

// EmissiveMeshMaterial multiplies LinearColor (texture) by Color (HDR vector).
// U crosses a ribbon, V encodes heat. Cooling erodes the white core before the amber fringe.
UTexture2D* HeatRamp()
{
    static TWeakObjectPtr<UTexture2D> Shared;
    if (Shared.IsValid()) return Shared.Get();

    constexpr int32 Size = 128;
    TArray<FColor> Pixels;
    Pixels.Reserve(Size * Size);
    for (int32 Y = 0; Y < Size; ++Y)
    {
        const float Heat = float(Y) / (Size - 1);
        for (int32 X = 0; X < Size; ++X)
        {
            const float Across = FMath::Abs(2.f * X / (Size - 1) - 1.f);
            const float H = Heat * (1.f - Across * Across);
            const float Red = H * H * H;
            const float Green = .76f * Red * Red;
            const float Blue = .48f * Red * Red * Red * Red;
            Pixels.Add(FLinearColor(Red, Green, Blue, 1.f).ToFColorSRGB());
        }
    }
    UTexture2D* Ramp = UTexture2D::CreateTransient(Size, Size, PF_B8G8R8A8, NAME_None,
        TConstArrayView64<uint8>(reinterpret_cast<const uint8*>(Pixels.GetData()), Pixels.Num() * sizeof(FColor)));
    if (Ramp)
    {
        Ramp->SRGB = true;
        Ramp->AddressX = TA_Clamp;
        Ramp->AddressY = TA_Clamp;
        Ramp->Filter = TF_Bilinear;
        Ramp->UpdateResource();
        Shared = Ramp;
    }
    return Ramp;
}

UProceduralMeshComponent* MakeMesh(AActor* Owner, UMaterialInstanceDynamic* Material)
{
    auto* Mesh = NewObject<UProceduralMeshComponent>(Owner, NAME_None, RF_Transient);
    Mesh->SetMobility(EComponentMobility::Movable);
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetGenerateOverlapEvents(false);
    Mesh->SetCastShadow(false);
    Mesh->SetVisibleInRayTracing(false);
    Mesh->SetMaterial(0, Material);
    Mesh->RegisterComponent();
    return Mesh;
}

// Fixed topology, one draw per component. Only the first pulse builds index buffers.
struct FRibbons
{
    UProceduralMeshComponent& Mesh;
    TArray<FVector> Points;
    TArray<FVector2D> UV;
    TArray<int32> Indices;
    const bool bCreate;

    FRibbons(UProceduralMeshComponent& InMesh, int32 Capacity)
        : Mesh(InMesh), bCreate(!Mesh.GetNumSections())
    {
        Points.Reserve(Capacity);
        UV.Reserve(Capacity);
        if (bCreate) Indices.Reserve(3 * Capacity);
    }

    void Row(FVector Center, FVector Radius, float Heat, bool bStart = false)
    {
        const int32 N = Points.Num();
        Points.Add(Center - Radius);
        Points.Add(Center + Radius);
        const float V = FMath::Clamp(Heat, 0.f, 1.f);
        UV.Emplace(0., V);
        UV.Emplace(1., V);
        if (bCreate && !bStart) Indices.Append({N - 2, N, N - 1, N - 1, N, N + 1});
    }

    void Submit(FVector Origin)
    {
        Mesh.SetWorldLocation(Origin);
        if (bCreate)
            Mesh.CreateMeshSection(0, Points, Indices, {}, UV, {}, {}, false);
        else
            Mesh.UpdateMeshSection(0, Points, {}, UV, {}, {});
        if (!Mesh.IsMeshSectionVisible(0)) Mesh.SetMeshSectionVisible(0, true);
    }
};

void Hide(UProceduralMeshComponent* Mesh)
{
    if (Mesh && Mesh->IsMeshSectionVisible(0)) Mesh->SetMeshSectionVisible(0, false);
}

FVector AcrossRay(FVector Direction, FVector ToEye, FVector Fallback)
{
    FVector Across = FVector::CrossProduct(Direction, ToEye);
    return Across.Normalize() ? Across : Fallback;
}

void DrawFire(UProceduralMeshComponent& Mesh, const FMinimalViewInfo& View, FVector Origin,
    FVector Axis, float Age, int32 Pattern, bool bLocal)
{
    FRibbons Batch(Mesh, 272);
    FRandomStream Rand(Pattern);
    const FVector EyeRay = Origin - View.Location;
    const FVector Forward = View.Rotation.Vector();
    const FVector Right = View.Rotation.Quaternion().GetRightVector();
    const FVector Up = View.Rotation.Quaternion().GetUpVector();
    const double Depth = EyeRay.Dot(Forward);
    const FVector Offset = EyeRay - Forward * Depth;
    const FVector Out = Offset.GetSafeNormal(UE_SMALL_NUMBER, -Up);
    const FVector ToEye = bLocal ? -Forward : -EyeRay.GetSafeNormal();
    const FVector Side = AcrossRay(Axis, ToEye, Right);
    const FVector Lift = Axis.Cross(Side);
    const float T = FMath::Min(1.f, Age / .092f);
    const float Cool = 1.f - FMath::SmoothStep(.019f, .092f, Age);
    const float Size = (bLocal ? 1.f : 1.55f) * Rand.FRandRange(.91f, 1.09f);
    const float Swell = Size * (.84f + .27f * FMath::Sin(PI * T) - .45f * T * T);
    const float Spin = Rand.FRandRange(0.f, 2.f * PI);

    // A soft corona, then a broken axial plume and irregular, independently curling petals.
    const FVector Halo = Right * (13.f * Swell);
    Batch.Row(-Up * Halo.Size(), Halo, 0.f, true);
    Batch.Row(FVector::ZeroVector, Halo, .42f * Cool);
    Batch.Row(Up * Halo.Size(), Halo, 0.f);
    for (int32 J = 0; J < 10; ++J)
    {
        const bool bMain = J < 2;
        const float Angle = Spin + J * 2.4f + Rand.FRandRange(-.25f, .25f) + .29f * T;
        const FVector Radial = (bLocal ? Right : Side) * FMath::Cos(Angle)
            + (bLocal ? Up : Lift) * FMath::Sin(Angle);
        const float Length = (bMain ? (J == 0 ? 1.f : .74f) : Rand.FRandRange(.56f, 1.12f)) * Swell;
        const FVector Jet = bLocal
            ? (bMain ? -Out * 11. + Radial * 3. : Radial * 14. - Out * 2.) * Length
            : (bMain ? Axis * 34. + Radial * 4. : Axis * Rand.FRandRange(4.f, 19.f) + Radial * 14.) * Length;
        const FVector Width = AcrossRay(Jet, ToEye, Right);
        const float Radius = (bMain ? 4.9f : Rand.FRandRange(1.25f, 3.7f)) * Swell;
        const float Heat = Cool * (J == 0 ? 1.f : Rand.FRandRange(.61f, .85f));
        for (int32 I = 0; I <= 8; ++I)
        {
            const float S = I / 8.f;
            const float Curl = FMath::Sin(9.f * S + Angle - 8.f * T);
            const float Edge = Rand.FRandRange(.64f, 1.27f) + .16f * Curl;
            const float Profile = (1.f - S) * (.62f + 1.14f * FMath::Sin(PI * S));
            const FVector Center = Jet * (S + .24f * T * T)
                + Width * (Radius * S * (.64f * Curl + Rand.FRandRange(-.32f, .32f)));
            const float Base = bMain ? (I == 0 ? .72f : 1.f) : FMath::Min(1.f, S * 3.5f);
            Batch.Row(Center, Width * (Radius * Profile * Edge),
                Heat * Base * (1.f - S * S) * (1.f - .1f * Curl), I == 0);
        }
    }

    // Detaching filaments outlive the broad flash. Replaying the seed keeps each arc coherent.
    for (int32 I = 0; I < 10; ++I)
    {
        const float Angle = Spin + I * 2.4f + Rand.FRandRange(-.16f, .16f);
        const FVector Radial = Right * FMath::Cos(Angle) + Up * FMath::Sin(Angle);
        const float Travel = Age / Rand.FRandRange(.072f, Lifetime);
        const float Fade = 1.f - FMath::SmoothStep(.23f, 1.f, Travel);
        const FVector Drift = (Radial * Rand.FRandRange(11.f, 22.f) + (bLocal ? -Out : Axis) * 7.) * Size;
        const FVector Tip = Drift * (.28f + .92f * Travel) + Up * (4.f * Travel * Travel);
        const FVector Tail = Drift * (.10f + .13f * Travel);
        const FVector Width = AcrossRay(Drift, ToEye, Right) * Size * (I < 3 ? .92f : .27f);
        Batch.Row(Tip - Tail, Width * .25, 0.f, true);
        Batch.Row(Tip - Tail * .3, Width, Fade * (I < 3 ? .46f : .86f));
        Batch.Row(Tip, Width * .15, 0.f);
    }

    if (bLocal)
    {
        // Compress just the inward fringe near the reticle. Pull the entire card toward
        // the eye along its projection rays to clear the animated hands without parallax.
        const double Limit = FMath::Max(0., Offset.Size() - .033 * Depth);
        for (FVector& P : Batch.Points)
        {
            const double Inward = -P.Dot(Out);
            if (Inward > .6 * Limit)
            {
                const double Excess = Inward - .6 * Limit;
                P += Out * (Excess * Excess / (Excess + .4 * Limit));
            }
            P *= .74;
        }
        Origin = View.Location + EyeRay * .74;
    }
    Batch.Submit(Origin);
}

void DrawTrail(UProceduralMeshComponent& Mesh, const FMinimalViewInfo& View,
    FVector Start, FVector End, float Age)
{
    const FVector Span = End - Start;
    const double Distance = Span.Size();
    if (Distance < 30. || Age >= TrailLife)
    {
        Hide(&Mesh);
        return;
    }
    const float T = Age / TrailLife;
    const double Lead = FMath::Min(.52, 510. / Distance);
    const double Head = Lead + (1. - Lead) * T;
    const double Tail = FMath::Max(T * T * T, Head - 850. / Distance);
    const FVector A = Start + Span * Tail;
    const FVector B = Start + Span * Head;
    const FVector Side = AcrossRay(Span, View.Location - A, View.Rotation.Quaternion().GetRightVector());
    const float Heat = .91f * (1.f - FMath::SmoothStep(.024f, TrailLife, Age));
    FRibbons Batch(Mesh, 12);
    auto Add = [&](double S, double Width, float Strength)
    {
        const FVector P = FMath::Lerp(A, B, S);
        const double Radius = FMath::Clamp(FVector::Distance(P, View.Location) * .0019, .58, 5.5);
        Batch.Row(P - A, Side * (Width * Radius), Strength * Heat, S == 0.);
    };
    Add(0., .35, 0.f);
    Add(.09, .64, .56f);
    Add(.57, 1., .82f);
    Add(.89, 1.1, 1.f);
    Add(.97, .78, .98f);
    Add(1., .15, 0.f);
    Batch.Submit(A);
}
}

URiverMuzzle::URiverMuzzle()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void URiverMuzzle::BeginPlay()
{
    Super::BeginPlay();
    if (!FApp::CanEverRender()) return;
    if (!GEngine || !GEngine->EmissiveMeshMaterial)
    {
        UE_LOG(LogTemp, Warning, TEXT("RiverMuzzle missing EngineMaterials/EmissiveMeshMaterial"));
        return;
    }
    Exposure = FRiverMuzzleExposure::ForWorld(GetWorld());
    UTexture2D* Ramp = HeatRamp();
    if (!Ramp) return;
    Glow = UMaterialInstanceDynamic::Create(GEngine->EmissiveMeshMaterial, this);
    if (!Glow) return;
    Glow->SetTextureParameterValue(NAME_LinearColor, Ramp);
    if (Checking())
    {
        UE_LOG(LogTemp, Display, TEXT("RiverMuzzle material=%s additive=%d twoSided=%d ramp=%d"),
            *GEngine->EmissiveMeshMaterial->GetPathName(), Glow->GetBlendMode() == BLEND_Additive,
            Glow->IsTwoSided(), Glow->K2_GetTextureParameterValue(NAME_LinearColor) == Ramp);
    }
    Fire = MakeMesh(GetOwner(), Glow);
    Trail = MakeMesh(GetOwner(), Glow);
    Bounce = NewObject<UPointLightComponent>(GetOwner(), NAME_None, RF_Transient);
    Bounce->SetMobility(EComponentMobility::Movable);
    Bounce->SetCastShadows(false);
    Bounce->SetUseInverseSquaredFalloff(false);
    Bounce->SetLightFalloffExponent(3.f);
    Bounce->SetAttenuationRadius(148.f);
    Bounce->SetLightColor(FLinearColor(1.f, .31f, .055f));
    Bounce->SetInverseExposureBlend(1.f);
    Bounce->SetIndirectLightingIntensity(0.f);
    Bounce->SetVolumetricScatteringIntensity(0.f);
    Bounce->SetIntensity(0.f);
    Bounce->RegisterComponent();
    Pattern = int32(GetOwner()->GetUniqueID() % 104729u);
}

void URiverMuzzle::Pulse(USkeletalMeshComponent* Model, FVector End, bool bViewing)
{
    if (!Fire || !IsValid(Model)) return;
    Source = Model;
    bFirstPerson = bViewing;
    Fire->SetFirstPersonPrimitiveType(bViewing ? EFirstPersonPrimitiveType::FirstPerson
        : EFirstPersonPrimitiveType::None);
    Fire->SetOnlyOwnerSee(bViewing);
    TrailEnd = End;
    Pattern = (Pattern + 7919) % 104729;
    bFresh = true;
    SetComponentTickEnabled(true);
}

void URiverMuzzle::StopPulse()
{
    Hide(Fire);
    Hide(Trail);
    if (Bounce) Bounce->SetIntensity(0.f);
    SetComponentTickEnabled(false);
}

void URiverMuzzle::TickComponent(float DeltaTime, ELevelTick TickType,
    FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    // Sample after RiverLook's PostPhysics kick and the camera update. Always draw a full
    // brightness frame, even if a multicast arrived just before a long tick.
    Age = bFresh ? 0.f : Age + DeltaTime;
    const auto* Player = GetWorld()->GetFirstPlayerController();
    const auto* Model = Source.Get();
    if (!Fire || Age >= Lifetime || !Player || !Player->PlayerCameraManager || !Model || !Model->IsVisible()
        || (bFirstPerson && Player->GetViewTarget() != GetOwner()))
    {
        StopPulse();
        return;
    }

    const FMinimalViewInfo& View = Player->PlayerCameraManager->GetCameraCacheView();
    const FVector Socket = Model->GetSocketLocation(SocketName);
    const FVector Projected = bFirstPerson ? View.TransformWorldToFirstPerson(Socket, false) : Socket;
    const float Eye = Exposure->LastExposure.load();
    const float Gain = 10.f / FMath::Clamp(Eye, .00001f, 64.f);
    Glow->SetVectorParameterValue(NAME_Color, FLinearColor(Gain, Gain, Gain, 1.f));

    if (bFresh)
    {
        bFresh = false;
        TrailStart = Projected;
        if (Checking())
        {
            const FVector Local = View.Rotation.UnrotateVector(Socket - View.Location);
            UE_LOG(LogTemp, Display, TEXT("RiverMuzzle owner=%s fp=%d socketValid=%d socket=(%s) viewSpace=(%s) trail=(%s)->(%s) exposure=%.7g gain=%.6g"),
                *GetNameSafe(GetOwner()), bFirstPerson, Model->DoesSocketExist(SocketName),
                *Socket.ToString(), *Local.ToString(), *TrailStart.ToString(), *TrailEnd.ToString(),
                Eye, Glow->K2_GetVectorParameterValue(NAME_Color).R);
        }
    }

    const FVector Axis = (TrailEnd - Socket).GetSafeNormal(UE_SMALL_NUMBER, View.Rotation.Vector());
    DrawFire(*Fire, View, Socket, Axis, Age, Pattern, bFirstPerson);
    DrawTrail(*Trail, View, TrailStart, TrailEnd, Age);
    Bounce->SetWorldLocation(Projected + Axis * 6. + FVector::UpVector * 4.);
    Bounce->SetIntensity(16.f * (1.f - FMath::SmoothStep(.008f, .078f, Age)));
}
