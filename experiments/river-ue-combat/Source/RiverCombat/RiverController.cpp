#include "RiverGame.h"

#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerInput.h"
#include "InputCoreTypes.h"

void ARiverController::PawnLeavingGame()
{
    // Leave the same seat pawn in the world for GameMode::Logout to refill.
    if (Cast<ARiverFighter>(GetPawn())) UnPossess();
    else Super::PawnLeavingGame();
}

void ARiverController::ServerRequestStart_Implementation()
{
    if (ARiverMode* Mode = GetWorld()->GetAuthGameMode<ARiverMode>()) Mode->RequestStart(this);
}

void ARiverController::ClientSeatView_Implementation(int32 AssignedSeat, FRotator View)
{
    // The reliable controller channel can arrive before the pawn channel.
    // Keep this authoritative orientation until ClientRestart confirms possession.
    PendingViewSeat = AssignedSeat;
    PendingView = View;
    SetControlRotation(View);
}

void ARiverController::UpdateSpectating(ARiverFighter* Fighter)
{
    ARiverFighter* Target = Fighter;
    if (!Fighter->IsAlive())
    {
        for (TActorIterator<ARiverFighter> It(GetWorld()); It; ++It)
        {
            if (!It->IsAlive() || It->Seat < 0 || It->Seat % 2 != Fighter->Seat % 2) continue;
            if (Target == Fighter || It->Seat < Target->Seat) Target = *It;
        }
    }
    if (GetViewTarget() != Target) SetViewTarget(Target);
    if (Target != Fighter)
    {
        // CameraComponent follows control rotation only for a locally controlled player.
        Target->Camera->SetRelativeRotation(FRotator(Target->AimPitch, 0., 0.));
    }
}

void ARiverController::PlayerTick(float DeltaTime)
{
    Super::PlayerTick(DeltaTime);
    if (!IsLocalController() || !PlayerInput) return;
    ARiverFighter* Fighter = Cast<ARiverFighter>(GetPawn());
    const ARiverState* State = GetWorld()->GetGameState<ARiverState>();
    if (!Fighter || !State || Fighter->Seat < 0 || Fighter->GetController() != this) return;
    if (!HasAuthority() && AcknowledgedPawn != Fighter) return;
    if (PendingViewSeat == Fighter->Seat)
    {
        SetControlRotation(PendingView);
        Fighter->FaceRotation(PendingView, DeltaTime);
        PendingViewSeat = INDEX_NONE;
    }

    UpdateSpectating(Fighter);
    const bool bWaiting = State->Phase == ERiverPhase::Waiting;
    if (Fighter->Seat == 0 && (bWaiting || State->Phase == ERiverPhase::Finished)
        && WasInputKeyJustPressed(EKeys::Enter))
        ServerRequestStart();

    const bool bActive = Fighter->CanAct();
    const bool bZoom = bActive && IsInputKeyDown(EKeys::RightMouseButton);
    Fighter->Camera->SetFieldOfView(FMath::FInterpTo(Fighter->Camera->FieldOfView,
        bZoom ? 58.f : 90.f, DeltaTime, 16.f));

    if (Fighter->IsAlive() && (bActive || bWaiting || State->Phase == ERiverPhase::Warmup))
    {
        // Raw deltas already integrate mouse movement across this frame. UE inverts screen Y.
        const double DegreesPerCount = bZoom ? 0.075 : 0.13;
        FRotator View = GetControlRotation().GetNormalized();
        View.Yaw = FRotator::NormalizeAxis(View.Yaw + PlayerInput->GetRawKeyValue(EKeys::MouseX) * DegreesPerCount);
        View.Pitch = FMath::Clamp(View.Pitch + PlayerInput->GetRawKeyValue(EKeys::MouseY) * DegreesPerCount,
            -85.94, 85.94);
        View.Roll = 0.;
        SetControlRotation(View);
        Fighter->FaceRotation(View, DeltaTime);
    }

    const bool bSprint = bActive && (IsInputKeyDown(EKeys::LeftShift) || IsInputKeyDown(EKeys::RightShift));
    if (bSprint != bHeldSprint)
    {
        bHeldSprint = bSprint;
        Fighter->SetSprint(bSprint);
    }
    const bool bFire = bActive && IsInputKeyDown(EKeys::LeftMouseButton);
    if (bActive && !bHeldFire && WasInputKeyJustPressed(EKeys::LeftMouseButton))
    {
        Fighter->SetFire(true);
        bHeldFire = true;
    }
    if (bFire != bHeldFire)
    {
        bHeldFire = bFire;
        Fighter->SetFire(bFire);
    }
    if (!bActive) return;

    const float Forward = IsInputKeyDown(EKeys::W) - IsInputKeyDown(EKeys::S);
    const float Right = IsInputKeyDown(EKeys::D) - IsInputKeyDown(EKeys::A);
    const FVector Direction = FRotator(0., GetControlRotation().Yaw, 0.).RotateVector(FVector(Forward, Right, 0.));
    if (!Direction.IsNearlyZero()) Fighter->AddMovementInput(Direction.GetSafeNormal());
    if (WasInputKeyJustPressed(EKeys::SpaceBar)) Fighter->Jump();
    if (WasInputKeyJustReleased(EKeys::SpaceBar)) Fighter->StopJumping();
    if (WasInputKeyJustPressed(EKeys::R)) Fighter->TryReload();
}
