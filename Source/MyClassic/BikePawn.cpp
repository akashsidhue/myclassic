#include "BikePawn.h"

#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/SpringArmComponent.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"

ABikePawn::ABikePawn()
{
    PrimaryActorTick.bCanEverTick = true;

    BaseBikeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BaseBikeMesh"));
    RootComponent = BaseBikeMesh;
    BaseBikeMesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));

    SpringArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("SpringArm"));
    SpringArm->SetupAttachment(RootComponent);
    SpringArm->TargetArmLength = 380.0f;
    SpringArm->SocketOffset = FVector(0.0f, 0.0f, 120.0f);
    SpringArm->bUsePawnControlRotation = true;
    SpringArm->bEnableCameraLag = true;

    Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
    Camera->SetupAttachment(SpringArm);

    ExhaustAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("ExhaustAudio"));
    ExhaustAudio->SetupAttachment(RootComponent);
    ExhaustAudio->bAutoActivate = false;
}

void ABikePawn::BeginPlay()
{
    Super::BeginPlay();

    if (InitialBikeSpec)
    {
        ApplyBikeSpec(InitialBikeSpec);
    }
}

void ABikePawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    Super::SetupPlayerInputComponent(PlayerInputComponent);

    PlayerInputComponent->BindAxis(TEXT("Throttle"), this, &ABikePawn::SetThrottleInput);
    PlayerInputComponent->BindAxis(TEXT("Steer"), this, &ABikePawn::SetSteerInput);
    PlayerInputComponent->BindAxis(TEXT("LookYaw"), this, &ABikePawn::AddLookYaw);
    PlayerInputComponent->BindAxis(TEXT("LookPitch"), this, &ABikePawn::AddLookPitch);
    PlayerInputComponent->BindAction(TEXT("Brake"), IE_Pressed, this, &ABikePawn::StartBrake);
    PlayerInputComponent->BindAction(TEXT("Brake"), IE_Released, this, &ABikePawn::StopBrake);
}

void ABikePawn::ApplyBikeSpec(UBikeSpecData* Spec)
{
    if (!Spec)
    {
        return;
    }

    // Clear previous parts so switching bike models never leaves stale meshes.
    TArray<EBikePartSlot> ExistingSlots;
    EquippedParts.GetKeys(ExistingSlots);
    for (EBikePartSlot Slot : ExistingSlots)
    {
        RemovePart(Slot);
    }

    ActiveSpec = Spec;

    if (UStaticMesh* Mesh = Spec->BaseMesh.LoadSynchronous())
    {
        BaseBikeMesh->SetStaticMesh(Mesh);
        OriginalBaseMaterial = BaseBikeMesh->GetMaterial(0);
    }

    if (DefaultExhaustSound)
    {
        ExhaustAudio->SetSound(DefaultExhaustSound);
        if (!ExhaustAudio->IsPlaying())
        {
            ExhaustAudio->Play();
        }
    }

    for (UBikePartData* DefaultPart : Spec->DefaultParts)
    {
        EquipPart(DefaultPart);
    }

    RecomputeStats();
}

bool ABikePawn::EquipPart(UBikePartData* Part)
{
    if (!Part)
    {
        return false;
    }

    if (ActiveSpec && Part->CompatibleBikeIds.Num() > 0 && !Part->CompatibleBikeIds.Contains(ActiveSpec->BikeId))
    {
        UE_LOG(LogTemp, Warning, TEXT("Part '%s' is not compatible with bike '%s'."),
            *Part->PartId.ToString(), *ActiveSpec->BikeId.ToString());
        return false;
    }

    UStaticMesh* PartMesh = Part->Mesh.IsNull() ? nullptr : Part->Mesh.LoadSynchronous();
    UMaterialInterface* PartMat = Part->MaterialOverride.IsNull() ? nullptr : Part->MaterialOverride.LoadSynchronous();

    if (PartMesh)
    {
        UStaticMeshComponent* SlotComp = EquippedPartMeshes.FindRef(Part->Slot);
        if (!SlotComp)
        {
            SlotComp = NewObject<UStaticMeshComponent>(this);
            SlotComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            SlotComp->RegisterComponent();
            EquippedPartMeshes.Add(Part->Slot, SlotComp);
        }

        const FName Socket = Part->AttachSocket.IsNone() ? NAME_None : Part->AttachSocket;
        if (Socket != NAME_None && !BaseBikeMesh->DoesSocketExist(Socket))
        {
            UE_LOG(LogTemp, Warning, TEXT("Socket '%s' missing on base mesh for part '%s'; attaching to root."),
                *Socket.ToString(), *Part->PartId.ToString());
            SlotComp->AttachToComponent(BaseBikeMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
        }
        else
        {
            SlotComp->AttachToComponent(BaseBikeMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, Socket);
        }

        SlotComp->SetStaticMesh(PartMesh);
        if (PartMat)
        {
            SlotComp->SetMaterial(0, PartMat);
        }
    }
    else if (PartMat && Part->Slot == EBikePartSlot::FuelTankPaint)
    {
        if (!OriginalBaseMaterial)
        {
            OriginalBaseMaterial = BaseBikeMesh->GetMaterial(0);
        }
        BaseBikeMesh->SetMaterial(0, PartMat);
    }

    if (Part->Slot == EBikePartSlot::Exhaust)
    {
        USoundBase* NewSound = Part->ExhaustSound.IsNull() ? DefaultExhaustSound.Get() : Part->ExhaustSound.LoadSynchronous();
        if (NewSound)
        {
            ExhaustAudio->SetSound(NewSound);
            if (!ExhaustAudio->IsPlaying())
            {
                ExhaustAudio->Play();
            }
        }
    }

    EquippedParts.Add(Part->Slot, Part);
    RecomputeStats();
    return true;
}

void ABikePawn::RemovePart(EBikePartSlot Slot)
{
    if (UStaticMeshComponent* SlotComp = EquippedPartMeshes.FindRef(Slot))
    {
        SlotComp->DestroyComponent();
        EquippedPartMeshes.Remove(Slot);
    }

    if (Slot == EBikePartSlot::FuelTankPaint && OriginalBaseMaterial)
    {
        BaseBikeMesh->SetMaterial(0, OriginalBaseMaterial);
    }

    if (Slot == EBikePartSlot::Exhaust && DefaultExhaustSound)
    {
        ExhaustAudio->SetSound(DefaultExhaustSound);
    }

    EquippedParts.Remove(Slot);
    RecomputeStats();
}

FName ABikePawn::GetEquippedPartId(EBikePartSlot Slot) const
{
    if (const TObjectPtr<UBikePartData>* Found = EquippedParts.Find(Slot))
    {
        return (*Found) ? (*Found)->PartId : NAME_None;
    }
    return NAME_None;
}

void ABikePawn::RecomputeStats()
{
    CurrentStats = ActiveSpec ? ActiveSpec->BaseStats : FBikeStats{195.0f, 27.0f, 20.2f, 1.0f};

    for (const auto& Pair : EquippedParts)
    {
        if (Pair.Value)
        {
            CurrentStats += Pair.Value->StatDelta;
        }
    }

    CurrentStats.WeightKg = FMath::Max(50.0f, CurrentStats.WeightKg);
    CurrentStats.TorqueNm = FMath::Max(1.0f, CurrentStats.TorqueNm);
    CurrentStats.PeakPowerBhp = FMath::Max(1.0f, CurrentStats.PeakPowerBhp);
    CurrentStats.ExhaustPitch = FMath::Clamp(CurrentStats.ExhaustPitch, 0.5f, 2.0f);
}

void ABikePawn::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);

    // shortcut: ground-trace kinematics follow slopes across open-world terrain; swap for Chaos or custom suspension when jump/airborne physics are added
    const float PowerToWeight = CurrentStats.TorqueNm / CurrentStats.WeightKg;
    const float MaxSpeedCmPerSec = (75.0f + CurrentStats.PeakPowerBhp * 2.2f) / 0.036f;
    const float AccelCmPerSec2 = 2400.0f * PowerToWeight;

    CurrentBrakeForce = FMath::FInterpConstantTo(
        CurrentBrakeForce,
        bBraking ? 1.0f : 0.0f,
        DeltaTime,
        bBraking ? 3.5f : 6.0f);

    if (CurrentBrakeForce > KINDA_SMALL_NUMBER)
    {
        // Weight, lean angle, and progressive lever pressure govern stopping distance.
        const float BaseMassKg = ActiveSpec ? FMath::Max(50.0f, ActiveSpec->BaseStats.WeightKg) : 195.0f;
        const float MassRatio = FMath::Clamp(BaseMassKg / CurrentStats.WeightKg, 0.7f, 1.3f);
        const float LeanPenalty = FMath::Clamp(1.0f - FMath::Abs(CurrentLeanDeg) / 70.0f, 0.55f, 1.0f);
        const float BrakeDecelCmPerSec2 = 980.0f * TireGripMu * MassRatio * LeanPenalty * CurrentBrakeForce;
        CurrentSpeedCmPerSec = FMath::FInterpConstantTo(CurrentSpeedCmPerSec, 0.0f, DeltaTime, BrakeDecelCmPerSec2);
    }
    else if (FMath::Abs(ThrottleInput) > KINDA_SMALL_NUMBER)
    {
        const float DirectionScale = ThrottleInput > 0.0f ? 1.0f : 0.35f;
        CurrentSpeedCmPerSec = FMath::Clamp(
            CurrentSpeedCmPerSec + ThrottleInput * AccelCmPerSec2 * DirectionScale * DeltaTime,
            -600.0f,
            MaxSpeedCmPerSec);
    }
    else
    {
        CurrentSpeedCmPerSec = FMath::FInterpConstantTo(CurrentSpeedCmPerSec, 0.0f, DeltaTime, 220.0f);
    }

    const float SpeedRatio = FMath::Clamp(FMath::Abs(CurrentSpeedCmPerSec) / MaxSpeedCmPerSec, 0.0f, 1.0f);
    const float TurnDirection = CurrentSpeedCmPerSec >= -1.0f ? 1.0f : -1.0f;
    const float YawDeltaDeg = SteerInput * 65.0f * FMath::Clamp(SpeedRatio * 3.0f, 0.0f, 1.0f) * TurnDirection * DeltaTime;
    const float TargetLeanDeg = SteerInput * 28.0f * FMath::Clamp(SpeedRatio * 2.2f, 0.0f, 1.0f);
    CurrentLeanDeg = FMath::FInterpTo(CurrentLeanDeg, TargetLeanDeg, DeltaTime, 6.0f);

    FVector Location = GetActorLocation();
    float TargetPitchDeg = 0.0f;
    const FVector HorizontalForward = FVector(GetActorForwardVector().X, GetActorForwardVector().Y, 0.0f).GetSafeNormal();
    if (UWorld* World = GetWorld())
    {
        FHitResult Hit;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(BikeGroundTrace), false, this);
        const FVector Start = Location + FVector(0.0f, 0.0f, 120.0f);
        const FVector End = Location - FVector(0.0f, 0.0f, 250.0f);
        if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
        {
            Location.Z = FMath::FInterpTo(Location.Z, Hit.ImpactPoint.Z + GroundClearanceCm, DeltaTime, 12.0f);
            TargetPitchDeg = FMath::Clamp(
                FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(Hit.ImpactNormal, -HorizontalForward), Hit.ImpactNormal.Z)),
                -35.0f,
                35.0f);
        }
    }
    const float BrakeDiveDeg = CurrentBrakeForce * FrontBrakeBias * FMath::Clamp(CurrentSpeedCmPerSec / 400.0f, 0.0f, 1.0f) * 6.5f;
    CurrentPitchDeg = FMath::FInterpTo(CurrentPitchDeg, TargetPitchDeg - BrakeDiveDeg, DeltaTime, 8.0f);

    FRotator NewRot = GetActorRotation();
    NewRot.Yaw += YawDeltaDeg;
    NewRot.Pitch = CurrentPitchDeg;
    NewRot.Roll = CurrentLeanDeg;
    SetActorRotation(NewRot);

    SetActorLocation(Location, true);
    AddActorWorldOffset(GetActorForwardVector() * CurrentSpeedCmPerSec * DeltaTime, true);

    if (ExhaustAudio && ExhaustAudio->IsPlaying())
    {
        ExhaustAudio->SetPitchMultiplier((0.8f + SpeedRatio * 1.4f) * CurrentStats.ExhaustPitch);
    }
}

void ABikePawn::SetThrottleInput(float Value)
{
    ThrottleInput = FMath::Clamp(Value, -1.0f, 1.0f);
}

void ABikePawn::SetSteerInput(float Value)
{
    SteerInput = FMath::Clamp(Value, -1.0f, 1.0f);
}

void ABikePawn::AddLookYaw(float Value)
{
    AddControllerYawInput(Value);
}

void ABikePawn::AddLookPitch(float Value)
{
    AddControllerPitchInput(Value);
}

void ABikePawn::StartBrake()
{
    bBraking = true;
}

void ABikePawn::StopBrake()
{
    bBraking = false;
}
