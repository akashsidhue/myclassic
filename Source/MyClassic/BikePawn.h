#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "BikeModTypes.h"
#include "BikePawn.generated.h"

class UStaticMeshComponent;
class USpringArmComponent;
class UCameraComponent;
class UAudioComponent;
class USpotLightComponent;
class UMaterialInterface;
class USoundBase;

UENUM(BlueprintType)
enum class ERoadSurface : uint8
{
    Asphalt,
    WetAsphalt,
    Gravel,
    Grass,
};

UCLASS()
class MYCLASSIC_API ABikePawn : public APawn
{
    GENERATED_BODY()

public:
    ABikePawn();

    virtual void Tick(float DeltaTime) override;
    virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

    UFUNCTION(BlueprintCallable, Category = "Bike|Mods")
    void ApplyBikeSpec(UBikeSpecData* Spec);

    UFUNCTION(BlueprintCallable, Category = "Bike|Mods")
    bool EquipPart(UBikePartData* Part);

    UFUNCTION(BlueprintCallable, Category = "Bike|Mods")
    void RemovePart(EBikePartSlot Slot);

    UFUNCTION(BlueprintCallable, Category = "Bike|Mods")
    bool CyclePartInSlot(EBikePartSlot Slot, int32 Direction = 1);

    UFUNCTION(BlueprintCallable, Category = "Bike|Mods")
    void RestoreStockBuild();

    UFUNCTION(BlueprintPure, Category = "Bike|Mods")
    FString GetEquippedPartDeltaText(EBikePartSlot Slot) const;

    UFUNCTION(BlueprintPure, Category = "Bike|HUD")
    bool IsShowingTelemetryExtras() const { return bShowTelemetryExtras; }

    UFUNCTION(BlueprintCallable, Category = "Bike|HUD")
    void ToggleTelemetryExtras();

    UFUNCTION(BlueprintCallable, Category = "Bike|Garage")
    void ToggleGarageMode();

    UFUNCTION(BlueprintCallable, Category = "Bike|Garage")
    void SetGarageMode(bool bEnabled);

    UFUNCTION(BlueprintCallable, Category = "Bike|Pause")
    void TogglePauseMenu();

    UFUNCTION(BlueprintCallable, Category = "Bike|Pause")
    void SetPaused(bool bEnabled);

    UFUNCTION(BlueprintPure, Category = "Bike|Pause")
    bool IsPaused() const { return bPaused; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float EvaluateEngineTorqueNm(float Rpm) const;

    void StepPhysics(float Dt);

    UFUNCTION(BlueprintCallable, Category = "Bike|World")
    void TravelToLevel(FName LevelName, bool bStartInRide);

    UFUNCTION(BlueprintPure, Category = "Bike|Garage")
    bool IsGarageMode() const { return bGarageMode; }

    UFUNCTION(BlueprintPure, Category = "Bike|Mods")
    FBikeStats GetTotalStats() const { return CurrentStats; }

    UFUNCTION(BlueprintPure, Category = "Bike|Mods")
    FName GetEquippedPartId(EBikePartSlot Slot) const;

    UFUNCTION(BlueprintPure, Category = "Bike|Mods")
    FText GetEquippedPartDisplayName(EBikePartSlot Slot) const;

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetSpeedKmh() const { return FMath::Abs(CurrentSpeedMps) * 3.6f; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetEngineRpm() const { return EngineRpm; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    int32 GetCurrentGear() const { return CurrentGear; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    bool IsAutoShiftEnabled() const { return bAutoShift; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetLeanAngleDeg() const { return CurrentLeanDeg; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetPitchAngleDeg() const { return CurrentPitchDeg; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetGripUsage() const { return GripUsage; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    bool IsLowsideActive() const { return bLowside; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetFrontBrakeForce() const { return FrontBrakeForce; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetRearBrakeForce() const { return RearBrakeForce; }

    UFUNCTION(BlueprintPure, Category = "Bike|Braking")
    bool IsAbsEnabled() const { return bAbsEnabled; }

    UFUNCTION(BlueprintPure, Category = "Bike|Braking")
    bool IsAbsActive() const { return bAbsActive; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetFuelLiters() const { return FuelLiters; }

    UFUNCTION(BlueprintPure, Category = "Bike|Video")
    bool IsMotionBlurEnabled() const { return bMotionBlurEnabled; }

    UFUNCTION(BlueprintPure, Category = "Bike|Atmosphere")
    int32 GetTimeOfDayIndex() const { return TimeOfDayIndex; }

    UFUNCTION(BlueprintPure, Category = "Bike|Atmosphere")
    bool IsMonsoonEnabled() const { return bMonsoonEnabled; }

    UFUNCTION(BlueprintPure, Category = "Bike|Lights")
    bool IsHeadlampEnabled() const { return HeadlampMode > 0; }

    UFUNCTION(BlueprintPure, Category = "Bike|Lights")
    int32 GetHeadlampMode() const { return HeadlampMode; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Lights")
    void ToggleHeadlamp();

    UFUNCTION(BlueprintPure, Category = "Bike|Lights")
    int32 GetIndicatorState() const { return IndicatorState; }

    UFUNCTION(BlueprintPure, Category = "Bike|Lights")
    bool IsIndicatorBlinkOn() const { return IndicatorBlinkOn; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Lights")
    void ToggleIndicatorLeft();

    UFUNCTION(BlueprintCallable, Category = "Bike|Lights")
    void ToggleIndicatorRight();

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    bool IsClutchHeld() const { return bClutchHeld; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetClutchEngagement() const { return ClutchEngage; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    bool IsManualClutchEnabled() const { return bManualClutch; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Ride")
    void ToggleManualClutch();

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    bool IsEngineStalled() const { return bEngineStalled; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Ride")
    void RestartEngine();

    UFUNCTION(BlueprintPure, Category = "Bike|Settings")
    float GetSteerSensitivity() const { return SteerSensitivity; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Settings")
    void AdjustSteerSensitivity(float Delta);

    UFUNCTION(BlueprintPure, Category = "Bike|Settings")
    float GetCameraDistanceCm() const { return UserTargetArmLength; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Settings")
    void AdjustCameraDistance(float DeltaCm);

    UFUNCTION(BlueprintPure, Category = "Bike|Settings")
    bool IsUsingMph() const { return bUseMph; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Settings")
    void ToggleSpeedUnits();

    UFUNCTION(BlueprintPure, Category = "Bike|Settings")
    int32 GetGraphicsPreset() const { return GraphicsPreset; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Settings")
    void CycleGraphicsPreset();

    UFUNCTION(BlueprintPure, Category = "Bike|Settings")
    FString GetGraphicsPresetLabel() const;

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetFrontForkTravelMm() const { return LastFrontTravelM * 1000.0f; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetRearShockTravelMm() const { return LastRearTravelM * 1000.0f; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Ride")
    void SetThrottleDirectForTest(float Value) { ThrottleInput = FMath::Clamp(Value, -1.0f, 1.0f); }

    UFUNCTION(BlueprintCallable, Category = "Bike|Ride")
    void SetGearDirectForTest(int32 Gear) { CurrentGear = FMath::Clamp(Gear, 0, 5); }

    UFUNCTION(BlueprintCallable, Category = "Bike|Ride")
    void SetFuelDirectForTest(float Liters) { FuelLiters = FMath::Clamp(Liters, 0.0f, 13.0f); }

    UFUNCTION(BlueprintCallable, Category = "Bike|Ride")
    void SetClutchDirectForTest(bool bHeld) { bClutchHeld = bHeld; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Ride")
    void SetGarageModeForTest(bool bEnabled) { bGarageMode = bEnabled; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetEffectiveBikeMassKg() const { return FMath::Max(50.0f, CurrentStats.WeightKg + (FuelLiters - 11.7f) * 0.74f); }

    UFUNCTION(BlueprintPure, Category = "Bike|Audio")
    float GetEngineVolume() const { return EngineVolume; }

    UFUNCTION(BlueprintPure, Category = "Bike|Audio")
    float GetEffectsVolume() const { return EffectsVolume; }

    UFUNCTION(BlueprintPure, Category = "Bike|Audio")
    float GetAmbienceVolume() const { return AmbienceVolume; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Audio")
    void AdjustEngineVolume(float Delta);

    UFUNCTION(BlueprintCallable, Category = "Bike|Audio")
    void AdjustEffectsVolume(float Delta);

    UFUNCTION(BlueprintCallable, Category = "Bike|Audio")
    void AdjustAmbienceVolume(float Delta);

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float ComputeSurfaceGripMu(ERoadSurface Surface, bool bWet) const;

    UFUNCTION(BlueprintPure, Category = "Bike|Camera")
    bool IsFirstPersonView() const { return bFirstPersonView; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Camera")
    void ToggleCameraView();

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    bool IsDownshiftJudderActive() const { return DownshiftJudderTimer > 0.0f; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    bool IsBumpFlashActive() const { return BumpFlashTimer > 0.0f; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    float GetLastImpactKmh() const { return LastImpactKmh; }

    UFUNCTION(BlueprintPure, Category = "Bike|Gameplay")
    int32 GetCheckpointIndex() const { return CheckpointIndex; }

    UFUNCTION(BlueprintPure, Category = "Bike|Gameplay")
    bool IsCheckpointRunActive() const { return bCheckpointRunActive; }

    UFUNCTION(BlueprintPure, Category = "Bike|Gameplay")
    float GetCheckpointElapsedSec() const { return CheckpointElapsedSec; }

    UFUNCTION(BlueprintPure, Category = "Bike|Gameplay")
    float GetBestCheckpointTimeSec() const { return BestCheckpointTimeSec; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Gameplay")
    void ResetCheckpointRun();

    UFUNCTION(BlueprintPure, Category = "Bike|Gameplay")
    bool ShouldShowTutorial() const { return !bGarageMode && !bTutorialSeen; }

    UFUNCTION(BlueprintCallable, Category = "Bike|Gameplay")
    void DismissTutorial();

    UFUNCTION(BlueprintCallable, Category = "Bike|Ride")
    void SimulateHeadOnImpactForTest(float SpeedKmh);

    UFUNCTION(BlueprintPure, Category = "Bike|World")
    bool IsNearChaiTapri() const { return bNearChaiTapri; }

    UFUNCTION(BlueprintPure, Category = "Bike|World")
    bool ShouldShowRefuelToast() const { return TapriToastTimer > 0.0f; }

    UFUNCTION(BlueprintPure, Category = "Bike|Ride")
    ERoadSurface GetCurrentSurface() const { return CurrentSurface; }

    UFUNCTION(BlueprintPure, Category = "Bike|Atmosphere")
    FString GetTimeOfDayLabel() const;

protected:
    virtual void BeginPlay() override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UStaticMeshComponent> BaseBikeMesh;

    /** Steering stem pivot at (39, 0, 90) cm rotating forks, fender, wheel, bar, mirrors, headlamp & screen (#33). */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<USceneComponent> SteeringPivot;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UStaticMeshComponent> FrontForkMesh;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UStaticMesh> FrontForkStaticMesh;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UStaticMeshComponent> RiderMesh;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UStaticMesh> RiderMeshStock;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UStaticMesh> RiderMeshApe;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UStaticMesh> RiderMeshCafe;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
    TObjectPtr<USpringArmComponent> SpringArm;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
    TObjectPtr<UCameraComponent> Camera;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Audio")
    TObjectPtr<UAudioComponent> ExhaustAudio;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Lights")
    TObjectPtr<USpotLightComponent> HeadlampLight;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UBikeSpecData> InitialBikeSpec;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<USoundBase> DefaultExhaustSound;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<USoundBase> HornSound;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Ride")
    float GroundClearanceCm = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Braking", meta = (ClampMin = "0.1", ClampMax = "1.5"))
    float TireGripMu = 0.90f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Braking", meta = (ClampMin = "0.0", ClampMax = "1.0"))
    float FrontBrakeBias = 0.70f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Ride")
    bool bAutoShift = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Controls", meta = (ClampMin = "0.05", ClampMax = "1.0"))
    float ThrottleRampTimeSec = 0.22f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Controls", meta = (ClampMin = "0.05", ClampMax = "1.0"))
    float SteerRampTimeSec = 0.18f;

private:
    void RecomputeStats();
    void SetThrottleInput(float Value);
    void SetSteerInput(float Value);
    void AddLookYaw(float Value);
    void AddLookPitch(float Value);
    void StartBrake();
    void StopBrake();
    void ShiftUp();
    void ShiftDown();
    void ToggleAutoShift();
    void ToggleAbs();
    void ToggleMotionBlur();
    void CycleTimeOfDay();
    void ToggleMonsoon();
    void SoundHorn();
    void InteractTapri();
    void StartClutch();
    void StopClutch();
    void UpdateMotionBlur();
    void UpdateHeadlampBeam();
    void UpdateVehicleLights();
    void PersistSettings();
    void ApplyGraphicsPreset();
    void UpdateMirrorAttachment();
    void UpdateRiderMeshForBar();
    void ApplyAtmosphere(float Alpha = 1.0f);
    void ZoomCamera(float DeltaLength);
    void ZoomIn();
    void ZoomOut();
    void ApplyInputMode();
    void ResetFromLowside();
    void ReturnToNearestRoad();

    bool bGarageMode = true;
    bool bPaused = false;
    bool bLowside = false;
    float LowsideTimer = 0.0f;
    float LowsideSide = 1.0f;
    float GripOverLimitTimer = 0.0f;

    UPROPERTY(Transient)
    TObjectPtr<UBikeSpecData> ActiveSpec;

    UPROPERTY(Transient)
    TMap<EBikePartSlot, TObjectPtr<UBikePartData>> EquippedParts;

    UPROPERTY(Transient)
    TMap<EBikePartSlot, TObjectPtr<UStaticMeshComponent>> EquippedPartMeshes;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> OriginalBaseMaterial;

    FBikeStats CurrentStats;
    float ThrottleInput = 0.0f;
    float SteerInput = 0.0f;
    float RampedThrottle = 0.0f;
    float RampedSteer = 0.0f;
    float PhysicsAccumulator = 0.0f;
    float UserTargetArmLength = 340.0f;
    bool bFrontBraking = false;
    float FrontBrakeForce = 0.0f;
    float RearBrakeForce = 0.0f;
    float CurrentSpeedMps = 0.0f;
    float VerticalVelMps = 0.0f;
    float CurrentLeanDeg = 0.0f;
    float CurrentPitchDeg = 0.0f;
    float EngineRpm = 1050.0f;
    int32 CurrentGear = 1;
    float GripUsage = 0.0f;
    float LongAccelMps2 = 0.0f;
    bool bAbsEnabled = true;
    bool bAbsActive = false;
    // Factory Classic 350 tank holds 13.0 L; 195 kg kerb spec is measured at 90% fuel (11.7 L).
    float FuelLiters = 11.7f;
    float FrontWheelAngleDeg = 0.0f;
    float RearWheelAngleDeg = 0.0f;
    float VisualSteerYawDeg = 0.0f;
    bool bMotionBlurEnabled = true;
    int32 TimeOfDayIndex = 0;
    bool bMonsoonEnabled = false;
    bool bHeadlampEnabled = false;
    int32 HeadlampMode = 0; // 0=OFF, 1=LOW, 2=HIGH (#54)
    bool bHeadlampBeforeMonsoon = false;
    int32 IndicatorState = 0; // -1=Left, 0=Off, +1=Right (#35)
    float IndicatorBlinkTimer = 0.0f;
    bool IndicatorBlinkOn = false;
    bool bShowTelemetryExtras = true;
    bool bManualClutch = false; // Optional biting point & stalling (#12/#13)
    float ClutchEngage = 1.0f;  // 0=pulled, 1=engaged; 0.30..0.70 biting zone
    bool bEngineStalled = false;
    bool bClutchHeld = false;
    float SteerSensitivity = 1.0f;
    bool bUseMph = false;
    int32 GraphicsPreset = 2; // 0=LOW, 1=MED, 2=HIGH (#89)
    float LastFrontTravelM = 0.0f;
    float LastRearTravelM = 0.0f;
    float PrevFrontGroundZ = 0.0f;
    bool bHasPrevGroundZ = false;
    float EngineVolume = 1.0f;
    float EffectsVolume = 1.0f;
    float AmbienceVolume = 1.0f;
    // #21 first-person cockpit camera (horizon-stabilized + mouse head look)
    bool bFirstPersonView = false;
    float FpLookYawOffset = 0.0f;
    float FpLookPitchOffset = 0.0f;
    // #14 downshift rear-wheel judder without rev matching
    float DownshiftJudderTimer = 0.0f;
    // #73 speed-based collision feedback
    float BumpFlashTimer = 0.0f;
    float LastImpactKmh = 0.0f;
    // #74 timed ghat checkpoint run (s = 100, 200, 300, 400 m)
    int32 CheckpointIndex = 0;
    bool bCheckpointRunActive = false;
    float CheckpointElapsedSec = 0.0f;
    float BestCheckpointTimeSec = 0.0f;
    // #80 first-ride tutorial dismissal
    bool bTutorialSeen = false;
    float RideDistanceM = 0.0f;
    // #53 smooth time-of-day interpolation state
    bool bAtmosphereInit = false;
    float CurSunPitch = -16.0f, CurSunYaw = -58.0f, CurSunIntensity = 8.5f, CurSkyIntensity = 1.0f;
    FLinearColor CurSunColor = FLinearColor(1.0f, 0.878f, 0.698f);
    FLinearColor CurSkyColor = FLinearColor(1.0f, 0.96f, 0.90f);
    float CurFogDensity = 0.0055f;
    FLinearColor CurFogColor = FLinearColor(0.55f, 0.46f, 0.34f);
    float CurWhiteTemp = 7250.0f, CurExposureBias = 0.35f;
    FVector4 CurGainHi = FVector4(1.10, 1.03, 0.90, 1.0);
    FVector4 CurGainSh = FVector4(0.91, 0.96, 1.07, 1.0);
    FVector4 CurSat = FVector4(1.08, 1.04, 1.02, 1.0);
    float CurWetness = 0.0f;
    bool bNearChaiTapri = false;
    float TapriToastTimer = 0.0f;
    TWeakObjectPtr<AActor> CachedChaiTapri;
    bool bTapriSearched = false;
    ERoadSurface CurrentSurface = ERoadSurface::Asphalt;
    float ActiveGripMu = 0.90f;
    float ActiveRollCoeff = 0.015f;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> TailLampMID;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> HeadlampLensMID;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> SignalAmberMID;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> ForkSignalAmberMID;

    bool IsSteeringSlot(EBikePartSlot Slot) const
    {
        return Slot == EBikePartSlot::Handlebar || Slot == EBikePartSlot::Mirrors ||
               Slot == EBikePartSlot::Headlamp || Slot == EBikePartSlot::Windshield ||
               Slot == EBikePartSlot::FrontWheel;
    }
};
