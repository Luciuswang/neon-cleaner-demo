#include "RiverGame.h"

#if WITH_EDITOR || (PLATFORM_WINDOWS && UE_BUILD_DEVELOPMENT)
#include "RiverBrain.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogRiverFeedbackCheck,Log,All);

namespace
{
    struct FReviewAngle
    {
        const TCHAR* Name;
        FVector Position;
        FVector Focus;
        int32 Frames;
    };

    // Physical locations on the unchanged Astra level. Reposition only the
    // temporary test pawns, and exercise normal input, traces and damage.
    const FReviewAngle Review[] = {
        { TEXT("Brick"), {-2390,1690,91}, {-2050,1690,63}, 60 },
        { TEXT("Wood"),  {-2738,1650,91}, {-2738,1290,133}, 60 },
        { TEXT("Stone"), {-1070,-846,91}, {-750,-846,104}, 60 },
        { TEXT("Soil"),  {-1050,2470,91}, {-1320,2250,0}, 60 },
        { TEXT("Water"), {-70,-462,92}, {53,-835,-18}, 60 },
        { TEXT("NPC"),   {-1170,2430,91}, {-1710,2430,73}, 120 }
    };
}

void TickRiverFeedbackCheck(UWorld* World, ARiverState* State, ARiverController* PC, ARiverFighter* Local)
{
    if(World->GetNetMode()!=NM_Standalone || !FParse::Param(FCommandLine::Get(),TEXT("RenderOffscreen"))) return;
    static int32 Stage=0, Step=0, Captured=0;
    static bool Initial=false;
    static FString Out;
    static const bool Continuous=FParse::Param(FCommandLine::Get(),TEXT("FeedbackSequence"));
    static TWeakObjectPtr<ARiverFighter> Enemy;
    if (!Initial)
    {
        if(!FParse::Value(FCommandLine::Get(),TEXT("RiverFrames="),Out)) return;
        for(TActorIterator<ARiverFighter> It(World);It;++It)
        {
            if(It->Brain) It->Brain->SetComponentTickEnabled(false);
            if(It->Seat==1) Enemy=*It;
        }
        Initial=Enemy.IsValid();
    }
    if(!Enemy.IsValid() || State->Phase!=ERiverPhase::Live) return;
    if(Stage==UE_ARRAY_COUNT(Review))
    {
        if(!FScreenshotRequest::IsScreenshotRequested())
        {
            UE_LOG(LogRiverFeedbackCheck,Display,TEXT("COMPLETE frames=%d shots=%d eliminated=%d"),Captured,Local->ShotSerial,!Enemy->IsAlive());
            FPlatformMisc::RequestExit(false);
        }
        return;
    }
    const auto& Shot=Review[Stage];
    const bool IsNPC=Stage==UE_ARRAY_COUNT(Review)-1;
    auto Key=[&](bool Down)
    {
        PC->InputKey(FInputKeyEventArgs(nullptr,FInputDeviceId::CreateFromInternalId(0),EKeys::LeftMouseButton,
            Down?IE_Pressed:IE_Released,Down?1.f:0.f,false,FPlatformTime::Cycles64()));
    };
    if(Step==0)
    {
        const FRotator View=(Shot.Focus-Shot.Position-FVector(0,0,72)).Rotation();
        Local->SetActorLocationAndRotation(Shot.Position,FRotator(0,View.Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
        PC->SetControlRotation(View);
        if(IsNPC)
        {
            const FRotator Face(0,0,0);
            Enemy->SetActorLocationAndRotation({-1710,2430,91},Face,false,nullptr,ETeleportType::TeleportPhysics);
            if(Enemy->GetController()) Enemy->GetController()->SetControlRotation(Face);
        }
        UE_LOG(LogRiverFeedbackCheck,Display,TEXT("SET stage=%s time=%.2f"),Shot.Name,World->GetTimeSeconds());
    }
    if(Step==10) Key(true);
    if(Step==(IsNPC?23:11)) Key(false);
    if(!IsNPC && Step>=17 && Step<=36)
    {
        // Ease off the contact so the crosshair does not obscure the settled mark.
        FRotator View=(Shot.Focus-Shot.Position-FVector(0,0,72)).Rotation();
        View.Yaw+=6.*FMath::SmoothStep(17.,36.,double(Step));
        PC->SetControlRotation(View);
    }
    if(Step==13 || Step==45 || (IsNPC && (Step%6)==0))
    {
        const auto* Body=Enemy->GetMesh();
        const FVector Head=Body->GetSocketLocation(TEXT("head"));
        const FVector Root=Body->GetSocketLocation(TEXT("pelvis"));
        UE_LOG(LogRiverFeedbackCheck,Display,TEXT("stage=%s step=%d shots=%d npcHP=%d head=%.1f pelvis=%.1f distance=%.1f"),
            Shot.Name,Step,Local->ShotSerial,Enemy->HP,Head.Z,Root.Z,FVector::Distance(Root,Head));
    }
    const bool Inspect=Step==8 || Step==11 || Step==12 || Step==15 || Step==23 || Step==45 ||
        (IsNPC && (Step==30 || Step==37 || Step==58 || Step==76 || Step==94 || Step==117));
    if(Continuous || Inspect)
    {
        if(FScreenshotRequest::IsScreenshotRequested())
        {
            UE_LOG(LogRiverFeedbackCheck,Error,TEXT("Previous frame still pending"));
            FPlatformMisc::RequestExit(false);
            return;
        }
        const FString Filename=Continuous ? FString::Printf(TEXT("fx-%04d.png"),Captured)
            : FString::Printf(TEXT("%s-%03d.png"),Shot.Name,Step);
        FScreenshotRequest::RequestScreenshot(FPaths::Combine(Out,Filename),false,false,false);
        ++Captured;
    }
    if(++Step>=Shot.Frames){Step=0;++Stage;}
}
#endif
