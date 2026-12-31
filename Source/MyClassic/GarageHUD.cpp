#include "GarageHUD.h"

#include "BikePawn.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GhatRoadActor.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"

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

    // Resolution-aware UI scale for 1080p / 1440p pause & controls overlays (#83).
    const float UIScale = FMath::Clamp(Canvas->SizeY / 720.0f, 1.0f, 2.0f);
    if (Bike->IsPaused())
    {
        DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.58f), 0.0f, 0.0f, Canvas->SizeX, Canvas->SizeY);
        if (bShowControls)
        {
            const float W = 540.0f * UIScale;
            const float H = 430.0f * UIScale;
            const float X = (Canvas->SizeX - W) * 0.5f;
            const float Y = (Canvas->SizeY - H) * 0.5f;
            DrawRect(FLinearColor(0.04f, 0.045f, 0.055f, 0.96f), X, Y, W, H);
            DrawRect(Gold, X, Y, W, 3.0f * UIScale);
            DrawText(TEXT("CONTROLS"), Gold, X + 22.0f * UIScale, Y + 18.0f * UIScale, Font, 1.25f * UIScale);
            static const TCHAR* Lines[] = {
                TEXT("W / S (Up / Down)   Throttle / Rear Brake & Walk Back"),
                TEXT("A / D (Left / Right)  Lean & Steer"),
                TEXT("Space                 Front Brake"),
                TEXT("E / Q                 Shift Up / Down (G1-G5, N)"),
                TEXT("Left Shift            Manual Clutch (free-rev)"),
                TEXT("T                     Toggle Auto-Shift"),
                TEXT("B                     Toggle Dual-Channel ABS"),
                TEXT("F                     Horn"),
                TEXT("P                     Refuel & Rest at Chai Tapri"),
                TEXT("G                     Toggle Garage / Ride Mode"),
                TEXT("H / N / R             Headlamp (Off/Lo/Hi) / Time / Monsoon"),
                TEXT("Z / X / I             Left / Right Indicator / Restart (Stall)"),
                TEXT("V / K                 Cockpit View / Reset Checkpoint Timer"),
                TEXT("O / L                 Rear-View Mirror / Chai & Mail Mission"),
                TEXT("M                     Toggle Motion Blur"),
                TEXT("Backspace             Recover Bike / Skip Replay"),
                TEXT("Esc                   Pause / Resume"),
                TEXT("Mouse Drag / Scroll   Orbit / Zoom Camera"),
            };
            float LY = Y + 54.0f * UIScale;
            for (const TCHAR* Line : Lines)
            {
                DrawText(Line, FLinearColor(0.88f, 0.90f, 0.94f), X + 22.0f * UIScale, LY, Font, 0.88f * UIScale);
                LY += 19.5f * UIScale;
            }
            DrawButton(X + 22.0f * UIScale, Y + H - 48.0f * UIScale, 160.0f * UIScale, 32.0f * UIScale, TEXT("BACK"), TEXT("PauseBack"), FLinearColor(0.16f, 0.38f, 0.68f, 0.96f));
            DrawButton(X + 196.0f * UIScale, Y + H - 48.0f * UIScale, 190.0f * UIScale, 32.0f * UIScale, TEXT("REBIND KEYS"), TEXT("PauseRebind"), FLinearColor(0.28f, 0.32f, 0.38f, 0.96f));
        }
        else if (bShowRebind)
        {
            const float W = 470.0f * UIScale;
            const float H = 430.0f * UIScale;
            const float X = (Canvas->SizeX - W) * 0.5f;
            const float Y = (Canvas->SizeY - H) * 0.5f;
            DrawRect(FLinearColor(0.04f, 0.045f, 0.055f, 0.96f), X, Y, W, H);
            DrawRect(Gold, X, Y, W, 3.0f * UIScale);
            DrawText(TEXT("REBIND KEYS (No Duplicates)"), Gold, X + 22.0f * UIScale, Y + 16.0f * UIScale, Font, 1.15f * UIScale);
            static const struct { const TCHAR* Action; const TCHAR* Label; } Actions[] = {
                {TEXT("ShiftUp"), TEXT("Shift Up")},
                {TEXT("ShiftDown"), TEXT("Shift Down")},
                {TEXT("ToggleHeadlamp"), TEXT("Headlamp")},
                {TEXT("Horn"), TEXT("Horn")},
                {TEXT("ToggleCameraView"), TEXT("Cockpit View")},
                {TEXT("IndicatorLeft"), TEXT("Left Signal")},
                {TEXT("IndicatorRight"), TEXT("Right Signal")},
                {TEXT("ToggleMirror"), TEXT("Rear Mirror")},
                {TEXT("ToggleMission"), TEXT("Mission")},
            };
            float RY = Y + 54.0f * UIScale;
            for (int32 i = 0; i < UE_ARRAY_COUNT(Actions); ++i)
            {
                DrawText(Actions[i].Label, FLinearColor::White, X + 22.0f * UIScale, RY + 5.0f * UIScale, Font, 0.92f * UIScale);
                DrawButton(X + W - 180.0f * UIScale, RY, 158.0f * UIScale, 26.0f * UIScale,
                    FString::Printf(TEXT("%s  [Cycle]"), *ABikePawn::GetActionKeyLabel(Actions[i].Action)),
                    FName(*FString::Printf(TEXT("Rebind_%d"), i)), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
                RY += 33.0f * UIScale;
            }
            if (!RebindStatus.IsEmpty())
            {
                DrawText(RebindStatus, Gold, X + 22.0f * UIScale, Y + H - 72.0f * UIScale, Font, 0.86f * UIScale);
            }
            DrawButton(X + 22.0f * UIScale, Y + H - 44.0f * UIScale, 160.0f * UIScale, 30.0f * UIScale, TEXT("BACK"), TEXT("PauseBack"), FLinearColor(0.16f, 0.38f, 0.68f, 0.96f));
        }
        else if (bShowSettings)
        {
            const float W = 450.0f * UIScale;
            const float H = 610.0f * UIScale;
            const float X = (Canvas->SizeX - W) * 0.5f;
            const float Y = (Canvas->SizeY - H) * 0.5f;
            DrawRect(FLinearColor(0.04f, 0.045f, 0.055f, 0.96f), X, Y, W, H);
            DrawRect(Gold, X, Y, W, 3.0f * UIScale);
            DrawText(TEXT("SETTINGS"), Gold, X + 22.0f * UIScale, Y + 16.0f * UIScale, Font, 1.25f * UIScale);
            float SY = Y + 52.0f * UIScale;
            const float RowH = 34.0f * UIScale;
            // Units (#36)
            DrawButton(X + 22.0f * UIScale, SY, W - 44.0f * UIScale, 26.0f * UIScale,
                Bike->IsUsingMph() ? TEXT("SPEED UNITS: mph") : TEXT("SPEED UNITS: km/h"),
                TEXT("SetUnits"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            SY += RowH;
            // Steering sensitivity (#36) & self-centering assist (F3)
            DrawText(FString::Printf(TEXT("STEER SENS: %.1fx"), Bike->GetSteerSensitivity()), FLinearColor::White, X + 22.0f * UIScale, SY + 5.0f * UIScale, Font, 0.92f * UIScale);
            DrawButton(X + W - 122.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("-"), TEXT("SetSteerDec"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            DrawButton(X + W - 68.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("+"), TEXT("SetSteerInc"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            SY += RowH;
            DrawText(FString::Printf(TEXT("STEER ASSIST: %.1fx"), Bike->GetSteerAssist()), FLinearColor::White, X + 22.0f * UIScale, SY + 5.0f * UIScale, Font, 0.92f * UIScale);
            DrawButton(X + W - 122.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("-"), TEXT("SetAssistDec"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            DrawButton(X + W - 68.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("+"), TEXT("SetAssistInc"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            SY += RowH;
            // Camera distance (#36)
            DrawText(FString::Printf(TEXT("CAM DIST: %.0f cm"), Bike->GetCameraDistanceCm()), FLinearColor::White, X + 22.0f * UIScale, SY + 5.0f * UIScale, Font, 0.92f * UIScale);
            DrawButton(X + W - 122.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("-"), TEXT("SetCamDec"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            DrawButton(X + W - 68.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("+"), TEXT("SetCamInc"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            SY += RowH;
            // Audio volume sliders (#69)
            DrawText(FString::Printf(TEXT("ENGINE VOL: %.0f%%"), Bike->GetEngineVolume() * 100.0f), FLinearColor::White, X + 22.0f * UIScale, SY + 5.0f * UIScale, Font, 0.92f * UIScale);
            DrawButton(X + W - 122.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("-"), TEXT("SetEngVolDec"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            DrawButton(X + W - 68.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("+"), TEXT("SetEngVolInc"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            SY += RowH;
            DrawText(FString::Printf(TEXT("EFFECTS VOL: %.0f%%"), Bike->GetEffectsVolume() * 100.0f), FLinearColor::White, X + 22.0f * UIScale, SY + 5.0f * UIScale, Font, 0.92f * UIScale);
            DrawButton(X + W - 122.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("-"), TEXT("SetSfxVolDec"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            DrawButton(X + W - 68.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("+"), TEXT("SetSfxVolInc"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            SY += RowH;
            DrawText(FString::Printf(TEXT("AMBIENCE VOL: %.0f%%"), Bike->GetAmbienceVolume() * 100.0f), FLinearColor::White, X + 22.0f * UIScale, SY + 5.0f * UIScale, Font, 0.92f * UIScale);
            DrawButton(X + W - 122.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("-"), TEXT("SetAmbVolDec"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            DrawButton(X + W - 68.0f * UIScale, SY, 46.0f * UIScale, 25.0f * UIScale, TEXT("+"), TEXT("SetAmbVolInc"), FLinearColor(0.22f, 0.24f, 0.29f, 0.96f));
            SY += RowH;
            // F17 individual off-toggles (two compact columns)
            const float HalfW = (W - 52.0f * UIScale) * 0.5f;
            DrawButton(X + 22.0f * UIScale, SY, HalfW, 26.0f * UIScale, Bike->IsCameraShakeEnabled() ? TEXT("CAM SHAKE: ON") : TEXT("CAM SHAKE: OFF"), TEXT("SetCamShake"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            DrawButton(X + 30.0f * UIScale + HalfW, SY, HalfW, 26.0f * UIScale, Bike->IsCameraLeanEnabled() ? TEXT("CAM LEAN: ON") : TEXT("CAM LEAN: OFF"), TEXT("SetCamLean"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            SY += RowH;
            DrawButton(X + 22.0f * UIScale, SY, HalfW, 26.0f * UIScale, Bike->IsDynamicFovEnabled() ? TEXT("FOV CHANGE: ON") : TEXT("FOV CHANGE: OFF"), TEXT("SetDynFov"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            DrawButton(X + 30.0f * UIScale + HalfW, SY, HalfW, 26.0f * UIScale, Bike->IsVibrationEnabled() ? TEXT("VIBRATION: ON") : TEXT("VIBRATION: OFF"), TEXT("SetVib"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            SY += RowH;
            DrawButton(X + 22.0f * UIScale, SY, HalfW, 26.0f * UIScale, Bike->IsMotionBlurEnabled() ? TEXT("MOTION BLUR: ON") : TEXT("MOTION BLUR: OFF"), TEXT("SetMBlur"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            DrawButton(X + 30.0f * UIScale + HalfW, SY, HalfW, 26.0f * UIScale, Bike->IsShowingTelemetryExtras() ? TEXT("HUD EXTRAS: ON") : TEXT("HUD EXTRAS: OFF"), TEXT("PauseHudExtras"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            SY += RowH;
            // Manual clutch (#12/#13)
            DrawButton(X + 22.0f * UIScale, SY, W - 44.0f * UIScale, 26.0f * UIScale,
                Bike->IsManualClutchEnabled() ? TEXT("CLUTCH MODE: MANUAL (I=Restart)") : TEXT("CLUTCH MODE: AUTO (Beginner)"),
                TEXT("SetClutch"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            SY += RowH;
            // Graphics preset (#89)
            DrawButton(X + 22.0f * UIScale, SY, W - 44.0f * UIScale, 26.0f * UIScale,
                FString::Printf(TEXT("GRAPHICS PRESET: %s"), *Bike->GetGraphicsPresetLabel()),
                TEXT("SetGraphics"), FLinearColor(0.20f, 0.24f, 0.30f, 0.96f));
            DrawButton(X + 22.0f * UIScale, Y + H - 44.0f * UIScale, 160.0f * UIScale, 30.0f * UIScale, TEXT("BACK"), TEXT("PauseBack"), FLinearColor(0.16f, 0.38f, 0.68f, 0.96f));
        }
        else
        {
            const float W = 340.0f * UIScale;
            const float H = 340.0f * UIScale;
            const float X = (Canvas->SizeX - W) * 0.5f;
            const float Y = (Canvas->SizeY - H) * 0.5f;
            DrawRect(FLinearColor(0.04f, 0.045f, 0.055f, 0.96f), X, Y, W, H);
            DrawRect(Gold, X, Y, W, 3.0f * UIScale);
            DrawText(TEXT("PAUSED"), Gold, X + 24.0f * UIScale, Y + 18.0f * UIScale, Font, 1.35f * UIScale);
            DrawButton(X + 24.0f * UIScale, Y + 64.0f * UIScale, W - 48.0f * UIScale, 38.0f * UIScale, TEXT("RESUME  (Esc)"), TEXT("PauseResume"), FLinearColor(0.13f, 0.56f, 0.30f, 0.96f));
            DrawButton(X + 24.0f * UIScale, Y + 114.0f * UIScale, W - 48.0f * UIScale, 38.0f * UIScale, TEXT("CONTROLS"), TEXT("PauseControls"), FLinearColor(0.16f, 0.38f, 0.68f, 0.96f));
            DrawButton(X + 24.0f * UIScale, Y + 164.0f * UIScale, W - 48.0f * UIScale, 38.0f * UIScale, TEXT("SETTINGS"), TEXT("PauseSettings"), FLinearColor(0.28f, 0.32f, 0.38f, 0.96f));
            DrawButton(X + 24.0f * UIScale, Y + 214.0f * UIScale, W - 48.0f * UIScale, 38.0f * UIScale, bInGhats ? TEXT("GARAGE MAP") : TEXT("RIDE GHATS"), bInGhats ? TEXT("GoGarage") : TEXT("GoGhats"), FLinearColor(0.45f, 0.28f, 0.14f, 0.96f));
            DrawButton(X + 24.0f * UIScale, Y + 264.0f * UIScale, W - 48.0f * UIScale, 38.0f * UIScale, TEXT("QUIT GAME"), TEXT("PauseQuit"), FLinearColor(0.62f, 0.12f, 0.10f, 0.96f));
        }
        return;
    }
    bShowControls = false;
    bShowSettings = false;
    bShowRebind = false;

    if (!Bike->IsGarageMode())
    {
        // Zero-VRAM diagonal monsoon rain streaks tilted slightly by bike speed & lean.
        if (Bike->IsMonsoonEnabled() && GetWorld())
        {
            const float Time = GetWorld()->GetTimeSeconds();
            const float WindX = -14.0f - Bike->GetSpeedKmh() * 0.16f + Bike->GetLeanAngleDeg() * 0.35f;
            const FLinearColor DropCol(0.76f, 0.85f, 0.98f, 0.24f);
            for (int32 i = 0; i < 110; ++i)
            {
                const float SeedX = FMath::Frac(FMath::Sin(i * 12.9898f) * 43758.5453f);
                const float SeedY = FMath::Frac(FMath::Sin(i * 78.233f) * 24634.6345f);
                const float Speed = 1.15f + 0.55f * FMath::Frac(i * 0.37f);
                const float X = FMath::Fmod(SeedX * Canvas->SizeX + Time * WindX * 14.0f * Speed + Canvas->SizeX * 4.0f, Canvas->SizeX);
                const float Y = FMath::Fmod(SeedY * Canvas->SizeY + Time * 920.0f * Speed, Canvas->SizeY);
                DrawLine(X, Y, X + WindX * 0.65f, Y + 24.0f + 10.0f * (Speed - 1.0f), DropCol, 1.15f);
            }
        }

        const bool bShowExtras = Bike->IsShowingTelemetryExtras();
        if (Bike->IsPhotoMode())
        {
            const FString Bar = Bike->ShouldShowPhotoSavedToast()
                ? TEXT("PHOTO SAVED!  |  Mouse: Orbit / Zoom  |  F12: Save PNG  |  C: Exit")
                : TEXT("PHOTO MODE  |  Mouse: Orbit / Zoom  |  F12: Save PNG  |  C: Exit");
            float PW = 0.0f, PH = 0.0f;
            Canvas->StrLen(Font, Bar, PW, PH);
            const float BX = (Canvas->SizeX - PW * UIScale) * 0.5f;
            const float BY = Canvas->SizeY - 48.0f * UIScale;
            DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.80f), BX - 18.0f * UIScale, BY - 8.0f * UIScale, PW * UIScale + 36.0f * UIScale, PH * UIScale + 16.0f * UIScale);
            DrawText(Bar, Bike->ShouldShowPhotoSavedToast() ? Gold : FLinearColor(0.90f, 0.92f, 0.95f), BX, BY, Font, UIScale);
            return;
        }
        const FString GearStr = Bike->GetCurrentGear() == 0 ? TEXT("N") : FString::FromInt(Bike->GetCurrentGear());
        const FString AutoTag = Bike->IsAutoShiftEnabled() ? TEXT(" AUTO") : TEXT("");
        const FString ClutchTag = Bike->IsEngineStalled() ? TEXT(" STALL(I)") : (Bike->IsClutchHeld() ? TEXT(" CL") : TEXT(""));
        const float DispSpeed = Bike->IsUsingMph() ? Bike->GetSpeedKmh() * 0.621371f : Bike->GetSpeedKmh();
        const TCHAR* UnitStr = Bike->IsUsingMph() ? TEXT("mph") : TEXT("km/h");
        // RPM bar (minimum 5% idle fill so 1050 RPM never looks dead/broken)
        const float RpmFrac = FMath::Clamp(0.05f + 0.95f * ((Bike->GetEngineRpm() - 1050.0f) / 5450.0f), 0.05f, 1.0f);
        const FLinearColor RpmColor = RpmFrac > 0.88f ? FLinearColor(0.95f, 0.22f, 0.18f)
            : (RpmFrac > 0.72f ? FLinearColor(0.98f, 0.68f, 0.18f) : FLinearColor(0.28f, 0.78f, 0.45f));

        if (!bShowExtras)
        {
            // Minimal bottom-left corner HUD: Speed, Gear, RPM only (press Tab for telemetry/controls/buttons).
            const float MW = 216.0f * UIScale;
            const float MH = 68.0f * UIScale;
            const float MX = 24.0f * UIScale;
            const float MY = Canvas->SizeY - MH - 24.0f * UIScale;
            DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.86f), MX, MY, MW, MH);
            DrawRect(Gold, MX, MY, MW, 2.5f * UIScale);
            DrawText(FString::Printf(TEXT("%.0f %s  |  G%s%s"), DispSpeed, UnitStr, *GearStr, *ClutchTag),
                Gold, MX + 12.0f * UIScale, MY + 9.0f * UIScale, Font, 1.08f * UIScale);
            if (Bike->GetIndicatorState() != 0 && Bike->IsIndicatorBlinkOn())
            {
                const FLinearColor Amber(1.0f, 0.65f, 0.08f, 1.0f);
                DrawText(Bike->GetIndicatorState() < 0 ? TEXT("<<<") : TEXT(">>>"),
                    Amber, MX + MW - 48.0f * UIScale, MY + 10.0f * UIScale, Font, 1.0f * UIScale);
            }
            DrawRect(FLinearColor(1.0f, 1.0f, 1.0f, 0.12f), MX + 12.0f * UIScale, MY + 36.0f * UIScale, MW - 24.0f * UIScale, 7.0f * UIScale);
            DrawRect(RpmColor, MX + 12.0f * UIScale, MY + 36.0f * UIScale, (MW - 24.0f * UIScale) * RpmFrac, 7.0f * UIScale);
            DrawText(FString::Printf(TEXT("RPM %.0f  |  Tab: Info  C: Photo  G: Mods"), Bike->GetEngineRpm()),
                FLinearColor(0.76f, 0.80f, 0.86f), MX + 12.0f * UIScale, MY + 47.0f * UIScale, Font, 0.72f * UIScale);
        }
        else
        {
            const float PX = 28.0f * UIScale;
            const float PY = 68.0f * UIScale;
            const float PW = 368.0f * UIScale;
            DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.94f), PX, PY, PW, 214.0f * UIScale);
            DrawRect(Gold, PX, PY, PW, 3.0f * UIScale);
            const FString LeanStr = FString::Printf(TEXT("  |  R%.0f° P%.0f°"), Bike->GetLeanAngleDeg(), Bike->GetPitchAngleDeg());
            DrawText(
                FString::Printf(TEXT("%.0f %s  |  G%s%s%s%s"),
                    DispSpeed, UnitStr, *GearStr, *AutoTag, *ClutchTag, *LeanStr),
                Gold, PX + 14.0f * UIScale, PY + 12.0f * UIScale, Font, 1.08f * UIScale);
            if (Bike->GetIndicatorState() != 0 && Bike->IsIndicatorBlinkOn())
            {
                const FLinearColor Amber(1.0f, 0.65f, 0.08f, 1.0f);
                DrawText(Bike->GetIndicatorState() < 0 ? TEXT("<<<") : TEXT(">>>"),
                    Amber, PX + PW - 68.0f * UIScale, PY + 12.0f * UIScale, Font, 1.1f * UIScale);
            }
            DrawRect(FLinearColor(1.0f, 1.0f, 1.0f, 0.12f), PX + 14.0f * UIScale, PY + 40.0f * UIScale, PW - 28.0f * UIScale, 8.0f * UIScale);
            DrawRect(RpmColor, PX + 14.0f * UIScale, PY + 40.0f * UIScale, (PW - 28.0f * UIScale) * RpmFrac, 8.0f * UIScale);

            const float GripPct = Bike->GetGripUsage();
            const FLinearColor GripColor = GripPct > 0.90f ? FLinearColor(0.95f, 0.22f, 0.18f)
                : (GripPct > 0.72f ? FLinearColor(0.98f, 0.68f, 0.18f) : FLinearColor(0.32f, 0.72f, 0.96f));
            const FString AbsTag = Bike->IsAbsEnabled() ? (Bike->IsAbsActive() ? TEXT(" ABS*") : TEXT(" ABS")) : TEXT(" NO-ABS");
            DrawText(
                FString::Printf(TEXT("RPM: %.0f  |  GRIP: %.0f%%  |  B:%s%s%s  |  %.1fL"),
                    Bike->GetEngineRpm(),
                    GripPct * 100.0f,
                    Bike->GetFrontBrakeForce() > 0.05f ? TEXT("F") : TEXT("-"),
                    Bike->GetRearBrakeForce() > 0.05f ? TEXT("R") : TEXT("-"),
                    *AbsTag,
                    Bike->GetFuelLiters()),
                GripColor, PX + 14.0f * UIScale, PY + 56.0f * UIScale, Font, 0.90f * UIScale);
            DrawRect(FLinearColor(1.0f, 1.0f, 1.0f, 0.12f), PX + 14.0f * UIScale, PY + 76.0f * UIScale, PW - 28.0f * UIScale, 6.0f * UIScale);
            DrawRect(GripColor, PX + 14.0f * UIScale, PY + 76.0f * UIScale, (PW - 28.0f * UIScale) * FMath::Clamp(GripPct, 0.0f, 1.0f), 6.0f * UIScale);

            // Condition counts down from 100% (mint) to 0% (wrecked), replacing ambiguous "DMG 100%".
            const float CondPct = FMath::Clamp((1.0f - Bike->GetBikeDamage()) * 100.0f, 0.0f, 100.0f);
            DrawText(
                FString::Printf(TEXT("%.1f kg | %.1f Nm | %.1f bhp | Cond %.0f%%%s%s"),
                    Stats.WeightKg, Stats.TorqueNm, Stats.PeakPowerBhp, CondPct,
                    Bike->GetBikeDirt() > 0.05f ? *FString::Printf(TEXT(" | DIRT %.0f%%"), Bike->GetBikeDirt() * 100.0f) : TEXT(""),
                    Bike->GetBikeWetness() > 0.05f ? *FString::Printf(TEXT(" | WET %.0f%%"), Bike->GetBikeWetness() * 100.0f) : TEXT("")),
                FLinearColor(0.84f, 0.88f, 0.94f), PX + 14.0f * UIScale, PY + 90.0f * UIScale, Font, 0.86f * UIScale);
            const TCHAR* SurfTag = TEXT("DRY");
            switch (Bike->GetCurrentSurface())
            {
                case ERoadSurface::WetAsphalt: SurfTag = TEXT("WET"); break;
                case ERoadSurface::Gravel:     SurfTag = TEXT("GRV"); break;
                case ERoadSurface::Grass:      SurfTag = TEXT("GRS"); break;
                default: break;
            }
            const TCHAR* HlTag = TEXT("OFF");
            if (Bike->GetHeadlampMode() == 1) { HlTag = TEXT("LO"); }
            else if (Bike->GetHeadlampMode() == 2) { HlTag = TEXT("HI"); }
            DrawText(
                FString::Printf(TEXT("%s  |  %s  |  HL:%s  |  MB:%s  |  [Tab] Hide"),
                    *Bike->GetTimeOfDayLabel(),
                    SurfTag,
                    HlTag,
                    Bike->IsMotionBlurEnabled() ? TEXT("ON") : TEXT("OFF")),
                FLinearColor(0.76f, 0.86f, 0.98f), PX + 14.0f * UIScale, PY + 110.0f * UIScale, Font, 0.84f * UIScale);
            DrawText(TEXT("W/S Gas/R | A/D Lean | Space F-Brk | E/Q Shift | LShift Clt"), FLinearColor(0.68f, 0.72f, 0.78f), PX + 14.0f * UIScale, PY + 128.0f * UIScale, Font, 0.72f * UIScale);
            DrawText(TEXT("T Auto | B ABS | M Blur | N Time | R Rain | H Beam | Z/X Ind | F Horn | O Mir | L Msn"), FLinearColor(0.68f, 0.72f, 0.78f), PX + 14.0f * UIScale, PY + 144.0f * UIScale, Font, 0.68f * UIScale);

            DrawButton(PX + 14.0f * UIScale, PY + 170.0f * UIScale, 156.0f * UIScale, 28.0f * UIScale, TEXT("MODS (G)"), TEXT("ToggleGarage"), FLinearColor(0.16f, 0.38f, 0.68f, 0.95f));
            if (bInGhats)
            {
                DrawButton(PX + 182.0f * UIScale, PY + 170.0f * UIScale, 172.0f * UIScale, 28.0f * UIScale, TEXT("GARAGE MAP"), TEXT("GoGarage"), FLinearColor(0.45f, 0.28f, 0.14f, 0.95f));
            }
        }
        if (bInGhats)
        {
            // Lightweight top-right UCanvas minimap showing ghat spline road & bike position (#82).
            if (const AGhatRoadActor* Road = Cast<AGhatRoadActor>(UGameplayStatics::GetActorOfClass(GetWorld(), AGhatRoadActor::StaticClass())))
            {
                TArray<FVector2D> Pts;
                Road->GetRoadPoints2D(Pts, 32);
                if (Pts.Num() >= 2)
                {
                    FVector2D MinP = Pts[0], MaxP = Pts[0];
                    for (const FVector2D& P : Pts)
                    {
                        MinP.X = FMath::Min(MinP.X, P.X); MinP.Y = FMath::Min(MinP.Y, P.Y);
                        MaxP.X = FMath::Max(MaxP.X, P.X); MaxP.Y = FMath::Max(MaxP.Y, P.Y);
                    }
                    // #13: Aspect-matched minimap height eliminates empty grey void above the road spline.
                    const float SpanX = FMath::Max(1000.0f, MaxP.X - MinP.X);
                    const float SpanY = FMath::Max(400.0f, MaxP.Y - MinP.Y);
                    const float MW = 176.0f * UIScale;
                    const float Pad = 12.0f * UIScale;
                    const float Scale = (MW - Pad * 2.0f) / SpanX;
                    const float MH = FMath::Clamp(SpanY * Scale + Pad * 2.0f, 54.0f * UIScale, MW);
                    const float MX = Canvas->SizeX - MW - 24.0f * UIScale;
                    const float MY = 24.0f * UIScale;
                    DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.86f), MX, MY, MW, MH);
                    DrawRect(Gold, MX, MY, MW, 2.0f * UIScale);
                    auto ToMap = [&](const FVector2D& W)
                    {
                        const float InnerH = SpanY * Scale;
                        const float BaseY = MY + (MH + InnerH) * 0.5f;
                        return FVector2D(MX + Pad + (W.X - MinP.X) * Scale, BaseY - (W.Y - MinP.Y) * Scale);
                    };
                    for (int32 i = 1; i < Pts.Num(); ++i)
                    {
                        const FVector2D A = ToMap(Pts[i - 1]);
                        const FVector2D B = ToMap(Pts[i]);
                        DrawLine(A.X, A.Y, B.X, B.Y, FLinearColor(0.76f, 0.80f, 0.86f, 0.90f), 2.5f * UIScale);
                    }
                    const FVector BLoc = Bike->GetActorLocation();
                    const FVector2D PlayerPt = ToMap(FVector2D(BLoc.X, BLoc.Y));
                    const FVector Fwd = Bike->GetActorForwardVector();
                    DrawLine(PlayerPt.X, PlayerPt.Y, PlayerPt.X + Fwd.X * 10.0f * UIScale, PlayerPt.Y - Fwd.Y * 10.0f * UIScale, Gold, 2.0f * UIScale);
                    DrawRect(Gold, PlayerPt.X - 3.5f * UIScale, PlayerPt.Y - 3.5f * UIScale, 7.0f * UIScale, 7.0f * UIScale);
                }
                // #72 Animal hazard warning pill (45 m warning distance)
                if (Road->IsAnimalHazardAhead(Bike->GetActorLocation(), 45.0f))
                {
                    const FString Warn = TEXT("CAUTION: ANIMAL ON ROAD AHEAD");
                    float WW = 0.0f, WH = 0.0f;
                    Canvas->StrLen(Font, Warn, WW, WH);
                    const float ScW = WW * 0.96f * UIScale;
                    const float ScH = WH * 0.96f * UIScale;
                    const float WX = (Canvas->SizeX - ScW) * 0.5f;
                    const float WY = 128.0f * UIScale;
                    DrawRect(FLinearColor(0.75f, 0.42f, 0.02f, 0.92f), WX - 16.0f * UIScale, WY - 6.0f * UIScale, ScW + 32.0f * UIScale, ScH + 12.0f * UIScale);
                    DrawText(Warn, FLinearColor::White, WX, WY, Font, 0.96f * UIScale);
                }
            }
        }

        if (Bike->ShouldShowRefuelToast() || Bike->IsNearChaiTapri())
        {
            const FString Prompt = Bike->ShouldShowRefuelToast()
                ? TEXT("REFUELED 13.0L  —  CHAI BREAK!")
                : TEXT("CHAI TAPRI  |  Press P to Refuel & Rest");
            float TW2 = 0.0f, TH2 = 0.0f;
            Canvas->StrLen(Font, Prompt, TW2, TH2);
            const float BX = (Canvas->SizeX - TW2) * 0.5f;
            const float BY = Canvas->SizeY - 76.0f * UIScale;
            DrawRect(FLinearColor(0.12f, 0.09f, 0.04f, 0.90f), BX - 18.0f * UIScale, BY - 8.0f * UIScale, TW2 + 36.0f * UIScale, TH2 + 16.0f * UIScale);
            DrawText(Prompt, Gold, BX, BY, Font, 1.0f);
        }

        if (Bike->IsCrashReplayActive())
        {
            const FString RStr = TEXT("REPLAYING CRASH  |  Space / Enter / Backspace to Skip");
            float RW = 0.0f, RH = 0.0f;
            Canvas->StrLen(Font, RStr, RW, RH);
            const float ScW = RW * 1.05f * UIScale;
            const float RX = (Canvas->SizeX - ScW) * 0.5f;
            DrawRect(FLinearColor(0.08f, 0.14f, 0.28f, 0.90f), RX - 18.0f * UIScale, 78.0f * UIScale, ScW + 36.0f * UIScale, 32.0f * UIScale);
            DrawText(RStr, Gold, RX, 85.0f * UIScale, Font, 1.05f * UIScale);
        }
        else if (Bike->IsLowsideActive() || Bike->IsBumpFlashActive() || Bike->IsWobbleActive() || Bike->IsGripWarningActive() || Bike->IsPegScrapeActive())
        {
            FString Banner;
            FLinearColor BannerCol(0.82f, 0.45f, 0.05f, 0.86f);
            if (Bike->IsLowsideActive())
            {
                const ECrashState CS = Bike->GetCrashState();
                const TCHAR* Phase = (CS == ECrashState::Falling) ? TEXT("FALLING")
                    : (CS == ECrashState::Sliding ? TEXT("SLIDING") : TEXT("AT REST - RESETTING..."));
                Banner = FString::Printf(TEXT("CRASH @ %.0f km/h  |  %s  (Backspace=Now)"), Bike->GetLastImpactKmh(), Phase);
                BannerCol = FLinearColor(0.75f, 0.10f, 0.08f, 0.90f);
            }
            else if (Bike->IsWobbleActive())
            {
                Banner = TEXT("WOBBLE!  EASE OFF THROTTLE");
                BannerCol = FLinearColor(0.88f, 0.42f, 0.04f, 0.90f);
            }
            else if (Bike->IsGripWarningActive())
            {
                Banner = FString::Printf(TEXT("GRIP LIMIT %.0f%% — EASE OFF"), Bike->GetGripUsage() * 100.0f);
                BannerCol = FLinearColor(0.86f, 0.32f, 0.04f, 0.86f);
            }
            else if (Bike->IsPegScrapeActive())
            {
                Banner = TEXT("FOOTPEG SCRAPE!");
                BannerCol = FLinearColor(0.85f, 0.56f, 0.04f, 0.86f);
            }
            else
            {
                Banner = FString::Printf(TEXT("BUMP @ %.0f km/h"), Bike->GetLastImpactKmh());
            }
            float BW = 0.0f, BH = 0.0f;
            Canvas->StrLen(Font, Banner, BW, BH);
            const float ScW = BW * 1.15f * UIScale;
            const float ScH = BH * 1.15f * UIScale;
            const float BX = (Canvas->SizeX - ScW) * 0.5f;
            const float BY = 80.0f * UIScale;
            DrawRect(BannerCol, BX - 20.0f * UIScale, BY, ScW + 40.0f * UIScale, ScH + 18.0f * UIScale);
            DrawText(Banner, FLinearColor::White, BX, BY + 9.0f * UIScale, Font, 1.15f * UIScale);
        }

        // #74 Timed ghat checkpoint run pill (top-center in WesternGhats, scaled text width so BEST never overflows)
        if (bInGhats && (Bike->IsCheckpointRunActive() || Bike->GetCheckpointIndex() >= 4 || Bike->GetBestCheckpointTimeSec() > 0.0f))
        {
            const FString BestStr = Bike->GetBestCheckpointTimeSec() > 0.0f
                ? FString::Printf(TEXT(" | BEST %.1fs"), Bike->GetBestCheckpointTimeSec())
                : TEXT("");
            const FString CpStr = Bike->GetCheckpointIndex() >= 4
                ? FString::Printf(TEXT("FINISH %.1fs%s  (K=Retry)"), Bike->GetCheckpointElapsedSec(), *BestStr)
                : FString::Printf(TEXT("CP %d/4  |  %.1fs%s"), Bike->GetCheckpointIndex(), Bike->GetCheckpointElapsedSec(), *BestStr);
            float CW = 0.0f, CH = 0.0f;
            Canvas->StrLen(Font, CpStr, CW, CH);
            const float ScW = CW * UIScale;
            const float ScH = CH * UIScale;
            const float CX = (Canvas->SizeX - ScW) * 0.5f;
            DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.88f), CX - 16.0f * UIScale, 24.0f * UIScale, ScW + 32.0f * UIScale, ScH + 14.0f * UIScale);
            DrawText(CpStr, Gold, CX, 31.0f * UIScale, Font, 1.0f * UIScale);
        }

        // #41 Low-cost rear-view mirror HUD pill (toggled with O, off by default)
        if (Bike->IsMirrorEnabled() && Bike->GetMirrorRenderTarget())
        {
            const float MW = 200.0f * UIScale;
            const float MH = 96.0f * UIScale;
            const float MX = (Canvas->SizeX - MW) * 0.5f;
            const float MY = 58.0f * UIScale;
            DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.92f), MX - 3.0f * UIScale, MY - 3.0f * UIScale, MW + 6.0f * UIScale, MH + 6.0f * UIScale);
            DrawTextureSimple(Bike->GetMirrorRenderTarget(), MX, MY, MW / 160.0f, false);
            DrawText(TEXT("REAR (O)"), Gold, MX + 6.0f * UIScale, MY + 4.0f * UIScale, Font, 0.72f * UIScale);
        }

        // #75 Chai & Mail Run mission pill
        const FString MsnTxt = Bike->GetMissionObjectiveText();
        if (!MsnTxt.IsEmpty())
        {
            float MWt = 0.0f, MHt = 0.0f;
            Canvas->StrLen(Font, MsnTxt, MWt, MHt);
            const float ScW = MWt * 0.96f * UIScale;
            const float MX = (Canvas->SizeX - ScW) * 0.5f;
            const float MY = Canvas->SizeY - 108.0f * UIScale;
            DrawRect(FLinearColor(0.08f, 0.22f, 0.14f, 0.90f), MX - 16.0f * UIScale, MY - 6.0f * UIScale, ScW + 32.0f * UIScale, MHt * UIScale + 12.0f * UIScale);
            DrawText(MsnTxt, Gold, MX, MY, Font, 0.96f * UIScale);
        }

        // #80 Short dismissible first-ride tutorial bar
        if (Bike->ShouldShowTutorial())
        {
            const FString Tut = TEXT("FIRST RIDE:  W/S Gas & Rear Brk  |  A/D Lean  |  Space Front Brk  |  E/Q Gears  |  V Cockpit   [Enter to hide]");
            float TWt = 0.0f, THt = 0.0f;
            Canvas->StrLen(Font, Tut, TWt, THt);
            const float ScW = TWt * 0.92f * UIScale;
            const float ScH = THt * 0.92f * UIScale;
            const float TX = (Canvas->SizeX - ScW) * 0.5f;
            const float TY = Canvas->SizeY - 40.0f * UIScale;
            DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.88f), TX - 16.0f * UIScale, TY - 8.0f * UIScale, ScW + 32.0f * UIScale, ScH + 16.0f * UIScale);
            DrawText(Tut, FLinearColor(0.92f, 0.95f, 1.0f), TX, TY, Font, 0.92f * UIScale);
        }
        return;
    }

    const float PanelX = 20.0f * UIScale;
    const float PanelY = 20.0f * UIScale;
    const float PanelW = 468.0f * UIScale;
    const float RowH = 26.0f * UIScale;
    const float PanelH = 228.0f * UIScale + UE_ARRAY_COUNT(GModSlots) * RowH;

    DrawRect(FLinearColor(0.03f, 0.035f, 0.045f, 0.82f), PanelX, PanelY, PanelW, PanelH);
    DrawRect(Gold, PanelX, PanelY, PanelW, 3.0f * UIScale);
    DrawText(TEXT("myclassic  —  GARAGE & MOD BUILDER"), Gold, PanelX + 16.0f * UIScale, PanelY + 14.0f * UIScale, Font, 1.15f * UIScale);
    DrawText(
        FString::Printf(TEXT("%.1f kg  |  %.1f Nm  |  %.1f bhp  |  Thump %.2fx"),
            Stats.WeightKg, Stats.TorqueNm, Stats.PeakPowerBhp, Stats.ExhaustPitch),
        FLinearColor(0.86f, 0.91f, 0.97f), PanelX + 16.0f * UIScale, PanelY + 39.0f * UIScale, Font, 1.0f * UIScale);
    DrawRect(FLinearColor(1.0f, 1.0f, 1.0f, 0.12f), PanelX + 16.0f * UIScale, PanelY + 60.0f * UIScale, PanelW - 32.0f * UIScale, 1.0f * UIScale);

    float Y = PanelY + 70.0f * UIScale;
    for (int32 i = 0; i < UE_ARRAY_COUNT(GModSlots); ++i)
    {
        const FSlotRow& Row = GModSlots[i];
        DrawText(Row.Label, FLinearColor(0.75f, 0.78f, 0.82f), PanelX + 16.0f * UIScale, Y + 4.0f * UIScale, Font, 1.0f * UIScale);

        const FName PrevName(*FString::Printf(TEXT("Prev_%d"), i));
        const FName NextName(*FString::Printf(TEXT("Next_%d"), i));
        DrawButton(PanelX + 128.0f * UIScale, Y, 26.0f * UIScale, 22.0f * UIScale, TEXT("<"), PrevName, FLinearColor(0.20f, 0.22f, 0.27f, 0.95f));
        const FString DeltaTxt = Bike->GetEquippedPartDeltaText(Row.Slot);
        const FString PartLine = DeltaTxt.IsEmpty()
            ? Bike->GetEquippedPartDisplayName(Row.Slot).ToString()
            : FString::Printf(TEXT("%s  [%s]"), *Bike->GetEquippedPartDisplayName(Row.Slot).ToString(), *DeltaTxt);
        DrawText(PartLine, FLinearColor::White, PanelX + 162.0f * UIScale, Y + 4.0f * UIScale, Font, 0.88f * UIScale);
        DrawButton(PanelX + PanelW - 42.0f * UIScale, Y, 26.0f * UIScale, 22.0f * UIScale, TEXT(">"), NextName, FLinearColor(0.20f, 0.22f, 0.27f, 0.95f));
        Y += RowH;
    }

    DrawButton(PanelX + 16.0f * UIScale, Y + 12.0f * UIScale, PanelW - 32.0f * UIScale, 34.0f * UIScale, TEXT("RIDE WESTERN GHATS"), TEXT("GoGhats"), FLinearColor(0.13f, 0.56f, 0.30f, 0.96f));
    DrawButton(PanelX + 16.0f * UIScale, Y + 52.0f * UIScale, (PanelW - 42.0f * UIScale) * 0.5f, 28.0f * UIScale, TEXT("TEST RIDE (G)"), TEXT("ToggleGarage"), FLinearColor(0.16f, 0.38f, 0.68f, 0.94f));
    DrawButton(PanelX + 26.0f * UIScale + (PanelW - 42.0f * UIScale) * 0.5f, Y + 52.0f * UIScale, (PanelW - 42.0f * UIScale) * 0.5f, 28.0f * UIScale, TEXT("RESTORE STOCK"), TEXT("RestoreStock"), FLinearColor(0.45f, 0.26f, 0.14f, 0.94f));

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

    if (BoxName == TEXT("PauseResume"))
    {
        bShowControls = false;
        bShowSettings = false;
        Bike->SetPaused(false);
        return;
    }
    if (BoxName == TEXT("PauseControls"))
    {
        bShowControls = true;
        bShowSettings = false;
        bShowRebind = false;
        return;
    }
    if (BoxName == TEXT("PauseSettings"))
    {
        bShowSettings = true;
        bShowControls = false;
        bShowRebind = false;
        return;
    }
    if (BoxName == TEXT("PauseRebind"))
    {
        bShowRebind = true;
        bShowControls = false;
        bShowSettings = false;
        RebindStatus.Empty();
        return;
    }
    if (BoxName == TEXT("PauseBack"))
    {
        bShowControls = false;
        bShowSettings = false;
        bShowRebind = false;
        return;
    }
    if (BoxName.ToString().StartsWith(TEXT("Rebind_")))
    {
        static const TCHAR* ActionNames[] = {
            TEXT("ShiftUp"), TEXT("ShiftDown"), TEXT("ToggleHeadlamp"), TEXT("Horn"),
            TEXT("ToggleCameraView"), TEXT("IndicatorLeft"), TEXT("IndicatorRight"),
            TEXT("ToggleMirror"), TEXT("ToggleMission"),
        };
        static const FKey CandidateKeys[] = {
            EKeys::E, EKeys::Q, EKeys::H, EKeys::F, EKeys::V, EKeys::Z, EKeys::X, EKeys::O, EKeys::L,
            EKeys::U, EKeys::J, EKeys::Y, EKeys::C, EKeys::N, EKeys::One, EKeys::Two, EKeys::Three,
        };
        const int32 Idx = FCString::Atoi(*BoxName.ToString().Mid(7));
        if (Idx >= 0 && Idx < UE_ARRAY_COUNT(ActionNames))
        {
            const FName Act(ActionNames[Idx]);
            for (int32 Try = 0; Try < UE_ARRAY_COUNT(CandidateKeys); ++Try)
            {
                const FKey K = CandidateKeys[(++RebindCycleIdx) % UE_ARRAY_COUNT(CandidateKeys)];
                if (ABikePawn::RebindActionKey(Act, K))
                {
                    RebindStatus = FString::Printf(TEXT("Bound %s -> %s"), *Act.ToString(), *K.GetDisplayName().ToString());
                    break;
                }
            }
        }
        return;
    }
    if (BoxName == TEXT("SetUnits")) { Bike->ToggleSpeedUnits(); return; }
    if (BoxName == TEXT("SetSteerDec")) { Bike->AdjustSteerSensitivity(-0.1f); return; }
    if (BoxName == TEXT("SetSteerInc")) { Bike->AdjustSteerSensitivity(0.1f); return; }
    if (BoxName == TEXT("SetAssistDec")) { Bike->AdjustSteerAssist(-0.1f); return; }
    if (BoxName == TEXT("SetAssistInc")) { Bike->AdjustSteerAssist(0.1f); return; }
    if (BoxName == TEXT("SetCamShake")) { Bike->ToggleCameraShake(); return; }
    if (BoxName == TEXT("SetCamLean")) { Bike->ToggleCameraLean(); return; }
    if (BoxName == TEXT("SetDynFov")) { Bike->ToggleDynamicFov(); return; }
    if (BoxName == TEXT("SetVib")) { Bike->ToggleVibration(); return; }
    if (BoxName == TEXT("SetMBlur")) { Bike->ToggleMotionBlur(); return; }
    if (BoxName == TEXT("SetCamDec")) { Bike->AdjustCameraDistance(-25.0f); return; }
    if (BoxName == TEXT("SetCamInc")) { Bike->AdjustCameraDistance(25.0f); return; }
    if (BoxName == TEXT("SetEngVolDec")) { Bike->AdjustEngineVolume(-0.1f); return; }
    if (BoxName == TEXT("SetEngVolInc")) { Bike->AdjustEngineVolume(0.1f); return; }
    if (BoxName == TEXT("SetSfxVolDec")) { Bike->AdjustEffectsVolume(-0.1f); return; }
    if (BoxName == TEXT("SetSfxVolInc")) { Bike->AdjustEffectsVolume(0.1f); return; }
    if (BoxName == TEXT("SetAmbVolDec")) { Bike->AdjustAmbienceVolume(-0.1f); return; }
    if (BoxName == TEXT("SetAmbVolInc")) { Bike->AdjustAmbienceVolume(0.1f); return; }
    if (BoxName == TEXT("SetClutch")) { Bike->ToggleManualClutch(); return; }
    if (BoxName == TEXT("SetGraphics")) { Bike->CycleGraphicsPreset(); return; }
    if (BoxName == TEXT("PauseHudExtras"))
    {
        Bike->ToggleTelemetryExtras();
        return;
    }
    if (BoxName == TEXT("RestoreStock"))
    {
        Bike->RestoreStockBuild();
        return;
    }
    if (BoxName == TEXT("PauseQuit"))
    {
        UKismetSystemLibrary::QuitGame(GetWorld(), GetOwningPlayerController(), EQuitPreference::Quit, false);
        return;
    }
    if (BoxName == TEXT("ToggleGarage"))
    {
        Bike->ToggleGarageMode();
        return;
    }
    if (BoxName == TEXT("GoGhats"))
    {
        Bike->SetPaused(false);
        Bike->TravelToLevel(TEXT("L_WesternGhats"), true);
        return;
    }
    if (BoxName == TEXT("GoGarage"))
    {
        Bike->SetPaused(false);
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
