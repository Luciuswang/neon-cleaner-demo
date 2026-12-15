#include "RiverImpacts.h"

#include "CollisionQueryParams.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInterface.h"
#include "Math/RandomStream.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogRiverImpacts, Log, All);

namespace RiverImpactFX
{
using ESurface = ERiverSurface;
constexpr int32 MaxMarks = 48;
constexpr int32 MaxBursts = 16;
constexpr int32 Sides = 8;

// Two-sided materials. Update existing GPU buffers between capacity changes, collapsing unused quads to a point inside the batch.
struct FStream
{
    TArray<FVector> Positions;
    TArray<FColor> Colors;
    int32 Capacity = 0;
    bool bShown = false;

    void Reset()
    {
        Positions.Reset();
        Colors.Reset();
    }

    void Quad(FVector A, FVector B, FVector C, FVector D,
        FColor CA, FColor CB, FColor CC, FColor CD)
    {
        Positions.Append({A, B, C, D});
        Colors.Append({CA, CB, CC, CD});
    }

    void Blade(FVector Tail, FVector Tip, FVector Width, FColor Base, FColor Light)
    {
        const FVector Ridge = FMath::Lerp(Tail, Tip, .64);
        Quad(Tail, Ridge + Width, Tip, Ridge - Width, Base, Light, Light, Base);
    }

    void Flush(UProceduralMeshComponent& Mesh, int32 Index, int32 MaxQuads)
    {
        const int32 Count = FMath::Min(Positions.Num(), MaxQuads * 4);
        if (!Count)
        {
            if (bShown) Mesh.SetMeshSectionVisible(Index, false);
            bShown = false;
            return;
        }
        const bool bGrow = Count > Capacity;
        if (bGrow)
        {
            Capacity = FMath::Min(MaxQuads * 4,
                FMath::Max(128, int32(FMath::RoundUpToPowerOfTwo(uint32(Count)))));
        }
        Positions.SetNumUninitialized(Capacity, EAllowShrinking::No);
        Colors.SetNumUninitialized(Capacity, EAllowShrinking::No);
        for (int32 I = Count; I < Capacity; ++I)
        {
            Positions[I] = Positions[0];
            Colors[I] = FColor::Black;
        }
        if (bGrow)
        {
            TArray<int32> Indices;
            Indices.Reserve(Capacity / 2 * 3);
            for (int32 I = 0; I < Capacity; I += 4)
            {
                Indices.Append({I, I+1, I+2, I, I+2, I+3});
            }
            Mesh.CreateMeshSection(Index, Positions, Indices, {}, {}, Colors, {}, false);
        }
        else
        {
            Mesh.UpdateMeshSection(Index, Positions, {}, {}, Colors, {});
            if (!bShown) Mesh.SetMeshSectionVisible(Index, true);
        }
        bShown = true;
    }
};

struct FContact
{
    FVector P, N, U, V, Drift;
    ESurface Type;
    int32 Seed;
    float Age = 0.f;
    float Life = 0.f;

    FVector Radial(float Angle) const
    {
        float S, C;
        FMath::SinCos(&S, &C, Angle);
        return U * C + V * S;
    }

    void Orient(FVector Normal)
    {
        N = Normal;
        U = FVector::CrossProduct(FMath::Abs(N.Z) < .95 ? FVector::UpVector : FVector::ForwardVector, N).GetSafeNormal();
        V = FVector::CrossProduct(N, U);
    }
};

struct FMark
{
    TWeakObjectPtr<UPrimitiveComponent> Support;
    FTransform Frame;
    FVector Center, Normal;
    FVector Edge[Sides], Bend[Sides], Split[Sides];
    ESurface Type;
    float Age = 0.f;
    float Life = 5.f;
    uint8 Supported = 0;
    bool bSkin = false;

    bool Project(FContact& Hit, UWorld& World, AActor* Owner)
    {
        Type = Hit.Type;
        const bool bWood = Type == ESurface::Wood;
        const bool bSoil = Type == ESurface::Soil;
        const bool bMetal = Type == ESurface::Metal;
        if (bSoil) Life = 2.5f;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(RiverImpactSupport), true, Owner);
        const double Bias = .14 + (Hit.Seed & 15) * .006;

        // Look up the actual visual layer once at the center. Keep all
        // subsequent probes on that same layer and component, including
        // procedural terrain registered as movable but fixed in this map.
        auto Probe = [&](FVector Q, double Range, FVector& Result, bool bCenter)
        {
            const FVector A = Q + Hit.N * Range;
            const FVector B = Q - Hit.N * Range;
            FVector P, N;
            UPrimitiveComponent* Component = nullptr;
            const bool bVisual = !bSoil && (bCenter || bSkin) &&
                RiverSurface::Support(&World, Type, A, B, P, N, Component);
            if (!bVisual)
            {
                if (!bCenter && bSkin) return false;
                FHitResult Face;
                if (!World.LineTraceSingleByChannel(Face, A, B, ECC_Visibility, Query) ||
                    Face.bStartPenetrating || Cast<APawn>(Face.GetActor())) return false;
                Component = Face.GetComponent();
                P = Face.ImpactPoint;
                N = Face.ImpactNormal;
            }
            if (!Component || !Component->IsVisible() || Component->bHiddenInGame ||
                (Component->GetOwner() && Component->GetOwner()->IsHidden()) ||
                (!bCenter && Component != Support.Get()) || !N.Normalize()) return false;
            if ((N | Hit.N) < 0.) N = -N;
            if ((N | Hit.N) < (bCenter ? .28 : .54)) return false;
            if (bCenter)
            {
                bSkin = bVisual;
                Support = Component;
                Frame = Component->GetComponentTransform();
                Hit.Orient(N);
            }
            Result = P + N * Bias;
            return true;
        };
        if (!Probe(Hit.P, 8., Center, true)) return false;
        Hit.P = Center;
        Normal = Hit.N;
        FRandomStream R(Hit.Seed);
        const float Offset = bWood ? .05f : R.FRandRange(0.f, PI);
        const float Radius = (bWood ? 4.2f : bMetal ? 3.f : bSoil ? 8.8f : 5.3f) * R.FRandRange(.84f, 1.18f);
        // The house cladding runs across the facade. Keep splinters on the
        // plank, with the tip tapering in the direction of the grain.
        const FVector Grain = Hit.U;
        for (int32 I = 0; I < Sides; ++I)
        {
            const FVector Dir = Hit.Radial(Offset + I * (2.f * PI / Sides) + R.FRandRange(-.16f, .16f));
            FVector Delta = Dir * (Radius * R.FRandRange(.77f, 1.22f));
            if (bWood) Delta += Grain * ((Delta | Grain) * R.FRandRange(.55f, 1.25f));
            Edge[I] = Bend[I] = Split[I] = FVector::ZeroVector;
            FVector Rim;
            if (!Probe(Center + Delta, 2.5, Rim, false) &&
                !Probe(Center + Delta * .39, 1.25, Rim, false)) continue;
            Edge[I] = Rim - Center;
            Supported |= uint8(1 << I);
            if (bMetal || bSoil || (I % 2 && !bWood)) continue;
            const FVector Reach = bWood
                ? Grain * FMath::Sign(Edge[I] | Grain) * R.FRandRange(4.f, 12.f)
                : Dir * R.FRandRange(4.f, 11.f);
            const FVector Side = (Normal ^ Reach).GetSafeNormal();
            FVector Mid, Tip;
            if (Probe(Rim + Reach * .46 + Side * (I % 4 ? .74 : -.6), 2., Mid, false) &&
                Probe(Mid + Reach * .54, 2., Tip, false))
            {
                Bend[I] = Mid - Center;
                Split[I] = Tip - Center;
            }
        }
        return (Supported & ((Supported >> 1) | (Supported << 7))) != 0;
    }

    void Draw(FStream& Out) const
    {
        // Opaque erosion keeps the underlying wall visible as the rim recedes.
        const float Scale = 1.f - FMath::SmoothStep(Life * .68f, Life, Age);
        const FColor Rim = Type == ESurface::Brick ? FColor(61, 19, 9) :
            Type == ESurface::Wood ? FColor(74, 37, 13) :
            Type == ESurface::Metal ? FColor(99, 119, 137) :
            Type == ESurface::Soil ? FColor(22, 13, 7) : FColor(71, 64, 51);
        const FColor Pit(1, 1, 1);
        const FColor Shade = Type == ESurface::Wood ? FColor(10, 4, 1) : FColor(6, 5, 4);
        for (int32 I = 0; I < Sides; ++I)
        {
            const int32 J = (I + 1) % Sides;
            if (!(Supported & (1 << I)) || !(Supported & (1 << J))) continue;
            const FVector A = Center + Edge[I] * Scale;
            const FVector B = Center + Edge[J] * Scale;
            const FVector InnerA = Center + Edge[I] * (Scale * (I % 2 ? .49f : .72f));
            const FVector InnerB = Center + Edge[J] * (Scale * (J % 2 ? .49f : .72f));
            const FColor Highlight = (Edge[I].Z > 0. || I % 3 == 0) ? Shade : Rim;
            Out.Quad(Center, InnerA, InnerB, Center, Pit, Shade, Pit, Pit);
            Out.Quad(InnerA, A, B, InnerB, Pit, Highlight, Rim, Shade);
            if (Split[I].IsZero()) continue;
            const FVector Side = (Normal ^ (Split[I] - Edge[I])).GetSafeNormal() * Scale;
            const FVector Kink = Center + Bend[I] * Scale;
            const FVector End = Center + Split[I] * Scale;
            const FVector W = Side * (Type == ESurface::Wood ? .6 : .39);
            Out.Quad(A-W, A+W, Kink+W*.46, Kink-W*.46, Shade, Pit, Pit, Shade);
            Out.Quad(Kink-W*.46, Kink+W*.46, End, End, Shade, Pit, Pit, Pit);
        }
    }
};

// Feather the full perimeter to zero alpha, including the ends of droplets.
void Puff(FStream& Mist, FVector P, FVector X, FVector Y, FColor Color)
{
    FColor Clear = Color;
    Clear.A = 0;
    for (int32 I = 0; I < 4; ++I)
    {
        Mist.Quad(P, P+X, P+(X+Y)*.707, P+Y, Color, Clear, Clear, Clear);
        const FVector Prev = X;
        X = Y;
        Y = -Prev;
    }
}

void DrawWater(const FContact& H, FStream& Mist, FVector Right, FVector Up)
{
    const float T = H.Age + .012f;
    for (int32 Ring = 0; Ring < 2; ++Ring)
    {
        const float A = (T - Ring * .16f) / (H.Life - Ring * .16f);
        if (A < 0.f || A >= 1.f) continue;
        const float R = 8.f + (Ring ? 51.f : 86.f) * A * (2.f - A);
        const float Width = (Ring ? 2.3f : 4.2f) * (1.f - .65f * A);
        const FVector P = H.P + H.N * .86;
        const FColor Clear(88, 124, 138, 0);
        for (int32 I = 0; I < 28; ++I)
        {
            const FVector D = H.Radial(I * (2.f * PI / 28));
            const FVector E = H.Radial((I + 1) * (2.f * PI / 28));
            const float W = Width * (.78f + .22f * FMath::Cos(3.7f * I + T * 7.f));
            const FColor Crest(142, 179, 194, uint8((I % 5 ? 127 : 52) * (1.f - A)));
            Mist.Quad(P+D*(R-W), P+E*(R-W), P+E*R, P+D*R, Clear, Clear, Crest, Crest);
            Mist.Quad(P+D*R, P+E*R, P+E*(R+W), P+D*(R+W), Crest, Crest, Clear, Clear);
        }
    }
    if (T >= .72f) return;
    FRandomStream R(H.Seed);
    for (int32 I = 0; I < 56; ++I)
    {
        const FVector Dir = H.Radial(R.FRandRange(0.f, 2.f * PI));
        const float Speed = R.FRandRange(52.f, 245.f);
        const float Lift = R.FRandRange(165.f, 430.f);
        const float Size = R.FRandRange(.6f, 1.55f);
        const float Z = T * (Lift - 490.f * T);
        const FVector Drift = Dir * Speed + H.Drift * 53.f;
        const float Fade = 1.f - FMath::SmoothStep(.27f, .72f, T);
        if (Z > 0.f)
        {
            const FVector P = H.P + Drift * (T / (1.f + T)) + H.N * Z;
            const FVector Velocity = Drift + H.N * (Lift - 980.f * T);
            const FVector Streak = Right * (Velocity | Right) + Up * (Velocity | Up);
            const FVector Axis = Streak.GetSafeNormal();
            Puff(Mist, P, ((Right ^ Up) ^ Axis) * (1.48f * Size),
                Axis * (Size * (1.6 + Streak.Size() * .009)), FColor(194, 230, 245, uint8(218.f * Fade)));
        }
        if (I >= 19 || T >= .45f) continue;
        const float A = T / .45f;
        const float Rise = FMath::Sin(PI * FMath::Sqrt(A));
        const FVector Root = H.P + Dir * (4.f + A * 22.f);
        const FVector Plume = H.N * (Rise * Lift * .105f) + Drift * (.052f * Rise);
        const FColor Foam(144, 188, 204, uint8(134.f * (1.f - A)));
        Puff(Mist, Root + Plume * .51, Right * (Size * 9.f), Plume * .74, Foam);
        Puff(Mist, Root + Plume, Right * (Size * 6.f), Up * (Size * 8.f), Foam);
        Puff(Mist, Root, Right * 12., Up * 6., Foam);
    }
}

void DrawBurst(const FContact& H, FStream& Out, FStream& Light, FStream& Mist,
    FVector Right, FVector Up)
{
    if (H.Type == ESurface::Water)
    {
        DrawWater(H, Mist, Right, Up);
        return;
    }
    const bool bWood = H.Type == ESurface::Wood;
    const bool bSoil = H.Type == ESurface::Soil;
    const bool bMetal = H.Type == ESurface::Metal;
    const bool bLeaf = H.Type == ESurface::Foliage;
    const bool bSuit = H.Type == ESurface::Flesh;
    FColor Dark, Bright;
    switch (H.Type)
    {
        case ESurface::Brick:   Dark = FColor(32, 6, 2); Bright = FColor(155, 58, 23); break;
        case ESurface::Wood:    Dark = FColor(26, 9, 2); Bright = FColor(155, 83, 28); break;
        case ESurface::Soil:    Dark = FColor(5, 3, 1); Bright = FColor(49, 27, 12); break;
        case ESurface::Metal:   Dark = FColor(151, 21, 1); Bright = FColor(255, 158, 33); break;
        case ESurface::Flesh:   Dark = FColor(3, 42, 125); Bright = FColor(62, 178, 246); break;
        case ESurface::Foliage: Dark = FColor(4, 13, 1); Bright = FColor(54, 98, 7); break;
        default:                Dark = FColor(18, 16, 14); Bright = FColor(154, 131, 98); break;
    }
    if (!bSuit && !bMetal && !bLeaf)
    {
        FRandomStream Dust(H.Seed);
        const float A = H.Age / H.Life;
        FColor Tint = bSoil ? FColor(61, 37, 16) : bWood ? FColor(121, 77, 39) :
            H.Type == ESurface::Brick ? FColor(126, 63, 36) : FColor(122, 111, 94);
        Tint.A = uint8((bWood ? 86.f : 117.f) * (1.f-A) * (1.f-A));
        for (int32 I = 0; I < 13; ++I)
        {
            const FVector D = H.Radial(Dust.FRandRange(0.f, 2.f * PI));
            const float Size = Dust.FRandRange(8.f, 19.f) * (.55f + 1.6f * A);
            const FVector P = H.P + H.N * (4.f + A * Dust.FRandRange(9.f, 29.f))
                + (D + H.Drift) * (3.f + A * 31.f) + FVector::UpVector * (A * A * 11.f);
            Puff(Mist, P, Right * Size, Up * (Size * .88), Tint);
        }
    }

    // Replaying a local seed keeps trajectories stable across frame rates.
    FRandomStream R(H.Seed);
    const int32 Count = bMetal ? 32 : bSuit ? 14 : bWood ? 30 : 24;
    for (int32 I = 0; I < Count; ++I)
    {
        const float Angle = R.FRandRange(0.f, 2.f * PI);
        const FVector D = H.Radial(Angle);
        const FVector Side = H.N ^ D;
        const float Speed = R.FRandRange(.48f, 1.2f);
        const float Spread = R.FRandRange(.23f, 1.f);
        const float Size = R.FRandRange(.44f, 1.32f);
        const float Life = R.FRandRange(.47f, 1.f) * (bLeaf ? .76f : bSuit ? .23f :
            bMetal ? .33f : .49f);
        const float Spin = Angle + H.Age * (I % 2 ? 23.f : -17.f);
        if (H.Age >= Life) continue;
        const float Fade = 1.f - FMath::SmoothStep(.42f * Life, Life, H.Age);
        const float T = H.Age + .012f;
        const float Drag = bLeaf ? 4.f : bMetal ? 1.1f : 1.65f;
        const float Travel = T / (1.f + Drag * T);
        const float Lateral = bMetal ? 790.f : bSuit ? 270.f : bWood ? 395.f : 345.f;
        const float Lift = bSoil ? 380.f : bSuit ? 105.f : 235.f;
        const FVector Launch = (D * (Spread * Lateral) + H.N * (Lift * (1.22f - .68f * Spread))
            + H.Drift * (bSoil ? 218.f : 105.f)) * Speed;
        const FVector Gravity(0., 0., bLeaf ? -196. : bSuit ? -140. : -980.);
        const FVector Offset = Launch * Travel + Gravity * (.5f * T * T);
        if ((Offset | H.N) < 0.) continue;
        const FVector P = H.P + Offset;
        const FVector Velocity = (Launch / FMath::Square(1.f + Drag * T) + Gravity * T).GetSafeNormal();
        const bool bHot = bMetal || bSuit || (!bLeaf && !bSoil && !bWood && I < 4);
        const float Width = Size * Fade * (bMetal ? .86f : bWood ? 1.f : bSoil ? 3.25f : bLeaf ? 3.f : 2.1f);
        const float Length = Size * Fade * (bMetal ? 24.f : bWood ? 15.f : bSuit ? 12.f : 8.f);
        const FVector Axis = bHot ? Velocity :
            (D * FMath::Cos(Spin) + H.N * FMath::Sin(Spin)).GetSafeNormal();
        const FVector W = Side * Width;
        const FVector Tail = P - Axis * Length * .65;
        const FVector Tip = P + Axis * Length * .35;
        Out.Blade(Tail, Tip, W, Dark, Bright);
        if (!bHot)
        {
            const FVector Ridge = (Axis ^ Side) * Width * (bLeaf ? .24 : .68);
            Out.Blade(Tail, Tip, Ridge, Dark, I % 3 ? Bright : Dark);
        }
        if (bHot && H.Age < Life * .66f)
        {
            Light.Blade(P - Axis * Length * .34, Tip, W * .72, FColor(Dark.R, Dark.G, Dark.B, 0),
                FColor(Bright.R, Bright.G, Bright.B, uint8(193.f * Fade)));
        }
    }
}
} // namespace RiverImpactFX

struct FRiverImpactState
{
    TArray<RiverImpactFX::FContact> Active;
    TArray<RiverImpactFX::FMark> Marks;
    RiverImpactFX::FStream Damage, Spray, Glow, Mist;
    int32 Serial = 0;
    float MarkClock = 0.f;
    bool bDirty = false;
};

URiverImpacts::URiverImpacts()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.bAllowTickOnDedicatedServer = false;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}

void URiverImpacts::BeginPlay()
{
    Super::BeginPlay();
    if (!FApp::CanEverRender() || GetWorld()->GetNetMode() == NM_DedicatedServer) return;

    auto* Color = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/RiverFX/M_Chips.M_Chips"));
    auto* Mist = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/RiverFX/M_Mist.M_Mist"));
    auto* Sparks = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/RiverFX/M_Sparks.M_Sparks"));
    if (!Color || !Mist || !Sparks)
    {
        UE_LOG(LogRiverImpacts, Warning, TEXT("RiverFX missing material chips=%s mist=%s sparks=%s"),
            *GetNameSafe(Color), *GetNameSafe(Mist), *GetNameSafe(Sparks));
        return;
    }
    State = MakeShared<FRiverImpactState>();
    Batch = NewObject<UProceduralMeshComponent>(GetOwner(), NAME_None, RF_Transient);
    Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Batch->SetGenerateOverlapEvents(false);
    Batch->SetCanEverAffectNavigation(false);
    Batch->SetCastShadow(false);
    Batch->SetVisibleInRayTracing(false);
    Batch->SetReceivesDecals(false);
    // World coordinates, independent of the shooter's movement and respawns.
    Batch->SetAbsolute(true, true, true);
    Batch->SetWorldTransform(FTransform::Identity);
    Batch->SetMaterial(0, Color);
    Batch->SetMaterial(1, Color);
    Batch->SetMaterial(2, Sparks);
    Batch->SetMaterial(3, Mist);
    Batch->RegisterComponent();
}

void URiverImpacts::Burst(FVector Point, FVector Normal, ERiverSurface Surface)
{
    using namespace RiverImpactFX;
    if (Surface == ESurface::Air || Surface > ESurface::Foliage ||
        Point.ContainsNaN() || Normal.ContainsNaN() || !Normal.Normalize()) return;
    static const bool bCheck = FParse::Param(FCommandLine::Get(), TEXT("RiverCheck"));
    static uint32 Logged = 0;
    const uint32 Bit = 1u << uint8(Surface);
    const bool bLog = bCheck && !(Logged & Bit);
    if (bLog)
    {
        Logged |= Bit;
        UE_LOG(LogRiverImpacts, Display, TEXT("CONTACT surface=%s render=%d point=%s"),
            *StaticEnum<ERiverSurface>()->GetNameStringByValue(int64(Surface)), State.IsValid(), *Point.ToCompactString());
    }
    if (!State || !Batch) return;
    if (State->Active.Num() >= MaxBursts) State->Active.RemoveAt(0, 1, EAllowShrinking::No);
    FContact& H = State->Active.AddDefaulted_GetRef();
    H.P = Point;
    H.Type = Surface;
    H.Seed = int32(GetTypeHash(Point) ^ uint32(++State->Serial));
    H.Life = Surface == ESurface::Water ? 1.44f : Surface == ESurface::Foliage ? .76f :
        Surface == ESurface::Flesh ? .23f : Surface == ESurface::Metal ? .33f : .49f;
    H.Orient(Normal);

    if (Surface != ESurface::Water && Surface != ESurface::Foliage && Surface != ESurface::Flesh)
    {
        FMark M;
        const bool bPlaced = M.Project(H, *GetWorld(), GetOwner());
        if (bPlaced)
        {
            if (State->Marks.Num() >= MaxMarks) State->Marks.RemoveAt(0, 1, EAllowShrinking::No);
            State->Marks.Add(M);
            State->bDirty = true;
        }
        if (bLog)
        {
            UE_LOG(LogRiverImpacts, Display, TEXT("SCAR supported=%d marks=%d material=%s placed=%d skin=%d component=%s"),
                int32(M.Supported), State->Marks.Num(), *GetNameSafe(Batch->GetMaterial(0)),
                int32(bPlaced), int32(M.bSkin), *GetNameSafe(M.Support.Get()));
        }
    }
    const FVector Travel = (Point - GetOwner()->GetActorLocation()).GetSafeNormal();
    H.Drift = FVector::VectorPlaneProject(Travel, H.N);
    SetComponentTickEnabled(true);
}

void URiverImpacts::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (!State || !Batch) return;
    FRiverImpactState& S = *State;
    S.Spray.Reset();
    S.Glow.Reset();
    S.Mist.Reset();
    FRotator View = FRotator::ZeroRotator;
    if (!S.Active.IsEmpty())
    {
        FVector Eye;
        if (auto* PC = GetWorld()->GetFirstPlayerController()) PC->GetPlayerViewPoint(Eye, View);
    }
    const FQuat Camera = View.Quaternion();
    for (int32 I = S.Active.Num() - 1; I >= 0; --I)
    {
        auto& H = S.Active[I];
        RiverImpactFX::DrawBurst(H, S.Spray, S.Glow, S.Mist,
            Camera.GetRightVector(), Camera.GetUpVector());
        H.Age += DeltaTime;
        if (H.Age >= H.Life) S.Active.RemoveAt(I, 1, EAllowShrinking::No);
    }
    S.Spray.Flush(*Batch, 1, 1152);
    S.Glow.Flush(*Batch, 2, 192);
    S.Mist.Flush(*Batch, 3, 3072);

    // Re-upload stationary damage only on contact, expiry or during erosion.
    S.MarkClock += DeltaTime;
    for (int32 I = S.Marks.Num() - 1; I >= 0; --I)
    {
        auto& M = S.Marks[I];
        M.Age += DeltaTime;
        if (M.Age >= M.Life || !M.Support.IsValid() || !M.Support->IsRegistered() ||
            !M.Support->IsVisible() || M.Support->bHiddenInGame ||
            !M.Frame.Equals(M.Support->GetComponentTransform(), .001))
        {
            S.Marks.RemoveAt(I, 1, EAllowShrinking::No);
            S.bDirty = true;
        }
        else if (M.Age >= .68f * M.Life && S.MarkClock >= .08f) S.bDirty = true;
    }
    if (S.bDirty)
    {
        S.Damage.Reset();
        for (const auto& M : S.Marks) M.Draw(S.Damage);
        S.Damage.Flush(*Batch, 0, RiverImpactFX::MaxMarks * 32);
        S.MarkClock = 0.f;
        S.bDirty = false;
    }
    if (S.Marks.IsEmpty() && S.Active.IsEmpty() && !S.Spray.bShown && !S.Glow.bShown && !S.Mist.bShown)
    {
        SetComponentTickEnabled(false);
    }
}

void URiverImpacts::EndPlay(const EEndPlayReason::Type Reason)
{
    if (IsValid(Batch)) Batch->DestroyComponent();
    Batch = nullptr;
    State.Reset();
    Super::EndPlay(Reason);
}
