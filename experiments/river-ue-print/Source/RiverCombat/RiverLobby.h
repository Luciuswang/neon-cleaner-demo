#pragma once

#include "CoreMinimal.h"

class ARiverController;
class ARiverFighter;
class ARiverState;

enum class ERiverAction : uint8
{
    None, Start, Avatar, Host, Switch, Leave, Manual, Join, Nearby, Page,
    Digit, Dot, Port, Erase, Clear, Menu, Back, Style
};

// Screen-space targets are published by the canvas. Keep the exact address that
// was displayed, even if discovery expires or reorders rooms before the click.
struct FRiverLobby
{
    struct FButton
    {
        ERiverAction Action = ERiverAction::None;
        int32 Value = 0;
        FString Address;
        FVector2D Min = FVector2D::ZeroVector;
        FVector2D Max = FVector2D::ZeroVector;

        bool Contains(FVector2D Point) const
        {
            return Point.X >= Min.X && Point.Y >= Min.Y && Point.X < Max.X && Point.Y < Max.Y;
        }
    };

    FButton Poll(ARiverController& PC, const ARiverState& State, const ARiverFighter& Fighter);
    bool BlocksPlay() const { return bMenu || bAwaitRelease; }
    void BeginDraw(uint8 Phase);

    TArray<FButton> Buttons;
    FString Address;
    FVector2D Pointer = FVector2D(-1., -1.);
    int32 Page = 0;
    bool bManual = false;
    bool bMenu = false;
    bool bTouch = PLATFORM_ANDROID || PLATFORM_IOS;

private:
    void SetCursor(ARiverController& PC, bool bVisible);
    uint8 DrawnPhase = 255;
    bool bCursorInitialized = false;
    bool bCursorVisible = false;
    bool bAwaitRelease = false;
    uint32 Fingers = 0;
    int32 StylePointer = INDEX_NONE; // Only the original pointer can confirm on release.
};
