#include "BikePawn.h"

#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "MyClassicGameInstance.h"
#include "Sound/SoundBase.h"

ABikePawn::ABikePawn()
{
    PrimaryActorTick.bCanEverTick = true;

    BaseBikeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BaseBikeMesh"));
    RootComponent = BaseBikeMesh;
    BaseBikeMesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));

    SpringArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("SpringArm"));
    SpringArm->SetupAttachment(RootComponent);
    SpringArm->TargetArmLength = 340.0f;
    SpringArm->SocketOffset = FVector(0.0f, 0.0f, 72.0f);
    SpringArm->bUsePawnControlRotation = true;
    SpringArm->bEnableCameraLag = true;
    // shortcut: skip spring-arm probe so camera never collapses into the bike mesh; re-enable ignoring self once garage walls exist
    SpringArm->bDoCollisionTest = false;

    Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
    Camera->SetupAttachment(SpringArm);

    ExhaustAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("ExhaustAudio"));
    ExhaustAudio->SetupAttachment(RootComponent);
    ExhaustAudio->bAutoActivate = false;
}

void ABikePawn::BeginPlay()
{
    Super::BeginPlay();

    UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(GetGameInstance());
    // Snapshot before ApplyBikeSpec so defaults never overwrite saved mods or mutate the map mid-iteration.
    const TMap<EBikePartSlot, FName> SavedCopy = GI ? GI->SavedPartIds : TMap<EBikePartSlot, FName>();

    if (InitialBikeSpec)
    {
        ApplyBikeSpec(InitialBikeSpec);
    }

    if (GI && ActiveSpec)
    {
        // Restore saved build across OpenLevel transitions (L_Garage <-> L_WesternGhats).
        for (const auto& Pair : SavedCopy)
        {
            if (Pair.Value.IsNone())
            {
                RemovePart(Pair.Key);
                continue;
            }
            for (UBikePartData* Part : ActiveSpec->AvailableParts)
            {
                if (Part && Part->PartId == Pair.Value)
                {
                    EquipPart(Part);
                    break;
                }
            }
        }
        bGarageMode = !GI->bStartInRideMode;
        GI->bStartInRideMode = false;
    }

    if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        // Classic front-right 3/4 hero angle in garage, chase view when entering open world in ride mode.
        const FRotator InitialRot = bGarageMode
            ? FRotator(-12.0f, -125.0f, 0.0f)
            : FRotator(-10.0f, GetActorRotation().Yaw, 0.0f);
        PC->SetControlRotation(InitialRot);
        if (PC->PlayerCameraManager)
        {
            PC->PlayerCameraManager->ViewPitchMin = -65.0f;
            PC->PlayerCameraManager->ViewPitchMax = 2.0f;
        }
    }

    ApplyInputMode();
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
    PlayerInputComponent->BindAction(TEXT("ToggleGarage"), IE_Pressed, this, &ABikePawn::ToggleGarageMode);
    PlayerInputComponent->BindAction(TEXT("ZoomIn"), IE_Pressed, this, &ABikePawn::ZoomIn);
    PlayerInputComponent->BindAction(TEXT("ZoomOut"), IE_Pressed, this, &ABikePawn::ZoomOut);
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
    if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(GetGameInstance()))
    {
        GI->SavedPartIds.Add(Part->Slot, Part->PartId);
    }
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
    if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(GetGameInstance()))
    {
        GI->SavedPartIds.Add(Slot, NAME_None);
    }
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

FText ABikePawn::GetEquippedPartDisplayName(EBikePartSlot Slot) const
{
    if (const TObjectPtr<UBikePartData>* Found = EquippedParts.Find(Slot))
    {
        return (*Found) ? (*Found)->DisplayName : FText::FromString(TEXT("None"));
    }
    return FText::FromString(TEXT("None"));
}

bool ABikePawn::CyclePartInSlot(EBikePartSlot Slot, int32 Direction)
{
    if (!ActiveSpec)
    {
        return false;
    }

    const bool bOptional = Slot == EBikePartSlot::CrashGuard
        || Slot == EBikePartSlot::Windshield
        || Slot == EBikePartSlot::Panniers
        || Slot == EBikePartSlot::BashPlate;

    TArray<UBikePartData*> Options;
    if (bOptional)
    {
        Options.Add(nullptr);
    }

    for (UBikePartData* Part : ActiveSpec->AvailableParts)
    {
        if (!Part || Part->Slot != Slot)
        {
            continue;
        }
        if (Part->CompatibleBikeIds.Num() > 0 && !Part->CompatibleBikeIds.Contains(ActiveSpec->BikeId))
        {
            continue;
        }
        Options.Add(Part);
    }

    if (Options.Num() == 0)
    {
        return false;
    }

    UBikePartData* Current = EquippedParts.FindRef(Slot);
    int32 CurrentIndex = Options.IndexOfByKey(Current);
    if (CurrentIndex == INDEX_NONE)
    {
        CurrentIndex = 0;
    }

    const int32 Step = Direction >= 0 ? 1 : -1;
    const int32 NextIndex = (CurrentIndex + Step + Options.Num()) % Options.Num();
    if (Options[NextIndex])
    {
        return EquipPart(Options[NextIndex]);
    }

    RemovePart(Slot);
    return true;
}

void ABikePawn::ToggleGarageMode()
{
    SetGarageMode(!bGarageMode);
}

void ABikePawn::SetGarageMode(bool bEnabled)
{
    bGarageMode = bEnabled;
    if (bGarageMode)
    {
        CurrentSpeedCmPerSec = 0.0f;
        CurrentLeanDeg = 0.0f;
        CurrentBrakeForce = 0.0f;
        ThrottleInput = 0.0f;
        SteerInput = 0.0f;
    }
    else if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        PC->SetControlRotation(FRotator(-10.0f, GetActorRotation().Yaw, 0.0f));
    }
    ApplyInputMode();
}

void ABikePawn::TravelToLevel(FName LevelName, bool bStartInRide)
{
    if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(GetGameInstance()))
    {
        // Snapshot current equipped parts right before level travel (including removed optional slots).
        for (uint8 i = 0; i <= static_cast<uint8>(EBikePartSlot::FuelTankPaint); ++i)
        {
            const EBikePartSlot Slot = static_cast<EBikePartSlot>(i);
            const FName Id = GetEquippedPartId(Slot);
            GI->SavedPartIds.Add(Slot, Id);
        }
        GI->bStartInRideMode = bStartInRide;
    }
    UGameplayStatics::OpenLevel(this, LevelName);
}

void ABikePawn::ApplyInputMode()
{
    if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        PC->bShowMouseCursor = bGarageMode;
        PC->bEnableClickEvents = bGarageMode;
        if (bGarageMode)
        {
            FInputModeGameAndUI Mode;
            Mode.SetHideCursorDuringCapture(false);
            PC->SetInputMode(Mode);
        }
        else
        {
            PC->SetInputMode(FInputModeGameOnly());
        }
    }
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

    if (bGarageMode)
    {
        CurrentSpeedCmPerSec = 0.0f;
        CurrentLeanDeg = 0.0f;
        CurrentBrakeForce = 0.0f;
        ThrottleInput = 0.0f;
        SteerInput = 0.0f;
    }
    else
    {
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
    if (bGarageMode)
    {
        const APlayerController* PC = Cast<APlayerController>(GetController());
        if (!PC || (!PC->IsInputKeyDown(EKeys::RightMouseButton) && !PC->IsInputKeyDown(EKeys::LeftMouseButton)))
        {
            return;
        }
    }
    AddControllerYawInput(Value);
}

void ABikePawn::AddLookPitch(float Value)
{
    if (bGarageMode)
    {
        const APlayerController* PC = Cast<APlayerController>(GetController());
        if (!PC || (!PC->IsInputKeyDown(EKeys::RightMouseButton) && !PC->IsInputKeyDown(EKeys::LeftMouseButton)))
        {
            return;
        }
    }
    AddControllerPitchInput(Value);
}

void ABikePawn::ZoomCamera(float DeltaLength)
{
    SpringArm->TargetArmLength = FMath::Clamp(SpringArm->TargetArmLength + DeltaLength, 180.0f, 650.0f);
}

void ABikePawn::ZoomIn()
{
    ZoomCamera(-35.0f);
}

void ABikePawn::ZoomOut()
{
    ZoomCamera(35.0f);
}

void ABikePawn::StartBrake()
{
    bBraking = true;
}

void ABikePawn::StopBrake()
{
    bBraking = false;
}
