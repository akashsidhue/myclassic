#include "GhatRoadActor.h"

#include "Components/SplineComponent.h"
#include "Components/SplineMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"

#if WITH_EDITOR
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Landscape.h"
#include "LandscapeEdit.h"
#include "LandscapeInfo.h"
#include "Misc/FileHelper.h"
#include "Modules/ModuleManager.h"
#endif

AGhatRoadActor::AGhatRoadActor()
{
    PrimaryActorTick.bCanEverTick = true;

    RoadSpline = CreateDefaultSubobject<USplineComponent>(TEXT("RoadSpline"));
    RootComponent = RoadSpline;

    // Seed a gentle ascending S-curve ghat stretch so dropping the actor shows shape immediately.
    RoadSpline->ClearSplinePoints(false);
    RoadSpline->AddSplinePoint(FVector(0.0f, 0.0f, 0.0f), ESplineCoordinateSpace::Local, false);
    RoadSpline->AddSplinePoint(FVector(2000.0f, 600.0f, 120.0f), ESplineCoordinateSpace::Local, false);
    RoadSpline->AddSplinePoint(FVector(4200.0f, -700.0f, 260.0f), ESplineCoordinateSpace::Local, false);
    RoadSpline->AddSplinePoint(FVector(6500.0f, 250.0f, 380.0f), ESplineCoordinateSpace::Local, true);
}

void AGhatRoadActor::BeginPlay()
{
    Super::BeginPlay();

    // Adopt serialized spline meshes (never duplicate them); rebuild only if none exist.
    if (RoadSegments.Num() == 0)
    {
        TArray<USplineMeshComponent*> Existing;
        GetComponents<USplineMeshComponent>(Existing);
        for (USplineMeshComponent* Seg : Existing)
        {
            if (Seg)
            {
                Seg->DestroyComponent();
            }
        }
        if (RoadMesh)
        {
            RebuildRoad();
        }
    }

    // Verify cooked road collision hit right above s=10 m in log.
    if (UWorld* World = GetWorld(); World && RoadSpline)
    {
        const FVector P = RoadSpline->GetLocationAtDistanceAlongSpline(1000.0f, ESplineCoordinateSpace::World);
        FHitResult Hit;
        const bool bHit = World->LineTraceSingleByChannel(Hit, P + FVector(0, 0, 200), P - FVector(0, 0, 200), ECC_Visibility);
        UE_LOG(LogTemp, Log, TEXT("GhatRoad BeginPlay: segs=%d s10_hit=%d actor=%s dz=%.1f"),
            RoadSegments.Num(), bHit ? 1 : 0, Hit.GetActor() ? *Hit.GetActor()->GetName() : TEXT("None"),
            bHit ? (Hit.ImpactPoint.Z - P.Z) : -999.0f);
    }

    SpawnTrafficAndAnimals();
    SpawnLandmarks();
}

void AGhatRoadActor::SpawnTrafficAndAnimals()
{
    for (FTrafficUnit& U : TrafficUnits)
    {
        if (U.BodyComp) { U.BodyComp->DestroyComponent(); }
        if (U.RoofComp) { U.RoofComp->DestroyComponent(); }
    }
    TrafficUnits.Reset();

    if (!RoadSpline)
    {
        return;
    }
    UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    if (!CubeMesh)
    {
        return;
    }
    const float SplineLen = RoadSpline->GetSplineLength();
    if (SplineLen < 12000.0f)
    {
        return;
    }

    UMaterialInterface* MatYellow = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_CenterYellow.M_CenterYellow"));
    UMaterialInterface* MatWhite  = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_WhitePaint.M_WhitePaint"));
    UMaterialInterface* MatRed    = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Materials/M_ToolRed.M_ToolRed"));
    UMaterialInterface* MatWood   = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Materials/M_StudioWood.M_StudioWood"));

    // shortcut: stylized BasicShapes traffic & animals until licensed CC0 meshes are imported (#70-#72).
    auto AddUnit = [&](float StartDistCm, float SpeedCmps, int32 Dir, float LaneMagCm, const FVector& BodyScale, const FVector& RoofScale, float RoofZOff, UMaterialInterface* Mat, bool bAnimal)
    {
        if (StartDistCm >= SplineLen - 1500.0f)
        {
            return;
        }
        FTrafficUnit Unit;
        Unit.DistCm = StartDistCm;
        Unit.BaseSpeedCmps = SpeedCmps;
        Unit.CurSpeedCmps = SpeedCmps;
        Unit.Dir = Dir;
        Unit.LaneOffsetCm = GetTrafficLaneSign(Dir) * LaneMagCm;
        Unit.HalfHeightCm = BodyScale.Z * 50.0f;
        Unit.bIsAnimal = bAnimal;

        UStaticMeshComponent* Body = NewObject<UStaticMeshComponent>(this);
        Body->SetMobility(EComponentMobility::Movable);
        Body->SetupAttachment(RoadSpline);
        Body->SetStaticMesh(CubeMesh);
        Body->SetRelativeScale3D(BodyScale);
        Body->SetCollisionProfileName(TEXT("BlockAll"));
        Body->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        if (Mat) { Body->SetMaterial(0, Mat); }
        Body->RegisterComponent();
        Unit.BodyComp = Body;

        if (!RoofScale.IsNearlyZero())
        {
            UStaticMeshComponent* Roof = NewObject<UStaticMeshComponent>(this);
            Roof->SetMobility(EComponentMobility::Movable);
            Roof->SetupAttachment(Body);
            Roof->SetStaticMesh(CubeMesh);
            // Seat cabin/head flush directly onto lower body (no floating gap!)
            Roof->SetRelativeLocation(FVector(bAnimal ? 32.0f : -4.0f, 0.0f, RoofZOff));
            Roof->SetRelativeScale3D(RoofScale);
            Roof->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            UMaterialInterface* CabinMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_ParapetBlack.M_ParapetBlack"));
            if (bAnimal) { if (Mat) { Roof->SetMaterial(0, Mat); } }
            else if (CabinMat) { Roof->SetMaterial(0, CabinMat); }
            else if (MatWhite) { Roof->SetMaterial(0, MatWhite); }
            Roof->RegisterComponent();
            Unit.RoofComp = Roof;
        }

        const FVector Pos = RoadSpline->GetLocationAtDistanceAlongSpline(Unit.DistCm, ESplineCoordinateSpace::Local);
        const FRotator Rot = RoadSpline->GetRotationAtDistanceAlongSpline(Unit.DistCm, ESplineCoordinateSpace::Local);
        const FVector Right = FRotationMatrix(Rot).GetUnitAxis(EAxis::Y);
        Body->SetRelativeLocation(Pos + Right * Unit.LaneOffsetCm + FVector(0.0f, 0.0f, Unit.HalfHeightCm));
        Body->SetRelativeRotation(FRotator(Rot.Pitch, Rot.Yaw + (Dir < 0 ? 180.0f : 0.0f), 0.0f));
        TrafficUnits.Add(Unit);
    };

    UMaterialInterface* MatDark = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_CurbDark.M_CurbDark"));
    UMaterialInterface* MatPYel = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_ParapetYellow.M_ParapetYellow"));
    // Indian left-hand traffic (#70): grounded low-slung silhouettes with flush cabins (zero floating yellow cubes!).
    AddUnit(13000.0f, 720.0f,  1, 185.0f, FVector(2.35f, 1.25f, 0.92f), FVector(0.72f, 0.92f, 0.52f), 62.0f, MatPYel ? MatPYel : MatYellow, false); // Auto-rickshaw
    AddUnit(24000.0f, 1050.0f, -1, 185.0f, FVector(3.85f, 1.68f, 0.72f), FVector(0.54f, 0.88f, 0.62f), 68.0f, MatWhite, false);  // Car
    AddUnit(31500.0f, 680.0f,  1, 185.0f, FVector(5.40f, 2.10f, 1.55f), FVector(0.30f, 0.92f, 0.45f), 58.0f, MatDark ? MatDark : MatWood, false);   // Cargo truck
    AddUnit(41000.0f, 920.0f, -1, 185.0f, FVector(7.20f, 2.20f, 2.05f), FVector::ZeroVector, 0.0f, MatRed, false);              // State bus
    // Occasional roadside cow & dog seated flush on shoulder edge (#72)
    AddUnit(16500.0f, 0.0f, 1, 295.0f, FVector(1.65f, 0.68f, 0.95f), FVector(0.32f, 0.54f, 0.36f), 42.0f, MatWhite, true);      // Cow
    AddUnit(29500.0f, 0.0f, -1, 315.0f, FVector(0.85f, 0.34f, 0.46f), FVector(0.34f, 0.66f, 0.40f), 40.0f, MatWood, true);      // Dog

    UE_LOG(LogTemp, Log, TEXT("GhatTraffic BeginPlay: spawned=%d"), TrafficUnits.Num());
}

void AGhatRoadActor::SpawnLandmarks()
{
    for (UStaticMeshComponent* C : LandmarkComps) { if (C) { C->DestroyComponent(); } }
    LandmarkComps.Reset();
    WaterfallStrips.Reset();

    if (!RoadSpline || RoadSpline->GetSplineLength() < 40000.0f)
    {
        return;
    }
    UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    if (!CubeMesh)
    {
        return;
    }
    UMaterialInterface* MatWhite  = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_WhitePaint.M_WhitePaint"));
    UMaterialInterface* MatRed    = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Materials/M_ToolRed.M_ToolRed"));
    UMaterialInterface* MatWood   = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Materials/M_StudioWood.M_StudioWood"));
    UMaterialInterface* MatYellow = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_CenterYellow.M_CenterYellow"));

    auto Place = [&](float DistCm, float SideCm, float ZOffCm, const FVector& Scale, const FRotator& AddRot, UMaterialInterface* Mat, bool bBlock) -> UStaticMeshComponent*
    {
        const FVector Pos = RoadSpline->GetLocationAtDistanceAlongSpline(DistCm, ESplineCoordinateSpace::Local);
        const FRotator Rot = RoadSpline->GetRotationAtDistanceAlongSpline(DistCm, ESplineCoordinateSpace::Local);
        const FVector Right = FRotationMatrix(Rot).GetUnitAxis(EAxis::Y);
        UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(this);
        Comp->SetMobility(EComponentMobility::Movable);
        Comp->SetupAttachment(RoadSpline);
        Comp->SetStaticMesh(CubeMesh);
        Comp->SetRelativeLocation(Pos + Right * SideCm + FVector(0.0f, 0.0f, ZOffCm));
        Comp->SetRelativeRotation(Rot + AddRot);
        Comp->SetRelativeScale3D(Scale);
        Comp->SetCollisionProfileName(bBlock ? TEXT("BlockAll") : TEXT("NoCollision"));
        Comp->SetCollisionEnabled(bBlock ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
        if (Mat) { Comp->SetMaterial(0, Mat); }
        Comp->RegisterComponent();
        LandmarkComps.Add(Comp);
        return Comp;
    };

    // #51a Scenic Viewpoint pull-out (s=120 m, right valley overlook)
    Place(12000.0f, 620.0f, 0.0f,   FVector(8.5f, 3.2f, 0.16f), FRotator::ZeroRotator, MatWhite, true);
    Place(12000.0f, 760.0f, 70.0f,  FVector(8.5f, 0.22f, 1.1f), FRotator::ZeroRotator, MatRed, true);
    Place(11650.0f, 540.0f, 145.0f, FVector(0.25f, 1.6f, 0.9f), FRotator::ZeroRotator, MatYellow, false);

    // #51b Hillside Waterfall Cascade (s=260 m, left cliffside animated falling sheets)
    for (int32 i = 0; i < 4; ++i)
    {
        UStaticMeshComponent* Strip = Place(25800.0f + i * 95.0f, -920.0f, 240.0f + i * 60.0f, FVector(0.85f, 0.30f, 4.8f), FRotator(-18.0f, 0.0f, 0.0f), MatWhite, false);
        WaterfallStrips.Add(Strip);
    }

    // #51c Small Ghat Village Cluster (s=380 m, 3 terracotta-roofed huts off left shoulder)
    const float HutDists[3] = {37200.0f, 38100.0f, 39000.0f};
    const float HutSides[3] = {-780.0f, -940.0f, -810.0f};
    for (int32 h = 0; h < 3; ++h)
    {
        Place(HutDists[h], HutSides[h], 145.0f, FVector(4.4f, 3.8f, 2.9f), FRotator::ZeroRotator, MatWhite, true);
        Place(HutDists[h], HutSides[h], 320.0f, FVector(5.0f, 4.5f, 0.75f), FRotator(0.0f, 0.0f, h % 2 == 0 ? 4.0f : -4.0f), h == 1 ? MatRed : MatWood, false);
    }
    UE_LOG(LogTemp, Log, TEXT("GhatLandmarks BeginPlay: comps=%d waterfalls=%d"), LandmarkComps.Num(), WaterfallStrips.Num());
}

void AGhatRoadActor::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    const float Dt = FMath::Clamp(DeltaTime, 0.0f, 0.05f);
    if (WaterfallStrips.Num() > 0)
    {
        WaterfallPhase = FMath::Fmod(WaterfallPhase + Dt * 2.2f, 1.0f);
        for (int32 i = 0; i < WaterfallStrips.Num(); ++i)
        {
            if (UStaticMeshComponent* S = WaterfallStrips[i])
            {
                const float Cycle = FMath::Fmod(WaterfallPhase + i * 0.25f, 1.0f);
                const float Sz = 4.2f + 1.2f * FMath::Sin(Cycle * TWO_PI);
                S->SetRelativeScale3D(FVector(0.85f, 0.30f, Sz));
            }
        }
    }
    if (!RoadSpline || TrafficUnits.Num() == 0)
    {
        return;
    }

    const float SplineLen = RoadSpline->GetSplineLength();
    const APawn* PlayerPawn = UGameplayStatics::GetPlayerPawn(this, 0);
    const float PlayerDistCm = PlayerPawn ? (GetDistanceAlongRoadM(PlayerPawn->GetActorLocation()) * 100.0f) : -99999.0f;
    const FVector PlayerPos = PlayerPawn ? PlayerPawn->GetActorLocation() : FVector::ZeroVector;
    const float PlayerLane = (PlayerPawn && RoadSpline)
        ? FVector::DotProduct(PlayerPos - RoadSpline->FindLocationClosestToWorldLocation(PlayerPos, ESplineCoordinateSpace::World),
                              FRotationMatrix(RoadSpline->FindRotationClosestToWorldLocation(PlayerPos, ESplineCoordinateSpace::World)).GetUnitAxis(EAxis::Y))
        : 9999.0f;

    for (int32 i = 0; i < TrafficUnits.Num(); ++i)
    {
        FTrafficUnit& U = TrafficUnits[i];
        if (!U.BodyComp || U.bIsAnimal)
        {
            continue;
        }

        // #71 Slow or stop smoothly when player, another vehicle, or roadside animal is ahead in same lane.
        float TargetSpeed = U.BaseSpeedCmps;
        const float ToPlayer = (PlayerDistCm - U.DistCm) * U.Dir;
        if (PlayerPawn && ToPlayer > 250.0f && ToPlayer < 2200.0f && FMath::Abs(PlayerLane - U.LaneOffsetCm) < 220.0f)
        {
            TargetSpeed = ToPlayer < 950.0f ? 0.0f : U.BaseSpeedCmps * 0.35f;
        }
        for (int32 j = 0; j < TrafficUnits.Num(); ++j)
        {
            if (i == j) { continue; }
            const FTrafficUnit& Other = TrafficUnits[j];
            const float Gap = (Other.DistCm - U.DistCm) * U.Dir;
            if (Gap > 300.0f && Gap < 2000.0f && FMath::Abs(Other.LaneOffsetCm - U.LaneOffsetCm) < 180.0f)
            {
                TargetSpeed = Gap < 900.0f ? 0.0f : FMath::Min(TargetSpeed, Other.bIsAnimal ? 250.0f : Other.CurSpeedCmps * 0.6f);
            }
        }

        U.CurSpeedCmps = FMath::FInterpTo(U.CurSpeedCmps, TargetSpeed, Dt, TargetSpeed < U.CurSpeedCmps ? 5.0f : 2.2f);
        U.DistCm += U.Dir * U.CurSpeedCmps * Dt;
        if (U.DistCm > SplineLen - 1200.0f) { U.DistCm = 1800.0f; }
        else if (U.DistCm < 1200.0f) { U.DistCm = SplineLen - 1800.0f; }

        const FVector Pos = RoadSpline->GetLocationAtDistanceAlongSpline(U.DistCm, ESplineCoordinateSpace::Local);
        const FRotator Rot = RoadSpline->GetRotationAtDistanceAlongSpline(U.DistCm, ESplineCoordinateSpace::Local);
        const FVector Right = FRotationMatrix(Rot).GetUnitAxis(EAxis::Y);
        U.BodyComp->SetRelativeLocation(Pos + Right * U.LaneOffsetCm + FVector(0.0f, 0.0f, U.HalfHeightCm));
        U.BodyComp->SetRelativeRotation(FRotator(U.Dir > 0 ? Rot.Pitch : -Rot.Pitch, Rot.Yaw + (U.Dir < 0 ? 180.0f : 0.0f), 0.0f));
    }
}

bool AGhatRoadActor::IsAnimalHazardAhead(const FVector& BikePos, float MaxDistM) const
{
    if (!RoadSpline)
    {
        return false;
    }
    const float BikeDistCm = GetDistanceAlongRoadM(BikePos) * 100.0f;
    for (const FTrafficUnit& U : TrafficUnits)
    {
        if (!U.bIsAnimal)
        {
            continue;
        }
        const float DiffM = (U.DistCm - BikeDistCm) * 0.01f;
        if (DiffM > 2.0f && DiffM <= MaxDistM)
        {
            return true;
        }
    }
    return false;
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
    for (UStaticMeshComponent* Bump : SpeedBreakers)
    {
        if (Bump)
        {
            Bump->DestroyComponent();
        }
    }
    SpeedBreakers.Reset();

    if (!RoadMesh || !RoadSpline)
    {
        return;
    }

    const float SplineLen = RoadSpline->GetSplineLength();
    const int32 NumSegments = FMath::Max(1, FMath::RoundToInt(SplineLen / 1000.0f));
    const float SegLen = SplineLen / static_cast<float>(NumSegments);
    const FVector2D Scale(WidthScale, 1.0f);
    // Resample every ~10m so SM_GhatRoadSeg never stretches into giant parapets/dashes or mitered kinks.
    for (int32 i = 0; i < NumSegments; ++i)
    {
        const float D0 = i * SegLen;
        const float D1 = (i + 1) * SegLen;
        const FVector StartPos = RoadSpline->GetLocationAtDistanceAlongSpline(D0, ESplineCoordinateSpace::Local);
        const FVector EndPos = RoadSpline->GetLocationAtDistanceAlongSpline(D1, ESplineCoordinateSpace::Local);
        const FVector StartTangent = RoadSpline->GetTangentAtDistanceAlongSpline(D0, ESplineCoordinateSpace::Local).GetClampedToMaxSize(SegLen);
        const FVector EndTangent = RoadSpline->GetTangentAtDistanceAlongSpline(D1, ESplineCoordinateSpace::Local).GetClampedToMaxSize(SegLen);

        USplineMeshComponent* Seg = NewObject<USplineMeshComponent>(this);
        Seg->SetMobility(EComponentMobility::Movable);
        Seg->SetupAttachment(RoadSpline);
        UStaticMesh* SegMesh = (BenchRoadMesh && D0 < BenchEndDistM * 100.0f) ? BenchRoadMesh.Get() : RoadMesh.Get();
        Seg->SetStaticMesh(SegMesh);
        Seg->SetForwardAxis(ESplineMeshAxis::X);
        Seg->SetCollisionProfileName(TEXT("BlockAll"));
        Seg->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        Seg->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Seg->SetStartAndEnd(StartPos, StartTangent, EndPos, EndTangent, false);
        Seg->SetStartScale(Scale, false);
        Seg->SetEndScale(Scale, false);
        Seg->UpdateMesh();
        Seg->RegisterComponent();
        Seg->RecreatePhysicsState();

        RoadSegments.Add(Seg);
    }

    // Three yellow Indian highway speedbreakers aligned perpendicular to the road spline (s=95, 235, 365 m).
    if (UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")))
    {
        UMaterialInterface* YellowMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_CenterYellow.M_CenterYellow"));
        const float BumpDists[] = {9500.0f, 23500.0f, 36500.0f};
        for (float D : BumpDists)
        {
            if (D >= SplineLen - 2000.0f)
            {
                continue;
            }
            const FVector Pos = RoadSpline->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::Local);
            const FRotator Rot = RoadSpline->GetRotationAtDistanceAlongSpline(D, ESplineCoordinateSpace::Local);
            UStaticMeshComponent* Bump = NewObject<UStaticMeshComponent>(this);
            Bump->SetMobility(EComponentMobility::Movable);
            Bump->SetupAttachment(RoadSpline);
            Bump->SetStaticMesh(CubeMesh);
            // BasicShapes/Cube (100 cm) -> 1.6 m long x 7.4 m wide x 0.16 m thick (~3.5 cm exposed above asphalt)
            Bump->SetRelativeLocation(Pos + FVector(0.0f, 0.0f, -4.5f));
            Bump->SetRelativeRotation(Rot);
            Bump->SetRelativeScale3D(FVector(1.60f, 7.40f, 0.16f));
            Bump->SetCollisionProfileName(TEXT("BlockAll"));
            Bump->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
            Bump->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
            if (YellowMat)
            {
                Bump->SetMaterial(0, YellowMat);
            }
            Bump->RegisterComponent();
            SpeedBreakers.Add(Bump);
        }

        // Roadside kilometre stones (every 100 m) and speedbreaker warning signs (#47) on outer shoulder (+4.7 m).
        UMaterialInterface* WhiteMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_WhitePaint.M_WhitePaint"));
        auto SpawnProp = [&](const FVector& LocalPos, const FRotator& LocalRot, const FVector& Scale, UMaterialInterface* Mat)
        {
            UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(this);
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetupAttachment(RoadSpline);
            Comp->SetStaticMesh(CubeMesh);
            Comp->SetRelativeLocation(LocalPos);
            Comp->SetRelativeRotation(LocalRot);
            Comp->SetRelativeScale3D(Scale);
            Comp->SetCollisionProfileName(TEXT("BlockAll"));
            Comp->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
            if (Mat)
            {
                Comp->SetMaterial(0, Mat);
            }
            Comp->RegisterComponent();
            SpeedBreakers.Add(Comp);
        };

        for (float D = 10000.0f; D < SplineLen - 2000.0f; D += 10000.0f)
        {
            const FVector Pos = RoadSpline->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::Local);
            const FRotator Rot = RoadSpline->GetRotationAtDistanceAlongSpline(D, ESplineCoordinateSpace::Local);
            const FVector Right = FRotationMatrix(Rot).GetUnitAxis(EAxis::Y);
            const FVector Base = Pos + Right * 475.0f;
            SpawnProp(Base + FVector(0.0f, 0.0f, 22.0f), Rot, FVector(0.24f, 0.42f, 0.56f), WhiteMat);
            SpawnProp(Base + FVector(0.0f, 0.0f, 58.0f), Rot, FVector(0.26f, 0.44f, 0.22f), YellowMat);
        }
        for (float D : BumpDists)
        {
            const float SignD = D - 1400.0f;
            if (SignD <= 1000.0f || SignD >= SplineLen - 2000.0f)
            {
                continue;
            }
            const FVector Pos = RoadSpline->GetLocationAtDistanceAlongSpline(SignD, ESplineCoordinateSpace::Local);
            const FRotator Rot = RoadSpline->GetRotationAtDistanceAlongSpline(SignD, ESplineCoordinateSpace::Local);
            const FVector Right = FRotationMatrix(Rot).GetUnitAxis(EAxis::Y);
            const FVector Base = Pos + Right * 465.0f;
            SpawnProp(Base + FVector(0.0f, 0.0f, 90.0f), Rot, FVector(0.09f, 0.09f, 1.90f), WhiteMat);
            SpawnProp(Base + FVector(0.0f, 0.0f, 185.0f), FRotator(0.0f, Rot.Yaw, 45.0f), FVector(0.06f, 0.58f, 0.58f), YellowMat);
        }
    }
    WetAsphaltMID = nullptr;
}

void AGhatRoadActor::GetRoadPoints2D(TArray<FVector2D>& OutPoints, int32 NumSamples) const
{
    OutPoints.Reset();
    if (!RoadSpline || NumSamples < 2)
    {
        return;
    }
    const float Len = RoadSpline->GetSplineLength();
    for (int32 i = 0; i < NumSamples; ++i)
    {
        const float D = (Len * i) / (NumSamples - 1);
        const FVector P = RoadSpline->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
        OutPoints.Add(FVector2D(P.X, P.Y));
    }
}

float AGhatRoadActor::GetDistanceAlongRoadM(const FVector& WorldPos) const
{
    if (!RoadSpline)
    {
        return 0.0f;
    }
    const float Key = RoadSpline->FindInputKeyClosestToWorldLocation(WorldPos);
    return RoadSpline->GetDistanceAlongSplineAtSplineInputKey(Key) * 0.01f;
}

bool AGhatRoadActor::IsPointOnShoulder(const FVector& WorldPos) const
{
    if (!RoadSpline)
    {
        return false;
    }
    const FVector Closest = RoadSpline->FindLocationClosestToWorldLocation(WorldPos, ESplineCoordinateSpace::World);
    return FVector::Dist2D(WorldPos, Closest) > 380.0f;
}

FTransform AGhatRoadActor::GetClosestRoadTransform(const FVector& WorldPos) const
{
    if (!RoadSpline)
    {
        return FTransform(FRotator::ZeroRotator, WorldPos + FVector(0.0f, 0.0f, 110.0f));
    }
    const float Key = RoadSpline->FindInputKeyClosestToWorldLocation(WorldPos);
    const FVector Pos = RoadSpline->GetLocationAtSplineInputKey(Key, ESplineCoordinateSpace::World);
    const FRotator Rot = RoadSpline->GetRotationAtSplineInputKey(Key, ESplineCoordinateSpace::World);
    return FTransform(FRotator(0.0f, Rot.Yaw, 0.0f), Pos + FVector(0.0f, 0.0f, 110.0f));
}

void AGhatRoadActor::SetWetness(float Wetness)
{
    const float W = FMath::Clamp(Wetness, 0.0f, 1.0f);
    if (!WetAsphaltMID)
    {
        for (USplineMeshComponent* Seg : RoadSegments)
        {
            if (Seg && Seg->GetMaterial(0))
            {
                WetAsphaltMID = UMaterialInstanceDynamic::Create(Seg->GetMaterial(0), this);
                break;
            }
        }
        if (WetAsphaltMID)
        {
            for (USplineMeshComponent* Seg : RoadSegments)
            {
                if (Seg)
                {
                    Seg->SetMaterial(0, WetAsphaltMID);
                }
            }
        }
    }
    if (WetAsphaltMID)
    {
        // #14: Richer dry asphalt sheen/aggregate contrast synced with M_Asphalt (myclassic-checks #20).
        WetAsphaltMID->SetScalarParameterValue(TEXT("RoughnessMin"), FMath::Lerp(0.62f, 0.18f, W));
        WetAsphaltMID->SetScalarParameterValue(TEXT("RoughnessMax"), FMath::Lerp(0.86f, 0.36f, W));
        // G15: drive puddle mirror mask + darker wet bitumen sheen in Monsoon (R).
        WetAsphaltMID->SetScalarParameterValue(TEXT("Wetness"), W);
        WetAsphaltMID->SetVectorParameterValue(TEXT("Tint"), FLinearColor::LerpUsingHSV(FLinearColor(0.58f, 0.56f, 0.54f), FLinearColor(0.30f, 0.30f, 0.32f), W));
        WetAsphaltMID->SetVectorParameterValue(TEXT("BaseColor"), FLinearColor::LerpUsingHSV(FLinearColor(0.046f, 0.048f, 0.054f), FLinearColor(0.017f, 0.019f, 0.023f), W));
        WetAsphaltMID->SetScalarParameterValue(TEXT("ColorVarStrength"), FMath::Lerp(0.38f, 0.56f, W));
    }
}

#if WITH_EDITOR
bool AGhatRoadActor::ImportHeightmapPng16(ALandscape* Landscape, const FString& PngPath)
{
    if (!Landscape)
    {
        return false;
    }

    TArray<uint8> FileBytes;
    if (!FFileHelper::LoadFileToArray(FileBytes, *PngPath))
    {
        UE_LOG(LogTemp, Error, TEXT("ImportHeightmapPng16: failed to read %s"), *PngPath);
        return false;
    }

    IImageWrapperModule& ImageWrapperModule = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
    TSharedPtr<IImageWrapper> Wrapper = ImageWrapperModule.CreateImageWrapper(EImageFormat::PNG);
    if (!Wrapper.IsValid() || !Wrapper->SetCompressed(FileBytes.GetData(), FileBytes.Num()))
    {
        UE_LOG(LogTemp, Error, TEXT("ImportHeightmapPng16: invalid PNG %s"), *PngPath);
        return false;
    }

    const int32 W = Wrapper->GetWidth();
    const int32 H = Wrapper->GetHeight();
    TArray64<uint8> RawBytes;
    if (!Wrapper->GetRaw(ERGBFormat::Gray, 16, RawBytes) || RawBytes.Num() != (int64)W * H * 2)
    {
        UE_LOG(LogTemp, Error, TEXT("ImportHeightmapPng16: expected 16-bit grayscale PNG, got %dx%d (%lld bytes)"), W, H, RawBytes.Num());
        return false;
    }

    ULandscapeInfo* Info = Landscape->GetLandscapeInfo();
    if (!Info)
    {
        UE_LOG(LogTemp, Error, TEXT("ImportHeightmapPng16: missing ULandscapeInfo"));
        return false;
    }

    int32 MinX = 0, MinY = 0, MaxX = 0, MaxY = 0;
    if (!Info->GetLandscapeExtent(MinX, MinY, MaxX, MaxY))
    {
        UE_LOG(LogTemp, Error, TEXT("ImportHeightmapPng16: GetLandscapeExtent failed"));
        return false;
    }
    const int32 ExtW = MaxX - MinX + 1;
    const int32 ExtH = MaxY - MinY + 1;
    if (ExtW != W || ExtH != H)
    {
        UE_LOG(LogTemp, Error, TEXT("ImportHeightmapPng16: extent mismatch landscape=%dx%d png=%dx%d"), ExtW, ExtH, W, H);
        return false;
    }

    // Flatten Edit Layers so synchronous FHeightmapAccessor updates normals + collision across all WP proxies.
    if (Landscape->GetLayerCount() > 0)
    {
        Landscape->DeleteLayers();
    }
    Landscape->bCanHaveLayersContent = false;
    Landscape->UpdateCachedHasLayersContent(true);

    const uint16* Heights = reinterpret_cast<const uint16*>(RawBytes.GetData());
    {
        FHeightmapAccessor<false> Accessor(Info);
        Accessor.SetData(MinX, MinY, MaxX, MaxY, Heights);
    }

    Landscape->MarkPackageDirty();
    UE_LOG(LogTemp, Log, TEXT("ImportHeightmapPng16: imported %dx%d into [%d,%d]..[%d,%d]"), W, H, MinX, MinY, MaxX, MaxY);
    return true;
}
#endif
