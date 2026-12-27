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
    const FLinearColor Gold(1.0f, 0.78f, 0.24f, 1.0f);

    auto DrawButton = [&](float X, float Y, float W, float H, const FString& Label, const FName& HitName, const FLinearColor& Bg)
    {
        DrawRect(Bg, X, Y, W, H);
        float TW = 0.0f, TH = 0.0f;
        Canvas->StrLen(Font, Label, TW, TH);
        DrawText(Label, FLinearColor::White, X + (W - TW) * 0.5f, Y + (H - TH) * 0.5f, Font, 1.0f);
        AddHitBox(FVector2D(X, Y), FVector2D(W, H), HitName, true);
    };

    const FString WorldName = GetWorld() ? GetWorld()->GetMapName() : FString();
    const bool bInGhats = WorldName.Contains(TEXT("WesternGhats"));

    if (!Bike->IsGarageMode())
    {
        DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.78f), 20.0f, 20.0f, 320.0f, 134.0f);
        DrawRect(Gold, 20.0f, 20.0f, 320.0f, 3.0f);
        DrawText(FString::Printf(TEXT("SPEED: %.0f km/h"), Bike->GetSpeedKmh()), Gold, 34.0f, 32.0f, Font, 1.2f);
        DrawText(FString::Printf(TEXT("%.1f kg  |  %.1f Nm  |  %.1f bhp"), Stats.WeightKg, Stats.TorqueNm, Stats.PeakPowerBhp), FLinearColor(0.88f, 0.92f, 0.96f), 34.0f, 58.0f, Font, 1.0f);
        DrawText(FString::Printf(TEXT("Thump: %.2fx   |   Space = Brake"), Stats.ExhaustPitch), FLinearColor(0.72f, 0.76f, 0.82f), 34.0f, 78.0f, Font, 0.95f);
        DrawButton(34.0f, 106.0f, 138.0f, 28.0f, TEXT("MODS (G)"), TEXT("ToggleGarage"), FLinearColor(0.16f, 0.38f, 0.68f, 0.95f));
        if (bInGhats)
        {
            DrawButton(182.0f, 106.0f, 144.0f, 28.0f, TEXT("GARAGE MAP"), TEXT("GoGarage"), FLinearColor(0.45f, 0.28f, 0.14f, 0.95f));
        }
        return;
    }

    const float PanelX = 20.0f;
    const float PanelY = 20.0f;
    const float PanelW = 420.0f;
    const float RowH = 26.0f;
    const float PanelH = 192.0f + UE_ARRAY_COUNT(GModSlots) * RowH;

    DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.82f), PanelX, PanelY, PanelW, PanelH);
    DrawRect(Gold, PanelX, PanelY, PanelW, 3.0f);
    DrawText(TEXT("myclassic  —  GARAGE & MOD BUILDER"), Gold, PanelX + 16.0f, PanelY + 14.0f, Font, 1.15f);
    DrawText(
        FString::Printf(TEXT("%.1f kg  |  %.1f Nm  |  %.1f bhp  |  Thump %.2fx"),
            Stats.WeightKg, Stats.TorqueNm, Stats.PeakPowerBhp, Stats.ExhaustPitch),
        FLinearColor(0.86f, 0.91f, 0.97f), PanelX + 16.0f, PanelY + 39.0f, Font, 1.0f);
    DrawRect(FLinearColor(1.0f, 1.0f, 1.0f, 0.12f), PanelX + 16.0f, PanelY + 60.0f, PanelW - 32.0f, 1.0f);

    float Y = PanelY + 70.0f;
    for (int32 i = 0; i < UE_ARRAY_COUNT(GModSlots); ++i)
    {
        const FSlotRow& Row = GModSlots[i];
        DrawText(Row.Label, FLinearColor(0.75f, 0.78f, 0.82f), PanelX + 16.0f, Y + 4.0f, Font, 1.0f);

        const FName PrevName(*FString::Printf(TEXT("Prev_%d"), i));
        const FName NextName(*FString::Printf(TEXT("Next_%d"), i));
        DrawButton(PanelX + 128.0f, Y, 26.0f, 22.0f, TEXT("<"), PrevName, FLinearColor(0.20f, 0.22f, 0.27f, 0.95f));
        DrawText(Bike->GetEquippedPartDisplayName(Row.Slot).ToString(), FLinearColor::White, PanelX + 164.0f, Y + 4.0f, Font, 0.95f);
        DrawButton(PanelX + PanelW - 42.0f, Y, 26.0f, 22.0f, TEXT(">"), NextName, FLinearColor(0.20f, 0.22f, 0.27f, 0.95f));
        Y += RowH;
    }

    DrawButton(PanelX + 16.0f, Y + 12.0f, PanelW - 32.0f, 34.0f, TEXT("RIDE WESTERN GHATS"), TEXT("GoGhats"), FLinearColor(0.13f, 0.56f, 0.30f, 0.96f));
    DrawButton(PanelX + 16.0f, Y + 52.0f, PanelW - 32.0f, 28.0f, TEXT("TEST RIDE HERE  (G)"), TEXT("ToggleGarage"), FLinearColor(0.16f, 0.38f, 0.68f, 0.94f));

    const FString Hint = TEXT("Drag mouse to orbit   |   Scroll to zoom   |   G = Ride");
    float HW = 0.0f, HH = 0.0f;
    Canvas->StrLen(Font, Hint, HW, HH);
    const float HintX = FMath::Max(20.0f, Canvas->SizeX - HW - 34.0f);
    const float HintY = Canvas->SizeY - 38.0f;
    DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.65f), HintX - 10.0f, HintY - 5.0f, HW + 20.0f, HH + 10.0f);
    DrawText(Hint, FLinearColor(0.92f, 0.94f, 0.97f), HintX, HintY, Font, 1.0f);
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
    if (BoxName == TEXT("GoGhats"))
    {
        Bike->TravelToLevel(TEXT("L_WesternGhats"), true);
        return;
    }
    if (BoxName == TEXT("GoGarage"))
    {
        Bike->TravelToLevel(TEXT("L_Garage"), false);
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
