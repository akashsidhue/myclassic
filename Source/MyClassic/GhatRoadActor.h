#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GhatRoadActor.generated.h"

class USplineComponent;
class USplineMeshComponent;
class UStaticMesh;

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
};
