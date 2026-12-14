#include "RiverGame.h"

#include "AIController.h"
#include "Camera/CameraComponent.h"
#include "CollisionShape.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameSession.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Net/UnrealNetwork.h"
#include "RiverBrain.h"
#include "RiverImpacts.h"
#include "RiverLook.h"
#include "RiverRoster.h"

DEFINE_LOG_CATEGORY_STATIC(LogRiverMatch, Log, All);

namespace
{
    constexpr int32 SeatCount = 8;
    constexpr int32 WinScore = 5;
    constexpr int32 MaxShield = 25;
    constexpr int32 FullAmmo = 30;
    constexpr double ShotInterval = 0.105;

    // Only the server's primary local player owns the room, regardless of join order.
    bool IsRoomHost(const ARiverController* PC)
    {
        if (!IsValid(PC) || !PC->HasAuthority() || !PC->IsLocalController()) return false;
        const UGameInstance* Instance = PC->GetGameInstance();
        return Instance && PC->GetLocalPlayer() && PC->GetLocalPlayer() == Instance->GetFirstGamePlayer();
    }

    // Interleaved west/east pairs. Face the original first route point.
    constexpr double Opening[SeatCount][4] = {
        {-2700,  2000, -1200,  2200}, {2400, -2900, 1200, -3000},
        {-2380,  1860, -1400,  2400}, {2700, -2700, 1400, -3200},
        {-2590,  2330, -1000,  2400}, {2600, -3200, 1000, -3200},
        {-2240,  2170, -1200,  2000}, {2200, -2600, 1200, -2800}
    };

    FTransform OpeningTransform(int32 Index)
    {
        const double* Row = Opening[Index];
        const FVector Center(Row[0], Row[1], 94.);
        return FTransform((FVector(Row[2], Row[3], Center.Z) - Center).Rotation(), Center);
    }

    FRotator GameView(FRotator Rotation)
    {
        if (Rotation.ContainsNaN()) return FRotator::ZeroRotator;
        Rotation.Normalize();
        Rotation.Pitch = FMath::Clamp(Rotation.Pitch, -85.94, 85.94);
        Rotation.Roll = 0.;
        return Rotation;
    }
}

ARiverState::ARiverState()
{
    // The replicated state creates the same four movement blockers on every peer.
    // Map x=[-3200,3200], y=[-3400,2600]. A 32 cm capsule needs another 8 cm
    // inset to match the original 40 cm clearance. Leave visibility traces alone.
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("RiverBounds")));
    auto AddWall = [this](FName WallName, FVector Center, FVector Extent)
    {
        UBoxComponent* Wall = CreateDefaultSubobject<UBoxComponent>(WallName);
        Wall->SetupAttachment(GetRootComponent());
        Wall->InitBoxExtent(Extent);
        Wall->SetRelativeLocation(Center);
        Wall->SetCanEverAffectNavigation(false);
        Wall->SetGenerateOverlapEvents(false);
        Wall->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Wall->SetCollisionObjectType(ECC_WorldStatic);
        Wall->SetCollisionResponseToAllChannels(ECR_Ignore);
        Wall->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
        Wall->CanCharacterStepUpOn = ECB_No;
    };
    AddWall(TEXT("MinX"), FVector(-3292, -400, 0), FVector(100, 3200, 10000));
    AddWall(TEXT("MaxX"), FVector( 3292, -400, 0), FVector(100, 3200, 10000));
    AddWall(TEXT("MinY"), FVector(0, -3492, 0), FVector(3400, 100, 10000));
    AddWall(TEXT("MaxY"), FVector(0,  2692, 0), FVector(3400, 100, 10000));
}

int32 ARiverState::AvailableAppearances() const
{
    return FMath::Min(RosterSize, RiverRoster::Count());
}

void ARiverState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ARiverState, RosterSize);
    DOREPLIFETIME(ARiverState, Round);
    DOREPLIFETIME(ARiverState, West);
    DOREPLIFETIME(ARiverState, East);
    DOREPLIFETIME(ARiverState, Winner);
    DOREPLIFETIME(ARiverState, Seconds);
    DOREPLIFETIME(ARiverState, Phase);
}

ARiverMode::ARiverMode()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = true;
    PlayerControllerClass = ARiverController::StaticClass();
    DefaultPawnClass = nullptr;
    GameStateClass = ARiverState::StaticClass();
    HUDClass = ARiverHUD::StaticClass();
}

void ARiverMode::InitGameState()
{
    Super::InitGameState();
    RosterRandom.Initialize(static_cast<int32>(FPlatformTime::Cycles()));
    GetGameState<ARiverState>()->RosterSize = RiverRoster::Count();
    UE_LOG(LogRiverMatch, Log, TEXT("Local roster choices=%d"), RiverRoster::Count());
    const TCHAR* Cmd = FCommandLine::Get();
    const bool bAutoProbe = FParse::Param(Cmd, TEXT("RiverCheck")) || FParse::Param(Cmd, TEXT("RiverFeedback"));
    if (!bAutoProbe || FParse::Param(Cmd, TEXT("RiverReady")))
    {
        SetPhase(ERiverPhase::Waiting, 0.f);
    }
}

void ARiverMode::PreLogin(const FString& Options, const FString& Address,
    const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage)
{
    Super::PreLogin(Options, Address, UniqueId, ErrorMessage);
    if (!ErrorMessage.IsEmpty()) return;
    // Remote connections can only take one of the seven visitor seats.
    for (int32 Index = 1; Index < SeatCount; ++Index)
    {
        if (Humans[Index].IsExplicitlyNull()) return;
    }
    ErrorMessage = TEXT("Riverfall match full");
}

int32 ARiverMode::PickAppearance(int32 Index)
{
    const int32 Count = RiverRoster::Count();
    if (!Count) return INDEX_NONE;
    if (Index == 0) return 0;

    // Draw without replacement among the least used looks, including lobby choices.
    // The seat retains its draw across rounds and human / bot handoffs.
    int32 Uses[RiverRoster::MaxSlots] = {};
    for (const ARiverFighter* Other : Fighters)
    {
        if (IsValid(Other) && Other->Appearance >= 0 && Other->Appearance < Count)
            ++Uses[Other->Appearance];
    }
    TArray<int32, TInlineAllocator<RiverRoster::MaxSlots>> Choices;
    int32 Minimum = SeatCount;
    for (int32 Id = 0; Id < Count; ++Id)
    {
        if (Uses[Id] < Minimum)
        {
            Minimum = Uses[Id];
            Choices.Reset();
        }
        if (Uses[Id] == Minimum) Choices.Add(Id);
    }
    return Choices[RosterRandom.RandRange(0, Choices.Num() - 1)];
}

bool ARiverMode::CreateSeat(int32 Index)
{
    if (IsValid(Fighters[Index])) return true;
    const FTransform Start = OpeningTransform(Index);
    ARiverFighter* Fighter = GetWorld()->SpawnActorDeferred<ARiverFighter>(
        ARiverFighter::StaticClass(), Start, nullptr, nullptr,
        ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
    if (!Fighter)
    {
        UE_LOG(LogRiverMatch, Error, TEXT("Cannot create seat %d"), Index);
        return false;
    }
    Fighter->Seat = Index;
    Fighter->Appearance = PickAppearance(Index);
    Fighters[Index] = Fighter;
    Fighter->FinishSpawning(Start);
    Fighter->SyncMovement();

    // Report blocked starts without silently sliding a seat away from its map coordinates.
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RiverStart), false, Fighter);
    const FVector Center = Start.GetLocation();
    const bool bBlocked = GetWorld()->OverlapBlockingTestByChannel(Center, FQuat::Identity,
        ECC_Pawn, FCollisionShape::MakeCapsule(32.f, 88.f), Query);
    FHitResult FloorHit;
    const bool bFloor = GetWorld()->LineTraceSingleByChannel(FloorHit, Center,
        Center - FVector(0, 0, 200), ECC_Pawn, Query);
    UE_LOG(LogRiverMatch, Log, TEXT("Seat=%d spawn=%s blocked=%d floor=%d groundZ=%.1f"),
        Index, *Center.ToString(), bBlocked, bFloor, FloorHit.ImpactPoint.Z);
    return true;
}

void ARiverMode::StartFirstMatch()
{
    if (bStarted || !IsRoomHost(Cast<ARiverController>(Humans[0].Get()))) return;
    for (int32 Index = 0; Index < SeatCount; ++Index)
    {
        if (!CreateSeat(Index)) return;
    }
    for (ARiverFighter* Fighter : Fighters) FillBot(Fighter);
    bStarted = true;
    BeginRound(true);
}

void ARiverMode::FillBot(ARiverFighter* Fighter)
{
    if (Fighter->GetController()) return;
    Fighter->ClearControls();
    Fighter->bBot = true;
    Fighter->SpawnDefaultController();
    if (AAIController* AI = Cast<AAIController>(Fighter->GetController()))
    {
        AI->bSetControlRotationFromPawnOrientation = false;
        AI->SetControlRotation(FRotator(Fighter->AimPitch, Fighter->GetActorRotation().Yaw, 0.));
        UE_LOG(LogRiverMatch, Log, TEXT("Seat=%d bot HP=%d"), Fighter->Seat, Fighter->HP);
    }
    else
    {
        UE_LOG(LogRiverMatch, Error, TEXT("No AI controller for seat %d"), Fighter->Seat);
    }
    Fighter->SyncMovement();
    Fighter->ForceNetUpdate();
}

void ARiverMode::HandleStartingNewPlayer_Implementation(APlayerController* NewPlayer)
{
    RestartPlayer(NewPlayer);
}

int32 ARiverMode::FindSeat(const ARiverController* PC) const
{
    if (IsRoomHost(PC))
        return Humans[0].IsExplicitlyNull() || Humans[0].Get() == PC ? 0 : INDEX_NONE;

    // Count the host reservation even if the primary player has not spawned yet.
    int32 Counts[2] = {1, 0};
    int32 Free[2] = {INDEX_NONE, INDEX_NONE};
    for (int32 Index = 1; Index < SeatCount; ++Index)
    {
        if (Humans[Index].Get() == PC) return Index;
        const int32 Team = Index % 2;
        if (!Humans[Index].IsExplicitlyNull()) ++Counts[Team];
        else if (Free[Team] < 0) Free[Team] = Index;
    }
    const int32 Preferred = Counts[0] <= Counts[1] ? 0 : 1;
    return Free[Preferred] >= 0 ? Free[Preferred] : Free[1 - Preferred];
}

void ARiverMode::RestartPlayer(AController* NewPlayer)
{
    ARiverController* PC = Cast<ARiverController>(NewPlayer);
    if (!IsValid(PC) || PC->GetPawn()) return;
    // While waiting, empty seats have no actor, controller, collision or visual.
    if (Fighters.IsEmpty()) Fighters.SetNum(SeatCount);

    const int32 Index = FindSeat(PC);
    if (Index < 0)
    {
        // Two connections may have passed PreLogin before either was seated.
        if (GameSession) GameSession->KickPlayer(PC, FText::FromString(TEXT("Riverfall match full")));
        return;
    }

    if (!CreateSeat(Index)) return;
    ARiverFighter* Fighter = Fighters[Index];
    if (Fighter->Seat != Index || Cast<APlayerController>(Fighter->GetController())) return;
    if (AAIController* AI = Cast<AAIController>(Fighter->GetController()))
    {
        AI->UnPossess();
        AI->Destroy();
    }
    Fighter->ClearControls();
    Fighter->bBot = false;
    PC->Possess(Fighter);
    if (PC->GetPawn() != Fighter || Fighter->GetController() != PC)
    {
        Humans[Index].Reset();
        UE_LOG(LogRiverMatch, Error, TEXT("Possession failed for seat %d"), Index);
        if (bStarted) FillBot(Fighter);
        else
        {
            Fighters[Index] = nullptr;
            Fighter->Destroy();
        }
        return;
    }
    Humans[Index] = PC;
    const FRotator View(Fighter->AimPitch, Fighter->GetActorRotation().Yaw, 0.);
    PC->SetControlRotation(View);
    if (!PC->IsLocalController()) PC->ClientSeatView(Index, View);
    Fighter->SyncMovement();
    Fighter->ForceNetUpdate();
    UE_LOG(LogRiverMatch, Log, TEXT("Seat=%d human=%s HP=%d"), Index, *PC->GetName(), Fighter->HP);

    if (!bStarted && GetGameState<ARiverState>()->Phase != ERiverPhase::Waiting)
        StartFirstMatch();
}

void ARiverMode::Logout(AController* Exiting)
{
    for (int32 Index = 0; Index < Fighters.Num(); ++Index)
    {
        if (!Exiting || Humans[Index].Get(true) != Exiting) continue;
        Humans[Index].Reset();
        ARiverFighter* Fighter = Fighters[Index];
        if (IsValid(Fighter) && !GetWorld()->bIsTearingDown)
        {
            if (Exiting->GetPawn() == Fighter) Exiting->UnPossess();
            UE_LOG(LogRiverMatch, Log, TEXT("Seat=%d disconnected"), Index);
            if (bStarted) FillBot(Fighter);
            else
            {
                Fighters[Index] = nullptr;
                Fighter->Destroy();
            }
        }
        break;
    }
    Super::Logout(Exiting);
}

void ARiverMode::SetPhase(ERiverPhase Phase, float Duration, int32 Winner)
{
    ARiverState* State = GetGameState<ARiverState>();
    State->Phase = Phase;
    State->Seconds = Duration;
    State->Winner = Winner;
    State->ForceNetUpdate();
    for (ARiverFighter* Fighter : Fighters)
    {
        if (!IsValid(Fighter)) continue;
        if (Phase != ERiverPhase::Live)
        {
            Fighter->ClearControls();
            Fighter->bShieldDropAvailable = false;
            Fighter->Shield = 0;
            Fighter->ReloadLeft = 0.f;
        }
        Fighter->SyncMovement();
        Fighter->ForceNetUpdate();
    }
    UE_LOG(LogRiverMatch, Log, TEXT("Round=%d phase=%s seconds=%.1f west=%d east=%d winner=%d"),
        State->Round, *StaticEnum<ERiverPhase>()->GetNameStringByValue(static_cast<int64>(Phase)),
        Duration, State->West, State->East, Winner);
}

void ARiverMode::BeginRound(bool bNewMatch)
{
    ARiverState* State = GetGameState<ARiverState>();
    if (bNewMatch)
    {
        State->Round = 1;
        State->West = State->East = 0;
    }
    else ++State->Round;
    SetPhase(ERiverPhase::Warmup, bNewMatch ? 6.f : 3.f);
    for (ARiverFighter* Fighter : Fighters) Fighter->ResetForRound(bNewMatch);
}

void ARiverController::ServerSwitchTeam_Implementation()
{
    if (ARiverMode* Mode = GetWorld()->GetAuthGameMode<ARiverMode>())
        Mode->RequestSwitchTeam(this);
}

void ARiverMode::RequestSwitchTeam(ARiverController* Requester)
{
    const ARiverState* State = GetGameState<ARiverState>();
    if (bStarted || !State || State->Phase != ERiverPhase::Waiting || !IsValid(Requester)) return;
    ARiverFighter* Fighter = Cast<ARiverFighter>(Requester->GetPawn());
    if (!IsValid(Fighter) || Fighter->bBot || Fighter->GetController() != Requester) return;
    const int32 From = Fighter->Seat;
    if (From <= 0 || !Fighters.IsValidIndex(From) || Fighters[From] != Fighter ||
        Humans[From].Get() != Requester) return;

    // Move the existing pawn so possession, the preview and the chosen appearance survive.
    for (int32 To = (From % 2 == 0 ? 1 : 2); To < SeatCount; To += 2)
    {
        if (!Humans[To].IsExplicitlyNull() || IsValid(Fighters[To])) continue;
        Fighters[To] = Fighter;
        Humans[To] = Requester;
        Fighters[From] = nullptr;
        Humans[From].Reset();
        Fighter->Seat = To;
        Fighter->ResetForRound(false);
        if (!Requester->IsLocalController()) Requester->ClientSeatView(To, Requester->GetControlRotation());
        UE_LOG(LogRiverMatch, Log, TEXT("Visitor switched seat=%d to=%d"), From, To);
        return;
    }
}

void ARiverMode::RequestStart(ARiverController* Requester)
{
    if (!IsRoomHost(Requester) || Humans[0].Get() != Requester || !Fighters.IsValidIndex(0) ||
        !IsValid(Fighters[0]) || Requester->GetPawn() != Fighters[0].Get() ||
        Fighters[0]->GetController() != Requester || Fighters[0]->Seat != 0 || Fighters[0]->bBot) return;
    const ERiverPhase Phase = GetGameState<ARiverState>()->Phase;
    if (!bStarted && Phase == ERiverPhase::Waiting) StartFirstMatch();
    else if (bStarted && Phase == ERiverPhase::Finished) BeginRound(true);
}

void ARiverMode::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    ARiverState* State = GetGameState<ARiverState>();
    if (!bStarted || !State || State->Phase == ERiverPhase::Finished) return;

    State->Seconds = FMath::Max(0.f, State->Seconds - DeltaSeconds);
    if (State->Phase == ERiverPhase::Live)
    {
        CollectShields();
        CheckRound();
    }
    else if (State->Seconds <= 0.f)
    {
        if (State->Phase == ERiverPhase::Warmup) SetPhase(ERiverPhase::Live, 75.f);
        else if (State->West >= WinScore || State->East >= WinScore)
            SetPhase(ERiverPhase::Finished, 0.f, State->West >= WinScore ? 0 : 1);
        else BeginRound(false);
    }
}

void ARiverMode::CheckRound()
{
    ARiverState* State = GetGameState<ARiverState>();
    int32 Alive[2] = {};
    int32 Health[2] = {};
    for (const ARiverFighter* Fighter : Fighters)
    {
        if (!Fighter->IsAlive()) continue;
        const int32 Team = Fighter->Seat % 2;
        ++Alive[Team];
        Health[Team] += Fighter->HP;
    }
    if (Alive[0] && Alive[1] && State->Seconds > 0.f) return;
    const int32 Difference = Alive[0] == Alive[1] ? Health[0] - Health[1] : Alive[0] - Alive[1];
    if (Difference > 0) ++State->West;
    if (Difference < 0) ++State->East;
    UE_LOG(LogRiverMatch, Log, TEXT("Round=%d alive=%d/%d hp=%d/%d remaining=%.2f"),
        State->Round, Alive[0], Alive[1], Health[0], Health[1], State->Seconds);
    SetPhase(ERiverPhase::Result, 4.f, Difference == 0 ? -1 : (Difference > 0 ? 0 : 1));
}

void ARiverMode::CollectShields()
{
    // Each seat can be eliminated only once per round. Its frozen pawn anchors the drop.
    for (ARiverFighter* Drop : Fighters)
    {
        if (!Drop->bShieldDropAvailable) continue;
        ARiverFighter* Nearest = nullptr;
        double Best = 160. * 160.;
        for (ARiverFighter* Candidate : Fighters)
        {
            if (!Candidate->IsAlive() || Candidate->Shield >= MaxShield ||
                Candidate->Seat % 2 == Drop->Seat % 2) continue;
            const FVector Offset = Candidate->GetActorLocation() - Drop->GetActorLocation();
            const double Distance = Offset.SizeSquared2D();
            if (FMath::Abs(Offset.Z) > 250. || Distance > Best || (Nearest && Distance == Best)) continue;
            Best = Distance;
            Nearest = Candidate;
        }
        if (Nearest)
        {
            Nearest->Shield = MaxShield;
            Drop->bShieldDropAvailable = false;
            Nearest->ForceNetUpdate();
            Drop->ForceNetUpdate();
        }
    }
}

ARiverFighter::ARiverFighter()
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    bAlwaysRelevant = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(35.f);
    AutoPossessAI = EAutoPossessAI::Disabled;
    AIControllerClass = AAIController::StaticClass();
    bUseControllerRotationYaw = true;
    bUseControllerRotationPitch = false;
    BaseEyeHeight = 72.f;
    GetCapsuleComponent()->InitCapsuleSize(32.f, 88.f);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    UCharacterMovementComponent* Move = GetCharacterMovement();
    Move->bOrientRotationToMovement = false;
    Move->MaxWalkSpeed = 420.f;
    Move->JumpZVelocity = 510.f;
    Move->GravityScale = 1500.f / 980.f;
    Move->AirControl = 0.45f;

    Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
    Camera->SetupAttachment(GetCapsuleComponent());
    Camera->SetRelativeLocation(FVector(0, 0, 72));
    Camera->bUsePawnControlRotation = true;
    Camera->FieldOfView = 90.f;
    Look = CreateDefaultSubobject<URiverLook>(TEXT("Look"));
    Impacts = CreateDefaultSubobject<URiverImpacts>(TEXT("Impacts"));
    Brain = CreateDefaultSubobject<URiverBrain>(TEXT("Brain"));
}

void ARiverFighter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ARiverFighter, Seat);
    DOREPLIFETIME(ARiverFighter, Appearance);
    DOREPLIFETIME(ARiverFighter, HP);
    DOREPLIFETIME(ARiverFighter, Ammo);
    DOREPLIFETIME(ARiverFighter, Kills);
    DOREPLIFETIME(ARiverFighter, Shield);
    DOREPLIFETIME(ARiverFighter, ShotSerial);
    DOREPLIFETIME(ARiverFighter, bBot);
    DOREPLIFETIME(ARiverFighter, bShieldDropAvailable);
    DOREPLIFETIME(ARiverFighter, ReloadLeft);
    DOREPLIFETIME(ARiverFighter, AimPitch);
}

bool ARiverFighter::CanAct() const
{
    const ARiverState* State = GetWorld()->GetGameState<ARiverState>();
    return IsAlive() && Seat >= 0 && State && State->Phase == ERiverPhase::Live;
}

void ARiverFighter::ClearControls()
{
    bFiring = bSprinting = false;
    StopJumping();
    ConsumeMovementInputVector();
}

void ARiverFighter::SyncMovement()
{
    UCapsuleComponent* Capsule = GetCapsuleComponent();
    const auto Collision = IsAlive() ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
    if (Capsule->GetCollisionEnabled() != Collision) Capsule->SetCollisionEnabled(Collision);
    UCharacterMovementComponent* Move = GetCharacterMovement();
    Move->MaxWalkSpeed = bBot ? 420.f : (bSprinting ? 720.f : 460.f);
    if (!CanAct())
    {
        ClearControls();
        if (Move->MovementMode != MOVE_None)
        {
            Move->StopMovementImmediately();
            Move->DisableMovement();
        }
    }
    else if (Move->MovementMode == MOVE_None)
    {
        Move->SetMovementMode(MOVE_Walking);
    }
}

void ARiverFighter::ResetForRound(bool bNewMatch)
{
    ClearControls();
    HP = 100;
    Ammo = FullAmmo;
    AimPitch = 0.f;
    NextShotTime = 0.;
    LastHitTime = LastDamageTime = -100.f;
    if (bNewMatch) Kills = ShotSerial = 0;

    const FTransform Start = OpeningTransform(Seat);
    SetActorLocationAndRotation(Start.GetLocation(), Start.Rotator(), false, nullptr, ETeleportType::TeleportPhysics);
    SyncMovement();
    if (AController* Driver = GetController())
    {
        Driver->SetControlRotation(Start.Rotator());
        if (APlayerController* PC = Cast<APlayerController>(Driver))
        {
            // Autonomous proxies normally predict their own location.
            if (!PC->IsLocalController()) PC->ClientSetLocation(Start.GetLocation(), Start.Rotator());
        }
    }
    ForceNetUpdate();
}

void ARiverFighter::SetSprint(bool bPressed)
{
    bSprinting = bPressed && CanAct() && !bBot;
    GetCharacterMovement()->MaxWalkSpeed = bBot ? 420.f : (bSprinting ? 720.f : 460.f);
    if (!HasAuthority() && IsLocallyControlled()) ServerSprint(bSprinting);
}

void ARiverFighter::ServerSprint_Implementation(bool bPressed)
{
    if (!bBot && IsPlayerControlled()) SetSprint(bPressed);
}

void ARiverFighter::SetFire(bool bPressed)
{
    if (!HasAuthority())
    {
        if (IsLocallyControlled()) ServerFire(bPressed, GetControlRotation());
        return;
    }
    const bool bWasFiring = bFiring;
    bFiring = bPressed && CanAct() && GetController();
    // A press and release may arrive together between simulation ticks.
    if (bFiring && !bWasFiring)
    {
        NextShotTime = FMath::Max(NextShotTime, static_cast<double>(GetWorld()->GetTimeSeconds()));
        FireOnce();
    }
}

void ARiverFighter::ServerFire_Implementation(bool bPressed, FRotator View)
{
    if (bBot || !IsPlayerControlled()) return;
    if (bPressed)
    {
        if (!CanAct() || View.ContainsNaN()) return;
        // Subsequent directions arrive through CharacterMovement's packed view.
        GetController()->SetControlRotation(GameView(View));
    }
    SetFire(bPressed);
}

void ARiverFighter::TryReload()
{
    if (!HasAuthority())
    {
        if (IsLocallyControlled()) ServerReload();
        return;
    }
    if (CanAct() && Ammo < FullAmmo && ReloadLeft <= 0.f)
    {
        ReloadLeft = 2.25f;
        ForceNetUpdate();
    }
}

void ARiverFighter::ServerReload_Implementation()
{
    if (!bBot && IsPlayerControlled()) TryReload();
}

void ARiverFighter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    SyncMovement();
    if (!HasAuthority()) return;
    if (GetController() && IsAlive())
    {
        const FRotator View = GameView(GetControlRotation());
        AimPitch = static_cast<float>(View.Pitch);
        FaceRotation(View, DeltaSeconds);
    }
    if (!CanAct()) return;
    if (ReloadLeft > 0.f)
    {
        ReloadLeft = FMath::Max(0.f, ReloadLeft - DeltaSeconds);
        if (ReloadLeft == 0.f)
        {
            Ammo = FullAmmo;
            NextShotTime = GetWorld()->GetTimeSeconds();
        }
        return;
    }
    if (Ammo <= 0) TryReload();
    else if (bFiring && GetController()) FireOnce();
}

void ARiverFighter::FireOnce()
{
    const double Now = GetWorld()->GetTimeSeconds();
    if (Now < NextShotTime || Ammo <= 0 || ReloadLeft > 0.f) return;

    // Preserve the fractional remainder during continuous input. Never catch up a stalled frame in a burst.
    NextShotTime = (Now - NextShotTime < ShotInterval ? NextShotTime : Now) + ShotInterval;
    --Ammo;
    ++ShotSerial;
    const FVector Eye = GetActorLocation() + FVector(0, 0, 72);
    FVector End = Eye + GameView(GetControlRotation()).Vector() * 9000.;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RiverCast), false, this);
    FHitResult Hit;
    ARiverFighter* Target = nullptr;
    if (GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Query))
    {
        End = Hit.ImpactPoint;
        Target = Cast<ARiverFighter>(Hit.GetActor());
        if (Target && (!Target->IsAlive() || Target->Seat % 2 == Seat % 2)) Target = nullptr;
    }
    if (Target) Target->TakeHitFrom(this);

    // Presentation only, after the authoritative result. Never retrace on clients.
    FVector Normal = Hit.bBlockingHit ? FVector(Hit.ImpactNormal) : FVector::ZeroVector;
    const ARiverMode* Mode = GetWorld()->GetAuthGameMode<ARiverMode>();
    const ERiverSurface Surface = Mode ? Mode->ResolveImpact(Hit, Eye, End, Normal) : RiverSurface::Resolve(Hit);
    MulticastShot(FVector_NetQuantize(End), Target != nullptr, Surface, FVector_NetQuantizeNormal(Normal));
    ForceNetUpdate();
}

void ARiverFighter::MulticastShot_Implementation(FVector_NetQuantize End, bool bHitFighter,
    ERiverSurface Surface, FVector_NetQuantizeNormal Normal)
{
    if (Look) Look->OnShot(End, bHitFighter);
    if (Impacts && Surface != ERiverSurface::Air && (Surface != ERiverSurface::Flesh || bHitFighter))
        Impacts->Burst(End, Normal, Surface);
}

void ARiverFighter::TakeHitFrom(ARiverFighter* Source)
{
    if (!HasAuthority() || !CanAct() || !IsValid(Source) || !Source->CanAct() ||
        Source->GetWorld() != GetWorld() || Source->Seat % 2 == Seat % 2) return;

    const int32 Absorbed = FMath::Min(25, Shield);
    Shield -= Absorbed;
    HP = FMath::Max(0, HP - (25 - Absorbed));
    if (!bBot) ClientFeedback(true);
    if (!Source->bBot) Source->ClientFeedback(false);
    if (!IsAlive())
    {
        ++Source->Kills;
        ReloadLeft = 0.f;
        bShieldDropAvailable = true;
        SyncMovement();
        Source->ForceNetUpdate();
        UE_LOG(LogRiverMatch, Log, TEXT("Elimination seat=%d by=%d kills=%d"),
            Seat, Source->Seat, Source->Kills);
    }
    ForceNetUpdate();
}

void ARiverFighter::ClientFeedback_Implementation(bool bDamage)
{
    if (bDamage) LastDamageTime = GetWorld()->GetTimeSeconds();
    else LastHitTime = GetWorld()->GetTimeSeconds();
}
