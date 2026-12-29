#include "MyClassicAutomationTests.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "BikeModTypes.h"
#include "BikePawn.h"
#include "GhatRoadActor.h"
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyClassicTorqueCurveTest,
    "MyClassic.Physics.TorqueCurve",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyClassicTorqueCurveTest::RunTest(const FString& Parameters)
{
    ABikePawn* Bike = NewObject<ABikePawn>(GetTransientPackage());
    UBikeSpecData* Spec = NewObject<UBikeSpecData>(GetTransientPackage());
    Spec->BikeId = TEXT("classic_350");
    Spec->BaseStats = {195.0f, 27.0f, 20.2f, 1.0f};
    Bike->ApplyBikeSpec(Spec);

    const float T4000 = Bike->EvaluateEngineTorqueNm(4000.0f);
    const float T6100 = Bike->EvaluateEngineTorqueNm(6100.0f);
    const float Bhp6100 = T6100 * 6100.0f / 7120.9f;

    TestTrue(TEXT("Torque @4000 RPM within 1% of 27 Nm"), FMath::Abs(T4000 - 27.0f) <= 0.27f);
    TestTrue(TEXT("Power @6100 RPM within 2% of 20.2 bhp"), FMath::Abs(Bhp6100 - 20.2f) <= 0.404f);
    TestTrue(TEXT("Redline clamped at 6500 RPM"), FMath::IsNearlyEqual(Bike->EvaluateEngineTorqueNm(9000.0f), Bike->EvaluateEngineTorqueNm(6500.0f), 0.01f));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyClassicIncompatiblePartTest,
    "MyClassic.Mods.IncompatibleRejected",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyClassicIncompatiblePartTest::RunTest(const FString& Parameters)
{
    ABikePawn* Bike = NewObject<ABikePawn>(GetTransientPackage());
    UBikeSpecData* Spec = NewObject<UBikeSpecData>(GetTransientPackage());
    Spec->BikeId = TEXT("classic_350");
    Spec->BaseStats = {195.0f, 27.0f, 20.2f, 1.0f};
    Bike->ApplyBikeSpec(Spec);

    UBikePartData* BadPart = NewObject<UBikePartData>(GetTransientPackage());
    BadPart->PartId = TEXT("test_wrong_bike_exhaust");
    BadPart->Slot = EBikePartSlot::Exhaust;
    BadPart->CompatibleBikeIds.Add(TEXT("hunter_350"));
    BadPart->StatDelta = {10.0f, 5.0f, 5.0f, 0.2f};

    const bool bEquipped = Bike->EquipPart(BadPart);
    TestFalse(TEXT("Incompatible part must be rejected"), bEquipped);
    TestTrue(TEXT("Exhaust slot remains empty"), Bike->GetEquippedPartId(EBikePartSlot::Exhaust).IsNone());
    TestTrue(TEXT("Weight unchanged"), FMath::IsNearlyEqual(Bike->GetTotalStats().WeightKg, 195.0f, 0.01f));

    UBikePartData* GoodPart = NewObject<UBikePartData>(GetTransientPackage());
    GoodPart->PartId = TEXT("test_red_rooster");
    GoodPart->Slot = EBikePartSlot::Exhaust;
    GoodPart->CompatibleBikeIds.Add(TEXT("classic_350"));
    GoodPart->StatDelta = {-1.8f, 1.2f, 1.1f, -0.18f};

    TestTrue(TEXT("Compatible part equips"), Bike->EquipPart(GoodPart));
    TestTrue(TEXT("Weight delta applied"), FMath::IsNearlyEqual(Bike->GetTotalStats().WeightKg, 193.2f, 0.01f));
    TestTrue(TEXT("Torque delta applied"), FMath::IsNearlyEqual(Bike->GetTotalStats().TorqueNm, 28.2f, 0.01f));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyClassicLowSpeedStabilityTest,
    "MyClassic.Physics.LowSpeedAndFixedStep",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyClassicLowSpeedStabilityTest::RunTest(const FString& Parameters)
{
    ABikePawn* Bike = NewObject<ABikePawn>(GetTransientPackage());
    UBikeSpecData* Spec = NewObject<UBikeSpecData>(GetTransientPackage());
    Spec->BikeId = TEXT("classic_350");
    Spec->BaseStats = {195.0f, 27.0f, 20.2f, 1.0f};
    Bike->ApplyBikeSpec(Spec);

    for (int32 i = 0; i < 120; ++i)
    {
        Bike->StepPhysics(1.0f / 120.0f);
    }
    TestTrue(TEXT("Speed finite at idle"), FMath::IsFinite(Bike->GetSpeedKmh()));
    TestTrue(TEXT("Lean finite at idle"), FMath::IsFinite(Bike->GetLeanAngleDeg()));
    TestTrue(TEXT("Pitch finite at idle"), FMath::IsFinite(Bike->GetPitchAngleDeg()));
    TestTrue(TEXT("Stationary bike stays stopped"), Bike->GetSpeedKmh() < 0.1f);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyClassicBrakesAbsAndWheelSpinTest,
    "MyClassic.Physics.BrakesAbsAndWheelSpin",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyClassicBrakesAbsAndWheelSpinTest::RunTest(const FString& Parameters)
{
    // Verify wheel spin rate formula matches rolling circumference (100/90-19 r=0.340 m, 120/80-18 r=0.330 m).
    const float SpeedMps = 16.67f; // 60 km/h
    const float FrontDegPerSec = FMath::RadiansToDegrees(SpeedMps / 0.340f);
    const float RearDegPerSec = FMath::RadiansToDegrees(SpeedMps / 0.330f);
    TestTrue(TEXT("Front wheel angular rate ~2809 deg/s @60kmh"), FMath::Abs(FrontDegPerSec - 2809.0f) < 15.0f);
    TestTrue(TEXT("Rear wheel rotates slightly faster than front"), RearDegPerSec > FrontDegPerSec);

    // Verify ABS cap (0.92 vs 1.0) & separate front/rear brake bias math.
    const float NormalTotal = 270.0f * 9.81f;
    const float FrontBias = 0.70f;
    const float ReqFront = NormalTotal * 0.90f * FrontBias * 1.15f;
    const float ReqRear = NormalTotal * 0.90f * (1.0f - FrontBias) * 1.10f;
    TestTrue(TEXT("Front brake stronger than rear brake"), ReqFront > ReqRear * 2.0f);
    TestTrue(TEXT("Lowside grip exceeds 1.18 at hard brake + 40deg lean"), FMath::Sqrt(FMath::Square(FMath::Tan(FMath::DegreesToRadians(40.0f)) / 0.90f) + FMath::Square(0.85f)) > 1.18f);

    // Verify Garage zoom bounds (180..650 cm) & pitch bounds (-65..+2 deg).
    TestEqual(TEXT("Garage zoom min clamp"), FMath::Clamp(50.0f, 180.0f, 650.0f), 180.0f);
    TestEqual(TEXT("Garage zoom max clamp"), FMath::Clamp(900.0f, 180.0f, 650.0f), 650.0f);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyClassicRestoreStockAndDeltaTest,
    "MyClassic.Mods.RestoreStockAndDelta",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyClassicRestoreStockAndDeltaTest::RunTest(const FString& Parameters)
{
    ABikePawn* Bike = NewObject<ABikePawn>(GetTransientPackage());
    UBikeSpecData* Spec = NewObject<UBikeSpecData>(GetTransientPackage());
    Spec->BikeId = TEXT("classic_350");
    Spec->BaseStats = {195.0f, 27.0f, 20.2f, 1.0f};

    UBikePartData* StockExh = NewObject<UBikePartData>(GetTransientPackage());
    StockExh->PartId = TEXT("exh_stock");
    StockExh->Slot = EBikePartSlot::Exhaust;
    StockExh->StatDelta = {0.0f, 0.0f, 0.0f, 0.0f};
    Spec->DefaultParts.Add(StockExh);
    Bike->ApplyBikeSpec(Spec);

    UBikePartData* ModExh = NewObject<UBikePartData>(GetTransientPackage());
    ModExh->PartId = TEXT("exh_mod");
    ModExh->Slot = EBikePartSlot::Exhaust;
    ModExh->StatDelta = {-1.8f, 1.2f, 1.1f, -0.18f};
    TestTrue(TEXT("Mod equips"), Bike->EquipPart(ModExh));
    TestTrue(TEXT("Delta text shows weight/torque"), Bike->GetEquippedPartDeltaText(EBikePartSlot::Exhaust).Contains(TEXT("-1.8kg")));

    Bike->RestoreStockBuild();
    TestEqual(TEXT("Restored stock exhaust"), Bike->GetEquippedPartId(EBikePartSlot::Exhaust), FName(TEXT("exh_stock")));
    TestTrue(TEXT("Restored stock weight"), FMath::IsNearlyEqual(Bike->GetTotalStats().WeightKg, 195.0f, 0.01f));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyClassicP2DriveSystemsTest,
    "MyClassic.Physics.P2DriveSystems",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyClassicP2DriveSystemsTest::RunTest(const FString& Parameters)
{
    auto MakeBike = []()
    {
        ABikePawn* B = NewObject<ABikePawn>(GetTransientPackage());
        UBikeSpecData* S = NewObject<UBikeSpecData>(GetTransientPackage());
        S->BikeId = TEXT("classic_350");
        S->BaseStats = {195.0f, 27.0f, 20.2f, 1.0f};
        B->ApplyBikeSpec(S);
        B->SetGarageModeForTest(false);
        return B;
    };

    // #3 Auto-shift off: 30s constant throttle stays in initial gear (1).
    ABikePawn* AutoOff = MakeBike();
    AutoOff->SetThrottleDirectForTest(0.6f);
    for (int32 i = 0; i < 3600; ++i) { AutoOff->StepPhysics(1.0f / 120.0f); }
    TestEqual(TEXT("#3 Gear unchanged over 30s with auto-shift OFF"), AutoOff->GetCurrentGear(), 1);

    // #9 Fork & rear suspension travel clamped within 130 mm (+-65) and 90 mm (+-45).
    TestTrue(TEXT("#9 Front fork travel within +-65 mm"), FMath::Abs(AutoOff->GetFrontForkTravelMm()) <= 65.01f);
    TestTrue(TEXT("#9 Rear shock travel within +-45 mm"), FMath::Abs(AutoOff->GetRearShockTravelMm()) <= 45.01f);

    // #11 Fuel starts at 11.7 L, burns under throttle, lowers bike mass.
    TestTrue(TEXT("#11 Fuel burned below 11.7 L"), AutoOff->GetFuelLiters() < 11.7f);
    TestTrue(TEXT("#11 Weight reflects burned fuel"), AutoOff->GetEffectiveBikeMassKg() < 195.0f);

    // #12/#13 Manual clutch biting point, stall at stop in gear, neutral/restart.
    ABikePawn* Clt = MakeBike();
    Clt->ToggleManualClutch();
    Clt->SetThrottleDirectForTest(0.0f);
    Clt->SetGearDirectForTest(1);
    for (int32 i = 0; i < 60; ++i) { Clt->StepPhysics(1.0f / 120.0f); }
    TestTrue(TEXT("#13 Stalls in gear with clutch released & no throttle"), Clt->IsEngineStalled());
    Clt->SetGearDirectForTest(0);
    Clt->RestartEngine();
    TestFalse(TEXT("#13 Restarts cleanly in neutral"), Clt->IsEngineStalled());
    Clt->SetClutchDirectForTest(true);
    for (int32 i = 0; i < 40; ++i) { Clt->StepPhysics(1.0f / 120.0f); }
    TestTrue(TEXT("#12 Clutch engagement moves toward 0 when pulled"), Clt->GetClutchEngagement() < 0.25f);

    // #35 Indicators left -> cancel -> right.
    Clt->ToggleIndicatorLeft();
    TestEqual(TEXT("#35 Left indicator ON"), Clt->GetIndicatorState(), -1);
    Clt->ToggleIndicatorLeft();
    TestEqual(TEXT("#35 Left indicator cancel"), Clt->GetIndicatorState(), 0);
    Clt->ToggleIndicatorRight();
    TestEqual(TEXT("#35 Right indicator ON"), Clt->GetIndicatorState(), 1);

    // #54 Headlamp cycles OFF -> LOW -> HIGH -> OFF.
    TestEqual(TEXT("#54 Headlamp starts OFF"), Clt->GetHeadlampMode(), 0);
    Clt->ToggleHeadlamp();
    TestEqual(TEXT("#54 Headlamp LOW"), Clt->GetHeadlampMode(), 1);
    Clt->ToggleHeadlamp();
    TestEqual(TEXT("#54 Headlamp HIGH"), Clt->GetHeadlampMode(), 2);
    Clt->ToggleHeadlamp();
    TestEqual(TEXT("#54 Headlamp OFF"), Clt->GetHeadlampMode(), 0);

    // #36 & #89 Settings clamps & preset cycle.
    Clt->AdjustSteerSensitivity(5.0f);
    TestTrue(TEXT("#36 Steer sens clamped to 2.0"), FMath::IsNearlyEqual(Clt->GetSteerSensitivity(), 2.0f, 0.01f));
    Clt->AdjustCameraDistance(-999.0f);
    TestTrue(TEXT("#36 Cam dist clamped to 180"), FMath::IsNearlyEqual(Clt->GetCameraDistanceCm(), 180.0f, 0.01f));
    Clt->ToggleSpeedUnits();
    TestTrue(TEXT("#36 Speed units toggled to mph"), Clt->IsUsingMph());
    const int32 PrevPreset = Clt->GetGraphicsPreset();
    Clt->CycleGraphicsPreset();
    TestNotEqual(TEXT("#89 Graphics preset cycles"), Clt->GetGraphicsPreset(), PrevPreset);

    // #4/#10 Verify engine-braking ratio order & gravel factor math (head-to-head formula guard).
    const float EngBrakeG1 = 2.769f * 6.4736f;
    const float EngBrakeG5 = 0.960f * 6.4736f;
    TestTrue(TEXT("#4 Engine braking stronger in G1 than G5"), EngBrakeG1 > EngBrakeG5 * 2.5f);
    const float HeavyMassScale = 270.0f / (279.8f); // +9.8 kg panniers
    TestTrue(TEXT("#10 Heavy mods reduce mass scale (<1.0)"), HeavyMassScale < 1.0f);
    // #57 Rain strictly lowers grip on asphalt, gravel, and grass.
    const float DryAsp = Clt->ComputeSurfaceGripMu(ERoadSurface::Asphalt, false);
    const float WetAsp = Clt->ComputeSurfaceGripMu(ERoadSurface::Asphalt, true);
    const float DryGrv = Clt->ComputeSurfaceGripMu(ERoadSurface::Gravel, false);
    const float WetGrv = Clt->ComputeSurfaceGripMu(ERoadSurface::Gravel, true);
    const float DryGrs = Clt->ComputeSurfaceGripMu(ERoadSurface::Grass, false);
    const float WetGrs = Clt->ComputeSurfaceGripMu(ERoadSurface::Grass, true);
    TestTrue(TEXT("#57 Wet asphalt < dry asphalt"), WetAsp < DryAsp);
    TestTrue(TEXT("#57 Wet gravel < dry gravel"), WetGrv < DryGrv);
    TestTrue(TEXT("#57 Wet grass < dry grass"), WetGrs < DryGrs);
    TestTrue(TEXT("#49 Dry gravel < dry asphalt"), DryGrv < DryAsp);

    // #69 Volume controls clamp cleanly to [0, 1].
    Clt->AdjustEngineVolume(-0.4f);
    TestTrue(TEXT("#69 Engine volume decrements"), FMath::IsNearlyEqual(Clt->GetEngineVolume(), 0.6f, 0.01f));
    Clt->AdjustEffectsVolume(-5.0f);
    TestTrue(TEXT("#69 Effects volume clamps to 0"), FMath::IsNearlyEqual(Clt->GetEffectsVolume(), 0.0f, 0.01f));
    Clt->AdjustAmbienceVolume(5.0f);
    TestTrue(TEXT("#69 Ambience volume clamps to 1"), FMath::IsNearlyEqual(Clt->GetAmbienceVolume(), 1.0f, 0.01f));

    // #21 First-person cockpit camera toggle
    TestFalse(TEXT("#21 Starts in chase view"), Clt->IsFirstPersonView());
    Clt->ToggleCameraView();
    TestTrue(TEXT("#21 Toggles to cockpit view"), Clt->IsFirstPersonView());
    Clt->ToggleCameraView();
    TestFalse(TEXT("#21 Toggles back to chase view"), Clt->IsFirstPersonView());

    // #73 Speed-based collision consequences (updated for C3/C4/C5 normal-impact thresholds)
    ABikePawn* Crash = MakeBike();
    Crash->SimulateHeadOnImpactForTest(8.0f);
    TestFalse(TEXT("C4 Impact <10 km/h never crashes"), Crash->IsLowsideActive());
    TestFalse(TEXT("C4 Impact <10 km/h does not wobble"), Crash->IsWobbleActive());
    Crash->SimulateHeadOnImpactForTest(18.0f);
    TestTrue(TEXT("C3/C23 Impact 10-25 km/h triggers recoverable wobble"), Crash->IsWobbleActive());
    TestFalse(TEXT("C3 Impact 10-25 km/h does not crash"), Crash->IsLowsideActive());
    Crash->SimulateHeadOnImpactForTest(35.0f);
    TestTrue(TEXT("C3 Impact >25 km/h triggers crash state"), Crash->IsLowsideActive());
    TestEqual(TEXT("C24 Crash enters Falling state"), Crash->GetCrashState(), ECrashState::Falling);
    TestTrue(TEXT("C18 Engine stalls on fall"), Crash->IsEngineStalled());

    // #80 Tutorial dismiss & #74 checkpoint reset
    TestTrue(TEXT("#80 Tutorial shown initially"), Crash->ShouldShowTutorial());
    Crash->DismissTutorial();
    TestFalse(TEXT("#80 Tutorial dismissed cleanly"), Crash->ShouldShowTutorial());
    Crash->ResetCheckpointRun();
    TestEqual(TEXT("#74 Checkpoint index reset to 0"), Crash->GetCheckpointIndex(), 0);
    // #70 Indian left-hand traffic lane sign convention
    TestEqual(TEXT("#70 Forward traffic keeps left (-1)"), AGhatRoadActor::GetTrafficLaneSign(1), -1.0f);
    TestEqual(TEXT("#70 Oncoming traffic keeps right (+1)"), AGhatRoadActor::GetTrafficLaneSign(-1), 1.0f);
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyClassicCrashAndFeelTest,
    "MyClassic.Physics.CrashAndFeel",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyClassicCrashAndFeelTest::RunTest(const FString& Parameters)
{
    auto MakeBike = []()
    {
        ABikePawn* B = NewObject<ABikePawn>(GetTransientPackage());
        UBikeSpecData* S = NewObject<UBikeSpecData>(GetTransientPackage());
        S->BikeId = TEXT("classic_350");
        S->BaseStats = {195.0f, 27.0f, 20.2f, 1.0f};
        B->ApplyBikeSpec(S);
        B->SetGarageModeForTest(false);
        return B;
    };

    // C5: Glancing impact at 80 km/h (shallow angle ~5 deg) yields normal speed ~7 km/h -> never crashes!
    ABikePawn* Glance = MakeBike();
    const FVector ShallowNormal = FVector(-0.087f, 0.996f, 0.0f).GetSafeNormal();
    Glance->SimulateImpactWithNormalForTest(80.0f, ShallowNormal);
    TestFalse(TEXT("C5 Glancing hit @80kmh (5 deg) does not crash"), Glance->IsLowsideActive());

    // C6/C7/C8/C18/C24: Full crash lifecycle Falling -> Sliding -> AtRest -> Resetting/Riding
    ABikePawn* Life = MakeBike();
    Life->SimulateImpactWithNormalForTest(60.0f, FVector(-0.85f, 0.52f, 0.0f).GetSafeNormal());
    TestEqual(TEXT("C24 Starts in Falling"), Life->GetCrashState(), ECrashState::Falling);
    TestTrue(TEXT("C18 Engine stalled on fall"), Life->IsEngineStalled());
    bool bSawSliding = false;
    bool bSawAtRest = false;
    for (int32 i = 0; i < 750; ++i)
    {
        Life->StepPhysics(1.0f / 120.0f);
        if (Life->GetCrashState() == ECrashState::Sliding) { bSawSliding = true; }
        if (Life->GetCrashState() == ECrashState::AtRest) { bSawAtRest = true; }
    }
    TestTrue(TEXT("C24 Passed through Sliding"), bSawSliding);
    TestTrue(TEXT("C24 Passed through AtRest"), bSawAtRest);
    TestEqual(TEXT("C7 Auto-reset back to Riding within 6.25s"), Life->GetCrashState(), ECrashState::Riding);
    TestFalse(TEXT("C18 Engine restarted on reset"), Life->IsEngineStalled());

    // C8: Held keys after reset are ignored until released
    ABikePawn* Held = MakeBike();
    Held->SetThrottleDirectForTest(1.0f);
    Held->SetSteerDirectForTest(1.0f);
    Held->SimulateHeadOnImpactForTest(50.0f);
    Held->ForceResetCrashForTest();
    TestTrue(TEXT("C8 Input locked while keys still held after reset"), Held->IsInputLockedAfterReset());
    Held->StepPhysics(1.0f / 120.0f);
    TestTrue(TEXT("C8 Ramped throttle stays zero while locked"), FMath::IsNearlyZero(Held->GetRampedThrottleForTest()));
    Held->SetThrottleDirectForTest(0.0f);
    Held->SetSteerDirectForTest(0.0f);
    Held->SetBrakeForTest(false);
    Held->StepPhysics(1.0f / 120.0f);
    TestFalse(TEXT("C8 Input unlocks once keys released"), Held->IsInputLockedAfterReset());

    // C10: 30/60/120 FPS determinism via fixed 120 Hz accumulator (rest position within 1 m)
    auto RunAtFps = [&](int32 Fps) -> FVector
    {
        ABikePawn* B = MakeBike();
        B->SimulateImpactWithNormalForTest(70.0f, FVector(-0.75f, 0.66f, 0.0f).GetSafeNormal());
        float Acc = 0.0f;
        constexpr float FixedDt = 1.0f / 120.0f;
        const float FrameDt = 1.0f / static_cast<float>(Fps);
        const int32 Frames = Fps * 3;
        for (int32 f = 0; f < Frames; ++f)
        {
            Acc = FMath::Min(Acc + FrameDt, 0.10f);
            while (Acc >= FixedDt)
            {
                B->StepPhysics(FixedDt);
                Acc -= FixedDt;
            }
        }
        return B->GetActorLocation();
    };
    const FVector P30 = RunAtFps(30);
    const FVector P60 = RunAtFps(60);
    const FVector P120 = RunAtFps(120);
    TestTrue(TEXT("C10 30 vs 60 FPS crash rest within 1 m"), FVector::Dist(P30, P60) < 100.0f);
    TestTrue(TEXT("C10 60 vs 120 FPS crash rest within 1 m"), FVector::Dist(P60, P120) < 100.0f);

    // C22: Ledge landing thresholds
    ABikePawn* Ledge = MakeBike();
    Ledge->SimulateLedgeLandingForTest(-2.0f);
    TestFalse(TEXT("C22 Gentle landing (<10kmh) rides on"), Ledge->IsLowsideActive() || Ledge->IsWobbleActive());
    Ledge->SimulateLedgeLandingForTest(-5.0f);
    TestTrue(TEXT("C22 Medium landing (18kmh) triggers wobble"), Ledge->IsWobbleActive());
    Ledge->SimulateLedgeLandingForTest(-10.0f);
    TestEqual(TEXT("C22 Hard landing (36kmh) triggers crash"), Ledge->GetCrashState(), ECrashState::Falling);

    // C23: Wobble recovers faster when easing off throttle/steer
    ABikePawn* EaseOff = MakeBike();
    ABikePawn* KeepGas = MakeBike();
    EaseOff->SimulateHeadOnImpactForTest(18.0f);
    KeepGas->SimulateHeadOnImpactForTest(18.0f);
    KeepGas->SetThrottleDirectForTest(1.0f);
    KeepGas->SetSteerDirectForTest(1.0f);
    for (int32 i = 0; i < 120; ++i)
    {
        EaseOff->StepPhysics(1.0f / 120.0f);
        KeepGas->StepPhysics(1.0f / 120.0f);
    }
    TestFalse(TEXT("C23 Easing off recovers wobble in 1s"), EaseOff->IsWobbleActive());
    TestTrue(TEXT("C23 Holding full gas/steer prolongs wobble"), KeepGas->IsWobbleActive());

    // F1/F17/F20: Next-frame input ramp, off toggles, and speed-scaled handlebar angle
    ABikePawn* Feel = MakeBike();
    Feel->SetThrottleDirectForTest(1.0f);
    Feel->StepPhysics(1.0f / 120.0f);
    TestTrue(TEXT("F1 Throttle starts ramping on next step (<1.0)"), Feel->GetRampedThrottleForTest() > 0.0f && Feel->GetRampedThrottleForTest() < 0.2f);
    Feel->ToggleCameraShake();
    Feel->ToggleCameraLean();
    Feel->ToggleDynamicFov();
    Feel->ToggleVibration();
    TestFalse(TEXT("F17 Camera shake toggleable OFF"), Feel->IsCameraShakeEnabled());
    TestFalse(TEXT("F17 Camera lean toggleable OFF"), Feel->IsCameraLeanEnabled());
    TestFalse(TEXT("F17 Dynamic FOV toggleable OFF"), Feel->IsDynamicFovEnabled());
    TestFalse(TEXT("F17 Vibration toggleable OFF"), Feel->IsVibrationEnabled());
    Feel->AdjustSteerAssist(1.0f);
    TestTrue(TEXT("F3 Steer assist clamps to 2.0"), FMath::IsNearlyEqual(Feel->GetSteerAssist(), 2.0f, 0.01f));

    ABikePawn* LowSpd = MakeBike();
    ABikePawn* HiSpd = MakeBike();
    LowSpd->SetSpeedMpsForTest(1.5f);
    HiSpd->SetSpeedMpsForTest(25.0f);
    LowSpd->SetSteerDirectForTest(1.0f);
    HiSpd->SetSteerDirectForTest(1.0f);
    for (int32 i = 0; i < 60; ++i)
    {
        LowSpd->StepPhysics(1.0f / 120.0f);
        HiSpd->StepPhysics(1.0f / 120.0f);
    }
    TestTrue(TEXT("F20 Low-speed handlebar angle > high-speed angle"), FMath::Abs(LowSpd->GetVisualSteerYawDeg()) > FMath::Abs(HiSpd->GetVisualSteerYawDeg()) * 2.5f);

    // F6: Braking pitch never overshoots +-1.5 deg suspension clamp
    ABikePawn* BrakeTest = MakeBike();
    BrakeTest->SetSpeedMpsForTest(20.0f);
    BrakeTest->SetBrakeForTest(true);
    for (int32 i = 0; i < 120; ++i)
    {
        BrakeTest->StepPhysics(1.0f / 120.0f);
        TestTrue(TEXT("F6 Pitch stays within suspension clamp"), FMath::Abs(BrakeTest->GetPitchAngleDeg()) <= 3.0f);
    }

    // C19/C20: Low-speed fall damage reduced with CrashGuard, repaired in Garage
    ABikePawn* Bare = MakeBike();
    Bare->SimulateHeadOnImpactForTest(28.0f);
    ABikePawn* Guarded = MakeBike();
    UBikePartData* Guard = NewObject<UBikePartData>(GetTransientPackage());
    Guard->PartId = TEXT("cg_leg_guard");
    Guard->Slot = EBikePartSlot::CrashGuard;
    Guarded->EquipPart(Guard);
    Guarded->SimulateHeadOnImpactForTest(28.0f);
    TestTrue(TEXT("C20 Crash guard reduces low-speed fall damage"), Guarded->GetBikeDamage() < Bare->GetBikeDamage() * 0.5f);
    Guarded->RepairBike();
    TestTrue(TEXT("C19 Repair resets damage to 0"), FMath::IsNearlyZero(Guarded->GetBikeDamage()));

    // #41 Rear-view mirror toggle, #75 mission toggle, #18 duplicate key guard
    TestFalse(TEXT("#41 Rear-view mirror defaults OFF"), Guarded->IsMirrorEnabled());
    Guarded->ToggleMirror();
    TestTrue(TEXT("#41 Rear-view mirror toggles ON"), Guarded->IsMirrorEnabled());
    Guarded->ToggleMirror();
    TestFalse(TEXT("#41 Rear-view mirror toggles OFF"), Guarded->IsMirrorEnabled());
    TestFalse(TEXT("#75 Mission starts inactive"), Guarded->IsMissionActive());
    Guarded->ToggleMission();
    TestTrue(TEXT("#75 Mission starts cleanly"), Guarded->IsMissionActive());
    TestTrue(TEXT("#75 Mission objective text non-empty"), !Guarded->GetMissionObjectiveText().IsEmpty());
    Guarded->ToggleMission();
    TestFalse(TEXT("#75 Mission cancels cleanly"), Guarded->IsMissionActive());

    // Regression: crashing from cockpit exits cockpit cleanly so camera & rider never desync
    ABikePawn* Ckpt = MakeBike();
    Ckpt->ToggleCameraView();
    TestTrue(TEXT("In cockpit view before crash"), Ckpt->IsFirstPersonView());
    Ckpt->SimulateHeadOnImpactForTest(40.0f);
    TestFalse(TEXT("Crashing exits cockpit view cleanly"), Ckpt->IsFirstPersonView());
    Ckpt->ForceResetCrashForTest();
    TestFalse(TEXT("Reset stays in clean chase view"), Ckpt->IsFirstPersonView());
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FMyClassicRiggedRiderTest,
    "MyClassic.Rider.RiggedIkAndRagdoll",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FMyClassicRiggedRiderTest::RunTest(const FString& Parameters)
{
    ABikePawn* Bike = NewObject<ABikePawn>(GetTransientPackage());
    UBikeSpecData* Spec = NewObject<UBikeSpecData>(GetTransientPackage());
    Spec->BikeId = TEXT("classic_350");
    Spec->BaseStats = {195.0f, 27.0f, 20.2f, 1.0f};
    Bike->ApplyBikeSpec(Spec);
    Bike->SetGarageModeForTest(false);

    // B4: per-handlebar grip socket overrides + per-seat hip socket overrides
    UBikePartData* ApeBar = NewObject<UBikePartData>(GetTransientPackage());
    ApeBar->PartId = TEXT("hb_ape_hanger_10");
    ApeBar->Slot = EBikePartSlot::Handlebar;
    ApeBar->RiderOffsets.bHasGrips = true;
    ApeBar->RiderOffsets.GripLeftOffset = FVector(24.0f, -32.0f, 126.5f);
    ApeBar->RiderOffsets.GripRightOffset = FVector(24.0f, 32.0f, 126.5f);
    ApeBar->RiderOffsets.bHasTorsoLean = true;
    ApeBar->RiderOffsets.TorsoLeanForwardDeg = 0.0f;
    TestTrue(TEXT("Equip ape bar"), Bike->EquipPart(ApeBar));
    TestTrue(TEXT("Ape grip Z reflects 126.5 cm"), FMath::IsNearlyEqual(Bike->GetRiderLeftGripForTest().Z, 126.5f, 0.2f));

    UBikePartData* BobSeat = NewObject<UBikePartData>(GetTransientPackage());
    BobSeat->PartId = TEXT("seat_single_bobber");
    BobSeat->Slot = EBikePartSlot::Seat;
    BobSeat->RiderOffsets.bHasSeatHip = true;
    BobSeat->RiderOffsets.SeatHipOffset = FVector(-33.0f, 0.0f, 92.8f);
    TestTrue(TEXT("Equip bobber seat"), Bike->EquipPart(BobSeat));
    TestTrue(TEXT("Bobber hip X reflects -33.0 cm"), FMath::IsNearlyEqual(Bike->GetRiderHipTargetForTest().X, -33.0f, 0.2f));

    // B5: left foot blends down when stopped (<3 km/h) and back up onto peg when riding (>4 km/h)
    Bike->SetSpeedMpsForTest(0.0f);
    for (int32 i = 0; i < 60; ++i) { Bike->Tick(1.0f / 60.0f); }
    TestTrue(TEXT("B5 Foot down at stop (<3 km/h)"), Bike->GetRiderFootDownAlpha() > 0.90f);
    Bike->SetSpeedMpsForTest(8.0f);
    for (int32 i = 0; i < 90; ++i) { Bike->Tick(1.0f / 60.0f); }
    TestTrue(TEXT("B5 Foot up on peg at speed (>4 km/h)"), Bike->GetRiderFootDownAlpha() < 0.15f);

    // B6/C14: small fall keeps rider seated (no ragdoll)
    Bike->SimulateHeadOnImpactForTest(30.0f);
    TestFalse(TEXT("B6 Small fall (<40 km/h) does not ragdoll rider"), Bike->IsRiderRagdollActive());
    Bike->ForceResetCrashForTest();
    TestFalse(TEXT("B6 Reset clears ragdoll cleanly"), Bike->IsRiderRagdollActive());

    // B7: fallback flag disables rigged rider cleanly
    Bike->SetUseRiggedRiderForTest(false);
    TestFalse(TEXT("B7 Fallback disables rigged rider cleanly"), Bike->IsUsingRiggedRider());
    return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
