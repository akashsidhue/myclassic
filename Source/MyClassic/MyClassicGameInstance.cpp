#include "MyClassicGameInstance.h"

#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"

namespace
{
FString GetUserStateIniPath()
{
    return FPaths::ProjectSavedDir() / TEXT("MyClassicUser.ini");
}
} // namespace

void UMyClassicGameInstance::Init()
{
    Super::Init();
    LoadUserState();
}

void UMyClassicGameInstance::SaveUserState() const
{
    if (!GConfig)
    {
        return;
    }
    const FString Path = GetUserStateIniPath();
    GConfig->EmptySection(TEXT("Parts"), Path);
    for (const auto& Pair : SavedPartIds)
    {
        const FString Key = FString::FromInt(static_cast<int32>(Pair.Key));
        GConfig->SetString(TEXT("Parts"), *Key, *Pair.Value.ToString(), Path);
    }
    GConfig->SetBool(TEXT("Settings"), TEXT("MotionBlur"), bMotionBlurEnabled, Path);
    GConfig->SetInt(TEXT("Settings"), TEXT("TimeOfDay"), TimeOfDayIndex, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("Monsoon"), bMonsoonEnabled, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("Headlamp"), bHeadlampEnabled, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("ShowTelemetryExtras"), bShowTelemetryExtras, Path);
    GConfig->Flush(false, Path);
}

void UMyClassicGameInstance::LoadUserState()
{
    if (!GConfig)
    {
        return;
    }
    const FString Path = GetUserStateIniPath();
    GConfig->LoadFile(Path);
    SavedPartIds.Empty();
    for (uint8 i = 0; i <= static_cast<uint8>(EBikePartSlot::FuelTankPaint); ++i)
    {
        const FString Key = FString::FromInt(static_cast<int32>(i));
        FString Value;
        if (GConfig->GetString(TEXT("Parts"), *Key, Value, Path))
        {
            SavedPartIds.Add(static_cast<EBikePartSlot>(i), FName(*Value));
        }
    }
    GConfig->GetBool(TEXT("Settings"), TEXT("MotionBlur"), bMotionBlurEnabled, Path);
    GConfig->GetInt(TEXT("Settings"), TEXT("TimeOfDay"), TimeOfDayIndex, Path);
    TimeOfDayIndex = FMath::Clamp(TimeOfDayIndex, 0, 4);
    GConfig->GetBool(TEXT("Settings"), TEXT("Monsoon"), bMonsoonEnabled, Path);
    GConfig->GetBool(TEXT("Settings"), TEXT("Headlamp"), bHeadlampEnabled, Path);
    GConfig->GetBool(TEXT("Settings"), TEXT("ShowTelemetryExtras"), bShowTelemetryExtras, Path);
}
