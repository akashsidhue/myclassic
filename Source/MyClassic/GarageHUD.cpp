#include "GarageHUD.h"

#include "BikePawn.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"

namespace
{
struct FSlotRow
{
    EBikePartSlot Slot;
    const TCHAR* Label;
};

const FSlotRow GModSlots[] = {
    {EBikePartSlot::Exhaust, TEXT("Exhaust")},
    {EBikePartSlot::Handlebar, TEXT("Handlebar")},
    {EBikePartSlot::Seat, TEXT("Seat")},
    {EBikePartSlot::FrontWheel, TEXT("Front Wheel")},
    {EBikePartSlot::RearWheel, TEXT("Rear Wheel")},
    {EBikePartSlot::CrashGuard, TEXT("Crash Guard")},
    {EBikePartSlot::Windshield, TEXT("Windshield")},
    {EBikePartSlot::Mirrors, TEXT("Mirrors")},
    {EBikePartSlot::Headlamp, TEXT("Headlamp")},
    {EBikePartSlot::Panniers, TEXT("Panniers")},
    {EBikePartSlot::BashPlate, TEXT("Bash Plate")},
    {EBikePartSlot::FuelTankPaint, TEXT("Tank Paint")},
};
} // namespace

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

    auto DrawButton = [&](float X, float Y, float W, float H, const FString& Label, const FName& HitName, const FLinearColor& Bg)
    {
        DrawRect(Bg, X, Y, W, H);
        DrawText(Label, FLinearColor::White, X + 8.0f, Y + 5.0f, Font, 1.0f);
        AddHitBox(FVector2D(X, Y), FVector2D(W, H), HitName, true);
    };

    if (!Bike->IsGarageMode())
    {
        DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.58f), 20.0f, 20.0f, 300.0f, 120.0f);
        DrawText(FString::Printf(TEXT("SPEED: %.0f km/h"), Bike->GetSpeedKmh()), FLinearColor(1.0f, 0.85f, 0.3f), 32.0f, 30.0f, Font, 1.15f);
        DrawText(FString::Printf(TEXT("Weight: %.1f kg | Torque: %.1f Nm"), Stats.WeightKg, Stats.TorqueNm), FLinearColor::White, 32.0f, 54.0f, Font, 1.0f);
        DrawText(FString::Printf(TEXT("Power: %.1f bhp | Pitch: %.2fx"), Stats.PeakPowerBhp, Stats.ExhaustPitch), FLinearColor::White, 32.0f, 74.0f, Font, 1.0f);
        DrawButton(32.0f, 100.0f, 150.0f, 26.0f, TEXT("GARAGE (G)"), TEXT("ToggleGarage"), FLinearColor(0.18f, 0.42f, 0.72f, 0.9f));
        return;
    }

    const float PanelX = 20.0f;
    const float PanelY = 20.0f;
    const float PanelW = 420.0f;
    const float RowH = 26.0f;
    const float PanelH = 148.0f + UE_ARRAY_COUNT(GModSlots) * RowH;

    DrawRect(FLinearColor(0.03f, 0.03f, 0.05f, 0.78f), PanelX, PanelY, PanelW, PanelH);
    DrawText(TEXT("myclassic  —  GARAGE & MOD BUILDER"), FLinearColor(1.0f, 0.85f, 0.3f), PanelX + 14.0f, PanelY + 12.0f, Font, 1.15f);
    DrawText(
        FString::Printf(TEXT("%.1f kg  |  %.1f Nm  |  %.1f bhp  |  Thump %.2fx"),
            Stats.WeightKg, Stats.TorqueNm, Stats.PeakPowerBhp, Stats.ExhaustPitch),
        FLinearColor(0.85f, 0.92f, 1.0f), PanelX + 14.0f, PanelY + 38.0f, Font, 1.0f);

    float Y = PanelY + 68.0f;
    for (int32 i = 0; i < UE_ARRAY_COUNT(GModSlots); ++i)
    {
        const FSlotRow& Row = GModSlots[i];
        DrawText(Row.Label, FLinearColor(0.75f, 0.78f, 0.82f), PanelX + 14.0f, Y + 5.0f, Font, 1.0f);

        const FName PrevName(*FString::Printf(TEXT("Prev_%d"), i));
        const FName NextName(*FString::Printf(TEXT("Next_%d"), i));
        DrawButton(PanelX + 128.0f, Y, 26.0f, 22.0f, TEXT("<"), PrevName, FLinearColor(0.22f, 0.24f, 0.28f, 0.95f));
        DrawText(Bike->GetEquippedPartDisplayName(Row.Slot).ToString(), FLinearColor::White, PanelX + 162.0f, Y + 5.0f, Font, 0.95f);
        DrawButton(PanelX + PanelW - 40.0f, Y, 26.0f, 22.0f, TEXT(">"), NextName, FLinearColor(0.22f, 0.24f, 0.28f, 0.95f));
        Y += RowH;
    }

    DrawButton(PanelX + 14.0f, Y + 14.0f, PanelW - 28.0f, 34.0f, TEXT("START TEST RIDE  (G)"), TEXT("ToggleGarage"), FLinearColor(0.14f, 0.56f, 0.30f, 0.95f));

    DrawText(
        TEXT("Drag mouse to orbit  |  Scroll to zoom  |  G = Ride"),
        FLinearColor(0.9f, 0.9f, 0.9f, 0.85f),
        FMath::Max(20.0f, Canvas->SizeX - 360.0f),
        Canvas->SizeY - 34.0f,
        Font,
        1.0f);
}

void AGarageHUD::NotifyHitBoxClick(FName BoxName)
{
    Super::NotifyHitBoxClick(BoxName);

    ABikePawn* Bike = Cast<ABikePawn>(GetOwningPawn());
    if (!Bike)
    {
        return;
    }

    if (BoxName == TEXT("ToggleGarage"))
    {
        Bike->ToggleGarageMode();
        return;
    }

    const FString NameStr = BoxName.ToString();
    int32 Index = INDEX_NONE;
    int32 Direction = 0;

    if (NameStr.StartsWith(TEXT("Prev_")))
    {
        Index = FCString::Atoi(*NameStr.Mid(5));
        Direction = -1;
    }
    else if (NameStr.StartsWith(TEXT("Next_")))
    {
        Index = FCString::Atoi(*NameStr.Mid(5));
        Direction = 1;
    }

    if (Direction != 0 && Index >= 0 && Index < UE_ARRAY_COUNT(GModSlots))
    {
        Bike->CyclePartInSlot(GModSlots[Index].Slot, Direction);
    }
}
