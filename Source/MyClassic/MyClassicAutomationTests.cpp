#include "MyClassicAutomationTests.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "BikeModTypes.h"
#include "BikePawn.h"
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

#endif // WITH_DEV_AUTOMATION_TESTS
