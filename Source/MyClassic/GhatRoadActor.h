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

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Road", meta = (ClampMin = "0.1"))
    float WidthScale = 1.0f;

private:
    UPROPERTY(Transient)
    TArray<TObjectPtr<USplineMeshComponent>> RoadSegments;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> SpeedBreakers;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> WetAsphaltMID;
};
