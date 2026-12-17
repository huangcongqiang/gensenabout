"""Check existing skin coverage and sample armature actions on one prepared mesh."""
import argparse, json, math, sys
from pathlib import Path
import bpy
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument('--input', type=Path, required=True, help='model.blend from prepare.py')
parser.add_argument('--mesh', required=True, help='Exact mesh object name in report.json')
parser.add_argument('--out', type=Path, required=True, help='New JSON file')
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
if args.out.exists() or args.input.suffix.lower() != '.blend':
    parser.error('Use a prepared .blend and a new output file')
bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()), load_ui=False, use_scripts=False)
scene = bpy.context.scene
obj = scene.objects.get(args.mesh)
if not obj or obj.type != 'MESH' or not obj.find_armature():
    parser.error('Select a skinned mesh from report.json')
arm = obj.find_armature()
bones = {bone.name for bone in arm.data.bones if bone.use_deform}
indices = {g.index for g in obj.vertex_groups if g.name in bones}
weights = [sum(g.weight for g in v.groups if g.group in indices) for v in obj.data.vertices]
report = dict(mesh=obj.name, rig=arm.name, vertices=len(weights), unweighted=sum(x < 1e-7 for x in weights),
              fps=scene.render.fps/scene.render.fps_base, actions={})
ad = arm.animation_data_create()
ad.use_nla = False
for action in bpy.data.actions:
    slots = [s for s in action.slots if s.target_id_type == 'OBJECT']
    entry = report['actions'][action.name] = {}
    if len(slots) != 1:
        entry['skip'] = 'Select the rig slot manually for a multi-slot or non-object action'
        continue
    ad.action = action
    ad.action_slot = slots[0]
    if not any(f.data_path.startswith('pose.bones[') for f in action.fcurves):
        entry['skip'] = 'No direct pose curves'
        continue
    start, end = action.frame_range
    count = min(61, math.ceil(end-start)+1)
    pose0 = None
    moved = set()
    peak = 0.0
    for t in np.linspace(start, end, count):
        scene.frame_set(math.floor(t), subframe=float(t-math.floor(t)))
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        xyz = np.empty((len(evaluated.data.vertices),3), np.float32)
        evaluated.data.vertices.foreach_get('co', xyz.ravel())
        if not len(xyz) or not np.isfinite(xyz).all():
            raise ValueError('Empty or invalid geometry in '+action.name)
        pose = {p.name:np.array(p.matrix) for p in arm.pose.bones}
        if pose0 is None:
            xyz0, pose0 = xyz, pose
        if xyz.shape != xyz0.shape:
            entry['skip'] = 'Vertex count changed during sampling'
            break
        moved.update(n for n, m in pose.items() if np.max(np.abs(m-pose0[n])) > 1e-5)
        peak = max(peak, float(np.linalg.norm(xyz-xyz0, axis=1).max()))
    else:
        entry.update(frames=[start,end], samples=count, moving_bones=sorted(moved), max_local_shift=peak)
with args.out.open('x') as stream:
    json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
