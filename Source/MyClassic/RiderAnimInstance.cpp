#include "RiderAnimInstance.h"

#include "Animation/AnimNodeBase.h"
#include "AnimationCoreLibrary.h"
#include "BonePose.h"
#include "TwoBoneIK.h"

void FRiderAnimInstanceProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
    FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
    if (const URiderAnimInstance* RiderAnim = Cast<URiderAnimInstance>(InAnimInstance))
    {
        PoseState = RiderAnim->IkState;
    }
}

static FCompactPoseBoneIndex FindCompactBone(const FBoneContainer& Bones, const FName Name)
{
    const int32 MeshIdx = Bones.GetPoseBoneIndexForBoneName(Name);
    return (MeshIdx != INDEX_NONE) ? Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIdx)) : FCompactPoseBoneIndex(INDEX_NONE);
}

static void RotateLocalBone(
    FCompactPose& LocalPose,
    const FCompactPoseBoneIndex Idx,
    const FQuat& Delta)
{
    if (!Idx.IsValid()) { return; }
    LocalPose[Idx].SetRotation((LocalPose[Idx].GetRotation() * Delta).GetNormalized());
}

static void SolveLimbTwoBoneIK(
    FCSPose<FCompactPose>& CSPose,
    const FCompactPoseBoneIndex RootIdx,
    const FCompactPoseBoneIndex JointIdx,
    const FCompactPoseBoneIndex EndIdx,
    const FVector& PoleTargetCS,
    const FVector& EffectorCS,
    bool bAllowStretch = false,
    float StartStretchRatio = 0.96f,
    float MaxStretchScale = 1.15f)
{
    if (!RootIdx.IsValid() || !JointIdx.IsValid() || !EndIdx.IsValid())
    {
        return;
    }
    FTransform RootCS = CSPose.GetComponentSpaceTransform(RootIdx);
    FTransform JointCS = CSPose.GetComponentSpaceTransform(JointIdx);
    FTransform EndCS = CSPose.GetComponentSpaceTransform(EndIdx);

    AnimationCore::SolveTwoBoneIK(RootCS, JointCS, EndCS, PoleTargetCS, EffectorCS, bAllowStretch, StartStretchRatio, MaxStretchScale);

    CSPose.SetComponentSpaceTransform(RootIdx, RootCS);
    CSPose.SetComponentSpaceTransform(JointIdx, JointCS);
    CSPose.SetComponentSpaceTransform(EndIdx, EndCS);
}

bool FRiderAnimInstanceProxy::Evaluate(FPoseContext& Output)
{
    Output.ResetToRefPose();
    const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
    if (Bones.GetCompactPoseNumBones() < 20)
    {
        return true;
    }

    const FCompactPoseBoneIndex PelvisIdx = FindCompactBone(Bones, TEXT("pelvis"));
    const FCompactPoseBoneIndex Sp1Idx    = FindCompactBone(Bones, TEXT("spine_01"));
    const FCompactPoseBoneIndex Sp2Idx    = FindCompactBone(Bones, TEXT("spine_02"));
    const FCompactPoseBoneIndex Sp3Idx    = FindCompactBone(Bones, TEXT("spine_03"));
    const FCompactPoseBoneIndex NeckIdx   = FindCompactBone(Bones, TEXT("neck_01"));
    const FCompactPoseBoneIndex HeadIdx   = FindCompactBone(Bones, TEXT("head"));

    // Compute pelvis offset in component space first, then apply via full parent InverseTransform (handles 100x FBX armature scale!).
    if (PelvisIdx.IsValid())
    {
        FCSPose<FCompactPose> RefCS;
        RefCS.InitPose(Output.Pose);
        const FCompactPoseBoneIndex ParentIdx = Bones.GetParentBoneIndex(PelvisIdx);
        const FTransform ParentXf = ParentIdx.IsValid() ? RefCS.GetComponentSpaceTransform(ParentIdx) : FTransform::Identity;
        const FVector NewLocalPos = ParentXf.InverseTransformPosition(PoseState.HipTargetCS);
        if (!NewLocalPos.ContainsNaN())
        {
            Output.Pose[PelvisIdx].SetTranslation(NewLocalPos);
        }
        static bool bLoggedScale = false;
        if (!bLoggedScale)
        {
            bLoggedScale = true;
            const FVector RefPelvisCS = RefCS.GetComponentSpaceTransform(PelvisIdx).GetTranslation();
            UE_LOG(LogTemp, Log, TEXT("RiderIK ScaleCheck: refPelvisCS=(%.1f,%.1f,%.1f) parentScale=(%.2f,%.2f,%.2f) newLocal=(%.3f,%.3f,%.3f)"),
                RefPelvisCS.X, RefPelvisCS.Y, RefPelvisCS.Z,
                ParentXf.GetScale3D().X, ParentXf.GetScale3D().Y, ParentXf.GetScale3D().Z,
                NewLocalPos.X, NewLocalPos.Y, NewLocalPos.Z);
        }
    }

    // Apply torso lean & head turn in component-aligned incremental rotations via local pose rebuilds
    auto ApplySpineRotCS = [&](const FCompactPoseBoneIndex Idx, const FQuat& WorldRotDelta)
    {
        if (!Idx.IsValid()) { return; }
        FCSPose<FCompactPose> TempCS;
        TempCS.InitPose(Output.Pose);
        const FCompactPoseBoneIndex ParentIdx = Bones.GetParentBoneIndex(Idx);
        const FQuat ParentRot = ParentIdx.IsValid() ? TempCS.GetComponentSpaceTransform(ParentIdx).GetRotation() : FQuat::Identity;
        const FQuat CurRotCS = TempCS.GetComponentSpaceTransform(Idx).GetRotation();
        const FQuat NewRotCS = (WorldRotDelta * CurRotCS).GetNormalized();
        Output.Pose[Idx].SetRotation((ParentRot.Inverse() * NewRotCS).GetNormalized());
    };

    // UE: +X fwd, +Y right, +Z up -> +pitch around +Y leans torso forward toward handlebars; yaw twists shoulders into turns!
    const float PitchPerBone = FMath::DegreesToRadians(PoseState.TorsoPitchDeg / 3.0f);
    const float YawPerBone   = FMath::DegreesToRadians(PoseState.TorsoYawDeg / 3.0f);
    const float RollPerBone  = FMath::DegreesToRadians(PoseState.LeanRollDeg * 0.24f / 3.0f);
    const FQuat SpineDelta = FQuat(FVector(0.0f, 0.0f, 1.0f), YawPerBone)
                           * FQuat(FVector(1.0f, 0.0f, 0.0f), RollPerBone)
                           * FQuat(FVector(0.0f, 1.0f, 0.0f), PitchPerBone);
    ApplySpineRotCS(Sp1Idx, SpineDelta);
    ApplySpineRotCS(Sp2Idx, SpineDelta);
    ApplySpineRotCS(Sp3Idx, SpineDelta);

    // Turn neck/head smoothly into turns and counter-pitch so eyes stay level on the road!
    const FQuat HeadDelta = FQuat(FVector(0.0f, 0.0f, 1.0f), FMath::DegreesToRadians(PoseState.HeadYawDeg * 0.5f))
                          * FQuat(FVector(0.0f, 1.0f, 0.0f), FMath::DegreesToRadians(-PoseState.TorsoPitchDeg * 0.42f));
    ApplySpineRotCS(NeckIdx, HeadDelta);
    ApplySpineRotCS(HeadIdx, HeadDelta);

    // Rebuild exact component-space pose AFTER pelvis & spine hierarchy edits before solving Two-Bone IK!
    FCSPose<FCompactPose> CSPose;
    CSPose.InitPose(Output.Pose);

    const FVector LeftFootCS = FMath::Lerp(PoseState.PegLeftCS, PoseState.LeftFootDownCS, FMath::Clamp(PoseState.FootDownAlpha, 0.0f, 1.0f));
    const FVector KneePoleL(PoseState.HipTargetCS.X + 46.0f, -24.0f - PoseState.FootDownAlpha * 16.0f, PoseState.HipTargetCS.Z - 14.0f);
    const FVector KneePoleR(PoseState.HipTargetCS.X + 46.0f,  24.0f, PoseState.HipTargetCS.Z - 14.0f);

    const FCompactPoseBoneIndex ThighL = FindCompactBone(Bones, TEXT("thigh_l"));
    const FCompactPoseBoneIndex CalfL  = FindCompactBone(Bones, TEXT("calf_l"));
    const FCompactPoseBoneIndex FootL  = FindCompactBone(Bones, TEXT("foot_l"));
    const FCompactPoseBoneIndex ThighR = FindCompactBone(Bones, TEXT("thigh_r"));
    const FCompactPoseBoneIndex CalfR  = FindCompactBone(Bones, TEXT("calf_r"));
    const FCompactPoseBoneIndex FootR  = FindCompactBone(Bones, TEXT("foot_r"));

    SolveLimbTwoBoneIK(CSPose, ThighL, CalfL, FootL, KneePoleL, LeftFootCS);
    SolveLimbTwoBoneIK(CSPose, ThighR, CalfR, FootR, KneePoleR, PoseState.PegRightCS);

    // #2: Record exact ref-pose foot rotations so boot soles stay flat horizontal on pegs & tarmac (no nose-down tilt!).
    FCSPose<FCompactPose> RefFootCS;
    RefFootCS.InitPose(Output.Pose);
    const FCompactPoseBoneIndex FootLRef = FindCompactBone(Bones, TEXT("foot_l"));
    const FCompactPoseBoneIndex FootRRef = FindCompactBone(Bones, TEXT("foot_r"));
    const FQuat FootLFlatRot = FootLRef.IsValid() ? RefFootCS.GetComponentSpaceTransform(FootLRef).GetRotation() : FQuat::Identity;
    const FQuat FootRFlatRot = FootRRef.IsValid() ? RefFootCS.GetComponentSpaceTransform(FootRRef).GetRotation() : FQuat::Identity;

    // #3/#4: Relaxed outward/down elbow pole targets prevent locked straight arms reaching to grips.
    const FVector ElbowPoleL(PoseState.HipTargetCS.X + 4.0f, -44.0f, PoseState.HipTargetCS.Z + 12.0f);
    const FVector ElbowPoleR(PoseState.HipTargetCS.X + 4.0f,  44.0f, PoseState.HipTargetCS.Z + 12.0f);

    const FCompactPoseBoneIndex UpperArmL = FindCompactBone(Bones, TEXT("upperarm_l"));
    const FCompactPoseBoneIndex LowerArmL = FindCompactBone(Bones, TEXT("lowerarm_l"));
    const FCompactPoseBoneIndex HandL     = FindCompactBone(Bones, TEXT("hand_l"));
    const FCompactPoseBoneIndex UpperArmR = FindCompactBone(Bones, TEXT("upperarm_r"));
    const FCompactPoseBoneIndex LowerArmR = FindCompactBone(Bones, TEXT("lowerarm_r"));
    const FCompactPoseBoneIndex HandR     = FindCompactBone(Bones, TEXT("hand_r"));

    // Allow slight elastic reach so far hand stays locked around the grip at full steering lock on every handlebar!
    SolveLimbTwoBoneIK(CSPose, UpperArmL, LowerArmL, HandL, ElbowPoleL, PoseState.GripLeftCS, true, 0.96f, 1.15f);
    SolveLimbTwoBoneIK(CSPose, UpperArmR, LowerArmR, HandR, ElbowPoleR, PoseState.GripRightCS, true, 0.96f, 1.15f);

    // Keep boot soles flat against pegs/ground using exact ref-pose horizontal basis (never identity!)
    if (FootL.IsValid())
    {
        FTransform T = CSPose.GetComponentSpaceTransform(FootL);
        T.SetRotation(FootLFlatRot);
        if (!T.ContainsNaN()) { CSPose.SetComponentSpaceTransform(FootL, T); }
    }
    if (FootR.IsValid())
    {
        FTransform T = CSPose.GetComponentSpaceTransform(FootR);
        T.SetRotation(FootRFlatRot);
        if (!T.ContainsNaN()) { CSPose.SetComponentSpaceTransform(FootR, T); }
    }

    static bool bLoggedIK = false;
    if (!bLoggedIK && HandL.IsValid() && FootL.IsValid() && HeadIdx.IsValid())
    {
        bLoggedIK = true;
        const FVector HL = CSPose.GetComponentSpaceTransform(HandL).GetTranslation();
        const FVector FL = CSPose.GetComponentSpaceTransform(FootL).GetTranslation();
        const FVector HD = CSPose.GetComponentSpaceTransform(HeadIdx).GetTranslation();
        UE_LOG(LogTemp, Log, TEXT("RiderIK SolvedCS: head=(%.1f,%.1f,%.1f) handL=(%.1f,%.1f,%.1f) footL=(%.1f,%.1f,%.1f) nan=%d"),
            HD.X, HD.Y, HD.Z, HL.X, HL.Y, HL.Z, FL.X, FL.Y, FL.Z,
            (HD.ContainsNaN() || HL.ContainsNaN() || FL.ContainsNaN()) ? 1 : 0);
    }

    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CSPose), Output.Pose);

    // Curl fingers gently around handlebar grips in local bone space (safe child leaf rotations!)
    static const TCHAR* Fingers[5] = { TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky"), TEXT("thumb") };
    for (int32 f = 0; f < 5; ++f)
    {
        const float CurlRad = FMath::DegreesToRadians((f == 4) ? (PoseState.FingerCurlDeg * 0.6f) : PoseState.FingerCurlDeg);
        const FQuat CurlQ(FVector(0.0f, 0.0f, 1.0f), CurlRad);
        for (int32 seg = 1; seg <= 3; ++seg)
        {
            RotateLocalBone(Output.Pose, FindCompactBone(Bones, FName(*FString::Printf(TEXT("%s_0%d_l"), Fingers[f], seg))), CurlQ);
            RotateLocalBone(Output.Pose, FindCompactBone(Bones, FName(*FString::Printf(TEXT("%s_0%d_r"), Fingers[f], seg))), CurlQ);
        }
    }

    static int32 EvalLogCount = 0;
    if (++EvalLogCount <= 8)
    {
        UE_LOG(LogTemp, Log, TEXT("RiderIK Eval #%d: hip=(%.1f,%.1f,%.1f) gripL=(%.1f,%.1f,%.1f) pitch=%.1f footDown=%.2f"),
            EvalLogCount,
            PoseState.HipTargetCS.X, PoseState.HipTargetCS.Y, PoseState.HipTargetCS.Z,
            PoseState.GripLeftCS.X, PoseState.GripLeftCS.Y, PoseState.GripLeftCS.Z,
            PoseState.TorsoPitchDeg, PoseState.FootDownAlpha);
    }
    return true;
}
