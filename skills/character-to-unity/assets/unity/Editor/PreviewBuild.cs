using System;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEditor.Build.Reporting;

public static class PreviewBuild
{
    public static void Build()
    {
        const string path="Assets/Resources/Actor.fbx";
        var importer=(ModelImporter)AssetImporter.GetAtPath(path);
        importer.animationType=ModelImporterAnimationType.Legacy;
        importer.importAnimation=true;
        importer.importBlendShapes=true;
        importer.weldVertices=false;
        importer.isReadable=true;
        importer.animationCompression=ModelImporterAnimationCompression.Off;
        importer.SaveAndReimport();
        var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(path);
        if(!prefab || !prefab.GetComponentsInChildren<SkinnedMeshRenderer>().Any(r=>r.bones.Length>0))
            throw new InvalidOperationException("Expected at least one skinned mesh with bones");
        var clips=AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>()
            .Where(c=>!c.name.StartsWith("__preview__") && c.legacy && c.length>0).ToArray();
        Debug.Log("Imported clips: "+string.Join(", ",clips.Select(c=>c.name)));
        var cfg=JsonUtility.FromJson<PreviewSettings>(File.ReadAllText("Assets/Resources/PreviewSettings.json"));
        cfg.Resolve(clips);
        PlayerSettings.companyName="LocalPreview";
        PlayerSettings.productName="Character";
        PlayerSettings.colorSpace=ColorSpace.Linear;
        PlayerSettings.fullScreenMode=FullScreenMode.Windowed;
        PlayerSettings.defaultScreenWidth=1200;
        PlayerSettings.defaultScreenHeight=800;
        PlayerSettings.runInBackground=true;
        var settings=new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset")[0]);
        var handler=settings.FindProperty("activeInputHandler");
        if(handler!=null){handler.intValue=0;settings.ApplyModifiedPropertiesWithoutUndo();}
        const string scene="Assets/Character.unity";
        var active=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        new GameObject("Character Preview").AddComponent<CharacterPreview>();
        if(!EditorSceneManager.SaveScene(active,scene)) throw new IOException(scene);
        EditorBuildSettings.scenes=new[]{new EditorBuildSettingsScene(scene,true)};
        AssetDatabase.SaveAssets();
        Directory.CreateDirectory("../Build");
        var report=BuildPipeline.BuildPlayer(new[]{scene},"../Build/Character.app", BuildTarget.StandaloneOSX,BuildOptions.StrictMode);
        if(report.summary.result!=BuildResult.Succeeded) throw new Exception("Player build failed");
    }
}
