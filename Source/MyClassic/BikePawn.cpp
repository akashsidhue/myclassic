#include "BikePawn.h"

#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "UnrealClient.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/InputSettings.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "GhatRoadActor.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "LandscapeProxy.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "MyClassicGameInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "RiderAnimInstance.h"
#include "Sound/SoundBase.h"
#include "UnrealClient.h"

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

    RiggedRiderMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("RiggedRiderMesh"));
    RiggedRiderMesh->SetupAttachment(RootComponent);
    RiggedRiderMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    RiggedRiderMesh->SetVisibility(false);
    RiggedRiderMesh->SetAnimInstanceClass(URiderAnimInstance::StaticClass());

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

    MirrorCapture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("MirrorCapture"));
    MirrorCapture->SetupAttachment(SteeringPivot);
    MirrorCapture->SetRelativeLocation(FVector(-6.0f, 0.0f, 24.0f));
    MirrorCapture->SetRelativeRotation(FRotator(-4.0f, 180.0f, 0.0f));
    MirrorCapture->FOVAngle = 62.0f;
    MirrorCapture->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
    MirrorCapture->bCaptureEveryFrame = false;
    MirrorCapture->bCaptureOnMovement = false;
    MirrorCapture->SetHiddenInGame(true);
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
        SteerAssist = FMath::Clamp(GI->SteerAssist, 0.5f, 2.0f);
        bCameraShakeEnabled = GI->bCameraShakeEnabled;
        bCameraLeanEnabled = GI->bCameraLeanEnabled;
        bDynamicFovEnabled = GI->bDynamicFovEnabled;
        bVibrationEnabled = GI->bVibrationEnabled;
        bMirrorEnabled = GI->bMirrorEnabled;
        BestMissionTimeSec = FMath::Max(0.0f, GI->BestMissionTimeSec);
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
    InitVfxPool();
    InitLayeredAudio();
    if (RiggedRiderMesh && !RiggedRiderMesh->GetSkeletalMeshAsset())
    {
        USkeletalMesh* LoadedRider = RiggedRiderAsset.Get()
            ? RiggedRiderAsset.Get()
            : LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Bikes/classic_350/Rider/SK_Rider_MPFB.SK_Rider_MPFB"));
        if (LoadedRider)
        {
            RiggedRiderAsset = LoadedRider;
            RiggedRiderMesh->SetSkeletalMesh(LoadedRider);
            RiggedRiderMesh->SetAnimInstanceClass(URiderAnimInstance::StaticClass());
            RiggedRiderMesh->InitAnim(true);
            UE_LOG(LogTemp, Log, TEXT("Rider Init: rigged=%s pa=%s anim=%s"),
                *LoadedRider->GetName(),
                LoadedRider->GetPhysicsAsset() ? *LoadedRider->GetPhysicsAsset()->GetName() : TEXT("NONE"),
                RiggedRiderMesh->GetAnimInstance() ? *RiggedRiderMesh->GetAnimInstance()->GetName() : TEXT("NONE"));
        }
    }
    SetRiderVisibilitySynced(!bGarageMode && !bFirstPersonView);
    if (UWorld* World = GetWorld())
    {
        MirrorRenderTarget = NewObject<UTextureRenderTarget2D>(this);
        MirrorRenderTarget->InitCustomFormat(160, 96, EPixelFormat::PF_B8G8R8A8, true);
        MirrorRenderTarget->UpdateResourceImmediate(true);
        if (MirrorCapture)
        {
            MirrorCapture->TextureTarget = MirrorRenderTarget;
        }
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
    PlayerInputComponent->BindAction(TEXT("ToggleMirror"), IE_Pressed, this, &ABikePawn::ToggleMirror);
    PlayerInputComponent->BindAction(TEXT("ToggleMission"), IE_Pressed, this, &ABikePawn::ToggleMission);
    PlayerInputComponent->BindAction(TEXT("ToggleHudExtras"), IE_Pressed, this, &ABikePawn::ToggleTelemetryExtras);
    PlayerInputComponent->BindAction(TEXT("TogglePhotoMode"), IE_Pressed, this, &ABikePawn::TogglePhotoMode);
    PlayerInputComponent->BindAction(TEXT("TakePhotoShot"), IE_Pressed, this, &ABikePawn::TakePhotoShot);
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

        SlotComp->EmptyOverrideMaterials();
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

void ABikePawn::TogglePhotoMode()
{
    if (bGarageMode)
    {
        return;
    }
    bPhotoMode = !bPhotoMode;
    if (Camera)
    {
        Camera->PostProcessSettings.bOverride_DepthOfFieldFocalDistance = bPhotoMode;
        Camera->PostProcessSettings.bOverride_DepthOfFieldFstop = bPhotoMode;
        Camera->PostProcessSettings.DepthOfFieldFocalDistance = UserTargetArmLength;
        Camera->PostProcessSettings.DepthOfFieldFstop = 4.0f;
    }
    UE_LOG(LogTemp, Log, TEXT("PhotoMode: %s"), bPhotoMode ? TEXT("ON") : TEXT("OFF"));
}

void ABikePawn::TakePhotoShot()
{
    if (!bPhotoMode)
    {
        return;
    }
    const FString FileName = FString::Printf(TEXT("MyClassicPhoto_%s.png"), *FDateTime::Now().ToString(TEXT("%Y%m%d_%H%M%S")));
    FScreenshotRequest::RequestScreenshot(FileName, true, false);
    PhotoSavedToastTimer = 2.2f;
    UE_LOG(LogTemp, Log, TEXT("PhotoMode saved: %s"), *FileName);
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
        CurrentPitchDeg = 0.0f;
        VisualSteerYawDeg = 0.0f;
        RampedThrottle = 0.0f;
        RampedSteer = 0.0f;
        bFrontBraking = false;
        ShiftPitchDipDeg = 0.0f;
        DownshiftJudderTimer = 0.0f;
        LastFrontTravelM = 0.0f;
        LastRearTravelM = 0.0f;
        FrontBrakeForce = 0.0f;
        RearBrakeForce = 0.0f;
        GripUsage = 0.0f;
        EngineRpm = 1050.0f;
        CrashState = ECrashState::Riding;
        CrashTimer = 0.0f;
        AtRestTimer = 0.0f;
        WobbleTimer = 0.0f;
        bRequireInputReleaseAfterReset = false;
        GripOverLimitTimer = 0.0f;
        CurrentCamLeanDeg = 0.0f;
        CurrentFovDeg = 75.0f;
        ThrottleInput = 0.0f;
        SteerInput = 0.0f;
        RepairBike(); // C19: damage repairs cleanly in the garage
        BikeDirt = 0.0f; // G17: dirt & wetness clear cleanly in the garage
        BikeWetness = 0.0f;
        bCrashReplayActive = false;
        ResetRiderRagdoll();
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
    // Hide rider in Garage or First-Person cockpit view so mods/bars stay unobstructed (#21, B7).
    SetRiderVisibilitySynced(!bGarageMode && !bFirstPersonView);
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

float ABikePawn::ComputeSlideDecelMps2(ERoadSurface Surface) const
{
    constexpr float Gravity = 9.81f;
    switch (Surface)
    {
        case ERoadSurface::WetAsphalt: return Gravity * 0.38f;
        case ERoadSurface::Gravel:     return Gravity * 0.45f;
        case ERoadSurface::Grass:      return Gravity * 0.40f;
        default:                       return Gravity * 0.58f;
    }
}

void ABikePawn::EnterCrashState(float SideSign, float ImpactKmh, const FVector& TravelDir)
{
    if (CrashState != ECrashState::Riding)
    {
        return;
    }
    CrashState = ECrashState::Falling;
    CrashTimer = 0.0f;
    AtRestTimer = 0.0f;
    LowsideSide = FMath::Abs(SideSign) > 0.01f ? FMath::Sign(SideSign) : 1.0f;
    LastImpactKmh = ImpactKmh;
    CrashSlideSpeedMps = FMath::Max(FMath::Abs(CurrentSpeedMps), ImpactKmh / 3.6f * 0.35f);
    SlideDir = FVector(TravelDir.X, TravelDir.Y, 0.0f).GetSafeNormal();
    if (SlideDir.IsNearlyZero())
    {
        const FVector Fwd = GetActorForwardVector();
        SlideDir = FVector(Fwd.X, Fwd.Y, 0.0f).GetSafeNormal();
        if (SlideDir.IsNearlyZero()) { SlideDir = FVector::ForwardVector; }
    }
    CrashLaunchGroundZ = GetActorLocation().Z;
    bHasSlideGroundZ = true;
    FrontBrakeForce = 0.0f;
    RearBrakeForce = 0.0f;
    WobbleTimer = 0.0f;
    bEngineStalled = true; // C18: stall engine on fall
    // Exit cockpit cleanly on crash so chase camera & RiderMesh stay 100% in sync (no stuck half-cockpit/empty-bike state).
    if (bFirstPersonView)
    {
        bFirstPersonView = false;
        FpLookYawOffset = 0.0f;
        FpLookPitchOffset = 0.0f;
        if (SpringArm)
        {
            SpringArm->bUsePawnControlRotation = true;
            SpringArm->bEnableCameraLag = true;
            SpringArm->bInheritRoll = true;
            SpringArm->SetRelativeLocation(FVector::ZeroVector);
            SpringArm->SetRelativeRotation(FRotator::ZeroRotator);
            SpringArm->SocketOffset = FVector(0.0f, 0.0f, 72.0f);
            SpringArm->TargetArmLength = FMath::Max(UserTargetArmLength, 440.0f);
        }
    }
    SetRiderVisibilitySynced(!bGarageMode);
    // B6 / C14: detach and ragdoll on big crashes (>= 40 km/h); small falls keep rider seated.
    if (ImpactKmh >= 40.0f)
    {
        TriggerRiderRagdoll(ImpactKmh, SlideDir);
    }
    // C16: scale crash impact, metal & glass sounds by impact speed (JBL-safe, capped <= 1.0 * EffectsVolume).
    if (!bGarageMode && EffectsVolume > 0.01f)
    {
        const float Scale = FMath::Clamp(ImpactKmh / 65.0f, 0.25f, 1.0f) * EffectsVolume;
        if (CrashImpactSound) { UGameplayStatics::PlaySound2D(this, CrashImpactSound, Scale * 0.85f); }
        if (CrashMetalSound && ImpactKmh >= 20.0f) { UGameplayStatics::PlaySound2D(this, CrashMetalSound, Scale * 0.70f); }
        if (CrashGlassSound && ImpactKmh >= 35.0f) { UGameplayStatics::PlaySound2D(this, CrashGlassSound, Scale * 0.65f); }
    }
    // C19/C20: non-graphic part damage; Crash Guard reduces low-speed fall damage to 0.35x.
    float Dmg = FMath::Clamp(ImpactKmh / 90.0f, 0.08f, 0.65f);
    if (ImpactKmh < 35.0f && !GetEquippedPartId(EBikePartSlot::CrashGuard).IsNone())
    {
        Dmg *= 0.35f;
    }
    BikeDamage = FMath::Clamp(BikeDamage + Dmg, 0.0f, 1.0f);
    UE_LOG(LogTemp, Log, TEXT("BikeCrash Enter: speed=%.1f km/h lean=%.1f abs=%d surf=%d dmg=%.2f ragdoll=%d"),
        ImpactKmh, CurrentLeanDeg, bAbsEnabled ? 1 : 0, static_cast<int32>(CurrentSurface), BikeDamage, bRiderRagdollActive ? 1 : 0);
}

void ABikePawn::RepairBike()
{
    BikeDamage = 0.0f;
}

void ABikePawn::HandleImpact(float SpeedKmh, const FVector& MoveDir, const FVector& HitNormal)
{
    // C3/C4/C5: surface-normal impact speed decides bump (<10), wobble (10-25), crash (>25).
    const FVector FlatDir = FVector(MoveDir.X, MoveDir.Y, 0.0f).GetSafeNormal();
    const FVector FlatNorm = FVector(HitNormal.X, HitNormal.Y, 0.0f).GetSafeNormal();
    const float NormalAlign = FMath::Max(0.0f, -FVector::DotProduct(FlatDir, FlatNorm));
    const float NormalImpactKmh = SpeedKmh * NormalAlign;
    LastImpactKmh = NormalImpactKmh;

    if (NormalImpactKmh < 10.0f)
    {
        // C4: never crash under 10 km/h into surface; mild glancing deflection keeps tangential speed.
        if (NormalImpactKmh >= 2.0f)
        {
            BumpFlashTimer = 0.7f;
            ShakeAmp = FMath::Max(ShakeAmp, 0.18f);
        }
        return;
    }

    if (NormalImpactKmh <= 25.0f)
    {
        // C23: recoverable wobble; glancing deflection preserves tangential speed.
        const float KeepFrac = FMath::Clamp(1.0f - NormalAlign * 0.65f, 0.25f, 0.90f);
        CurrentSpeedMps *= KeepFrac;
        WobbleTimer = 1.6f;
        WobbleAmpDeg = FMath::Clamp((NormalImpactKmh - 8.0f) * 0.55f, 3.0f, 10.0f);
        BumpFlashTimer = 1.2f;
        ShakeAmp = FMath::Max(ShakeAmp, 0.55f);
        return;
    }

    // >25 km/h normal impact: crash! Head-on stops forward speed (C5); glancing deflects along wall.
    const FVector Deflect = FVector::VectorPlaneProject(FlatDir, FlatNorm).GetSafeNormal();
    const FVector LeaveDir = (NormalAlign < 0.70f && !Deflect.IsNearlyZero()) ? Deflect : FlatDir;
    const float PostImpactMps = NormalAlign >= 0.70f ? 0.0f : (SpeedKmh / 3.6f) * FMath::Clamp(1.0f - NormalAlign, 0.25f, 0.85f);
    CurrentSpeedMps = PostImpactMps;
    LongAccelMps2 = -8.0f;
    const float Side = FVector::CrossProduct(FlatDir, FlatNorm).Z >= 0.0f ? 1.0f : -1.0f;
    EnterCrashState(FMath::Abs(CurrentLeanDeg) > 2.0f ? FMath::Sign(CurrentLeanDeg) : Side, NormalImpactKmh, LeaveDir);
}

void ABikePawn::ApplyResetStateCleanup()
{
    CrashState = ECrashState::Riding;
    CrashTimer = 0.0f;
    AtRestTimer = 0.0f;
    CrashSlideSpeedMps = 0.0f;
    bHasSlideGroundZ = false;
    bWasAirborne = false;
    GripOverLimitTimer = 0.0f;
    WobbleTimer = 0.0f;
    WobbleAmpDeg = 0.0f;
    GearCutTimer = 0.0f;
    ShiftPitchDipDeg = 0.0f;
    CountersteerTimer = 0.0f;
    ShakeAmp = 0.0f;
    bPegScrapeActive = false;
    CurrentSpeedMps = 0.0f;
    VerticalVelMps = 0.0f;
    CurrentLeanDeg = 0.0f;
    CurrentPitchDeg = 0.0f;
    VisualSteerYawDeg = 0.0f;
    FrontBrakeForce = 0.0f;
    RearBrakeForce = 0.0f;
    bFrontBraking = false;
    RampedThrottle = 0.0f;
    RampedSteer = 0.0f;
    GripUsage = 0.0f;
    LongAccelMps2 = 0.0f;
    CurrentGear = 1;
    bEngineStalled = false; // C18: restart engine cleanly on reset
    EngineRpm = 1050.0f;
    FrontLockTimer = 0.0f;
    TuckGraceTimer = 0.0f;
    AirborneTimeSec = 0.0f;
    RearSlipDeg = 0.0f;
    bRearWasLocked = false;
    bCrashReplayActive = false;
    bReplayPlayedThisCrash = false;
    ReplayPlayIdx = 0;
    ReplayPlayAccum = 0.0f;
    ReplayBuf.Reset();
    bFirstPersonView = false;
    FpLookYawOffset = 0.0f;
    FpLookPitchOffset = 0.0f;
    if (SpringArm)
    {
        SpringArm->bUsePawnControlRotation = true;
        SpringArm->bEnableCameraLag = true;
        SpringArm->bInheritRoll = false;
        SpringArm->SetRelativeLocation(FVector::ZeroVector);
        SpringArm->SetRelativeRotation(FRotator::ZeroRotator);
        SpringArm->SocketOffset = FVector(0.0f, 0.0f, 72.0f);
        SpringArm->TargetArmLength = UserTargetArmLength;
    }
    if (Camera) { Camera->SetRelativeRotation(FRotator::ZeroRotator); }
    ResetRiderRagdoll();
    SetRiderVisibilitySynced(!bGarageMode);
    UE_LOG(LogTemp, Log, TEXT("BikeCrash Reset: rider_rig=%d ragdoll=%d fp=%d garage=%d dmg=%.2f"),
        IsUsingRiggedRider() ? 1 : 0, bRiderRagdollActive ? 1 : 0, bFirstPersonView ? 1 : 0, bGarageMode ? 1 : 0, BikeDamage);
    // C8: ignore held keys after reset until released
    bRequireInputReleaseAfterReset = (FMath::Abs(ThrottleInput) > 0.05f || FMath::Abs(SteerInput) > 0.05f);
}

void ABikePawn::ResetFromLowside()
{
    CrashState = ECrashState::Resetting;
    ApplyResetStateCleanup();
    if (UWorld* World = GetWorld())
    {
        // C7: reset upright on nearest clear road point facing along the road.
        if (AGhatRoadActor* Road = Cast<AGhatRoadActor>(UGameplayStatics::GetActorOfClass(World, AGhatRoadActor::StaticClass())))
        {
            const FTransform T = Road->GetClosestRoadTransform(GetActorLocation());
            SetActorLocationAndRotation(T.GetLocation(), T.GetRotation().Rotator(), false, nullptr, ETeleportType::TeleportPhysics);
            return;
        }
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
    if (bCrashReplayActive)
    {
        SkipCrashReplay();
        return;
    }
    ApplyResetStateCleanup();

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

    const float SafeDt = FMath::Clamp(DeltaTime, 0.0f, 0.05f);

    // C21: run skippable crash replay BEFORE StepPhysics so live physics never fights replay teleports.
    if (bCrashReplayActive && !bGarageMode && !bPaused)
    {
        ReplayPlayAccum += SafeDt;
        while (ReplayPlayAccum >= (1.0f / 15.0f))
        {
            ReplayPlayAccum -= (1.0f / 15.0f);
            ++ReplayPlayIdx;
            if (ReplayPlayIdx >= ReplayBuf.Num())
            {
                SkipCrashReplay();
                return;
            }
        }
        if (ReplayBuf.IsValidIndex(ReplayPlayIdx))
        {
            const FReplaySample& S = ReplayBuf[ReplayPlayIdx];
            SetActorLocationAndRotation(S.Loc, S.Rot, false, nullptr, ETeleportType::TeleportPhysics);
        }
        if (bRiderRagdollActive)
        {
            ResetRiderRagdoll();
        }
        SetRiderVisibilitySynced(true);
        UpdateVfxPool(SafeDt);
        return;
    }

    if (PhotoSavedToastTimer > 0.0f)
    {
        PhotoSavedToastTimer = FMath::Max(0.0f, PhotoSavedToastTimer - SafeDt);
    }

    // Photo Mode freezes physics while keeping smooth free orbit, zoom & subtle cinematic DoF active.
    if (!bPhotoMode)
    {
        // Smooth substepping (<= 1/120 s per substep): eliminates 140 FPS vs 120 Hz beat-frequency jitter while keeping 30/60/120 FPS determinism (F5, C10).
        constexpr float MaxSubDt = 1.0f / 120.0f;
        const int32 SubSteps = FMath::Max(1, FMath::CeilToInt(SafeDt / MaxSubDt));
        const float SubDt = SafeDt / static_cast<float>(SubSteps);
        for (int32 i = 0; i < SubSteps; ++i)
        {
            StepPhysics(SubDt);
        }
    }

    // Terrain-only chase camera clearance probe (#20), subtle lean (F8), FOV (F7), shake/vibration (F10, F17) & crash cam (C15).
    if (Camera && !bGarageMode)
    {
        const float BaseFov = bFirstPersonView ? 95.0f : 75.0f;
        const float SpeedFrac = FMath::Clamp(GetSpeedKmh() / 100.0f, 0.0f, 1.0f);
        const float TargetFov = bDynamicFovEnabled ? (BaseFov + SpeedFrac * 10.0f) : BaseFov;
        CurrentFovDeg = FMath::FInterpTo(CurrentFovDeg, TargetFov, SafeDt, 6.0f);
        Camera->SetFieldOfView(CurrentFovDeg);
    }
    else if (Camera && bGarageMode)
    {
        CurrentFovDeg = 75.0f;
        Camera->SetFieldOfView(90.0f);
    }

    // Always show rider in chase view (incl. during/after crashes from cockpit mode); hide only in Garage or live cockpit.
    const bool bShowRider = !bGarageMode && !(bFirstPersonView && CrashState == ECrashState::Riding);
    SetRiderVisibilitySynced(bShowRider);
    UpdateRiggedRiderPose(SafeDt);

    // Optional automated live-world verification pass (-VerifyRiderShots) capturing IK, bars, seats, stop, lean & C14 ragdoll.
    if (FParse::Param(FCommandLine::Get(), TEXT("VerifyRiderShots")) && GetWorld() && ActiveSpec)
    {
        static int32 FrameNum = 0;
        static int32 StepIdx = 0;
        static FString OutDir = TEXT("C:/Users/supar/.gemini/antigravity/brain/4ece200c-ba2b-463f-9fd7-118bff887106");
        ++FrameNum;
        if (FrameNum == 1)
        {
            bGarageMode = false;
            bMonsoonEnabled = false;
            ApplyInputMode();
            if (ADirectionalLight* Sun = GetWorld()->SpawnActor<ADirectionalLight>(FVector(0, 0, 500), FRotator(-32, -135, 0)))
            {
                if (UDirectionalLightComponent* LC = Cast<UDirectionalLightComponent>(Sun->GetComponentByClass(UDirectionalLightComponent::StaticClass())))
                {
                    LC->SetIntensity(4.5f);
                }
            }
        }
        auto EquipById = [&](const TCHAR* Id)
        {
            for (UBikePartData* P : ActiveSpec->AvailableParts)
            {
                if (P && P->PartId == FName(Id)) { EquipPart(P); break; }
            }
        };
        auto SetCam = [&](float Pitch, float Yaw, float Dist)
        {
            if (APlayerController* PC = Cast<APlayerController>(GetController()))
            {
                PC->SetControlRotation(FRotator(Pitch, Yaw, 0.0f));
            }
            if (SpringArm)
            {
                SpringArm->TargetArmLength = Dist;
                SpringArm->SocketOffset = FVector(0.0f, 0.0f, 88.0f);
            }
        };
        struct FShot { const TCHAR* Name; const TCHAR* Bar; const TCHAR* Seat; float SpeedMps; float LeanDeg; float Pitch; float Yaw; float Dist; bool bCrash; };
        static const FShot Shots[] = {
            { TEXT("rider_hb_stock_side.png"),       TEXT("hb_stock_touring"), TEXT("seat_stock_split"),   10.0f,  0.0f, -8.0f,  -90.0f, 290.0f, false },
            { TEXT("rider_hb_stock_front.png"),      TEXT("hb_stock_touring"), TEXT("seat_stock_split"),   10.0f,  0.0f, -10.0f, 165.0f, 285.0f, false },
            { TEXT("rider_hb_stock_rear.png"),       TEXT("hb_stock_touring"), TEXT("seat_stock_split"),   10.0f,  0.0f, -10.0f,  15.0f, 285.0f, false },
            { TEXT("rider_hb_ape_side.png"),         TEXT("hb_ape_hanger_10"), TEXT("seat_stock_split"),   10.0f,  0.0f, -8.0f,  -90.0f, 290.0f, false },
            { TEXT("rider_hb_ape_front.png"),        TEXT("hb_ape_hanger_10"), TEXT("seat_stock_split"),   10.0f,  0.0f, -10.0f, 165.0f, 285.0f, false },
            { TEXT("rider_hb_ape_rear.png"),         TEXT("hb_ape_hanger_10"), TEXT("seat_stock_split"),   10.0f,  0.0f, -10.0f,  15.0f, 285.0f, false },
            { TEXT("rider_hb_cafe_side.png"),        TEXT("hb_cafe_clipon"),   TEXT("seat_stock_split"),   10.0f,  0.0f, -8.0f,  -90.0f, 290.0f, false },
            { TEXT("rider_hb_cafe_front.png"),       TEXT("hb_cafe_clipon"),   TEXT("seat_stock_split"),   10.0f,  0.0f, -10.0f, 165.0f, 285.0f, false },
            { TEXT("rider_hb_cafe_rear.png"),        TEXT("hb_cafe_clipon"),   TEXT("seat_stock_split"),   10.0f,  0.0f, -10.0f,  15.0f, 285.0f, false },
            { TEXT("rider_seat_touring_side.png"),   TEXT("hb_stock_touring"), TEXT("seat_touring_tan"),   10.0f,  0.0f, -8.0f,  -90.0f, 290.0f, false },
            { TEXT("rider_seat_bobber_side.png"),    TEXT("hb_stock_touring"), TEXT("seat_single_bobber"), 10.0f,  0.0f, -8.0f,  -90.0f, 290.0f, false },
            { TEXT("rider_stop_footdown_front.png"), TEXT("hb_stock_touring"), TEXT("seat_stock_split"),    0.0f,  0.0f, -10.0f, 155.0f, 280.0f, false },
            { TEXT("rider_corner_lean_rear.png"),    TEXT("hb_stock_touring"), TEXT("seat_stock_split"),   18.0f, 22.0f, -10.0f,  15.0f, 285.0f, false },
            { TEXT("rider_crash_ragdoll_side.png"),  TEXT("hb_stock_touring"), TEXT("seat_stock_split"),   15.0f,  0.0f, -14.0f, -85.0f, 430.0f, true  },
        };
        constexpr int32 NumShots = UE_ARRAY_COUNT(Shots);
        const int32 BaseFrame = 45 + StepIdx * 14;
        if (StepIdx < NumShots)
        {
            const FShot& S = Shots[StepIdx];
            if (FrameNum == BaseFrame)
            {
                if (!S.bCrash)
                {
                    if (CrashState != ECrashState::Riding) { ApplyResetStateCleanup(); }
                    EquipById(S.Bar);
                    EquipById(S.Seat);
                    CurrentSpeedMps = S.SpeedMps;
                    CurrentLeanDeg = S.LeanDeg;
                    VisualSteerYawDeg = S.LeanDeg * 0.35f;
                    RiderFootDownAlpha = (S.SpeedMps < 0.8f) ? 1.0f : 0.0f;
                    SetCam(S.Pitch, S.Yaw, S.Dist);
                }
                else
                {
                    SetCam(S.Pitch, S.Yaw, S.Dist);
                    SimulateHeadOnImpactForTest(55.0f);
                }
            }
            const int32 WaitFrames = S.bCrash ? 12 : 8;
            if (FrameNum == BaseFrame + WaitFrames)
            {
                const FString FullPath = OutDir / S.Name;
                FScreenshotRequest::RequestScreenshot(FullPath, false, false);
                UE_LOG(LogTemp, Log, TEXT("VERIFY_RIDER_SHOT: %s ragdoll=%d footDown=%.2f speed=%.1f"),
                    S.Name, bRiderRagdollActive ? 1 : 0, RiderFootDownAlpha, GetSpeedKmh());
                ++StepIdx;
            }
        }
        else if (FrameNum >= BaseFrame + 16)
        {
            UE_LOG(LogTemp, Log, TEXT("VERIFY_RIDER_SHOTS_DONE"));
            FPlatformMisc::RequestExit(false);
        }
    }

    if (SpringArm && !bGarageMode)
    {
        // F10: subtle idle vibration fades smoothly above idle RPM.
        float VibOffsetZ = 0.0f;
        if (bVibrationEnabled && !bEngineStalled && CrashState == ECrashState::Riding)
        {
            const float IdleFrac = 1.0f - FMath::Clamp((EngineRpm - 1050.0f) / 1800.0f, 0.0f, 1.0f);
            IdleVibPhase += SafeDt * 42.0f;
            VibOffsetZ = FMath::Sin(IdleVibPhase) * 0.45f * IdleFrac;
        }
        // F17: gentle camera shake for wobble, bumps, grip warning & peg scrape.
        float ShakeX = 0.0f, ShakeZ = 0.0f;
        ShakeAmp = FMath::FInterpTo(ShakeAmp, 0.0f, SafeDt, 4.5f);
        const float ActiveShake = bCameraShakeEnabled ? FMath::Max(ShakeAmp, (IsGripWarningActive() || bPegScrapeActive) ? 0.14f : 0.0f) : 0.0f;
        if (ActiveShake > 0.01f)
        {
            ShakeX = FMath::Sin(IdleVibPhase * 2.1f) * ActiveShake * 2.2f;
            ShakeZ = FMath::Cos(IdleVibPhase * 1.7f) * ActiveShake * 2.2f;
        }

        if (bFirstPersonView && CrashState == ECrashState::Riding)
        {
            const float TargetRoll = bCameraLeanEnabled ? FMath::Clamp(CurrentLeanDeg * 0.22f, -9.0f, 9.0f) : 0.0f;
            CurrentCamLeanDeg = FMath::FInterpTo(CurrentCamLeanDeg, TargetRoll, SafeDt, 8.0f);
            const float TargetPitch = FMath::Clamp(CurrentPitchDeg * 0.50f + FpLookPitchOffset - 12.0f, -45.0f, 18.0f);
            const float TargetYaw = GetActorRotation().Yaw + FpLookYawOffset;
            SpringArm->bUsePawnControlRotation = false;
            SpringArm->bEnableCameraLag = false;
            SpringArm->bInheritRoll = false;
            SpringArm->TargetArmLength = 0.0f;
            SpringArm->SocketOffset = FVector::ZeroVector;
            if (Camera) { Camera->SetRelativeRotation(FRotator::ZeroRotator); }
            SpringArm->SetRelativeLocation(FVector(-26.0f, ShakeX * 0.35f, 136.0f + VibOffsetZ * 0.5f + ShakeZ * 0.35f));
            SpringArm->SetWorldRotation(FRotator(TargetPitch, TargetYaw, CurrentCamLeanDeg));
        }
        else if (GetWorld())
        {
            // C15: during crash, pull chase camera out & slightly higher so it follows without clipping geometry.
            const bool bCrashing = (CrashState != ECrashState::Riding);
            const float DesiredArm = bCrashing ? FMath::Max(UserTargetArmLength, 440.0f) : UserTargetArmLength;
            SpringArm->bUsePawnControlRotation = true;
            SpringArm->bEnableCameraLag = true;
            SpringArm->bInheritRoll = false;
            SpringArm->CameraLagSpeed = 18.0f;
            SpringArm->CameraLagMaxDistance = 12.0f;
            SpringArm->SetRelativeLocation(FVector::ZeroVector);
            const FVector BaseSock = FVector(0.0f, ShakeX, (bCrashing ? 115.0f : 72.0f) + VibOffsetZ + ShakeZ);
            SpringArm->SocketOffset = FMath::VInterpTo(SpringArm->SocketOffset, BaseSock, SafeDt, 8.0f);

            const float TargetCamLean = (bCameraLeanEnabled && !bCrashing && !bPhotoMode) ? FMath::Clamp(CurrentLeanDeg * 0.25f, -10.0f, 10.0f) : 0.0f;
            const float TargetYawLead = (!bCrashing && !bPhotoMode && !bGarageMode) ? FMath::Clamp(CurrentLeanDeg * 0.22f, -6.5f, 6.5f) : 0.0f;
            CurrentCamLeanDeg = FMath::FInterpTo(CurrentCamLeanDeg, TargetCamLean, SafeDt, 7.0f);
            CurrentCamYawLeadDeg = FMath::FInterpTo(CurrentCamYawLeadDeg, TargetYawLead, SafeDt, 5.5f);
            // Apply subtle camera lean & hairpin look-ahead yaw on Camera so SpringArm never fights bUsePawnControlRotation (F5, F8).
            if (Camera)
            {
                Camera->SetRelativeRotation(FRotator(0.0f, CurrentCamYawLeadDeg, CurrentCamLeanDeg));
            }
            const FVector Pivot = SpringArm->GetComponentLocation() + SpringArm->SocketOffset;
            const FVector CamDir = -SpringArm->GetTargetRotation().Vector();
            const FVector Desired = Pivot + CamDir * DesiredArm;
            FHitResult CamHit;
            FCollisionQueryParams CamParams(SCENE_QUERY_STAT(ChaseCamTerrain), false, this);
            float TargetLen = DesiredArm;
            if (GetWorld()->LineTraceSingleByChannel(CamHit, Pivot, Desired, ECC_Visibility, CamParams))
            {
                TargetLen = FMath::Clamp(CamHit.Distance - 25.0f, 130.0f, DesiredArm);
            }
            SpringArm->TargetArmLength = FMath::FInterpTo(SpringArm->TargetArmLength, TargetLen, SafeDt, 12.0f);
        }
    }

    // Smooth time-of-day & monsoon atmosphere transitions (#53).
    if (GetWorld() && GetWorld()->GetMapName().Contains(TEXT("WesternGhats")))
    {
        ApplyAtmosphere(FMath::Clamp(SafeDt * 1.4f, 0.0f, 1.0f));
    }

    // G16/C17 zero-asset VFX particle pool update
    UpdateVfxPool(SafeDt);
    // A5/A6 layered RPM/throttle/surface/ambience audio mixer
    UpdateLayeredAudio(SafeDt);
    // #41 low-cost rear-view mirror capture every 3rd frame only when enabled
    if (MirrorCapture && MirrorRenderTarget && bMirrorEnabled && !bGarageMode)
    {
        if ((++MirrorFrameCounter % 3) == 0)
        {
            MirrorCapture->CaptureScene();
        }
    }

    // C21 ring-buffer replay record (15 Hz = 45 samples = 3.0 s)
    if (!bGarageMode && !bPaused && !bCrashReplayActive &&
        (CrashState == ECrashState::Riding || CrashState == ECrashState::Falling || CrashState == ECrashState::Sliding))
    {
        ReplaySampleAccum += SafeDt;
        if (ReplaySampleAccum >= (1.0f / 15.0f))
        {
            ReplaySampleAccum = 0.0f;
            ReplayBuf.Add({GetActorLocation(), GetActorRotation(), CurrentSpeedMps});
            if (ReplayBuf.Num() > 45)
            {
                ReplayBuf.RemoveAt(0);
            }
        }
    }

    // #74 Timed ghat checkpoint progression (s = 100, 200, 300, 400 m), #75 mission & #80 tutorial auto-dismiss.
    if (MissionBannerTimer > 0.0f) { MissionBannerTimer = FMath::Max(0.0f, MissionBannerTimer - SafeDt); }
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
                // #75 Chai & Mail Run mission legs: 0=Tapri(172m), 1=Village(380m), 2=Summit(450m)
                if (bMissionActive)
                {
                    MissionElapsedSec += SafeDt;
                    static const float LegM[3] = {172.0f, 380.0f, 450.0f};
                    if (MissionLeg < 3 && DistM >= LegM[MissionLeg])
                    {
                        ++MissionLeg;
                        if (MissionLeg >= 3)
                        {
                            bMissionActive = false;
                            MissionBannerTimer = 4.0f;
                            if (BestMissionTimeSec <= 0.0f || MissionElapsedSec < BestMissionTimeSec)
                            {
                                BestMissionTimeSec = MissionElapsedSec;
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

    // C8: after reset, ignore held throttle/brake/steer inputs until released.
    if (bRequireInputReleaseAfterReset)
    {
        if (FMath::Abs(ThrottleInput) < 0.05f && FMath::Abs(SteerInput) < 0.05f && !bFrontBraking)
        {
            bRequireInputReleaseAfterReset = false;
        }
    }
    const float EffThrottleIn = bRequireInputReleaseAfterReset ? 0.0f : ThrottleInput;
    const float EffSteerIn = bRequireInputReleaseAfterReset ? 0.0f : SteerInput;
    const bool EffFrontBraking = bRequireInputReleaseAfterReset ? false : bFrontBraking;

    // F1/F3: ramp input smoothly from next fixed step; SteerAssist scales upright self-centering speed.
    RampedThrottle = FMath::FInterpConstantTo(RampedThrottle, EffThrottleIn, Dt, 1.0f / FMath::Max(0.05f, ThrottleRampTimeSec));
    const float TargetSteer = FMath::Clamp(EffSteerIn * SteerSensitivity, -1.0f, 1.0f);
    const float SteerRateMult = FMath::Abs(EffSteerIn) < 0.05f ? SteerAssist : 1.0f;
    RampedSteer = FMath::FInterpConstantTo(RampedSteer, TargetSteer, Dt, (1.0f / FMath::Max(0.05f, SteerRampTimeSec)) * SteerRateMult);

    // F20: brief countersteer pulse on initial turn-in above 20 km/h.
    const float CurSteerDir = FMath::Abs(EffSteerIn) > 0.25f ? FMath::Sign(EffSteerIn) : 0.0f;
    if (CurSteerDir != 0.0f && CurSteerDir != PrevSteerDir && FMath::Abs(CurrentSpeedMps) > 5.5f && CrashState == ECrashState::Riding)
    {
        CountersteerTimer = 0.18f;
        CountersteerSign = -CurSteerDir;
    }
    PrevSteerDir = CurSteerDir;
    if (CountersteerTimer > 0.0f) { CountersteerTimer = FMath::Max(0.0f, CountersteerTimer - Dt); }

    // F9: brief gear-change torque cut & pitch dip.
    if (GearCutTimer > 0.0f) { GearCutTimer = FMath::Max(0.0f, GearCutTimer - Dt); }
    ShiftPitchDipDeg = FMath::FInterpTo(ShiftPitchDipDeg, 0.0f, Dt, 12.0f);

    // C23: recoverable wobble disturbance (decays 2x faster when easing off throttle/steer).
    float WobbleSteerBiasDeg = 0.0f;
    if (WobbleTimer > 0.0f && CrashState == ECrashState::Riding)
    {
        const bool bEasingOff = (FMath::Max(0.0f, EffThrottleIn) < 0.15f && FMath::Abs(EffSteerIn) < 0.20f);
        WobbleTimer = FMath::Max(0.0f, WobbleTimer - Dt * (bEasingOff ? 2.2f : 0.85f));
        WobblePhase += Dt * 19.0f;
        WobbleSteerBiasDeg = FMath::Sin(WobblePhase) * WobbleAmpDeg * FMath::Clamp(WobbleTimer / 1.6f, 0.0f, 1.0f);
    }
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
    if (!bGrounded)
    {
        AirborneTimeSec += Dt;
    }
    // C22: require real airtime (>=0.25s) so 1-frame speedbreaker/crest flickers never trigger false hard-landing crashes.
    if (bWasAirborne && bGrounded && AirborneTimeSec >= 0.25f && VerticalVelMps < -3.0f && !bGarageMode && CrashState == ECrashState::Riding)
    {
        const float LandKmh = FMath::Abs(VerticalVelMps) * 3.6f;
        LastImpactKmh = LandKmh;
        if (LandKmh > 25.0f)
        {
            EnterCrashState(FMath::Abs(CurrentLeanDeg) > 2.0f ? FMath::Sign(CurrentLeanDeg) : 1.0f, LandKmh, HorizForward);
        }
        else if (LandKmh >= 10.0f)
        {
            WobbleTimer = 1.4f;
            WobbleAmpDeg = 6.5f;
            BumpFlashTimer = 1.1f;
            ShakeAmp = FMath::Max(ShakeAmp, 0.50f);
        }
        else if (LandKmh >= 4.0f)
        {
            BumpFlashTimer = 0.6f;
            ShakeAmp = FMath::Max(ShakeAmp, 0.16f);
        }
    }
    if (bGrounded)
    {
        AirborneTimeSec = 0.0f;
    }
    bWasAirborne = !bGrounded;

    float SlopePitchDeg = CurrentPitchDeg;
    if (bFrontHit && bRearHit)
    {
        const float RawSlopeDeg = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(FrontZ - RearZ, WheelbaseM * 100.0f)), -32.0f, 32.0f);
        // Slew-limit sudden curb/drop steps (>35 cm delta) so crossing an edge never snaps into a 30 deg wheelie.
        SlopePitchDeg = FMath::Abs(FrontZ - RearZ) > 35.0f
            ? FMath::FInterpConstantTo(CurrentPitchDeg, RawSlopeDeg, Dt, 28.0f)
            : RawSlopeDeg;
        // Keep chassis centered at exact road midpoint; wheel Z offsets below cancel chassis pitch so both tyres stay planted.
        const float TargetGroundZ = 0.5f * (FrontZ + RearZ) + GroundClearanceCm;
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
    // C9: prevent any crash from throwing bike > 3 m above launch surface.
    if (CrashState != ECrashState::Riding && bHasSlideGroundZ)
    {
        Location.Z = FMath::Min(Location.Z, CrashLaunchGroundZ + 300.0f);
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
    else if (CrashState != ECrashState::Riding)
    {
        // C24/C6/C7/C9: single crash state machine (Falling -> Sliding -> AtRest -> Resetting -> Riding).
        CrashTimer += Dt;
        bPegScrapeActive = false;
        FrontBrakeForce = 0.0f;
        RearBrakeForce = 0.0f;
        EngineRpm = FMath::FInterpTo(EngineRpm, 0.0f, Dt, 5.0f);
        GripUsage = 1.0f;

        if (CrashState == ECrashState::Falling)
        {
            CurrentLeanDeg = FMath::FInterpTo(CurrentLeanDeg, LowsideSide * 78.0f, Dt, 8.5f);
            const float SlideDecel = ComputeSlideDecelMps2(CurrentSurface);
            CrashSlideSpeedMps = FMath::FInterpConstantTo(CrashSlideSpeedMps, 0.0f, Dt, SlideDecel * 0.65f);
            CurrentSpeedMps = CrashSlideSpeedMps;
            if (CrashTimer >= 0.35f)
            {
                CrashState = (CrashSlideSpeedMps > 0.15f) ? ECrashState::Sliding : ECrashState::AtRest;
            }
        }
        else if (CrashState == ECrashState::Sliding)
        {
            CurrentLeanDeg = FMath::FInterpTo(CurrentLeanDeg, LowsideSide * 78.0f, Dt, 10.0f);
            const float SlideDecel = ComputeSlideDecelMps2(CurrentSurface);
            CrashSlideSpeedMps = FMath::FInterpConstantTo(CrashSlideSpeedMps, 0.0f, Dt, SlideDecel);
            CurrentSpeedMps = CrashSlideSpeedMps;
            if (CrashSlideSpeedMps <= 0.15f || CrashTimer >= 4.8f)
            {
                CrashSlideSpeedMps = 0.0f;
                CurrentSpeedMps = 0.0f;
                CrashState = ECrashState::AtRest;
                AtRestTimer = 0.0f;
            }
        }
        else if (CrashState == ECrashState::AtRest)
        {
            CurrentSpeedMps = 0.0f;
            CrashSlideSpeedMps = 0.0f;
            CurrentLeanDeg = LowsideSide * 78.0f;
            AtRestTimer += Dt;
            // C21: play skippable replay once after coming to rest if enough frames exist.
            if (AtRestTimer >= 0.6f && !bReplayPlayedThisCrash && ReplayBuf.Num() >= 15)
            {
                bReplayPlayedThisCrash = true;
                bCrashReplayActive = true;
                ReplayPlayIdx = 0;
                ReplayPlayAccum = 0.0f;
                return;
            }
            // C7: auto-reset after rest within 2.2..6.0 s window.
            if ((CrashTimer >= 2.2f && AtRestTimer >= 1.2f) || CrashTimer >= 6.0f)
            {
                ResetFromLowside();
            }
        }
    }
    else
    {
        // Separate Front (Space) and Rear (S while moving) brake levers with progressive ramp.
        const bool bRearBrakeInput = (RampedThrottle < -0.05f && CurrentSpeedMps > 0.8f);
        const bool bWalkBackInput = (RampedThrottle < -0.05f && CurrentSpeedMps <= 0.8f && !EffFrontBraking);
        const float PosThrottle = FMath::Max(0.0f, RampedThrottle);

        FrontBrakeForce = FMath::FInterpConstantTo(FrontBrakeForce, EffFrontBraking ? 1.0f : 0.0f, Dt, EffFrontBraking ? 3.8f : 7.0f);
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

        // Drive & engine braking force at rear tire scaled by clutch biting point (#12) & shift torque cut (F9).
        float DriveForceN = 0.0f;
        if (bGrounded && !bEngineStalled && GearCutTimer <= 0.0f && ClutchTorqueFrac > 0.0f && CurrentGear > 0 && TotalRatio > 0.0f)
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
            // F22: when stopped on a slope (<18 deg), brake or rider's foot holds the bike without creeping.
            if (bGrounded && PosThrottle < 0.05f && FMath::Abs(SlopePitchDeg) < 18.0f && FMath::Abs(CurrentSpeedMps) < 0.25f)
            {
                CurrentSpeedMps = 0.0f;
            }
            CurrentSpeedMps = FMath::Clamp(CurrentSpeedMps, -1.8f, 41.7f);
            LongAccelMps2 = (Dt > KINDA_SMALL_NUMBER) ? FMath::FInterpTo(LongAccelMps2, (CurrentSpeedMps - PrevSpeed) / Dt, Dt, 10.0f) : 0.0f;
        }

        // Lean-based steering; handlebar leverage & mass govern roll rate.
        float BarLeverage = 1.0f;
        const FName BarId = GetEquippedPartId(EBikePartSlot::Handlebar);
        if (BarId == TEXT("hb_ape_hanger_10")) { BarLeverage = 0.80f; }
        else if (BarId == TEXT("hb_cafe_clipon")) { BarLeverage = 1.20f; }

        const float SpeedAbs = FMath::Abs(CurrentSpeedMps);
        const float RollSpeed = 4.6f * MassScale * BarLeverage * (FMath::Abs(EffSteerIn) < 0.05f ? SteerAssist : 1.0f);
        const float TargetLeanDeg = SpeedAbs > 1.2f ? RampedSteer * 36.0f * FMath::Clamp(SpeedAbs / 8.0f, 0.25f, 1.0f) : 0.0f;
        CurrentLeanDeg = FMath::FInterpTo(CurrentLeanDeg, TargetLeanDeg, Dt, RollSpeed);
        // F21: footpeg scrape warning near lean limit.
        bPegScrapeActive = (bGrounded && SpeedAbs > 4.0f && FMath::Abs(CurrentLeanDeg) >= 35.0f);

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

        if (GripUsage > 1.30f && SpeedAbs > 6.5f)
        {
            GripOverLimitTimer += Dt;
            if (GripOverLimitTimer > 0.40f)
            {
                EnterCrashState(FMath::Abs(CurrentLeanDeg) > 2.0f ? FMath::Sign(CurrentLeanDeg) : 1.0f, SpeedAbs * 3.6f, HorizForward);
            }
        }
        else
        {
            GripOverLimitTimer = FMath::Max(0.0f, GripOverLimitTimer - Dt * 2.5f);
        }

        // C12: hard front braking at large lean can tuck the front even with ABS ON (not cornering ABS); grace timer prevents unfair instant keyboard falls.
        const float TuckLean = bAbsEnabled ? 34.0f : 27.0f;
        const float TuckBrake = bAbsEnabled ? 0.85f : 0.65f;
        const float TuckMinSpeed = bAbsEnabled ? 7.8f : 6.9f;
        if (bGrounded && SpeedAbs > TuckMinSpeed && FMath::Abs(CurrentLeanDeg) >= TuckLean && FrontBrakeForce >= TuckBrake)
        {
            TuckGraceTimer += Dt;
            ShakeAmp = FMath::Max(ShakeAmp, 0.22f);
            if (TuckGraceTimer >= (bAbsEnabled ? 0.40f : 0.28f))
            {
                EnterCrashState(FMath::Sign(CurrentLeanDeg), SpeedAbs * 3.6f, HorizForward);
            }
        }
        else
        {
            TuckGraceTimer = FMath::Max(0.0f, TuckGraceTimer - Dt * 3.0f);
        }

        // C13: upright ABS OFF locked front falls unless released quickly; locked rear skids stay controllable.
        if (bGrounded && !bAbsEnabled && SpeedAbs > 6.0f && FrontBrakeForce >= 0.90f && FMath::Abs(CurrentLeanDeg) < 22.0f)
        {
            FrontLockTimer += Dt;
            if (FrontLockTimer >= 0.75f)
            {
                EnterCrashState(1.0f, SpeedAbs * 3.6f, HorizForward);
            }
        }
        else
        {
            FrontLockTimer = FMath::Max(0.0f, FrontLockTimer - Dt * 3.0f);
        }

        const bool bRearLocked = (bGrounded && !bAbsEnabled && SpeedAbs > 4.0f && RearBrakeForce >= 0.90f && FrontBrakeForce < 0.2f);
        if (bRearLocked)
        {
            const float SlideSign = FMath::Abs(CurrentLeanDeg) > 1.0f ? FMath::Sign(CurrentLeanDeg) : 1.0f;
            RearSlipDeg = FMath::Clamp(RearSlipDeg + SlideSign * 18.0f * Dt, -32.0f, 32.0f);
            WobbleTimer = FMath::Max(WobbleTimer, 0.25f);
            WobbleAmpDeg = 3.5f;
        }
        else
        {
            // C11: releasing a locked rear brake while far out of line (>24 deg) highsides opposite side; small slides recover.
            if (bRearWasLocked && FMath::Abs(RearSlipDeg) > 24.0f)
            {
                EnterCrashState(-FMath::Sign(RearSlipDeg), SpeedAbs * 3.6f, HorizForward);
                RearSlipDeg = 0.0f;
            }
            else
            {
                RearSlipDeg = FMath::FInterpTo(RearSlipDeg, 0.0f, Dt, 5.0f);
            }
        }
        bRearWasLocked = bRearLocked;
    }

    // Suspension pitch clamped to factory 130 mm front fork / 90 mm rear shock travel limits (+/-1.5 deg visual cap).
    // Nose-dive on braking: RearTravelM < FrontTravelM gives negative Pitch (front drops, rear rises).
    const float FrontTravelM = FMath::Clamp(-LongAccelMps2 * 0.0085f, -0.065f, 0.065f);
    const float RearTravelM = FMath::Clamp(LongAccelMps2 * 0.0060f, -0.045f, 0.045f);
    LastFrontTravelM = FrontTravelM;
    LastRearTravelM = RearTravelM;
    const float JudderPitch = DownshiftJudderTimer > 0.0f ? FMath::Sin(DownshiftJudderTimer * 60.0f) * 0.55f : 0.0f;
    const float SuspensionPitch = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(RearTravelM - FrontTravelM, WheelbaseM)), -1.5f, 1.5f);
    CurrentPitchDeg = FMath::FInterpTo(CurrentPitchDeg, SlopePitchDeg + SuspensionPitch + JudderPitch + ShiftPitchDipDeg, Dt, 9.0f);

    // Follow road slope along forward vector & ignore walkable floor normals (Normal.Z > 0.65) so uphill tarmac never snags or triggers false bumps.
    SetActorLocation(Location, true);
    const FVector MoveDir = (CrashState == ECrashState::Falling || CrashState == ECrashState::Sliding) ? SlideDir : HorizForward;
    const FVector SlopeDir = (bGrounded && CrashState == ECrashState::Riding)
        ? (HorizForward + FVector(0.0f, 0.0f, FMath::Tan(SlopeRad))).GetSafeNormal()
        : MoveDir;
    const FVector MoveDelta = SlopeDir * CurrentSpeedMps * 100.0f * Dt;
    if (!MoveDelta.IsNearlyZero())
    {
        const int32 SubSteps = FMath::Max(1, FMath::CeilToInt(MoveDelta.Size() / 25.0f));
        const FVector StepDelta = MoveDelta / static_cast<float>(SubSteps);
        for (int32 s = 0; s < SubSteps; ++s)
        {
            FHitResult MoveHit;
            AddActorWorldOffset(StepDelta, true, &MoveHit);
            if (MoveHit.bBlockingHit)
            {
                const bool bIsWalkableFloor = (MoveHit.Normal.Z > 0.65f);
                if (!bIsWalkableFloor && CurrentSpeedMps > 0.0f)
                {
                    if (CrashState == ECrashState::Riding)
                    {
                        HandleImpact(CurrentSpeedMps * 3.6f, MoveDir, MoveHit.Normal);
                    }
                    else
                    {
                        const FVector Deflect = FVector::VectorPlaneProject(SlideDir, FVector(MoveHit.Normal.X, MoveHit.Normal.Y, 0.0f).GetSafeNormal()).GetSafeNormal();
                        if (!Deflect.IsNearlyZero()) { SlideDir = Deflect; }
                        CrashSlideSpeedMps *= 0.5f;
                        CurrentSpeedMps = CrashSlideSpeedMps;
                    }
                }
                const FVector Slide = FVector::VectorPlaneProject(StepDelta * (1.0f - MoveHit.Time), MoveHit.Normal);
                if (!Slide.IsNearlyZero())
                {
                    AddActorWorldOffset(Slide, true);
                }
                break;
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
    // Exact pitch compensation keeps BOTH tyres planted on the road during braking dive, squat, and shifts (F6, F19, #34).
    // Old code added raw LastFrontTravelM (+6.5 cm) / LastRearTravelM (-4.5 cm) on top of Pitch, floating the front tyre while braking.
    const float PitchCompCm = bGarageMode ? 0.0f : 69.5f * FMath::Sin(FMath::DegreesToRadians(CurrentPitchDeg - SlopePitchDeg));
    if (UStaticMeshComponent* FW = EquippedPartMeshes.FindRef(EBikePartSlot::FrontWheel))
    {
        FW->SetRelativeRotation(FRotator(-FrontWheelAngleDeg, 0.0f, 0.0f));
        const FVector BaseOff = (SteeringPivot && BaseBikeMesh && BaseBikeMesh->DoesSocketExist(TEXT("socket_front_wheel")))
            ? (BaseBikeMesh->GetSocketTransform(TEXT("socket_front_wheel"), RTS_Component).GetLocation() - SteeringPivot->GetRelativeLocation())
            : FVector(30.5f, 0.0f, -56.0f);
        FW->SetRelativeLocation(BaseOff + FVector(0.0f, 0.0f, FMath::Clamp(-PitchCompCm, -6.5f, 6.5f)));
    }
    if (UStaticMeshComponent* RW = EquippedPartMeshes.FindRef(EBikePartSlot::RearWheel))
    {
        RW->SetRelativeRotation(FRotator(-RearWheelAngleDeg, 0.0f, 0.0f));
        RW->SetRelativeLocation(FVector(0.0f, 0.0f, FMath::Clamp(PitchCompCm, -4.5f, 4.5f)));
    }
    // F20: visible handlebar angle larger at low speed (26 deg), tiny at speed (3.5 deg), plus brief countersteer pulse.
    const float SpeedKmhNow = FMath::Abs(CurrentSpeedMps) * 3.6f;
    const float MaxBarDeg = FMath::Lerp(26.0f, 3.5f, FMath::Clamp((SpeedKmhNow - 8.0f) / 48.0f, 0.0f, 1.0f));
    const float CounterDeg = CountersteerTimer > 0.0f ? CountersteerSign * 4.5f * (CountersteerTimer / 0.18f) : 0.0f;
    const float TargetBarYaw = (bGarageMode || CrashState != ECrashState::Riding) ? 0.0f : FMath::Clamp(RampedSteer * MaxBarDeg + CounterDeg + WobbleSteerBiasDeg, -30.0f, 30.0f);
    VisualSteerYawDeg = FMath::FInterpTo(VisualSteerYawDeg, TargetBarYaw, Dt, 10.0f);
    if (SteeringPivot)
    {
        SteeringPivot->SetRelativeRotation(FRotator(0.0f, VisualSteerYawDeg, 0.0f));
    }
    if (RiderMesh && RiderMesh->IsVisible())
    {
        // Subtle body-english lean into corners relative to chassis roll (fallback static rider only).
        RiderMesh->SetRelativeRotation(FRotator(0.0f, 0.0f, CrashState != ECrashState::Riding ? 0.0f : CurrentLeanDeg * 0.14f));
    }

    // ExhaustAudio pitch/volume is driven by UpdateLayeredAudio() in Tick() (single source of truth, +-20% clamp).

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
    // G17: bike dirt & wetness buildup (clears in Garage) + G16/C17 rear spray & contact sparks.
    if (!bGarageMode && bGrounded)
    {
        const float Spd = FMath::Abs(CurrentSpeedMps);
        if ((CurrentSurface == ERoadSurface::Gravel || CurrentSurface == ERoadSurface::Grass) && Spd > 1.5f)
        {
            BikeDirt = FMath::Clamp(BikeDirt + Dt * 0.025f * FMath::Clamp(Spd / 12.0f, 0.2f, 1.5f), 0.0f, 1.0f);
        }
        if (bMonsoonEnabled)
        {
            BikeWetness = FMath::Clamp(BikeWetness + Dt * 0.04f, 0.0f, 1.0f);
        }
        else if (Spd > 3.0f)
        {
            BikeWetness = FMath::Max(0.0f, BikeWetness - Dt * 0.015f);
        }

        VfxSpawnAccum += Dt;
        const bool bSparking = (CrashState == ECrashState::Sliding && (CurrentSurface == ERoadSurface::Asphalt || CurrentSurface == ERoadSurface::WetAsphalt)) || bPegScrapeActive;
        const bool bDusty = (CurrentSurface == ERoadSurface::Gravel || CurrentSurface == ERoadSurface::Grass) && Spd > 3.0f;
        const bool bWetSpray = (bMonsoonEnabled || CurrentSurface == ERoadSurface::WetAsphalt) && Spd > 4.0f;
        if ((bSparking || bDusty || bWetSpray) && VfxSpawnAccum >= (bSparking ? 0.045f : 0.075f))
        {
            VfxSpawnAccum = 0.0f;
            const FVector Right = GetActorRightVector();
            const FVector RearPos = GetActorLocation() - HorizForward * 78.0f + FVector(0.0f, 0.0f, 12.0f);
            if (bSparking)
            {
                const FVector SidePos = GetActorLocation() + Right * (LowsideSide * 38.0f) + FVector(0.0f, 0.0f, 14.0f);
                SpawnVfxParticle(SidePos, -HorizForward * 240.0f + Right * FMath::FRandRange(-90.0f, 90.0f) + FVector(0.0f, 0.0f, FMath::FRandRange(60.0f, 160.0f)), 0.28f, 0.055f, FLinearColor(1.0f, 0.65f, 0.12f));
            }
            if (bDusty)
            {
                SpawnVfxParticle(RearPos, -HorizForward * (Spd * 35.0f) + Right * FMath::FRandRange(-45.0f, 45.0f) + FVector(0.0f, 0.0f, FMath::FRandRange(28.0f, 75.0f)), 0.55f, 0.22f, FLinearColor(0.55f, 0.36f, 0.20f));
            }
            else if (bWetSpray)
            {
                SpawnVfxParticle(RearPos, -HorizForward * (Spd * 40.0f) + Right * FMath::FRandRange(-35.0f, 35.0f) + FVector(0.0f, 0.0f, FMath::FRandRange(22.0f, 65.0f)), 0.42f, 0.18f, FLinearColor(0.75f, 0.85f, 0.96f));
            }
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
    if (bCrashReplayActive) { SkipCrashReplay(); return; }
    bFrontBraking = true;
}

void ABikePawn::StopBrake()
{
    bFrontBraking = false;
}

void ABikePawn::ShiftUp()
{
    if (!bGarageMode && CrashState == ECrashState::Riding && CurrentGear < 5)
    {
        ++CurrentGear;
        GearCutTimer = 0.11f;
        ShiftPitchDipDeg = -0.65f;
    }
}

void ABikePawn::ShiftDown()
{
    if (!bGarageMode && CrashState == ECrashState::Riding && CurrentGear > 0)
    {
        --CurrentGear;
        GearCutTimer = 0.09f;
        ShiftPitchDipDeg = -0.45f;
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
    UpdateRiggedRiderPose(0.0f);
}

bool ABikePawn::IsUsingRiggedRider() const
{
    return bUseRiggedRider && RiggedRiderMesh && RiggedRiderMesh->GetSkeletalMeshAsset() != nullptr;
}

void ABikePawn::SetRiderVisibilitySynced(bool bShow)
{
    const bool bUseRig = IsUsingRiggedRider();
    if (RiggedRiderMesh)
    {
        const bool bShowRig = bShow && bUseRig;
        if (RiggedRiderMesh->IsVisible() != bShowRig)
        {
            RiggedRiderMesh->SetVisibility(bShowRig);
        }
    }
    if (RiderMesh)
    {
        const bool bShowOld = bShow && !bUseRig;
        if (RiderMesh->IsVisible() != bShowOld)
        {
            RiderMesh->SetVisibility(bShowOld);
        }
    }
}

static FRiderPartOffsets ResolveActiveRiderOffsets(const UBikePartData* SeatPart, const UBikePartData* BarPart)
{
    FRiderPartOffsets Out;
    if (SeatPart)
    {
        if (SeatPart->RiderOffsets.bHasSeatHip) { Out.SeatHipOffset = SeatPart->RiderOffsets.SeatHipOffset; }
        if (SeatPart->RiderOffsets.bHasPegs)
        {
            Out.PegLeftOffset = SeatPart->RiderOffsets.PegLeftOffset;
            Out.PegRightOffset = SeatPart->RiderOffsets.PegRightOffset;
        }
    }
    if (BarPart)
    {
        if (BarPart->RiderOffsets.bHasGrips)
        {
            Out.GripLeftOffset = BarPart->RiderOffsets.GripLeftOffset;
            Out.GripRightOffset = BarPart->RiderOffsets.GripRightOffset;
        }
        if (BarPart->RiderOffsets.bHasTorsoLean) { Out.TorsoLeanForwardDeg = BarPart->RiderOffsets.TorsoLeanForwardDeg; }
    }
    return Out;
}

void ABikePawn::UpdateRiggedRiderPose(float Dt)
{
    const UBikePartData* SeatPart = EquippedParts.FindRef(EBikePartSlot::Seat);
    const UBikePartData* BarPart = EquippedParts.FindRef(EBikePartSlot::Handlebar);
    const FRiderPartOffsets Off = ResolveActiveRiderOffsets(SeatPart, BarPart);

    // B5: smooth left foot-down blend below 3 km/h (returns onto peg above 4 km/h).
    const float SpeedKmhNow = GetSpeedKmh();
    const float TargetFootDown = (!bGarageMode && CrashState == ECrashState::Riding && SpeedKmhNow < 3.0f)
        ? 1.0f
        : (SpeedKmhNow >= 4.0f ? 0.0f : RiderFootDownAlpha);
    if (Dt > 0.0f)
    {
        RiderFootDownAlpha = FMath::FInterpTo(RiderFootDownAlpha, TargetFootDown, Dt, 7.0f);
    }
    else
    {
        RiderFootDownAlpha = TargetFootDown;
    }

    if (!RiggedRiderMesh || bRiderRagdollActive)
    {
        return;
    }
    URiderAnimInstance* Anim = Cast<URiderAnimInstance>(RiggedRiderMesh->GetAnimInstance());
    if (!Anim)
    {
        return;
    }

    // Transform handlebar grip sockets live with SteeringPivot (#33) so hands follow steering identically!
    const FVector PivotLoc = SteeringPivot ? SteeringPivot->GetRelativeLocation() : FVector(39.0f, 0.0f, 90.0f);
    const FQuat SteerQuat = FRotator(0.0f, VisualSteerYawDeg, 0.0f).Quaternion();
    const FVector GripL = PivotLoc + SteerQuat.RotateVector(Off.GripLeftOffset - PivotLoc);
    const FVector GripR = PivotLoc + SteerQuat.RotateVector(Off.GripRightOffset - PivotLoc);

    // Trace ground below left foot (-Y) when stopping so boot rests flat on sloped roads without toe clipping (#2).
    FVector FootDownCS(Off.SeatHipOffset.X + 10.0f, -38.0f, 11.5f);
    if (UWorld* World = GetWorld())
    {
        const FTransform ActorXf = GetActorTransform();
        const FVector ProbeWorld = ActorXf.TransformPosition(FVector(Off.SeatHipOffset.X + 10.0f, -38.0f, 65.0f));
        FHitResult Hit;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(RiderFootTrace), false, this);
        if (World->LineTraceSingleByChannel(Hit, ProbeWorld, ProbeWorld - FVector(0, 0, 120), ECC_Visibility, Params))
        {
            const FVector HitLocal = ActorXf.InverseTransformPosition(Hit.ImpactPoint);
            FootDownCS.Z = FMath::Clamp(HitLocal.Z + 11.5f, 4.0f, 24.0f);
        }
    }

    const float BrakeTuck = (FrontBrakeForce > 0.1f ? FrontBrakeForce * 6.0f : 0.0f);
    const float SteerReach = FMath::Abs(VisualSteerYawDeg) * 0.16f;
    Anim->IkState.HipTargetCS = Off.SeatHipOffset;
    Anim->IkState.GripLeftCS = GripL;
    Anim->IkState.GripRightCS = GripR;
    Anim->IkState.PegLeftCS = Off.PegLeftOffset;
    Anim->IkState.PegRightCS = Off.PegRightOffset;
    Anim->IkState.LeftFootDownCS = FootDownCS;
    Anim->IkState.FootDownAlpha = RiderFootDownAlpha;
    Anim->IkState.TorsoPitchDeg = Off.TorsoLeanForwardDeg + BrakeTuck + SteerReach;
    Anim->IkState.TorsoYawDeg = FMath::Clamp(VisualSteerYawDeg * 0.34f, -12.0f, 12.0f);
    Anim->IkState.LeanRollDeg = (CrashState == ECrashState::Riding) ? CurrentLeanDeg : 0.0f;
    Anim->IkState.HeadYawDeg = (CrashState == ECrashState::Riding)
        ? FMath::Clamp(VisualSteerYawDeg * 0.45f + CurrentLeanDeg * 0.35f, -32.0f, 32.0f)
        : 0.0f;
    Anim->IkState.FingerCurlDeg = 68.0f;
}

void ABikePawn::TriggerRiderRagdoll(float ImpactKmh, const FVector& TravelDir)
{
    if (!IsUsingRiggedRider() || bGarageMode || bRiderRagdollActive)
    {
        return;
    }
    if (!RiggedRiderMesh->GetSkeletalMeshAsset()->GetPhysicsAsset())
    {
        return;
    }
    // B6 / C14: detach and simulate physics ragdoll with velocity impulse (non-graphic, zero injury/blood).
    RiggedRiderMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    RiggedRiderMesh->SetCollisionProfileName(TEXT("Ragdoll"));
    RiggedRiderMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    RiggedRiderMesh->SetSimulatePhysics(true);
    RiggedRiderMesh->WakeAllRigidBodies();
    const FVector FlatDir = TravelDir.IsNearlyZero() ? GetActorForwardVector() : TravelDir.GetSafeNormal();
    const FVector Impulse = FlatDir * FMath::Clamp(ImpactKmh * 16.0f, 320.0f, 1100.0f) + FVector(0.0f, 0.0f, 180.0f);
    RiggedRiderMesh->AddImpulse(Impulse, NAME_None, true);
    bRiderRagdollActive = true;
}

void ABikePawn::ResetRiderRagdoll()
{
    if (!RiggedRiderMesh)
    {
        return;
    }
    if (bRiderRagdollActive || RiggedRiderMesh->IsSimulatingPhysics())
    {
        RiggedRiderMesh->SetSimulatePhysics(false);
        RiggedRiderMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        RiggedRiderMesh->AttachToComponent(RootComponent, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
        RiggedRiderMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
        RiggedRiderMesh->SetAnimInstanceClass(URiderAnimInstance::StaticClass());
        if (!RiggedRiderMesh->GetAnimInstance())
        {
            RiggedRiderMesh->InitAnim(true);
        }
        bRiderRagdollActive = false;
    }
    UpdateRiggedRiderPose(0.0f);
}

FVector ABikePawn::GetRiderHipTargetForTest() const
{
    return ResolveActiveRiderOffsets(EquippedParts.FindRef(EBikePartSlot::Seat), EquippedParts.FindRef(EBikePartSlot::Handlebar)).SeatHipOffset;
}

FVector ABikePawn::GetRiderLeftGripForTest() const
{
    const FRiderPartOffsets Off = ResolveActiveRiderOffsets(EquippedParts.FindRef(EBikePartSlot::Seat), EquippedParts.FindRef(EBikePartSlot::Handlebar));
    const FVector PivotLoc = SteeringPivot ? SteeringPivot->GetRelativeLocation() : FVector(39.0f, 0.0f, 90.0f);
    return PivotLoc + FRotator(0.0f, VisualSteerYawDeg, 0.0f).Quaternion().RotateVector(Off.GripLeftOffset - PivotLoc);
}

FVector ABikePawn::GetRiderRightGripForTest() const
{
    const FRiderPartOffsets Off = ResolveActiveRiderOffsets(EquippedParts.FindRef(EBikePartSlot::Seat), EquippedParts.FindRef(EBikePartSlot::Handlebar));
    const FVector PivotLoc = SteeringPivot ? SteeringPivot->GetRelativeLocation() : FVector(39.0f, 0.0f, 90.0f);
    return PivotLoc + FRotator(0.0f, VisualSteerYawDeg, 0.0f).Quaternion().RotateVector(Off.GripRightOffset - PivotLoc);
}

void ABikePawn::ForceEvalRiderPoseForCapture()
{
    if (!RiggedRiderMesh || !RiggedRiderMesh->GetSkeletalMeshAsset())
    {
        return;
    }
    RiggedRiderMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    RiggedRiderMesh->SetAnimInstanceClass(URiderAnimInstance::StaticClass());
    RiggedRiderMesh->SetUpdateAnimationInEditor(true);
    RiggedRiderMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    RiggedRiderMesh->InitAnim(true);
    UpdateRiggedRiderPose(0.0f);
    // Explicitly drive proxy PreUpdate + Evaluate + FinalizeBoneTransform for deterministic offscreen captures.
    RiggedRiderMesh->TickAnimation(0.05f, false);
    RiggedRiderMesh->RefreshBoneTransforms(nullptr);
    RiggedRiderMesh->FinalizeBoneTransform();
    RiggedRiderMesh->MarkRenderTransformDirty();
    RiggedRiderMesh->MarkRenderDynamicDataDirty();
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
            GI->SteerAssist = SteerAssist;
            GI->bCameraShakeEnabled = bCameraShakeEnabled;
            GI->bCameraLeanEnabled = bCameraLeanEnabled;
            GI->bDynamicFovEnabled = bDynamicFovEnabled;
            GI->bVibrationEnabled = bVibrationEnabled;
            GI->bMirrorEnabled = bMirrorEnabled;
            GI->BestMissionTimeSec = BestMissionTimeSec;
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

void ABikePawn::AdjustSteerAssist(float Delta)
{
    SteerAssist = FMath::Clamp(SteerAssist + Delta, 0.5f, 2.0f);
    PersistSettings();
}

void ABikePawn::ToggleCameraShake()
{
    bCameraShakeEnabled = !bCameraShakeEnabled;
    PersistSettings();
}

void ABikePawn::ToggleCameraLean()
{
    bCameraLeanEnabled = !bCameraLeanEnabled;
    if (!bCameraLeanEnabled) { CurrentCamLeanDeg = 0.0f; }
    PersistSettings();
}

void ABikePawn::ToggleDynamicFov()
{
    bDynamicFovEnabled = !bDynamicFovEnabled;
    PersistSettings();
}

void ABikePawn::ToggleVibration()
{
    bVibrationEnabled = !bVibrationEnabled;
    PersistSettings();
}

void ABikePawn::ToggleMirror()
{
    bMirrorEnabled = !bMirrorEnabled;
    PersistSettings();
}

void ABikePawn::ToggleMission()
{
    if (bGarageMode)
    {
        return;
    }
    if (bMissionActive)
    {
        bMissionActive = false;
    }
    else
    {
        bMissionActive = true;
        MissionLeg = 0;
        MissionElapsedSec = 0.0f;
        MissionBannerTimer = 0.0f;
    }
}

FString ABikePawn::GetMissionObjectiveText() const
{
    if (!bMissionActive)
    {
        return MissionBannerTimer > 0.0f ? FString::Printf(TEXT("DELIVERY COMPLETE %.1fs!"), MissionElapsedSec) : TEXT("");
    }
    switch (MissionLeg)
    {
        case 0: return FString::Printf(TEXT("MISSION 1/3: Chai Tapri (172m) | %.1fs"), MissionElapsedSec);
        case 1: return FString::Printf(TEXT("MISSION 2/3: Ghat Village (380m) | %.1fs"), MissionElapsedSec);
        default: return FString::Printf(TEXT("MISSION 3/3: Summit View (450m) | %.1fs"), MissionElapsedSec);
    }
}

void ABikePawn::SkipCrashReplay()
{
    bCrashReplayActive = false;
    ResetFromLowside();
}

bool ABikePawn::RebindActionKey(FName ActionName, FKey NewKey)
{
    UInputSettings* IS = UInputSettings::GetInputSettings();
    if (!IS || !NewKey.IsValid())
    {
        return false;
    }
    const TArray<FInputActionKeyMapping>& All = IS->GetActionMappings();
    // #18: prevent duplicate key assignments across distinct actions.
    for (const FInputActionKeyMapping& M : All)
    {
        if (M.Key == NewKey && M.ActionName != ActionName && !NewKey.IsGamepadKey())
        {
            return false;
        }
    }
    TArray<FInputActionKeyMapping> Old;
    IS->GetActionMappingByName(ActionName, Old);
    for (const FInputActionKeyMapping& M : Old)
    {
        if (!M.Key.IsGamepadKey())
        {
            IS->RemoveActionMapping(M, false);
        }
    }
    IS->AddActionMapping(FInputActionKeyMapping(ActionName, NewKey), true);
    IS->SaveKeyMappings();
    return true;
}

FString ABikePawn::GetActionKeyLabel(FName ActionName)
{
    const UInputSettings* IS = UInputSettings::GetInputSettings();
    if (!IS) { return TEXT("?"); }
    TArray<FInputActionKeyMapping> Mappings;
    IS->GetActionMappingByName(ActionName, Mappings);
    for (const FInputActionKeyMapping& M : Mappings)
    {
        if (!M.Key.IsGamepadKey())
        {
            return M.Key.GetDisplayName().ToString();
        }
    }
    return TEXT("-");
}

void ABikePawn::InitVfxPool()
{
    if (VfxPool.Num() > 0)
    {
        return;
    }
    UStaticMesh* Sphere = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/WesternGhats/Materials/M_WhitePaint.M_WhitePaint"));
    if (!Sphere)
    {
        return;
    }
    if (BaseMat)
    {
        DustMID = UMaterialInstanceDynamic::Create(BaseMat, this);
        DustMID->SetVectorParameterValue(TEXT("BaseColor"), FLinearColor(0.55f, 0.36f, 0.20f));
        SprayMID = UMaterialInstanceDynamic::Create(BaseMat, this);
        SprayMID->SetVectorParameterValue(TEXT("BaseColor"), FLinearColor(0.75f, 0.85f, 0.96f));
        SparkMID = UMaterialInstanceDynamic::Create(BaseMat, this);
        SparkMID->SetVectorParameterValue(TEXT("BaseColor"), FLinearColor(1.0f, 0.72f, 0.14f));
    }
    for (int32 i = 0; i < 16; ++i)
    {
        UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
        C->SetStaticMesh(Sphere);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCastShadow(false);
        C->SetVisibility(false);
        C->RegisterComponent();
        C->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
        VfxPool.Add({C, FVector::ZeroVector, 0.0f, 0.0f, 0.1f});
    }
}

void ABikePawn::SpawnVfxParticle(const FVector& WorldPos, const FVector& Vel, float Life, float Scale, const FLinearColor& Color)
{
    for (FVfxParticle& P : VfxPool)
    {
        if (!P.Comp || P.Life > 0.0f) { continue; }
        P.Vel = Vel;
        P.Age = 0.0f;
        P.Life = Life;
        P.BaseScale = Scale;
        P.Comp->SetWorldLocation(WorldPos);
        P.Comp->SetWorldScale3D(FVector(Scale));
        if (Color.R > 0.9f && Color.B < 0.3f && SparkMID) { P.Comp->SetMaterial(0, SparkMID); }
        else if (Color.B > 0.8f && SprayMID) { P.Comp->SetMaterial(0, SprayMID); }
        else if (DustMID) { P.Comp->SetMaterial(0, DustMID); }
        P.Comp->SetVisibility(true);
        return;
    }
}

void ABikePawn::UpdateVfxPool(float Dt)
{
    for (FVfxParticle& P : VfxPool)
    {
        if (!P.Comp || P.Life <= 0.0f) { continue; }
        P.Age += Dt;
        if (P.Age >= P.Life)
        {
            P.Life = 0.0f;
            P.Comp->SetVisibility(false);
            continue;
        }
        P.Vel.Z -= 220.0f * Dt;
        P.Comp->AddWorldOffset(P.Vel * Dt);
        const float Frac = 1.0f - (P.Age / P.Life);
        P.Comp->SetWorldScale3D(FVector(P.BaseScale * (0.4f + 0.8f * Frac)));
    }
}

void ABikePawn::InitLayeredAudio()
{
    if (ExhaustLowAudio || ExhaustMidAudio || WindAudio)
    {
        return;
    }
    auto MakeLoop = [&](const TCHAR* AssetPath) -> UAudioComponent*
    {
        USoundBase* SW = LoadObject<USoundBase>(nullptr, AssetPath);
        if (!SW) { return nullptr; }
        UAudioComponent* AC = NewObject<UAudioComponent>(this);
        AC->SetupAttachment(RootComponent);
        AC->bAutoActivate = false;
        AC->bAllowSpatialization = false;
        AC->SetSound(SW);
        AC->SetVolumeMultiplier(0.0f);
        AC->RegisterComponent();
        AC->Play();
        return AC;
    };

    ExhaustLowAudio    = MakeLoop(TEXT("/Game/Audio/SFX_Classic350_Low.SFX_Classic350_Low"));
    ExhaustMidAudio    = MakeLoop(TEXT("/Game/Audio/SFX_Classic350_Mid.SFX_Classic350_Mid"));
    ExhaustHighAudio   = MakeLoop(TEXT("/Game/Audio/SFX_Classic350_High.SFX_Classic350_High"));
    ExhaustDecelAudio  = MakeLoop(TEXT("/Game/Audio/SFX_Classic350_Decel.SFX_Classic350_Decel"));
    WindAudio          = MakeLoop(TEXT("/Game/Audio/SFX_Wind_Placeholder.SFX_Wind_Placeholder"));
    TyreGravelAudio    = MakeLoop(TEXT("/Game/Audio/SFX_Tyre_Gravel.SFX_Tyre_Gravel"));
    TyreTarmacAudio    = MakeLoop(TEXT("/Game/Audio/SFX_Tyre_Tarmac_Placeholder.SFX_Tyre_Tarmac_Placeholder"));
    RainAudio          = MakeLoop(TEXT("/Game/Audio/SFX_Rain_Placeholder.SFX_Rain_Placeholder"));
    ScrapeAudio        = MakeLoop(TEXT("/Game/Audio/SFX_Scrape_Loop.SFX_Scrape_Loop"));
    NightAmbienceAudio = MakeLoop(TEXT("/Game/Audio/SFX_Ambience_Night.SFX_Ambience_Night"));

    CrashImpactSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/SFX_Crash_Impact.SFX_Crash_Impact"));
    CrashMetalSound  = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/SFX_Crash_Metal.SFX_Crash_Metal"));
    CrashGlassSound  = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/SFX_Crash_Glass.SFX_Crash_Glass"));
    UE_LOG(LogTemp, Log, TEXT("Audio InitLayeredAudio: low=%d mid=%d high=%d decel=%d grv=%d scrp=%d imp=%d"),
        ExhaustLowAudio ? 1 : 0, ExhaustMidAudio ? 1 : 0, ExhaustHighAudio ? 1 : 0,
        ExhaustDecelAudio ? 1 : 0, TyreGravelAudio ? 1 : 0, ScrapeAudio ? 1 : 0, CrashImpactSound ? 1 : 0);
}

void ABikePawn::UpdateLayeredAudio(float Dt)
{
    const float SpeedKmh = GetSpeedKmh();
    const bool bMuted = bGarageMode || bEngineStalled || FuelLiters <= 0.0f;
    const float RpmNorm = FMath::Clamp((EngineRpm - 1050.0f) / 5450.0f, 0.0f, 1.0f);
    const float ThrottleLoad = FMath::Clamp(RampedThrottle, 0.0f, 1.0f);
    const bool bDecel = (!bMuted && SpeedKmh > 12.0f && ThrottleLoad < 0.08f);

    // A5: equal-power RPM crossfades, pitch strictly within +-20% (0.80..1.20), exhaust gain/character per mod.
    const float IdleW = FMath::Clamp(1.0f - RpmNorm * 3.0f, 0.0f, 1.0f);
    const float LowW  = FMath::Clamp(1.0f - FMath::Abs(RpmNorm - 0.30f) / 0.28f, 0.0f, 1.0f);
    const float MidW  = FMath::Clamp(1.0f - FMath::Abs(RpmNorm - 0.60f) / 0.28f, 0.0f, 1.0f);
    const float HighW = FMath::Clamp((RpmNorm - 0.68f) / 0.32f, 0.0f, 1.0f);
    const float LoadScale = bDecel ? 0.42f : (0.72f + 0.28f * ThrottleLoad);

    const FName ExhId = GetEquippedPartId(EBikePartSlot::Exhaust);
    const float ExhLevel = (ExhId == TEXT("exh_freeflow")) ? 1.08f : ((ExhId == TEXT("exh_touring")) ? 1.00f : 0.90f);

    const float EngVol = (bGarageMode ? 0.45f : (bEngineStalled || FuelLiters <= 0.0f ? 0.0f : 1.0f)) * EngineVolume * ExhLevel;
    if (ExhaustAudio)
    {
        ExhaustAudio->SetVolumeMultiplier(FMath::Clamp(EngVol * (bGarageMode ? 1.0f : IdleW * LoadScale), 0.0f, 1.0f));
        ExhaustAudio->SetPitchMultiplier(FMath::Clamp((0.88f + RpmNorm * 0.28f) * CurrentStats.ExhaustPitch, 0.80f, 1.20f));
    }
    auto SetLayer = [&](UAudioComponent* AC, float TargetVol, float Pitch)
    {
        if (!AC) { return; }
        AC->SetVolumeMultiplier(FMath::FInterpTo(AC->VolumeMultiplier, FMath::Clamp(TargetVol, 0.0f, 1.0f), Dt, 9.0f));
        AC->SetPitchMultiplier(FMath::Clamp(Pitch, 0.80f, 1.20f));
    };
    SetLayer(ExhaustLowAudio,   bMuted ? 0.0f : EngVol * LowW * LoadScale,  0.86f + RpmNorm * 0.30f);
    SetLayer(ExhaustMidAudio,   bMuted ? 0.0f : EngVol * MidW * LoadScale,  0.88f + RpmNorm * 0.26f);
    SetLayer(ExhaustHighAudio,  bMuted ? 0.0f : EngVol * HighW * LoadScale, 0.90f + RpmNorm * 0.24f);
    SetLayer(ExhaustDecelAudio, bDecel ? EngVol * 0.72f : 0.0f,             0.84f + RpmNorm * 0.22f);

    // Speed-scaled wind & tyre layers (F12, #67)
    const float SpdFrac = FMath::Clamp(SpeedKmh / 110.0f, 0.0f, 1.0f);
    const bool bOnGravel = (CurrentSurface == ERoadSurface::Gravel || CurrentSurface == ERoadSurface::Grass);
    SetLayer(WindAudio,       bGarageMode ? 0.0f : SpdFrac * SpdFrac * 0.55f * AmbienceVolume, 0.85f + SpdFrac * 0.32f);
    SetLayer(TyreGravelAudio, (bGarageMode || !bOnGravel) ? 0.0f : SpdFrac * 0.65f * EffectsVolume, 0.85f + SpdFrac * 0.30f);
    SetLayer(TyreTarmacAudio, (bGarageMode || bOnGravel) ? 0.0f : SpdFrac * 0.38f * EffectsVolume, 0.85f + SpdFrac * 0.30f);

    // Weather/location ambience (#68) & contact scrape loop (C16/F21)
    SetLayer(RainAudio,          (!bGarageMode && bMonsoonEnabled) ? 0.42f * AmbienceVolume : 0.0f, 1.0f);
    SetLayer(NightAmbienceAudio, (!bGarageMode && TimeOfDayIndex == 2) ? 0.28f * AmbienceVolume : 0.0f, 1.0f);
    const bool bScrape = (!bGarageMode && ((CrashState == ECrashState::Sliding) || bPegScrapeActive));
    SetLayer(ScrapeAudio, bScrape ? 0.65f * EffectsVolume : 0.0f, 0.90f + SpdFrac * 0.25f);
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
        CurrentFovDeg = bFirstPersonView ? 95.0f : 75.0f;
        Camera->SetFieldOfView(CurrentFovDeg);
    }
    SetRiderVisibilitySynced(!bGarageMode && !bFirstPersonView);
}

void ABikePawn::ResetCheckpointRun()
{
    CheckpointIndex = 0;
    CheckpointElapsedSec = 0.0f;
    bCheckpointRunActive = false;
}

void ABikePawn::DismissTutorial()
{
    if (bCrashReplayActive) { SkipCrashReplay(); return; }
    if (!bTutorialSeen)
    {
        bTutorialSeen = true;
        PersistSettings();
    }
}

void ABikePawn::SimulateImpactWithNormalForTest(float SpeedKmh, const FVector& HitNormal)
{
    CurrentSpeedMps = SpeedKmh / 3.6f;
    HandleImpact(SpeedKmh, GetActorForwardVector(), HitNormal);
}

void ABikePawn::SimulateLedgeLandingForTest(float VerticalSpeedMps)
{
    bWasAirborne = true;
    VerticalVelMps = VerticalSpeedMps;
    const float LandKmh = FMath::Abs(VerticalSpeedMps) * 3.6f;
    LastImpactKmh = LandKmh;
    if (LandKmh > 25.0f)
    {
        EnterCrashState(1.0f, LandKmh, GetActorForwardVector());
    }
    else if (LandKmh >= 10.0f)
    {
        WobbleTimer = 1.4f;
        WobbleAmpDeg = 6.5f;
        BumpFlashTimer = 1.1f;
    }
}

void ABikePawn::SimulateHeadOnImpactForTest(float SpeedKmh)
{
    SimulateImpactWithNormalForTest(SpeedKmh, -GetActorForwardVector());
}

void ABikePawn::ApplyAtmosphere(float Alpha)
{
    UWorld* World = GetWorld();
    if (!World || !World->GetMapName().Contains(TEXT("WesternGhats")))
    {
        return;
    }

    // Matches golden-hour benchmark preset in scripts/setup_bench_200m_ue.py & GRADING_PRESETS.
    float SunPitch = -8.5f, SunYaw = -42.0f, SunIntensity = 11.5f, SkyIntensity = 2.45f;
    FLinearColor SunColor(1.0f, 0.776f, 0.518f);
    FLinearColor SkyColor(1.0f, 0.933f, 0.855f);
    float FogDensity = 0.0145f;
    FLinearColor FogColor(1.0f, 0.68f, 0.36f);
    float WhiteTemp = 7650.0f, ExposureBias = 1.15f;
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
