#include "RiverRoster.h"

#include "Engine/SkeletalMesh.h"
#include "Animation/Skeleton.h"
#include "Misc/PackageName.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/UObjectGlobals.h"

namespace RiverRoster
{
    using FMeshes = TArray<TStrongObjectPtr<USkeletalMesh>>;

    static const FMeshes& LocalMeshes()
    {
        // Probe once on the game thread. A gap ends the roster so slot IDs never shift.
        static const FMeshes Loaded = []
        {
            FMeshes Result;
            for (int32 Slot = 1; Slot <= MaxSlots; ++Slot)
            {
                const FString Name = FString::Printf(TEXT("SK_R%02d"), Slot);
                const FString Package = TEXT("/Game/LocalRoster/") + Name;
                if (!FPackageName::DoesPackageExist(Package)) break;
                const FString Path = Package + TEXT(".") + Name;
                USkeletalMesh* Asset = LoadObject<USkeletalMesh>(nullptr, Path, {}, LOAD_NoWarn | LOAD_Quiet);
                if (!IsValid(Asset) || !Asset->GetSkeleton() || Asset->GetSkeleton()->GetPathName()
                    != TEXT("/Game/Characters/Mannequins/Meshes/SK_Mannequin.SK_Mannequin")) break;
                Result.Emplace(Asset);
            }
            return Result;
        }();
        return Loaded;
    }

    int32 Count()
    {
        return LocalMeshes().Num();
    }

    USkeletalMesh* Mesh(int32 Id)
    {
        if (Id < 0) return nullptr;
        const FMeshes& Loaded = LocalMeshes();
        return Loaded.IsValidIndex(Id) ? Loaded[Id].Get() : nullptr;
    }

    USkeletalMesh* ViewArms(int32 Id)
    {
        const auto* World = Mesh(Id);
        if (!World) return nullptr;
        const FString Name = FString::Printf(TEXT("SK_V%02d"), Id + 1);
        const FString Package = TEXT("/Game/LocalRoster/") + Name;
        if (!FPackageName::DoesPackageExist(Package)) return nullptr;
        auto* Arms = LoadObject<USkeletalMesh>(nullptr, *(Package + TEXT(".") + Name));
        return Arms && Arms->GetSkeleton() == World->GetSkeleton() ? Arms : nullptr;
    }
}
