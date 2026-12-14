using System;
using System.IO;
using System.Linq;
using Google.XR.ARCoreExtensions.Editor.Internal;
using Google.XR.ARCoreExtensions.Internal;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.XR.Management;
using UnityEditor.XR.Management.Metadata;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.XR.Management;

public static class MapearLocalBuild
{
    private const string AppId = "com.upiixia.apuntaypaga.ar";
    private const string XrSettingsPath = "Assets/XR/XRGeneralSettings.asset";

    [MenuItem("Apunta y Paga/Configurar Mapear local")]
    public static void Configure()
    {
        if (!EditorBuildSettings.TryGetConfigObject(
                XRGeneralSettings.k_SettingsKey, out XRGeneralSettingsPerBuildTarget xr))
        {
            xr = AssetDatabase.LoadAssetAtPath<XRGeneralSettingsPerBuildTarget>(XrSettingsPath);
            if (xr == null)
            {
                if (!AssetDatabase.IsValidFolder("Assets/XR"))
                    AssetDatabase.CreateFolder("Assets", "XR");
                xr = ScriptableObject.CreateInstance<XRGeneralSettingsPerBuildTarget>();
                AssetDatabase.CreateAsset(xr, XrSettingsPath);
            }
            EditorBuildSettings.AddConfigObject(XRGeneralSettings.k_SettingsKey, xr, true);
        }

        ConfigureLoader(xr, BuildTargetGroup.Android, "UnityEngine.XR.ARCore.ARCoreLoader");
        ConfigureLoader(xr, BuildTargetGroup.iOS, "UnityEngine.XR.ARKit.ARKitLoader");

        PlayerSettings.SetApplicationIdentifier(BuildTargetGroup.Android, AppId);
        PlayerSettings.SetApplicationIdentifier(BuildTargetGroup.iOS, AppId);
        PlayerSettings.Android.minSdkVersion = AndroidSdkVersions.AndroidApiLevel24;
        PlayerSettings.SetScriptingBackend(BuildTargetGroup.Android, ScriptingImplementation.IL2CPP);
        PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
        PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.Android, false);
        PlayerSettings.SetGraphicsAPIs(BuildTarget.Android, new[] { GraphicsDeviceType.OpenGLES3 });
        PlayerSettings.iOS.targetOSVersionString = "13.0";
        PlayerSettings.iOS.cameraUsageDescription =
            "Usamos la cámara para ubicar la mesa en realidad aumentada.";

        var arcore = ARCoreExtensionsProjectSettings.Instance;
        arcore.CloudAnchorEnabled = true;
        arcore.IsIOSSupportEnabled = true;
        arcore.AndroidAuthenticationStrategySetting = AndroidAuthenticationStrategy.ApiKey;
        arcore.IOSAuthenticationStrategySetting = IOSAuthenticationStrategy.ApiKey;
        arcore.AndroidCloudServicesApiKey = string.Empty;
        arcore.IOSCloudServicesApiKey = string.Empty;
        arcore.Save();
        IOSSupportHelper.UpdateIOSScriptingDefineSymbols(arcore);
        AssetDatabase.SaveAssets();
    }

    [MenuItem("Apunta y Paga/Compilar Mapear local")]
    public static void Build()
    {
        var target = EditorUserBuildSettings.activeBuildTarget;
        if (target != BuildTarget.Android && target != BuildTarget.iOS)
            throw new BuildFailedException("Selecciona Android o iOS en Build Settings.");

        var xr = XRGeneralSettingsPerBuildTarget.XRGeneralSettingsForBuildTarget(
            BuildPipeline.GetBuildTargetGroup(target));
        var arcore = ARCoreExtensionsProjectSettings.Instance;
        if (xr == null || xr.Manager == null || xr.Manager.activeLoaders.Count == 0 ||
            !arcore.CloudAnchorEnabled || (target == BuildTarget.iOS && !arcore.IsIOSSupportEnabled))
            throw new BuildFailedException("Ejecuta Configurar Mapear local antes de compilar.");

        var key = Environment.GetEnvironmentVariable("ARCORE_API_KEY");
        if (string.IsNullOrWhiteSpace(key))
            throw new BuildFailedException("Define ARCORE_API_KEY antes de iniciar Unity.");

        Directory.CreateDirectory("Builds");
        var options = new BuildPlayerOptions
        {
            target = target,
            scenes = EditorBuildSettings.scenes.Where(scene => scene.enabled)
                .Select(scene => scene.path).ToArray(),
            locationPathName = target == BuildTarget.Android ? "Builds/MapearLocal.apk" : "Builds/iOS",
        };

        try
        {
            if (target == BuildTarget.Android)
                arcore.AndroidCloudServicesApiKey = key;
            else
                arcore.IOSCloudServicesApiKey = key;

            var report = BuildPipeline.BuildPlayer(options);
            if (report.summary.result != BuildResult.Succeeded)
                throw new BuildFailedException($"Mapear local: {report.summary.result}.");
        }
        finally
        {
            arcore.AndroidCloudServicesApiKey = string.Empty;
            arcore.IOSCloudServicesApiKey = string.Empty;
            if (target == BuildTarget.iOS && RuntimeConfig.Instance != null)
            {
                RuntimeConfig.Instance.IOSCloudServicesApiKey = string.Empty;
                EditorUtility.SetDirty(RuntimeConfig.Instance);
                AssetDatabase.SaveAssetIfDirty(RuntimeConfig.Instance);
            }
        }
    }

    private static void ConfigureLoader(XRGeneralSettingsPerBuildTarget settings,
        BuildTargetGroup group, string loaderName)
    {
        if (!settings.HasManagerSettingsForBuildTarget(group))
            settings.CreateDefaultManagerSettingsForBuildTarget(group);

        var general = settings.SettingsForBuildTarget(group);
        general.InitManagerOnStart = true;
        if (!general.Manager.activeLoaders.Any(loader => loader.GetType().FullName == loaderName) &&
            !XRPackageMetadataStore.AssignLoader(general.Manager, loaderName, group))
            throw new BuildFailedException($"No se pudo configurar el proveedor XR para {group}.");

        EditorUtility.SetDirty(general);
        EditorUtility.SetDirty(settings);
    }
}
