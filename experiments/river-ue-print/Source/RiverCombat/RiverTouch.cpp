#include "RiverTouch.h"

#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "GlobalRenderResources.h"
#include "HAL/PlatformTime.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Styling/CoreStyle.h"

namespace RiverTouchUI
{
    // Logical coordinates inside the device safe area. Keep the lower corners
    // clear of the fixed 1280x720 health/ammo panels even on narrow tablets.
    struct FLayout
    {
        FVector2D Origin, Size, Stick, Fire, Zoom, Jump, Reload;
        double Scale;

        explicit FLayout(FVector2D Pixels)
        {
            FMargin Insets(0.f);
            FSlateApplication::Get().GetSafeZoneSize(Insets, Pixels);
            Origin = FVector2D(Insets.Left, Insets.Top);
            const FVector2D Safe = Pixels - Origin - FVector2D(Insets.Right, Insets.Bottom);
            Scale = FMath::Max(0.01, FMath::Min(Safe.X / 1120., Safe.Y / 720.));
            Size = Safe / Scale;
            const double HudScale = FRiverTouch::HudScale(Pixels);
            const double Vitals = (Pixels.Y * 0.5 + 250. * HudScale - Origin.Y) / Scale;
            const double Floor = Size.Y - Vitals > 450. ? Size.Y - 26. : FMath::Min(Size.Y - 18., Vitals - 14.);
            Stick = FVector2D(162., Floor - 106.);
            Fire = FVector2D(Size.X - 174., Floor - 112.);
            Zoom = Fire + FVector2D(-91., -103.);
            Jump = Fire + FVector2D(102., -88.);
            Reload = Fire + FVector2D(112., 57.);
        }
    };

    constexpr double FireRadius = 62.;
    constexpr double ButtonRadius = 43.;
    constexpr double Travel = 67.;
    constexpr double DeadZone = 8.;
}

bool FRiverTouch::IsEnabled()
{
#if PLATFORM_ANDROID || PLATFORM_IOS
    return true;
#else
    static const bool bPreview = FParse::Param(FCommandLine::Get(), TEXT("RiverTouch"));
    return bPreview;
#endif
}

float FRiverTouch::HudScale(FVector2D Pixels)
{
    FMargin Insets(0.f);
    if (IsEnabled() && FSlateApplication::IsInitialized())
        FSlateApplication::Get().GetSafeZoneSize(Insets, Pixels);
    // Keep the reticle at optical center even with an asymmetric camera cutout.
    const double Width = Pixels.X - 2. * FMath::Max(Insets.Left, Insets.Right);
    const double Height = Pixels.Y - 2. * FMath::Max(Insets.Top, Insets.Bottom);
    return float(FMath::Max(.01, FMath::Min(Width / 1280., Height / 720.)));
}

void FRiverTouch::Poll(APlayerController* PC, bool bActive)
{
    using namespace RiverTouchUI;
    if (!IsEnabled()) return;

    const bool bWasJumping = bJumpHeld;
    const bool bWasSprinting = bSprint;
    Move = Look = FVector2D::ZeroVector;
    bStickHeld = bFire = bZoom = bSprint = bJumpHeld = bReloadHeld = false;
    bJumpPressed = bReloadPressed = false;
    bJumpReleased = bWasJumping;

    FIntPoint Pixels(0, 0);
    if (IsValid(PC) && PC->PlayerInput) PC->GetViewportSize(Pixels.X, Pixels.Y);
    const double Now = FPlatformTime::Seconds();
    const bool bInterrupted = LastPoll > 0. && (Pixels != ViewSize || Now - LastPoll > 0.75);
    LastPoll = Now;
    ViewSize = Pixels;
    if (Pixels.X <= 0 || Pixels.Y <= 0 || !FSlateApplication::IsInitialized())
    {
        for (FContact& Finger : Contacts) Finger.Control = EControl::Blocked;
        return;
    }

    const FLayout Pad(FVector2D(Pixels.X, Pixels.Y));
    const bool bAccept = bActive && !bInterrupted && FSlateApplication::Get().IsActive();
    constexpr int32 MouseIndex = ETouchIndex::CursorPointerIndex;
    constexpr int32 FingerCount = MouseIndex + ((PLATFORM_ANDROID || PLATFORM_IOS) ? 0 : 1);
    static_assert(MouseIndex + 1 == UE_ARRAY_COUNT(Contacts));
    struct FSample
    {
        FVector2D Point = FVector2D::ZeroVector;
        bool bDown = false;
        bool bTap = false;
    };
    FSample Samples[FingerCount];
    bool bNativeContact = false;
    bool bStickTaken = false;
    bool bPanTaken = false;

    // Retire old captures before assigning any new ones. Fingers that were
    // already down in a menu stay blocked until lifted.
    for (int32 Index = 0; Index < FingerCount; ++Index)
    {
        FSample& Sample = Samples[Index];
        FContact& Finger = Contacts[Index];
        const bool bMouse = Index == MouseIndex;
        const FKey& Key = bMouse ? EKeys::LeftMouseButton : EKeys::TouchKeys[Index];
        FVector2D Position = FVector2D::ZeroVector;
        bool bLocated = true;
        if (bMouse)
        {
            // Lobby owns cursor mode. Treat QA clicks exactly like a finger,
            // ignoring any mouse events synthesized alongside native touches.
            Sample.bDown = PC->IsInputKeyDown(Key);
            bLocated = !bNativeContact && PC->GetMousePosition(Position.X, Position.Y);
        }
        else
        {
            PC->GetInputTouchState(static_cast<ETouchIndex::Type>(Index), Position.X, Position.Y, Sample.bDown);
        }
        const bool bNew = PC->WasInputKeyJustPressed(Key);
        Sample.bTap = !Sample.bDown && bNew && PC->WasInputKeyJustReleased(Key);
        if (!Sample.bDown && !Sample.bTap)
        {
            Finger.Control = EControl::Free;
            continue;
        }
        bNativeContact |= !bMouse;
        Sample.Point = (Position - Pad.Origin) / Pad.Scale;
        if (!bAccept || !bLocated || Position.ContainsNaN() || Position.X < 0. || Position.Y < 0.
            || Position.X >= Pixels.X || Position.Y >= Pixels.Y)
        {
            Finger.Control = EControl::Blocked;
            continue;
        }
        if (bNew) Finger.Control = EControl::Free; // Same index reused between ticks.
        bStickTaken |= Finger.Control == EControl::Stick;
        bPanTaken |= Finger.Control == EControl::Pan;
    }
    if (!bAccept) return;

    int32 LookPriority = 0;
    for (int32 Index = 0; Index < FingerCount; ++Index)
    {
        const FSample& Sample = Samples[Index];
        if (!Sample.bDown && !Sample.bTap) continue;
        FContact& Finger = Contacts[Index];
        const FVector2D P = Sample.Point;
        const bool bStart = Finger.Control == EControl::Free;
        if (bStart)
        {
            Finger.Last = P;
            Finger.Control = EControl::Blocked;
            if (P.X < 0. || P.Y < 0. || P.X >= Pad.Size.X || P.Y >= Pad.Size.Y) continue;
            if ((P - Pad.Fire).Size() <= FireRadius + 10.) Finger.Control = EControl::Fire;
            else if ((P - Pad.Zoom).Size() <= ButtonRadius + 10.) Finger.Control = EControl::Zoom;
            else if ((P - Pad.Jump).Size() <= ButtonRadius + 10.) Finger.Control = EControl::Jump;
            else if ((P - Pad.Reload).Size() <= ButtonRadius + 10.) Finger.Control = EControl::Reload;
            else if (!bStickTaken && FMath::Abs(P.X - Pad.Stick.X) <= 145.
                     && P.Y >= Pad.Stick.Y - 166. && P.Y <= Pad.Stick.Y + 106.)
            {
                Finger.Control = EControl::Stick;
                bStickTaken = true;
                // Direct response inside the ring, limited floating origin outside.
                StickCenter = Pad.Stick;
                if ((P - Pad.Stick).Size() > 101. && P.Y > Pad.Stick.Y - 100.)
                    StickCenter.X += FMath::Clamp(P.X - Pad.Stick.X, -54., 54.);
            }
            else if (!bPanTaken && P.X >= Pad.Size.X * 0.40 && P.Y > 90.)
            {
                Finger.Control = EControl::Pan;
                bPanTaken = true;
            }
        }

        const FVector2D Delta = P - Finger.Last;
        Finger.Last = P;
        if (Finger.Control == EControl::Stick)
        {
            bStickHeld = Sample.bDown;
            const FVector2D Offset(P.X - StickCenter.X, StickCenter.Y - P.Y);
            const double Distance = Offset.Size();
            if (bStickHeld && Distance > DeadZone)
            {
                Move = Offset / Distance * FMath::Min(1., (Distance - DeadZone) / (Travel - DeadZone));
                // A deliberate push beyond the forward rim engages sprint.
                bSprint = Move.Y > 0.65 && Offset.Y >= (bWasSprinting ? 78. : 103.);
            }
        }
        else if (Finger.Control == EControl::Jump)
        {
            // Let CharacterMovement consume a one-frame tap before StopJumping.
            bJumpHeld |= Sample.bDown || Sample.bTap;
            bJumpPressed |= bStart && !bWasJumping;
        }
        else if (Finger.Control == EControl::Reload)
        {
            bReloadHeld |= Sample.bDown;
            bReloadPressed |= bStart;
        }
        else if (Finger.Control != EControl::Blocked)
        {
            bFire |= Finger.Control == EControl::Fire;
            bZoom |= Finger.Control == EControl::Zoom;
            // A dedicated look finger wins. With two thumbs, drag either held
            // action to aim. Updating every Last prevents jumps on handover.
            const int32 Priority = Finger.Control == EControl::Pan ? 3 : Finger.Control == EControl::Fire ? 2 : 1;
            if (Priority > LookPriority)
            {
                LookPriority = Priority;
                Look = FVector2D(Delta.X, -Delta.Y);
            }
        }
        if (Sample.bTap) Finger.Control = EControl::Free;
    }
    bJumpReleased = (bWasJumping || bJumpPressed) && !bJumpHeld;
    // Physical swipe distance is already integrated over this frame.
    Look *= bZoom ? 0.115 : 0.20;
    if (Look.SizeSquared() > 45. * 45.) Look = Look.GetSafeNormal() * 45.;
}

namespace RiverTouchUI
{
    struct FPadColors
    {
        FLinearColor PadFill, Rim, Text, Cool, Warm;
    };
    const FPadColors OriginalPads = {
        {.005f, .021f, .036f, .55f}, {.62f, .84f, .94f, .63f}, {.94f, .99f, 1.f, .97f},
        {.04f, .85f, 1.f, .97f}, {1.f, .51f, .075f, .98f}
    };
    const FPadColors PrintPads = {
        {.96f, .862f, .68f, .78f}, {.011f, .018f, .023f, .72f}, {.011f, .018f, .023f},
        {.006f, .106f, .157f}, {.28f, .067f, .002f}
    };

    // A single translucent canvas batch for all circular pads, ticks and icons.
    struct FArt
    {
        const FLayout& Pad;
        const FPadColors& Colors;
        FCanvasTriangleItem Batch;

        FArt(const FLayout& Layout, const FPadColors& Palette)
            : Pad(Layout), Colors(Palette), Batch(FCanvasUVTri(), GWhiteTexture)
        {
            Batch.BlendMode = SE_BLEND_Translucent;
            Batch.TriangleList.Reset(1280);
        }

        void Triangle(FVector2D A, FVector2D B, FVector2D C, FLinearColor Color)
        {
            FCanvasUVTri& T = Batch.TriangleList.AddDefaulted_GetRef();
            T.V0_Pos = Pad.Origin + A * Pad.Scale;
            T.V1_Pos = Pad.Origin + B * Pad.Scale;
            T.V2_Pos = Pad.Origin + C * Pad.Scale;
            T.V0_Color = T.V1_Color = T.V2_Color = Color;
        }

        void Line(FVector2D A, FVector2D B, double Width, FLinearColor Color)
        {
            const FVector2D N = FVector2D(A.Y - B.Y, B.X - A.X).GetSafeNormal() * (0.5 * Width);
            Triangle(A - N, B - N, B + N, Color);
            Triangle(A - N, B + N, A + N, Color);
        }

        void Arc(FVector2D At, double Radius, double Width, FLinearColor Color,
                 double Start = 0., double End = 360.)
        {
            const int32 Count = Radius > 50. ? 48 : Radius > 20. ? 32 : 20;
            const double Inner = FMath::Max(0., Radius - Width);
            FVector2D Prev = FVector2D(1., 0.).GetRotated(Start);
            const FVector2D Step = FVector2D(1., 0.).GetRotated((End - Start) / Count);
            for (int32 I = 0; I < Count; ++I)
            {
                const FVector2D Next(Prev.X * Step.X - Prev.Y * Step.Y, Prev.X * Step.Y + Prev.Y * Step.X);
                Triangle(At + Prev * Inner, At + Prev * Radius, At + Next * Radius, Color);
                if (Inner > 0.) Triangle(At + Prev * Inner, At + Next * Radius, At + Next * Inner, Color);
                Prev = Next;
            }
        }

        void Disc(FVector2D At, double Radius, FLinearColor Color)
        {
            Arc(At, Radius, Radius, Color);
        }

        void Chevron(FVector2D At, double Width, FLinearColor Color)
        {
            Line(At + FVector2D(-Width, Width * 0.65), At, 4., Color);
            Line(At, At + FVector2D(Width, Width * 0.65), 4., Color);
        }

        void Button(FVector2D At, double Radius, bool bHeld, FLinearColor Accent)
        {
            Disc(At, Radius, Colors.PadFill);
            if (bHeld)
            {
                Disc(At, Radius - 3., Accent.CopyWithNewOpacity(0.38f));
                Arc(At, Radius + 6., 2., Accent);
            }
            Arc(At, Radius, bHeld ? 4. : 2., bHeld ? Accent : Colors.Rim);
        }
    };
}

void FRiverTouch::Draw(APlayerController* PC, UCanvas* Canvas, bool bPrint) const
{
    using namespace RiverTouchUI;
    if (!IsEnabled() || !IsValid(PC) || !Canvas || !Canvas->Canvas || !GWhiteTexture
        || Canvas->ClipX <= 0.f || Canvas->ClipY <= 0.f || !FSlateApplication::IsInitialized()) return;

    const FLayout Pad(FVector2D(Canvas->ClipX, Canvas->ClipY));
    const FPadColors& Colors = bPrint ? PrintPads : OriginalPads;
    FArt Art(Pad, Colors);
    const FVector2D Base = bStickHeld ? StickCenter : Pad.Stick;
    const FVector2D Knob = Base + FVector2D(Move.X, -Move.Y) * Travel;
    const FLinearColor Active = bSprint ? Colors.Warm : Colors.Cool;
    Art.Disc(Base, 90., Colors.PadFill.CopyWithNewOpacity(bPrint ? .48f : .32f));
    Art.Arc(Base, 90., 2., bStickHeld ? Active : Colors.Rim);
    for (int32 I = 0; I < 8; ++I)
    {
        const FVector2D Axis = FVector2D(1., 0.).GetRotated(45. * I);
        Art.Line(Base + Axis * (I % 2 ? 81. : 74.), Base + Axis * 87., 3., Colors.Rim);
    }
    Art.Disc(Base - FVector2D(0., 128.), 28., Colors.PadFill);
    Art.Chevron(Base - FVector2D(0., 145.), 12., bSprint ? Colors.Warm : Colors.Text);
    Art.Chevron(Base - FVector2D(0., 135.), 12., bSprint ? Colors.Warm : Colors.Text);
    if (bStickHeld && !Move.IsNearlyZero()) Art.Line(Base, Knob, 6., Active);
    Art.Disc(Knob, 30., Colors.PadFill);
    Art.Disc(Knob, 27., bStickHeld ? Active.CopyWithNewOpacity(0.7f) : Colors.Rim);
    Art.Arc(Knob, 30., 2., Colors.Text);

    Art.Button(Pad.Fire, FireRadius, bFire, Colors.Warm);
    Art.Button(Pad.Zoom, ButtonRadius, bZoom, Colors.Cool);
    Art.Button(Pad.Jump, ButtonRadius, bJumpHeld, Colors.Cool);
    Art.Button(Pad.Reload, ButtonRadius, bReloadHeld, Colors.Cool);
    const FVector2D Target = Pad.Fire - FVector2D(0., 9.);
    Art.Arc(Target, 21., 3., Colors.Warm);
    Art.Disc(Target, 5., Colors.Text);
    const FVector2D Aim = Pad.Zoom - FVector2D(0., 9.);
    Art.Arc(Aim, 14., 2.5, Colors.Text);
    for (int32 I = 0; I < 4; ++I)
    {
        const FVector2D Axis = FVector2D(1., 0.).GetRotated(90. * I);
        Art.Line(Target + Axis * 15., Target + Axis * 28., 3., Colors.Text);
        Art.Line(Aim + Axis * 7., Aim + Axis * 19., 3., Colors.Cool);
    }
    Art.Chevron(Pad.Jump - FVector2D(0., 24.), 14., Colors.Text);
    Art.Line(Pad.Jump - FVector2D(0., 23.), Pad.Jump + FVector2D(0., 1.), 4., Colors.Text);
    Art.Line(Pad.Jump + FVector2D(-13., 5.), Pad.Jump + FVector2D(13., 5.), 3., Colors.Cool);
    const FVector2D Loop = Pad.Reload - FVector2D(0., 10.);
    Art.Arc(Loop, 15., 3.5, Colors.Text, 25., 350.);
    Art.Triangle(Loop + FVector2D(5., -7.), Loop + FVector2D(20., -10.),
                 Loop + FVector2D(15., 1.), Colors.Cool);
    Canvas->DrawItem(Art.Batch);

    auto Label = [&](const TCHAR* Caption, FVector2D Point, float Height)
    {
        const FVector2D Center = Pad.Origin + Point * Pad.Scale;
        const float Points = FMath::Max(1.f, FMath::RoundToFloat(float(Height * Pad.Scale * 0.67)));
        FCanvasTextItem Text(Center, FText::FromString(Caption), UEngine::GetLargeFont(), Colors.Text);
        Text.SlateFontInfo = FCoreStyle::GetDefaultFontStyle(TEXT("Bold"), Points);
        Text.bCentreX = Text.bCentreY = true;
        Canvas->DrawItem(Text);
    };
    Label(TEXT("RUN"), Base - FVector2D(0., 116.), 14.f);
    Label(TEXT("FIRE"), Pad.Fire + FVector2D(0., 33.), 20.f);
    Label(TEXT("AIM"), Pad.Zoom + FVector2D(0., 20.), 16.f);
    Label(TEXT("JUMP"), Pad.Jump + FVector2D(0., 20.), 15.f);
    Label(TEXT("RELOAD"), Pad.Reload + FVector2D(0., 19.), 14.f);
}
