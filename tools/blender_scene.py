"""Build an editable campus for create.py or a still for local_app.py."""
import json
import sys
from math import sin, cos, pi, hypot
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from campus_materials import material, illuminate
from campus_trees import plant
from surfaces import surfaces

source, destination = sys.argv[sys.argv.index('--') + 1:]
editing = Path(destination).suffix.lower() == '.blend'
data = json.loads(Path(source).read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
if editing:
    scene.name = data['school']
night = data['night']
season = data['season']
snow = season == 3


finishes = surfaces(data.get('materials'), len(data['blocks']))


def finish(item):
    return item['type'] + ':' + item['color']


# Separate editable buildings, but keep rendering batched by material.
batches = {}
group = '부지'
origins = {}


def shape(color, verts, faces):
    if ':' not in color:
        color = 'concrete:' + color
    key = (group if editing else 'Campus', color)
    vertices, polygons = batches.setdefault(key, ([], []))
    offset = len(vertices)
    vertices.extend(verts)
    polygons.extend(tuple(offset + i for i in face) for face in faces)


def slab(color, xy, bottom, top):
    n = len(xy)
    verts = [(x, y, z) for z in (bottom, top) for x, y in xy]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces.extend((i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n))
    shape(color, verts, faces)


def box(color, x, y, w, d, z, height):
    slab(color, [(x + i * w / 2, y + j * d / 2)
                 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], z, z + height)


def rounded(color, x, y, w, d, r, z, height):
    r = min(r, .499 * min(w, d))
    points = []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for j in range(21):
            a = (k + j / 20) * pi / 2
            points.append((x + (w / 2 - r) * sx + r * cos(a), y + (d / 2 - r) * sy + r * sin(a)))
    slab(color, points, z, z + height)


def outline(x, y, w, d, z):
    for sign in (-1, 1):
        box('line:f8f6ed', x + sign * w / 2, y, .18, d, z, .01)
        box('line:f8f6ed', x, y + sign * d / 2, w, .18, z, .01)


x, y, width, depth = data['site']
grass = ('snow:' if snow else 'turf:') + ['b7ce90', '93b672', 'b1ae73', 'e6ece7'][season]
# A continuous ground plane below the campus. Surrounding objects never
# change the school camera, building list or walkable area.
outside = data['surroundings']
group = '주변 지면과 녹지'
box(('snow:' if snow else 'turf:') + ['acbe96', '94ac88', 'afa582', 'dce4e5'][season], x, y, 12000, 12000, -.7, .54)
for px, py, pw, pd in outside['parks']:
    rounded(('snow:' if snow else 'turf:') + ['93b77b', '71976a', 'a19460', 'c7d6d1'][season], px, py, pw, pd, 4, -.16, .025)


def street_strip(color, start, end, breadth, z):
    half = breadth/2
    slab(color, [(ax+along*ux-across*uy, ay+along*uy+across*ux)
                 for along, across in ((start,-half),(end,-half),(end,half),(start,half))], z-.02, z)


group = '주변 도로와 보도'
for ax, ay, bx, by, breadth in outside['roads']:
    length = hypot(bx-ax, by-ay)
    ux, uy = (bx-ax)/length, (by-ay)/length
    street_strip('paving:d2cdbf' if not snow else 'snow:e6ece7', 0, length, breadth+4, -.005)
    street_strip('asphalt:7e8584', 0, length, breadth, .0005)
    if breadth >= 6:
        step = max(8, length/160)
        for i in range(161):
            start = i*step+1
            if start+.1 >= length:
                break
            street_strip('line:efdfaa', start, min(start+3.5, length), .2, .007)

group = '이웃 건물'
for i, (px, py, pw, pd, ph) in enumerate(outside['buildings']):
    box(['b8b4a8','b8c1c0','c8b9a7'][i % 3], px, py, pw, pd, -.16, ph)
    box('snow:e8eeee' if snow else '9ca6a4', px, py, pw+.12, pd+.12, ph-.16, .2)
    for j in range(min(14, int(ph/3.7))):
        box('lit:ebc987' if night else 'distant:85999e', px, py, pw+.05, pd+.05, 1.3+j*3.7, 1)

group = '부지'
rounded('647969', x, y, width, depth, 2, -1.8, 1.6)
rounded(grass, x, y, width, depth, 2, -.2, .15)
if width > 16 and depth > 19:
    rounded('snow:eff4f4' if snow else 'paving:dfd7c6', x, y, width - 16, depth - 19, 3.5, -.05, .04)

rx, ry, rw, rt = data['road']
group = '도로와 정문'
origins[group] = (rx, ry)
gate = rx + rw * .155
box('asphalt:727b78', rx, ry, rw, rt, -.05, .05)
for i in range(int((rw + 3) / 7)):
    box('line:faefc0', rx - rw / 2 + i * 7 + 2, ry, 4, .32, 0, .008)
for sign in (-1, 1):
    box('line:faefc0', rx, ry + sign * rt * .43, rw, .22, 0, .008)
box('paving:f5ecd7', gate, ry + rt / 2 + 6, 9, 12, -.05, .05)
for i in range(-3, 4):
    box('line:f8f6ed', gate + i, ry, .6, rt * .78, .008, .006)

fx, fy, fw, ft = data['field']
group = '운동장'
origins[group] = (fx, fy)
radius = min(fw, ft) / 2
for j in range(6):
    inset = radius * j * .045
    for line, offset in ((True, 0), (False, .12)):
        m = inset + offset
        color = finish(finishes['track'])
        if j == 5:
            color = 'snow:d2dfd4' if snow else finish(finishes['field'])
        if min(fw, ft) - 2 * m > 0:
            rounded('line:f8f6ed' if line else color, fx, fy, fw - 2 * m, ft - 2 * m,
                    radius - m, j * .008 + (0 if line else .004), .004)
w, h = fw * .64, ft * .57
outline(fx, fy, w, h, .048)
box('line:f8f6ed', fx, fy, .18, h, .049, .01)
for sign in (-1, 1):
    outline(fx + sign * w * .44, fy, w * .12, h * .48, .049)
for j in range(64):
    a, b = j * pi / 32, (j + 1) * pi / 32
    slab('line:f8f6ed', [(fx + cos(t) * r, fy + sin(t) * r)
                    for t, r in ((a, radius * .21), (b, radius * .21),
                                 (b, radius * .21 - .18), (a, radius * .21 - .18))], .049, .06)

for index, (x, y, width, depth, height, floors) in enumerate(data['blocks']):
    if editing:
        group = f"{index+1:02d} {data['names'][index]}"
        origins[group] = (x, y)
    box(finish(finishes['walls'][index]), x, y, width, depth, -.04, height)
    box('f3e8cf', x, y, width + .14, depth + .14, height - .45, .45)
    box('snow:f6f7f1' if snow else 'd8d2bf', x, y, width * .92, depth * .88, height, .08)
    box('frame:486570', x, y, width * .52, depth * .34, height + .08, .08)
    for j in range(-2, 3):
        box('frame:c2d3d9', x + j * width * .09, y, .2, depth * .34, height + .16, .08)
    ch = height / floors
    for side in range(4):
        length = depth if side % 2 else width
        count = max(1, int(length / 3))
        cw = length / count
        if cw < .7:
            continue
        for floor in range(floors):
            for j in range(count):
                pos = (j + .5) * cw - length / 2
                sign = 1 if side in (1, 2) else -1
                door = side == 0 and floor == 0 and j == count // 2
                bottom = 0 if door else (floor + .28) * ch
                ht = ch * (.88 if door else .49)

                # Layer from opaque backing to glass, reveal, structural frame and sill.
                def facade(key, span, thickness, z, high, outward, shift=0):
                    if side % 2:
                        box(key, x + sign*(width/2 + outward), y + pos + shift,
                            thickness, span, z, high)
                    else:
                        box(key, x + pos + shift, y + sign*(depth/2 + outward),
                            span, thickness, z, high)

                pane = cw - .52
                frame = 'frame:e5e5da'
                edge = min(.072, pane*.14, ht*.10)
                facade('lit:ffd18b' if night else 'shadow:213542', pane, .016,
                       bottom, ht, .009)
                facade('glass:d5e8ee', pane, .012, bottom, ht, .029)
                for direction in (-1, 1):
                    facade(frame, edge, .115, bottom+edge, ht-2*edge, .064, direction*(pane-edge)/2)
                    facade(frame, pane, .11, bottom+(ht-edge if direction > 0 else 0),
                           edge, .064)
                facade('frame:87999c', edge*.82, .078, bottom+edge, ht-2*edge, .077)
                facade(frame, pane-2*edge, .085, bottom+ht*.70, edge*.75, .083)
                if door:
                    for direction in (-1, 1):
                        facade('frame:c5c7be', .031, .05, ht*.31, ht*.24, .16,
                               direction*pane*.08)
                    facade('paint:efe8d2', cw+1, 1.45, ch*.89, .18, .72)
                    facade('frame:909da1', cw+1.02, .055, ch*.89, .2, 1.45)
                    facade('paving:a6a49f', cw+.55, 1.6, -.035, .055, .8)
                else:
                    facade('concrete:e1dccc', pane+.18, .21, bottom-.078, .078, .10)

collections = {}
parents = {}
for (part, color), (verts, faces) in batches.items():
    if editing:
        ox, oy = origins.get(part, data['site'][:2])
        if part not in collections:
            collection = bpy.data.collections.new('COL_' + part)
            scene.collection.children.link(collection)
            collections[part] = collection
            parent = bpy.data.objects.new(part, None)
            parent.location = (ox, oy, 0)
            parent.empty_display_size = 2
            collection.objects.link(parent)
            parents[part] = parent
        verts = [(x-ox, y-oy, z) for x, y, z in verts]
    name = f'SM_{part}_{color}'
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    if editing:
        collections[part].objects.link(obj)
        obj.parent = parents[part]
    else:
        scene.collection.objects.link(obj)
    mesh.materials.append(material(color))

plant(scene, data)
illuminate(scene, night, snow)

# Local +X = (cos yaw, sin yaw, 0), local +Y points up on the canvas.
camera = bpy.data.cameras.new('View')
camera.type = 'ORTHO'
camera.ortho_scale = data['scale']
camera.clip_end = 100000
view = bpy.data.objects.new('View', camera)
scene.collection.objects.link(view)
view.rotation_euler = (pi / 2 - data['tilt'], 0, data['yaw'])
view.location = Vector(data['target']) + view.rotation_euler.to_matrix() @ Vector((0, 0, data['distance']))
scene.camera = view
scene.render.engine = 'CYCLES'
scene.render.resolution_x, scene.render.resolution_y = data['size']
scene.render.resolution_percentage = 100
scene.cycles.samples = 8 if max(data['size']) <= 960 else 32
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 3
scene.cycles.transmission_bounces = 4
scene.cycles.use_adaptive_sampling = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
if editing:
    scene.render.filepath = '//render.png'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.shading.color_type = 'MATERIAL'
                space.region_3d.view_location = Vector(data['target'])
                space.region_3d.view_distance = data['scale']
                space.region_3d.view_rotation = view.rotation_euler.to_quaternion()
                space.clip_end = camera.clip_end
    bpy.ops.wm.save_as_mainfile(filepath=destination)
else:
    scene.render.filepath = destination
    bpy.ops.render.render(write_still=True)
