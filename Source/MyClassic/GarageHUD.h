#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "GarageHUD.generated.h"

/** Zero-asset clickable Garage Mod Builder and Ride telemetry HUD via UCanvas hitboxes. */
UCLASS()
class MYCLASSIC_API AGarageHUD : public AHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;
    virtual void NotifyHitBoxClick(FName BoxName) override;

private:
    bool bShowControls = false;
    bool bShowSettings = false;
    bool bShowRebind = false;
    int32 RebindCycleIdx = 0;
    FString RebindStatus;
};
