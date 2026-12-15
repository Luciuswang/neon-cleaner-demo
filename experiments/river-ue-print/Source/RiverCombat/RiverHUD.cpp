#include "RiverGame.h"
#include "RiverLobby.h"
#include "RiverRooms.h"
#include "RiverStyle.h"
#include "RiverTouch.h"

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
    struct FPalette
    {
        FLinearColor Panel, Inset, Control, Hover;
        FLinearColor Text, Muted, Alert;
        FLinearColor Team[2];
    };

    const FPalette OriginalPalette = {
        {.004f, .012f, .022f, .90f}, {.033f, .068f, .095f, .76f},
        {.032f, .073f, .102f, .98f}, {.09f, .19f, .24f},
        {.94f, .98f, 1.f}, {.53f, .67f, .75f}, {1.f, .105f, .085f},
        {{.04f, .85f, 1.f}, {1.f, .51f, .075f}}
    };
    // Warm stock and dark inks. Keep the cool/warm team pairing in both looks.
    const FPalette PrintPalette = {
        {.96f, .862f, .68f, .96f}, {.78f, .69f, .52f, .82f},
        {.73f, .63f, .46f}, {.86f, .76f, .57f},
        {.011f, .018f, .023f}, {.098f, .098f, .082f}, {.57f, .009f, .008f},
        {{.006f, .106f, .157f}, {.28f, .067f, .002f}}
    };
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
        FRiverLobby& UI;
        const bool bPrint;
        const FPalette& Colors;
        TSharedRef<FSlateFontMeasure> Measure;
        float Scale, Left, Top, Footer;
        ARiverFighter* Seats[8] = {};
        ARiverFighter* Local;
        ARiverFighter* View;

        FFrame(ARiverHUD& InHud, UCanvas& Surface, ARiverController& PC)
            : Hud(InHud), Target(Surface), UI(PC.Lobby),
              bPrint(FRiverStyle::IsPrint(PC.GetWorld())), Colors(bPrint ? PrintPalette : OriginalPalette),
              Measure(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()),
              Scale(FRiverTouch::HudScale(FVector2D(Surface.ClipX, Surface.ClipY))),
              Left(Surface.ClipX * 0.5f - 640.f * Scale), Top(Surface.ClipY * 0.5f - 360.f * Scale),
              Footer(556.f + (FRiverTouch::IsEnabled() ? 0.f : Top / Scale)),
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

        using A = ERiverAction;

        void Button(A Action, const FString& Text, float X, float Y, float W, float H,
            bool bPrimary = false, int32 Value = 0, const FString& Address = FString()) const
        {
            FRiverLobby::FButton& B = UI.Buttons.AddDefaulted_GetRef();
            B.Action = Action;
            B.Value = Value;
            B.Address = Address;
            B.Min = FVector2D(Left + X * Scale, Top + Y * Scale);
            B.Max = B.Min + FVector2D(W * Scale, H * Scale);
            const bool bHover = B.Contains(UI.Pointer);
            const FLinearColor Accent = HasSeat(Local) ? Colors.Team[Local->Seat % 2] : Colors.Team[0];
            const FLinearColor Fill = bPrimary ? (bHover ? Colors.Text : Accent)
                : bHover ? Colors.Hover : Colors.Control;
            Box(X, Y, W, H, Fill);
            if (bHover && !bPrimary) Box(X, Y + H - 3, W, 3, Accent);
            Label(Text, X + W * .5f, Y + H * .5f, H >= 60 ? 25 : 21,
                bPrimary ? Colors.Panel.CopyWithNewOpacity(1.f) : Colors.Text, W - 15);
        }

        void StylePicker(float X, float Y, float W) const
        {
            Label(TEXT("STYLE"), X + 31, Y + (UI.bTouch ? 28 : 18), 18, Colors.Text, 62);
            if (!UI.bTouch) Label(TEXT("[F6]"), X + 31, Y + 39, 16, Colors.Muted, 62);
            const float Width = (W - 76.f) * .5f;
            const auto Option = [&](float LeftEdge, const TCHAR* Name, bool bSelected)
            {
                // Only publish the alternative as a target. Tapping the check is a no-op.
                if (!bSelected)
                {
                    Button(A::Style, Name, LeftEdge, Y, Width, 56);
                    return;
                }
                const FLinearColor Mark = Colors.Panel.CopyWithNewOpacity(1.f);
                Box(LeftEdge, Y, Width, 56, Colors.Text);
                Line(LeftEdge + 10, Y + 28, LeftEdge + 15, Y + 33, Mark, 2.5f);
                Line(LeftEdge + 15, Y + 33, LeftEdge + 24, Y + 22, Mark, 2.5f);
                Label(Name, LeftEdge + Width * .5f + 10, Y + 28, 21, Mark, Width - 36);
            };
            Option(X + 70, TEXT("ORIGINAL"), !bPrint);
            Option(X + 76 + Width, TEXT("PRINT"), bPrint);
        }

        void TeamPanel(float X, bool bLocked) const
        {
            int32 People[2] = {};
            for (const ARiverFighter* F : Seats)
                if (HasSeat(F) && !F->bBot) ++People[F->Seat % 2];
            Box(X, 42, 352, 488, Colors.Panel);
            Box(X, 42, 176, 4, Colors.Team[0]);
            Box(X + 176, 42, 176, 4, Colors.Team[1]);
            // A small river mark cut from three parallel strokes.
            for (int32 I = 0; I < 3; ++I)
            {
                const float Y = 73 + 9 * I;
                const FLinearColor Tint = I == 1 ? Colors.Team[1] : Colors.Team[0];
                Line(X + 41, Y + 5, X + 54, Y - 2, Tint, 4);
                Line(X + 53, Y - 2, X + 65, Y + 3, Tint, 4);
                Line(X + 64, Y + 3, X + 77, Y - 4, Tint, 4);
            }
            Label(TEXT("RIVERFALL"), X + 202, 82, 43, Colors.Text, 230);
            Label(TEXT("4v4    /    FIRST TO 5"), X + 176, 120, 19, Colors.Muted, 298);
            Box(X + 16, 143, 320, 37, Colors.Inset);
            Label(FString::Printf(TEXT("%d / 8   PLAYERS"), People[0] + People[1]),
                X + (UI.bTouch ? 176 : 103), 161, 20, Colors.Text, 159);
            if (!UI.bTouch) Label(TEXT("TAB   Roster"), X + 260, 161, 17, Colors.Muted, 136);
            for (int32 T = 0; T < 2; ++T)
            {
                const float Col = X + 16 + T * 164;
                const FLinearColor Tint = Colors.Team[T];
                Label(FString::Printf(TEXT("%s   %d/4"), TeamName[T], People[T]), Col + 78, 203, 21, Tint, 148);
                for (int32 Row = 0; Row < 4; ++Row)
                {
                    const int32 Seat = Row * 2 + T;
                    const ARiverFighter* F = Seats[Seat];
                    const bool bJoined = F && !F->bBot;
                    const bool bYou = bJoined && F == Local;
                    const float Y = 224 + Row * 47;
                    Box(Col, Y, 156, 42, bYou ? Tint.CopyWithNewOpacity(.16f) : Colors.Inset);
                    if (bYou) Box(Col, Y, 3, 42, Tint);
                    Label(ID(Seat), Col + 28, Y + 21, 20, Tint, 41);
                    Label(!bJoined ? TEXT("OPEN") : bYou ? TEXT("YOU") : Seat == 0 ? TEXT("HOST") : TEXT("PLAYER"),
                        Col + 100, Y + 21, bYou ? 21 : 18, bYou ? Tint : bJoined ? Colors.Text : Colors.Muted, 94);
                }
            }
            Label(TEXT("Bots fill open seats"), X + 176, 432, 19, Colors.Muted, 306);
            if (!bLocked) StylePicker(X + 16, 458, 320);
            else Label(bPrint ? TEXT("STYLE   /   PRINT") : TEXT("STYLE   /   ORIGINAL"),
                X + 176, 486, 18, Colors.Muted, 304);
        }

        void Keypad(float X) const
        {
            Label(TEXT("JOIN BY ADDRESS"), X + 160, 74, 23, Colors.Text, 306);
            Box(X, 100, 320, 50, Colors.Inset);
            Label(UI.Address.IsEmpty() ? FString(TEXT("IPv4 or IPv4:port")) : UI.Address + TEXT("_"),
                X + 160, 125, 24, UI.Address.IsEmpty() ? Colors.Muted : Colors.Team[0], 302);
            for (int32 I = 0; I < 9; ++I)
                Button(A::Digit, FString::FromInt(I + 1), X + 82 * (I % 3), 160 + 56 * (I / 3), 74, 50, false, I + 1);
            Button(A::Erase, TEXT("DEL"), X + 246, 160, 74, 50);
            Button(A::Clear, TEXT("CLR"), X + 246, 216, 74, 50);
            Button(A::Port, TEXT(":"), X + 246, 272, 74, 50);
            Button(A::Dot, TEXT("."), X, 328, 74, 52);
            Button(A::Digit, TEXT("0"), X + 82, 328, 156, 52);
            Button(A::Back, TEXT("BACK"), X + 246, 328, 74, 52);
            Button(A::Join, TEXT("JOIN ROOM"), X, 392, 320, 58, true);
        }

        void NetworkPanel(float X, const URiverRooms* Rooms, bool bHost) const
        {
            Box(X - 16, 42, 352, 488, Colors.Panel);
            Box(X - 16, 42, 352, 4, Colors.Team[0]);
            const bool bHome = Hud.GetNetMode() == NM_Standalone;
            const FString Message = Rooms ? Rooms->Status() : FString(TEXT("LAN unavailable"));
            if (Rooms && Rooms->IsConnecting())
            {
                Label(TEXT("CONNECTING"), X + 160, 212, 29, Colors.Text, 300);
                Button(A::Leave, TEXT("CANCEL"), X, 274, 320, 62);
            }
            else if (bHome && UI.bManual)
            {
                Keypad(X);
            }
            else if (bHome)
            {
                Label(TEXT("LOCAL NETWORK"), X + 160, 77, 24, Colors.Text, 310);
                Button(A::Host, UI.bTouch ? TEXT("HOST LAN") : TEXT("HOST LAN    [H]"), X, 106, 320, 60);
                Button(A::Manual, UI.bTouch ? TEXT("JOIN BY IP") : TEXT("JOIN BY IP    [J]"), X, 174, 320, 60);
                const TArray<FString> Nearby = Rooms ? Rooms->Nearby() : TArray<FString>();
                const int32 Pages = FMath::Max(1, (Nearby.Num() + 2) / 3);
                UI.Page = FMath::Clamp(UI.Page, 0, Pages - 1);
                if (Pages > 1)
                {
                    Button(A::Page, TEXT("<"), X, 244, 56, 46, false, -1);
                    Button(A::Page, TEXT(">"), X + 264, 244, 56, 46, false, 1);
                }
                const FString RoomTitle = Pages > 1 ? FString::Printf(TEXT("ROOMS  %d / %d"), UI.Page + 1, Pages)
                    : FString::Printf(TEXT("NEARBY ROOMS   /   %d"), Nearby.Num());
                Label(RoomTitle, X + 160, 267, 19, Colors.Muted, 200);
                if (Nearby.IsEmpty())
                {
                    Label(TEXT("No rooms found yet"), X + 160, 338, 22, Colors.Text, 300);
                    Label(TEXT("Join the same Wi-Fi or enter an IP"), X + 160, 375, 18, Colors.Muted, 310);
                }
                for (int32 Row = 0; Row < 3 && UI.Page * 3 + Row < Nearby.Num(); ++Row)
                {
                    const FString& Endpoint = Nearby[UI.Page * 3 + Row];
                    const TCHAR* const Prefix[] = { TEXT("[Z]   JOIN   "), TEXT("[X]   JOIN   "), TEXT("[C]   JOIN   ") };
                    Button(A::Nearby, (UI.bTouch ? TEXT("JOIN   ") : Prefix[Row]) + Endpoint,
                        X, 296 + 54 * Row, 320, 48, false, Row, Endpoint);
                }
            }
            else
            {
                Label(bHost ? TEXT("LAN HOST") : TEXT("LAN ROOM"), X + 160, 94, 30, Colors.Team[0], 302);
                const auto& URL = Hud.GetWorld()->URL;
                const FString Endpoint = bHost && Rooms ? Rooms->LocalAddress() :
                    FString::Printf(TEXT("%s:%d"), *URL.Host, URL.Port);
                Label(bHost ? TEXT("Share this address") : TEXT("Connected to"), X + 160, 155, 19, Colors.Muted, 294);
                Box(X, 179, 320, 57, Colors.Inset);
                Label(Endpoint, X + 160, 207, 24, Colors.Text, 304);
                if (!bHost)
                {
                    const int32 Team = HasSeat(Local) ? Local->Seat % 2 : 0;
                    bool bFree = false;
                    for (int32 I = 1 - Team; I < 8; I += 2) bFree |= I != 0 && (!Seats[I] || Seats[I]->bBot);
                    if (bFree) Button(A::Switch, UI.bTouch ? TEXT("SWITCH SIDE") : TEXT("SWITCH SIDE    [T]"), X, 281, 320, 62);
                    else Label(TEXT("Other side full"), X + 160, 312, 21, Colors.Muted, 290);
                }
                else Label(TEXT("Host stays in seat W1"), X + 160, 312, 20, Colors.Muted, 296);
                Button(A::Leave, bHost ? TEXT("CLOSE ROOM") : TEXT("LEAVE ROOM"), X, 378, 320, 62);
            }
            if (!Message.IsEmpty() && (!Rooms || !Rooms->IsConnecting()))
                Label(Message, X + 160, 489, 18, Colors.Muted, 316);
        }

        void Lobby(int32 Count) const
        {
            const bool bReady = HasSeat(Local) && !Local->bBot;
            const bool bHost = bReady && Local->Seat == 0;
            const auto* Rooms = Hud.GetWorld()->GetGameInstance<URiverRooms>();
            const bool bBusy = Rooms && Rooms->IsConnecting();
            const bool bLocked = bBusy || UI.bManual;
            TeamPanel(44, bLocked || !bReady);
            NetworkPanel(900, Rooms, bHost);
            Box(44, Footer, 1192, 120, Colors.Panel);
            Box(44, Footer, 1192, 3, bReady ? Colors.Team[Local->Seat % 2] : Colors.Muted);
            if (bLocked)
            {
                Label(bBusy ? TEXT("You can cancel while connecting") : TEXT("Enter the host IP and optional port"),
                    480, Footer + 60, 22, Colors.Text, 738);
            }
            else if (Count > 0 && bReady)
            {
                const int32 Selected = Local->Appearance;
                Label(Selected >= 0 && Selected < Count ? FString::Printf(TEXT("AVATAR   %02d"), Selected + 1)
                    : FString(TEXT("AVATAR")), 171, Footer + 45, 26, Colors.Text, 220);
                Label(UI.bTouch ? TEXT("Tap to select") : FString::Printf(TEXT("A / D    or    1 - %d"), Count),
                    171, Footer + 79, 18, Colors.Muted, 214);
                for (int32 I = 0; I < Count; ++I)
                {
                    const float X = 620.f + (I - (Count - 1) * .5f) * 78.f;
                    Button(A::Avatar, FString::FromInt(I + 1), X - 35, Footer + 25, 70, 70, Selected == I, I);
                }
            }
            else Label(bReady ? TEXT("STANDARD AVATARS") : TEXT("FINDING YOUR SEAT"), 480, Footer + 60, 23, Colors.Muted, 600);
            if (bHost && !bLocked)
            {
                Button(A::Start, UI.bTouch ? TEXT("START MATCH") : TEXT("START    [ENTER]"), 960, Footer + 24, 253, 72, true);
            }
            else Label(bBusy ? TEXT("CONNECTING") : UI.bManual ? TEXT("ENTER ADDRESS") : TEXT("WAITING FOR HOST"),
                1086, Footer + 60, 21, Colors.Muted, 240);
        }

        void MatchActions(bool bMatchOver) const
        {
            if (bMatchOver)
            {
                Box(386, 527, 508, 169, Colors.Panel);
                Button(A::Leave, TEXT("HOME"), 401, 542, 177, 65);
                if (HasSeat(Local) && Local->Seat == 0)
                    Button(A::Start, UI.bTouch ? TEXT("PLAY AGAIN") : TEXT("PLAY AGAIN   [ENTER]"), 590, 542, 289, 65, true);
                else Label(TEXT("WAITING FOR HOST"), 734, 574, 21, Colors.Muted, 265);
                StylePicker(401, 625, 478);
            }
            else if (UI.bMenu)
            {
                // Keep the picker inside the modal, outside the live touch layout.
                Box(397, 216, 486, 288, Colors.Panel.CopyWithNewOpacity(1.f));
                Box(397, 216, 243, 4, Colors.Team[0]);
                Box(640, 216, 243, 4, Colors.Team[1]);
                Label(TEXT("MATCH MENU"), 640, 258, 30, Colors.Text, 442);
                StylePicker(419, 292, 442);
                Button(A::Leave, TEXT("HOME"), 419, 377, 211, 66);
                Button(A::Back, TEXT("RESUME"), 650, 377, 211, 66, true);
                Label(Hud.GetNetMode() == NM_ListenServer ? TEXT("Going home closes the room for everyone.")
                    : TEXT("The match is still running."), 640, 474, 19, Colors.Muted, 442);
            }
            else if (UI.bTouch) Button(A::Menu, TEXT("MENU"), 60, 28, 122, 60);
            else
            {
                Box(44, 28, 263, 46, Colors.Panel);
                Label(TEXT("ESC"), 73, 51, 16, Colors.Muted, 42);
                Label(TEXT("MENU"), 125, 51, 20, Colors.Text, 64);
                Box(168, 38, 1, 26, Colors.Inset);
                Label(TEXT("F6"), 191, 51, 16, Colors.Muted, 32);
                Label(bPrint ? TEXT("PRINT") : TEXT("ORIGINAL"), 251, 51, 20, Colors.Text, 86);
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
            Box(578, 20, 124, 62, Colors.Panel);
            Label(FString::Printf(TEXT("R%02d   /   %s"), State.Round, Phase), 640, 35, 15, Colors.Muted, 110);
            Label(bFinal ? FString(TEXT("FINAL")) : FString::Printf(TEXT("%02d:%02d"), Time / 60, Time % 60),
                640, 59, 33, State.Phase == ERiverPhase::Live && Time <= 10 ? Colors.Alert : Colors.Text, 108);
            for (int32 Team = 0; Team < 2; ++Team)
            {
                const float X = Team ? 705.f : 413.f;
                const float Group = X + (Team ? 104.f : 58.f);
                const FLinearColor Tint = Colors.Team[Team];
                Box(X, 20, 162, 62, Colors.Panel);
                const float ScoreX = X + (Team ? 0 : 110);
                Box(ScoreX, 20, 52, 62, Tint);
                Label(FString::FromInt(Team ? State.East : State.West), ScoreX + 26, 51, 40,
                    Colors.Panel.CopyWithNewOpacity(1.f), 43);
                Label(TeamName[Team], Group, 42, 20, Tint, 90);
                for (int32 Row = 0; Row < 4; ++Row)
                {
                    const ARiverFighter* Fighter = Seats[2 * Row + Team];
                    const float Pip = Group - 44 + 23 * Row;
                    Box(Pip, 60, 19, 5, Fighter && Fighter->IsAlive() ? Tint : Colors.Inset);
                    if (Fighter && Fighter == Local) Box(Pip, 68, 19, 2, Colors.Text);
                }
            }
        }

        void Roster(bool bWaiting, int32 Count) const
        {
            const float SeatX = Count ? 35.f : 43.f;
            const float RoleX = Count ? 99.f : 130.f;
            const float StatusX = Count ? 237.f : 222.f;
            Box(267, 214, 746, 278, Colors.Panel);
            Label(TEXT("RIVERFALL     /     4 V 4     /     FIRST TO 5"), 640, 239, 18, Colors.Text, 510);
            for (int32 Team = 0; Team < 2; ++Team)
            {
                const float X = 282 + 366 * Team;
                const FLinearColor Tint = Colors.Team[Team];
                Box(X, 260, 350, 2, Tint);
                Label(TeamName[Team], X + SeatX, 281, 18, Tint, 72);
                Label(TEXT("ROLE"), X + RoleX, 281, 15, Colors.Muted, 75);
                if (Count) Label(TEXT("AVATAR"), X + 167, 281, 15, Colors.Muted, 59);
                Label(TEXT("STATUS"), X + StatusX, 281, 15, Colors.Muted, 82);
                Label(TEXT("KILLS"), X + 310, 281, 15, Colors.Muted, 60);
                for (int32 Row = 0; Row < 4; ++Row)
                {
                    const int32 Seat = 2 * Row + Team;
                    const ARiverFighter* F = Seats[Seat];
                    const float Y = 319 + Row * 44;
                    Box(X, Y - 20, 350, 40, Colors.Inset);
                    Label(ID(Seat), X + SeatX, Y, 21, Tint, 60);
                    if (!F || (bWaiting && F->bBot))
                    {
                        Label(bWaiting ? TEXT("OPEN") : TEXT("CONNECTING"), X + 176, Y, 15, Colors.Muted, 150);
                        continue;
                    }
                    if (F == Local) Box(X, Y - 20, 3, 40, Tint);
                    Label(F == Local ? TEXT("YOU") : F->bBot ? TEXT("BOT") : TEXT("PLAYER"),
                        X + RoleX, Y, 17, F == Local ? Tint : Colors.Text, Count ? 64 : 78);
                    if (Count)
                    {
                        const FString Avatar = F->Appearance >= 0 && F->Appearance < Count
                            ? FString::Printf(TEXT("%02d"), F->Appearance + 1) : FString(TEXT("-"));
                        Label(Avatar, X + 167, Y, 17, Tint, 48);
                    }
                    if (bWaiting)
                    {
                        Label(Seat == 0 ? TEXT("HOST") : TEXT("JOINED"), X + StatusX, Y, 17, Colors.Text, 76);
                        Label(TEXT("-"), X + 310, Y, 17, Colors.Muted, 55);
                    }
                    else
                    {
                        Label(F->IsAlive() ? TEXT("ALIVE") : TEXT("OUT"), X + StatusX, Y, 17,
                            F->IsAlive() ? Colors.Text : Colors.Muted, 76);
                        Label(FString::FromInt(F->Kills), X + 310, Y, 21, Colors.Text, 55);
                    }
                }
            }
        }

        void Vitals(const ARiverFighter& F) const
        {
            const int32 Team = F.Seat % 2;
            const FLinearColor Tint = Colors.Team[Team];
            const FLinearColor Health = F.HP <= 25 ? Colors.Alert : Colors.Text;
            Box(32, 610, 258, 80, Colors.Panel);
            Box(32, 610, 3, 80, Tint);
            Label(FString::Printf(TEXT("%s   /   %s"), TeamName[Team], *ID(F.Seat)), 110, 630, 17, Tint, 122);
            Label(FString::Printf(TEXT("SHIELD  %d"), F.Shield), 227, 630, 16, Colors.Muted, 100);
            Label(FString::FromInt(F.HP), 78, 662, 36, Health, 64);
            Label(TEXT("HP"), 130, 662, 15, Colors.Muted, 29);
            Box(154, 651, 120, 5, Colors.Inset);
            Box(154, 651, 120 * FMath::Clamp(F.Shield / 25.f, 0.f, 1.f), 5, Tint);
            Box(154, 661, 120, 10, Colors.Inset);
            Box(154, 661, 120 * FMath::Clamp(F.HP / 100.f, 0.f, 1.f), 10, Health);

            const bool bReload = F.ReloadLeft > 0.f;
            const FLinearColor AmmoColor = F.Ammo <= 5 && !bReload ? Colors.Alert : Colors.Text;
            Box(1072, 610, 176, 80, Colors.Panel);
            Box(1245, 610, 3, 80, Tint);
            Label(FString::Printf(TEXT("%02d"), F.Ammo), 1113, 644, 44, AmmoColor, 63);
            Label(bReload ? TEXT("RELOAD") : TEXT("AMMO"), 1191, 632, 16, Colors.Muted, 80);
            Label(bReload ? FString::Printf(TEXT("%.1fs"), F.ReloadLeft) : FString(TEXT("/ 30")),
                1191, 653, 20, bReload ? Tint : Colors.Text, 78);
            Box(1088, 673, 142, 5, Colors.Inset);
            Box(1088, 673, 142 * FMath::Clamp(F.Ammo / 30.f, 0.f, 1.f), 5, bReload ? Tint : AmmoColor);
        }

        void Reticle(const ARiverFighter& F, float Now) const
        {
            const float Hit = FMath::Clamp(1.f - (Now - F.LastHitTime) / 0.22f, 0.f, 1.f);
            const float Hurt = FMath::Clamp(1.f - (Now - F.LastDamageTime) / 0.44f, 0.f, 1.f);
            for (int32 Side : {-1, 1})
            {
                const float X = 640 + 6 * Side, Y = 360 + 6 * Side;
                Line(X, 360, X + 6 * Side, 360, Colors.Panel, 4);
                Line(640, Y, 640, Y + 6 * Side, Colors.Panel, 4);
                Line(X, 360, X + 6 * Side, 360, Colors.Text, 1.7f);
                Line(640, Y, 640, Y + 6 * Side, Colors.Text, 1.7f);
                if (Hit > 0.f)
                {
                    for (int32 V : {-1, 1})
                    {
                        Line(640 + 8 * Side, 360 + 8 * V, 640 + 15 * Side, 360 + 15 * V, Colors.Panel, 4 * Hit);
                        Line(640 + 8 * Side, 360 + 8 * V, 640 + 15 * Side, 360 + 15 * V, Colors.Alert, 2 * Hit);
                    }
                }
                if (Hurt > 0.f)
                {
                    Box(639 + Side * 36, 360 - Hurt * 13, 3, Hurt * 26, Colors.Alert.CopyWithNewOpacity(Hurt));
                }
            }
            Box(638, 358, 4, 4, Colors.Panel);
            Box(639, 359, 2, 2, Colors.Text);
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
                const FLinearColor Tint = bFriend ? Colors.Team[F->Seat % 2] : Colors.Alert;
                Box(X - 16, Y - 10, 32, 20, Colors.Panel);
                Label(ID(F->Seat), X, Y, 16, Tint, 27);
                if (bFriend) Box(X - 8, Y + 10, 16, 2, Tint);
                else
                {
                    Line(X - 5, Y + 10, X, Y + 14, Colors.Alert);
                    Line(X + 5, Y + 10, X, Y + 14, Colors.Alert);
                }
            }
        }

        void Outcome(const ARiverState& State, bool bBoard) const
        {
            const bool bMatch = State.Phase == ERiverPhase::Finished;
            const int32 Winner = State.Winner;
            const bool bDraw = Winner != 0 && Winner != 1;
            const FLinearColor Tint = bDraw ? Colors.Muted : Colors.Team[Winner];
            const float Y = bBoard ? 145.f : 282.f;
            const FString Title = bDraw ? FString(TEXT("DRAW")) :
                FString::Printf(TEXT("%s WINS"), TeamName[Winner]);
            Box(454, Y - 43, 372, 86, Colors.Panel);
            Box(454, Y - 43, 372, 3, Tint);
            Label(Title, 640, Y - 11, 35, Tint, 340);
            Label(bMatch ? TEXT("MATCH OVER") : TEXT("ROUND OVER"),
                640, Y + 20, 17, Colors.Text, 342);
        }
    };
}

void ARiverHUD::DrawHUD()
{
    Super::DrawHUD();
    auto* PC = Cast<ARiverController>(GetOwningPlayerController());
    if (!PC || !Canvas || Canvas->ClipX <= 0.f || Canvas->ClipY <= 0.f || !GetWorld()) return;
    const ARiverState* State = GetWorld()->GetGameState<ARiverState>();
    if (!State || !FSlateApplication::IsInitialized() || !FSlateApplication::Get().GetRenderer()) return;

    PC->Lobby.BeginDraw(uint8(State->Phase));
    PC->Lobby.bTouch |= FRiverTouch::IsEnabled();
    RiverHUD::FFrame Frame(*this, *Canvas, *PC);
    const bool bBoard = !PC->Lobby.bMenu && PC->IsInputKeyDown(EKeys::Tab);
    const bool bWaiting = State->Phase == ERiverPhase::Waiting;
    const int32 Count = (bBoard || bWaiting) ? State->AvailableAppearances() : 0;
    if (bWaiting)
    {
        Frame.Lobby(Count);
        if (bBoard && !PC->Lobby.bManual)
        {
            Frame.Roster(true, Count);
            PC->Lobby.Buttons.Reset();
        }
        return;
    }
    if (bBoard) Frame.Roster(false, Count);
    const bool bLive = State->Phase == ERiverPhase::Live;
    const bool bWarmup = State->Phase == ERiverPhase::Warmup;
    Frame.Header(*State);
    if (!bWarmup && !bLive)
    {
        Frame.Outcome(*State, bBoard || PC->Lobby.bMenu);
        Frame.MatchActions(State->Phase == ERiverPhase::Finished);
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
    if (bLive && bAlive && !bBoard && !PC->Lobby.bMenu) PC->Touch.Draw(PC, Canvas, Frame.bPrint);
    Frame.MatchActions(false);
    if (bWarmup)
    {
        Frame.Box(326, 635, 628, 36, Frame.Colors.Panel);
        Frame.Label(PC->Lobby.bTouch ? TEXT("Left thumb to move     /     Swipe right side to aim") :
            TEXT("WASD  Move     SHIFT  Sprint     LMB  Fire     R  Reload     TAB  Scores"),
            640, 653, 18, Frame.Colors.Text, 602);
    }
    else if (!bAlive)
    {
        Frame.Box(458, 632, 364, 42, Frame.Colors.Panel);
        Frame.Label(bWatching ? FString::Printf(TEXT("OUT     /     SPECTATING  %s"), *RiverHUD::ID(Frame.View->Seat))
            : FString(TEXT("OUT     /     WAITING FOR NEXT ROUND")), 640, 653, 18, Frame.Colors.Text, 342);
    }
}
