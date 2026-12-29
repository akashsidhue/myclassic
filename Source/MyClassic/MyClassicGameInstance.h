#pragma once

#include "CoreMinimal.h"
#include "Engine/GameInstance.h"
#include "BikeModTypes.h"
#include "MyClassicGameInstance.generated.h"

/** Survives OpenLevel so the exact modded bike travels between L_Garage and open-world regions. */
UCLASS()
class MYCLASSIC_API UMyClassicGameInstance : public UGameInstance
{
    GENERATED_BODY()

public:
    virtual void Init() override;

    UFUNCTION(BlueprintCallable, Category = "Bike|Save")
    void SaveUserState() const;

    UFUNCTION(BlueprintCallable, Category = "Bike|Save")
    void LoadUserState();

    /** Saved part ID per slot (NAME_None means optional slot explicitly removed). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Mods")
    TMap<EBikePartSlot, FName> SavedPartIds;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Garage")
    bool bStartInRideMode = false;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Video")
    bool bMotionBlurEnabled = true;

    /** 0=GoldenHour, 1=Dusk, 2=Night, 3=Dawn, 4=Noon */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|Atmosphere")
    int32 TimeOfDayIndex = 0;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Atmosphere")
    bool bMonsoonEnabled = false;

    UPROPERTY(BlueprintReadWrite, Category = "Bike|Lights")
    bool bHeadlampEnabled = false;

    /** Toggle grip, lean, brake & ABS extras on the Ride HUD (#77). */
    UPROPERTY(BlueprintReadWrite, Category = "Bike|HUD")
    bool bShowTelemetryExtras = true;
};
