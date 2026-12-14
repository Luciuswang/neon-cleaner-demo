#include "RiverRooms.h"

#include "Engine/Engine.h"
#include "Engine/NetDriver.h"
#include "Engine/PendingNetGame.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Interfaces/IPv4/IPv4Address.h"
#include "IPAddress.h"
#include "Sockets.h"
#include "SocketSubsystem.h"

namespace
{
    constexpr int32 DiscoveryPort = 47778;
    constexpr double JoinTimeout = 15.;

    bool ParseAddress(const FString& Input, FString& Result)
    {
        FString Host = Input.TrimStartAndEnd();
        if (Host.IsEmpty() || Host.Len() > 21) return false;
        auto Decimal = [](const FString& Text, int32 MaxDigits)
        {
            if (Text.IsEmpty() || Text.Len() > MaxDigits) return false;
            for (TCHAR C : Text)
                if (C < '0' || C > '9') return false;
            return true;
        };
        int32 Port = FURL().Port;
        int32 Colon;
        if (Host.FindChar(':', Colon))
        {
            const FString PortText = Host.Mid(Colon + 1);
            if (!Decimal(PortText, 5)) return false;
            Port = FCString::Atoi(*PortText);
            Host = Host.Left(Colon);
        }
        if (Port < 1 || Port > 65535) return false;
        TArray<FString> Parts;
        if (Host.ParseIntoArray(Parts, TEXT("."), false) != 4) return false;
        for (const FString& Part : Parts)
            if (!Decimal(Part, 3)) return false;
        FIPv4Address IP;
        if (!FIPv4Address::Parse(Host, IP) || IP.A == 0 || IP.A >= 224) return false;
        Result = FString::Printf(TEXT("%s:%d"), *IP.ToString(), Port);
        return true;
    }

    FString AdapterAddress(ISocketSubsystem& Sockets)
    {
        TArray<TSharedPtr<FInternetAddr>> Addresses;
        Sockets.GetLocalAdapterAddresses(Addresses);
        FString Fallback;
        for (const auto& Addr : Addresses)
        {
            if (!Addr || Addr->GetProtocolType() != FNetworkProtocolTypes::IPv4) continue;
            uint32 Value = 0;
            Addr->GetIp(Value);
            const FIPv4Address IP(Value);
            if (!IP.A || IP.A >= 224 || IP.IsLoopbackAddress()) continue;
            if (IP.IsSiteLocalAddress()) return IP.ToString();
            if (Fallback.IsEmpty() || !IP.IsLinkLocal()) Fallback = IP.ToString();
        }
        return Fallback.IsEmpty() ? TEXT("127.0.0.1") : Fallback;
    }

    // Prefer the actual driver bind (including PIE, -MULTIHOME and UE port fallback).
    int32 ListenPort(UWorld* World, FString& IP)
    {
        UNetDriver* Driver = World ? World->GetNetDriver() : nullptr;
        if (!Driver || !Driver->IsServer()) return 0;
        if (const auto Addr = Driver->GetLocalAddr())
        {
            const FString Bound = Addr->ToString(false);
            FIPv4Address V4;
            if (FIPv4Address::Parse(Bound, V4) && V4.A != 0) IP = V4.ToString();
            if (Addr->GetPort() > 0) return Addr->GetPort();
        }
        return World->URL.Port;
    }
}

// Game-thread only. Browsers bind ephemeral ports so multiple PIE instances can
// query the same host. A response goes only to the sender of a fixed-size probe.
struct FRiverDiscovery
{
    struct FRoom
    {
        FString Address;
        double Seen = 0.;
    };
    TMap<uint32, FRoom> Rooms;
    FUniqueSocket Socket;
    FString LocalIP = TEXT("127.0.0.1");
    const uint32 Instance = FGuid::NewGuid().A;
    double NextQuery = 0.;
    double RefreshIP = 0.;
    double Retry = 0.;
    bool bServing = false;

    void Update(UWorld* World, double Now)
    {
        ISocketSubsystem* Subsystem = ISocketSubsystem::Get();
        if (!Subsystem) return;
        if (Now >= RefreshIP)
        {
            LocalIP = AdapterAddress(*Subsystem);
            RefreshIP = Now + 15.;
        }
        FString Bound;
        const int32 Port = ListenPort(World, Bound);
        if (bServing != (Port > 0))
        {
            bServing = Port > 0;
            Socket.Reset();
            Rooms.Reset();
            Retry = NextQuery = 0.;
        }
        if (!Socket && Now < Retry) return;
        auto Addr = Subsystem->CreateInternetAddr(FNetworkProtocolTypes::IPv4);
        if (!Socket)
        {
            Retry = Now + 3.;
            auto NewSocket = Subsystem->CreateUniqueSocket(NAME_DGram, TEXT("River LAN"), FNetworkProtocolTypes::IPv4);
            if (!NewSocket || !NewSocket->SetNonBlocking()) return;
            if (bServing) NewSocket->SetReuseAddr();
            else NewSocket->SetBroadcast();
            Addr->SetAnyAddress();
            Addr->SetPort(bServing ? DiscoveryPort : 0);
            if (!NewSocket->Bind(*Addr)) return;
            Socket = MoveTemp(NewSocket);
        }

        // RF4, protocol version, kind, requester cookie, host id, game port (big endian).
        // Cookies and ids are opaque bytes. Never accept a destination IP from payload.
        uint8 Packet[16] = {'R', 'F', '4', 1, '?'};
        int32 Bytes = 0;
        if (!bServing && Now >= NextQuery)
        {
            NextQuery = Now + 1.25;
            FMemory::Memcpy(Packet + 6, &Instance, 4);
            Addr->SetBroadcastAddress();
            Addr->SetPort(DiscoveryPort);
            Socket->SendTo(Packet, sizeof(Packet), Bytes, *Addr);
            Addr->SetLoopbackAddress();
            Addr->SetPort(DiscoveryPort);
            Socket->SendTo(Packet, sizeof(Packet), Bytes, *Addr);
        }
        for (auto It = Rooms.CreateIterator(); It; ++It)
            if (Now - It.Value().Seen > 5.) It.RemoveCurrent();

        // Limit work per tick. One spare byte rejects truncated oversized packets.
        uint8 Buffer[sizeof(Packet) + 1];
        for (int32 I = 0; I < 32 && Socket->RecvFrom(Buffer, sizeof(Buffer), Bytes, *Addr); ++I)
        {
            if (Bytes != int32(sizeof(Packet)) || FMemory::Memcmp(Buffer, Packet, 4) != 0) continue;
            uint32 Value = 0;
            Addr->GetIp(Value);
            const FIPv4Address Sender(Value);
            if (!Sender.A || Sender.A >= 224 || !Addr->GetPort()) continue;
            if (bServing)
            {
                if (Buffer[4] != '?' || (!Bound.IsEmpty() && Bound.StartsWith(TEXT("127.")) != Sender.IsLoopbackAddress()))
                    continue;
                Buffer[4] = '!';
                FMemory::Memcpy(Buffer + 10, &Instance, 4);
                Buffer[14] = uint8(Port >> 8);
                Buffer[15] = uint8(Port);
                Socket->SendTo(Buffer, sizeof(Packet), Bytes, *Addr);
            }
            else
            {
                if (Buffer[4] != '!' || Addr->GetPort() != DiscoveryPort ||
                    FMemory::Memcmp(Buffer + 6, &Instance, 4) != 0) continue;
                const int32 GamePort = (int32(Buffer[14]) << 8) | Buffer[15];
                uint32 Id;
                FMemory::Memcpy(&Id, Buffer + 10, 4);
                if (!GamePort || Id == Instance || (Rooms.Num() >= 32 && !Rooms.Contains(Id))) continue;
                FRoom& Room = Rooms.FindOrAdd(Id);
                if (Room.Address.IsEmpty() || !Sender.IsLoopbackAddress())
                    Room.Address = FString::Printf(TEXT("%s:%d"), *Sender.ToString(), GamePort);
                Room.Seen = Now;
            }
        }
    }
};

void URiverRooms::Init()
{
    Super::Init();
    if (IsRunningCommandlet()) return;
    Discovery = MakeShared<FRiverDiscovery>();
    GEngine->OnNetworkFailure().AddUObject(this, &URiverRooms::NetworkFailure);
    GEngine->OnTravelFailure().AddUObject(this, &URiverRooms::TravelFailure);
    RoomTicker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &URiverRooms::TickRooms), 0.2f);
}

void URiverRooms::Shutdown()
{
    FTSTicker::RemoveTicker(RoomTicker);
    if (GEngine)
    {
        GEngine->OnNetworkFailure().RemoveAll(this);
        GEngine->OnTravelFailure().RemoveAll(this);
    }
    Discovery.Reset();
    Super::Shutdown();
}

bool URiverRooms::Host()
{
    UWorld* World = GetWorld();
    FWorldContext* Context = GetWorldContext();
    if (!World || !Context || IsConnecting() || !Context->TravelURL.IsEmpty()) return false;
    if (UNetDriver* Driver = World->GetNetDriver()) return Driver->IsServer();
    if (World->GetNetMode() == NM_Client) return false;

    FURL URL = Context->LastURL;
    URL.AddOption(TEXT("listen"));
    if (!World->Listen(URL))
    {
        Message = TEXT("Could not open room. Try again.");
        return false;
    }
    Context->LastURL = URL;
    Message.Reset();
    if (Discovery) Discovery->Update(World, FPlatformTime::Seconds());
    return true;
}

void URiverRooms::Join(const FString& Address)
{
    UWorld* World = GetWorld();
    FWorldContext* Context = GetWorldContext();
    if (!World || !Context || IsConnecting() || !Context->TravelURL.IsEmpty()) return;
    if (World->GetNetDriver())
    {
        Message = TEXT("Leave the current room first.");
        return;
    }
    FString Target;
    if (!ParseAddress(Address, Target))
    {
        Message = TEXT("Enter IPv4 or IPv4:port.");
        return;
    }
    APlayerController* PC = GetFirstLocalPlayerController(World);
    if (!PC)
    {
        Message = TEXT("Lobby is not ready.");
        return;
    }
    Message.Reset();
    JoinDeadline = FPlatformTime::Seconds() + JoinTimeout;
    PC->ClientTravel(Target, TRAVEL_Absolute);
}

void URiverRooms::Leave()
{
    UWorld* World = GetWorld();
    FWorldContext* Context = GetWorldContext();
    if (!World || !Context) return;
    const bool bCancel = IsConnecting() && !World->GetNetDriver();
    JoinDeadline = 0.;
    Message.Reset();
    if (bCancel)
    {
        Context->TravelURL.Reset();
        GEngine->CancelPending(World);
        Message = TEXT("Join cancelled.");
        return;
    }
    // Defer net driver destruction to engine travel. This also resets a solo match.
    ReturnToMainMenu();
}

bool URiverRooms::IsConnecting() const
{
    return JoinDeadline > 0. || (GetWorldContext() && GetWorldContext()->PendingNetGame != nullptr);
}

FString URiverRooms::LocalAddress() const
{
    FString IP = Discovery ? Discovery->LocalIP : TEXT("127.0.0.1");
    const int32 Port = ListenPort(GetWorld(), IP);
    return FString::Printf(TEXT("%s:%d"), *IP, Port > 0 ? Port : FURL().Port);
}

FString URiverRooms::Status() const
{
    if (IsConnecting()) return TEXT("Connecting...");
    if (!Message.IsEmpty()) return Message;
    if (UWorld* World = GetWorld())
    {
        if (UNetDriver* Driver = World->GetNetDriver())
            return Driver->IsServer() ? TEXT("Room open") : TEXT("Connected");
    }
    return TEXT("Ready");
}

TArray<FString> URiverRooms::Nearby() const
{
    TArray<FString> Result;
    if (Discovery)
    {
        for (const auto& Pair : Discovery->Rooms) Result.AddUnique(Pair.Value.Address);
        Result.Sort();
    }
    return Result;
}

bool URiverRooms::TickRooms(float DeltaSeconds)
{
    UWorld* World = GetWorld();
    FWorldContext* Context = GetWorldContext();
    if (!World || !Context || !World->IsGameWorld() || !Discovery) return true;
    const double Now = FPlatformTime::Seconds();
    if (JoinDeadline > 0.)
    {
        if (Context->PendingNetGame)
        {
            if (!Context->PendingNetGame->bSuccessfullyConnected && Now >= JoinDeadline)
            {
                Leave();
                Message = TEXT("Timed out. Check the address and network.");
            }
        }
        else if (Context->TravelURL.IsEmpty())
        {
            JoinDeadline = 0.;
            if (!World->GetNetDriver()) Message = TEXT("Could not join room.");
        }
    }
    if (World->GetNetDriver() && !World->GetNetDriver()->IsServer())
    {
        Discovery->Socket.Reset();
        Discovery->Rooms.Reset();
    }
    else if (!IsConnecting()) Discovery->Update(World, Now);
    return true;
}

void URiverRooms::NetworkFailure(UWorld* World, UNetDriver* Driver, ENetworkFailure::Type Type, const FString& Error)
{
    // Pending handshakes can report a null world. Never touch other PIE instances.
    FWorldContext* Context = GetWorldContext();
    if (!Context || !Driver) return;
    const bool bPending = Context->PendingNetGame && Context->PendingNetGame->GetNetDriver() == Driver;
    if (!bPending && (!World || World != GetWorld() || World->GetNetDriver() != Driver || Driver->IsServer())) return;
    JoinDeadline = 0.;
    if (Type == ENetworkFailure::OutdatedClient || Type == ENetworkFailure::OutdatedServer)
        Message = TEXT("Game versions differ.");
    else if (Type == ENetworkFailure::ConnectionTimeout)
        Message = TEXT("Connection timed out.");
    else if (Error.Contains(TEXT("match full")))
        Message = TEXT("Room full.");
    else
        Message = bPending ? TEXT("Could not join room.") : TEXT("Connection lost.");
}

void URiverRooms::TravelFailure(UWorld* World, ETravelFailure::Type Type, const FString& Error)
{
    if (!World || World != GetWorld()) return;
    JoinDeadline = 0.;
    Message = TEXT("Travel failed. Try again.");
}

TSubclassOf<UOnlineSession> URiverRooms::GetOnlineSessionClass()
{
    return URiverRoomSession::StaticClass();
}

void URiverRoomSession::HandleDisconnect(UWorld* World, UNetDriver* Driver)
{
    // TickWorldTravel cancels the failed pending driver immediately after notifying
    // listeners. Keep this still-valid standalone world instead of scheduling ?closed.
    if (World && Driver && !World->GetNetDriver())
    {
        const auto* Context = GEngine->GetWorldContextFromWorld(World);
        const auto* Pending = Context ? Context->PendingNetGame.Get() : nullptr;
        if (Pending && Pending->NetDriver == Driver && !Pending->ConnectionError.IsEmpty()) return;
    }
    Super::HandleDisconnect(World, Driver);
}
