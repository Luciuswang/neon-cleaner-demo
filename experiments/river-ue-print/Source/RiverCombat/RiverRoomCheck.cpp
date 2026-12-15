#include "RiverRoomCheck.h"

#if !UE_BUILD_SHIPPING
#include "RiverGame.h"
#include "RiverRooms.h"
#include "AIController.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GenericPlatform/GenericPlatformFile.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

DEFINE_LOG_CATEGORY_STATIC(LogRiverRoomCheck, Log, All);

// A process owns one local player. Keep the test step across both kinds of travel,
// but never carry a world, controller or pawn pointer across a tick.
struct FRiverRoomProbe
{
    static void StartCrowd(ARiverController* PC) { PC->ServerRequestStart(); }

    enum class EStep
    {
        Boot, Discover, Hosting, Joining, WaitVisitor, Choose, Switch, ReturnTeam,
        WaitStart, Match, Leaving, Refill, Done
    };

    const bool bHost = FParse::Param(FCommandLine::Get(), TEXT("RiverRoomHost"));
    EStep Step = EStep::Boot;
    double Since = FPlatformTime::Seconds();
    FString ExpectedAddress;
    int32 HostLook = INDEX_NONE;
    int32 GuestLook = INDEX_NONE;
    int32 GuestSeat = INDEX_NONE;

    void Enter(EStep Next, const TCHAR* Event)
    {
        Step = Next;
        Since = FPlatformTime::Seconds();
        UE_LOG(LogRiverRoomCheck, Display, TEXT("ROOM %s %s"), bHost ? TEXT("host") : TEXT("guest"), Event);
    }

    void Finish(const TCHAR* Failure = nullptr)
    {
        if (Failure)
        {
            UE_LOG(LogRiverRoomCheck, Error, TEXT("ROOM FAIL step=%d reason=%s"), int32(Step), Failure);
        }
        else
        {
            Enter(EStep::Done, TEXT("PASS"));
        }
        Step = EStep::Done;
        FPlatformMisc::RequestExit(false);
    }

    void Run(ARiverController* PC)
    {
        if (Step == EStep::Done) return;
        const double Age = FPlatformTime::Seconds() - Since;
        if (Step == EStep::Discover && Age >= 10.)
            return Finish(TEXT("Nearby did not report the expected loopback host within 10 seconds"));
        if (Age > 240.) return Finish(TEXT("step timeout"));
        UWorld* World = PC->GetWorld();
        auto* Rooms = Cast<URiverRooms>(World->GetGameInstance());
        if (!Rooms) return Finish(TEXT("wrong game instance"));
        const auto Mode = World->GetNetMode();
        if (Step == EStep::Hosting && (Mode != NM_ListenServer || !World->GetNetDriver())) return;
        if (Step == EStep::Joining && Mode != NM_Client)
        {
            if (Age > 2. && !Rooms->IsConnecting()) Finish(TEXT("join cancelled or failed"));
            return;
        }
        if (Step == EStep::Leaving && Mode != NM_Standalone) return;
        const auto* State = World->GetGameState<ARiverState>();
        if (!State) return;
        const bool bWaiting = State->Phase == ERiverPhase::Waiting;
        if (Step == EStep::Joining && (!bWaiting || State->AvailableAppearances() <= HostLook)) return;
        if (Step < EStep::WaitStart && !bWaiting) return Finish(TEXT("premature start"));
        auto* Local = Cast<ARiverFighter>(PC->GetPawn());
        if (!Local || Local->GetController() != PC || Local->bBot || Local->Seat < 0 ||
            (Mode == NM_Client && PC->AcknowledgedPawn != Local)) return;

        ARiverFighter* Seats[8] = {};
        int32 Mask = 0, People = 0, AI = 0;
        for (TActorIterator<ARiverFighter> It(World); It; ++It)
        {
            const int32 Id = It->Seat;
            if (Id < 0 || Id >= 8 || Seats[Id])
            {
                // The pawn and seat channels need not arrive in the same frame.
                if (Mode != NM_Client) Finish(TEXT("invalid or duplicate seat"));
                return;
            }
            Seats[Id] = *It;
            Mask |= 1 << Id;
            if (!It->bBot) People |= 1 << Id;
            if (Cast<AAIController>(It->GetController())) AI |= 1 << Id;
        }
        if (!Seats[0] || Seats[0]->bBot || Local->Seat >= 8 || Seats[Local->Seat] != Local) return;
        if (bWaiting && Mode != NM_Client && (People != Mask || AI)) return Finish(TEXT("bots in lobby"));

        if (Step == EStep::Boot || Step == EStep::Discover || Step == EStep::Leaving)
        {
            if (Mode != NM_Standalone || !bWaiting || Mask != 1 || People != 1)
                return Finish(TEXT("expected standalone waiting lobby"));
            if (Step == EStep::Discover)
            {
                const TArray<FString> Nearby = Rooms->Nearby();
                const int32 Index = Nearby.IndexOfByKey(ExpectedAddress);
                if (Index == INDEX_NONE) return;
                UE_LOG(LogRiverRoomCheck, Display, TEXT("ROOM guest DISCOVERY address=%s matched=1"), *Nearby[Index]);
                Enter(EStep::Joining, TEXT("STANDALONE Join"));
                Rooms->Join(Nearby[Index]);
                return;
            }
            if (Age < .5 || Rooms->IsConnecting()) return;
            if (Step == EStep::Leaving)
            {
                Enter(EStep::Done, TEXT("RETURNED"));
                return Finish();
            }
            const int32 Count = State->AvailableAppearances();
            if (Count >= 2)
            {
                HostLook = 1;
                GuestLook = 0;
            }
            else if (Count || !FParse::Param(FCommandLine::Get(), TEXT("RiverRoomAllowNoRoster")))
                return Finish(TEXT("need at least two appearances"));
            if (bHost)
            {
                Enter(EStep::Hosting, TEXT("STANDALONE Host"));
                if (!Rooms->Host()) return Finish(TEXT("Host rejected"));
            }
            else
            {
                int32 Port = 0;
                if (!FParse::Value(FCommandLine::Get(), TEXT("RiverRoomPort="), Port) || Port < 1024 || Port > 65535)
                    return Finish(TEXT("bad loopback port"));
                ExpectedAddress = FString::Printf(TEXT("127.0.0.1:%d"), Port);
                if (FParse::Param(FCommandLine::Get(), TEXT("RiverRoomDiscover")))
                {
                    Enter(EStep::Discover, TEXT("DISCOVERY waiting"));
                    return;
                }
                Enter(EStep::Joining, TEXT("STANDALONE Join"));
                Rooms->Join(ExpectedAddress);
            }
            return;
        }

        if (Mode != (bHost ? NM_ListenServer : NM_Client)) return Finish(TEXT("unexpected disconnect"));
        if (bHost && Local->Seat != 0) return Finish(TEXT("host displaced"));
        if (Step == EStep::Hosting)
        {
            if (Mask != 1 || People != 1) return Finish(TEXT("unexpected occupied seat"));
            // Never send the visitor to an unrelated listener if UE fell back to another port.
            int32 Port = 0;
            if (!FParse::Value(FCommandLine::Get(), TEXT("port="), Port) ||
                !Rooms->LocalAddress().EndsWith(FString::Printf(TEXT(":%d"), Port)))
                return Finish(TEXT("unexpected listen port"));
            if (HostLook >= 0) PC->ServerSelectAppearance(HostLook, State->AvailableAppearances());
            if (Local->Appearance != HostLook) return Finish(TEXT("host selection failed"));
            Enter(EStep::WaitVisitor, TEXT("READY waiting=1 people=1 bots=0"));
            return;
        }

        if (Step == EStep::Refill)
        {
            if (Mask == 255 && People == 1 && AI == 254 && Seats[GuestSeat]->Appearance == GuestLook)
            {
                Enter(EStep::Done, TEXT("REFILL people=1 bots=7"));
                Finish();
            }
            return;
        }
        if (Step == EStep::Match || (Step == EStep::WaitStart && !bWaiting))
        {
            if (Mask != 255 || People != (1 | (1 << GuestSeat)) || (bHost && AI != (255 ^ People))) return;
            if (Seats[0]->Appearance != HostLook || Seats[GuestSeat]->Appearance != GuestLook ||
                (!bHost && Local->Seat != GuestSeat)) return Finish(TEXT("selection or seat changed at start"));
            if (State->Phase != ERiverPhase::Live || State->Round != 1) return;
            if (!bHost && State->Seconds > 74.f) return;
            UE_LOG(LogRiverRoomCheck, Display, TEXT("ROOM LOOKS host=%d guest=%d"),
                Seats[0]->Appearance, Seats[GuestSeat]->Appearance);
            Enter(bHost ? EStep::Refill : EStep::Leaving, TEXT("LIVE seats=8 people=2 bots=6"));
            if (!bHost) Rooms->Leave();
            return;
        }

        if (People != Mask || Seats[0]->Appearance != HostLook) return;
        int32 Visitor = INDEX_NONE;
        for (int32 Id = 1; Id < 8; ++Id)
        {
            if (!Seats[Id]) continue;
            if (Visitor != INDEX_NONE) return;
            Visitor = Id;
        }
        if (Visitor < 1 || (!bHost && Local->Seat != Visitor)) return;
        const bool bEast = (Visitor & 1) != 0;
        const int32 Look = Seats[Visitor]->Appearance;
        if (Step == EStep::WaitVisitor && bEast)
        {
            Enter(EStep::Switch, TEXT("JOINED waiting=1 people=2 bots=0"));
        }
        else if (Step == EStep::Joining && bEast)
        {
            GuestSeat = Visitor;
            // Force a real appearance change even if the initial draw was already zero.
            Enter(EStep::Choose, TEXT("JOINED waiting=1 people=2 bots=0"));
            if (HostLook >= 0) PC->ServerSelectAppearance(HostLook, State->AvailableAppearances());
        }
        else if (Step == EStep::Choose && Look == HostLook)
        {
            // Same ordered reliable channel. A successful switch while still waiting
            // proves that the preceding unauthorized start reached the server.
            Enter(EStep::Switch, TEXT("REQUEST_START_AS_VISITOR"));
            PC->ServerRequestStart();
            PC->ServerSwitchTeam();
        }
        else if (Step == EStep::Switch && !bEast)
        {
            if (Look != HostLook) return Finish(TEXT("appearance lost on team switch"));
            Enter(EStep::ReturnTeam, TEXT("SWITCHED startDenied=1 hostSeat=0"));
            if (!bHost && GuestLook >= 0) PC->ServerSelectAppearance(GuestLook, State->AvailableAppearances());
        }
        else if (!bHost && Step == EStep::ReturnTeam && !bEast && Look == GuestLook && Age >= .75)
        {
            // Switching back acknowledges that the visitor saw the new side and
            // chosen appearance. The host cannot start on a timer alone.
            Enter(EStep::WaitStart, TEXT("SWITCH_BACK"));
            PC->ServerSwitchTeam();
        }
        else if (bHost && Step == EStep::ReturnTeam && bEast && Look == GuestLook)
        {
            GuestSeat = Visitor;
            Enter(EStep::Match, TEXT("MANUAL_START"));
            PC->ServerRequestStart();
        }
    }
};

// Separate process-local state for the full-room sweep. The launcher signals
// start after all eight waiting snapshots, then releases guests before the host.
struct FRiverCrowdProbe
{
    enum class EStage { Boot, Connecting, Waiting, Starting, Passed, Done };
    const bool bHost = FParse::Param(FCommandLine::Get(), TEXT("RiverCrowdHost"));
    const TCHAR* Role = bHost ? TEXT("host") : TEXT("guest");
    EStage Stage = EStage::Boot;
    FString Sync;
    double Since = FPlatformTime::Seconds();
    double FullSince = -1.;
    int32 Seat = INDEX_NONE;
    int32 Port = 0;

    bool Signalled(const TCHAR* Suffix) const
    {
        return IPlatformFile::GetPlatformPhysical().FileExists(*(Sync + Suffix));
    }

    void Stop(const TCHAR* Failure = nullptr)
    {
        if (Failure)
        {
            UE_LOG(LogRiverRoomCheck, Error, TEXT("CROWD FAIL role=%s stage=%d reason=%s"), Role, int32(Stage), Failure);
        }
        Stage = EStage::Done;
        FPlatformMisc::RequestExit(false);
    }

    void Run(ARiverController* PC)
    {
        if (Stage == EStage::Done) return;
        const double Now = FPlatformTime::Seconds();
        const double Age = Now - Since;
        if (Age > 180.) return Stop(TEXT("stage timeout"));
        if (Stage == EStage::Passed)
        {
            if (Sync.IsEmpty() ? Age >= (bHost ? 6. : 2.) : Signalled(bHost ? TEXT(".host") : TEXT(".guests")))
                Stop();
            return;
        }
        UWorld* World = PC->GetWorld();
        auto* Rooms = Cast<URiverRooms>(World->GetGameInstance());
        if (!Rooms) return Stop(TEXT("wrong game instance"));
        const auto Mode = World->GetNetMode();
        const auto* State = World->GetGameState<ARiverState>();
        auto* Local = Cast<ARiverFighter>(PC->GetPawn());
        if (Stage == EStage::Connecting && Mode != (bHost ? NM_ListenServer : NM_Client))
        {
            if (Age > 3. && !Rooms->IsConnecting()) Stop(TEXT("connection failed"));
            return;
        }
        if (!State || !Local || Local->GetController() != PC || Local->bBot || Local->Seat < 0 ||
            (Mode == NM_Client && PC->AcknowledgedPawn != Local))
        {
            if (Stage >= EStage::Waiting) Stop(TEXT("lost local player"));
            return;
        }
        const bool bWaiting = State->Phase == ERiverPhase::Waiting;
        if (Stage == EStage::Boot)
        {
            if (Mode != NM_Standalone || !bWaiting || Local->Seat != 0) return Stop(TEXT("expected solo lobby"));
            if (Age < .25 || Rooms->IsConnecting()) return;
            const TCHAR* Cmd = FCommandLine::Get();
            FParse::Value(Cmd, TEXT("RiverCrowdSync="), Sync);
            if (!FParse::Value(Cmd, bHost ? TEXT("port=") : TEXT("RiverRoomPort="), Port))
                Port = bHost ? 7777 : 0;
            if (Port < 1024 || Port > 65535) return Stop(TEXT("bad port"));
            Stage = EStage::Connecting;
            Since = Now;
            if (bHost)
            {
                if (!Rooms->Host()) return Stop(TEXT("Host rejected"));
            }
            else Rooms->Join(FString::Printf(TEXT("127.0.0.1:%d"), Port));
            return;
        }
        if (Mode != (bHost ? NM_ListenServer : NM_Client)) return Stop(TEXT("disconnected"));
        if (Stage == EStage::Connecting)
        {
            if (!bWaiting || !World->GetNetDriver()) return;
            Seat = Local->Seat;
            if (Seat >= 8 || (Seat == 0) != bHost) return Stop(TEXT("invalid role or seat"));
            if (bHost && !Rooms->LocalAddress().EndsWith(FString::Printf(TEXT(":%d"), Port)))
                return Stop(TEXT("unexpected listen port"));
            Stage = EStage::Waiting;
            Since = Now;
            UE_LOG(LogRiverRoomCheck, Display, TEXT("CROWD %s READY seat=%d"), Role, Seat);
        }
        if (Local->Seat != Seat) return Stop(TEXT("local seat changed"));
        int32 Mask = 0;
        bool bValid = true;
        for (TActorIterator<ARiverFighter> It(World); It; ++It)
        {
            const int32 Id = It->Seat;
            if (Id < 0 || Id >= 8 || (Mask & (1 << Id)) || It->bBot ||
                (bHost && (!Cast<ARiverController>(It->GetController()) || It->GetController()->GetPawn() != *It)))
            {
                bValid = false;
                break;
            }
            Mask |= 1 << Id;
        }
        if (!bValid || Mask != 255)
        {
            // On a client the initial fighter properties can arrive across frames.
            if (FullSince >= 0. || !bWaiting || (bHost && !bValid)) Stop(TEXT("invalid human roster"));
            return;
        }
        if (bWaiting)
        {
            if (FullSince < 0.)
            {
                FullSince = Now;
                UE_LOG(LogRiverRoomCheck, Display, TEXT("CROWD %s WAITING seat=%d mask=255 humans=8 bots=0"), Role, Seat);
            }
            if (bHost && Stage == EStage::Waiting && Now - FullSince >= 2. &&
                (Sync.IsEmpty() || Signalled(TEXT(".start"))))
            {
                Stage = EStage::Starting;
                Since = Now;
                UE_LOG(LogRiverRoomCheck, Display, TEXT("CROWD host START stableMs=%d"), int32((Now - FullSince) * 1000.));
                FRiverRoomProbe::StartCrowd(PC);
            }
            return;
        }
        if (FullSince < 0. || (bHost && Stage != EStage::Starting)) return Stop(TEXT("premature start"));
        if (State->Phase == ERiverPhase::Warmup) return;
        if (State->Phase != ERiverPhase::Live || State->Round != 1) return Stop(TEXT("missed first live round"));
        Stage = EStage::Passed;
        Since = Now;
        UE_LOG(LogRiverRoomCheck, Display, TEXT("CROWD %s PASS LIVE seat=%d mask=255 humans=8 bots=0"), Role, Seat);
    }
};

void RiverRoomCheck::Tick(ARiverController* PC)
{
    static const bool Enabled = FParse::Param(FCommandLine::Get(), TEXT("RiverRoomHost")) !=
        FParse::Param(FCommandLine::Get(), TEXT("RiverRoomGuest"));
    static const bool Crowd = FParse::Param(FCommandLine::Get(), TEXT("RiverCrowdHost")) !=
        FParse::Param(FCommandLine::Get(), TEXT("RiverCrowdGuest"));
    if ((!Enabled && !Crowd) || !PC || !PC->IsLocalController() || !PC->GetWorld() ||
        PC->GetWorld()->WorldType != EWorldType::Game) return;
    if (Crowd && !Enabled)
    {
        static FRiverCrowdProbe FullRoom;
        FullRoom.Run(PC);
        return;
    }
    static FRiverRoomProbe Probe;
    Probe.Run(PC);
}
#endif
