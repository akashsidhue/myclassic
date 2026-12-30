#pragma once

#include "CoreMinimal.h"
#include "Engine/GameInstance.h"
#include "BikeModTypes.h"
#include "MyClassicGameInstance.generated.h"

/** Survives OpenLevel so the exact modded bike travels between L_Garage and open-world regions. */
UCLASS()
class MYCLASSIC_API UMyClassicGameInstance : public UGameInstance
{
    GENERATED_BODY()

public:
    virtual void Init() override;

    UFUNCTION(BlueprintCallable, Category = "Bike|Save")
    void SaveUserState() const;

    UFUNCTION(BlueprintCallable, Category = "Bike|Save")
    void LoadUserState();

    /** Saved part ID per slot (NAME_None means optional slot explicitly removed). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Mods")
    TMap<EBikePartSlot, FName> SavedPartIds;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Garage")
    bool bStartInRideMode = false;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Video")
    bool bMotionBlurEnabled = true;

    /** 0=GoldenHour, 1=Dusk, 2=Night, 3=Dawn, 4=Noon */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Atmosphere")
    int32 TimeOfDayIndex = 0;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Atmosphere")
    bool bMonsoonEnabled = false;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Lights")
    bool bHeadlampEnabled = false;

    /** 0=OFF, 1=LOW, 2=HIGH (#54). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Lights")
    int32 HeadlampMode = 0;

    /** Toggle grip, lean, brake & ABS extras on the Ride HUD (#77). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|HUD")
    bool bShowTelemetryExtras = false;

    /** Settings persisted across restarts (#36, #89, #12). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    float SteerSensitivity = 1.0f;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    float CameraDistanceCm = 340.0f;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    bool bUseMph = false;

    /** 0=LOW, 1=MED, 2=HIGH overall scalability (#89). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    int32 GraphicsPreset = 2;

    /** Optional manual clutch mode with biting point & stalling (#12/#13). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    bool bManualClutch = false;

    /** Separate audio volume levels (#69). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Audio")
    float EngineVolume = 1.0f;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Audio")
    float EffectsVolume = 1.0f;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Audio")
    float AmbienceVolume = 1.0f;

    /** First-ride tutorial dismissed flag (#80) & best ghat checkpoint run (#74). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Gameplay")
    bool bTutorialSeen = false;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Gameplay")
    float BestCheckpointTimeSec = 0.0f;

    /** Feel & comfort off-toggles (F3, F17). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    float SteerAssist = 1.0f;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    bool bCameraShakeEnabled = true;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    bool bCameraLeanEnabled = true;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    bool bDynamicFovEnabled = true;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    bool bVibrationEnabled = true;

    /** #41 optional rear-view mirror & #75 best touring/delivery mission time. */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Settings")
    bool bMirrorEnabled = false;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Gameplay")
    float BestMissionTimeSec = 0.0f;
};
