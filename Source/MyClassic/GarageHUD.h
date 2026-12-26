#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "GarageHUD.generated.h"

/** Minimal zero-asset HUD displaying live speed and modded bike specs. */
UCLASS()
class MYCLASSIC_API AGarageHUD : public AHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;
};
