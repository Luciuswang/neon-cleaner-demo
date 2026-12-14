#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Engine/GameInstance.h"
#include "GameFramework/OnlineSession.h"
#include "RiverRooms.generated.h"

class UNetDriver;
struct FRiverDiscovery;

UCLASS()
class RIVERCOMBAT_API URiverRooms : public UGameInstance
{
    GENERATED_BODY()

public:
    virtual void Init() override;
    virtual void Shutdown() override;
    virtual TSubclassOf<UOnlineSession> GetOnlineSessionClass() override;

    bool Host();
    void Join(const FString& Address);
    void Leave();
    FString LocalAddress() const;
    FString Status() const;
    TArray<FString> Nearby() const;
    bool IsConnecting() const;

private:
    bool TickRooms(float DeltaSeconds);
    void NetworkFailure(UWorld* World, UNetDriver* Driver, ENetworkFailure::Type Type, const FString& Error);
    void TravelFailure(UWorld* World, ETravelFailure::Type Type, const FString& Error);

    FTSTicker::FDelegateHandle RoomTicker;
    TSharedPtr<FRiverDiscovery> Discovery;
    FString Message;
    double JoinDeadline = 0.;
};

// Preserve the local lobby when the remote handshake fails before map travel.
UCLASS()
class URiverRoomSession : public UOnlineSession
{
    GENERATED_BODY()

public:
    virtual void HandleDisconnect(UWorld* World, UNetDriver* Driver) override;
};
