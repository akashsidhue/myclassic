#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "RiderAnimInstance.generated.h"

/** Plain thread-safe snapshot passed from ABikePawn -> URiderAnimInstance -> FRiderAnimInstanceProxy. */
USTRUCT(BlueprintType)
struct FRiderIkState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    FVector HipTargetCS = FVector(-31.0f, 0.0f, 92.5f);

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    FVector GripLeftCS = FVector(23.5f, -31.5f, 111.5f);

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    FVector GripRightCS = FVector(23.5f, 31.5f, 111.5f);

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    FVector PegLeftCS = FVector(2.0f, -22.5f, 35.0f);

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    FVector PegRightCS = FVector(2.0f, 22.5f, 35.0f);

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    FVector LeftFootDownCS = FVector(-14.0f, -38.0f, 7.0f);

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    float FootDownAlpha = 1.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    float TorsoPitchDeg = 8.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    float TorsoYawDeg = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    float LeanRollDeg = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    float HeadYawDeg = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Rider|IK")
    float FingerCurlDeg = 52.0f;
};

USTRUCT()
struct FRiderAnimInstanceProxy : public FAnimInstanceProxy
{
    GENERATED_BODY()

    FRiderAnimInstanceProxy() = default;
    explicit FRiderAnimInstanceProxy(UAnimInstance* InInstance) : FAnimInstanceProxy(InInstance) {}

    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
    virtual bool Evaluate(FPoseContext& Output) override;

    FRiderIkState PoseState;
};

/**
 * C++ procedural Two-Bone IK AnimInstance for SK_Rider_MPFB (B4/B5).
 * Drives hips, spine lean, head turn, elbow/knee pole-target TwoBoneIK, hand wrap/finger curl,
 * and smooth left foot-down below ~3 km/h — with zero AnimBP binary dependency.
 */
UCLASS(Transient, Blueprintable)
class MYCLASSIC_API URiderAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rider|IK")
    FRiderIkState IkState;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FRiderAnimInstanceProxy(this); }
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override { delete InProxy; }

private:
    friend struct FRiderAnimInstanceProxy;
};
