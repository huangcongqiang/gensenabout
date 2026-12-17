"""Fit a Rigify Basic Human to a prepared, unrigged, symmetric biped and bake motion."""
import argparse, gzip, json, math, sys, shutil
from pathlib import Path
import bpy as b
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / 'assets'
parser = argparse.ArgumentParser()
parser.add_argument('--input', type=Path, required=True)
parser.add_argument('--profile', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--fill-gaps', action='store_true', help='Fill only unweighted vertices by nearby bones; inspect afterwards')
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
out=args.out.resolve()
cfg=json.loads(args.profile.read_text())
H=float(cfg['height'])
if not .1 <= H <= 20: raise ValueError('Check target height in metres')
if args.input.suffix.lower()!='.blend': raise ValueError('Supply model.blend from prepare.py')
b.ops.wm.open_mainfile(filepath=str(args.input.resolve()), load_ui=False, use_scripts=False)
scene=b.context.scene
scene.render.fps=30
scene.render.fps_base=1
scene.frame_start=1
b.context.preferences.filepaths.save_version=0
meshes=[o for o in scene.objects if o.type=='MESH' and (not cfg['meshes'] or o.name in cfg['meshes'])]
names={o.name for o in meshes}
if not meshes or set(cfg['meshes'])-names or set(cfg['rigid'])-names:
    raise ValueError(f'Check mesh selection and rigid names. Found {sorted(names)}')
if any(o.find_armature() or o.animation_data or o.constraints or o.modifiers or o.library for o in meshes):
    raise ValueError('Expected static, local meshes. Preserve existing rigs, or prepare an evaluated copy.')
if any(o.data.shape_keys and o.data.shape_keys.animation_data for o in meshes):
    raise ValueError('Inspect animated shape keys before rebinding. Static shape keys are supported.')
out.mkdir(parents=True,exist_ok=False)
(out/'profile.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2))
# Preserve transforms inherited from glTF nodes before unlinking parents.
b.context.view_layer.update()
yaw=Matrix.Rotation(math.radians(float(cfg.get('yaw',0))),4,'Z')
world={o:yaw@o.matrix_world.copy() for o in meshes}
for o in list(scene.objects):
    if o not in meshes: b.data.objects.remove(o,do_unlink=True)
points=np.array([tuple(world[o]@v.co) for o in meshes for v in o.data.vertices])
low,high=points.min(0),points.max(0)
if not np.isfinite(points).all() or high[2]-low[2]<1e-6: raise ValueError('Invalid bounds')
origin=(low+high)*.5
origin[2]=low[2]
norm=Matrix.Scale(H/(high[2]-low[2]),4)@Matrix.Translation(-Vector(origin))
for o in meshes:
    o.parent=None
    o.matrix_parent_inverse=Matrix.Identity(4)
    if o.data.users>1: o.data=o.data.copy()
    mat=norm@world[o]
    if mat.to_3x3().determinant()<=0: raise ValueError(f'Apply mirrored scale and check normals first: {o.name}')
    o.data.transform(mat,shape_keys=True)
    o.matrix_world=Matrix.Identity(4)
    o.data.update()
    o.hide_set(False)
    o.hide_select=o.hide_viewport=False
    if any(g.name.startswith('DEF-') for g in o.vertex_groups):
        raise ValueError(f'Existing DEF weights on {o.name}. Review the previous rig.')
b.ops.preferences.addon_enable(module='rigify')
b.ops.object.select_all(action='DESELECT')
b.ops.object.armature_basic_human_metarig_add()
meta=b.context.object
b.ops.object.mode_set(mode='EDIT')
ed=meta.data.edit_bones
def mark(key,sign=1):
    x,y,z=cfg[key]
    return Vector((sign*x,y,z))*H
def chain(names,pts):
    for name,a,c in zip(names,pts,pts[1:]):
        if (a-c).length<H*.001: raise ValueError('Coincident landmarks for '+name)
        bone=ed.get(name) or ed.new(name)
        bone.head=a;bone.tail=c
pelvis,neck,head,crown=[mark(k) for k in ['pelvis','neck','head','crown']]
if not pelvis.z<neck.z<head.z<crown.z: raise ValueError('Check spine landmarks')
spine=['spine']+['spine.%03d'%i for i in range(1,7)]
chain(spine,[pelvis.lerp(neck,t) for t in (0,.24,.48,.73,1)]+[neck.lerp(head,.5),head,crown])
sides=[('L',1),('R',-1)]
for side,sign in sides:
    def pos(key):return mark(key,sign)
    def part(names,pts):chain([n+'.'+side for n in names.split()],pts)
    sh=pos('shoulder')
    hip=pos('hip')
    part('pelvis',[pelvis,hip+Vector((0,0,.045*H))])
    part('breast',[sh.lerp(neck,.55),sh.lerp(neck,.55)+Vector((0,-H*.07,0))])
    part('shoulder',[neck.lerp(sh,.12),neck.lerp(sh,.92)])
    part('upper_arm forearm hand',[pos(n) for n in ('shoulder','elbow','wrist','fingers')])
    part('thigh shin foot toe',[pos(n) for n in ('hip','knee','ankle','ball','toe')])
    heel=Vector((pos('ankle').x,pos('ankle').y+.028*H,0))
    across=Vector((.025*H*sign,0,0))
    part('heel.02',[heel-across,heel+across])
    for name in ('thigh','shin','foot','toe'): ed[name+'.'+side].align_roll(Vector((0,1,0)))
tail=['plume_%02d'%k for k in range(len(cfg['tail'])-1)]
chain(tail,[Vector(p)*H for p in cfg['tail']])
for i,n in enumerate(tail): ed[n].parent=ed[tail[i-1] if i else 'spine']
b.ops.object.mode_set(mode='OBJECT')
for n in tail:meta.pose.bones[n].rigify_type='basic.super_copy'
for pose in meta.pose.bones:
    if pose.rigify_type in ('limbs.arm','limbs.leg'):
        pose.rigify_parameters.segments=1
        pose.rigify_parameters.rotation_axis='automatic'
b.ops.pose.rigify_generate()
rig=b.context.object
rig.name='Character Rigify'
P=rig.pose.bones
meta.hide_set(True);meta.hide_render=True
for side,sign in sides:
    P['upper_arm_parent.'+side]['IK_FK']=1.
    P['thigh_parent.'+side]['IK_FK']=0.
    P['thigh_parent.'+side]['IK_Stretch']=0.
b.context.view_layer.update()
# Bind only the selected objects. Never quietly rigid-bind loose or unweighted vertices.
deform={p.name for p in P if p.name.startswith('DEF-') and p.bone.use_deform}
fallback={}
def fill_gaps(o,indices):
    # Independent loose pieces may fail bone heat. Use up to four nearby segments.
    candidates=[p for p in P if p.name in deform and not p.name.startswith(('DEF-breast','DEF-pelvis'))]
    start=np.array([p.head[:] for p in candidates])/H
    ab=np.array([p.tail[:] for p in candidates])/H-start
    groups=[o.vertex_groups.get(p.name) or o.vertex_groups.new(name=p.name) for p in candidates]
    for offset in range(0,len(indices),4096):
        batch=indices[offset:offset+4096]
        v=np.array([o.data.vertices[i].co[:] for i in batch])/H
        delta=v[:,None,:]-start
        t=np.clip((delta*ab).sum(2)/(ab*ab).sum(1),0,1)
        d2=((delta-t[:,:,None]*ab)**2).sum(2)
        nearest=np.argsort(d2,axis=1)[:,:4]
        for i,row,ids in zip(batch,d2,nearest):
            w=np.exp(-(row[ids]-row[ids[0]])/(.021**2))
            w[w<.008]=0
            for idx,value in zip(ids,w/w.sum()):
                if value>0: groups[idx].add([i],float(value),'REPLACE')
for o in meshes:
    b.ops.object.select_all(action='DESELECT')
    o.select_set(True);rig.select_set(True)
    b.context.view_layer.objects.active=rig
    if o.name in cfg['rigid']:
        target=cfg['rigid'][o.name]
        if target not in deform: raise ValueError('Unknown rigid bone '+target)
        o.parent=rig
        o.vertex_groups.new(name=target).add(list(range(len(o.data.vertices))),1.,'REPLACE')
        o.modifiers.new('Rigify','ARMATURE').object=rig
    else:
        b.ops.object.parent_set(type='ARMATURE_AUTO')
    # Unity uses four influences. Restrict to deform groups, then normalize.
    groups={g.index:g for g in o.vertex_groups if g.name in deform}
    missing=[]
    for v in o.data.vertices:
        weights=sorted([(w.weight,w.group) for w in v.groups if w.group in groups],reverse=True)
        total=sum(w for w,_ in weights[:4])
        if total<1.e-6:
            missing.append(v.index);continue
        for w,g in weights[4:]:groups[g].remove([v.index])
        for w,g in weights[:4]:groups[g].add([v.index],w/total,'REPLACE')
    if missing and args.fill_gaps:
        fill_gaps(o,missing)
        fallback[o.name]=len(missing)
        print('CHECK PROXIMITY WEIGHTS',o.name,len(missing))
    elif missing:
        b.ops.wm.save_as_mainfile(filepath=str(out/'weights-review.blend'))
        raise RuntimeError(f'{o.name}: {len(missing)} unweighted vertices, first {missing[:10]}. Repair mesh or set rigid attachments.')
    print('BOUND',o.name,len(o.data.vertices),len(groups))
b.ops.object.select_all(action='DESELECT')
rig.select_set(True);b.context.view_layer.objects.active=rig
b.ops.wm.save_as_mainfile(filepath=str(out/'bound.blend'))
exec(compile((HERE/'motion.py').read_text(),'motion.py','exec'))
