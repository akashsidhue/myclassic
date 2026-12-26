#include "GarageHUD.h"

#include "BikePawn.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"

void AGarageHUD::DrawHUD()
{
    Super::DrawHUD();

    if (!Canvas || !GEngine)
    {
        return;
    }

    const ABikePawn* Bike = Cast<ABikePawn>(GetOwningPawn());
    if (!Bike)
    {
        return;
    }

    UFont* Font = GEngine->GetSmallFont();
    const FBikeStats Stats = Bike->GetTotalStats();

    DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.55f), 20.0f, 20.0f, 300.0f, 170.0f);

    float Y = 30.0f;
    const auto Line = [&](const FString& Text, const FLinearColor& Color = FLinearColor::White)
    {
        DrawText(Text, Color, 32.0f, Y, Font, 1.1f);
        Y += 20.0f;
    };

    Line(FString::Printf(TEXT("SPEED: %.0f km/h"), Bike->GetSpeedKmh()), FLinearColor(1.0f, 0.85f, 0.3f));
    Line(FString::Printf(TEXT("Weight: %.1f kg | Torque: %.1f Nm"), Stats.WeightKg, Stats.TorqueNm));
    Line(FString::Printf(TEXT("Power: %.1f bhp | Pitch: %.2fx"), Stats.PeakPowerBhp, Stats.ExhaustPitch));
    Line(FString::Printf(TEXT("Exhaust: %s"), *Bike->GetEquippedPartId(EBikePartSlot::Exhaust).ToString()));
    Line(FString::Printf(TEXT("Handlebar: %s"), *Bike->GetEquippedPartId(EBikePartSlot::Handlebar).ToString()));
    Line(FString::Printf(TEXT("Seat: %s"), *Bike->GetEquippedPartId(EBikePartSlot::Seat).ToString()));
    Line(FString::Printf(TEXT("Paint: %s"), *Bike->GetEquippedPartId(EBikePartSlot::FuelTankPaint).ToString()));
}
