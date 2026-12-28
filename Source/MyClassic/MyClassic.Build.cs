using UnrealBuildTool;

public class MyClassic : ModuleRules
{
    public MyClassic(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore" });
        if (Target.bBuildEditor)
        {
            PrivateDependencyModuleNames.AddRange(new string[] { "Landscape", "Foliage", "ImageWrapper" });
        }
    }
}
