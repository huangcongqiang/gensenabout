"""Inspect a character in a clean Blender process and save a separate working copy."""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector


def load(path):
    ext = path.suffix.lower()
    if ext == ".blend":
        # Append model objects to an empty scene. Do not inherit scripts or render setup.
        with bpy.data.libraries.load(str(path), link=False) as (src, dst):
            dst.objects = src.objects
            dst.actions = src.actions
        for obj in dst.objects:
            if obj and obj.type in {"MESH", "ARMATURE", "EMPTY"}:
                bpy.context.scene.collection.objects.link(obj)
        for action in dst.actions:
            if action:
                action.use_fake_user = True
    else:
        operator = {".obj": bpy.ops.wm.obj_import, ".fbx": bpy.ops.import_scene.fbx,
                    ".glb": bpy.ops.import_scene.gltf, ".gltf": bpy.ops.import_scene.gltf}[ext]
        if "FINISHED" not in operator(filepath=str(path)):
            raise ValueError("Import failed")
    bpy.context.view_layer.update()


def bounds(points):
    lo, hi = points.min(0), points.max(0)
    return dict(min=lo.tolist(), max=hi.tolist(), size=(hi-lo).tolist())


def geometry(obj, *, labels_out=None):
    mesh = obj.data
    verts = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get("co", verts.ravel())
    matrix = np.asarray(obj.matrix_world)
    world = verts @ matrix[:3, :3].T + matrix[:3, 3]
    if not np.isfinite(world).all():
        raise ValueError(f"Nonfinite vertex or transform on {obj.name}")
    edges = np.empty((len(mesh.edges), 2), np.int32)
    mesh.edges.foreach_get("vertices", edges.ravel())
    indices = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("edge_index", indices)
    uses = np.bincount(indices, minlength=len(edges))
    areas = np.empty(len(mesh.polygons), np.float32)
    mesh.polygons.foreach_get("area", areas)
    # Connected via actual mesh edges, not distance, UVs or matching positions.
    labels = np.arange(len(verts))
    while len(edges):
        previous = labels.copy()
        low = labels[edges].min(axis=1)
        for side in edges.T:
            np.minimum.at(labels, side, low)
        labels = labels[labels]
        if np.array_equal(previous, labels):
            break
    if labels_out is not None:
        labels_out.append(labels)
    roots, counts = np.unique(labels, return_counts=True)
    largest = []
    for i in np.argsort(-counts)[:24]:
        largest.append(dict(seed=int(roots[i]), vertices=int(counts[i]),
                            bounds=bounds(world[labels == roots[i]])))
    return dict(vertices=len(verts), edges=len(edges), faces=len(mesh.polygons),
                bounds=bounds(world) if len(verts) else None,
                components=len(roots), largest_components=largest,
                isolated_vertices=int((np.bincount(edges.ravel(), minlength=len(verts)) == 0).sum()),
                zero_area_faces=int((areas == 0).sum()), wire_edges=int((uses == 0).sum()),
                boundary_edges=int((uses == 1).sum()), overused_edges=int((uses > 2).sum()))


def repair(obj, before, clean, labels, seeds):
    mesh = obj.data
    if (mesh.users > 1 or mesh.shape_keys or obj.modifiers or obj.vertex_groups or
            obj.find_armature() or obj.animation_data or mesh.animation_data or mesh.has_custom_normals):
        if seeds:
            raise ValueError(f"Refusing component deletion on protected mesh {obj.name}")
        return "skipped: shared, deformed, animated or custom normals"
    if not seeds and not (before["zero_area_faces"] or before["isolated_vertices"]):
        return "no candidates"
    if before["faces"] <= before["zero_area_faces"]:
        if seeds:
            raise ValueError("No usable faces in this mesh")
        return "skipped: no usable surface"
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        if seeds:
            if set(seeds) - set(np.unique(labels)):
                raise ValueError("Use component seeds from this object's original report")
            discard = ~np.isin(labels, seeds)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if discard[v.index]], context="VERTS")
            if not any(f.calc_area() > 0 for f in bm.faces):
                raise ValueError("Selected components have no usable surface")
        flat = [f for f in bm.faces if f.calc_area() == 0] if clean else []
        if flat:
            # Only remove wires left by this operation, not existing edges or seams.
            orphaned = {e for f in flat for e in f.edges if not e.seam}
            bmesh.ops.delete(bm, geom=flat, context="FACES_ONLY")
            bmesh.ops.delete(bm, geom=[e for e in orphaned if e.is_wire], context="EDGES")
        loose = [v for v in bm.verts if not v.link_edges]
        if clean and loose:
            bmesh.ops.delete(bm, geom=loose, context="VERTS")
        if not bm.faces:
            raise ValueError("No faces would remain after cleanup")
        bm.to_mesh(mesh)
        mesh.update()
    finally:
        bm.free()
    return ("components selected" if seeds else "") + (" cleaned" if clean else "")


def render_views(scene, box, out):
    # All rendering changes happen after saving. A clay override makes topology
    # readable without depending on the source materials, lights or a GPU.
    center = Vector(box["min"]).lerp(Vector(box["max"]), .5)
    size = max(box["size"])
    if size <= 0:
        raise ValueError("No visible extent")
    cam = bpy.data.objects.new("Inspection", bpy.data.cameras.new("Inspection"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = size * 1.12
    cam.data.clip_start = max(.000001, size * .01)
    cam.data.clip_end = size * 10
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 3
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 1
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.world = bpy.data.worlds.new("Neutral")
    scene.world.color = (.19, .23, .29)
    mat = bpy.data.materials.new("Clay")
    mat.diffuse_color = (.72, .75, .78, 1)
    bpy.context.view_layer.material_override = mat
    for side, energy in ((-1, 2.4), (1, 1)):
        lamp = bpy.data.objects.new("Light", bpy.data.lights.new("Light", 'SUN'))
        scene.collection.objects.link(lamp)
        lamp.data.energy = energy
        lamp.data.angle = .4
        lamp.rotation_euler = Vector((side * .75, -side, -1)).to_track_quat('-Z', 'Y').to_euler()
    for name, axis in (("front", (0,-1,0)), ("side", (1,0,0)), ("back", (0,1,0))):
        cam.location = center + Vector(axis) * size * 3
        cam.rotation_euler = (-Vector(axis)).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(out / (name + ".png"))
        bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--keep", action="append", help="Exact mesh object name, repeat to keep several")
    parser.add_argument("--component", type=int, action="append", help="Only retain this seed in a single --keep mesh, repeatable")
    parser.add_argument("--repair", action="store_true")
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    source, out = args.input.resolve(strict=True), args.out.resolve()
    if source.suffix.lower() not in {".glb", ".gltf", ".obj", ".fbx", ".blend"}:
        parser.error("Select one GLB, glTF, OBJ, FBX or BLEND")
    if not bpy.app.background or "--disable-autoexec" not in sys.argv[:sys.argv.index("--")]:
        parser.error("Launch Blender in background with --disable-autoexec")
    if args.component and len(args.keep or []) != 1:
        parser.error("--component needs one explicit --keep mesh object")
    out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False
    load(source)
    scene = bpy.context.scene
    meshes = [o for o in scene.objects if o.type == "MESH"]
    if args.keep:
        missing = set(args.keep) - {o.name for o in meshes}
        if missing:
            parser.error(f"No mesh named {missing}")
        meshes = [o for o in meshes if o.name in args.keep]
    if not meshes:
        raise ValueError("No mesh objects. Check whether this is an animation-only asset.")
    retained = set(meshes)
    if args.keep is None:
        retained.update(o for o in scene.objects if o.type == "ARMATURE")
    for obj in meshes:
        arm = obj.find_armature()
        if arm:
            retained.add(arm)
    for obj in list(retained):
        parent = obj.parent
        while parent:
            if parent.type == 'MESH' and parent not in retained:
                raise ValueError("Include parent mesh with --keep or unparent it in a working copy")
            retained.add(parent)
            parent = parent.parent
    for obj in list(scene.objects):
        if obj not in retained:
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.view_layer.update()
    records, boxes = [], []
    for obj in meshes:
        mesh = obj.data
        labels = []
        before = geometry(obj, labels_out=labels)
        status = "inspect only"
        if args.component or args.repair:
            status = repair(obj, before, args.repair, labels[0], args.component).strip()
        final = geometry(obj) if args.component or status == "cleaned" else before
        if final["bounds"]:
            boxes.extend((final["bounds"]["min"], final["bounds"]["max"]))
        arm = obj.find_armature()
        records.append(dict(name=obj.name, data=mesh.name, hidden=obj.hide_render,
                            materials=[s.name for s in obj.material_slots],
                            uv=list(mesh.uv_layers.keys()), colors=list(mesh.color_attributes.keys()),
                            shape_keys=list(mesh.shape_keys.key_blocks.keys()) if mesh.shape_keys else [],
                            armature=arm.name if arm else None, vertex_groups=list(obj.vertex_groups.keys()),
                            modifiers=[m.type for m in obj.modifiers], repair=status,
                            **({"before":before} if final is not before else {}), **final))
    if not boxes:
        raise ValueError("No vertices")
    report = dict(source=str(source), selected_components=args.component, blender=bpy.app.version_string, frame=scene.frame_current,
                  bounds=bounds(np.asarray(boxes)), meshes=records,
                  armatures={o.name:list(o.data.bones.keys()) for o in scene.objects if o.type=='ARMATURE'},
                  actions={a.name:list(a.frame_range) for a in bpy.data.actions},
                  images=[dict(name=i.name, path=i.filepath, packed=bool(i.packed_file)) for i in bpy.data.images])
    (out/"report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"model.blend"), relative_remap=True)
    if not args.no_render:
        render_views(scene, report["bounds"], out)


if __name__ == "__main__":
    main()
