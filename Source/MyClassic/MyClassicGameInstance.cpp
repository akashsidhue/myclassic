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
    GConfig->SetInt(TEXT("Settings"), TEXT("HeadlampMode"), HeadlampMode, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("ShowTelemetryExtras"), bShowTelemetryExtras, Path);
    GConfig->SetFloat(TEXT("Settings"), TEXT("SteerSensitivity"), SteerSensitivity, Path);
    GConfig->SetFloat(TEXT("Settings"), TEXT("CameraDistanceCm"), CameraDistanceCm, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("UseMph"), bUseMph, Path);
    GConfig->SetInt(TEXT("Settings"), TEXT("GraphicsPreset"), GraphicsPreset, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("ManualClutch"), bManualClutch, Path);
    GConfig->SetFloat(TEXT("Audio"), TEXT("EngineVolume"), EngineVolume, Path);
    GConfig->SetFloat(TEXT("Audio"), TEXT("EffectsVolume"), EffectsVolume, Path);
    GConfig->SetFloat(TEXT("Audio"), TEXT("AmbienceVolume"), AmbienceVolume, Path);
    GConfig->SetBool(TEXT("Gameplay"), TEXT("TutorialSeen"), bTutorialSeen, Path);
    GConfig->SetFloat(TEXT("Gameplay"), TEXT("BestCheckpointTimeSec"), BestCheckpointTimeSec, Path);
    GConfig->SetFloat(TEXT("Settings"), TEXT("SteerAssist"), SteerAssist, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("CameraShake"), bCameraShakeEnabled, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("CameraLean"), bCameraLeanEnabled, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("DynamicFov"), bDynamicFovEnabled, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("Vibration"), bVibrationEnabled, Path);
    GConfig->SetBool(TEXT("Settings"), TEXT("RearMirror"), bMirrorEnabled, Path);
    GConfig->SetFloat(TEXT("Gameplay"), TEXT("BestMissionTimeSec"), BestMissionTimeSec, Path);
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
    if (!GConfig->GetInt(TEXT("Settings"), TEXT("HeadlampMode"), HeadlampMode, Path))
    {
        HeadlampMode = bHeadlampEnabled ? 1 : 0;
    }
    HeadlampMode = FMath::Clamp(HeadlampMode, 0, 2);
    bHeadlampEnabled = (HeadlampMode > 0);
    GConfig->GetBool(TEXT("Settings"), TEXT("ShowTelemetryExtras"), bShowTelemetryExtras, Path);
    GConfig->GetFloat(TEXT("Settings"), TEXT("SteerSensitivity"), SteerSensitivity, Path);
    SteerSensitivity = FMath::Clamp(SteerSensitivity, 0.5f, 2.0f);
    GConfig->GetFloat(TEXT("Settings"), TEXT("CameraDistanceCm"), CameraDistanceCm, Path);
    CameraDistanceCm = FMath::Clamp(CameraDistanceCm, 180.0f, 650.0f);
    GConfig->GetBool(TEXT("Settings"), TEXT("UseMph"), bUseMph, Path);
    GConfig->GetInt(TEXT("Settings"), TEXT("GraphicsPreset"), GraphicsPreset, Path);
    GraphicsPreset = FMath::Clamp(GraphicsPreset, 0, 2);
    GConfig->GetBool(TEXT("Settings"), TEXT("ManualClutch"), bManualClutch, Path);
    GConfig->GetFloat(TEXT("Audio"), TEXT("EngineVolume"), EngineVolume, Path);
    EngineVolume = FMath::Clamp(EngineVolume, 0.0f, 1.0f);
    GConfig->GetFloat(TEXT("Audio"), TEXT("EffectsVolume"), EffectsVolume, Path);
    EffectsVolume = FMath::Clamp(EffectsVolume, 0.0f, 1.0f);
    GConfig->GetFloat(TEXT("Audio"), TEXT("AmbienceVolume"), AmbienceVolume, Path);
    AmbienceVolume = FMath::Clamp(AmbienceVolume, 0.0f, 1.0f);
    GConfig->GetBool(TEXT("Gameplay"), TEXT("TutorialSeen"), bTutorialSeen, Path);
    GConfig->GetFloat(TEXT("Gameplay"), TEXT("BestCheckpointTimeSec"), BestCheckpointTimeSec, Path);
    BestCheckpointTimeSec = FMath::Max(0.0f, BestCheckpointTimeSec);
    GConfig->GetFloat(TEXT("Settings"), TEXT("SteerAssist"), SteerAssist, Path);
    SteerAssist = FMath::Clamp(SteerAssist, 0.5f, 2.0f);
    GConfig->GetBool(TEXT("Settings"), TEXT("CameraShake"), bCameraShakeEnabled, Path);
    GConfig->GetBool(TEXT("Settings"), TEXT("CameraLean"), bCameraLeanEnabled, Path);
    GConfig->GetBool(TEXT("Settings"), TEXT("DynamicFov"), bDynamicFovEnabled, Path);
    GConfig->GetBool(TEXT("Settings"), TEXT("Vibration"), bVibrationEnabled, Path);
    GConfig->GetBool(TEXT("Settings"), TEXT("RearMirror"), bMirrorEnabled, Path);
    GConfig->GetFloat(TEXT("Gameplay"), TEXT("BestMissionTimeSec"), BestMissionTimeSec, Path);
    BestMissionTimeSec = FMath::Max(0.0f, BestMissionTimeSec);
}
