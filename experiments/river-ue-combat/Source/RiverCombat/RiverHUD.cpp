#include "RiverGame.h"

#include "CanvasItem.h"
#include "CollisionQueryParams.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "InputCoreTypes.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"

namespace RiverHUD
{
    const FLinearColor Ink(0.004f, 0.012f, 0.022f, 0.84f);
    const FLinearColor Glass(0.033f, 0.068f, 0.095f, 0.76f);
    const FLinearColor White(0.94f, 0.98f, 1.f);
    const FLinearColor Mist(0.53f, 0.67f, 0.75f);
    const FLinearColor Red(1.f, 0.105f, 0.085f);
    const FLinearColor TeamColor[] = {{0.04f, 0.85f, 1.f}, {1.f, 0.51f, 0.075f}};
    const TCHAR* const TeamName[] = {TEXT("WEST"), TEXT("EAST")};

    bool HasSeat(const ARiverFighter* Fighter)
    {
        return IsValid(Fighter) && Fighter->Seat >= 0 && Fighter->Seat < 8;
    }

    FString ID(int32 Seat)
    {
        return FString::Printf(TEXT("%s%d"), Seat % 2 ? TEXT("E") : TEXT("W"), Seat / 2 + 1);
    }

    // All geometry and text share a centered 1280 x 720 safe frame.
    struct FFrame
    {
        ARiverHUD& Hud;
        UCanvas& Target;
        TSharedRef<FSlateFontMeasure> Measure;
        float Scale, Left, Top;
        ARiverFighter* Seats[8] = {};
        ARiverFighter* Local;
        ARiverFighter* View;

        FFrame(ARiverHUD& InHud, UCanvas& Surface, APlayerController& PC)
            : Hud(InHud), Target(Surface), Measure(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()),
              Scale(FMath::Min(Surface.ClipX / 1280.f, Surface.ClipY / 720.f)),
              Left(Surface.ClipX * 0.5f - 640.f * Scale), Top(Surface.ClipY * 0.5f - 360.f * Scale),
              Local(Cast<ARiverFighter>(PC.GetPawn())), View(Cast<ARiverFighter>(PC.GetViewTarget()))
        {
            for (TActorIterator<ARiverFighter> It(PC.GetWorld()); It; ++It)
            {
                if (HasSeat(*It)) Seats[It->Seat] = *It;
            }
        }

        void Box(float X, float Y, float W, float H, FLinearColor Color) const
        {
            if (W <= 0.f || H <= 0.f) return;
            Hud.DrawRect(Color, FMath::RoundToFloat(Left + X * Scale), FMath::RoundToFloat(Top + Y * Scale),
                FMath::Max(1.f, W * Scale), FMath::Max(1.f, H * Scale));
        }

        void Line(float X, float Y, float X2, float Y2, FLinearColor Color, float Width = 2.f) const
        {
            Hud.DrawLine(Left + X * Scale, Top + Y * Scale, Left + X2 * Scale, Top + Y2 * Scale,
                Color, FMath::Max(1.f, Width * Scale));
        }

        void Label(const FString& Value, float X, float Y, float Height, FLinearColor Color, float MaxWidth) const
        {
            const FName Face(Height >= 20.f ? TEXT("Bold") : TEXT("Regular"));
            const float Points = FMath::Max(1.f, FMath::RoundToFloat(Height * Scale * 0.67f));
            FSlateFontInfo Style = FCoreStyle::GetDefaultFontStyle(Face, Points);
            const float Width = Measure->Measure(FStringView(Value), Style).X;
            if (Width > MaxWidth * Scale)
            {
                Style.Size = FMath::Max(1.f, FMath::FloorToFloat(Points * MaxWidth * Scale / Width));
            }
            const FVector2D Center(FMath::RoundToFloat(Left + X * Scale), FMath::RoundToFloat(Top + Y * Scale));
            // UE 5.8 checks for a UFont even with a Slate composite font. The override
            // requests glyphs at the final size and keeps the canvas item at 1:1.
            FCanvasTextItem Item(Center, FText::FromString(Value), UEngine::GetLargeFont(), Color);
            Item.SlateFontInfo = Style;
            Item.bCentreX = Item.bCentreY = true;
            Target.DrawItem(Item);
        }

        void AvatarLobby(int32 Count, int32 Humans, bool bHost) const
        {
            const FLinearColor Tint = TeamColor[Local->Seat % 2];
            const int32 Selected = Local->Appearance;
            Box(194, 560, 892, 106, Ink);
            Box(194, 560, 249, 3, TeamColor[0]);
            Box(445, 560, 390, 3, Tint);
            Box(837, 560, 249, 3, TeamColor[1]);
            Box(443, 580, 1, 67, Glass);
            Box(836, 580, 1, 67, Glass);
            Label(TEXT("RIVERFALL"), 319, 600, 36, White, 211);
            Label(TEXT("4v4   /   FIRST TO 5"), 319, 635, 17, Mist, 206);

            const FString Title = Selected >= 0 && Selected < Count
                ? FString::Printf(TEXT("AVATAR   %02d  /  %02d"), Selected + 1, Count)
                : FString(TEXT("SELECT AVATAR"));
            Label(Title, 640, 584, 20, Tint, 296);
            for (int32 Id = 0; Id < Count; ++Id)
            {
                const float X = 640.f + (Id - (Count - 1) * 0.5f) * 42.f;
                const bool bSelected = Selected == Id;
                Box(X - 18, 600, 36, 29, bSelected ? Tint : Glass);
                Label(FString::FromInt(Id + 1), X, 614, 20, bSelected ? Ink : White, 30);
            }
            Label(FString::Printf(TEXT("A / D   OR   LEFT / RIGHT      |      1-%d   SELECT"), Count),
                640, 647, 16, Mist, 354);

            Label(FString::Printf(TEXT("%d / 8  PLAYERS    /    TAB  ROSTER"), Humans), 961, 591, 16, Mist, 220);
            if (bHost)
            {
                Box(862, 612, 82, 30, Tint);
                Label(TEXT("ENTER"), 903, 627, 20, Ink, 70);
                Label(TEXT("TO START"), 1007, 627, 21, White, 108);
            }
            else Label(TEXT("WAITING FOR HOST"), 961, 627, 21, White, 218);
        }

        void Lobby(int32 Count) const
        {
            int32 Humans = 0;
            for (const ARiverFighter* F : Seats)
            {
                if (F && !F->bBot) ++Humans;
            }
            const bool bHost = HasSeat(Local) && Local->Seat == 0 && !Local->bBot;
            if (Count > 0 && HasSeat(Local) && !Local->bBot)
            {
                AvatarLobby(Count, Humans, bHost);
                return;
            }
            Box(350, 548, 580, 108, Ink);
            Box(350, 548, 288, 3, TeamColor[0]);
            Box(642, 548, 288, 3, TeamColor[1]);
            Box(639, 571, 1, 64, Glass);
            Label(TEXT("RIVERFALL"), 494, 590, 43, White, 250);
            Label(TEXT("4v4   /   FIRST TO 5"), 494, 628, 17, Mist, 248);
            Label(FString::Printf(TEXT("%d / 8  PLAYERS     /     TAB  ROSTER"), Humans), 785, 582, 16, Mist, 252);
            if (bHost)
            {
                Box(686, 603, 82, 30, TeamColor[0]);
                Label(TEXT("ENTER"), 727, 618, 20, Ink, 70);
                Label(TEXT("TO START"), 831, 618, 21, White, 112);
            }
            else
            {
                Label(TEXT("WAITING FOR HOST"), 785, 618, 21, White, 248);
            }
        }

        void Header(const ARiverState& State) const
        {
            const int32 Time = FMath::Max(0, FMath::CeilToInt(State.Seconds));
            const bool bFinal = State.Phase == ERiverPhase::Finished;
            const TCHAR* Phase = TEXT("WARMUP");
            if (State.Phase == ERiverPhase::Live) Phase = TEXT("LIVE");
            if (State.Phase == ERiverPhase::Result) Phase = TEXT("RESULT");
            if (bFinal) Phase = TEXT("MATCH");
            Box(578, 20, 124, 62, Ink);
            Label(FString::Printf(TEXT("R%02d   /   %s"), State.Round, Phase), 640, 35, 15, Mist, 110);
            Label(bFinal ? FString(TEXT("FINAL")) : FString::Printf(TEXT("%02d:%02d"), Time / 60, Time % 60),
                640, 59, 33, State.Phase == ERiverPhase::Live && Time <= 10 ? Red : White, 108);
            for (int32 Team = 0; Team < 2; ++Team)
            {
                const float X = Team ? 705.f : 413.f;
                const float Group = X + (Team ? 104.f : 58.f);
                const FLinearColor Tint = TeamColor[Team];
                Box(X, 20, 162, 62, Ink);
                Box(X, 20, 162, 2, Tint);
                Label(FString::FromInt(Team ? State.East : State.West), X + (Team ? 26 : 136), 51, 40, White, 43);
                Label(TeamName[Team], Group, 42, 20, Tint, 90);
                for (int32 Row = 0; Row < 4; ++Row)
                {
                    const ARiverFighter* Fighter = Seats[2 * Row + Team];
                    const float Pip = Group - 44 + 23 * Row;
                    Box(Pip, 60, 19, 5, Fighter && Fighter->IsAlive() ? Tint : Glass);
                    if (Fighter && Fighter == Local) Box(Pip, 68, 19, 2, White);
                }
            }
        }

        void Roster(bool bWaiting, int32 Count) const
        {
            const float SeatX = Count ? 35.f : 43.f;
            const float RoleX = Count ? 99.f : 130.f;
            const float StatusX = Count ? 237.f : 222.f;
            Box(267, 214, 746, 278, Ink);
            Label(TEXT("RIVERFALL     /     4 V 4     /     FIRST TO 5"), 640, 239, 18, White, 510);
            for (int32 Team = 0; Team < 2; ++Team)
            {
                const float X = 282 + 366 * Team;
                const FLinearColor Tint = TeamColor[Team];
                Box(X, 260, 350, 2, Tint);
                Label(TeamName[Team], X + SeatX, 281, 18, Tint, 72);
                Label(TEXT("ROLE"), X + RoleX, 281, 15, Mist, 75);
                if (Count) Label(TEXT("AVATAR"), X + 167, 281, 15, Mist, 59);
                Label(TEXT("STATUS"), X + StatusX, 281, 15, Mist, 82);
                Label(TEXT("KILLS"), X + 310, 281, 15, Mist, 60);
                for (int32 Row = 0; Row < 4; ++Row)
                {
                    const int32 Seat = 2 * Row + Team;
                    const ARiverFighter* F = Seats[Seat];
                    const float Y = 319 + Row * 44;
                    Box(X, Y - 20, 350, 40, Glass);
                    Label(ID(Seat), X + SeatX, Y, 21, Tint, 60);
                    if (!F || (bWaiting && F->bBot))
                    {
                        Label(bWaiting ? TEXT("OPEN") : TEXT("CONNECTING"), X + 176, Y, 15, Mist, 150);
                        continue;
                    }
                    if (F == Local) Box(X, Y - 20, 3, 40, Tint);
                    Label(F == Local ? TEXT("YOU") : F->bBot ? TEXT("BOT") : TEXT("PLAYER"),
                        X + RoleX, Y, 17, F == Local ? Tint : White, Count ? 64 : 78);
                    if (Count)
                    {
                        const FString Avatar = F->Appearance >= 0 && F->Appearance < Count
                            ? FString::Printf(TEXT("%02d"), F->Appearance + 1) : FString(TEXT("-"));
                        Label(Avatar, X + 167, Y, 17, Tint, 48);
                    }
                    if (bWaiting)
                    {
                        Label(Seat == 0 ? TEXT("HOST") : TEXT("JOINED"), X + StatusX, Y, 17, White, 76);
                        Label(TEXT("-"), X + 310, Y, 17, Mist, 55);
                    }
                    else
                    {
                        Label(F->IsAlive() ? TEXT("ALIVE") : TEXT("OUT"), X + StatusX, Y, 17,
                            F->IsAlive() ? White : Mist, 76);
                        Label(FString::FromInt(F->Kills), X + 310, Y, 21, White, 55);
                    }
                }
            }
        }

        void Vitals(const ARiverFighter& F) const
        {
            const int32 Team = F.Seat % 2;
            const FLinearColor Tint = TeamColor[Team];
            const FLinearColor Health = F.HP <= 25 ? Red : White;
            Box(32, 610, 258, 80, Ink);
            Box(32, 610, 3, 80, Tint);
            Label(FString::Printf(TEXT("%s   /   %s"), TeamName[Team], *ID(F.Seat)), 110, 630, 17, Tint, 122);
            Label(FString::Printf(TEXT("SHIELD  %d"), F.Shield), 227, 630, 16, Mist, 100);
            Label(FString::FromInt(F.HP), 78, 662, 36, Health, 64);
            Label(TEXT("HP"), 130, 662, 15, Mist, 29);
            Box(154, 651, 120, 5, Glass);
            Box(154, 651, 120 * FMath::Clamp(F.Shield / 25.f, 0.f, 1.f), 5, Tint);
            Box(154, 661, 120, 10, Glass);
            Box(154, 661, 120 * FMath::Clamp(F.HP / 100.f, 0.f, 1.f), 10, Health);

            const bool bReload = F.ReloadLeft > 0.f;
            const FLinearColor AmmoColor = F.Ammo <= 5 && !bReload ? Red : White;
            Box(1072, 610, 176, 80, Ink);
            Box(1245, 610, 3, 80, Tint);
            Label(FString::Printf(TEXT("%02d"), F.Ammo), 1113, 644, 44, AmmoColor, 63);
            Label(bReload ? TEXT("RELOAD") : TEXT("AMMO"), 1191, 632, 16, Mist, 80);
            Label(bReload ? FString::Printf(TEXT("%.1fs"), F.ReloadLeft) : FString(TEXT("/ 30")),
                1191, 653, 20, bReload ? Tint : White, 78);
            Box(1088, 673, 142, 5, Glass);
            Box(1088, 673, 142 * FMath::Clamp(F.Ammo / 30.f, 0.f, 1.f), 5, bReload ? Tint : AmmoColor);
        }

        void Reticle(const ARiverFighter& F, float Now) const
        {
            const float Hit = FMath::Clamp(1.f - (Now - F.LastHitTime) / 0.22f, 0.f, 1.f);
            const float Hurt = FMath::Clamp(1.f - (Now - F.LastDamageTime) / 0.44f, 0.f, 1.f);
            for (int32 Side : {-1, 1})
            {
                const float X = 640 + 6 * Side, Y = 360 + 6 * Side;
                Line(X, 360, X + 6 * Side, 360, Ink, 4);
                Line(640, Y, 640, Y + 6 * Side, Ink, 4);
                Line(X, 360, X + 6 * Side, 360, White, 1.7f);
                Line(640, Y, 640, Y + 6 * Side, White, 1.7f);
                if (Hit > 0.f)
                {
                    for (int32 V : {-1, 1})
                    {
                        Line(640 + 8 * Side, 360 + 8 * V, 640 + 15 * Side, 360 + 15 * V, Ink, 4 * Hit);
                        Line(640 + 8 * Side, 360 + 8 * V, 640 + 15 * Side, 360 + 15 * V, Red, 2 * Hit);
                    }
                }
                if (Hurt > 0.f)
                {
                    Box(639 + Side * 36, 360 - Hurt * 13, 3, Hurt * 26, Red.CopyWithNewOpacity(Hurt));
                }
            }
            Box(638, 358, 4, 4, Ink);
            Box(639, 359, 2, 2, White);
        }

        void Markers(APlayerController& PC) const
        {
            FVector Eye;
            FRotator Rotation;
            PC.GetPlayerViewPoint(Eye, Rotation);
            const FVector Forward = Rotation.Vector();
            TArray<FVector2D, TInlineAllocator<8>> Placed;
            for (const ARiverFighter* F : Seats)
            {
                if (!F || F == Local || F == View || !F->IsAlive() || F->IsHidden()) continue;
                const FVector Center = F->GetActorLocation();
                const FVector Anchor = Center + FVector(0, 0, 96);
                if (FVector::DotProduct(Center - Eye, Forward) <= 0.) continue;
                const FVector Screen = Hud.Project(Anchor);
                const float X = static_cast<float>((Screen.X - Left) / Scale);
                const float Y = static_cast<float>((Screen.Y - Top) / Scale) - 15.f;
                if (Screen.Z <= 0. || X < 34 || X > 1246 || Y < 100 || Y > 580) continue;
                if (FMath::Abs(X - 640) < 42 && FMath::Abs(Y - 360) < 37) continue;
                if (Placed.ContainsByPredicate([X, Y](const FVector2D& P)
                {
                    return FMath::Abs(P.X - X) < 35 && FMath::Abs(P.Y - Y) < 26;
                })) continue;

                // Check gameplay collision first, then the rendered geometry's complex collision.
                FCollisionQueryParams Query(SCENE_QUERY_STAT(RiverHudVisibility), false, View);
                Query.AddIgnoredActor(F);
                const auto Blocked = [&](const FVector& Point)
                {
                    return PC.GetWorld()->LineTraceTestByChannel(Eye, Point, ECC_Visibility, Query);
                };
                const FVector Chest = Center + FVector(0, 0, 30);
                if (Blocked(Chest)) continue;
                Query.bTraceComplex = true;
                if (Blocked(Chest) || Blocked(Center + FVector(0, 0, 68)) || Blocked(Anchor)) continue;

                Placed.Emplace(X, Y);
                const bool bFriend = F->Seat % 2 == Local->Seat % 2;
                const FLinearColor Tint = bFriend ? TeamColor[F->Seat % 2] : Red;
                Box(X - 16, Y - 10, 32, 20, Ink);
                Label(ID(F->Seat), X, Y, 16, Tint, 27);
                if (bFriend) Box(X - 8, Y + 10, 16, 2, Tint);
                else
                {
                    Line(X - 5, Y + 10, X, Y + 14, Red);
                    Line(X + 5, Y + 10, X, Y + 14, Red);
                }
            }
        }

        void Outcome(const ARiverState& State, bool bBoard) const
        {
            const bool bMatch = State.Phase == ERiverPhase::Finished;
            const int32 Winner = State.Winner;
            const bool bDraw = Winner != 0 && Winner != 1;
            const FLinearColor Tint = bDraw ? Mist : TeamColor[Winner];
            const float Y = bBoard ? 145.f : 282.f;
            const FString Title = bDraw ? FString(TEXT("DRAW")) :
                FString::Printf(TEXT("%s WINS"), TeamName[Winner]);
            Box(454, Y - 43, 372, 86, Ink);
            Box(454, Y - 43, 372, 3, Tint);
            Label(Title, 640, Y - 11, 35, Tint, 340);
            const bool bHost = HasSeat(Local) && Local->Seat == 0;
            Label(bMatch ? (bHost ? TEXT("MATCH OVER     /     ENTER  PLAY AGAIN") :
                TEXT("MATCH OVER     /     WAITING FOR HOST")) : TEXT("ROUND OVER"),
                640, Y + 20, 17, White, 342);
        }
    };
}

void ARiverHUD::DrawHUD()
{
    Super::DrawHUD();
    APlayerController* PC = GetOwningPlayerController();
    if (!PC || !Canvas || Canvas->ClipX <= 0.f || Canvas->ClipY <= 0.f || !GetWorld()) return;
    const ARiverState* State = GetWorld()->GetGameState<ARiverState>();
    if (!State || !FSlateApplication::IsInitialized() || !FSlateApplication::Get().GetRenderer()) return;

    RiverHUD::FFrame Frame(*this, *Canvas, *PC);
    const bool bBoard = PC->IsInputKeyDown(EKeys::Tab);
    const bool bWaiting = State->Phase == ERiverPhase::Waiting;
    const int32 Count = (bBoard || bWaiting) ? State->AvailableAppearances() : 0;
    if (bBoard) Frame.Roster(bWaiting, Count);
    if (bWaiting)
    {
        Frame.Lobby(Count);
        return;
    }
    const bool bLive = State->Phase == ERiverPhase::Live;
    const bool bWarmup = State->Phase == ERiverPhase::Warmup;
    Frame.Header(*State);
    if (!bWarmup && !bLive)
    {
        Frame.Outcome(*State, bBoard);
        return;
    }
    if (!RiverHUD::HasSeat(Frame.Local)) return;
    const bool bAlive = Frame.Local->IsAlive();
    const bool bWatching = !bAlive && RiverHUD::HasSeat(Frame.View) && Frame.View->IsAlive()
        && Frame.View->Seat % 2 == Frame.Local->Seat % 2;
    if (bAlive || bWatching)
    {
        Frame.Vitals(bAlive ? *Frame.Local : *Frame.View);
        if (!bBoard && (bWatching || Frame.View == Frame.Local))
        {
            Frame.Markers(*PC);
            if (bAlive) Frame.Reticle(*Frame.Local, GetWorld()->GetTimeSeconds());
        }
    }
    if (bWarmup)
    {
        Frame.Box(326, 635, 628, 36, RiverHUD::Ink);
        Frame.Label(TEXT("WASD  Move     SHIFT  Sprint     LMB  Fire     R  Reload     TAB  Scores"),
            640, 653, 18, RiverHUD::White, 602);
    }
    else if (!bAlive)
    {
        Frame.Box(458, 632, 364, 42, RiverHUD::Ink);
        Frame.Label(bWatching ? FString::Printf(TEXT("OUT     /     SPECTATING  %s"), *RiverHUD::ID(Frame.View->Seat))
            : FString(TEXT("OUT     /     WAITING FOR NEXT ROUND")), 640, 653, 18, RiverHUD::White, 342);
    }
}
