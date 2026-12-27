#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "BikeModTypes.h"
#include "BikePawn.generated.h"

class UStaticMeshComponent;
class USpringArmComponent;
class UCameraComponent;
class UAudioComponent;
class UMaterialInterface;
class USoundBase;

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

    UFUNCTION(BlueprintCallable, Category = "Bike|Garage")
    void ToggleGarageMode();

    UFUNCTION(BlueprintCallable, Category = "Bike|Garage")
    void SetGarageMode(bool bEnabled);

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
    float GetSpeedKmh() const { return FMath::Abs(CurrentSpeedCmPerSec) * 0.036f; }

protected:
    virtual void BeginPlay() override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UStaticMeshComponent> BaseBikeMesh;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
    TObjectPtr<USpringArmComponent> SpringArm;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
    TObjectPtr<UCameraComponent> Camera;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Audio")
    TObjectPtr<UAudioComponent> ExhaustAudio;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<UBikeSpecData> InitialBikeSpec;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    TObjectPtr<USoundBase> DefaultExhaustSound;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Ride")
    float GroundClearanceCm = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Braking", meta = (ClampMin = "0.1", ClampMax = "1.5"))
    float TireGripMu = 0.85f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike|Braking", meta = (ClampMin = "0.0", ClampMax = "1.0"))
    float FrontBrakeBias = 0.70f;

private:
    void RecomputeStats();
    void SetThrottleInput(float Value);
    void SetSteerInput(float Value);
    void AddLookYaw(float Value);
    void AddLookPitch(float Value);
    void StartBrake();
    void StopBrake();
    void ZoomCamera(float DeltaLength);
    void ZoomIn();
    void ZoomOut();
    void ApplyInputMode();

    bool bGarageMode = true;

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
    bool bBraking = false;
    float CurrentSpeedCmPerSec = 0.0f;
    float CurrentLeanDeg = 0.0f;
    float CurrentPitchDeg = 0.0f;
    float CurrentBrakeForce = 0.0f;
};
