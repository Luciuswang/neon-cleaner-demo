#include "RiverLobby.h"

#include "RiverGame.h"
#include "RiverRooms.h"
#include "RiverTouch.h"
#include "Engine/World.h"
#include "InputCoreTypes.h"
#include "Misc/App.h"

void FRiverLobby::BeginDraw(uint8 Phase)
{
    DrawnPhase = Phase;
    Buttons.Reset();
}

void FRiverLobby::SetCursor(ARiverController& PC, bool bVisible)
{
    if (!FApp::CanEverRender() || !PC.GetWorld()->GetGameViewport()) return;
    if (bCursorInitialized && bCursorVisible == bVisible) return;
    bCursorInitialized = true;
    bCursorVisible = bVisible;
    PC.SetShowMouseCursor(bVisible && !PLATFORM_ANDROID && !PLATFORM_IOS);
    if (bVisible)
    {
        FInputModeGameAndUI Mode;
        Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock).SetHideCursorDuringCapture(false);
        PC.SetInputMode(Mode);
    }
    else
    {
        FInputModeGameOnly Mode;
        Mode.SetConsumeCaptureMouseDown(false);
        PC.SetInputMode(Mode);
    }
}

FRiverLobby::FButton FRiverLobby::Poll(ARiverController& PC, const ARiverState& State, const ARiverFighter& Fighter)
{
    using A = ERiverAction;
    const bool bWaiting = State.Phase == ERiverPhase::Waiting;
    const bool bFinished = State.Phase == ERiverPhase::Finished;
    const bool bHome = PC.GetNetMode() == NM_Standalone;
    auto* Rooms = PC.GetWorld()->GetGameInstance<URiverRooms>();
    const bool bBusy = Rooms && Rooms->IsConnecting();
    if (!bWaiting || !bHome) bManual = false;
    if (bFinished || bWaiting) bMenu = false;
    const bool bUI = bWaiting || bFinished || bMenu;
    // In desktop touch preview the pointer is the extra virtual finger.
    const bool bPointer = bUI || FRiverTouch::IsEnabled();
    SetCursor(PC, bPointer);

    auto Press = [&PC](const FKey& Key) { return PC.WasInputKeyJustPressed(Key); };
    FButton Click;
    auto Hit = [&](const FVector2D& At)
    {
        if (DrawnPhase != uint8(State.Phase) || Click.Action != A::None) return;
        for (const FButton& Button : Buttons)
        {
            if (Button.Contains(At)) { Click = Button; return; }
        }
    };

    uint32 Now = 0;
    bool bTouchEvent = false;
    for (int32 I = 0; I < ETouchIndex::CursorPointerIndex; ++I)
    {
        bool bDown = false;
        FVector2D Point = FVector2D::ZeroVector;
        PC.GetInputTouchState(static_cast<ETouchIndex::Type>(I), Point.X, Point.Y, bDown);
        const uint32 Bit = 1u << I;
        if (bDown) Now |= Bit;
        if ((bDown && !(Fingers & Bit)) || Press(EKeys::TouchKeys[I]))
        {
            bTouchEvent = bTouch = true;
            Hit(Point);
        }
    }
    const bool bMouseDown = PC.IsInputKeyDown(EKeys::LeftMouseButton);
    Pointer = FVector2D(-1., -1.);
    if (bPointer && !bTouchEvent && !Now && !Fingers && PC.GetMousePosition(Pointer.X, Pointer.Y)
        && Press(EKeys::LeftMouseButton)) Hit(Pointer);
    Fingers = Now;
    // A held start/resume contact must never become gameplay input, including
    // synthesized mouse events from a touch device.
    if (bUI || bAwaitRelease) bAwaitRelease = bMouseDown || Now != 0 || bTouchEvent;

    const bool bBack = Press(EKeys::Escape) || Press(EKeys::Android_Back);
    if (!bWaiting && !bFinished)
    {
        if (bBack || Click.Action == A::Menu || Click.Action == A::Back)
        {
            bMenu = !bMenu;
            bAwaitRelease = true;
            Buttons.Reset();
            SetCursor(PC, bMenu || FRiverTouch::IsEnabled());
        }
        else if (bMenu && Rooms && (Click.Action == A::Leave || Press(EKeys::L))) Rooms->Leave();
        return {};
    }

    if (bBusy)
    {
        if (bBack || Click.Action == A::Leave) Rooms->Leave();
        return {};
    }
    if (bManual)
    {
        static const FKey Digits[] = { EKeys::Zero, EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four,
            EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine };
        static const FKey Pad[] = { EKeys::NumPadZero, EKeys::NumPadOne, EKeys::NumPadTwo,
            EKeys::NumPadThree, EKeys::NumPadFour, EKeys::NumPadFive, EKeys::NumPadSix,
            EKeys::NumPadSeven, EKeys::NumPadEight, EKeys::NumPadNine };
        for (int32 I = 0; I < 10; ++I)
        {
            if (Press(Digits[I]) || Press(Pad[I])) { Click.Action = A::Digit; Click.Value = I; break; }
        }
        if (Press(EKeys::Period) || Press(EKeys::Decimal)) Click.Action = A::Dot;
        if (Press(EKeys::Semicolon)) Click.Action = A::Port;
        if (Press(EKeys::BackSpace)) Click.Action = A::Erase;
        if (Press(EKeys::Delete)) Click.Action = A::Clear;
        if (Press(EKeys::Enter)) Click.Action = A::Join;
        if (bBack) Click.Action = A::Back;
        switch (Click.Action)
        {
        case A::Back: bManual = false; Buttons.Reset(); break;
        case A::Clear: Address.Reset(); break;
        case A::Erase: if (!Address.IsEmpty()) Address.LeftChopInline(1); break;
        case A::Dot: if (Address.Len() < 21 && !Address.Contains(TEXT(":"))) Address += TEXT("."); break;
        case A::Port: if (Address.Len() < 21 && !Address.Contains(TEXT(":"))) Address += TEXT(":"); break;
        case A::Digit: if (Address.Len() < 21) Address += FString::FromInt(Click.Value); break;
        case A::Join: if (Rooms && !Address.IsEmpty()) Rooms->Join(Address); break;
        default: break;
        }
        return {};
    }

    if (bWaiting && bHome && DrawnPhase == uint8(State.Phase))
    {
        static const FKey Rows[] = { EKeys::Z, EKeys::X, EKeys::C };
        for (const FButton& B : Buttons)
        {
            if (B.Action == A::Nearby && B.Value >= 0 && B.Value < 3 && Press(Rows[B.Value])) Click = B;
            if (B.Action == A::Page && Press(B.Value < 0 ? EKeys::Up : EKeys::Down)) Click = B;
        }
    }
    if (Press(EKeys::Enter)) Click.Action = A::Start;
    if (bWaiting && bHome && Press(EKeys::H)) Click.Action = A::Host;
    if (bWaiting && bHome && Press(EKeys::J)) Click.Action = A::Manual;
    if (bWaiting && Press(EKeys::T)) Click.Action = A::Switch;
    if ((!bHome || bFinished) && (bBack || Press(EKeys::L))) Click.Action = A::Leave;
    switch (Click.Action)
    {
    case A::Avatar:
        if (bWaiting) return Click;
        break;
    case A::Start:
        if (Fighter.Seat == 0) return Click;
        break;
    case A::Switch:
        if (bWaiting && Fighter.Seat > 0) PC.ServerSwitchTeam();
        break;
    case A::Leave:
        if (Rooms && (!bHome || bFinished)) Rooms->Leave();
        break;
    case A::Host:
        if (Rooms && bWaiting && bHome) Rooms->Host();
        break;
    case A::Manual:
        if (Rooms && bWaiting && bHome) { bManual = true; Buttons.Reset(); }
        break;
    case A::Nearby:
        if (Rooms && bWaiting && bHome && !Click.Address.IsEmpty()) Rooms->Join(Click.Address);
        break;
    case A::Page:
        Page = FMath::Max(0, Page + Click.Value);
        break;
    default: break;
    }
    return {};
}
