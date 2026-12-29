#include "BikePawn.h"

#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "GhatRoadActor.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "LandscapeProxy.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "MyClassicGameInstance.h"
#include "Sound/SoundBase.h"

ABikePawn::ABikePawn()
{
    PrimaryActorTick.bCanEverTick = true;

    BaseBikeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BaseBikeMesh"));
    RootComponent = BaseBikeMesh;
    BaseBikeMesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));

    SteeringPivot = CreateDefaultSubobject<USceneComponent>(TEXT("SteeringPivot"));
    SteeringPivot->SetupAttachment(RootComponent);
    SteeringPivot->SetRelativeLocation(FVector(39.0f, 0.0f, 90.0f));

    FrontForkMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FrontForkMesh"));
    FrontForkMesh->SetupAttachment(SteeringPivot);
    FrontForkMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    RiderMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RiderMesh"));
    RiderMesh->SetupAttachment(RootComponent);
    RiderMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    RiderMesh->SetVisibility(false);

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
    // Play engine loop non-spatialized so mono exhaust is audible at every camera distance without an attenuation asset.
    ExhaustAudio->bAllowSpatialization = false;
    ExhaustAudio->bOverridePriority = true;
    ExhaustAudio->Priority = 10.0f;
    ExhaustAudio->VolumeMultiplier = 1.0f;

    HeadlampLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("HeadlampLight"));
    HeadlampLight->SetupAttachment(SteeringPivot);
    HeadlampLight->SetRelativeLocation(FVector(19.0f, 0.0f, 3.0f));
    HeadlampLight->SetRelativeRotation(FRotator(-8.0f, 0.0f, 0.0f));
    HeadlampLight->SetIntensity(1600.0f);
    HeadlampLight->SetIntensityUnits(ELightUnits::Lumens);
    HeadlampLight->SetAttenuationRadius(4500.0f);
    HeadlampLight->SetInnerConeAngle(16.0f);
    HeadlampLight->SetOuterConeAngle(32.0f);
    HeadlampLight->SetLightColor(FLinearColor(1.0f, 0.90f, 0.72f));
    HeadlampLight->SetVisibility(false);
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
        bMotionBlurEnabled = GI->bMotionBlurEnabled;
        TimeOfDayIndex = FMath::Clamp(GI->TimeOfDayIndex, 0, 4);
        bMonsoonEnabled = GI->bMonsoonEnabled;
        bHeadlampEnabled = GI->bHeadlampEnabled;
        HeadlampMode = FMath::Clamp(GI->HeadlampMode, 0, 2);
        bHeadlampEnabled = (HeadlampMode > 0);
        bShowTelemetryExtras = GI->bShowTelemetryExtras;
        SteerSensitivity = FMath::Clamp(GI->SteerSensitivity, 0.5f, 2.0f);
        UserTargetArmLength = FMath::Clamp(GI->CameraDistanceCm, 180.0f, 650.0f);
        if (SpringArm)
        {
            SpringArm->TargetArmLength = UserTargetArmLength;
        }
        bUseMph = GI->bUseMph;
        GraphicsPreset = FMath::Clamp(GI->GraphicsPreset, 0, 2);
        bManualClutch = GI->bManualClutch;
        EngineVolume = FMath::Clamp(GI->EngineVolume, 0.0f, 1.0f);
        EffectsVolume = FMath::Clamp(GI->EffectsVolume, 0.0f, 1.0f);
        AmbienceVolume = FMath::Clamp(GI->AmbienceVolume, 0.0f, 1.0f);
        bTutorialSeen = GI->bTutorialSeen;
        BestCheckpointTimeSec = FMath::Max(0.0f, GI->BestCheckpointTimeSec);
        if (ExhaustAudio)
        {
            ExhaustAudio->SetVolumeMultiplier(EngineVolume);
        }
        ApplyGraphicsPreset();
    }

    // Never leave headlamp beam lit while inspecting inside the Garage.
    UpdateHeadlampBeam();
    UpdateVehicleLights();
    ApplyAtmosphere();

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
    PlayerInputComponent->BindAction(TEXT("ShiftUp"), IE_Pressed, this, &ABikePawn::ShiftUp);
    PlayerInputComponent->BindAction(TEXT("ShiftDown"), IE_Pressed, this, &ABikePawn::ShiftDown);
    PlayerInputComponent->BindAction(TEXT("ToggleAutoShift"), IE_Pressed, this, &ABikePawn::ToggleAutoShift);
    PlayerInputComponent->BindAction(TEXT("ToggleAbs"), IE_Pressed, this, &ABikePawn::ToggleAbs);
    PlayerInputComponent->BindAction(TEXT("ToggleMotionBlur"), IE_Pressed, this, &ABikePawn::ToggleMotionBlur);
    PlayerInputComponent->BindAction(TEXT("CycleTimeOfDay"), IE_Pressed, this, &ABikePawn::CycleTimeOfDay);
    PlayerInputComponent->BindAction(TEXT("ToggleMonsoon"), IE_Pressed, this, &ABikePawn::ToggleMonsoon);
    PlayerInputComponent->BindAction(TEXT("ToggleHeadlamp"), IE_Pressed, this, &ABikePawn::ToggleHeadlamp);
    PlayerInputComponent->BindAction(TEXT("Horn"), IE_Pressed, this, &ABikePawn::SoundHorn);
    PlayerInputComponent->BindAction(TEXT("InteractTapri"), IE_Pressed, this, &ABikePawn::InteractTapri);
    PlayerInputComponent->BindAction(TEXT("Clutch"), IE_Pressed, this, &ABikePawn::StartClutch);
    PlayerInputComponent->BindAction(TEXT("Clutch"), IE_Released, this, &ABikePawn::StopClutch);
    PlayerInputComponent->BindAction(TEXT("IndicatorLeft"), IE_Pressed, this, &ABikePawn::ToggleIndicatorLeft);
    PlayerInputComponent->BindAction(TEXT("IndicatorRight"), IE_Pressed, this, &ABikePawn::ToggleIndicatorRight);
    PlayerInputComponent->BindAction(TEXT("Starter"), IE_Pressed, this, &ABikePawn::RestartEngine);
    PlayerInputComponent->BindAction(TEXT("ToggleCameraView"), IE_Pressed, this, &ABikePawn::ToggleCameraView);
    PlayerInputComponent->BindAction(TEXT("ResetCheckpointRun"), IE_Pressed, this, &ABikePawn::ResetCheckpointRun);
    PlayerInputComponent->BindAction(TEXT("DismissTutorial"), IE_Pressed, this, &ABikePawn::DismissTutorial);
    PlayerInputComponent->BindAction(TEXT("RecoverRoad"), IE_Pressed, this, &ABikePawn::ReturnToNearestRoad);
    PlayerInputComponent->BindAction(TEXT("PauseMenu"), IE_Pressed, this, &ABikePawn::TogglePauseMenu).bExecuteWhenPaused = true;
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
        TailLampMID = nullptr;
        SignalAmberMID = nullptr;
        ForkSignalAmberMID = nullptr;
        if (FrontForkMesh && FrontForkStaticMesh)
        {
            FrontForkMesh->SetStaticMesh(FrontForkStaticMesh);
            for (int32 i = 0; i < FrontForkMesh->GetNumMaterials(); ++i)
            {
                if (UMaterialInterface* Mat = FrontForkMesh->GetMaterial(i))
                {
                    if (Mat->GetName().Contains(TEXT("M_Amber")))
                    {
                        ForkSignalAmberMID = FrontForkMesh->CreateDynamicMaterialInstance(i, Mat);
                        break;
                    }
                }
            }
        }
        // Cache MIDs for dynamic brake flare & HL:OFF signal dimming (EmissiveScale scalar parameter).
        for (int32 i = 0; i < BaseBikeMesh->GetNumMaterials(); ++i)
        {
            if (UMaterialInterface* Mat = BaseBikeMesh->GetMaterial(i))
            {
                const FString MName = Mat->GetName();
                if (MName.Contains(TEXT("M_TailRed")))
                {
                    TailLampMID = BaseBikeMesh->CreateDynamicMaterialInstance(i, Mat);
                }
                else if (MName.Contains(TEXT("M_Amber")))
                {
                    SignalAmberMID = BaseBikeMesh->CreateDynamicMaterialInstance(i, Mat);
                }
            }
        }
    }

    if (DefaultExhaustSound && ExhaustAudio)
    {
        if (ExhaustAudio->GetSound() != DefaultExhaustSound)
        {
            ExhaustAudio->SetSound(DefaultExhaustSound);
        }
        ExhaustAudio->SetVolumeMultiplier(EngineVolume);
        if (!ExhaustAudio->IsPlaying())
        {
            ExhaustAudio->Play();
        }
        UE_LOG(LogTemp, Log, TEXT("Audio ApplyBikeSpec: sound=%s playing=%d"), *DefaultExhaustSound->GetName(), ExhaustAudio->IsPlaying() ? 1 : 0);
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
        if (IsSteeringSlot(Part->Slot) && SteeringPivot && Socket != NAME_None && BaseBikeMesh->DoesSocketExist(Socket))
        {
            // Attach steering slots to SteeringPivot so the whole front end turns together (#33).
            const FVector LocalOffset = BaseBikeMesh->GetSocketTransform(Socket, RTS_Component).GetLocation() - SteeringPivot->GetRelativeLocation();
            SlotComp->AttachToComponent(SteeringPivot, FAttachmentTransformRules::KeepRelativeTransform);
            SlotComp->SetRelativeLocation(LocalOffset);
            SlotComp->SetRelativeRotation(FRotator::ZeroRotator);
        }
        else if (Socket != NAME_None && !BaseBikeMesh->DoesSocketExist(Socket))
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
        if (Part->Slot == EBikePartSlot::Headlamp)
        {
            HeadlampLensMID = nullptr;
            for (int32 i = 0; i < SlotComp->GetNumMaterials(); ++i)
            {
                if (UMaterialInterface* Mat = SlotComp->GetMaterial(i))
                {
                    if (Mat->GetName().Contains(TEXT("M_Lens")))
                    {
                        HeadlampLensMID = SlotComp->CreateDynamicMaterialInstance(i, Mat);
                        break;
                    }
                }
            }
            UpdateVehicleLights();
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

    if (Part->Slot == EBikePartSlot::Exhaust && ExhaustAudio)
    {
        USoundBase* NewSound = Part->ExhaustSound.IsNull() ? DefaultExhaustSound.Get() : Part->ExhaustSound.LoadSynchronous();
        if (NewSound)
        {
            if (ExhaustAudio->GetSound() != NewSound)
            {
                ExhaustAudio->SetSound(NewSound);
            }
            if (!ExhaustAudio->IsPlaying())
            {
                ExhaustAudio->Play();
            }
        }
    }

    EquippedParts.Add(Part->Slot, Part);
    if (Part->Slot == EBikePartSlot::Handlebar || Part->Slot == EBikePartSlot::Mirrors)
    {
        UpdateMirrorAttachment();
    }
    if (Part->Slot == EBikePartSlot::Handlebar)
    {
        UpdateRiderMeshForBar();
    }
    if (UWorld* World = GetWorld())
    {
        if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(World->GetGameInstance()))
        {
            GI->SavedPartIds.Add(Part->Slot, Part->PartId);
            GI->SaveUserState();
        }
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
    if (Slot == EBikePartSlot::Handlebar || Slot == EBikePartSlot::Mirrors)
    {
        UpdateMirrorAttachment();
    }
    if (Slot == EBikePartSlot::Handlebar)
    {
        UpdateRiderMeshForBar();
    }
    if (UWorld* World = GetWorld())
    {
        if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(World->GetGameInstance()))
        {
            GI->SavedPartIds.Add(Slot, NAME_None);
            GI->SaveUserState();
        }
    }
    RecomputeStats();
}

void ABikePawn::RestoreStockBuild()
{
    if (!ActiveSpec)
    {
        return;
    }
    ApplyBikeSpec(ActiveSpec);
    if (UWorld* World = GetWorld())
    {
        if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(World->GetGameInstance()))
        {
            GI->SavedPartIds.Empty();
            for (const auto& Pair : EquippedParts)
            {
                if (Pair.Value)
                {
                    GI->SavedPartIds.Add(Pair.Key, Pair.Value->PartId);
                }
            }
            GI->SaveUserState();
        }
    }
}

FString ABikePawn::GetEquippedPartDeltaText(EBikePartSlot Slot) const
{
    const TObjectPtr<UBikePartData>* Found = EquippedParts.Find(Slot);
    if (!Found || !(*Found))
    {
        return FString();
    }
    const FBikeStats& D = (*Found)->StatDelta;
    TArray<FString> Bits;
    if (FMath::Abs(D.WeightKg) >= 0.05f) { Bits.Add(FString::Printf(TEXT("%+.1fkg"), D.WeightKg)); }
    if (FMath::Abs(D.TorqueNm) >= 0.05f) { Bits.Add(FString::Printf(TEXT("%+.1fNm"), D.TorqueNm)); }
    if (FMath::Abs(D.PeakPowerBhp) >= 0.05f) { Bits.Add(FString::Printf(TEXT("%+.1fbhp"), D.PeakPowerBhp)); }
    return FString::Join(Bits, TEXT(" "));
}

void ABikePawn::ToggleTelemetryExtras()
{
    bShowTelemetryExtras = !bShowTelemetryExtras;
    if (UWorld* World = GetWorld())
    {
        if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(World->GetGameInstance()))
        {
            GI->bShowTelemetryExtras = bShowTelemetryExtras;
            GI->SaveUserState();
        }
    }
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
        if (bFirstPersonView)
        {
            bFirstPersonView = false;
            if (SpringArm)
            {
                SpringArm->bUsePawnControlRotation = true;
                SpringArm->bEnableCameraLag = true;
                SpringArm->bInheritRoll = true;
                SpringArm->SetRelativeLocation(FVector::ZeroVector);
                SpringArm->SetRelativeRotation(FRotator::ZeroRotator);
                SpringArm->SocketOffset = FVector(0.0f, 0.0f, 72.0f);
                SpringArm->TargetArmLength = UserTargetArmLength;
            }
            if (Camera) { Camera->SetFieldOfView(90.0f); }
        }
        CurrentSpeedMps = 0.0f;
        VerticalVelMps = 0.0f;
        CurrentLeanDeg = 0.0f;
        FrontBrakeForce = 0.0f;
        RearBrakeForce = 0.0f;
        GripUsage = 0.0f;
        EngineRpm = 1050.0f;
        bLowside = false;
        LowsideTimer = 0.0f;
        GripOverLimitTimer = 0.0f;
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

void ABikePawn::TogglePauseMenu()
{
    SetPaused(!bPaused);
}

void ABikePawn::SetPaused(bool bEnabled)
{
    bPaused = bEnabled;
    if (UWorld* World = GetWorld())
    {
        UGameplayStatics::SetGamePaused(World, bPaused);
    }
    if (APlayerController* PC = Cast<APlayerController>(GetController()))
    {
        const bool bShowCursor = bPaused || bGarageMode;
        PC->bShowMouseCursor = bShowCursor;
        PC->bEnableClickEvents = bShowCursor;
        if (bShowCursor)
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

void ABikePawn::ApplyInputMode()
{
    if (RiderMesh)
    {
        // Hide rider in Garage or First-Person cockpit view so mods/bars stay unobstructed (#21).
        RiderMesh->SetVisibility(!bGarageMode && !bFirstPersonView);
    }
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
    UpdateHeadlampBeam();
    UpdateVehicleLights();
    UpdateMotionBlur();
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

float ABikePawn::EvaluateEngineTorqueNm(float Rpm) const
{
    // Factory Classic 350 J-series curve: 27.0 Nm @ 4,000 RPM, 20.19 bhp (23.57 Nm) @ 6,100 RPM, redline 6,500.
    const float Clamped = FMath::Clamp(Rpm, 950.0f, 6500.0f);
    float Factor = 0.72f;
    if (Clamped <= 4000.0f)
    {
        const float T = (Clamped - 950.0f) / 3050.0f;
        Factor = 0.72f + 0.28f * FMath::Sin(T * HALF_PI);
    }
    else
    {
        const float T = (Clamped - 4000.0f) / 2500.0f;
        Factor = 1.0f - 0.18f * (T * T);
    }
    return CurrentStats.TorqueNm * Factor;
}

void ABikePawn::ResetFromLowside()
{
    bLowside = false;
    LowsideTimer = 0.0f;
    GripOverLimitTimer = 0.0f;
    CurrentSpeedMps = 0.0f;
    CurrentLeanDeg = 0.0f;
    FrontBrakeForce = 0.0f;
    RearBrakeForce = 0.0f;
    GripUsage = 0.0f;
    CurrentGear = 1;
    EngineRpm = 1050.0f;
    LongAccelMps2 = 0.0f;
    if (UWorld* World = GetWorld())
    {
        FHitResult Hit;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(LowsideResetTrace), false, this);
        const FVector Cur = GetActorLocation();
        if (World->LineTraceSingleByChannel(Hit, Cur + FVector(0, 0, 220), Cur - FVector(0, 0, 400), ECC_Visibility, Params))
        {
            SetActorLocation(FVector(Cur.X, Cur.Y, Hit.ImpactPoint.Z + GroundClearanceCm + 2.0f), false);
        }
    }
    FRotator ResetRot = GetActorRotation();
    ResetRot.Roll = 0.0f;
    ResetRot.Pitch = FMath::Clamp(ResetRot.Pitch, -20.0f, 20.0f);
    SetActorRotation(ResetRot);
}

void ABikePawn::ReturnToNearestRoad()
{
    bLowside = false;
    LowsideTimer = 0.0f;
    GripOverLimitTimer = 0.0f;
    CurrentSpeedMps = 0.0f;
    VerticalVelMps = 0.0f;
    CurrentLeanDeg = 0.0f;
    CurrentPitchDeg = 0.0f;
    FrontBrakeForce = 0.0f;
    RearBrakeForce = 0.0f;
    RampedThrottle = 0.0f;
    RampedSteer = 0.0f;
    GripUsage = 0.0f;
    LongAccelMps2 = 0.0f;
    CurrentGear = 1;
    EngineRpm = 1050.0f;

    UWorld* World = GetWorld();
    if (!World)
    {
        return;
    }
    if (AGhatRoadActor* Road = Cast<AGhatRoadActor>(UGameplayStatics::GetActorOfClass(World, AGhatRoadActor::StaticClass())))
    {
        const FTransform T = Road->GetClosestRoadTransform(GetActorLocation());
        SetActorLocationAndRotation(T.GetLocation(), T.GetRotation().Rotator(), false, nullptr, ETeleportType::TeleportPhysics);
    }
    else
    {
        SetActorLocationAndRotation(FVector(0.0f, 0.0f, 110.0f), FRotator::ZeroRotator, false, nullptr, ETeleportType::TeleportPhysics);
    }
}

void ABikePawn::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);

    // Fixed 120 Hz physics accumulator for identical behavior across 30, 60, and 120 FPS (#15).
    constexpr float FixedDt = 1.0f / 120.0f;
    PhysicsAccumulator = FMath::Min(PhysicsAccumulator + FMath::Clamp(DeltaTime, 0.0f, 0.05f), 0.10f);
    while (PhysicsAccumulator >= FixedDt)
    {
        StepPhysics(FixedDt);
        PhysicsAccumulator -= FixedDt;
    }

    // Terrain-only chase camera clearance probe (#20) vs horizon-stabilized cockpit mouse look (#21).
    if (SpringArm && !bGarageMode)
    {
        if (bFirstPersonView)
        {
            const float StabilizedRoll = FMath::Clamp(CurrentLeanDeg * 0.15f, -6.0f, 6.0f);
            const float TargetPitch = FMath::Clamp(CurrentPitchDeg * 0.50f + FpLookPitchOffset - 12.0f, -45.0f, 18.0f);
            const float TargetYaw = GetActorRotation().Yaw + FpLookYawOffset;
            SpringArm->SetWorldRotation(FRotator(TargetPitch, TargetYaw, StabilizedRoll));
        }
        else if (GetWorld())
        {
            const FVector Pivot = SpringArm->GetComponentLocation() + SpringArm->SocketOffset;
            const FVector CamDir = -SpringArm->GetTargetRotation().Vector();
            const FVector Desired = Pivot + CamDir * UserTargetArmLength;
            FHitResult CamHit;
            FCollisionQueryParams CamParams(SCENE_QUERY_STAT(ChaseCamTerrain), false, this);
            float TargetLen = UserTargetArmLength;
            if (GetWorld()->LineTraceSingleByChannel(CamHit, Pivot, Desired, ECC_Visibility, CamParams))
            {
                TargetLen = FMath::Clamp(CamHit.Distance - 25.0f, 130.0f, UserTargetArmLength);
            }
            SpringArm->TargetArmLength = FMath::FInterpTo(SpringArm->TargetArmLength, TargetLen, FMath::Clamp(DeltaTime, 0.0f, 0.05f), 12.0f);
        }
    }

    // Smooth time-of-day & monsoon atmosphere transitions (#53).
    if (GetWorld() && GetWorld()->GetMapName().Contains(TEXT("WesternGhats")))
    {
        ApplyAtmosphere(FMath::Clamp(DeltaTime * 1.4f, 0.0f, 1.0f));
    }

    // #74 Timed ghat checkpoint progression (s = 100, 200, 300, 400 m) & #80 auto-dismiss tutorial after 30 m.
    if (!bGarageMode && !bPaused)
    {
        RideDistanceM += FMath::Abs(CurrentSpeedMps) * FMath::Clamp(DeltaTime, 0.0f, 0.05f);
        if (!bTutorialSeen && RideDistanceM > 30.0f)
        {
            DismissTutorial();
        }
        if (GetWorld() && GetWorld()->GetMapName().Contains(TEXT("WesternGhats")))
        {
            if (const AGhatRoadActor* Road = Cast<AGhatRoadActor>(UGameplayStatics::GetActorOfClass(GetWorld(), AGhatRoadActor::StaticClass())))
            {
                const float DistM = Road->GetDistanceAlongRoadM(GetActorLocation());
                if (!bCheckpointRunActive && DistM > 20.0f && DistM < 90.0f && CheckpointIndex < 4)
                {
                    bCheckpointRunActive = true;
                    CheckpointElapsedSec = 0.0f;
                    CheckpointIndex = 0;
                }
                if (bCheckpointRunActive)
                {
                    CheckpointElapsedSec += FMath::Clamp(DeltaTime, 0.0f, 0.05f);
                    static const float TargetsM[4] = {100.0f, 200.0f, 300.0f, 400.0f};
                    if (CheckpointIndex < 4 && DistM >= TargetsM[CheckpointIndex])
                    {
                        ++CheckpointIndex;
                        if (CheckpointIndex >= 4)
                        {
                            bCheckpointRunActive = false;
                            if (BestCheckpointTimeSec <= 0.0f || CheckpointElapsedSec < BestCheckpointTimeSec)
                            {
                                BestCheckpointTimeSec = CheckpointElapsedSec;
                                PersistSettings();
                            }
                        }
                    }
                }
            }
        }
    }
}

void ABikePawn::StepPhysics(float Dt)
{
    // Fall-off-map safety rescue (#19).
    if (!bGarageMode && GetActorLocation().Z < -15000.0f)
    {
        ReturnToNearestRoad();
        return;
    }

    // Ramp keyboard throttle & steering over adjustable durations (#16; never 0 -> 100% in one frame).
    RampedThrottle = FMath::FInterpConstantTo(RampedThrottle, ThrottleInput, Dt, 1.0f / FMath::Max(0.05f, ThrottleRampTimeSec));
    RampedSteer = FMath::FInterpConstantTo(RampedSteer, FMath::Clamp(SteerInput * SteerSensitivity, -1.0f, 1.0f), Dt, 1.0f / FMath::Max(0.05f, SteerRampTimeSec));
    // Smooth clutch lever travel with 0.30..0.70 biting zone (#12/#13).
    ClutchEngage = FMath::FInterpConstantTo(ClutchEngage, bClutchHeld ? 0.0f : 1.0f, Dt, bClutchHeld ? 8.0f : 3.0f);
    if (DownshiftJudderTimer > 0.0f)
    {
        DownshiftJudderTimer = FMath::Max(0.0f, DownshiftJudderTimer - Dt);
        CurrentSpeedMps = FMath::Max(0.0f, CurrentSpeedMps - (0.9f + 0.6f * FMath::Sin(DownshiftJudderTimer * 55.0f)) * Dt);
    }
    if (BumpFlashTimer > 0.0f)
    {
        BumpFlashTimer = FMath::Max(0.0f, BumpFlashTimer - Dt);
    }
    if (IndicatorState != 0)
    {
        IndicatorBlinkTimer += Dt;
        if (IndicatorBlinkTimer >= 0.42f)
        {
            IndicatorBlinkTimer = 0.0f;
            IndicatorBlinkOn = !IndicatorBlinkOn;
        }
    }
    else
    {
        IndicatorBlinkTimer = 0.0f;
        IndicatorBlinkOn = false;
    }

    constexpr float Gravity = 9.81f;
    constexpr float WheelbaseM = 1.39f;
    constexpr float CgHeightM = 0.56f;
    constexpr float RearWheelRadiusM = 0.335f;
    constexpr float PrimaryFinalRatio = 2.312f * 2.800f;  // 6.4736
    constexpr float GearRatios[6] = {0.0f, 2.769f, 1.882f, 1.400f, 1.130f, 0.960f};
    constexpr float IdleRpm = 1050.0f;
    constexpr float RedlineRpm = 6500.0f;
    constexpr float DrivetrainEff = 0.85f;

    // Include 75 kg rider + 1.15x drivetrain rotational inertia for authentic Classic 350 acceleration.
    constexpr float RiderMassKg = 75.0f;
    constexpr float RotationalInertiaFactor = 1.15f;
    const float BikeMassKg = FMath::Max(50.0f, CurrentStats.WeightKg + (FuelLiters - 11.7f) * 0.74f);
    const float MassKg = BikeMassKg + RiderMassKg;
    const float EffectiveMassKg = MassKg * RotationalInertiaFactor;
    const float BaseMassKg = (ActiveSpec ? FMath::Max(50.0f, ActiveSpec->BaseStats.WeightKg) : 195.0f) + RiderMassKg;
    const float MassScale = FMath::Clamp(BaseMassKg / MassKg, 0.70f, 1.30f);

    // Aero drag reacts to touring mods (stock CdA=0.50 -> 0-60 ~6.1 s, Vmax ~116 km/h).
    float CdA = 0.50f;
    if (!GetEquippedPartId(EBikePartSlot::Panniers).IsNone()) { CdA += 0.08f; }
    if (!GetEquippedPartId(EBikePartSlot::Windshield).IsNone()) { CdA -= 0.04f; }

    // Dual-wheel suspension raycasts (front +69.5cm, rear -69.5cm).
    FVector Location = GetActorLocation();
    const FVector Forward3D = GetActorForwardVector();
    const FVector HorizForward = FVector(Forward3D.X, Forward3D.Y, 0.0f).GetSafeNormal();
    const FVector FrontWorld = Location + HorizForward * 69.5f;
    const FVector RearWorld = Location - HorizForward * 69.5f;

    bool bFrontHit = false, bRearHit = false;
    float FrontZ = Location.Z, RearZ = Location.Z;
    FHitResult HitF, HitR;
    if (UWorld* World = GetWorld())
    {
        FCollisionQueryParams Params(SCENE_QUERY_STAT(BikeWheelTrace), false, this);
        bFrontHit = World->LineTraceSingleByChannel(HitF, FrontWorld + FVector(0, 0, 140), FrontWorld - FVector(0, 0, 220), ECC_Visibility, Params);
        bRearHit = World->LineTraceSingleByChannel(HitR, RearWorld + FVector(0, 0, 140), RearWorld - FVector(0, 0, 220), ECC_Visibility, Params);
        if (bFrontHit) { FrontZ = HitF.ImpactPoint.Z; }
        if (bRearHit) { RearZ = HitR.ImpactPoint.Z; }
    }

    // Detect road surface straight from existing wheel raycast (zero extra traces).
    const FHitResult& RefHit = bRearHit ? HitR : HitF;
    ERoadSurface TargetSurface = bMonsoonEnabled ? ERoadSurface::WetAsphalt : ERoadSurface::Asphalt;
    if (RefHit.GetActor())
    {
        if (RefHit.GetActor()->IsA(ALandscapeProxy::StaticClass()))
        {
            TargetSurface = ERoadSurface::Grass;
        }
        else if (const AGhatRoadActor* Road = Cast<AGhatRoadActor>(RefHit.GetActor()))
        {
            if (Road->IsPointOnShoulder(RefHit.ImpactPoint))
            {
                TargetSurface = ERoadSurface::Gravel;
            }
        }
    }
    CurrentSurface = TargetSurface;
    float TargetMu = ComputeSurfaceGripMu(CurrentSurface, bMonsoonEnabled);
    float TargetRoll = 0.015f;
    switch (CurrentSurface)
    {
        case ERoadSurface::WetAsphalt: TargetRoll = 0.018f; break;
        case ERoadSurface::Gravel:     TargetRoll = bMonsoonEnabled ? 0.037f : 0.032f; break;
        case ERoadSurface::Grass:      TargetRoll = bMonsoonEnabled ? 0.065f : 0.055f; break;
        default: break;
    }
    ActiveGripMu = FMath::FInterpTo(ActiveGripMu, TargetMu, Dt, 8.0f);
    ActiveRollCoeff = FMath::FInterpTo(ActiveRollCoeff, TargetRoll, Dt, 8.0f);

    // Speedbreaker/pothole kick & mild speed scrub on abrupt road step (#48).
    if (bFrontHit && bHasPrevGroundZ && CurrentSpeedMps > 4.0f)
    {
        const float StepZ = FrontZ - PrevFrontGroundZ;
        if (FMath::Abs(StepZ) > 2.5f && FMath::Abs(StepZ) < 18.0f)
        {
            LongAccelMps2 = FMath::Clamp(LongAccelMps2 - FMath::Sign(StepZ) * 2.8f, -12.0f, 12.0f);
            CurrentSpeedMps *= 0.965f;
        }
    }
    if (bFrontHit)
    {
        PrevFrontGroundZ = FrontZ;
        bHasPrevGroundZ = true;
    }

    const bool bGrounded = bFrontHit || bRearHit;
    float SlopePitchDeg = CurrentPitchDeg;
    float PitchBiasCm = 0.0f;
    if (bFrontHit && bRearHit)
    {
        const float RawSlopeDeg = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(FrontZ - RearZ, WheelbaseM * 100.0f)), -32.0f, 32.0f);
        // Slew-limit sudden curb/drop steps (>35 cm delta) so crossing an edge never snaps into a 30 deg wheelie.
        SlopePitchDeg = FMath::Abs(FrontZ - RearZ) > 35.0f
            ? FMath::FInterpConstantTo(CurrentPitchDeg, RawSlopeDeg, Dt, 28.0f)
            : RawSlopeDeg;
        // Raise chassis by half-wheelbase * |sin(susp_pitch)| so neither tire sinks during squat or braking dive.
        PitchBiasCm = 69.5f * FMath::Abs(FMath::Sin(FMath::DegreesToRadians(CurrentPitchDeg - SlopePitchDeg)));
        const float TargetGroundZ = 0.5f * (FrontZ + RearZ) + GroundClearanceCm + PitchBiasCm;
        Location.Z = FMath::FInterpTo(Location.Z, TargetGroundZ, Dt, 14.0f);
        VerticalVelMps = 0.0f;
    }
    else if (bGrounded)
    {
        const float TargetGroundZ = (bFrontHit ? FrontZ : RearZ) + GroundClearanceCm;
        Location.Z = FMath::FInterpTo(Location.Z, TargetGroundZ, Dt, 12.0f);
        VerticalVelMps = 0.0f;
    }
    else
    {
        // Airborne over a crest: fall under gravity with a safe terminal cap.
        VerticalVelMps = FMath::Clamp(VerticalVelMps - Gravity * Dt, -18.0f, 12.0f);
        Location.Z += VerticalVelMps * 100.0f * Dt;
    }

    const float SlopeRad = FMath::DegreesToRadians(SlopePitchDeg);
    float YawDeltaDeg = 0.0f;

    if (bGarageMode)
    {
        if (bFirstPersonView)
        {
            bFirstPersonView = false;
            if (SpringArm)
            {
                SpringArm->bUsePawnControlRotation = true;
                SpringArm->bEnableCameraLag = true;
                SpringArm->bInheritRoll = true;
                SpringArm->SetRelativeLocation(FVector::ZeroVector);
                SpringArm->SetRelativeRotation(FRotator::ZeroRotator);
                SpringArm->SocketOffset = FVector(0.0f, 0.0f, 72.0f);
                SpringArm->TargetArmLength = UserTargetArmLength;
            }
            if (Camera) { Camera->SetFieldOfView(90.0f); }
        }
        CurrentSpeedMps = 0.0f;
        CurrentLeanDeg = 0.0f;
        FrontBrakeForce = 0.0f;
        RearBrakeForce = 0.0f;
        bAbsActive = false;
        GripUsage = 0.0f;
        LongAccelMps2 = 0.0f;
        EngineRpm = FMath::FInterpTo(EngineRpm, IdleRpm, Dt, 5.0f);
    }
    else if (bLowside)
    {
        // Slide to a stop lying flat, then auto-reset upright on the road.
        LowsideTimer += Dt;
        const float SlideDecel = Gravity * 0.55f;
        CurrentSpeedMps = FMath::FInterpConstantTo(CurrentSpeedMps, 0.0f, Dt, SlideDecel);
        CurrentLeanDeg = FMath::FInterpTo(CurrentLeanDeg, LowsideSide * 78.0f, Dt, 7.0f);
        EngineRpm = FMath::FInterpTo(EngineRpm, IdleRpm, Dt, 6.0f);
        GripUsage = 1.0f;
        if (LowsideTimer >= 2.2f)
        {
            ResetFromLowside();
        }
    }
    else
    {
        // Separate Front (Space) and Rear (S while moving) brake levers with progressive ramp.
        const bool bRearBrakeInput = (RampedThrottle < -0.05f && CurrentSpeedMps > 0.8f);
        const bool bWalkBackInput = (RampedThrottle < -0.05f && CurrentSpeedMps <= 0.8f && !bFrontBraking);
        const float PosThrottle = FMath::Max(0.0f, RampedThrottle);

        FrontBrakeForce = FMath::FInterpConstantTo(FrontBrakeForce, bFrontBraking ? 1.0f : 0.0f, Dt, bFrontBraking ? 3.8f : 7.0f);
        RearBrakeForce = FMath::FInterpConstantTo(RearBrakeForce, bRearBrakeInput ? 1.0f : 0.0f, Dt, bRearBrakeInput ? 4.5f : 7.0f);

        // Engine RPM from rear wheel speed in active gear (or free-rev when clutch pulled / stalled).
        const float TotalRatio = GearRatios[FMath::Clamp(CurrentGear, 0, 5)] * PrimaryFinalRatio;
        const float ClutchTorqueFrac = FMath::Clamp((ClutchEngage - 0.25f) / 0.45f, 0.0f, 1.0f);
        if (bManualClutch && !bEngineStalled && ClutchEngage > 0.72f && CurrentGear > 0 && CurrentSpeedMps < 1.8f && PosThrottle < 0.08f)
        {
            bEngineStalled = true;
        }
        if (bEngineStalled || FuelLiters <= 0.0f)
        {
            EngineRpm = FMath::FInterpTo(EngineRpm, 0.0f, Dt, 4.5f);
        }
        else if (ClutchTorqueFrac > 0.5f && CurrentGear > 0 && TotalRatio > 0.0f)
        {
            const float WheelRpm = (FMath::Max(0.0f, CurrentSpeedMps) / (TWO_PI * RearWheelRadiusM)) * 60.0f;
            const float TargetRpm = FMath::Clamp(WheelRpm * TotalRatio, IdleRpm, RedlineRpm);
            EngineRpm = FMath::FInterpTo(EngineRpm, TargetRpm, Dt, 10.0f);
        }
        else
        {
            const float FreeRpm = IdleRpm + PosThrottle * (RedlineRpm - IdleRpm) * 0.85f;
            EngineRpm = FMath::FInterpTo(EngineRpm, FreeRpm, Dt, PosThrottle > 0.05f ? 5.0f : 3.5f);
        }

        // Optional auto-shift (toggle with T).
        if (bAutoShift && !bEngineStalled && ClutchTorqueFrac > 0.5f && CurrentGear > 0)
        {
            if (EngineRpm > 5400.0f && CurrentGear < 5 && PosThrottle > 0.2f)
            {
                ++CurrentGear;
            }
            else if (EngineRpm < 2100.0f && CurrentGear > 1 && CurrentSpeedMps > 0.5f)
            {
                --CurrentGear;
            }
        }

        // Drive & engine braking force at rear tire scaled by clutch biting point (#12).
        float DriveForceN = 0.0f;
        if (bGrounded && !bEngineStalled && ClutchTorqueFrac > 0.0f && CurrentGear > 0 && TotalRatio > 0.0f)
        {
            if (FuelLiters > 0.0f && PosThrottle > 0.05f && EngineRpm < RedlineRpm - 60.0f)
            {
                const float WheelTorque = EvaluateEngineTorqueNm(EngineRpm) * TotalRatio * DrivetrainEff * PosThrottle * ClutchTorqueFrac;
                DriveForceN = WheelTorque / RearWheelRadiusM;
            }
            else if (CurrentSpeedMps > 1.2f)
            {
                // Authentic single-cylinder engine braking when rolling off throttle.
                const float EngBrakeTorque = (2.2f + 0.0022f * EngineRpm) * TotalRatio * 0.65f * ClutchTorqueFrac;
                DriveForceN = -EngBrakeTorque / RearWheelRadiusM;
            }
        }
        else if (bGrounded && bWalkBackInput)
        {
            CurrentSpeedMps = FMath::FInterpConstantTo(CurrentSpeedMps, -1.6f, Dt, 2.2f);
        }

        // Dynamic weight transfer between front & rear tires.
        const float NormalTotal = MassKg * Gravity * FMath::Cos(SlopeRad);
        const float LoadTransfer = FMath::Clamp((MassKg * LongAccelMps2 * CgHeightM) / WheelbaseM, -0.45f * NormalTotal, 0.45f * NormalTotal);
        const float FrontLoad = FMath::Clamp(0.50f * NormalTotal - LoadTransfer, 0.15f * NormalTotal, 0.90f * NormalTotal);
        const float RearLoad = FMath::Max(0.10f * NormalTotal, NormalTotal - FrontLoad);

        // Separate front/rear brake forces clamped to per-wheel grip (with Dual-Channel ABS modulation).
        float BrakeForceN = 0.0f;
        bAbsActive = false;
        if (bGrounded && (FrontBrakeForce > KINDA_SMALL_NUMBER || RearBrakeForce > KINDA_SMALL_NUMBER))
        {
            const float ReqFront = FrontBrakeForce * NormalTotal * ActiveGripMu * FrontBrakeBias * 1.15f;
            const float ReqRear = RearBrakeForce * NormalTotal * ActiveGripMu * (1.0f - FrontBrakeBias) * 1.10f;
            const float MaxFront = FrontLoad * ActiveGripMu;
            const float MaxRear = RearLoad * ActiveGripMu;
            const float AbsCap = bAbsEnabled ? 0.92f : 1.0f;
            if (bAbsEnabled && (ReqFront > MaxFront * AbsCap || ReqRear > MaxRear * AbsCap))
            {
                bAbsActive = true;
            }
            const float ClampedFront = FMath::Min(ReqFront, MaxFront * AbsCap);
            const float ClampedRear = FMath::Min(ReqRear, MaxRear * AbsCap);
            BrakeForceN = ClampedFront + ClampedRear;
        }

        // Gentle fuel burn from 13 L tank (refills softly only if empty isn't hit in short tests).
        if (FuelLiters > 0.0f)
        {
            const float BurnLps = 0.00018f + (EngineRpm / RedlineRpm) * 0.00055f + PosThrottle * 0.00060f;
            FuelLiters = FMath::Max(0.0f, FuelLiters - BurnLps * Dt);
        }

        // Slope gravity + aero drag + rolling resistance.
        const float GravityForceN = -MassKg * Gravity * FMath::Sin(SlopeRad);
        const float AeroDragN = 0.5f * 1.225f * CdA * CurrentSpeedMps * FMath::Abs(CurrentSpeedMps);
        const float RollResistN = (FMath::Abs(CurrentSpeedMps) > 0.05f ? FMath::Sign(CurrentSpeedMps) : 0.0f) * ActiveRollCoeff * NormalTotal;

        float NetForceN = DriveForceN + GravityForceN - AeroDragN - RollResistN;
        if (CurrentSpeedMps > 0.0f)
        {
            NetForceN -= BrakeForceN;
        }
        else if (CurrentSpeedMps < 0.0f)
        {
            NetForceN += BrakeForceN;
        }

        if (!bWalkBackInput)
        {
            const float PrevSpeed = CurrentSpeedMps;
            CurrentSpeedMps += (NetForceN / EffectiveMassKg) * Dt;
            if (BrakeForceN > FMath::Abs(DriveForceN + GravityForceN) && FMath::Sign(PrevSpeed) != FMath::Sign(CurrentSpeedMps))
            {
                CurrentSpeedMps = 0.0f;
            }
            CurrentSpeedMps = FMath::Clamp(CurrentSpeedMps, -1.8f, 38.0f);
            LongAccelMps2 = (Dt > KINDA_SMALL_NUMBER) ? FMath::FInterpTo(LongAccelMps2, (CurrentSpeedMps - PrevSpeed) / Dt, Dt, 10.0f) : 0.0f;
        }

        // Lean-based steering; handlebar leverage & mass govern roll rate.
        float BarLeverage = 1.0f;
        const FName BarId = GetEquippedPartId(EBikePartSlot::Handlebar);
        if (BarId == TEXT("hb_ape_hanger_10")) { BarLeverage = 0.80f; }
        else if (BarId == TEXT("hb_cafe_clipon")) { BarLeverage = 1.20f; }

        const float SpeedAbs = FMath::Abs(CurrentSpeedMps);
        const float RollSpeed = 4.6f * MassScale * BarLeverage;
        const float TargetLeanDeg = SpeedAbs > 1.2f ? RampedSteer * 40.0f * FMath::Clamp(SpeedAbs / 8.0f, 0.25f, 1.0f) : 0.0f;
        CurrentLeanDeg = FMath::FInterpTo(CurrentLeanDeg, TargetLeanDeg, Dt, RollSpeed);

        if (SpeedAbs > 3.3f)
        {
            // Physics-driven cornering: turn_rate = g * tan(lean) / v
            const float LeanRad = FMath::DegreesToRadians(CurrentLeanDeg);
            const float YawRateRad = (Gravity * FMath::Tan(LeanRad)) / SpeedAbs;
            YawDeltaDeg = FMath::RadiansToDegrees(YawRateRad) * (CurrentSpeedMps >= 0.0f ? 1.0f : -1.0f) * Dt;
        }
        else if (SpeedAbs > 0.1f)
        {
            YawDeltaDeg = RampedSteer * 75.0f * FMath::Clamp(SpeedAbs / 3.3f, 0.0f, 1.0f) * (CurrentSpeedMps >= 0.0f ? 1.0f : -1.0f) * Dt;
        }

        // Combined friction circle (longitudinal + lateral grip demand).
        const float MaxLatG = ActiveGripMu;
        const float LatDemand = bGrounded && SpeedAbs > 2.5f ? FMath::Abs(FMath::Tan(FMath::DegreesToRadians(CurrentLeanDeg))) / MaxLatG : 0.0f;
        const float LongDemand = bGrounded && (FrontBrakeForce > 0.05f || RearBrakeForce > 0.05f)
            ? FMath::Abs(BrakeForceN / FMath::Max(1.0f, MassKg * Gravity * ActiveGripMu))
            : 0.0f;
        GripUsage = FMath::Sqrt(LatDemand * LatDemand + LongDemand * LongDemand);

        if (GripUsage > 1.18f && SpeedAbs > 5.0f)
        {
            GripOverLimitTimer += Dt;
            if (GripOverLimitTimer > 0.18f)
            {
                bLowside = true;
                LowsideTimer = 0.0f;
                FrontBrakeForce = 0.0f;
                RearBrakeForce = 0.0f;
                LowsideSide = FMath::Abs(CurrentLeanDeg) > 2.0f ? FMath::Sign(CurrentLeanDeg) : 1.0f;
            }
        }
        else
        {
            GripOverLimitTimer = FMath::Max(0.0f, GripOverLimitTimer - Dt * 2.0f);
        }
    }

    // Suspension pitch clamped to factory 130 mm front fork / 90 mm rear shock travel limits (+/-1.5 deg visual cap).
    // Nose-dive on braking: RearTravelM < FrontTravelM gives negative Pitch (front drops, rear rises).
    const float FrontTravelM = FMath::Clamp(-LongAccelMps2 * 0.0085f, -0.065f, 0.065f);
    const float RearTravelM = FMath::Clamp(LongAccelMps2 * 0.0060f, -0.045f, 0.045f);
    LastFrontTravelM = FrontTravelM;
    LastRearTravelM = RearTravelM;
    const float JudderPitch = DownshiftJudderTimer > 0.0f ? FMath::Sin(DownshiftJudderTimer * 60.0f) * 0.55f : 0.0f;
    const float SuspensionPitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(RearTravelM - FrontTravelM, WheelbaseM)), -1.5f, 1.5f);
    CurrentPitchDeg = FMath::FInterpTo(CurrentPitchDeg, SlopePitchDeg + SuspensionPitch + JudderPitch, Dt, 9.0f);

    // Move first with wall-slide projection before rotating so sweeps never snag on sloped barriers.
    SetActorLocation(Location, true);
    const FVector MoveDelta = HorizForward * CurrentSpeedMps * 100.0f * Dt;
    if (!MoveDelta.IsNearlyZero())
    {
        FHitResult MoveHit;
        AddActorWorldOffset(MoveDelta, true, &MoveHit);
        if (MoveHit.bBlockingHit)
        {
            // Head-on impact kills forward speed with speed-based consequences (#44, #73).
            const float ImpactDot = FVector::DotProduct(HorizForward, MoveHit.Normal);
            if (ImpactDot < -0.5f && CurrentSpeedMps > 0.0f)
            {
                const float ImpactKmh = CurrentSpeedMps * 3.6f;
                LastImpactKmh = ImpactKmh;
                CurrentSpeedMps = 0.0f;
                LongAccelMps2 = -8.0f;
                if (ImpactKmh >= 50.0f)
                {
                    bLowside = true;
                    LowsideTimer = 0.0f;
                    FrontBrakeForce = 0.0f;
                    RearBrakeForce = 0.0f;
                    LowsideSide = 1.0f;
                }
                else if (ImpactKmh >= 20.0f)
                {
                    BumpFlashTimer = 1.2f;
                }
            }
            const FVector Slide = FVector::VectorPlaneProject(MoveDelta * (1.0f - MoveHit.Time), MoveHit.Normal);
            if (!Slide.IsNearlyZero())
            {
                AddActorWorldOffset(Slide, true);
            }
        }
    }

    FRotator NewRot = GetActorRotation();
    NewRot.Yaw += YawDeltaDeg;
    NewRot.Pitch = CurrentPitchDeg;
    NewRot.Roll = CurrentLeanDeg;
    SetActorRotation(NewRot);

    // Visual wheel spin (100/90-19 r=0.340m, 120/80-18 r=0.330m) + handlebar steering turn.
    if (!bGarageMode && FMath::Abs(CurrentSpeedMps) > 0.01f)
    {
        FrontWheelAngleDeg = FMath::Fmod(FrontWheelAngleDeg + FMath::RadiansToDegrees((CurrentSpeedMps * Dt) / 0.340f), 360.0f);
        RearWheelAngleDeg = FMath::Fmod(RearWheelAngleDeg + FMath::RadiansToDegrees((CurrentSpeedMps * Dt) / 0.330f), 360.0f);
    }
    if (UStaticMeshComponent* FW = EquippedPartMeshes.FindRef(EBikePartSlot::FrontWheel))
    {
        FW->SetRelativeRotation(FRotator(-FrontWheelAngleDeg, 0.0f, 0.0f));
        // Visible front fork compression clamped to factory +-65 mm (#34), relative to SteeringPivot (#33).
        const FVector BaseOff = (SteeringPivot && BaseBikeMesh && BaseBikeMesh->DoesSocketExist(TEXT("socket_front_wheel")))
            ? (BaseBikeMesh->GetSocketTransform(TEXT("socket_front_wheel"), RTS_Component).GetLocation() - SteeringPivot->GetRelativeLocation())
            : FVector(30.5f, 0.0f, -56.0f);
        FW->SetRelativeLocation(BaseOff + FVector(0.0f, 0.0f, LastFrontTravelM * 100.0f));
    }
    if (UStaticMeshComponent* RW = EquippedPartMeshes.FindRef(EBikePartSlot::RearWheel))
    {
        RW->SetRelativeRotation(FRotator(-RearWheelAngleDeg, 0.0f, 0.0f));
        // Visible rear shock compression clamped to factory +-45 mm (#34).
        RW->SetRelativeLocation(FVector(0.0f, 0.0f, LastRearTravelM * 100.0f));
    }
    // Rotate the entire split front fork assembly + wheel + bar + headlamp + screen cleanly (#33).
    VisualSteerYawDeg = FMath::FInterpTo(VisualSteerYawDeg, (bGarageMode || bLowside) ? 0.0f : RampedSteer * 14.0f, Dt, 8.0f);
    if (SteeringPivot)
    {
        SteeringPivot->SetRelativeRotation(FRotator(0.0f, VisualSteerYawDeg, 0.0f));
    }
    if (RiderMesh && RiderMesh->IsVisible())
    {
        // Subtle body-english lean into corners relative to chassis roll.
        RiderMesh->SetRelativeRotation(FRotator(0.0f, 0.0f, bLowside ? 0.0f : CurrentLeanDeg * 0.14f));
    }

    if (ExhaustAudio && ExhaustAudio->IsPlaying())
    {
        const float RpmRatio = FMath::Clamp((EngineRpm - IdleRpm) / (RedlineRpm - IdleRpm), 0.0f, 1.0f);
        ExhaustAudio->SetPitchMultiplier((0.76f + RpmRatio * 1.18f) * CurrentStats.ExhaustPitch);
    }

    // Chai Tapri roadside pit-stop proximity check (cached once per level load).
    if (TapriToastTimer > 0.0f)
    {
        TapriToastTimer = FMath::Max(0.0f, TapriToastTimer - Dt);
    }
    bNearChaiTapri = false;
    if (!bGarageMode && GetWorld())
    {
        if (!bTapriSearched)
        {
            bTapriSearched = true;
            TArray<AActor*> Found;
            UGameplayStatics::GetAllActorsOfClass(GetWorld(), AActor::StaticClass(), Found);
            for (AActor* A : Found)
            {
                if (A && A->GetName().Contains(TEXT("ChaiTapri")))
                {
                    CachedChaiTapri = A;
                    break;
                }
            }
        }
        if (AActor* Tapri = CachedChaiTapri.Get())
        {
            bNearChaiTapri = (FVector::Dist2D(GetActorLocation(), Tapri->GetActorLocation()) <= 1400.0f && GetSpeedKmh() < 12.0f);
        }
        else if (GetWorld()->GetMapName().Contains(TEXT("WesternGhats")))
        {
            // Fallback to known ChaiTapri pull-out world coords (172 m, 6.2 m) if actor label isn't preserved in cooked builds.
            bNearChaiTapri = (FVector::Dist2D(GetActorLocation(), FVector(17200.0f, 620.0f, 858.0f)) <= 1400.0f && GetSpeedKmh() < 12.0f);
        }
    }
    UpdateVehicleLights();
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
    if (bFirstPersonView && !bGarageMode)
    {
        FpLookYawOffset = FMath::Clamp(FpLookYawOffset + Value * 1.8f, -65.0f, 65.0f);
        return;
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
    if (bFirstPersonView && !bGarageMode)
    {
        // UE MouseY is +1 moving up, and LookPitch Scale=-1.0 -> flip sign so mouse up raises FRotator::Pitch.
        FpLookPitchOffset = FMath::Clamp(FpLookPitchOffset - Value * 1.6f, -32.0f, 18.0f);
        return;
    }
    AddControllerPitchInput(Value);
}

void ABikePawn::ZoomCamera(float DeltaLength)
{
    UserTargetArmLength = FMath::Clamp(UserTargetArmLength + DeltaLength, 180.0f, 650.0f);
    if (SpringArm)
    {
        SpringArm->TargetArmLength = UserTargetArmLength;
    }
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
    bFrontBraking = true;
}

void ABikePawn::StopBrake()
{
    bFrontBraking = false;
}

void ABikePawn::ShiftUp()
{
    if (!bGarageMode && !bLowside && CurrentGear < 5)
    {
        ++CurrentGear;
    }
}

void ABikePawn::ShiftDown()
{
    if (!bGarageMode && !bLowside && CurrentGear > 0)
    {
        --CurrentGear;
        // Rough downshift without rev matching triggers brief rear-wheel judder (#14).
        if (!bClutchHeld && CurrentSpeedMps > 5.0f && RampedThrottle < 0.15f && CurrentGear > 0)
        {
            DownshiftJudderTimer = 0.35f;
        }
    }
}

void ABikePawn::ToggleAutoShift()
{
    bAutoShift = !bAutoShift;
}

void ABikePawn::ToggleAbs()
{
    bAbsEnabled = !bAbsEnabled;
}

void ABikePawn::ToggleMotionBlur()
{
    bMotionBlurEnabled = !bMotionBlurEnabled;
    if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(GetGameInstance()))
    {
        GI->bMotionBlurEnabled = bMotionBlurEnabled;
        GI->SaveUserState();
    }
    UpdateHeadlampBeam();
    UpdateVehicleLights();
    UpdateMotionBlur();
}

void ABikePawn::UpdateMotionBlur()
{
    if (!Camera)
    {
        return;
    }
    const bool bActive = !bGarageMode && bMotionBlurEnabled;
    Camera->PostProcessBlendWeight = 1.0f;
    FPostProcessSettings& PPS = Camera->PostProcessSettings;
    PPS.bOverride_MotionBlurAmount = true;
    PPS.MotionBlurAmount = bActive ? 0.3f : 0.0f;
    PPS.bOverride_MotionBlurMax = true;
    PPS.MotionBlurMax = 2.0f;
    PPS.bOverride_MotionBlurTargetFPS = true;
    PPS.MotionBlurTargetFPS = 60;
}

FString ABikePawn::GetTimeOfDayLabel() const
{
    if (bMonsoonEnabled) { return TEXT("MONSOON"); }
    switch (TimeOfDayIndex)
    {
        case 1: return TEXT("DUSK");
        case 2: return TEXT("NIGHT");
        case 3: return TEXT("DAWN");
        case 4: return TEXT("NOON");
        default: return TEXT("GOLD HR");
    }
}

void ABikePawn::UpdateMirrorAttachment()
{
    UStaticMeshComponent* Mir = EquippedPartMeshes.FindRef(EBikePartSlot::Mirrors);
    if (!Mir)
    {
        return;
    }
    const FName BarId = GetEquippedPartId(EBikePartSlot::Handlebar);
    const FName MirId = GetEquippedPartId(EBikePartSlot::Mirrors);
    const bool bBarEnd = (MirId == TEXT("mir_barend_black"));
    FVector Loc(0.0f, 0.0f, 0.0f);
    float ScaleY = 1.116f;
    if (BarId == TEXT("hb_ape_hanger_10"))
    {
        Loc = bBarEnd ? FVector(-1.0f, 0.0f, 16.0f) : FVector(1.0f, 0.0f, 14.0f);
        ScaleY = bBarEnd ? 1.086f : 1.209f;
    }
    else if (BarId == TEXT("hb_cafe_clipon"))
    {
        Loc = bBarEnd ? FVector(-7.0f, 0.0f, -17.0f) : FVector(-3.0f, 0.0f, -15.0f);
        ScaleY = bBarEnd ? 0.914f : 1.023f;
    }
    else
    {
        Loc = bBarEnd ? FVector(-1.0f, 0.0f, 0.0f) : FVector(0.0f, 0.0f, 0.0f);
        ScaleY = bBarEnd ? 1.114f : 1.116f;
    }
    const FVector MirBase = (SteeringPivot && BaseBikeMesh && BaseBikeMesh->DoesSocketExist(TEXT("socket_mirrors")))
        ? (BaseBikeMesh->GetSocketTransform(TEXT("socket_mirrors"), RTS_Component).GetLocation() - SteeringPivot->GetRelativeLocation())
        : FVector(-10.0f, 0.0f, 16.0f);
    Mir->SetRelativeLocation(MirBase + Loc);
    Mir->SetRelativeScale3D(FVector(1.0f, ScaleY, 1.0f));
}

void ABikePawn::UpdateRiderMeshForBar()
{
    if (!RiderMesh)
    {
        return;
    }
    const FName BarId = GetEquippedPartId(EBikePartSlot::Handlebar);
    UStaticMesh* Target = RiderMeshStock;
    if (BarId == TEXT("hb_ape_hanger_10") && RiderMeshApe)
    {
        Target = RiderMeshApe;
    }
    else if (BarId == TEXT("hb_cafe_clipon") && RiderMeshCafe)
    {
        Target = RiderMeshCafe;
    }
    if (Target && RiderMesh->GetStaticMesh() != Target)
    {
        RiderMesh->SetStaticMesh(Target);
    }
}

void ABikePawn::UpdateHeadlampBeam()
{
    if (!HeadlampLight)
    {
        return;
    }
    const bool bOn = !bGarageMode && HeadlampMode > 0;
    HeadlampLight->SetVisibility(bOn);
    if (HeadlampMode == 2) // High beam (#54)
    {
        HeadlampLight->SetIntensity(3800.0f);
        HeadlampLight->SetAttenuationRadius(11000.0f);
        HeadlampLight->SetInnerConeAngle(18.0f);
        HeadlampLight->SetOuterConeAngle(42.0f);
        HeadlampLight->SetRelativeRotation(FRotator(-2.5f, 0.0f, 0.0f));
    }
    else // Low beam (#54)
    {
        HeadlampLight->SetIntensity(1600.0f);
        HeadlampLight->SetAttenuationRadius(4500.0f);
        HeadlampLight->SetInnerConeAngle(16.0f);
        HeadlampLight->SetOuterConeAngle(32.0f);
        HeadlampLight->SetRelativeRotation(FRotator(-8.0f, 0.0f, 0.0f));
    }
}

void ABikePawn::UpdateVehicleLights()
{
    const bool bLightsOn = !bGarageMode && HeadlampMode > 0;
    const bool bBraking = !bGarageMode && (FrontBrakeForce > 0.05f || RearBrakeForce > 0.05f);
    if (HeadlampLensMID)
    {
        HeadlampLensMID->SetScalarParameterValue(TEXT("EmissiveScale"), bLightsOn ? (HeadlampMode == 2 ? 2.2f : 1.0f) : 0.0f);
    }
    if (SignalAmberMID || ForkSignalAmberMID)
    {
        const float AmberVal = (IndicatorState != 0)
            ? (IndicatorBlinkOn ? 2.8f : 0.0f)
            : (bLightsOn ? 0.45f : 0.0f);
        if (SignalAmberMID) { SignalAmberMID->SetScalarParameterValue(TEXT("EmissiveScale"), AmberVal); }
        if (ForkSignalAmberMID) { ForkSignalAmberMID->SetScalarParameterValue(TEXT("EmissiveScale"), AmberVal); }
    }
    if (TailLampMID)
    {
        TailLampMID->SetScalarParameterValue(TEXT("EmissiveScale"), bBraking ? 4.5f : (bLightsOn ? 0.9f : 0.25f));
    }
}

void ABikePawn::PersistSettings()
{
    if (UWorld* World = GetWorld())
    {
        if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(World->GetGameInstance()))
        {
            GI->HeadlampMode = HeadlampMode;
            GI->bHeadlampEnabled = (HeadlampMode > 0);
            GI->SteerSensitivity = SteerSensitivity;
            GI->CameraDistanceCm = UserTargetArmLength;
            GI->bUseMph = bUseMph;
            GI->GraphicsPreset = GraphicsPreset;
            GI->bManualClutch = bManualClutch;
            GI->EngineVolume = EngineVolume;
            GI->EffectsVolume = EffectsVolume;
            GI->AmbienceVolume = AmbienceVolume;
            GI->bTutorialSeen = bTutorialSeen;
            GI->BestCheckpointTimeSec = BestCheckpointTimeSec;
            GI->SaveUserState();
        }
    }
}

void ABikePawn::ApplyGraphicsPreset()
{
    if (GEngine)
    {
        if (UGameUserSettings* Settings = GEngine->GetGameUserSettings())
        {
            Settings->SetOverallScalabilityLevel(FMath::Clamp(GraphicsPreset, 0, 2));
            Settings->ApplySettings(false);
        }
    }
}

void ABikePawn::CycleTimeOfDay()
{
    if (!GetWorld() || !GetWorld()->GetMapName().Contains(TEXT("WesternGhats")))
    {
        return;
    }
    TimeOfDayIndex = (TimeOfDayIndex + 1) % 5;
    if (TimeOfDayIndex == 1 || TimeOfDayIndex == 2)
    {
        bHeadlampEnabled = true;
        if (HeadlampMode == 0) { HeadlampMode = 1; }
    }
    else if (TimeOfDayIndex == 0 || TimeOfDayIndex == 4)
    {
        bHeadlampEnabled = bMonsoonEnabled;
        HeadlampMode = bMonsoonEnabled ? FMath::Max(1, HeadlampMode) : 0;
    }
    if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(GetGameInstance()))
    {
        GI->TimeOfDayIndex = TimeOfDayIndex;
        GI->bHeadlampEnabled = bHeadlampEnabled;
        GI->HeadlampMode = HeadlampMode;
        GI->SaveUserState();
    }
    UpdateHeadlampBeam();
    UpdateVehicleLights();
    ApplyAtmosphere();
}

void ABikePawn::ToggleMonsoon()
{
    if (!GetWorld() || !GetWorld()->GetMapName().Contains(TEXT("WesternGhats")))
    {
        return;
    }
    bMonsoonEnabled = !bMonsoonEnabled;
    if (bMonsoonEnabled)
    {
        bHeadlampBeforeMonsoon = bHeadlampEnabled;
        bHeadlampEnabled = true;
        if (HeadlampMode == 0) { HeadlampMode = 1; }
    }
    else
    {
        bHeadlampEnabled = bHeadlampBeforeMonsoon;
        HeadlampMode = bHeadlampEnabled ? FMath::Max(1, HeadlampMode) : 0;
    }
    if (UMyClassicGameInstance* GI = Cast<UMyClassicGameInstance>(GetGameInstance()))
    {
        GI->bMonsoonEnabled = bMonsoonEnabled;
        GI->bHeadlampEnabled = bHeadlampEnabled;
        GI->HeadlampMode = HeadlampMode;
        GI->SaveUserState();
    }
    UpdateHeadlampBeam();
    UpdateVehicleLights();
    ApplyAtmosphere();
}

void ABikePawn::ToggleHeadlamp()
{
    if (bGarageMode)
    {
        return;
    }
    HeadlampMode = (HeadlampMode + 1) % 3; // OFF -> LOW -> HIGH -> OFF (#54)
    bHeadlampEnabled = (HeadlampMode > 0);
    PersistSettings();
    UpdateHeadlampBeam();
    UpdateVehicleLights();
}

void ABikePawn::ToggleIndicatorLeft()
{
    IndicatorState = (IndicatorState == -1) ? 0 : -1;
    IndicatorBlinkTimer = 0.0f;
    IndicatorBlinkOn = (IndicatorState != 0);
    UpdateVehicleLights();
}

void ABikePawn::ToggleIndicatorRight()
{
    IndicatorState = (IndicatorState == 1) ? 0 : 1;
    IndicatorBlinkTimer = 0.0f;
    IndicatorBlinkOn = (IndicatorState != 0);
    UpdateVehicleLights();
}

void ABikePawn::ToggleManualClutch()
{
    bManualClutch = !bManualClutch;
    if (!bManualClutch)
    {
        bEngineStalled = false;
    }
    PersistSettings();
}

void ABikePawn::RestartEngine()
{
    if (FuelLiters > 0.0f && (bClutchHeld || CurrentGear == 0 || CurrentSpeedMps < 0.2f))
    {
        bEngineStalled = false;
        EngineRpm = FMath::Max(EngineRpm, 1050.0f);
    }
}

void ABikePawn::AdjustSteerSensitivity(float Delta)
{
    SteerSensitivity = FMath::Clamp(SteerSensitivity + Delta, 0.5f, 2.0f);
    PersistSettings();
}

void ABikePawn::AdjustCameraDistance(float DeltaCm)
{
    UserTargetArmLength = FMath::Clamp(UserTargetArmLength + DeltaCm, 180.0f, 650.0f);
    if (SpringArm)
    {
        SpringArm->TargetArmLength = UserTargetArmLength;
    }
    PersistSettings();
}

void ABikePawn::ToggleSpeedUnits()
{
    bUseMph = !bUseMph;
    PersistSettings();
}

void ABikePawn::CycleGraphicsPreset()
{
    GraphicsPreset = (GraphicsPreset + 1) % 3;
    ApplyGraphicsPreset();
    PersistSettings();
}

FString ABikePawn::GetGraphicsPresetLabel() const
{
    switch (GraphicsPreset)
    {
        case 0: return TEXT("LOW");
        case 1: return TEXT("MED");
        default: return TEXT("HIGH");
    }
}

void ABikePawn::SoundHorn()
{
    if (!bGarageMode && HornSound)
    {
        UGameplayStatics::PlaySound2D(this, HornSound, 0.85f * EffectsVolume);
        UE_LOG(LogTemp, Log, TEXT("Audio SoundHorn: played %s vol=%.2f"), *HornSound->GetName(), 0.85f * EffectsVolume);
    }
}

void ABikePawn::AdjustEngineVolume(float Delta)
{
    EngineVolume = FMath::Clamp(EngineVolume + Delta, 0.0f, 1.0f);
    if (ExhaustAudio)
    {
        ExhaustAudio->SetVolumeMultiplier(EngineVolume);
    }
    PersistSettings();
}

void ABikePawn::AdjustEffectsVolume(float Delta)
{
    EffectsVolume = FMath::Clamp(EffectsVolume + Delta, 0.0f, 1.0f);
    PersistSettings();
}

void ABikePawn::AdjustAmbienceVolume(float Delta)
{
    AmbienceVolume = FMath::Clamp(AmbienceVolume + Delta, 0.0f, 1.0f);
    PersistSettings();
}

float ABikePawn::ComputeSurfaceGripMu(ERoadSurface Surface, bool bWet) const
{
    switch (Surface)
    {
        case ERoadSurface::WetAsphalt: return TireGripMu * 0.69f;
        case ERoadSurface::Gravel:     return TireGripMu * (bWet ? 0.65f : 0.80f);
        case ERoadSurface::Grass:      return TireGripMu * (bWet ? 0.51f : 0.64f);
        default:                       return bWet ? TireGripMu * 0.69f : TireGripMu;
    }
}

void ABikePawn::InteractTapri()
{
    if (!bGarageMode && bNearChaiTapri)
    {
        FuelLiters = 13.0f;
        TapriToastTimer = 2.0f;
    }
}

void ABikePawn::StartClutch()
{
    bClutchHeld = true;
}

void ABikePawn::StopClutch()
{
    bClutchHeld = false;
}

void ABikePawn::ToggleCameraView()
{
    if (bGarageMode)
    {
        return;
    }
    bFirstPersonView = !bFirstPersonView;
    FpLookYawOffset = 0.0f;
    FpLookPitchOffset = 0.0f;
    if (SpringArm)
    {
        if (bFirstPersonView)
        {
            // Place cockpit camera at rider eye point; Tick() keeps horizon level + applies mouse head look (#21).
            SpringArm->bUsePawnControlRotation = false;
            SpringArm->bEnableCameraLag = false;
            SpringArm->bInheritRoll = false;
            SpringArm->TargetArmLength = 0.0f;
            SpringArm->SocketOffset = FVector::ZeroVector;
            SpringArm->SetRelativeLocation(FVector(-26.0f, 0.0f, 136.0f));
            SpringArm->SetWorldRotation(FRotator(-12.0f, GetActorRotation().Yaw, 0.0f));
        }
        else
        {
            SpringArm->bUsePawnControlRotation = true;
            SpringArm->bEnableCameraLag = true;
            SpringArm->bInheritRoll = true;
            SpringArm->SetRelativeLocation(FVector::ZeroVector);
            SpringArm->SetRelativeRotation(FRotator::ZeroRotator);
            SpringArm->SocketOffset = FVector(0.0f, 0.0f, 72.0f);
            SpringArm->TargetArmLength = UserTargetArmLength;
        }
    }
    if (Camera)
    {
        Camera->SetFieldOfView(bFirstPersonView ? 95.0f : 90.0f);
    }
    if (RiderMesh)
    {
        RiderMesh->SetVisibility(!bGarageMode && !bFirstPersonView);
    }
}

void ABikePawn::ResetCheckpointRun()
{
    CheckpointIndex = 0;
    CheckpointElapsedSec = 0.0f;
    bCheckpointRunActive = false;
}

void ABikePawn::DismissTutorial()
{
    if (!bTutorialSeen)
    {
        bTutorialSeen = true;
        PersistSettings();
    }
}

void ABikePawn::SimulateHeadOnImpactForTest(float SpeedKmh)
{
    LastImpactKmh = SpeedKmh;
    CurrentSpeedMps = 0.0f;
    if (SpeedKmh >= 50.0f)
    {
        bLowside = true;
        LowsideTimer = 0.0f;
    }
    else if (SpeedKmh >= 20.0f)
    {
        BumpFlashTimer = 1.2f;
    }
}

void ABikePawn::ApplyAtmosphere(float Alpha)
{
    UWorld* World = GetWorld();
    if (!World || !World->GetMapName().Contains(TEXT("WesternGhats")))
    {
        return;
    }

    // Matches GRADING_PRESETS in scripts/color_grading_ue.py.
    float SunPitch = -16.0f, SunYaw = -58.0f, SunIntensity = 8.5f, SkyIntensity = 1.0f;
    FLinearColor SunColor(1.0f, 0.878f, 0.698f);
    FLinearColor SkyColor(1.0f, 0.96f, 0.90f);
    float FogDensity = 0.0055f;
    FLinearColor FogColor(0.55f, 0.46f, 0.34f);
    float WhiteTemp = 7250.0f, ExposureBias = 0.35f;
    FVector4 GainHi(1.10, 1.03, 0.90, 1.0), GainSh(0.91, 0.96, 1.07, 1.0);
    FVector4 Sat(1.08, 1.04, 1.02, 1.0);
    float Wetness = 0.0f;

    if (bMonsoonEnabled)
    {
        SunPitch = -34.0f; SunYaw = -120.0f; SunIntensity = 2.6f; SkyIntensity = 0.48f;
        SunColor = FLinearColor(0.76f, 0.84f, 0.94f);
        SkyColor = FLinearColor(0.70f, 0.78f, 0.88f);
        FogDensity = 0.014f; FogColor = FLinearColor(0.32f, 0.38f, 0.42f);
        WhiteTemp = 5700.0f; ExposureBias = 0.25f;
        GainHi = FVector4(0.94, 0.99, 1.06, 1.0);
        GainSh = FVector4(0.86, 0.94, 1.06, 1.0);
        Sat = FVector4(0.96, 1.05, 1.02, 1.0);
        Wetness = 1.0f;
    }
    else if (TimeOfDayIndex == 1) // Dusk
    {
        SunPitch = -4.5f; SunYaw = -140.0f; SunIntensity = 3.2f; SkyIntensity = 0.22f;
        SunColor = FLinearColor(1.0f, 0.56f, 0.32f);
        SkyColor = FLinearColor(0.75f, 0.58f, 0.62f);
        FogDensity = 0.0075f; FogColor = FLinearColor(0.45f, 0.28f, 0.22f);
        WhiteTemp = 7700.0f; ExposureBias = 0.05f;
        GainHi = FVector4(1.14, 0.95, 0.84, 1.0);
        GainSh = FVector4(0.82, 0.88, 1.12, 1.0);
    }
    else if (TimeOfDayIndex == 2) // Night
    {
        SunPitch = -28.0f; SunYaw = -140.0f; SunIntensity = 0.35f; SkyIntensity = 0.14f;
        SunColor = FLinearColor(0.42f, 0.56f, 0.88f);
        SkyColor = FLinearColor(0.35f, 0.46f, 0.72f);
        FogDensity = 0.009f; FogColor = FLinearColor(0.05f, 0.07f, 0.12f);
        WhiteTemp = 5400.0f; ExposureBias = -0.35f;
        GainHi = FVector4(0.88, 0.94, 1.08, 1.0);
        GainSh = FVector4(0.82, 0.88, 1.14, 1.0);
        Sat = FVector4(0.85, 0.88, 0.98, 1.0);
    }
    else if (TimeOfDayIndex == 3) // Dawn
    {
        SunPitch = -11.0f; SunYaw = 68.0f; SunIntensity = 5.5f; SkyIntensity = 0.70f;
        SunColor = FLinearColor(1.0f, 0.82f, 0.68f);
        SkyColor = FLinearColor(0.95f, 0.86f, 0.82f);
        FogDensity = 0.0095f; FogColor = FLinearColor(0.62f, 0.52f, 0.44f);
        WhiteTemp = 6900.0f; ExposureBias = 0.20f;
        GainHi = FVector4(1.08, 0.99, 0.94, 1.0);
        GainSh = FVector4(0.88, 0.94, 1.10, 1.0);
    }
    else if (TimeOfDayIndex == 4) // Noon
    {
        SunPitch = -64.0f; SunYaw = -35.0f; SunIntensity = 10.5f; SkyIntensity = 1.15f;
        SunColor = FLinearColor(1.0f, 0.98f, 0.94f);
        SkyColor = FLinearColor(0.94f, 0.97f, 1.0f);
        FogDensity = 0.0038f; FogColor = FLinearColor(0.58f, 0.66f, 0.78f);
        WhiteTemp = 6400.0f; ExposureBias = 0.25f;
        GainHi = FVector4(1.00, 1.00, 1.00, 1.0);
        GainSh = FVector4(0.96, 0.98, 1.03, 1.0);
    }

    const float A = bAtmosphereInit ? FMath::Clamp(Alpha, 0.0f, 1.0f) : 1.0f;
    bAtmosphereInit = true;
    CurSunPitch = FMath::Lerp(CurSunPitch, SunPitch, A);
    CurSunYaw = FMath::Lerp(CurSunYaw, SunYaw, A);
    CurSunIntensity = FMath::Lerp(CurSunIntensity, SunIntensity, A);
    CurSkyIntensity = FMath::Lerp(CurSkyIntensity, SkyIntensity, A);
    CurSunColor = FMath::Lerp(CurSunColor, SunColor, A);
    CurSkyColor = FMath::Lerp(CurSkyColor, SkyColor, A);
    CurFogDensity = FMath::Lerp(CurFogDensity, FogDensity, A);
    CurFogColor = FMath::Lerp(CurFogColor, FogColor, A);
    CurWhiteTemp = FMath::Lerp(CurWhiteTemp, WhiteTemp, A);
    CurExposureBias = FMath::Lerp(CurExposureBias, ExposureBias, A);
    CurGainHi = FMath::Lerp(CurGainHi, GainHi, A);
    CurGainSh = FMath::Lerp(CurGainSh, GainSh, A);
    CurSat = FMath::Lerp(CurSat, Sat, A);
    CurWetness = FMath::Lerp(CurWetness, Wetness, A);

    if (AActor* SunActor = UGameplayStatics::GetActorOfClass(World, ADirectionalLight::StaticClass()))
    {
        SunActor->SetActorRotation(FRotator(CurSunPitch, CurSunYaw, 0.0f));
        if (UDirectionalLightComponent* LC = Cast<UDirectionalLightComponent>(SunActor->GetComponentByClass(UDirectionalLightComponent::StaticClass())))
        {
            LC->SetIntensity(CurSunIntensity);
            LC->SetLightColor(CurSunColor);
        }
    }
    if (AActor* SkyActor = UGameplayStatics::GetActorOfClass(World, ASkyLight::StaticClass()))
    {
        if (USkyLightComponent* SLC = Cast<USkyLightComponent>(SkyActor->GetComponentByClass(USkyLightComponent::StaticClass())))
        {
            SLC->SetIntensity(CurSkyIntensity);
            SLC->SetLightColor(CurSkyColor);
        }
    }
    if (AActor* FogActor = UGameplayStatics::GetActorOfClass(World, AExponentialHeightFog::StaticClass()))
    {
        if (UExponentialHeightFogComponent* FC = Cast<UExponentialHeightFogComponent>(FogActor->GetComponentByClass(UExponentialHeightFogComponent::StaticClass())))
        {
            FC->SetFogDensity(CurFogDensity);
            FC->SetFogInscatteringColor(CurFogColor);
        }
    }
    if (APostProcessVolume* PPV = Cast<APostProcessVolume>(UGameplayStatics::GetActorOfClass(World, APostProcessVolume::StaticClass())))
    {
        FPostProcessSettings& PPS = PPV->Settings;
        PPS.bOverride_WhiteTemp = true;
        PPS.WhiteTemp = CurWhiteTemp;
        PPS.bOverride_AutoExposureBias = true;
        PPS.AutoExposureBias = CurExposureBias;
        PPS.bOverride_ColorGainHighlights = true;
        PPS.ColorGainHighlights = CurGainHi;
        PPS.bOverride_ColorGainShadows = true;
        PPS.ColorGainShadows = CurGainSh;
        PPS.bOverride_ColorSaturation = true;
        PPS.ColorSaturation = CurSat;
    }
    if (AGhatRoadActor* Road = Cast<AGhatRoadActor>(UGameplayStatics::GetActorOfClass(World, AGhatRoadActor::StaticClass())))
    {
        Road->SetWetness(CurWetness);
    }
}
