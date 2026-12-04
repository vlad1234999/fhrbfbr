"""Процедурная геометрия: коробки с правильными UV и нормалями."""
from panda3d.core import (
    ColorAttrib,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    RenderState,
    TextureAttrib,
    Vec4,
)


def _build(name, faces):
    vdata = GeomVertexData(name, GeomVertexFormat.getV3n3t2(), Geom.UHStatic)
    vdata.setNumRows(4 * len(faces))
    vw = GeomVertexWriter(vdata, "vertex")
    nw = GeomVertexWriter(vdata, "normal")
    tw = GeomVertexWriter(vdata, "texcoord")
    prim = GeomTriangles(Geom.UHStatic)
    for i, (corners, normal, su, sv) in enumerate(faces):
        uvs = ((0, 0), (su, 0), (su, sv), (0, sv))
        for c, uv in zip(corners, uvs):
            vw.addData3(*c)
            nw.addData3(*normal)
            tw.addData2(*uv)
        b = i * 4
        prim.addVertices(b, b + 1, b + 2)
        prim.addVertices(b, b + 2, b + 3)
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    return geom


def box_geom_node(name, w, d, h, side_uv=(8.0, 7.0), top_uv=None, roof_color=(0.32, 0.32, 0.34, 1.0)):
    """Коробка с основанием в z=0, центр в (0,0).

    side_uv - сколько метров стены занимает один тайл текстуры (по u и по v).
    top_uv  - если задано, крыша текстурируется тем же материалом (тротуар),
              иначе крыша - отдельная плоская геометрия без текстуры.
    """
    hx, hy = w / 2.0, d / 2.0
    mu, mv = side_uv
    sides = [
        (((-hx, -hy, 0), (hx, -hy, 0), (hx, -hy, h), (-hx, -hy, h)), (0, -1, 0), w / mu, h / mv),
        (((hx, hy, 0), (-hx, hy, 0), (-hx, hy, h), (hx, hy, h)), (0, 1, 0), w / mu, h / mv),
        (((hx, -hy, 0), (hx, hy, 0), (hx, hy, h), (hx, -hy, h)), (1, 0, 0), d / mu, h / mv),
        (((-hx, hy, 0), (-hx, -hy, 0), (-hx, -hy, h), (-hx, hy, h)), (-1, 0, 0), d / mu, h / mv),
    ]
    top_corners = ((-hx, -hy, h), (hx, -hy, h), (hx, hy, h), (-hx, hy, h))
    node = GeomNode(name)
    if top_uv is not None:
        top = (top_corners, (0, 0, 1), w / top_uv[0], d / top_uv[1])
        node.addGeom(_build(name, sides + [top]))
    else:
        node.addGeom(_build(name, sides))
        roof_state = RenderState.make(
            TextureAttrib.makeOff(), ColorAttrib.makeFlat(Vec4(*roof_color))
        )
        node.addGeom(_build(name + "_roof", [(top_corners, (0, 0, 1), 1, 1)]), roof_state)
    return node


def solid_box(parent, size, pos, color, name="box"):
    """Однотонная коробка (для персонажа, деревьев и т.п.)."""
    w, d, h = size
    np = parent.attachNewNode(box_geom_node(name, w, d, h, top_uv=(1.0, 1.0)))
    np.setPos(*pos)
    np.setColor(*color)
    return np
