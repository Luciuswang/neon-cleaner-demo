#include "RiverGame.h"

#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerInput.h"
#include "InputCoreTypes.h"
#include "RiverRoster.h"

namespace
{
    constexpr int32 PreviousAppearance = -2;
    constexpr int32 NextAppearance = -3;
}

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

void ARiverController::PollAppearance(int32 Available)
{
    static const FKey Numbers[RiverRoster::MaxSlots] = {
        EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four,
        EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight
    };
    static const FKey Keypad[RiverRoster::MaxSlots] = {
        EKeys::NumPadOne, EKeys::NumPadTwo, EKeys::NumPadThree, EKeys::NumPadFour,
        EKeys::NumPadFive, EKeys::NumPadSix, EKeys::NumPadSeven, EKeys::NumPadEight
    };
    for (int32 Id = 0; Id < Available; ++Id)
    {
        if (WasInputKeyJustPressed(Numbers[Id]) || WasInputKeyJustPressed(Keypad[Id]))
        {
            ServerSelectAppearance(Id, Available);
            return;
        }
    }
    const bool bPrevious = WasInputKeyJustPressed(EKeys::Left) || WasInputKeyJustPressed(EKeys::A);
    const bool bNext = WasInputKeyJustPressed(EKeys::Right) || WasInputKeyJustPressed(EKeys::D);
    if (bPrevious != bNext) ServerSelectAppearance(bPrevious ? PreviousAppearance : NextAppearance, Available);
}

void ARiverController::ServerSelectAppearance_Implementation(int32 Choice, int32 Available)
{
    ARiverFighter* Fighter = Cast<ARiverFighter>(GetPawn());
    const ARiverState* State = GetWorld()->GetGameState<ARiverState>();
    if (!State || State->Phase != ERiverPhase::Waiting || !IsValid(Fighter) || Fighter->bBot ||
        Fighter->Seat < 0 || Fighter->GetController() != this ||
        Available <= 0 || Available > State->AvailableAppearances()) return;

    // Apply steps in reliable channel order even if replication trails rapid key presses.
    int32 Id = Choice;
    if (Choice == PreviousAppearance || Choice == NextAppearance)
    {
        const bool bNext = Choice == NextAppearance;
        const int32 Current = Fighter->Appearance;
        if (Current < 0 || Current >= Available) Id = bNext ? 0 : Available - 1;
        else Id = (Current + Available + (bNext ? 1 : -1)) % Available;
    }
    if (Id < 0 || Id >= Available || Id == Fighter->Appearance || !RiverRoster::Mesh(Id)) return;
    Fighter->Appearance = Id;
    Fighter->ForceNetUpdate();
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

    const bool bWaiting = State->Phase == ERiverPhase::Waiting;
    const int32 Available = bWaiting ? State->AvailableAppearances() : 0;
    if (Available > 0) PollAppearance(Available);
    if (Fighter->Seat == 0 && (bWaiting || State->Phase == ERiverPhase::Finished)
        && WasInputKeyJustPressed(EKeys::Enter))
        ServerRequestStart();
    if (Available > 0) return; // Leave the lobby camera and movement entirely untouched.

    UpdateSpectating(Fighter);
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
