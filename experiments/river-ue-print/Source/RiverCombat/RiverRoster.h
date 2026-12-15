#pragma once

#include "CoreTypes.h"

class USkeletalMesh;

namespace RiverRoster
{
    constexpr int32 MaxSlots = 8;
    int32 Count();
    USkeletalMesh* Mesh(int32 Id);
    USkeletalMesh* ViewArms(int32 Id);
}
