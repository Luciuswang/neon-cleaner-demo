#pragma once

#include "CoreMinimal.h"

class APlayerController;
class UCanvas;

struct FRiverTouch
{
    static bool IsEnabled();
    static float HudScale(FVector2D Pixels);
    void Poll(APlayerController* PC, bool bActive);
    void Draw(APlayerController* PC, UCanvas* Canvas, bool bPrint) const;

    FVector2D Move = FVector2D::ZeroVector; // right, forward
    FVector2D Look = FVector2D::ZeroVector; // yaw, pitch (degrees this frame)
    bool bFire = false;
    bool bZoom = false;
    bool bSprint = false;
    bool bJumpPressed = false;
    bool bJumpReleased = false;
    bool bReloadPressed = false;

private:
    enum class EControl : uint8 { Free, Blocked, Stick, Pan, Fire, Zoom, Jump, Reload };
    struct FContact
    {
        EControl Control = EControl::Free;
        FVector2D Last = FVector2D::ZeroVector;
    };
    FContact Contacts[11]; // Ten touch indices plus the desktop preview pointer.
    FIntPoint ViewSize = FIntPoint::ZeroValue;
    FVector2D StickCenter = FVector2D::ZeroVector;
    double LastPoll = 0.0;
    bool bJumpHeld = false;
    bool bReloadHeld = false;
    bool bStickHeld = false;
};
