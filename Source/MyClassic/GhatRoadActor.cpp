#include "GhatRoadActor.h"

#include "Components/SplineComponent.h"
#include "Components/SplineMeshComponent.h"
#include "Engine/StaticMesh.h"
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

void AGhatRoadActor::BeginPlay()
{
    Super::BeginPlay();

    // Ensure spline road collision exists after World Partition streaming load.
    if (RoadSegments.Num() == 0 && RoadMesh)
    {
        RebuildRoad();
    }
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
        Seg->SetStaticMesh(RoadMesh);
        Seg->SetForwardAxis(ESplineMeshAxis::X);
        Seg->SetCollisionProfileName(TEXT("BlockAll"));
        Seg->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        Seg->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Seg->SetStartAndEnd(StartPos, StartTangent, EndPos, EndTangent, false);
        Seg->SetStartScale(Scale, false);
        Seg->SetEndScale(Scale, false);
        Seg->UpdateMesh();
        Seg->RegisterComponent();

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
            Bump->SetRelativeLocation(Pos + FVector(0.0f, 0.0f, -1.5f));
            Bump->SetRelativeRotation(Rot);
            // BasicShapes/Cube is 100x100x100 cm -> 1.1 m long x 7.4 m wide x 0.18 m thick (~7.5 cm exposed above deck)
            Bump->SetRelativeScale3D(FVector(1.10f, 7.40f, 0.18f));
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
    }
    WetAsphaltMID = nullptr;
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
        WetAsphaltMID->SetScalarParameterValue(TEXT("RoughnessMin"), FMath::Lerp(0.82f, 0.18f, W));
        WetAsphaltMID->SetScalarParameterValue(TEXT("RoughnessMax"), FMath::Lerp(0.96f, 0.36f, W));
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
