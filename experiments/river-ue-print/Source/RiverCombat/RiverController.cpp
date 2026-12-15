#include "RiverGame.h"

#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerInput.h"
#include "InputCoreTypes.h"
#include "RiverRoster.h"
#include "RiverLobby.h"
#include "RiverStyle.h"
#include "RiverTouch.h"
#if !UE_BUILD_SHIPPING
#include "RiverRoomCheck.h"
#endif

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
#if !UE_BUILD_SHIPPING
    if (IsLocalController()) RiverRoomCheck::Tick(this);
#endif
    if (!IsLocalController() || !PlayerInput) return;
    ARiverFighter* Fighter = Cast<ARiverFighter>(GetPawn());
    const ARiverState* State = GetWorld()->GetGameState<ARiverState>();
    if (!Fighter || !State || Fighter->Seat < 0 || Fighter->GetController() != this ||
        (!HasAuthority() && AcknowledgedPawn != Fighter))
    {
        Touch.Poll(this, false);
        bHeldFire = bHeldSprint = false;
        return;
    }
    if (PendingViewSeat == Fighter->Seat)
    {
        SetControlRotation(PendingView);
        Fighter->FaceRotation(PendingView, DeltaTime);
        PendingViewSeat = INDEX_NONE;
    }

    const bool bWaiting = State->Phase == ERiverPhase::Waiting;
    const bool bEditing = Lobby.bManual;
    const auto Choice = Lobby.Poll(*this, *State, *Fighter);
    // Local display preference only. Always finish polling the current frame's controls.
    if (Choice.Action == ERiverAction::Style) FRiverStyle::Toggle(GetWorld());
    const bool bActive = Fighter->CanAct() && !Lobby.BlocksPlay();
    Touch.Poll(this, bActive);
    if (bWaiting || State->Phase == ERiverPhase::Finished)
    {
        bHeldFire = bHeldSprint = false;
        if (bWaiting && GetViewTarget() != Fighter) SetViewTarget(Fighter);
        const int32 Available = bWaiting ? State->AvailableAppearances() : 0;
        if (Choice.Action == ERiverAction::Start) ServerRequestStart();
        else if (Available > 0 && !bEditing && !Lobby.bManual && Choice.Action != ERiverAction::Style)
        {
            if (Choice.Action == ERiverAction::Avatar && Choice.Value >= 0 && Choice.Value < Available)
                ServerSelectAppearance(Choice.Value, Available);
            else PollAppearance(Available);
        }
        return;
    }

    UpdateSpectating(Fighter);
    // Touch.Poll owns pointer input on devices and in desktop touch preview.
    const bool bMouse = !FRiverTouch::IsEnabled();
    const bool bZoom = bActive && (Touch.bZoom || (bMouse && IsInputKeyDown(EKeys::RightMouseButton)));
    Fighter->Camera->SetFieldOfView(FMath::FInterpTo(Fighter->Camera->FieldOfView,
        bZoom ? 58.f : 90.f, DeltaTime, 16.f));

    if (Fighter->IsAlive() && !Lobby.BlocksPlay() && (bActive || State->Phase == ERiverPhase::Warmup))
    {
        // Raw deltas already integrate mouse movement across this frame. UE inverts screen Y.
        const double DegreesPerCount = bMouse ? (bZoom ? 0.075 : 0.13) : 0.;
        FRotator View = GetControlRotation().GetNormalized();
        View.Yaw = FRotator::NormalizeAxis(View.Yaw + PlayerInput->GetRawKeyValue(EKeys::MouseX) * DegreesPerCount
            + Touch.Look.X);
        View.Pitch = FMath::Clamp(View.Pitch + PlayerInput->GetRawKeyValue(EKeys::MouseY) * DegreesPerCount + Touch.Look.Y,
            -85.94, 85.94);
        View.Roll = 0.;
        SetControlRotation(View);
        Fighter->FaceRotation(View, DeltaTime);
    }

    const bool bSprint = bActive && (Touch.bSprint || IsInputKeyDown(EKeys::LeftShift) || IsInputKeyDown(EKeys::RightShift));
    if (bSprint != bHeldSprint)
    {
        bHeldSprint = bSprint;
        Fighter->SetSprint(bSprint);
    }
    const bool bFire = bActive && (Touch.bFire || (bMouse && IsInputKeyDown(EKeys::LeftMouseButton)));
    if (bActive && bMouse && !bHeldFire && WasInputKeyJustPressed(EKeys::LeftMouseButton))
    {
        Fighter->SetFire(true);
        bHeldFire = true;
    }
    if (bFire != bHeldFire)
    {
        bHeldFire = bFire;
        Fighter->SetFire(bFire);
    }
    if (!bActive)
    {
        if (Lobby.BlocksPlay() || Touch.bJumpReleased) Fighter->StopJumping();
        return;
    }

    const double Forward = IsInputKeyDown(EKeys::W) - IsInputKeyDown(EKeys::S) + Touch.Move.Y;
    const double Right = IsInputKeyDown(EKeys::D) - IsInputKeyDown(EKeys::A) + Touch.Move.X;
    const FVector Direction = FRotator(0., GetControlRotation().Yaw, 0.).RotateVector(FVector(Forward, Right, 0.));
    if (!Direction.IsNearlyZero())
        Fighter->AddMovementInput(Direction.GetSafeNormal(), float(FMath::Min(1., Direction.Size())));
    if (Touch.bJumpPressed || WasInputKeyJustPressed(EKeys::SpaceBar)) Fighter->Jump();
    if (Touch.bJumpReleased || WasInputKeyJustReleased(EKeys::SpaceBar)) Fighter->StopJumping();
    if (Touch.bReloadPressed || WasInputKeyJustPressed(EKeys::R)) Fighter->TryReload();
}
