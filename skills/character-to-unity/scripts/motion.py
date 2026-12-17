"""Internal second half of rig.py. Animate Rigify, then bake only its deform skeleton."""
from math import pi, sin, cos, atan2, sqrt
with gzip.open(ASSETS/'motion/poses.json.gz','rt') as file:
    motions=json.load(file)
# One complete gait per cycle; the controller, not the skeleton, moves in the world.
sequence={'Idle':list(range(75))+[0], 'Walk':list(range(32))+[0],
          'SprintLoop':list(range(20))+[0],
          'JumpStart':[0,1,2,3,4,5,6,7,8,9,10,12,14,16,19,22,26,32,40],
          'JumpLoop':list(range(0,76,5)), 'JumpLand':[0,2,4,6,9,14,20,28,38]}
clip_map={'SprintLoop':'Run'}
L=(mark('knee')-mark('hip')).length+(mark('ankle')-mark('knee')).length
dz=(mark('hip')-mark('ankle')).z
if not .12 < L/H < .74:raise ValueError('Check leg length and normalization')
def rotate(k,x=0,y=0,z=0):
    p=P[k];r=p.bone.matrix_local.to_quaternion()
    p.rotation_mode='QUATERNION'
    p.rotation_quaternion=r.inverted()@Euler((x,y,z)).to_quaternion()@r
def aim(k,direction):
    p=P[k]
    p.rotation_mode='QUATERNION'
    rest=p.bone.matrix_local.to_quaternion()
    m=((rest@Vector((0,1,0))).rotation_difference(direction.normalized())@rest).to_matrix().to_4x4()
    m.translation=p.head
    p.matrix=m
def ground(kind,i,side,q):
    # Scale stride by the fitted leg, not the overall height (ears, hats and tails).
    suffix='.'+side.lower()
    ankle=q['foot'+suffix]
    toe=q['ball'+suffix]
    if kind=='Idle':
        return 0,0,0
    if kind=='Walk':
        t=(i+(16 if side=='R' else 0))%32
        y=(t-8)*.046 if t<=16 else .368*cos(pi*(t-16)/16)
        clearance=max(0,(toe[2]-.026)*.98) if 16<t<31 else 0
        return L*y,L*clearance,0
    if kind=='SprintLoop':
        t=(i+(10 if side=='R' else 0))%20
        y=np.clip((ankle[1]-q['hips'][1])/.88,-.58,.72)
        if 1<=t<=4:return L*(t-2.5)*.232,0,0
        lift=np.clip((toe[2]-.018)*.99,.05,.40)
        return L*y,L*lift,float(np.clip((ankle[2]-toe[2]-.09)*4,0,.42))
    y=L*(ankle[1]-q['hips'][1])*.75
    lift=0 if kind=='JumpLand' or i<=2 and kind=='JumpStart' else L*max(0,ankle[2]-.10)*.92
    return y,lift,0
def pose(kind,i,frame):
    q=motions[kind][i]
    idle=kind=='Idle';walk=kind=='Walk';run=kind=='SprintLoop'
    t=i*2*pi/(len(motions[kind])-1)
    hip=q['hips'];chest=q['chest']
    twist=0 if idle else np.clip((q['foot.l'][1]-q['foot.r'][1])*.16,-.12,.12)
    bend=.035+chest[3]-.28 if idle else .08 if walk else .48+(chest[3]-.86)*.3 if run else np.clip((chest[3]-.24)*.53,-.08,.52)
    tilt=.23*bend
    rotate('torso',tilt)
    rotate('hips',0,0,twist)
    rotate('chest',bend,0,-twist)
    rotate('head',.72*(q['head'][3]-.22) if idle else -.22*bend,.019*sin(t),.058*sin(t) if idle else 0)
    for index,k in enumerate(tail):
        wave=t-index*.55
        rotate(k,(.48 if run else .14)/(1+index*3)+.032*sin(2*wave),0,.13*sin(wave))
    shift=L*(.018*sin(t) if idle else .028*sin(t))
    rise=L*((hip[2]-.889)*1.7 if idle else -.085+.024*cos(t*2) if walk else (hip[2]-.89)*.81)
    rise=max(-.35*L,rise)
    for side,sign in sides:
        y,z,angle=ground(kind,i,side,q)
        k='foot_ik.'+side
        P[k].location=(0,y,z)
        rotate(k,angle)
        dy=y+(mark('ankle').y-mark('hip').y)-sign*mark('hip').x*twist
        dx=sign*(mark('ankle').x-mark('hip').x)-shift
        rise=min(rise,sqrt(max(.02*L*L,(L*.993)**2-dx*dx-dy*dy))-dz+z)
    P['torso'].location=(shift,0,rise)
    b.context.view_layer.update()
    for segment,a,c in [('upper_arm_fk','upperarm','lowerarm'),('forearm_fk','lowerarm','hand')]:
        for side,sign in sides:
            suffix='.'+side.lower()
            d=(Vector(q[c+suffix])-Vector(q[a+suffix])).normalized()
            d.x=sign*max(abs(d.x),float(cfg['arm_clearance'])+(.095 if a=='upperarm' else 0))
            if idle:
                d.y+=.036*sin(2*t-.4)
            aim(segment+'.'+side,d)
            rotate('hand_fk.'+side)
        b.context.view_layer.update()
    rotations=['torso','hips','head','chest']+tail+[k+'.'+side for k in ('foot_ik','upper_arm_fk','forearm_fk','hand_fk') for side,_ in sides]
    for name in rotations:
        p=P[name]
        if name in previous and previous[name].dot(p.rotation_quaternion)<0:
            p.rotation_quaternion.negate()
        previous[name]=p.rotation_quaternion.copy()
        p.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=name)
    for name in ('torso','foot_ik.L','foot_ik.R'):P[name].keyframe_insert(data_path='location',frame=frame,group=name)

ranges={}
scene.timeline_markers.clear()
frame=1
for kind,indices in sequence.items():
    previous={}
    title=clip_map.get(kind,kind)
    ranges[title]=[frame,frame+len(indices)-1]
    scene.timeline_markers.new(title,frame=frame)
    for i in indices:
        pose(kind,i,frame)
        frame+=1
    frame+=3
scene.frame_end=frame-4
scene.frame_set(1)
rig.animation_data.action.name='Character | Locomotion'
b.ops.wm.save_as_mainfile(filepath=str(out/'animated.blend'))
exec(compile((HERE/'bake.py').read_text(),'bake.py','exec'))
