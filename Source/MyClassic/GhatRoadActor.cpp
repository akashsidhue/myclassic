#include "GhatRoadActor.h"

#include "Components/SplineComponent.h"
#include "Components/SplineMeshComponent.h"
#include "Engine/StaticMesh.h"

AGhatRoadActor::AGhatRoadActor()
{
    PrimaryActorTick.bCanEverTick = false;

    RoadSpline = CreateDefaultSubobject<USplineComponent>(TEXT("RoadSpline"));
    RootComponent = RoadSpline;

    // Seed a gentle ascending S-curve ghat stretch so dropping the actor shows shape immediately.
    RoadSpline->ClearSplinePoints(false);
    RoadSpline->AddSplinePoint(FVector(0.0f, 0.0f, 0.0f), ESplineCoordinateSpace::Local, false);
    RoadSpline->AddSplinePoint(FVector(2000.0f, 600.0f, 120.0f), ESplineCoordinateSpace::Local, false);
    RoadSpline->AddSplinePoint(FVector(4200.0f, -700.0f, 260.0f), ESplineCoordinateSpace::Local, false);
    RoadSpline->AddSplinePoint(FVector(6500.0f, 250.0f, 380.0f), ESplineCoordinateSpace::Local, true);
}

void AGhatRoadActor::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);

    for (USplineMeshComponent* Seg : RoadSegments)
    {
        if (Seg)
        {
            Seg->DestroyComponent();
        }
    }
    RoadSegments.Reset();

    if (!RoadMesh || !RoadSpline)
    {
        return;
    }

    const int32 NumPoints = RoadSpline->GetNumberOfSplinePoints();
    const int32 NumSegments = RoadSpline->IsClosedLoop() ? NumPoints : NumPoints - 1;
    if (NumSegments <= 0)
    {
        return;
    }

    const FVector2D Scale(WidthScale, 1.0f);
    for (int32 i = 0; i < NumSegments; ++i)
    {
        const int32 Next = (i + 1) % NumPoints;
        FVector StartPos, StartTangent, EndPos, EndTangent;
        RoadSpline->GetLocationAndTangentAtSplinePoint(i, StartPos, StartTangent, ESplineCoordinateSpace::Local);
        RoadSpline->GetLocationAndTangentAtSplinePoint(Next, EndPos, EndTangent, ESplineCoordinateSpace::Local);

        USplineMeshComponent* Seg = NewObject<USplineMeshComponent>(this);
        Seg->SetMobility(EComponentMobility::Movable);
        Seg->SetupAttachment(RoadSpline);
        Seg->SetStaticMesh(RoadMesh);
        Seg->SetForwardAxis(ESplineMeshAxis::X);
        Seg->SetStartAndEnd(StartPos, StartTangent, EndPos, EndTangent, true);
        Seg->SetStartScale(Scale);
        Seg->SetEndScale(Scale);
        Seg->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Seg->RegisterComponent();

        RoadSegments.Add(Seg);
    }
}
