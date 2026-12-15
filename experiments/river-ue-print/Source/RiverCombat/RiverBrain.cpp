#include "RiverBrain.h"
#include "RiverGame.h"

#include "AIController.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"

namespace RiverRoutes
{
    constexpr int32 Step = 50;
    constexpr int32 Width = 127;
    constexpr int32 Height = 119;
    constexpr int32 Count = Width * Height;
    constexpr int32 Offset[] = { 1, -1, Width, -Width };
    constexpr int32 Crossing[] = { -400, -2300, 1500, -400 };
    constexpr uint8 Supported = 16;

    bool InChannel(FVector P)
    {
        return FMath::Abs(P.X) < 500 && FMath::Abs(P.Y + 400) > 80
            && FMath::Abs(P.Y + 2300) > 100 && FMath::Abs(P.Y - 1500) > 100;
    }

    // Pawn movement collision, excluding transient bodies even when a spawn
    // is occupied for the entire warmup.
    FCollisionResponseParams WalkResponse()
    {
        FCollisionResponseParams Response;
        Response.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
        return Response;
    }

    bool Visible(UWorld& World, ARiverFighter& Self, ARiverFighter& Other, FVector Eye, FVector Point)
    {
        FHitResult Hit;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(RiverSight), false, &Self);
        return !World.LineTraceSingleByChannel(Hit, Eye, Point, ECC_Visibility, Query)
            || Hit.GetActor() == &Other;
    }
}

bool URiverRouteGrid::ClearStep(FVector A, FVector B) const
{
    // Lift the capsule off the floor, including the small deck seams.
    const FVector Lift(0, 0, 6);
    return !GetWorld()->SweepTestByChannel(A + Lift, B + Lift, FQuat::Identity, ECC_Pawn,
        FCollisionShape::MakeCapsule(32.f, 88.f), FCollisionQueryParams::DefaultQueryParam,
        RiverRoutes::WalkResponse());
}

bool URiverRouteGrid::Prepare()
{
    using namespace RiverRoutes;
    if (Cursor == Count || LastBuildTime == GetWorld()->GetTimeSeconds())
        return Cursor == Count;
    LastBuildTime = GetWorld()->GetTimeSeconds();
    if (Cursor == 0)
    {
        Centers.SetNumZeroed(Count);
        Links.SetNumZeroed(Count);
        Queue.Reserve(Count);
        Parent.SetNumUninitialized(Count);
    }

    const int32 Stop = FMath::Min(Cursor + 256, Count);
    const FCollisionShape Body = FCollisionShape::MakeCapsule(32.f, 88.f);
    const FCollisionResponseParams Response = WalkResponse();
    for (; Cursor < Stop; ++Cursor)
    {
        const FVector Top((Cursor % Width) * Step - 3150, (Cursor / Width) * Step - 3350, 172);
        if (InChannel(Top)) continue;
        FHitResult Ground;
        if (!GetWorld()->SweepSingleByChannel(Ground, Top, Top - FVector(0, 0, 212),
            FQuat::Identity, ECC_Pawn, Body, FCollisionQueryParams::DefaultQueryParam, Response)
            || Ground.bStartPenetrating || Ground.ImpactNormal.Z < 0.71 || Ground.Location.Z > 132)
            continue;

        Centers[Cursor] = Ground.Location;
        Links[Cursor] = Supported;
        // Left and previous row only. Connect both directions after a full
        // sweep so even a thin fence between two valid cells blocks the edge.
        for (int32 D : {1, 3})
        {
            const int32 N = Cursor + Offset[D];
            if (N < 0 || (D == 1 && Cursor % Width == 0) || !Links[N]) continue;
            if (FMath::Abs(Centers[N].Z - Centers[Cursor].Z) <= 35 && ClearStep(Centers[N], Centers[Cursor]))
            {
                Links[Cursor] |= 1 << D;
                Links[N] |= 1 << (D ^ 1);
            }
        }
    }
    if (Cursor == Count)
    {
        int32 Connected = 0;
        for (uint8 Mask : Links) if (Mask & 15) ++Connected;
        UE_LOG(LogTemp, Log, TEXT("RiverBrain: walk graph ready, %d connected cells"), Connected);
    }
    return Cursor == Count;
}

int32 URiverRouteGrid::Nearest(FVector Position) const
{
    int32 Best = INDEX_NONE;
    double BestSq = TNumericLimits<double>::Max();
    for (int32 I = 0; I < Links.Num(); ++I)
    {
        if (!(Links[I] & 15)) continue;
        const double Sq = FVector::DistSquared2D(Position, Centers[I]);
        if (Sq < BestSq)
        {
            Best = I;
            BestSq = Sq;
        }
    }
    return Best;
}

void URiverRouteGrid::FindRoute(FVector Start, FVector Goal, TArray<FVector>& Out)
{
    using namespace RiverRoutes;
    Out.Reset();
    const int32 From = Nearest(Start);
    const int32 To = Nearest(Goal);
    if (From == INDEX_NONE || To == INDEX_NONE) return;

    // Uniform edge lengths. Keep the closest reachable cell when a patrol
    // point or a remembered position lies in an isolated pocket.
    Queue.Reset();
    FMemory::Memset(Parent.GetData(), 0xff, Count * sizeof(int32));
    Parent[From] = From;
    Queue.Add(From);
    int32 Best = From;
    for (int32 Head = 0; Head < Queue.Num(); ++Head)
    {
        const int32 Here = Queue[Head];
        if (FVector::DistSquared2D(Centers[Here], Goal) < FVector::DistSquared2D(Centers[Best], Goal))
            Best = Here;
        if (Here == To) break;
        for (int32 D = 0; D < 4; ++D)
        {
            if (!(Links[Here] & (1 << D))) continue;
            const int32 N = Here + Offset[D];
            if (Parent[N] != INDEX_NONE) continue;
            Parent[N] = Here;
            Queue.Add(N);
        }
    }
    // Stored backwards so the next waypoint is at the end.
    for (int32 I = Best; I != From; I = Parent[I])
        Out.Add(Centers[I]);
    Out.Add(Centers[From]);
}

URiverBrain::URiverBrain()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

void URiverBrain::BeginPlay()
{
    Super::BeginPlay();
    ARiverFighter* Bot = Cast<ARiverFighter>(GetOwner());
    if (!Bot || !Bot->HasAuthority())
    {
        SetComponentTickEnabled(false);
        return;
    }
    // Controller -> brain -> movement -> fighter. AAIController normally
    // zeros pitch when it has no pawn focus. Apply our view after that tick.
    Bot->GetCharacterMovement()->AddTickPrerequisiteComponent(this);
}

void URiverBrain::ResetRound(ARiverFighter& Bot, int32 Round)
{
    ActiveRound = Round;
    Contact.Reset();
    Route.Reset();
    View = Bot.GetActorRotation();
    ProgressPoint = Bot.GetActorLocation();
    Clock = SeenTime = Memory = LegTime = StallTime = EscapeTime = 0.f;
    Leg = Recoveries = 0;
    ChangeSide = 0.65f + 0.11f * (Bot.Seat % 4);
    StrafeSign = ((Bot.Seat + Round) & 1) ? -1.f : 1.f;
}

FVector URiverBrain::PatrolPoint(int32 Seat) const
{
    // Each side sends two across the bridge and one to each ford. Cycle
    // assignments across rounds. Search both spawns even with no contacts.
    const int32 Trip = Leg / 3;
    const int32 Lane = (Seat / 2 + ActiveRound - 1 + Trip) & 3;
    const int32 Side = ((Seat & 1) ? -1 : 1) * ((Trip & 1) ? -1 : 1);
    if (Leg % 3 == 2)
        return Side > 0 ? FVector(2450, -2950, 88) : FVector(-2450, 2150, 88);
    // Visit the near entrance first to prevent an equally short path
    // crossing the wrong ford and walking the length of the far bank.
    return FVector(Side * (Leg % 3 == 0 ? -990 : 990), RiverRoutes::Crossing[Lane], 88);
}

FVector URiverBrain::Navigate(ARiverFighter& Bot, URiverRouteGrid& Grid, float DeltaTime)
{
    const FVector Here = Bot.GetActorLocation();
    LegTime += DeltaTime;
    if (EscapeTime > 0.f)
    {
        EscapeTime -= DeltaTime;
        ProgressPoint = Here;
        return Escape;
    }

    if (Memory > 0.f)
    {
        Memory -= DeltaTime;
        if (Memory <= 0.f || FVector::Dist2D(Here, LastSeen) < 95)
        {
            Memory = 0.f;
            Route.Reset();
        }
    }
    if (Memory <= 0.f && (LegTime > 21.f || FVector::Dist2D(Here, PatrolPoint(Bot.Seat)) < 120))
    {
        ++Leg;
        LegTime = 0.f;
        Route.Reset();
    }
    const FVector Goal = Memory > 0.f ? LastSeen : PatrolPoint(Bot.Seat);
    if (Route.IsEmpty()) Grid.FindRoute(Here, Goal, Route);

    // String-pull a short part of the path, retaining a capsule clearance
    // check from the actual position after steering around another player.
    while (!Route.IsEmpty() && FVector::Dist2D(Here, Route.Last()) < 42)
        Route.Pop(EAllowShrinking::No);
    for (int32 I = FMath::Max(0, Route.Num() - 8); I < Route.Num() - 1; ++I)
    {
        if (RiverRoutes::InChannel((Here + Route[I]) * 0.5) || !Grid.ClearStep(Here, Route[I])) continue;
        Route.SetNum(I + 1, EAllowShrinking::No);
        break;
    }
    const FVector Heading = ((Route.IsEmpty() ? Goal : Route.Last()) - Here).GetSafeNormal2D();

    StallTime += DeltaTime;
    if (FVector::Dist2D(Here, ProgressPoint) > 75)
    {
        ProgressPoint = Here;
        StallTime = 0.f;
        Recoveries = 0;
    }
    if (StallTime > 0.72f)
    {
        StallTime = 0.f;
        Route.Reset();
        ++Recoveries;
        FVector Side = FVector(-Heading.Y, Heading.X, 0) * StrafeSign;
        StrafeSign *= -1;
        if (!Grid.ClearStep(Here, Here + Side * 105)) Side = -Side;
        Escape = Grid.ClearStep(Here, Here + Side * 90) ? Side : -Heading;
        EscapeTime = 0.28f;
        if (Recoveries >= 3)
        {
            ++Leg;
            LegTime = Memory = 0.f;
            Recoveries = 0;
            UE_LOG(LogTemp, Verbose, TEXT("RiverBrain: seat %d changing route near %s"),
                Bot.Seat, *Here.ToCompactString());
        }
        return Escape;
    }
    return Heading;
}

void URiverBrain::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    ARiverFighter* Bot = Cast<ARiverFighter>(GetOwner());
    if (!Bot || !Bot->HasAuthority()) return;

    AAIController* AI = Bot->bBot ? Cast<AAIController>(Bot->GetController()) : nullptr;
    if (Driver.Get() != AI)
    {
        if (Driver.IsValid()) RemoveTickPrerequisiteActor(Driver.Get());
        Driver = AI;
        if (AI) AddTickPrerequisiteActor(AI);
        ActiveRound = INDEX_NONE;
    }
    if (!AI || Bot->Seat < 0) return;
    UWorld* World = GetWorld();
    ARiverState* State = World->GetGameState<ARiverState>();
    URiverRouteGrid* Grid = World->GetSubsystem<URiverRouteGrid>();
    const bool bReady = Grid && Grid->Prepare();
    if (!State || State->Phase != ERiverPhase::Live || !Bot->IsAlive() || !bReady)
    {
        if (ActiveRound != INDEX_NONE)
        {
            Contact.Reset();
            Route.Reset();
            ActiveRound = INDEX_NONE;
        }
        Bot->SetFire(false);
        Bot->ConsumeMovementInputVector();
        if (Bot->GetCharacterMovement()->IsMovingOnGround())
            Bot->GetCharacterMovement()->StopMovementImmediately();
        return;
    }
    if (ActiveRound != State->Round) ResetRound(*Bot, State->Round);
    Clock += DeltaTime;
    const FVector Here = Bot->GetActorLocation();
    const FVector Eye = Here + FVector(0, 0, 72);
    FVector Avoid = FVector::ZeroVector;
    FVector Aim = FVector::ZeroVector;
    ARiverFighter* Target = nullptr;
    double Best = 2500;
    for (TActorIterator<ARiverFighter> It(World); It; ++It)
    {
        ARiverFighter* Other = *It;
        if (Other == Bot || !Other->IsAlive() || Other->Seat < 0) continue;
        const FVector Delta = Other->GetActorLocation() - Here;
        const double Distance = Delta.Size2D();
        if (Distance < 155 && FMath::Abs(Delta.Z) < 145)
        {
            const FVector Away = Distance > 1 ? -Delta.GetSafeNormal2D()
                : FVector(0, Bot->Seat < Other->Seat ? 1 : -1, 0);
            const double Pressure = (155 - Distance) / 95;
            Avoid += (Away + FVector(-Away.Y, Away.X, 0) * 0.65) * Pressure;
        }
        if ((Bot->Seat & 1) == (Other->Seat & 1) || Distance > 2300) continue;
        const double Score = Distance * (Other == Contact.Get() ? 0.68 : 1.0);
        if (Score >= Best) continue;
        FVector Point = Other->GetActorLocation() + FVector(0, 0, 20);
        if (!RiverRoutes::Visible(*World, *Bot, *Other, Eye, Point))
        {
            Point.Z += 34;
            if (!RiverRoutes::Visible(*World, *Bot, *Other, Eye, Point)) continue;
        }
        Best = Score;
        Target = Other;
        Aim = Point;
    }

    if (Contact.Get() != Target || !Target)
    {
        SeenTime = 0.f;
        Contact = Target;
    }
    FVector Move = FVector::ZeroVector;
    FRotator Desired = View;
    if (Target)
    {
        SeenTime += DeltaTime;
        Memory = 3.5f;
        LastSeen = Target->GetActorLocation();
        Route.Reset();
        ProgressPoint = Here;
        StallTime = EscapeTime = 0.f;
        const FVector Forward = (LastSeen - Here).GetSafeNormal2D();
        const FVector Side(-Forward.Y, Forward.X, 0);
        const double Distance = FVector::Dist2D(LastSeen, Here);
        if (Clock >= ChangeSide)
        {
            ChangeSide = Clock + 0.85f + 0.1f * (Bot->Seat % 5);
            StrafeSign *= -1;
        }
        Move = Side * StrafeSign * 0.52 + Forward * FMath::Clamp((Distance - 1050) / 1250, -0.35, 0.65);
        if (!Grid->ClearStep(Here, Here + Move * 145))
        {
            Move = -Side * StrafeSign * 0.44;
            if (!Grid->ClearStep(Here, Here + Move * 145)) Move = FVector::ZeroVector;
        }
        Desired = (Aim - Eye).Rotation();
        const float Rhythm = Clock * 5.1f + Bot->Seat * 1.37f;
        Desired.Yaw += 0.83f * FMath::Sin(Rhythm);
        Desired.Pitch += 0.48f * FMath::Cos(Rhythm * 0.7f);
    }
    else
    {
        Move = Navigate(*Bot, *Grid, DeltaTime);
        if (!Move.IsNearlyZero()) Desired = Move.Rotation();
    }

    const FVector Steering = (Move + Avoid).GetClampedToMaxSize(1.0);
    if (!Steering.IsNearlyZero())
    {
        const FVector Ahead = Here + Steering * 80;
        if (!RiverRoutes::InChannel(Ahead) || RiverRoutes::InChannel(Here))
            Bot->AddMovementInput(Steering.GetSafeNormal2D(), static_cast<float>(Steering.Size2D()));
        else if (!Target)
            Bot->AddMovementInput(Move, 0.7f);
    }

    View = FMath::RInterpConstantTo(View, Desired, DeltaTime, 205.f).GetNormalized();
    AI->SetControlRotation(View);
    Bot->FaceRotation(View, DeltaTime);
    Bot->AimPitch = static_cast<float>(View.Pitch);

    const float Reaction = 0.50f + 0.045f * ((Bot->Seat + ActiveRound) % 5);
    const float Period = 1.24f + 0.07f * (Bot->Seat % 5);
    bool bFire = Target && SeenTime >= Reaction && Bot->Ammo > 0 && Bot->ReloadLeft <= 0.f
        && FMath::Fmod(SeenTime - Reaction, Period) < 0.49f
        && View.Equals(Desired, 1.4);
    if (bFire)
    {
        // Check the actual view ray too. Damage and the definitive trace
        // always belong to ARiverFighter on the server.
        bFire = RiverRoutes::Visible(*World, *Bot, *Target, Eye,
            Eye + View.Vector() * FVector::Distance(Aim, Eye));
    }
    Bot->SetFire(bFire);
    if (Bot->ReloadLeft <= 0.f && (Bot->Ammo <= 0 || (!Target && Memory <= 0.f && Bot->Ammo < 12)))
        Bot->TryReload();
}
