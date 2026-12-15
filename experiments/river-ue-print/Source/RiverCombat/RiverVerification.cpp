#include "RiverGame.h"

#if WITH_EDITOR || (PLATFORM_WINDOWS && UE_BUILD_DEVELOPMENT)
#include "RiverRoster.h"
#include "RiverStyle.h"
#include "RiverBrain.h"
#include "Materials/MaterialInterface.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Engine/SkeletalMesh.h"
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
#include "ProceduralMeshComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogRiverCheck, Log, All);
void TickRiverFeedbackCheck(UWorld*, ARiverState*, ARiverController*, ARiverFighter*);

// Read back live slots independently of the switch traversal. A missing binding,
// the wrong costume's MI, or a default replaced by a persistent override must fail.
struct FRiverStyleProbe
{
    static bool Verify(UWorld* World, ARiverFighter* Local, bool bPrint, int32 Seats)
    {
        const auto* Style = World->GetSubsystem<URiverStyleSubsystem>();
        if (!Style || !Style->bReady) return false;
        const bool bSurfaceOnly = FParse::Param(FCommandLine::Get(), TEXT("RiverSurfaceOnly"));
        const bool bLayer = IsValid(Style->Layer);
        const bool bGrade = bLayer && Style->Layer->bEnabled;
        int32 Errors = 0, Static = 0, Instanced = 0, Procedural = 0;
        int32 Bodies = 0, Arms = 0, Props = 0, Fighters = 0;
        int32 Defaults = 0, Overrides = 0;
        bool bCreek = false, bVillage = false;
        if (Style->bMappingError || Style->IsPrint() != bPrint || (bSurfaceOnly && bLayer)
            || (bLayer && bGrade != bPrint)) ++Errors;

        for (TActorIterator<AActor> It(World); It; ++It)
        {
            auto* Fighter = Cast<ARiverFighter>(*It);
            const bool bFirstPerson = Fighter && Fighter == Local && Seats > 1;
            bool bBody = false, bHeld = false, bSleeves = false, bViewProp = false;
            TInlineComponentArray<UMeshComponent*> Parts;
            It->GetComponents(Parts);
            for (auto* Mesh : Parts)
            {
                if (!IsValid(Mesh)) continue;
                const auto* Tracked = Style->Slots.Find(Mesh);
                auto* Skel = Fighter ? Cast<USkeletalMeshComponent>(Mesh) : nullptr;
                const auto* Asset = Skel ? Skel->GetSkeletalMeshAsset() : nullptr;
                const bool bIsBody = Fighter && Mesh == Fighter->GetMesh();
                const bool bIsProp = Asset && Asset->GetFName() == TEXT("SKM_Rifle");
                const int32 Count = Mesh->GetNumMaterials();
                if (Skel && (!Asset || !Count || Skel->bRenderCustomDepth)) ++Errors;
                if (Tracked && Tracked->Num() != Count) ++Errors;
                for (int32 I = 0; I < Count; ++I)
                {
                    const auto* Actual = Mesh->GetMaterial(I);
                    const auto* Slot = Tracked && Tracked->IsValidIndex(I) ? &(*Tracked)[I] : nullptr;
                    const auto* Pair = Slot ? Slot->Pair : nullptr;
                    const FString Path = GetPathNameSafe(Actual);
                    if (!Pair)
                    {
                        if (Skel || Style->ByPath.Contains(Path))
                        {
                            if (++Errors <= 6) UE_LOG(LogRiverCheck, Error,
                                TEXT("PRINT unbound mesh=%s slot=%d actual=%s"), *Mesh->GetPathName(), I, *Path);
                        }
                        continue;
                    }
                    const auto* Override = Mesh->OverrideMaterials.IsValidIndex(I) ? Mesh->OverrideMaterials[I].Get() : nullptr;
                    const TCHAR* Expected = bPrint ? Pair->Print : Pair->Original;
                    const bool bOverride = bPrint || Slot->bOriginalOverride;
                    if (Path != Expected || (bOverride ? (!Override || Override != Actual) : Override != nullptr))
                    {
                        if (++Errors <= 6) UE_LOG(LogRiverCheck, Error,
                            TEXT("PRINT wrong slot mesh=%s slot=%d expected=%s actual=%s override=%d wantOverride=%d"),
                            *Mesh->GetPathName(), I, Expected, *Path, Override != nullptr, bOverride);
                    }
                    if (Override) ++Overrides;
                    else ++Defaults;
                    if (Skel)
                    {
                        // Use the skeletal asset as a second source of truth, including
                        // identically named MI_P01 etc. under different roster folders.
                        const auto* Source = Asset && Asset->GetMaterials().IsValidIndex(I)
                            ? Asset->GetMaterials()[I].MaterialInterface.Get() : nullptr;
                        if (!Source || Source->GetPathName() != Pair->Original || Slot->bOriginalOverride) ++Errors;
                        if (bIsBody) { ++Bodies; bBody = Asset == RiverRoster::Mesh(Fighter->Appearance); }
                        else if (bIsProp)
                        {
                            ++Props;
                            if (Skel->bOnlyOwnerSee) bViewProp = true;
                            else bHeld = true;
                        }
                        else
                        {
                            ++Arms;
                            bSleeves = Asset && Skel->bOnlyOwnerSee &&
                                Asset->GetName() == FString::Printf(TEXT("SK_V%02d"), Fighter->Appearance + 1);
                        }
                    }
                    else if (Mesh->IsA<UProceduralMeshComponent>())
                    {
                        ++Procedural;
                        bCreek |= It->ActorHasTag(TEXT("AW_LiveCreek"));
                        bVillage |= It->ActorHasTag(TEXT("AV_VillageFinish"));
                    }
                    else if (Mesh->IsA<UInstancedStaticMeshComponent>()) ++Instanced;
                    else if (Mesh->IsA<UStaticMeshComponent>()) ++Static;
                }
            }
            if (Fighter)
            {
                ++Fighters;
                if (!Fighter->IsAlive() || !bBody || !bHeld || (bFirstPerson && (!bSleeves || !bViewProp)))
                {
                    ++Errors;
                    UE_LOG(LogRiverCheck, Error, TEXT("PRINT missing parts seat=%d body=%d held=%d sleeves=%d viewProp=%d"),
                        Fighter->Seat, bBody, bHeld, bSleeves, bViewProp);
                }
            }
        }
        if (Fighters != Seats || !Static || !Instanced || !Procedural || !bCreek || !bVillage ||
            !Bodies || !Props || (Seats > 1 && !Arms)) ++Errors;
        UE_LOG(LogRiverCheck, Display, TEXT("PRINT surfaces expected=%d seats=%d static=%d ism=%d procedural=%d creek=%d village=%d body=%d arms=%d prop=%d defaults=%d overrides=%d grade=%d errors=%d"),
            bPrint, Fighters, Static, Instanced, Procedural, bCreek, bVillage, Bodies, Arms, Props, Defaults, Overrides, bGrade, Errors);
        return Errors == 0;
    }
};

// Only enabled by -RiverCheck in a headless game. The staged feedback reel
// and wardrobe light study reposition actors. Normal match/network probes leave bot decisions,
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
    // Drive the real lobby input path, then verify the selected mesh survives the countdown.
    if (World->GetNetMode() == NM_Standalone && FParse::Param(Cmd,TEXT("RenderOffscreen"))
        && !FrameDir.IsEmpty() && FParse::Param(Cmd,TEXT("RiverWardrobe")))
    {
        static int32 Step = 0, Captured = 0;
        const int32 Available = Match->AvailableAppearances();
        auto Valid = [](ARiverFighter* P, int32 Slot)
        {
            auto* Body = P ? P->GetMesh() : nullptr;
            if (!Body || Slot < 0 || P->Appearance != Slot || !Body->GetPhysicsAsset() ||
                Body->GetSkeletalMeshAsset() != RiverRoster::Mesh(Slot) || !Body->CastShadow ||
                !Body->bCastDynamicShadow || Body->GetNumMaterials() == 0) return false;
            for (auto* Material : Body->GetMaterials())
                if (!Material || !Material->GetShadingModels().HasShadingModel(MSM_DefaultLit)) return false;
            return true;
        };
        static const bool bSwitch = FParse::Param(Cmd,TEXT("RiverToggleCheck"));
        static int32 Checks = 0;
        static bool bCostumesOk = true;
        if (bSwitch)
        {
            // Exercise the real local input path twice at the lobby, twice with all seats.
#if WITH_EDITOR
            const bool bTap = FParse::Param(Cmd,TEXT("RiverTapCheck"));
            auto TouchButton=[&](ERiverAction Action,int32 Age)
            {
                if (Age!=0 && Age!=3) return;
                static FVector2D At;
                if (!Age)
                {
                    const auto* Button=PC->Lobby.Buttons.FindByPredicate([&](const FRiverLobby::FButton& B){return B.Action==Action;});
                    if (!Button) { UE_LOG(LogRiverCheck,Error,TEXT("Missing tap target %d"),int32(Action)); return; }
                    At=(Button->Min+Button->Max)*.5;
                    UE_LOG(LogRiverCheck,Display,TEXT("PRINT tap action=%d at %.1f %.1f"),int32(Action),At.X,At.Y);
                }
                PC->InputTouch(FTouchId(FInputDeviceId::CreateFromInternalId(0),ETouchIndex::Touch1),
                    Age ? ETouchType::Ended : ETouchType::Began,At,Age ? 0.f : 1.f,FPlatformTime::Cycles64());
            };
            if (bTap)
            {
                TouchButton(ERiverAction::Style,Step-12);
                TouchButton(ERiverAction::Style,Step-28);
            }
            else
#endif
            {
                if (Step==12 || Step==28) Key(EKeys::F6,true);
                if (Step==13 || Step==29) Key(EKeys::F6,false);
            }
            static int32 Warm=-1;
            auto Verify=[&](bool Expected,int32 Seats)
            {
                const bool Ok = FRiverStyleProbe::Verify(World, Local, Expected, Seats) && N == Seats;
                if (Ok) ++Checks;
                UE_LOG(LogRiverCheck,Display,TEXT("PRINT verify=%d expected=%d seats=%d"),Ok,Expected,N);
            };
            if (Step==8) Verify(true,1);
            if (Step==20) Verify(false,1);
            if (Step==38) Verify(true,1);
            if (Match->Phase==ERiverPhase::Warmup && Mask==255)
            {
                ++Warm;
                // Check late-spawned bodies and the view model before any toggle
                // can hide a missing appearance/spawn hook by rescanning the world.
                if (Warm==10) Verify(true,8);
#if WITH_EDITOR
                if (bTap)
                {
                    TouchButton(ERiverAction::Menu,Warm-6);
                    TouchButton(ERiverAction::Style,Warm-20);
                    TouchButton(ERiverAction::Style,Warm-52);
                    TouchButton(ERiverAction::Back,Warm-75);
                    if (Warm==88 && !PC->Lobby.BlocksPlay() && Checks==6) UE_LOG(LogRiverCheck,Display,TEXT("PRINT TOUCH VERIFIED"));
                }
                else
#endif
                {
                    if (Warm==20 || Warm==52) Key(EKeys::F6,true);
                    if (Warm==21 || Warm==53) Key(EKeys::F6,false);
                }
                if (Warm==35 || Warm==70)
                {
                    Verify(Warm==70,8);
                    FScreenshotRequest::RequestScreenshot(FPaths::Combine(FrameDir,Warm==70 ? TEXT("print.png") : TEXT("original.png")),false,false,false);
                }
            }
        }
        const int32 Index = Step / 52;
        const int32 Age = Step % 52;
        if (Index < Available)
        {
            if (Index > 0 && Age < 2) Key(Index == 2 ? EKeys::Three : EKeys::D, Age == 0);
            if (Age == 45 && Match->Phase == ERiverPhase::Waiting && Valid(Local, Index))
            {
                if (bSwitch && Index > 0) bCostumesOk &= FRiverStyleProbe::Verify(World, Local, true, 1);
                const FString File = FString::Printf(TEXT("avatar-%02d.png"), Index + 1);
                FScreenshotRequest::RequestScreenshot(FPaths::Combine(FrameDir,File),false,false,false);
                ++Captured;
            }
        }
        else if (Index == Available && Age < 2) Key(EKeys::Enter, Age == 0);
        if (Match->Phase == ERiverPhase::Live) Live += DeltaSeconds;
        static bool Retained = false;
        if (Live > .65f && Frame == 0)
        {
            Retained = Valid(Local, Available - 1);
            FScreenshotRequest::RequestScreenshot(FPaths::Combine(FrameDir,TEXT("first-person.png")),false,false,false);
            ++Frame;
        }
        if (Frame == 1 && Live > 1.f && Available >= 3 && Mask == 255)
        {
            // Separate staged light study, after the unaltered first-person capture.
            for (auto* P : Players) if (P->Brain) P->Brain->SetComponentTickEnabled(false);
            Local->SetActorLocationAndRotation({-1260,2280,91}, FRotator(0,180,0), false,nullptr, ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator(-10,180,0));
            for (int32 I = 0; I < 3; ++I)
            {
                for (auto* P : Players) if (P->bBot && P->Appearance == I)
                {
                    const FRotator Face(0, -38. + I*33., 0);
                    P->SetActorLocationAndRotation({-1550., 2430.-I*150., 92.}, Face, false,nullptr,ETeleportType::TeleportPhysics);
                    if (P->GetController()) P->GetController()->SetControlRotation(Face);
                    break;
                }
            }
            ++Frame;
        }
        if (Frame == 2 && Live > 2.f)
        {
            FScreenshotRequest::RequestScreenshot(FPaths::Combine(FrameDir,TEXT("sunlight-staged.png")),false,false,false);
            ++Frame;
        }
        // Only in the staged portion, sample the other local hand meshes in the
        // same lighting, then restore the player's real selection for the gate.
        static int32 HandIndex = 0;
        if (Frame == 3 && Live > 2.25f && HandIndex < Available)
        {
            static int32 Hold = 0;
            if (Hold == 0) Local->Appearance = HandIndex;
            if (++Hold == 18)
            {
                if (bSwitch) bCostumesOk &= FRiverStyleProbe::Verify(World, Local, true, 8);
                const FString File = FString::Printf(TEXT("sleeve-staged-%02d.png"), HandIndex + 1);
                FScreenshotRequest::RequestScreenshot(FPaths::Combine(FrameDir,File),false,false,false);
                ++HandIndex;
                Hold = 0;
            }
        }
        if (Live > 2.55f + .6f * Available || Clock > 32.f)
        {
            int32 Validated = 0, Unique = 0;
            for (auto* P : Players) if (P && Valid(P, P->Appearance))
            {
                ++Validated;
                Unique |= 1 << P->Appearance;
            }
            const bool Success = Retained && Available > 0 && Available == Captured && Frame == (Available >= 3 ? 3 : 1) && Validated == 8
                && Humans == 1 && Unique == (1 << Available) - 1 && Local->Appearance == Available - 1
                && (!bSwitch || (Checks == 6 && bCostumesOk && Available >= 3 && HandIndex == Available));
            if (bSwitch && Success) UE_LOG(LogRiverCheck,Display,TEXT("PRINT SWITCH VERIFIED"));
            UE_LOG(LogRiverCheck, Display, TEXT("WARDROBE passed=%d choices=%d previews=%d litShadowMeshes=%d mask=%d selected=%d"),
                Success, Available, Captured, Validated, Unique, Local->Appearance);
            FPlatformMisc::RequestExit(false);
        }
        ++Step;
        return;
    }
    if (Remote && Match->AvailableAppearances() > 1)
    {
        static int32 Changed = 0;
        // The replicated pawn can arrive before ClientRestart confirms possession.
        // Wait for the same input readiness as PlayerTick and the room test. Keep
        // the host deadline and both peers' exact appearance assertions unchanged.
        const bool bCanSelect = Local->GetController() == PC && PC->PlayerInput &&
            (PC->HasAuthority() || PC->AcknowledgedPawn == Local);
        if (PeerTime > .45f && bCanSelect && Changed < 2 && Match->Phase==ERiverPhase::Waiting)
        {
            if (!Changed) UE_LOG(LogRiverCheck,Display,TEXT("ROSTER_INPUT ready=1 seat=%d t=%.3f"),Local->Seat,PeerTime);
            Key(Local->Seat==0 ? EKeys::Two : EKeys::One, Changed == 0);
            ++Changed;
        }
        if (Match->Phase == ERiverPhase::Live && Changed == 2 && Players[0] && Players[1])
        {
            const bool Synced = Players[0]->Appearance == 1 && Players[1]->Appearance == 0
                && Players[0]->GetMesh()->GetSkeletalMeshAsset() == RiverRoster::Mesh(1)
                && Players[1]->GetMesh()->GetSkeletalMeshAsset() == RiverRoster::Mesh(0);
            UE_LOG(LogRiverCheck,Display,TEXT("ROSTER_NET synced=%d host=%d peer=%d"),
                Synced,Players[0]->Appearance,Players[1]->Appearance);
            ++Changed;
        }
    }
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
