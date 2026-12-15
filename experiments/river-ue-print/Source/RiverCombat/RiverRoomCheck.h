#pragma once

#include "CoreTypes.h"

class ARiverController;

namespace RiverRoomCheck
{
#if !UE_BUILD_SHIPPING
    void Tick(ARiverController* PC);
#else
    inline void Tick(ARiverController*) {}
#endif
}
