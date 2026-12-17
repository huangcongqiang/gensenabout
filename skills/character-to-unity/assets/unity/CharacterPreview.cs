using System;
using System.IO;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using V=UnityEngine.Vector3;

[Serializable]
public class PreviewSettings
{
    public string idle,walk,run,jump,colors;
    public float walk_speed,run_speed,yaw;
    static string Key(string name) => name.Split('|').Last().Replace("_","").Replace(" ","").ToLowerInvariant();
    public AnimationClip[] Resolve(AnimationClip[] clips)
    {
        AnimationClip Pick(string name, params string[] defaults) {
            foreach(string token in string.IsNullOrEmpty(name)?defaults:new[]{name}) {
                var found=clips.FirstOrDefault(c=>c.name==token);
                if(found) return found;
                var candidates=clips.Where(c=>Key(c.name)==Key(token)).ToArray();
                if(candidates.Length==1) return candidates[0];
                if(candidates.Length>1) throw new Exception("Ambiguous take: "+token+"; use full name");
            }
            return null;
        }
        AnimationClip Required(string name, params string[] defaults) =>
            Pick(name,defaults) ?? throw new Exception("Missing "+defaults[0]+"; available: "+string.Join(", ",clips.Select(c=>c.name)));
        var air=Required(jump,"Jump","JumpLoop","JumpFullShort");
        bool split=Key(air.name)=="jumploop";
        var fast=Required(run,"Run","SprintLoop","Running_A");
        bool sprint=Key(fast.name)=="sprintloop";
        return new[]{Required(idle,"Idle","IdleLoop"), Required(walk,"Walk","Walking_A","WalkLoop"), fast,air,
            split ? Pick(null,"JumpStart") : null, split ? Pick(null,"JumpLand") : null,
            sprint ? Pick(null,"SprintEnter") : null, sprint ? Pick(null,"SprintExit") : null};
    }
}

public class CharacterPreview : MonoBehaviour
{
    const float Flight=.68f, Recovery=.16f;
    PreviewSettings cfg;
    AnimationClip[] clips;
    GameObject actor;
    Transform rig,offset;
    Camera view;
    SkinnedMeshRenderer[] skins;
    readonly List<(SkinnedMeshRenderer skin,int index,int step)> lids=new();
    Material stage;
    V basePosition,baseScale;
    Quaternion baseRotation;
    float yaw=164,pitch=10,distance=3.9f,clock,phase,air=-1,elapsed;
    int state,currentClip;
    Transform[] joints;
    Pose[] previous;
    float transition;
    bool braking;
    bool help=true;
    string folder;
    [Serializable] class Report {
        public bool passed;
        public string[] takes;
        public float sourceHeight,walkDistance,runDistance,jumpPeak,landingOffset;
        public int errors,visibleFrames;
        public float[] deformation=new float[4];
    }
    readonly Report report=new();

    void Start()
    {
        var args=Environment.GetCommandLineArgs();
        int qa=Array.IndexOf(args,"-previewQA");
        if(qa>=0) folder=args[qa+1];
        Application.logMessageReceived+=Count;
        try
        {
            QualitySettings.vSyncCount=0;
            Application.targetFrameRate=60;
            cfg=JsonUtility.FromJson<PreviewSettings>(Resources.Load<TextAsset>("PreviewSettings").text);
            clips=cfg.Resolve(Resources.LoadAll<AnimationClip>("Actor").Where(c=>c.legacy && c.length>0 && !c.name.StartsWith("__preview__")).ToArray());
            report.takes=clips.Select(c=>c?c.name:"").ToArray();
            rig=new GameObject("Mover").transform;
            rig.gameObject.SetActive(false);
            offset=new GameObject("Pivot").transform;
            offset.SetParent(rig,false);
            actor=Instantiate(Resources.Load<GameObject>("Actor"),offset,false);
            foreach(var a in actor.GetComponentsInChildren<Animation>(true)){a.playAutomatically=false;a.enabled=false;}
            foreach(var a in actor.GetComponentsInChildren<Animator>(true))a.enabled=false;
            skins=actor.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            rig.gameObject.SetActive(true);
            var t=actor.transform;
            basePosition=t.localPosition;baseRotation=t.localRotation;baseScale=t.localScale;
            joints=actor.GetComponentsInChildren<Transform>(true);
            previous=new Pose[joints.Length];
            Sample(0,0,0);
            var shader=Resources.Load<Shader>("PreviewLit");
            if(!shader || !shader.isSupported)throw new Exception("Preview shader unavailable");
            foreach(var r in actor.GetComponentsInChildren<Renderer>())
            {
                var skin=r as SkinnedMeshRenderer;
                var mesh=skin?skin.sharedMesh:r.GetComponent<MeshFilter>()?.sharedMesh;
                if(!mesh)continue;
                if(skin) {
                    skin.updateWhenOffscreen=true;
                    skin.quality=SkinQuality.Bone4;
                    for(int k=0;k<mesh.blendShapeCount;k++) {
                        string key=mesh.GetBlendShapeName(k).ToLowerInvariant().Replace("_",".");
                        if(key.EndsWith("blink") || key.EndsWith("blink.l") || key.EndsWith("blink.r") ||
                           key.EndsWith("eyeblinkleft") || key.EndsWith("eyeblinkright"))
                            lids.Add((skin,k,3));
                        else if(key.Contains("blink") && (key.EndsWith(".arc1") || key.EndsWith(".arc2")))
                            lids.Add((skin,k,key.EndsWith("1")?1:2));
                    }
                }
                bool vertex=cfg.colors!="material" && mesh.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.Color);
                var mats=r.sharedMaterials;
                for(int i=0;i<mats.Length;i++){
                    var src=mats[i];
                    var m=new Material(shader);
                    if(src && !(vertex && cfg.colors=="vertex")){
                        if(src.HasProperty("_Color"))m.SetColor("_Tint",src.color);
                        if(src.mainTexture)m.mainTexture=src.mainTexture;
                    }
                    m.SetFloat("_Vertex",vertex?1:0);
                    mats[i]=m;
                }
                r.sharedMaterials=mats;
            }
            var bounds=BoundsOfActor();
            report.sourceHeight=bounds.size.y;
            if(!(report.sourceHeight>.00001f))throw new Exception("Invalid model bounds");
            rig.localScale=V.one*(1.85f/report.sourceHeight);
            offset.localPosition=new V(-bounds.center.x,-bounds.min.y,-bounds.center.z);
            var facing=new GameObject("Facing").transform;
            facing.SetParent(rig,false);facing.localRotation=Quaternion.Euler(0,cfg.yaw,0);
            offset.SetParent(facing,false);
            var floor=GameObject.CreatePrimitive(PrimitiveType.Plane);
            floor.name="Stage";floor.transform.localScale=V.one*8;
            stage=new Material(shader);stage.SetFloat("_Stage",1);
            floor.GetComponent<Renderer>().sharedMaterial=stage;
            view=new GameObject("Orbit").AddComponent<Camera>();
            view.clearFlags=CameraClearFlags.SolidColor;
            view.backgroundColor=new Color(.73f,.86f,.9f).gamma;
            view.fieldOfView=39;view.nearClipPlane=.035f;view.farClipPlane=50;
            Follow();
            if(folder!=null)StartCoroutine(Test());
        }
        catch(Exception e) { Debug.LogException(e);enabled=false;if(folder!=null) Application.Quit(1); }
    }
    void Count(string message,string trace,LogType type)
    {
        if(type==LogType.Error || type==LogType.Exception || type==LogType.Assert)report.errors++;
    }
    void OnDestroy(){Application.logMessageReceived-=Count;}
    Bounds BoundsOfActor()
    {
        var b=new Bounds();bool any=false;
        var mesh=new Mesh();
        foreach(var skin in skins){
            skin.BakeMesh(mesh);
            foreach(var v in mesh.vertices) {
                V p=skin.transform.TransformPoint(v);
                if(!any){b=new Bounds(p,V.zero);any=true;} else b.Encapsulate(p);
            }
        }
        Destroy(mesh);
        return b;
    }
    void Sample(int clip,float fraction,float dt)
    {
        if(clip!=currentClip){
            for(int i=0;i<joints.Length;i++)
                previous[i]=new Pose(joints[i].localPosition,joints[i].localRotation);
            currentClip=clip;
            transition=.095f;
        }
        clips[clip].SampleAnimation(actor,fraction*clips[clip].length);
        actor.transform.SetLocalPositionAndRotation(basePosition,baseRotation);
        actor.transform.localScale=baseScale;
        transition=Mathf.Max(0,transition-dt);
        if(transition>0){
            float t=Mathf.SmoothStep(0,1,transition/.095f);
            for(int i=1;i<joints.Length;i++){
                var j=joints[i];
                j.SetLocalPositionAndRotation(V.Lerp(j.localPosition,previous[i].position,t),
                    Quaternion.Slerp(j.localRotation,previous[i].rotation,t));
            }
        }
    }
    void Follow()
    {
        stage.SetVector("_Focus",rig.position);
        var q=Quaternion.Euler(pitch,yaw,0);
        V pivot=rig.position+V.up*(.92f-rig.position.y*.26f);
        view.transform.SetPositionAndRotation(pivot+q*V.back*(distance+rig.position.y*.42f),q);
    }
    void Step(V dir,bool fast,bool leap,float dt)
    {
        clock+=dt;
        if(leap && air<0)air=0;
        if(air>=0){air+=dt;if(air>=Flight+Recovery)air=-1;}
        float height=air<0 || air>=Flight ? 0 : 4*air/Flight*(1-air/Flight)*1.08f;
        bool walk=dir.sqrMagnitude>.01f;
        if(walk) rig.rotation=Quaternion.RotateTowards(rig.rotation,Quaternion.LookRotation(dir),690*dt);
        V pos=rig.position+dir*(fast?cfg.run_speed:cfg.walk_speed)*dt;
        pos.y=0;
        rig.position=V.ClampMagnitude(pos,30)+V.up*height;
        int next=air>=0?3:walk?fast?2:1:0;
        if(next!=state){
            braking=state==2 && next<2 && clips[7];
            elapsed=phase=0;state=next;
        }
        elapsed+=dt;
        int clip=state;
        if(state==3){
            if(air<.39f && clips[4]) {clip=4;phase=air/.39f;}
            else if(air>=Flight && clips[5]) {clip=5;phase=(air-Flight)/Recovery;}
            else if(clips[4] || clips[5]) phase=Mathf.Repeat((air-(clips[4] ? .39f:0))/.85f,1);
            else phase=air/(Flight+Recovery);
        }
        else if(state==2 && clips[6] && elapsed<.21f){clip=6;phase=elapsed/.21f;}
        else if(braking && elapsed<.19f){clip=7;phase=elapsed/.19f;}
        else {
            float intro=braking ? .19f : state==2 && clips[6] ? .21f : 0;
            phase=Mathf.Repeat((elapsed-intro)/clips[clip].length,1);
        }
        Sample(clip,phase,dt);
        float closed=Mathf.Clamp01(1.36f-Mathf.Abs(Mathf.Repeat(clock,3.1f)-1.1f)*10);
        foreach(var lid in lids) {
            bool arcs=lids.Exists(x=>x.skin==lid.skin && x.step<3);
            lid.skin.SetBlendShapeWeight(lid.index,100*(arcs?Mathf.Clamp01(1-Mathf.Abs(closed*3-lid.step)):closed));
        }
        Follow();
    }
    void Update()
    {
        if(folder!=null)return;
        if(Input.GetKeyDown(KeyCode.H))help=!help;
        if(Input.GetKeyDown(KeyCode.R)){yaw=164;pitch=10;distance=3.9f;rig.SetPositionAndRotation(V.zero,Quaternion.identity);air=-1;}
        if(Input.GetMouseButton(0)){
            yaw+=Input.GetAxisRaw("Mouse X")*3;
            pitch=Mathf.Clamp(pitch-Input.GetAxisRaw("Mouse Y")*3,-4,55);
        }
        distance=Mathf.Clamp(distance-Input.mouseScrollDelta.y*.28f,2,8);
        int Axis(KeyCode a,KeyCode b)=>(Input.GetKey(a)?1:0)-(Input.GetKey(b)?1:0);
        var dir=new V(Axis(KeyCode.D,KeyCode.A),0,Axis(KeyCode.W,KeyCode.S));
        Step(Quaternion.Euler(0,yaw,0)*dir.normalized,Input.GetKey(KeyCode.LeftShift)||Input.GetKey(KeyCode.RightShift),
            Input.GetKeyDown(KeyCode.Space),Mathf.Min(.05f,Time.deltaTime));
    }
    void OnGUI()
    {
        if(!help || folder!=null)return;
        var style=new GUIStyle(GUI.skin.box){alignment=TextAnchor.MiddleCenter,fontSize=Mathf.Clamp(Screen.width/82,10,17)};
        GUI.Box(new Rect(12,Screen.height-53,Screen.width-24,38),
            "WASD  Move       Shift  Run       Space  Jump       Drag  Orbit       Scroll  Zoom       R  Reset       H  Hide",style);
    }
    V[] Geometry()
    {
        var points=new List<V>();
        var mesh=new Mesh();
        foreach(var skin in skins)
        {
            if(skin.bones.Length==0) continue;
            skin.BakeMesh(mesh);
            V[] vs=mesh.vertices;
            for(int i=0;i<vs.Length;i+=Mathf.Max(1,vs.Length/2048))
                points.Add(rig.InverseTransformPoint(skin.transform.TransformPoint(vs[i])));
        }
        Destroy(mesh);
        return points.ToArray();
    }
    void Shot(string name)
    {
        var image=ScreenCapture.CaptureScreenshotAsTexture();
        try {
            File.WriteAllBytes(Path.Combine(folder,name+".png"),image.EncodeToPNG());
            if(image.GetPixels32().Count(p=>p.r>240 && p.g<18 && p.b>240)>40)report.errors++;
        }
        finally{Destroy(image);}
    }
    IEnumerator Test()
    {
        Time.captureFramerate=30;
        var end=new WaitForEndOfFrame();
        yield return end;
        V[] baseline=null;
        for(int f=0;f<128;f++)
        {
            if(f==31)yaw=126;
            bool moving=f>=31 && f<91;
            Step(moving?V.forward:V.zero,f>=61,f==91,1f/30);
            yield return end;
            if(skins.Any(r=>r.isVisible))report.visibleFrames++;
            if(f==30) Shot("idle");
            if(f==43) Shot("walk");
            if(f==60) report.walkDistance=rig.position.z;
            if(f==75) Shot("run");
            if(f==90) report.runDistance=rig.position.z-report.walkDistance;
            if(f==100) Shot("jump");
            if(f==127) Shot("land");
            report.jumpPeak=Mathf.Max(report.jumpPeak,rig.position.y);
            // Exclude crossfades and sprint anticipation as evidence for sustained motion.
            if(f>=116 || transition>0 || currentClip==6) {baseline=null;continue;}
            var v=Geometry();
            if(baseline==null)baseline=v;
            float delta=0;
            for(int i=0;i<v.Length;i++)delta=Mathf.Max(delta,(baseline[i]-v[i]).magnitude);
            report.deformation[state]=Mathf.Max(report.deformation[state],delta*rig.localScale.y);
        }
        report.landingOffset=rig.position.y;
        report.passed=report.errors==0 && report.visibleFrames==128 &&
            report.deformation.All(x=>x>.0005f && x<3.7f) &&
            Mathf.Abs(report.walkDistance-cfg.walk_speed)<.01f &&
            Mathf.Abs(report.runDistance-cfg.run_speed)<.01f &&
            report.jumpPeak>1 && Mathf.Abs(report.landingOffset)<.001f && state==0;
        File.WriteAllText(Path.Combine(folder,"report.json"),JsonUtility.ToJson(report,true));
        Application.Quit(report.passed?0:1);
    }
}
