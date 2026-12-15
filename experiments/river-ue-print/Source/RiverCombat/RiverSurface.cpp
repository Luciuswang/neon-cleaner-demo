#include "RiverSurface.h"

#include "Chaos/TriangleMeshImplicitObject.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "PhysicsEngine/BodySetup.h"
#include "ProceduralMeshComponent.h"
#include "RiverGame.h"

namespace
{
    using ESurface = ERiverSurface;
    const FName CreekTag(TEXT("AW_LiveCreek"));
    const FName VillageTag(TEXT("AV_VillageFinish"));
    const FName StoneTag(TEXT("AS_Schist"));

    // Gameplay surface identity is independent of the local player's colour scheme.
    FName OriginalName(const UMaterialInterface* Material)
    {
        if (!Material) return NAME_None;
        static const TMap<FName,FName> Sources = []
        {
            struct FPair { const TCHAR* Source; const TCHAR* Printed; };
            static const FPair Pairs[] = {
                #include "RiverSurfacePairs.inl"
            };
            TMap<FName,FName> Result;
            for (const auto& Pair : Pairs)
                Result.Add(FName(FCString::Strrchr(Pair.Printed, TEXT('.')) + 1),
                           FName(FCString::Strrchr(Pair.Source, TEXT('.')) + 1));
            return Result;
        }();
        if (const FName* Name = Sources.Find(Material->GetFName())) return *Name;
        return Material->GetFName();
    }

    const UStaticMesh* MeshOf(const UPrimitiveComponent* Component)
    {
        const auto* Static = Cast<UStaticMeshComponent>(Component);
        return Static ? Static->GetStaticMesh() : nullptr;
    }

    ESurface Identify(FString Name)
    {
        Name.ToLowerInline();
        // Avoid matching the project / package prefix "River" as water.
        if (Name.Contains(TEXT("livecreek")) || Name.Contains(TEXT("shoalwater")) ||
            Name.Contains(TEXT("rivershallows")) || Name.Contains(TEXT("rivercurrent")) ||
            Name == TEXT("water") || Name == TEXT("m_water")) return ESurface::Water;
        if (Name.Contains(TEXT("floodplain")) || Name.Contains(TEXT("creekbendintegrated")) ||
            Name.Contains(TEXT("riverbed")) || Name.Contains(TEXT("soil")) || Name.Contains(TEXT("mud")) ||
            Name.Contains(TEXT("terrain")) || Name.Contains(TEXT("gravel")) || Name == TEXT("m_forest"))
            return ESurface::Soil;
        if (Name.Contains(TEXT("stone")) || Name.Contains(TEXT("slate")) || Name.Contains(TEXT("rock")) ||
            Name.Contains(TEXT("fittedbankwalls")) || Name.Contains(TEXT("conceptwall"))) return ESurface::Stone;
        if (Name.Contains(TEXT("deck")) || Name.Contains(TEXT("timber")) || Name.Contains(TEXT("wood")) ||
            Name.Contains(TEXT("plank")) || Name.Contains(TEXT("bark")) || Name.Contains(TEXT("teak")))
            return ESurface::Wood;
        if (Name.Contains(TEXT("brick")) || Name.Contains(TEXT("ruinmasonry")) || Name.Contains(TEXT("limewash")) ||
            Name.Contains(TEXT("clay")) || Name.Contains(TEXT("roof")) || Name.StartsWith(TEXT("broken_")))
            return ESurface::Brick;
        if (Name.Contains(TEXT("metal")) || Name.StartsWith(TEXT("iron")) || Name.Contains(TEXT("_iron")) ||
            Name.Contains(TEXT("steel")))
            return ESurface::Metal;
        if (Name.Contains(TEXT("leaf")) || Name.Contains(TEXT("foliage")) || Name.Contains(TEXT("grass")) ||
            Name.Contains(TEXT("fern")) || Name.Contains(TEXT("canopy")) || Name.Contains(TEXT("understory")) ||
            Name.Contains(TEXT("banana")) || Name.Contains(TEXT("forestcrown"))) return ESurface::Foliage;
        return ESurface::Air; // No match. Only a real miss stays Air.
    }

    // astra_village.Batch.face packs the finish in UV1.x. Iron fasteners
    // share the fired clay shader but have their own linear vertex dye.
    ESurface VillageFinish(const FProcMeshVertex& Vertex)
    {
        if (Vertex.UV1.X < .5) return ESurface::Wood;
        if (Vertex.UV1.X > 2.5) return ESurface::Brick; // Grey fired roof tiles.
        if (Vertex.UV1.X > 1.5 && Vertex.Color.R < 14 && Vertex.Color.G < 14 && Vertex.Color.B < 14)
            return ESurface::Metal;
        return ESurface::Brick;
    }
}

ERiverSurface RiverSurface::Resolve(const FHitResult& Hit)
{
    if (!Hit.bBlockingHit) return ESurface::Air;
    const AActor* Actor = Hit.GetActor();
    if (Cast<ARiverFighter>(Actor)) return ESurface::Flesh;
    const UPrimitiveComponent* Component = Hit.GetComponent();
    if (Component)
        for (FName Tag : Component->ComponentTags)
            if (const ESurface Type = Identify(Tag.ToString()); Type != ESurface::Air) return Type;
    if (Actor)
        for (FName Tag : Actor->Tags)
            if (const ESurface Type = Identify(Tag.ToString()); Type != ESurface::Air) return Type;

    const UStaticMesh* Mesh = MeshOf(Component);
    const UMaterialInterface* Material = Component && Component->GetNumMaterials() ? Component->GetMaterial(0) : nullptr;
    // build_village uses Cube + M_Stone for the brick/limewash house cores.
    // The invisible bank blockers are WeatheredStone + creek slate instead.
    const FName GameplayName = OriginalName(Material);
    if (Mesh && Material && Mesh->GetFName() == TEXT("Cube") && GameplayName == TEXT("M_Stone"))
        return ESurface::Brick;
    if (const ESurface Type = Identify(GetNameSafe(Mesh)); Type != ESurface::Air) return Type;
    if (const ESurface Type = Identify(GameplayName.ToString()); Type != ESurface::Air) return Type;
    if (const ESurface Type = Identify(GetNameSafe(Component)); Type != ESurface::Air) return Type;
    if (const ESurface Type = Identify(GetNameSafe(Actor)); Type != ESurface::Air) return Type;
    return ESurface::Stone;
}

// Static, world-local acceleration over nonblocking art layers.
// Authored indices already group adjacent creek rows and village beams.
// Store only bounds and index ranges, never duplicate mesh data or cook collision.
struct FRiverSurfaceIndex
{
    struct FNode
    {
        FBox Bounds{ForceInit};
        int32 First = 0;
        int32 Count = 0;
        int32 Skip = 0;
    };

    struct FLayer
    {
        TWeakObjectPtr<UProceduralMeshComponent> Component;
        bool bWater = false;
        TArray<FNode> Nodes;

        int32 Build(const FProcMeshSection& Section, int32 First, int32 Count)
        {
            const int32 Index = Nodes.AddDefaulted();
            if (Count <= 24 * 3)
            {
                FNode& Leaf = Nodes[Index];
                Leaf.First = First;
                Leaf.Count = Count;
                for (int32 I = First; I < First + Count; ++I)
                    Leaf.Bounds += Section.ProcVertexBuffer[Section.ProcIndexBuffer[I]].Position;
            }
            else
            {
                const int32 Half = (Count / 6) * 3;
                const int32 Left = Build(Section, First, Half);
                const int32 Right = Build(Section, First + Half, Count - Half);
                Nodes[Index].Bounds = Nodes[Left].Bounds + Nodes[Right].Bounds;
            }
            Nodes[Index].Skip = Nodes.Num();
            return Index;
        }

        bool Intersect(const FVector& Eye, FVector& Point, FVector& Normal, ESurface& Type,
            ESurface Filter = ESurface::Air) const
        {
            UProceduralMeshComponent* Mesh = Component.Get();
            const FProcMeshSection* Section = Mesh ? Mesh->GetProcMeshSection(0) : nullptr;
            if (!Section || !Section->bSectionVisible || !Mesh->IsVisible()) return false;
            const FTransform& Transform = Mesh->GetComponentTransform();
            const FVector Start = Transform.InverseTransformPosition(Eye);
            FVector End = Transform.InverseTransformPosition(Point);
            const FVector Delta = End - Start;
            const FVector Inverse = Delta.Reciprocal();
            bool bFound = false;
            for (int32 N = 0; N < Nodes.Num();)
            {
                const FNode& Node = Nodes[N];
                if (!FMath::LineBoxIntersection(Node.Bounds, Start, End, Delta, Inverse))
                {
                    N = Node.Skip;
                    continue;
                }
                ++N;
                const auto& Vertices = Section->ProcVertexBuffer;
                const auto& Indices = Section->ProcIndexBuffer;
                for (int32 I = Node.First; I < Node.First + Node.Count; I += 3)
                {
                    const auto& A = Vertices[Indices[I]];
                    if (Filter != ESurface::Air && Filter != (bWater ? ESurface::Water : VillageFinish(A))) continue;
                    const FVector& B = Vertices[Indices[I+1]].Position;
                    const FVector& C = Vertices[Indices[I+2]].Position;
                    FVector Contact, Face;
                    if (!FMath::SegmentTriangleIntersection(Start, End, A.Position, B, C, Contact, Face)) continue;
                    // SegmentTriangleIntersection allows a small overrun at both ends.
                    if (((Contact - Start) | Delta) <= 0. || ((Contact - End) | Delta) > 0.) continue;
                    End = Contact;
                    Point = Transform.TransformPosition(Contact);
                    Normal = (Transform.TransformVector(C - A.Position) ^ Transform.TransformVector(B - A.Position)).GetSafeNormal();
                    if ((Normal | (Point - Eye)) > 0.) Normal = -Normal;
                    Type = bWater ? ESurface::Water : VillageFinish(A);
                    bFound = true;
                }
            }
            return bFound;
        }
    };

    // The authored static meshes have collision disabled on the component.
    // Query the asset's existing complex triangle BVH directly in local space.
    struct FStone
    {
        TWeakObjectPtr<UStaticMeshComponent> Component;
        FTransform Transform;
        FBox Bounds;
        bool bWall;
    };
    TArray<FStone> Stones;
    TArray<FLayer> Layers;

    UPrimitiveComponent* TraceStone(const FVector& A, FVector& B, FVector& Normal, bool bWallsOnly = false) const
    {
        UPrimitiveComponent* Result = nullptr;
        const FVector Delta = B - A;
        const FVector Inverse = Delta.Reciprocal();
        for (const FStone& Stone : Stones)
        {
            if ((bWallsOnly && !Stone.bWall) || !FMath::LineBoxIntersection(Stone.Bounds, A, B, Delta, Inverse)) continue;
            auto* Mesh = Stone.Component.Get();
            if (!Mesh || !Mesh->IsVisible() || !Mesh->GetStaticMesh()) continue;
            const auto* Body = Mesh->GetStaticMesh()->GetBodySetup();
            if (!Body) continue;
            const FTransform& T = Stone.Transform;
            const FVector Start = T.InverseTransformPosition(A);
            const FVector Ray = T.InverseTransformPosition(B) - Start;
            Chaos::FReal Distance = Ray.Size();
            if (Distance <= UE_SMALL_NUMBER) continue;
            const FVector Direction = Ray / Distance;
            for (const auto& Triangles : Body->TriMeshGeometries)
            {
                Chaos::FReal Time;
                Chaos::FVec3 Contact, Face;
                int32 FaceIndex;
                if (!Triangles || !Triangles->Raycast(Start, Direction, Distance, 0., Time, Contact, Face, FaceIndex)
                    || Time <= 0. || Time > Distance) continue;
                Distance = Time;
                B = T.TransformPosition(Contact);
                Normal = T.TransformVectorNoScale(FVector(Face) / T.GetScale3D()).GetSafeNormal();
                if ((Normal | Delta) > 0.) Normal = -Normal;
                Result = Mesh;
            }
        }
        return Result;
    }

    explicit FRiverSurfaceIndex(const UWorld* World)
    {
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            if (It->ActorHasTag(StoneTag))
            {
                TInlineComponentArray<UStaticMeshComponent*> Parts;
                It->GetComponents(Parts);
                for (auto* Part : Parts)
                {
                    const UStaticMesh* Asset = Part->GetStaticMesh();
                    if (!Asset || !Part->IsVisible() || !Asset->GetBodySetup()) continue;
                    auto* Body = Asset->GetBodySetup();
                    Body->CreatePhysicsMeshes();
                    if (Body->TriMeshGeometries.IsEmpty()) continue;
                    auto* Instances = Cast<UInstancedStaticMeshComponent>(Part);
                    const int32 Count = Instances ? Instances->GetInstanceCount() : 1;
                    const FBox LocalBox = Asset->GetBoundingBox();
                    for (int32 I = 0; I < Count; ++I)
                    {
                        FTransform T = Part->GetComponentTransform();
                        if (Instances && !Instances->GetInstanceTransform(I, T, true)) continue;
                        if (T.GetScale3D().GetAbsMin() <= UE_SMALL_NUMBER) continue;
                        Stones.Add(FStone{Part, T, LocalBox.TransformBy(T), !Instances});
                    }
                }
                continue;
            }
            const bool bWater = It->ActorHasTag(CreekTag);
            if (!bWater && !It->ActorHasTag(VillageTag)) continue;
            auto* Mesh = It->FindComponentByClass<UProceduralMeshComponent>();
            const auto* Section = Mesh ? Mesh->GetProcMeshSection(0) : nullptr;
            if (!Section || !Section->bSectionVisible || !Mesh->IsVisible()) continue;
            int32 Count = Section->ProcIndexBuffer.Num();
            // astra_water: Z = -18 + .45 cm plus baked crests. Use the exact
            // winding shoreline and slopes, excluding detached spray (U = -12).
            if (bWater)
                while (Count >= 3 && Section->ProcVertexBuffer[Section->ProcIndexBuffer[Count-3]].UV0.X < -10.)
                    Count -= 3;
            if (Count < 3 || Count % 3 != 0) continue;
            FLayer& Layer = Layers.AddDefaulted_GetRef();
            Layer.Component = Mesh;
            Layer.bWater = bWater;
            Layer.Build(*Section, 0, Count);
            if (bWater && FParse::Param(FCommandLine::Get(), TEXT("RiverCheck")))
                UE_LOG(LogTemp, Display, TEXT("RiverCheck AW_LiveCreek triangles=%d bounds=%s"),
                    Count / 3, *Layer.Nodes[0].Bounds.ToString());
        }
        if (FParse::Param(FCommandLine::Get(), TEXT("RiverCheck")))
        {
            int32 Walls = 0;
            for (const auto& Stone : Stones) Walls += Stone.bWall;
            UE_LOG(LogTemp, Display, TEXT("RiverCheck AS_Schist indexed=%d walls=%d"), Stones.Num(), Walls);
        }
    }
};

static TSharedPtr<FRiverSurfaceIndex> IndexForWorld(const UWorld* World)
{
    // All queries run on the game thread. Clients build once on their first mark.
    static TMap<TWeakObjectPtr<const UWorld>, TSharedPtr<FRiverSurfaceIndex>> Cache;
    // Purge stale PIE worlds on the next map load. Do not leave a global
    // callback pointing into an unloaded game module after a hot reload.
    if (auto* Existing = Cache.Find(World)) return *Existing;
    for (auto It = Cache.CreateIterator(); It; ++It)
        if (!It.Key().IsValid()) It.RemoveCurrent();
    auto& Entry = Cache.FindOrAdd(World);
    if (!Entry) Entry = MakeShared<FRiverSurfaceIndex>(World);
    return Entry;
}

bool RiverSurface::Support(const UWorld* World, ERiverSurface Type, const FVector& A, const FVector& B,
    FVector& Point, FVector& Normal, UPrimitiveComponent*& Component)
{
    Component = nullptr;
    if (!World || A.Equals(B) || Type == ESurface::Air || Type == ESurface::Soil ||
        Type == ESurface::Flesh || Type == ESurface::Foliage) return false;
    const auto Index = IndexForWorld(World);
    FVector End = B;
    if (Type == ESurface::Stone)
        Component = Index->TraceStone(A, End, Normal);
    else
        for (const auto& Layer : Index->Layers)
        {
            if (Layer.bWater != (Type == ESurface::Water)) continue;
            ESurface Found = Type;
            if (Layer.Intersect(A, End, Normal, Found, Type)) Component = Layer.Component.Get();
        }
    if (!Component) return false;
    Point = End;
    return true;
}

void ARiverMode::StartPlay()
{
    SurfaceIndex = IndexForWorld(GetWorld());
    Super::StartPlay();
}

ERiverSurface ARiverMode::ResolveImpact(const FHitResult& Hit, const FVector& Eye, FVector& Point, FVector& Normal) const
{
    ESurface Type = RiverSurface::Resolve(Hit);
    const UPrimitiveComponent* Visible = Hit.GetComponent();
    const bool bFighter = Type == ESurface::Flesh;
    if (SurfaceIndex)
    {
        const UStaticMesh* Asset = MeshOf(Visible);
        if (Asset && Asset->GetFName() == TEXT("TimberHut"))
        {
            FHitResult Detail;
            const FCollisionQueryParams Query(SCENE_QUERY_STAT(RiverHutFinish), true);
            if (Hit.GetComponent()->LineTraceComponent(Detail, Eye, Hit.TraceEnd, Query) &&
                !Detail.bStartPenetrating && !Detail.ImpactNormal.IsNearlyZero())
            {
                Point = Detail.ImpactPoint;
                Normal = Detail.ImpactNormal;
            }
        }
        if (!bFighter)
        {
            // A rounded hidden blocker can protrude in front of the visible wall.
            // Allow a small overrun exclusively for its replacement stone face.
            if (Asset && Asset->GetFName() == TEXT("WeatheredStone"))
            {
                FVector Probe = Point + (Point - Eye).GetSafeNormal() * 65.;
                if (auto* Wall = SurfaceIndex->TraceStone(Eye, Probe, Normal, true))
                {
                    Point = Probe;
                    Visible = Wall;
                    Type = ESurface::Stone;
                }
            }
            if (auto* Stone = SurfaceIndex->TraceStone(Eye, Point, Normal))
            {
                Visible = Stone;
                Type = ESurface::Stone;
            }
        }
        for (const auto& Layer : SurfaceIndex->Layers)
        {
            // Keep character contacts through decorative trim. A submerged
            // contact still produces the splash at the first water crossing.
            if (bFighter && !Layer.bWater) continue;
            if (Layer.Intersect(Eye, Point, Normal, Type)) Visible = Layer.Component.Get();
        }
    }
    static const bool bCheck = FParse::Param(FCommandLine::Get(), TEXT("RiverCheck"));
    if (bCheck)
    {
        static uint8 Examples[static_cast<int32>(ESurface::Foliage) + 1] = {};
        uint8& Logged = Examples[static_cast<int32>(Type)];
        if (Logged < 4)
        {
            ++Logged;
            UE_LOG(LogTemp, Display, TEXT("RiverCheck impact type=%s point=(%s) normal=(%s) actor=%s component=%s mesh=%s material=%s visible=%s visualMesh=%s"),
                *StaticEnum<ERiverSurface>()->GetNameStringByValue(static_cast<int64>(Type)), *Point.ToString(), *Normal.ToString(),
                *GetNameSafe(Hit.GetActor()), *GetNameSafe(Hit.GetComponent()), *GetNameSafe(MeshOf(Hit.GetComponent())),
                *GetNameSafe(Visible && Visible->GetNumMaterials() ? Visible->GetMaterial(0) : nullptr),
                *GetNameSafe(Visible ? Visible->GetOwner() : nullptr), *GetNameSafe(MeshOf(Visible)));
        }
    }
    return Type;
}
