#include "RiverGame.h"

#if WITH_EDITOR
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "InputKeyEventArgs.h"
#include "UnrealClient.h"
#include "Components/SkeletalMeshComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

DEFINE_LOG_CATEGORY_STATIC(LogRiverCheck, Log, All);
void TickRiverFeedbackCheck(UWorld*, ARiverState*, ARiverController*, ARiverFighter*);

// Only enabled by -RiverCheck in a headless game. The separate staged feedback
// reel repositions actors. Normal match/network probes leave bot decisions,
// spawn transforms, health and scores under game control.
void TickRiverVerification(UWorld* World, ELevelTick TickType, float DeltaSeconds)
{
    if (!World || World->WorldType != EWorldType::Game || TickType != LEVELTICK_All) return;
    ARiverState* Match = World->GetGameState<ARiverState>();
    auto* PC = Cast<ARiverController>(World->GetFirstPlayerController());
    auto* Local = PC ? Cast<ARiverFighter>(PC->GetPawn()) : nullptr;
    if (!Match || !Local || !PC->IsLocalController() || Local->Seat < 0) return;

    const TCHAR* Cmd = FCommandLine::Get();
    if (FParse::Param(Cmd,TEXT("RiverFeedback")))
    {
        TickRiverFeedbackCheck(World,Match,PC,Local);
        return;
    }
    static const bool Full = FParse::Param(Cmd,TEXT("RiverFull"));
    static const bool Remote = FParse::Param(Cmd,TEXT("RiverNetworkTest"));
    static FString FrameDir;
    static bool Init = false, SawPeer = false, Refilled = false, DidRestart = false;
    static int32 Previous = -1, PriorRound = 0, Frame = 0, PreviousHumans = 0;
    static float Clock = 0, Live = 0, NextSample = 0, PeerTime = 0, EndTime = 0;
    static FVector Initial;
    static double Top = 0, Travel = 0;
    static bool Fired = false, Reloading = false, Loaded = false, Spectated = false;
    static int32 Event = 0, MostShots = 0;
    if (!Init)
    {
        Init = true;
        FParse::Value(Cmd,TEXT("RiverFrames="),FrameDir);
        Initial = Local->GetActorLocation();
        UE_LOG(LogRiverCheck,Display,TEXT("BEGIN net=%d seat=%d pawn=%s hud=%s"),int32(World->GetNetMode()),
            Local->Seat,*Local->GetName(),*GetNameSafe(PC->GetHUD()));
    }
    Clock += DeltaSeconds;
    int32 Humans=0, Alive=0, N=0, Mask=0, Meshes=0;
    ARiverFighter* Players[8] = {};
    for (TActorIterator<ARiverFighter> It(World); It; ++It)
    {
        if (It->Seat < 0 || It->Seat >= 8) continue;
        Players[It->Seat]=*It;
        Mask |= 1 << It->Seat;
        ++N;
        Alive += It->IsAlive();
        Humans += !It->bBot;
        Meshes += It->GetMesh()->GetSkeletalMeshAsset()!=nullptr;
    }
    if (Humans >= 2) { SawPeer=true; PeerTime+=DeltaSeconds; }
    if (SawPeer && Humans==1 && Mask==255) Refilled=true;
    if (Match->Round != PriorRound || int32(Match->Phase) != Previous || PreviousHumans != Humans)
    {
        PreviousHumans = Humans;
        PriorRound = Match->Round;
        Previous = int32(Match->Phase);
        UE_LOG(LogRiverCheck,Display,TEXT("STATE t=%.2f round=%d phase=%d west=%d east=%d count=%d mask=%d people=%d alive=%d meshes=%d"),
            Clock,Match->Round,Previous,Match->West,Match->East,N,Mask,Humans,Alive,Meshes);
        if (!Remote && Match->Round==1 && Previous==0 && Mask==255)
        {
            int32 Open = 0;
            FCollisionQueryParams Q(SCENE_QUERY_STAT(RiverSpawnViews),false);
            for (auto* P:Players) Q.AddIgnoredActor(P);
            for (int32 A=0;A<8;A+=2) for(int32 B=1;B<8;B+=2)
            {
                const FVector Eye(0,0,72);
                Open+=!World->LineTraceTestByChannel(Players[A]->GetActorLocation()+Eye,
                    Players[B]->GetActorLocation()+Eye,ECC_Visibility,Q);
            }
            UE_LOG(LogRiverCheck,Display,TEXT("OPENING clear=%d pairs=16"),Open);
        }
    }
    if (Clock>=NextSample && (!Full || Clock<30 || Previous!=1 || Match->Seconds<5))
    {
        NextSample=Clock+(Clock<22?1.f:3.f);
        FString Positions;
        for(auto* P:Players) if(P)
        {
            FVector V=P->GetActorLocation();
            Positions+=FString::Printf(TEXT(" %d=(%.0f,%.0f,%.0f/%d/%d)"),P->Seat,V.X,V.Y,V.Z,P->HP,P->ShotSerial);
        }
        UE_LOG(LogRiverCheck,Display,TEXT("SAMPLE t=%.1f seats(x,y,z/health/serial)%s"),Clock,*Positions);
    }
    auto Key=[&](const FKey& K,bool Down)
    {
        PC->InputKey(FInputKeyEventArgs(nullptr,FInputDeviceId::CreateFromInternalId(0),K,
            Down?IE_Pressed:IE_Released,Down?1.f:0.f,false,FPlatformTime::Cycles64()));
    };
    static int32 StartEvent=0;
    if(Match->Phase==ERiverPhase::Waiting && Local->Seat==0 && StartEvent==0 &&
        (Remote?PeerTime>2.f:Clock>2.f)) {Key(EKeys::Enter,true);StartEvent++;}
    else if(StartEvent==1) {Key(EKeys::Enter,false);StartEvent++;}
    const bool InPlay=Match->Phase==ERiverPhase::Live;
    static bool Rotated=false;
    static double YawBefore=0;
    if (InPlay && (!Remote || PeerTime>0.f))
    {
        Live+=DeltaSeconds;
        if (Event==0 && Live>.20f) {Key(EKeys::W,true); Event++;}
        if (Event==1 && Live>.55f) {Key(EKeys::LeftMouseButton,true); Key(EKeys::SpaceBar,true);Event++;}
        if (Event==2 && Live>.77f) {Key(EKeys::SpaceBar,false); Event++;}
        if (Event==3 && Live>1.32f) {Key(EKeys::LeftMouseButton,false); Event++;}
        if (Event==4 && Live>1.63f) {Key(EKeys::R,true); Event++;}
        if (Event==5 && Live>1.82f) {Key(EKeys::R,false);Event++;}
        if (Event==6 && Live>2.98f)
        {
            YawBefore=PC->GetControlRotation().Yaw;
            PC->InputKey(FInputKeyEventArgs(nullptr,FInputDeviceId::CreateFromInternalId(0),EKeys::MouseX,
                -242.f,DeltaSeconds,1,FPlatformTime::Cycles64()));
            Event++;
        }
        if (Event==7 && Live>3.16f)
        {
            const double Turn=FMath::FindDeltaAngleDegrees(YawBefore,PC->GetControlRotation().Yaw);
            Rotated=FMath::Abs(Turn)>5.;
            UE_LOG(LogRiverCheck,Display,TEXT("INPUT yawChange=%.1f"),Turn);
            Event++;
        }
        if (Event==8 && Live>4.5f) {Key(EKeys::Tab,true);Event++;}
        if (Event==9 && Live>5.15f) {Key(EKeys::Tab,false);Event++;}
        if (Event==10 && Live>5.53f) {Key(EKeys::W,false);Event++;}
        if (Live<5.f)
        {
            Top=FMath::Max(Top,Local->GetActorLocation().Z-Initial.Z);
            Travel=FMath::Max(Travel,FVector::Dist2D(Local->GetActorLocation(),Initial));
            MostShots=FMath::Max(MostShots,Local->ShotSerial);
            Fired|=Local->Ammo<29;
            Reloading|=Local->ReloadLeft>0;
            Loaded|=Reloading && Local->ReloadLeft<=0 && Local->Ammo==30;
        }
        if (!Local->IsAlive() && Cast<ARiverFighter>(PC->GetViewTarget()) && PC->GetViewTarget()!=Local) Spectated=true;
    }
    if (!FrameDir.IsEmpty())
    {
        static constexpr float Times[] = {1.7f,6.f,8.95f,10.8f,12.85f,14.f,17.f,22.f};
        if (Frame<UE_ARRAY_COUNT(Times) && Clock>=Times[Frame] && !FScreenshotRequest::IsScreenshotRequested())
        {
            const FString Path=FPaths::Combine(FrameDir,FString::Printf(TEXT("play-%02d.png"),Frame));
            FScreenshotRequest::RequestScreenshot(Path,false,false,false);
            ++Frame;
        }
    }
    if (Full && Match->Phase==ERiverPhase::Finished)
    {
        EndTime+=DeltaSeconds;
        if (!DidRestart && EndTime>0.25f) {Key(EKeys::Enter,true);DidRestart=true;}
    }
    bool Done=Full ? (DidRestart && Match->Round==1 && Previous==0) || Clock>845.f : Clock>26.f;
    if (Remote) Done = (World->GetNetMode()==NM_Client ? (Live>6.f) : (Refilled || PeerTime>25.f)) || Clock>105.f;
    if(Done)
    {
        UE_LOG(LogRiverCheck,Display,TEXT("END seat=%d t=%.2f count=%d mask=%d people=%d travel=%.1f rise=%.1f fired=%d shots=%d reloading=%d loaded=%d spectate=%d restart=%d peer=%d refill=%d mouse=%d frames=%d"),
            Local->Seat,Clock,N,Mask,Humans,Travel,Top,Fired,MostShots,Reloading,Loaded,Spectated,DidRestart,SawPeer,Refilled,Rotated,Frame);
        FPlatformMisc::RequestExit(false);
    }
}
#endif
