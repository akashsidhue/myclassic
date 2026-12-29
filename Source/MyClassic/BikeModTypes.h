#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "BikeModTypes.generated.h"

class UStaticMesh;
class UMaterialInterface;
class USoundBase;

UENUM(BlueprintType)
enum class EBikePartSlot : uint8
{
    Exhaust,
    Handlebar,
    Seat,
    FrontWheel,
    RearWheel,
    CrashGuard,
    Windshield,
    Mirrors,
    Headlamp,
    Panniers,
    BashPlate,
    FuelTankPaint
};

/** Base specs on UBikeSpecData; additive deltas on UBikePartData. */
USTRUCT(BlueprintType)
struct FBikeStats
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stats")
    float WeightKg = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stats")
    float TorqueNm = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stats")
    float PeakPowerBhp = 0.0f;

    /** Base pitch multiplier (1.0 stock); parts supply additive offset (e.g. -0.15 for deeper thump). */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stats")
    float ExhaustPitch = 0.0f;

    FBikeStats& operator+=(const FBikeStats& Other)
    {
        WeightKg += Other.WeightKg;
        TorqueNm += Other.TorqueNm;
        PeakPowerBhp += Other.PeakPowerBhp;
        ExhaustPitch += Other.ExhaustPitch;
        return *this;
    }
};

/** Optional rider IK socket overrides in bike-local cm (set on Handlebar/Seat parts in Data/*.json). */
USTRUCT(BlueprintType)
struct FRiderPartOffsets
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    bool bHasSeatHip = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    FVector SeatHipOffset = FVector(-31.0f, 0.0f, 92.5f);

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    bool bHasGrips = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    FVector GripLeftOffset = FVector(23.5f, -31.5f, 111.5f);

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    FVector GripRightOffset = FVector(23.5f, 31.5f, 111.5f);

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    bool bHasPegs = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    FVector PegLeftOffset = FVector(2.0f, -22.5f, 35.0f);

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    FVector PegRightOffset = FVector(2.0f, 22.5f, 35.0f);

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    bool bHasTorsoLean = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    float TorsoLeanForwardDeg = 8.0f;
};

UCLASS(BlueprintType)
class MYCLASSIC_API UBikePartData : public UDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Part")
    FName PartId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Part")
    FText DisplayName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Part")
    FText Brand;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Part")
    EBikePartSlot Slot = EBikePartSlot::Exhaust;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visual")
    TSoftObjectPtr<UStaticMesh> Mesh;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visual")
    FName AttachSocket;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visual")
    TSoftObjectPtr<UMaterialInterface> MaterialOverride;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stats")
    FBikeStats StatDelta;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Audio")
    TSoftObjectPtr<USoundBase> ExhaustSound;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Rider")
    FRiderPartOffsets RiderOffsets;

    /** Empty list means the part fits every bike. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Compatibility")
    TArray<FName> CompatibleBikeIds;
};

UCLASS(BlueprintType)
class MYCLASSIC_API UBikeSpecData : public UDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    FName BikeId;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bike")
    FText DisplayName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Visual")
    TSoftObjectPtr<UStaticMesh> BaseMesh;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stats")
    FBikeStats BaseStats{195.0f, 27.0f, 20.2f, 1.0f};

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Parts")
    TArray<TObjectPtr<UBikePartData>> DefaultParts;

    /** Full list of compatible parts exposed in the Garage mod builder. */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Parts")
    TArray<TObjectPtr<UBikePartData>> AvailableParts;
};
