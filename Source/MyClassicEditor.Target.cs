using UnrealBuildTool;

public class MyClassicEditorTarget : TargetRules
{
    public MyClassicEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V5;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_4;
        ExtraModuleNames.Add("MyClassic");
    }
}
