"""Internal game skeleton bake. Evaluate DEF transforms, without shipping controls."""
b.ops.object.select_all(action='DESELECT')
bones=b.data.armatures.new('GameSkeleton')
actor=b.data.objects.new('Character',bones)
scene.collection.objects.link(actor)
actor.select_set(True)
b.context.view_layer.objects.active=actor
b.ops.object.mode_set(mode='EDIT')
names=[p.name for p in P if p.name in deform]
for name in names:
    src=rig.data.bones[name]; dst=bones.edit_bones.new(name)
    dst.head=src.head_local;dst.tail=src.tail_local;dst.matrix=src.matrix_local.copy()
for name in names:
    parent=rig.data.bones[name].parent
    while parent and parent.name not in deform:parent=parent.parent
    dst=bones.edit_bones[name]
    if parent:dst.parent=bones.edit_bones[parent.name]
    for side,_ in sides:
        if name=='DEF-thigh.'+side:dst.parent=bones.edit_bones['DEF-spine']
        if name=='DEF-upper_arm.'+side:dst.parent=bones.edit_bones['DEF-shoulder.'+side]
        if name=='DEF-shoulder.'+side:dst.parent=bones.edit_bones['DEF-spine.003']
    if name[4:] in tail:
        i=tail.index(name[4:])
        dst.parent=bones.edit_bones['DEF-'+(tail[i-1] if i else 'spine')]
b.ops.object.mode_set(mode='OBJECT')
for o in meshes:
    o.parent=actor
    o.select_set(True)
    for mod in o.modifiers:
        if mod.type=='ARMATURE':mod.object=actor
    for v in o.data.vertices:
        w=[g.weight for g in v.groups if o.vertex_groups[g.group].name in deform and g.weight>1e-6]
        if not 1<=len(w)<=4 or abs(sum(w)-1)>.001:
            raise ValueError(f'{o.name} vertex {v.index} has invalid weight sum {sum(w)}')
actor.animation_data_create()
ad=actor.animation_data
for title,(first,last) in ranges.items():
    ad.action=None
    prev={}
    for frame in range(first,last+1):
        scene.frame_set(frame)
        for name in names:
            p=actor.pose.bones[name]
            rest=p.bone.matrix_local
            if p.parent:
                m=p.bone.convert_local_to_pose(P[name].matrix,rest,parent_matrix=P[p.parent.name].matrix,parent_matrix_local=p.parent.bone.matrix_local,invert=True)
            else:m=rest.inverted()@P[name].matrix
            loc,q,scale=m.decompose()
            if name in prev and q.dot(prev[name])<0:q.negate()
            prev[name]=q.copy()
            p.rotation_mode='QUATERNION';p.location=loc;p.rotation_quaternion=q;p.scale=scale
            for prop in ('rotation_quaternion','location','scale'):
                p.keyframe_insert(data_path=prop,frame=frame-first,group=name)
    action=ad.action
    action.name='Preview '+title
    ad.action=None
    track=ad.nla_tracks.new();track.name=title
    strip=track.strips.new(title,0,action)
    strip.name=title;strip.extrapolation='NOTHING';track.mute=True
for t in ad.nla_tracks:t.mute=False
scene.frame_set(0)
fbx=out/'character.fbx'
b.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'ARMATURE','MESH'},use_mesh_modifiers=False,
    colors_type='LINEAR',prioritize_active_color=True,apply_scale_options='FBX_SCALE_UNITS',add_leaf_bones=False,
    axis_forward='-Z',axis_up='Y',bake_anim=True,bake_anim_use_nla_strips=True,bake_anim_use_all_actions=False,
    bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0.,path_mode='COPY',embed_textures=True)
shutil.copytree(ASSETS/'motion',out/'Licenses',ignore=shutil.ignore_patterns('*.gz'))
# Reimport and sample real data, including both seams and vertex coverage.
b.ops.wm.read_factory_settings(use_empty=True)
scene=b.context.scene;scene.render.fps=30
b.ops.import_scene.fbx(filepath=str(fbx),colors_type='LINEAR')
arm=next(o for o in scene.objects if o.type=='ARMATURE')
ad=arm.animation_data
for track in ad.nla_tracks:track.mute=True
report={'ranges':ranges,'proximity_weights':fallback,'clips':{},'bone_count':len(arm.pose.bones),
        'normalized_preview_speeds':{'walk':round(1.472*L*1.85/H/(32/30),3),'run':round(4.64*L*1.85/H/(20/30),3)}}
for title,(first,last) in ranges.items():
    a=next(a for a in b.data.actions if a.name.split('|')[-1]==title and len(a.fcurves)>20)
    ad.action=a
    if a.slots:ad.action_slot=a.slots[0]
    start,end=map(round,a.frame_range)
    if end-start!=last-first: raise ValueError('Wrong duration: '+title)
    frames=[]
    for f in range(start,end+1):
        scene.frame_set(f)
        frames.append([tuple(arm.matrix_world@p.head) for p in arm.pose.bones])
    v=np.array(frames)
    error=float(np.linalg.norm(v[0]-v[-1],axis=1).max())
    travel=np.linalg.norm(v-v[:1],axis=2).max(0)
    feet=[float(travel[arm.pose.bones.find('DEF-foot.'+k)]) for k,_ in sides]
    report['clips'][title]={'maxTravel':float(travel.max()),'seam':error,'feet':feet}
    if not np.isfinite(v).all() or travel.max()<H*.001:raise ValueError('Static or invalid: '+title)
    if title in ('Idle','Walk','Run','JumpLoop') and error>H*.001:raise ValueError('Seam: '+title)
    if title=='Idle' and max(feet)>H*.006:raise ValueError('Idle sliding. Check knee bend and leg reach.')
(out/'rig.json').write_text(json.dumps(report,indent=2))
print('Verified',fbx,report)
