Shader "CharacterPreview/Studio" {
Properties {
    _MainTex ("Base", 2D) = "white" {}
    _Tint ("Tint", Color) = (1,1,1,1)
    _Vertex ("Paint", Float) = 0
    _Stage ("Floor", Float) = 0
}
SubShader {
    Tags {"RenderType"="Opaque"}
    Pass {
        Cull Off
        CGPROGRAM
        #pragma vertex vert
        #pragma fragment frag
        #pragma target 3.0
        #include "UnityCG.cginc"
        sampler2D _MainTex;
        float4 _MainTex_ST, _Tint, _Focus;
        float _Vertex, _Stage;
        struct Output { float4 pos:SV_POSITION; float3 world:TEXCOORD0; float3 normal:TEXCOORD1; float2 uv:TEXCOORD2; float3 paint:COLOR; };
        Output vert(appdata_full v) {
            Output o;
            o.pos=UnityObjectToClipPos(v.vertex);
            o.world=mul(unity_ObjectToWorld,v.vertex).xyz;
            o.normal=UnityObjectToWorldNormal(v.normal);
            o.uv=TRANSFORM_TEX(v.texcoord,_MainTex);
            o.paint=lerp(float3(1,1,1),v.color.rgb,_Vertex);
            return o;
        }
        float4 frag(Output i):SV_Target {
            if(_Stage>.5) {
                float2 p=i.world.xz;
                float2 a=abs(frac(p-.5)-.5)/max(fwidth(p),.0001);
                float grid=1-saturate(min(a.x,a.y));
                float ring=abs(length(p)-3);
                float3 c=float3(.29,.42,.45)+.058*grid+.12*(1-smoothstep(.012,.021,ring));
                float2 v=p-_Focus.xz;
                float d=dot(v,v);
                c*=1-.32*exp(-3.6*d/(1+_Focus.y))-.24*exp(-14*d-9*_Focus.y);
                return float4(lerp(c,float3(.73,.86,.9),smoothstep(3,15,distance(_WorldSpaceCameraPos.xz,p))),1);
            }
            float4 texel=tex2D(_MainTex,i.uv);
            clip(texel.a-.35);
            float3 base=texel.rgb*_Tint.rgb*i.paint;
            float3 N=normalize(i.normal), V=normalize(_WorldSpaceCameraPos.xyz-i.world);
            float l=dot(N,normalize(float3(-.5,.85,.55)));
            float3 light=lerp(float3(.48,.52,.62),float3(1.06,1.03,1.0),smoothstep(-.45,.8,l));
            float rim=pow(1-saturate(dot(N,V)),3)*saturate(N.y+.65);
            return float4(base*light+rim*float3(.12,.17,.2),1);
        }
        ENDCG
    }
}
}
