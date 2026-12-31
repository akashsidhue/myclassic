#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GhatRoadActor.generated.h"

class USplineComponent;
class USplineMeshComponent;
class UStaticMesh;
class ALandscape;
class UMaterialInstanceDynamic;

/** Spline road generator for short ghat/hairpin stretches.
 * shortcut: for 10+ km open-world highways, prefer UE5 native Landscape Splines or PCG across World Partition tiles. */
UCLASS()
class MYCLASSIC_API AGhatRoadActor : public AActor
{
    GENERATED_BODY()

public:
    AGhatRoadActor();

    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void Tick(float DeltaTime) override;

    UFUNCTION(BlueprintCallable, CallInEditor, Category = "Road")
    void RebuildRoad() { OnConstruction(GetActorTransform()); }

    /** True when WorldPos lies laterally on the laterite shoulder (> 3.8 m from centerline). */
    bool IsPointOnShoulder(const FVector& WorldPos) const;

    /** Closest road deck transform (+Z raised safely above asphalt) for recover-to-road (#19). */
    FTransform GetClosestRoadTransform(const FVector& WorldPos) const;

    /** Sampled world-XY centerline points for the lightweight UCanvas minimap (#82). */
    void GetRoadPoints2D(TArray<FVector2D>& OutPoints, int32 NumSamples = 32) const;

    /** Distance along spline in metres for timed checkpoint run (#74). */
    float GetDistanceAlongRoadM(const FVector& WorldPos) const;

    /** True when a roadside cow/dog sits ahead of the bike within MaxDistM (#72). */
    bool IsAnimalHazardAhead(const FVector& BikePos, float MaxDistM = 45.0f) const;

    /** Expected lateral lane sign for Indian left-hand traffic: -1 (left) moving forward, +1 oncoming (#70). */
    static float GetTrafficLaneSign(int32 Dir) { return Dir >= 0 ? -1.0f : 1.0f; }

    /** Dynamically adjusts M_Asphalt roughness range for dry (0) vs monsoon wet tarmac (1). */
    UFUNCTION(BlueprintCallable, Category = "Road|Weather")
    void SetWetness(float Wetness);

#if WITH_EDITOR
    /** Editor-only helper to import a 16-bit grayscale PNG straight into a UE 5.4 World Partition Landscape. */
    UFUNCTION(BlueprintCallable, Category = "Road|Editor")
    static bool ImportHeightmapPng16(ALandscape* Landscape, const FString& PngPath);
#endif

protected:
    virtual void BeginPlay() override;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Road")
    TObjectPtr<USplineComponent> RoadSpline;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Road")
    TObjectPtr<UStaticMesh> RoadMesh;

    /** Optional parapet-free road segment override for the 0..BenchEndDistM benchmark stretch (replaced by scanned barriers). */
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Road")
    TObjectPtr<UStaticMesh> BenchRoadMesh;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Road", meta = (ClampMin = "0.0"))
    float BenchEndDistM = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Road", meta = (ClampMin = "0.1"))
    float WidthScale = 1.0f;

private:
    UPROPERTY(Transient)
    TArray<TObjectPtr<USplineMeshComponent>> RoadSegments;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> SpeedBreakers;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> WetAsphaltMID;

    struct FTrafficUnit
    {
        TObjectPtr<UStaticMeshComponent> BodyComp;
        TObjectPtr<UStaticMeshComponent> RoofComp;
        float DistCm = 0.0f;
        float CurSpeedCmps = 0.0f;
        float BaseSpeedCmps = 0.0f;
        float LaneOffsetCm = 0.0f;
        float HalfHeightCm = 70.0f;
        int32 Dir = 1;
        bool bIsAnimal = false;
    };

    TArray<FTrafficUnit> TrafficUnits;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> LandmarkComps;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> WaterfallStrips;
    float WaterfallPhase = 0.0f;
    void SpawnTrafficAndAnimals();
    void SpawnLandmarks();
};
