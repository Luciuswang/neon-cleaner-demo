#pragma once

#include "CoreMinimal.h"
#include "RiverSurface.generated.h"

class UWorld;
class UPrimitiveComponent;

// Presentation only. The server decides the hit before any cosmetics run.
UENUM()
enum class ERiverSurface : uint8 { Air, Stone, Brick, Wood, Soil, Water, Metal, Flesh, Foliage };

namespace RiverSurface
{
    ERiverSurface Resolve(const FHitResult& Hit);
    bool Support(const UWorld* World, ERiverSurface Type, const FVector& A, const FVector& B,
        FVector& Point, FVector& Normal, UPrimitiveComponent*& Component);
}
