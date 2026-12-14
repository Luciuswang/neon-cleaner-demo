#pragma once

#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "Math/RandomStream.h"
#include "RiverLobby.h"
#include "RiverSurface.h"
#include "RiverTouch.h"
#include "RiverGame.generated.h"

class UCameraComponent;
class URiverBrain;
class URiverImpacts;
class URiverLook;
struct FRiverSurfaceIndex;

UENUM()
enum class ERiverPhase : uint8 { Warmup, Live, Result, Finished, Waiting };

UCLASS()
class RIVERCOMBAT_API ARiverState : public AGameStateBase
{
    GENERATED_BODY()

public:
    ARiverState();
    int32 AvailableAppearances() const;
    UPROPERTY(Replicated) int32 RosterSize = 0;
    UPROPERTY(Replicated) int32 Round = 1;
    UPROPERTY(Replicated) int32 West = 0;
    UPROPERTY(Replicated) int32 East = 0;
    UPROPERTY(Replicated) int32 Winner = -1;
    UPROPERTY(Replicated) float Seconds = 6.f;
    UPROPERTY(Replicated) ERiverPhase Phase = ERiverPhase::Warmup;

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
};

UCLASS()
class RIVERCOMBAT_API ARiverFighter : public ACharacter
{
    GENERATED_BODY()

public:
    ARiverFighter();
    UPROPERTY(Replicated) int32 Seat = -1;
    UPROPERTY(Replicated) int32 Appearance = -1;
    UPROPERTY(Replicated) int32 HP = 100;
    UPROPERTY(Replicated) int32 Ammo = 30;
    UPROPERTY(Replicated) int32 Kills = 0;
    UPROPERTY(Replicated) int32 Shield = 0;
    UPROPERTY(Replicated) int32 ShotSerial = 0;
    UPROPERTY(Replicated) bool bBot = true;
    UPROPERTY(Replicated) bool bShieldDropAvailable = false;
    UPROPERTY(Replicated) float ReloadLeft = 0.f;
    UPROPERTY(Replicated) float AimPitch = 0.f;
    UPROPERTY() TObjectPtr<UCameraComponent> Camera;
    UPROPERTY() TObjectPtr<URiverLook> Look;
    UPROPERTY() TObjectPtr<URiverImpacts> Impacts;
    UPROPERTY() TObjectPtr<URiverBrain> Brain;

    float LastHitTime = -100.f;
    float LastDamageTime = -100.f;

    bool IsAlive() const { return HP > 0; }
    void SetFire(bool bPressed);
    void TryReload();
    void TakeHitFrom(ARiverFighter* Source);
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
    friend class ARiverMode;
    friend class ARiverController;
    void ResetForRound(bool bNewMatch);
    void ClearControls();
    void SyncMovement();
    void SetSprint(bool bPressed);
    bool CanAct() const;
    void FireOnce();

    UFUNCTION(Server, Reliable) void ServerFire(bool bPressed, FRotator View);
    UFUNCTION(Server, Reliable) void ServerSprint(bool bPressed);
    UFUNCTION(Server, Reliable) void ServerReload();
    UFUNCTION(Client, Unreliable) void ClientFeedback(bool bDamage);
    UFUNCTION(NetMulticast, Unreliable) void MulticastShot(FVector_NetQuantize End, bool bHitFighter,
        ERiverSurface Surface, FVector_NetQuantizeNormal Normal);

    bool bFiring = false;
    bool bSprinting = false;
    double NextShotTime = 0.;
};

UCLASS()
class RIVERCOMBAT_API ARiverController : public APlayerController
{
    GENERATED_BODY()

public:
    FRiverTouch Touch;
    FRiverLobby Lobby;
    UFUNCTION(Server, Reliable) void ServerSwitchTeam();
    virtual void PlayerTick(float DeltaTime) override;
    virtual void PawnLeavingGame() override;

private:
    friend class ARiverMode;
    friend struct FRiverRoomProbe;
    UFUNCTION(Server, Reliable) void ServerRequestStart();
    UFUNCTION(Server, Reliable) void ServerSelectAppearance(int32 Choice, int32 Available);
    void PollAppearance(int32 Available);
    UFUNCTION(Client, Reliable) void ClientSeatView(int32 AssignedSeat, FRotator View);
    int32 PendingViewSeat = INDEX_NONE;
    FRotator PendingView = FRotator::ZeroRotator;
    void UpdateSpectating(ARiverFighter* Fighter);
    bool bHeldFire = false;
    bool bHeldSprint = false;
};

UCLASS()
class RIVERCOMBAT_API ARiverMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    ARiverMode();
    virtual void InitGameState() override;
    virtual void StartPlay() override;
    ERiverSurface ResolveImpact(const FHitResult& Hit, const FVector& Eye, FVector& Point, FVector& Normal) const;
    virtual void Tick(float DeltaSeconds) override;
    virtual void PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage) override;
    virtual void HandleStartingNewPlayer_Implementation(APlayerController* NewPlayer) override;
    virtual void Logout(AController* Exiting) override;
    virtual void RestartPlayer(AController* NewPlayer) override;
    void RequestStart(ARiverController* Requester);
    void RequestSwitchTeam(ARiverController* Requester);

private:
    TSharedPtr<FRiverSurfaceIndex> SurfaceIndex;
    UPROPERTY() TArray<TObjectPtr<ARiverFighter>> Fighters;
    TWeakObjectPtr<APlayerController> Humans[8];
    int32 FindSeat(const ARiverController* PC) const;
    FRandomStream RosterRandom;
    int32 PickAppearance(int32 Index);
    bool bStarted = false;
    bool CreateSeat(int32 Index);
    void StartFirstMatch();
    void FillBot(ARiverFighter* Fighter);
    void BeginRound(bool bNewMatch);
    void SetPhase(ERiverPhase Phase, float Duration, int32 Winner = -1);
    void CheckRound();
    void CollectShields();
};

UCLASS()
class RIVERCOMBAT_API ARiverHUD : public AHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;
};
