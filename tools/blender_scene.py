"""Build an editable campus for create.py or a still for local_app.py."""
import json
import sys
from math import sin, cos, pi, hypot
from pathlib import Path

import bpy
from mathutils import Vector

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


def linear(hexcolor):
    srgb = [v / 255 for v in bytes.fromhex(hexcolor)]
    return [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in srgb] + [1]


# Separate editable buildings, but keep rendering batched by material.
batches = {}
group = '부지'
origins = {}


def shape(color, verts, faces):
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
        box('f8f6ed', x + sign * w / 2, y, .18, d, z, .01)
        box('f8f6ed', x, y + sign * d / 2, w, .18, z, .01)


def crown(color, x, y, z, r):
    # Faceted tree crowns with a soft variation of the silhouette.
    verts, faces = [], []
    for j in range(10):
        latitude = pi * (j / 9 - .5)
        for i in range(14):
            longitude = (i + j * .3) * pi / 7
            radius = r * cos(latitude) * (1 + .048 * sin(x + 4 * i + j))
            verts.append((x + radius * cos(longitude), y + radius * sin(longitude),
                          z + r * sin(latitude)))
            if j:
                p, q = 14 * j + i, 14 * j + (i + 1) % 14
                faces.extend(((p - 14, q - 14, p), (p, q - 14, q)))
    shape(color, verts, faces)


x, y, width, depth = data['site']
grass = ['b7ce90', '93b672', 'b1ae73', 'e6ece7'][season]
# A continuous ground plane below the campus. Surrounding objects never
# change the school camera, building list or walkable area.
outside = data['surroundings']
group = '주변 지면과 녹지'
box(['acbe96', '94ac88', 'afa582', 'dce4e5'][season], x, y, 12000, 12000, -.7, .54)
for px, py, pw, pd in outside['parks']:
    rounded(['93b77b', '71976a', 'a19460', 'c7d6d1'][season], px, py, pw, pd, 4, -.16, .025)


def street_strip(color, start, end, breadth, z):
    half = breadth/2
    slab(color, [(ax+along*ux-across*uy, ay+along*uy+across*ux)
                 for along, across in ((start,-half),(end,-half),(end,half),(start,half))], z-.02, z)


group = '주변 도로와 보도'
for ax, ay, bx, by, breadth in outside['roads']:
    length = hypot(bx-ax, by-ay)
    ux, uy = (bx-ax)/length, (by-ay)/length
    street_strip('d2cdbf' if not snow else 'e6ece7', 0, length, breadth+4, -.005)
    street_strip('7e8584', 0, length, breadth, .0005)
    if breadth >= 6:
        step = max(8, length/160)
        for i in range(161):
            start = i*step+1
            if start+.1 >= length:
                break
            street_strip('efdfaa', start, min(start+3.5, length), .2, .007)

group = '이웃 건물'
for i, (px, py, pw, pd, ph) in enumerate(outside['buildings']):
    box(['b8b4a8','b8c1c0','c8b9a7'][i % 3], px, py, pw, pd, -.16, ph)
    box('e8eeee' if snow else '9ca6a4', px, py, pw+.12, pd+.12, ph-.16, .2)
    for j in range(min(14, int(ph/3.7))):
        box('ebc987' if night else '85999e', px, py, pw+.05, pd+.05, 1.3+j*3.7, 1)

group = '주변 수목'
for px, py, r in outside['trees']:
    box('685448', px, py, .44, .44, -.16, r+1.3)
    crown(['85a677','638864','bd844d','a0b5af'][season], px, py, r+1, r)

group = '부지'
rounded('647969', x, y, width, depth, 2, -1.8, 1.6)
rounded(grass, x, y, width, depth, 2, -.2, .15)
if width > 16 and depth > 19:
    rounded('eff4f4' if snow else 'dfd7c6', x, y, width - 16, depth - 19, 3.5, -.05, .04)

rx, ry, rw, rt = data['road']
group = '도로와 정문'
origins[group] = (rx, ry)
gate = rx + rw * .155
box('727b78', rx, ry, rw, rt, -.05, .05)
for i in range(int((rw + 3) / 7)):
    box('faefc0', rx - rw / 2 + i * 7 + 2, ry, 4, .32, 0, .008)
for sign in (-1, 1):
    box('faefc0', rx, ry + sign * rt * .43, rw, .22, 0, .008)
box('f5ecd7', gate, ry + rt / 2 + 6, 9, 12, -.05, .05)
for i in range(-3, 4):
    box('f8f6ed', gate + i, ry, .6, rt * .78, .008, .006)

fx, fy, fw, ft = data['field']
group = '운동장'
origins[group] = (fx, fy)
radius = min(fw, ft) / 2
for j in range(6):
    inset = radius * j * .045
    for line, offset in ((True, 0), (False, .12)):
        m = inset + offset
        color = ('d2dfd4' if snow else '6ca26d') if j == 5 else 'bc674c'
        if min(fw, ft) - 2 * m > 0:
            rounded('f8f6ed' if line else color, fx, fy, fw - 2 * m, ft - 2 * m,
                    radius - m, j * .008 + (0 if line else .004), .004)
w, h = fw * .64, ft * .57
outline(fx, fy, w, h, .048)
box('f8f6ed', fx, fy, .18, h, .049, .01)
for sign in (-1, 1):
    outline(fx + sign * w * .44, fy, w * .12, h * .48, .049)
for j in range(64):
    a, b = j * pi / 32, (j + 1) * pi / 32
    slab('f8f6ed', [(fx + cos(t) * r, fy + sin(t) * r)
                    for t, r in ((a, radius * .21), (b, radius * .21),
                                 (b, radius * .21 - .18), (a, radius * .21 - .18))], .049, .06)

group = '조경'
for x, y, u in data['trees']:
    box('624530', x, y, .7, .7, -.05, 4.2)
    dark = ['e591ab', '548953', 'bd652e', '7c9d96'][season]
    light = ['ffcfd1', '83ac55', 'edab41', 'eff1ed'][season]
    crown(dark if sin(x + y) > 0 else light, x, y, 4.2, u)
    crown(light, x - .18 * u, y + .03 * u, 4.2 + u * .29, u * .79)

for index, (x, y, width, depth, height, floors) in enumerate(data['blocks']):
    if editing:
        group = f"{index+1:02d} {data['names'][index]}"
        origins[group] = (x, y)
    box('b96445', x, y, width, depth, -.04, height)
    box('f3e8cf', x, y, width + .14, depth + .14, height - .45, .45)
    box('f6f7f1' if snow else 'd8d2bf', x, y, width * .92, depth * .88, height, .08)
    box('486570', x, y, width * .52, depth * .34, height + .08, .08)
    for j in range(-2, 3):
        box('c2d3d9', x + j * width * .09, y, .2, depth * .34, height + .16, .08)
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

                def facade(color, span, thickness, z, high):
                    if side % 2:
                        box(color, x + sign * width / 2, y + pos, thickness, span, z, high)
                    else:
                        box(color, x + pos, y + sign * depth / 2, span, thickness, z, high)

                facade('e7dfcb', cw - .36, .12, bottom - .08, ht + .16)
                glass = 'ffda87' if night else ('224456' if door else '79a7b4')
                facade(glass, cw - .6, .16, bottom, ht)
                facade('36505a', .12, .19, bottom, ht)
                if door:
                    facade('efe8d2', cw + 1, 2.8, ch * .83, .4)

collections = {}
parents = {}
materials = {}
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
    if color in materials:
        mesh.materials.append(materials[color])
        continue
    mat = materials[color] = bpy.data.materials.new(color)
    mat.diffuse_color = linear(color)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = linear(color)
    bsdf.inputs['Roughness'].default_value = .24 if color in ('79a7b4', '486570', '224456') else .78
    if color in ('ffda87', 'ebc987'):
        bsdf.inputs['Emission Color'].default_value = linear(color)
        bsdf.inputs['Emission Strength'].default_value = 1.5 if color == 'ffda87' else .45
    mesh.materials.append(mat)

scene.world = bpy.data.worlds.new('Sky')
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value = linear('7495c4' if night else 'ccdeec')
bg.inputs['Strength'].default_value = .52 if night else 1.05
sun = bpy.data.lights.new('Soft light', 'SUN')
sun.energy = .35 if night else 2.7
sun.angle = .15
light = bpy.data.objects.new('Soft light', sun)
light.rotation_euler = (.63, -.53, .22)
scene.collection.objects.link(light)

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
scene.cycles.max_bounces = 3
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
