import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix

# ==============================================================================
# UTILITY & PROCEDURAL MESH HELPERS (HIGH-DETAIL ARCHITECTURAL SUITE V4)
# ==============================================================================

def set_collection(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def arc_points(cx, cy, r, a0, a1, steps=16):
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * (i / steps)
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def build_rounded_corner_points(pts, radii, closed=True, arc_steps=10):
    """Rounds corners of a 2D polyline with exact tangent circular fillets."""
    n = len(pts)
    result = []
    for i in range(n):
        if not closed and (i == 0 or i == n - 1):
            result.append(pts[i])
            continue
        p_prev = Vector(pts[(i - 1) % n])
        p_curr = Vector(pts[i])
        p_next = Vector(pts[(i + 1) % n])
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if r <= 1e-5:
            result.append((p_curr.x, p_curr.y))
            continue

        v1 = (p_prev - p_curr)
        v2 = (p_next - p_curr)
        l1 = v1.length
        l2 = v2.length
        if l1 < 1e-6 or l2 < 1e-6:
            result.append((p_curr.x, p_curr.y))
            continue
        u1 = v1 / l1
        u2 = v2 / l2
        dot = max(-0.9999, min(0.9999, u1.dot(u2)))
        angle = math.acos(dot)
        if angle < 1e-3 or abs(angle - math.pi) < 1e-3:
            result.append((p_curr.x, p_curr.y))
            continue

        tan_half = math.tan(angle / 2.0)
        dist = r / tan_half
        max_d = min(l1, l2) * 0.48
        if dist > max_d:
            dist = max_d
            r = dist * tan_half

        t1 = p_curr + u1 * dist
        t2 = p_curr + u2 * dist

        bis = (u1 + u2).normalized()
        center_dist = r / math.sin(angle / 2.0)
        center = p_curr + bis * center_dist

        a1 = math.atan2(t1.y - center.y, t1.x - center.x)
        a2 = math.atan2(t2.y - center.y, t2.x - center.x)
        da = a2 - a1
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi

        for k in range(arc_steps + 1):
            ang = a1 + da * (k / arc_steps)
            result.append((center.x + math.cos(ang) * r, center.y + math.sin(ang) * r))
    return result


def compute_polyline_arc_lengths(pts):
    lengths = [0.0]
    total = 0.0
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i - 1][0]
        dy = pts[i][1] - pts[i - 1][1]
        total += math.hypot(dx, dy)
        lengths.append(total)
    return lengths, total


def resample_polyline(pts, max_step=0.14):
    """Subdivides polyline spans so height curves & wall profiles remain crisp."""
    if len(pts) < 2:
        return list(pts)
    out = [pts[0]]
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        seg_len = math.hypot(x1 - x0, y1 - y0)
        if seg_len < 1e-5:
            continue
        steps = max(1, int(math.ceil(seg_len / max_step)))
        for k in range(1, steps + 1):
            f = k / steps
            out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    return out


def extrude_closed_2d_slab(name, pts_2d, z_bot, z_top, mat, coll, bevel_top=0.0):
    """Creates a clean solid slab from a 2D closed polygon with flat-cap normal protection."""
    clean_pts = []
    for p in pts_2d:
        if not clean_pts or math.hypot(p[0] - clean_pts[-1][0], p[1] - clean_pts[-1][1]) > 1e-4:
            clean_pts.append(p)
    if len(clean_pts) > 2 and math.hypot(clean_pts[0][0] - clean_pts[-1][0], clean_pts[0][1] - clean_pts[-1][1]) <= 1e-4:
        clean_pts.pop()
    pts_2d = clean_pts

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    set_collection(obj, coll)

    bm = bmesh.new()
    bot_verts = [bm.verts.new((x, y, z_bot)) for (x, y) in pts_2d]
    top_verts = [bm.verts.new((x, y, z_top)) for (x, y) in pts_2d]
    bm.verts.ensure_lookup_table()

    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]))

    bm.faces.new(list(reversed(bot_verts)))
    top_face = bm.faces.new(top_verts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_top > 0.0:
        top_edges = list(top_face.edges)
        bmesh.ops.bevel(bm, geom=top_edges, offset=bevel_top, segments=2, affect='EDGES', clamp_overlap=True)

    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    if mat:
        obj.data.materials.append(mat)
    return obj


def extrude_2d_ribbon_strip(name, pts_2d, half_w, z_bot, z_top, mat, coll):
    """Extrudes a thin continuous architectural band/curb along an open 2D polyline."""
    pts = resample_polyline(pts_2d, max_step=0.25)
    n = len(pts)
    bm = bmesh.new()
    rows = []
    for i in range(n):
        if i == 0:
            tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            tx, ty = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        tl = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / tl, tx / tl
        cx, cy = pts[i]
        v0 = bm.verts.new((cx + nx * half_w, cy + ny * half_w, z_bot))
        v1 = bm.verts.new((cx - nx * half_w, cy - ny * half_w, z_bot))
        v2 = bm.verts.new((cx + nx * half_w, cy + ny * half_w, z_top))
        v3 = bm.verts.new((cx - nx * half_w, cy - ny * half_w, z_top))
        rows.append((v0, v1, v2, v3))

    for i in range(n - 1):
        a0, a1, a2, a3 = rows[i]
        b0, b1, b2, b3 = rows[i + 1]
        bm.faces.new((a2, b2, b3, a3))
        bm.faces.new((a0, b0, b2, a2))
        bm.faces.new((a1, a3, b3, b1))
        bm.faces.new((a0, a1, b1, b0))
    bm.faces.new((rows[0][0], rows[0][2], rows[0][3], rows[0][1]))
    bm.faces.new((rows[-1][0], rows[-1][1], rows[-1][3], rows[-1][2]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(m)
    bm.free()
    for p in m.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    o = bpy.data.objects.new(name, m)
    o.data.materials.append(mat)
    set_collection(o, coll)
    return o


def create_annular_ring(name, cx, cy, r_in, r_out, z_bot, z_top, mat, coll, segs=72, bevel_outer=0.0):
    """Creates a clean quad-loop flat ring with zero n-gon pinching."""
    bm = bmesh.new()
    po = [(cx + math.cos(2 * math.pi * k / segs) * r_out, cy + math.sin(2 * math.pi * k / segs) * r_out) for k in range(segs)]
    pi_ = [(cx + math.cos(2 * math.pi * k / segs) * r_in, cy + math.sin(2 * math.pi * k / segs) * r_in) for k in range(segs)]
    bo = [bm.verts.new((x, y, z_bot)) for (x, y) in po]
    to = [bm.verts.new((x, y, z_top)) for (x, y) in po]
    bi = [bm.verts.new((x, y, z_bot)) for (x, y) in pi_]
    ti = [bm.verts.new((x, y, z_top)) for (x, y) in pi_]
    for k in range(segs):
        nk = (k + 1) % segs
        bm.faces.new((bo[k], bo[nk], to[nk], to[k]))
        bm.faces.new((bi[nk], bi[k], ti[k], ti[nk]))
        bm.faces.new((to[k], to[nk], ti[nk], ti[k]))
        bm.faces.new((bi[k], bi[nk], bo[nk], bo[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_outer > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_outer, segments=1, affect='EDGES', clamp_overlap=True)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    set_collection(obj, coll)
    return obj


def create_curved_arc_extrusion(name, cx, cy, r_in, r_out, a_start_deg, a_end_deg, z_bot, z_top, mat, coll, steps=28, bevel=0.02, add_uv=False):
    """Creates a clean partial-arc solid with optional cylindrical UV mapping."""
    a0 = math.radians(a_start_deg)
    a1 = math.radians(a_end_deg)
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * (i / steps)
        pts.append((cx + math.cos(a) * r_out, cy + math.sin(a) * r_out))
    for i in range(steps, -1, -1):
        a = a0 + (a1 - a0) * (i / steps)
        pts.append((cx + math.cos(a) * r_in, cy + math.sin(a) * r_in))

    obj = extrude_closed_2d_slab(name, pts, z_bot, z_top, mat, coll, bevel_top=bevel)
    if add_uv:
        mesh = obj.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        uv_layer = bm.loops.layers.uv.verify()
        z_span = max(1e-4, z_top - z_bot)
        a_span = max(1e-4, abs(a1 - a0))
        a_min = min(a0, a1)
        for f in bm.faces:
            for l in f.loops:
                v = l.vert.co
                ang = math.atan2(v.y - cy, v.x - cx)
                while ang < a_min - 0.1:
                    ang += 2 * math.pi
                while ang > a_min + a_span + 0.1:
                    ang -= 2 * math.pi
                u = max(0.0, min(1.0, (ang - a_min) / a_span))
                vv = max(0.0, min(1.0, (v.z - z_bot) / z_span))
                l[uv_layer].uv = (u, vv)
        bm.to_mesh(mesh)
        bm.free()
    return obj


def create_profiled_ribbon_wall(
    name,
    pts_center,
    wall_thick,
    z_base,
    height_fn,
    mat_wall,
    mat_gold,
    mat_neon,
    mat_dark,
    coll,
    add_neon=True,
    neon_min_h=1.80,
):
    """Builds a high-detail double-sided architectural ribbon wall with shadow baseboard, vertical panel seams, gold coping, and recessed cyan LED cove."""
    clean_c = []
    for p in pts_center:
        if not clean_c or math.hypot(p[0] - clean_c[-1][0], p[1] - clean_c[-1][1]) > 1e-4:
            clean_c.append(p)
    pts_center = resample_polyline(clean_c, max_step=0.14)
    n = len(pts_center)
    arc_lens, total_len = compute_polyline_arc_lengths(pts_center)

    normals = []
    for i in range(n):
        if i == 0:
            tx, ty = pts_center[1][0] - pts_center[0][0], pts_center[1][1] - pts_center[0][1]
        elif i == n - 1:
            tx, ty = pts_center[-1][0] - pts_center[-2][0], pts_center[-1][1] - pts_center[-2][1]
        else:
            tx, ty = pts_center[i + 1][0] - pts_center[i - 1][0], pts_center[i + 1][1] - pts_center[i - 1][1]
        tl = math.hypot(tx, ty) or 1.0
        normals.append((-ty / tl, tx / tl))

    half_t = wall_thick * 0.5
    heights = [height_fn(pts_center[i][0], pts_center[i][1], arc_lens[i], total_len) for i in range(n)]

    # 1. Dark Recessed Shadow Baseboard Reveal (Z_base to Z_base + 0.05m)
    extrude_2d_ribbon_strip(f"{name}_ShadowBase", pts_center, half_t - 0.02, z_base, z_base + 0.05, mat_dark, coll)

    # 2. Lower Brushed Gold Plinth Accent (Z_base + 0.05m to Z_base + 0.09m)
    extrude_2d_ribbon_strip(f"{name}_LowerGoldPlinth", pts_center, half_t + 0.005, z_base + 0.05, z_base + 0.09, mat_gold, coll)

    # 3. Main White Corian Architectural Wall Body
    z_wall_bot = z_base + 0.09
    bm = bmesh.new()
    rows = []
    for i in range(n):
        cx, cy = pts_center[i]
        nx, ny = normals[i]
        h = max(0.28, heights[i])
        zt = z_base + h - 0.08
        v_bo = bm.verts.new((cx + nx * half_t, cy + ny * half_t, z_wall_bot))
        v_bi = bm.verts.new((cx - nx * half_t, cy - ny * half_t, z_wall_bot))
        v_to = bm.verts.new((cx + nx * half_t, cy + ny * half_t, zt))
        v_ti = bm.verts.new((cx - nx * half_t, cy - ny * half_t, zt))
        rows.append((v_bo, v_bi, v_to, v_ti))

    for i in range(n - 1):
        a0, a1, a2, a3 = rows[i]
        b0, b1, b2, b3 = rows[i + 1]
        bm.faces.new((a0, b0, b2, a2))
        bm.faces.new((a1, a3, b3, b1))
        bm.faces.new((a2, b2, b3, a3))
        bm.faces.new((a0, a1, b1, b0))

    bm.faces.new((rows[0][0], rows[0][2], rows[0][3], rows[0][1]))
    bm.faces.new((rows[-1][0], rows[-1][1], rows[-1][3], rows[-1][2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    wall_mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(wall_mesh)
    bm.free()
    for p in wall_mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    wall_obj = bpy.data.objects.new(name, wall_mesh)
    wall_obj.data.materials.append(mat_wall)
    set_collection(wall_obj, coll)

    # 4. Crisp Vertical Facade Cladding Seam Reveals & EndNose Gold Trim Caps
    seam_step = 2.0
    next_seam = 1.8
    bm_s = bmesh.new()
    for i in range(n):
        if arc_lens[i] >= next_seam and arc_lens[i] < total_len - 0.8:
            next_seam += seam_step
            h = heights[i]
            if h >= 1.65:
                cx, cy = pts_center[i]
                nx, ny = normals[i]
                tx, ty = -ny, nx
                ht = half_t + 0.008
                hw = 0.012
                zt = z_base + h - 0.08
                p_list = [
                    (cx + nx * ht - tx * hw, cy + ny * ht - ty * hw),
                    (cx + nx * ht + tx * hw, cy + ny * ht + ty * hw),
                    (cx - nx * ht + tx * hw, cy - ny * ht + ty * hw),
                    (cx - nx * ht - tx * hw, cy - ny * ht - ty * hw),
                ]
                bv = [bm_s.verts.new((px, py, z_wall_bot)) for (px, py) in p_list]
                tv = [bm_s.verts.new((px, py, zt)) for (px, py) in p_list]
                for k in range(4):
                    nk = (k + 1) % 4
                    bm_s.faces.new((bv[k], bv[nk], tv[nk], tv[k]))
                bm_s.faces.new(tv)
    if len(bm_s.verts) > 0:
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        sm = bpy.data.meshes.new(f"{name}_PanelSeams_Mesh")
        bm_s.to_mesh(sm)
        bm_s.free()
        so = bpy.data.objects.new(f"{name}_PanelSeams", sm)
        so.data.materials.append(mat_dark)
        set_collection(so, coll)
    else:
        bm_s.free()

    # 5. End-Nose Gold Vertical Edge Framing Caps (both ends of corridor wing)
    for end_idx, end_label in [(0, "StartCap"), (-1, "EndCap")]:
        ex, ey = pts_center[end_idx]
        enx, eny = normals[end_idx]
        eh = max(0.30, heights[end_idx])
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ex, ey, z_base + eh * 0.5))
        cap = bpy.context.active_object
        cap.name = f"{name}_{end_label}_Gold"
        cap.scale = (wall_thick + 0.04, 0.06, eh)
        cap.rotation_euler = (0, 0, math.atan2(eny, enx))
        cap.data.materials.append(mat_gold)
        set_collection(cap, coll)

    # 6. Continuous Champagne Gold Top Coping Lip
    gold_half = half_t + 0.022
    bm_g = bmesh.new()
    g_rows = []
    for i in range(n):
        cx, cy = pts_center[i]
        nx, ny = normals[i]
        h = max(0.28, heights[i])
        zb = z_base + h - 0.08
        zt = z_base + h
        v_bo = bm_g.verts.new((cx + nx * gold_half, cy + ny * gold_half, zb))
        v_bi = bm_g.verts.new((cx - nx * gold_half, cy - ny * gold_half, zb))
        v_to = bm_g.verts.new((cx + nx * gold_half, cy + ny * gold_half, zt))
        v_ti = bm_g.verts.new((cx - nx * gold_half, cy - ny * gold_half, zt))
        g_rows.append((v_bo, v_bi, v_to, v_ti))

    for i in range(n - 1):
        a0, a1, a2, a3 = g_rows[i]
        b0, b1, b2, b3 = g_rows[i + 1]
        bm_g.faces.new((a0, b0, b2, a2))
        bm_g.faces.new((a1, a3, b3, b1))
        bm_g.faces.new((a2, b2, b3, a3))
        bm_g.faces.new((a0, a1, b1, b0))

    bm_g.faces.new((g_rows[0][0], g_rows[0][2], g_rows[0][3], g_rows[0][1]))
    bm_g.faces.new((g_rows[-1][0], g_rows[-1][1], g_rows[-1][3], g_rows[-1][2]))
    bmesh.ops.recalc_face_normals(bm_g, faces=bm_g.faces)

    gold_mesh = bpy.data.meshes.new(f"{name}_GoldCap_Mesh")
    bm_g.to_mesh(gold_mesh)
    bm_g.free()
    for p in gold_mesh.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    gold_obj = bpy.data.objects.new(f"{name}_GoldCap", gold_mesh)
    gold_obj.data.materials.append(mat_gold)
    set_collection(gold_obj, coll)

    # 7. Recessed Cyan LED Under-Lip Cove Strip
    if add_neon:
        bm_n = bmesh.new()
        mid_i = n // 2
        mx, my = pts_center[mid_i]
        nx, ny = normals[mid_i]
        d_plus = math.hypot(mx + nx * 0.5, my + ny * 0.5)
        d_minus = math.hypot(mx - nx * 0.5, my - ny * 0.5)
        in_sign = 1.0 if d_plus < d_minus else -1.0

        active_span = []
        for i in range(n):
            if heights[i] >= neon_min_h:
                cx, cy = pts_center[i]
                nx, ny = normals[i]
                off0 = (half_t - 0.005) * in_sign
                off1 = (half_t + 0.025) * in_sign
                zb = z_base + heights[i] - 0.135
                zt = z_base + heights[i] - 0.095
                v0 = bm_n.verts.new((cx + nx * off0, cy + ny * off0, zb))
                v1 = bm_n.verts.new((cx + nx * off1, cy + ny * off1, zb))
                v2 = bm_n.verts.new((cx + nx * off0, cy + ny * off0, zt))
                v3 = bm_n.verts.new((cx + nx * off1, cy + ny * off1, zt))
                active_span.append((v0, v1, v2, v3))
            else:
                if len(active_span) >= 2:
                    for k in range(len(active_span) - 1):
                        a0, a1, a2, a3 = active_span[k]
                        b0, b1, b2, b3 = active_span[k + 1]
                        bm_n.faces.new((a0, b0, b2, a2))
                        bm_n.faces.new((a1, a3, b3, b1))
                        bm_n.faces.new((a2, b2, b3, a3))
                        bm_n.faces.new((a0, a1, b1, b0))
                    bm_n.faces.new((active_span[0][0], active_span[0][2], active_span[0][3], active_span[0][1]))
                    bm_n.faces.new((active_span[-1][0], active_span[-1][1], active_span[-1][3], active_span[-1][2]))
                active_span = []
        if len(active_span) >= 2:
            for k in range(len(active_span) - 1):
                a0, a1, a2, a3 = active_span[k]
                b0, b1, b2, b3 = active_span[k + 1]
                bm_n.faces.new((a0, b0, b2, a2))
                bm_n.faces.new((a1, a3, b3, b1))
                bm_n.faces.new((a2, b2, b3, a3))
                bm_n.faces.new((a0, a1, b1, b0))
            bm_n.faces.new((active_span[0][0], active_span[0][2], active_span[0][3], active_span[0][1]))
            bm_n.faces.new((active_span[-1][0], active_span[-1][1], active_span[-1][3], active_span[-1][2]))

        if len(bm_n.verts) > 0:
            bmesh.ops.recalc_face_normals(bm_n, faces=bm_n.faces)
            neon_mesh = bpy.data.meshes.new(f"{name}_NeonStrip_Mesh")
            bm_n.to_mesh(neon_mesh)
            bm_n.free()
            neon_obj = bpy.data.objects.new(f"{name}_NeonStrip", neon_mesh)
            neon_obj.data.materials.append(mat_neon)
            set_collection(neon_obj, coll)
        else:
            bm_n.free()

    return wall_obj


def half_w_safe(val):
    return val


def create_hollow_cylinder_core(name, cx, cy, r_out, r_in, z_bot, z_top, mat_outer, mat_inner, mat_frame, coll, segs=72):
    """Creates a true hollow open-top cylinder core with seamless cylindrical UVs + vertical LED cabinet mullions."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    outer_b = [bm.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_bot)) for i in range(segs)]
    outer_t = [bm.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_top)) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        u0 = i / segs
        u1 = (i + 1) / segs
        f = bm.faces.new((outer_b[i], outer_b[j], outer_t[j], outer_t[i]))
        f.loops[0][uv_layer].uv = (u0, 0.0)
        f.loops[1][uv_layer].uv = (u1, 0.0)
        f.loops[2][uv_layer].uv = (u1, 1.0)
        f.loops[3][uv_layer].uv = (u0, 1.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_out = bpy.data.meshes.new(f"{name}_Outer_Mesh")
    bm.to_mesh(m_out)
    bm.free()
    for p in m_out.polygons:
        p.use_smooth = True
    obj_out = bpy.data.objects.new(f"{name}_LED_Shell", m_out)
    obj_out.data.materials.append(mat_outer)
    set_collection(obj_out, coll)

    # Inner dark cavity wall + dark floor + top rim annular face
    bm_i = bmesh.new()
    in_b = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_in, cy + math.sin(2 * math.pi * i / segs) * r_in, z_bot + 0.05)) for i in range(segs)]
    in_t = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_in, cy + math.sin(2 * math.pi * i / segs) * r_in, z_top)) for i in range(segs)]
    out_t2 = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_top)) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        bm_i.faces.new((in_b[j], in_b[i], in_t[i], in_t[j]))
        bm_i.faces.new((in_t[i], out_t2[i], out_t2[j], in_t[j]))
    bm_i.faces.new(in_b)
    bmesh.ops.recalc_face_normals(bm_i, faces=bm_i.faces)
    m_in = bpy.data.meshes.new(f"{name}_Inner_Mesh")
    bm_i.to_mesh(m_in)
    bm_i.free()
    for p in m_in.polygons:
        p.use_smooth = (abs(p.normal.z) < 0.85)
    obj_in = bpy.data.objects.new(f"{name}_InnerVoid", m_in)
    obj_in.data.materials.append(mat_inner)
    set_collection(obj_in, coll)

    # Subtle Structural LED Cabinet Vertical Seams (16 flush ribs) + Mid Horizontal Ring Bands
    for r_i in range(16):
        ang = 2 * math.pi * r_i / 16.0
        rx = cx + math.cos(ang) * (r_out + 0.005)
        ry = cy + math.sin(ang) * (r_out + 0.005)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, ry, (z_bot + z_top) * 0.5))
        rib = bpy.context.active_object
        rib.name = f"{name}_LED_Seam_{r_i+1}"
        rib.scale = (0.014, 0.014, z_top - z_bot)
        rib.rotation_euler = (0, 0, ang)
        rib.data.materials.append(mat_frame)
        set_collection(rib, coll)

    return obj_out, obj_in


def create_mashrabiya_curved_lattice(name, pts_2d, z_bot, z_top, thick, mat_gold, coll, n_diag_u=26, n_diag_v=7):
    """Builds a fine double-framed diagonal geometric diamond Mashrabiya lattice screen."""
    bm = bmesh.new()
    n_pts = len(pts_2d)
    arc_lens, total_len = compute_polyline_arc_lengths(pts_2d)

    def sample_pt(u):
        target = max(0.0, min(1.0, u)) * total_len
        for k in range(n_pts - 1):
            if arc_lens[k + 1] >= target or k == n_pts - 2:
                seg_l = max(1e-6, arc_lens[k + 1] - arc_lens[k])
                f = (target - arc_lens[k]) / seg_l
                x = pts_2d[k][0] + (pts_2d[k + 1][0] - pts_2d[k][0]) * f
                y = pts_2d[k][1] + (pts_2d[k + 1][1] - pts_2d[k][1]) * f
                tx = pts_2d[k + 1][0] - pts_2d[k][0]
                ty = pts_2d[k + 1][1] - pts_2d[k][1]
                tl = math.hypot(tx, ty) or 1.0
                return x, y, -ty / tl, tx / tl
        return pts_2d[-1][0], pts_2d[-1][1], 0.0, 1.0

    def add_bar(u0, z0, u1, z1, bar_w=0.024, bar_t=thick):
        x0, y0, nx0, ny0 = sample_pt(u0)
        x1, y1, nx1, ny1 = sample_pt(u1)
        p0 = Vector((x0, y0, z0))
        p1 = Vector((x1, y1, z1))
        d = p1 - p0
        if d.length < 1e-4:
            return
        mid = (p0 + p1) * 0.5
        n_avg = Vector(((nx0 + nx1) * 0.5, (ny0 + ny1) * 0.5, 0.0)).normalized()
        tangent = d.normalized()
        up_perp = tangent.cross(n_avg).normalized()
        ht = bar_t * 0.5
        hw = bar_w * 0.5
        offsets = [
            -d * 0.5 - n_avg * ht - up_perp * hw,
            -d * 0.5 + n_avg * ht - up_perp * hw,
            -d * 0.5 + n_avg * ht + up_perp * hw,
            -d * 0.5 - n_avg * ht + up_perp * hw,
             d * 0.5 - n_avg * ht - up_perp * hw,
             d * 0.5 + n_avg * ht - up_perp * hw,
             d * 0.5 + n_avg * ht + up_perp * hw,
             d * 0.5 - n_avg * ht + up_perp * hw,
        ]
        vs = [bm.verts.new(mid + off) for off in offsets]
        bm.faces.new((vs[0], vs[1], vs[2], vs[3]))
        bm.faces.new((vs[4], vs[7], vs[6], vs[5]))
        bm.faces.new((vs[0], vs[4], vs[5], vs[1]))
        bm.faces.new((vs[1], vs[5], vs[6], vs[2]))
        bm.faces.new((vs[2], vs[6], vs[7], vs[3]))
        bm.faces.new((vs[3], vs[7], vs[4], vs[0]))

    rail_steps = max(14, n_pts)
    for k in range(rail_steps):
        u0, u1 = k / rail_steps, (k + 1) / rail_steps
        add_bar(u0, z_top - 0.035, u1, z_top - 0.035, bar_w=0.07, bar_t=thick + 0.03)
        add_bar(u0, z_bot + 0.035, u1, z_bot + 0.035, bar_w=0.07, bar_t=thick + 0.03)

    # Vertical structural mullions dividing lattice bays cleanly
    for m_u in [0.0, 0.25, 0.5, 0.75, 1.0]:
        add_bar(m_u, z_bot, m_u, z_top, bar_w=0.055, bar_t=thick + 0.025)

    h_span = z_top - z_bot - 0.07
    z0_b = z_bot + 0.035
    for iu in range(n_diag_u):
        u_a, u_b = iu / n_diag_u, (iu + 1) / n_diag_u
        for iv in range(n_diag_v):
            za = z0_b + h_span * (iv / n_diag_v)
            zb = z0_b + h_span * ((iv + 1) / n_diag_v)
            add_bar(u_a, za, u_b, zb, bar_w=0.022, bar_t=thick * 0.7)
            add_bar(u_a, zb, u_b, za, bar_w=0.022, bar_t=thick * 0.7)

    for iv in range(1, n_diag_v):
        zh = z0_b + h_span * (iv / n_diag_v)
        for iu in range(0, rail_steps, 2):
            add_bar(iu / rail_steps, zh, min(1.0, (iu + 2) / rail_steps), zh, bar_w=0.015, bar_t=thick * 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_gold)
    set_collection(obj, coll)
    return obj


def create_fluted_cylinder_drum(name, cx, cy, r_base, z_bot, z_top, num_flutes, flute_depth, mat, coll):
    """Builds a sculpted vertically fluted architectural cylinder base."""
    segs = num_flutes * 4
    pts = []
    for k in range(segs):
        a = 2 * math.pi * k / segs
        r = r_base - flute_depth * (0.5 - 0.5 * math.cos(num_flutes * a))
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return extrude_closed_2d_slab(name, pts, z_bot, z_top, mat, coll, bevel_top=0.008)


def create_segmented_curved_sofa(name, cx, cy, r_in, r_out, a0_deg, a1_deg, z_floor, n_segments, mat_plinth, mat_leather, mat_pillow_a, mat_pillow_b, coll):
    """Builds a tailored multi-cushion curved sofa with individual beveled cushions, wrap back, and throw pillows."""
    create_curved_arc_extrusion(
        f"{name}_Plinth", cx, cy, r_in + 0.06, r_out - 0.04, a0_deg + 1, a1_deg - 1,
        z_floor, z_floor + 0.09, mat_plinth, coll, steps=26, bevel=0.01
    )

    span = (a1_deg - a0_deg) / n_segments
    gap = 1.6  # crisp cushion seam gap in degrees
    for k in range(n_segments):
        sa0 = a0_deg + k * span + gap * 0.5
        sa1 = a0_deg + (k + 1) * span - gap * 0.5
        # Seat cushion
        create_curved_arc_extrusion(
            f"{name}_SeatCushion_{k+1}", cx, cy, r_in, r_out - 0.02, sa0, sa1,
            z_floor + 0.09, z_floor + 0.39, mat_leather, coll, steps=8, bevel=0.045
        )
        # Backrest cushion
        create_curved_arc_extrusion(
            f"{name}_BackCushion_{k+1}", cx, cy, r_out - 0.30, r_out, sa0, sa1,
            z_floor + 0.36, z_floor + 0.80, mat_leather, coll, steps=8, bevel=0.045
        )
        # Angled throw pillow resting inside each backrest joint
        if k < n_segments - 1:
            p_ang = math.radians(a0_deg + (k + 1) * span)
            pr = r_out - 0.38
            px = cx + math.cos(p_ang) * pr
            py = cy + math.sin(p_ang) * pr
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, z_floor + 0.53))
            pil = bpy.context.active_object
            pil.name = f"{name}_Pillow_{k+1}"
            pil.scale = (0.14, 0.36, 0.30)
            pil.rotation_euler = (0, math.radians(-22), p_ang + math.radians(15 if k % 2 == 0 else -15))
            pil.data.materials.append(mat_pillow_a if k % 2 == 0 else mat_pillow_b)
            set_collection(pil, coll)

    # Rounded end armrests
    for a_deg, a_lbl in [(a0_deg + 2.5, "Arm_Start"), (a1_deg - 2.5, "Arm_End")]:
        a = math.radians(a_deg)
        r_mid = (r_in + r_out) * 0.5
        ax = cx + math.cos(a) * r_mid
        ay = cy + math.sin(a) * r_mid
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ax, ay, z_floor + 0.38))
        arm = bpy.context.active_object
        arm.name = f"{name}_{a_lbl}"
        arm.scale = (r_out - r_in - 0.04, 0.16, 0.52)
        arm.rotation_euler = (0, 0, a)
        arm.data.materials.append(mat_leather)
        set_collection(arm, coll)


def create_detailed_chair(name, loc, rot_z, mat_seat, mat_chrome, mat_dark, coll, style="office"):
    """Creates a multi-part ergonomic office/conference chair with 5-star caster base & armrests, or a designer barstool."""
    x, y, z = loc
    if style == "stool":
        bpy.ops.mesh.primitive_cylinder_add(radius=0.21, depth=0.025, location=(x, y, z + 0.012), vertices=24)
        base = bpy.context.active_object
        base.name = f"{name}_Base"
        base.data.materials.append(mat_chrome)
        set_collection(base, coll)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.024, depth=0.68, location=(x, y, z + 0.35), vertices=14)
        stem = bpy.context.active_object
        stem.name = f"{name}_Stem"
        stem.data.materials.append(mat_chrome)
        set_collection(stem, coll)

        # Footrest ring torus
        bpy.ops.mesh.primitive_torus_add(major_radius=0.17, minor_radius=0.012, location=(x, y, z + 0.28), major_segments=24, minor_segments=8)
        f_ring = bpy.context.active_object
        f_ring.name = f"{name}_Footring"
        f_ring.data.materials.append(mat_chrome)
        set_collection(f_ring, coll)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.20, depth=0.075, location=(x, y, z + 0.71), vertices=24)
        seat = bpy.context.active_object
        seat.name = f"{name}_Seat"
        seat.data.materials.append(mat_seat)
        set_collection(seat, coll)

        # Low curved backrest
        create_curved_arc_extrusion(
            f"{name}_Back", x, y, 0.16, 0.21,
            math.degrees(rot_z) + 118, math.degrees(rot_z) + 242,
            z + 0.74, z + 0.92, mat_seat, coll, steps=12, bevel=0.015
        )
    else:
        # 5-Star Spider Base Spokes
        for k in range(5):
            sa = rot_z + 2 * math.pi * k / 5.0
            sx = x + math.cos(sa) * 0.14
            sy = y + math.sin(sa) * 0.14
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, z + 0.04))
            sp = bpy.context.active_object
            sp.name = f"{name}_StarLeg_{k+1}"
            sp.scale = (0.28, 0.032, 0.025)
            sp.rotation_euler = (0, 0, sa)
            sp.data.materials.append(mat_chrome)
            set_collection(sp, coll)

            cx_w = x + math.cos(sa) * 0.26
            cy_w = y + math.sin(sa) * 0.26
            bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.025, location=(cx_w, cy_w, z + 0.015), vertices=10)
            wh = bpy.context.active_object
            wh.name = f"{name}_Caster_{k+1}"
            wh.data.materials.append(mat_dark)
            set_collection(wh, coll)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.38, location=(x, y, z + 0.23), vertices=14)
        stem = bpy.context.active_object
        stem.name = f"{name}_Lift"
        stem.data.materials.append(mat_chrome)
        set_collection(stem, coll)

        # Beveled Seat Cushion
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z + 0.44))
        seat = bpy.context.active_object
        seat.name = f"{name}_Seat"
        seat.scale = (0.44, 0.45, 0.07)
        seat.rotation_euler = (0, 0, rot_z)
        seat.data.materials.append(mat_seat)
        set_collection(seat, coll)

        # Curved Upholstered Backrest
        bx = x - math.cos(rot_z) * 0.20
        by = y - math.sin(rot_z) * 0.20
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, z + 0.70))
        back = bpy.context.active_object
        back.name = f"{name}_Back"
        back.scale = (0.065, 0.43, 0.48)
        back.rotation_euler = (0, math.radians(-9), rot_z)
        back.data.materials.append(mat_seat)
        set_collection(back, coll)

        # Dual Armrests (chrome stem + dark/cream pad)
        for side_s in [-0.24, 0.24]:
            ax = x - math.sin(rot_z) * side_s
            ay = y + math.cos(rot_z) * side_s
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ax, ay, z + 0.56))
            arm_v = bpy.context.active_object
            arm_v.name = f"{name}_Arm_{side_s:.1f}"
            arm_v.scale = (0.03, 0.03, 0.20)
            arm_v.rotation_euler = (0, 0, rot_z)
            arm_v.data.materials.append(mat_chrome)
            set_collection(arm_v, coll)

            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ax, ay, z + 0.65))
            arm_p = bpy.context.active_object
            arm_p.name = f"{name}_ArmPad_{side_s:.1f}"
            arm_p.scale = (0.28, 0.055, 0.025)
            arm_p.rotation_euler = (0, 0, rot_z)
            arm_p.data.materials.append(mat_dark)
            set_collection(arm_p, coll)


def create_detailed_console_station(name, cx, cy, r_mid, a0_deg, a1_deg, z_floor, mat_body, mat_top, mat_gold, mat_neon, mat_screen, mat_dark, mat_chrome, mat_seat, coll, num_screens=2, add_stools=True):
    """Builds a high-detail curved operator/demo workstation with recessed glow plinth, cantilevered top, articulated tilted screens, keyboards, and chairs."""
    # Recessed dark kickplate + cyan glow under-strip
    create_curved_arc_extrusion(
        f"{name}_Kick", cx, cy, r_mid - 0.22, r_mid + 0.22, a0_deg + 2, a1_deg - 2,
        z_floor, z_floor + 0.06, mat_gold, coll, steps=16, bevel=0.0
    )
    create_curved_arc_extrusion(
        f"{name}_UnderGlow", cx, cy, r_mid - 0.24, r_mid + 0.24, a0_deg + 3, a1_deg - 3,
        z_floor + 0.06, z_floor + 0.085, mat_neon, coll, steps=16, bevel=0.0
    )
    # Main curved body + cantilevered counter slab
    create_curved_arc_extrusion(
        f"{name}_Body", cx, cy, r_mid - 0.26, r_mid + 0.26, a0_deg + 1, a1_deg - 1,
        z_floor + 0.085, z_floor + 0.88, mat_body, coll, steps=20, bevel=0.015
    )
    create_curved_arc_extrusion(
        f"{name}_CounterTop", cx, cy, r_mid - 0.31, r_mid + 0.31, a0_deg, a1_deg,
        z_floor + 0.88, z_floor + 0.94, mat_top, coll, steps=20, bevel=0.02
    )

    for m_i in range(num_screens):
        frac = (m_i + 1) / (num_screens + 1)
        ang = math.radians(a0_deg + (a1_deg - a0_deg) * frac)
        mx = cx + math.cos(ang) * r_mid
        my = cy + math.sin(ang) * r_mid

        # Chrome monitor arm & base plate
        bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=0.18, location=(mx, my, z_floor + 1.03), vertices=10)
        arm = bpy.context.active_object
        arm.name = f"{name}_Arm_{m_i+1}"
        arm.data.materials.append(mat_chrome)
        set_collection(arm, coll)

        # Dark monitor bezel housing + glowing tilted screen
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx, my, z_floor + 1.15))
        bez = bpy.context.active_object
        bez.name = f"{name}_Bezel_{m_i+1}"
        bez.scale = (0.032, 0.56, 0.33)
        bez.rotation_euler = (0, math.radians(-18), ang)
        bez.data.materials.append(mat_dark)
        set_collection(bez, coll)

        fx = mx - math.cos(ang) * 0.018
        fy = my - math.sin(ang) * 0.018
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(fx, fy, z_floor + 1.155))
        scr = bpy.context.active_object
        scr.name = f"{name}_Screen_{m_i+1}"
        scr.scale = (0.008, 0.52, 0.29)
        scr.rotation_euler = (0, math.radians(-18), ang)
        scr.data.materials.append(mat_screen)
        set_collection(scr, coll)

        # Slim wireless keyboard on countertop in front of monitor
        kx = cx + math.cos(ang) * (r_mid - 0.14)
        ky = cy + math.sin(ang) * (r_mid - 0.14)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kx, ky, z_floor + 0.948))
        kb = bpy.context.active_object
        kb.name = f"{name}_Keyboard_{m_i+1}"
        kb.scale = (0.12, 0.32, 0.012)
        kb.rotation_euler = (0, 0, ang)
        kb.data.materials.append(mat_dark)
        set_collection(kb, coll)

        # Ergonomic stool/chair placed cleanly on the inward operator side
        if add_stools:
            sx = cx + math.cos(ang) * (r_mid - 0.62)
            sy = cy + math.sin(ang) * (r_mid - 0.62)
            create_detailed_chair(f"{name}_Stool_{m_i+1}", (sx, sy, z_floor), ang, mat_seat, mat_chrome, mat_dark, coll, style="stool")


def create_curved_video_wall_segments(name, cx, cy, r_in, a0_deg, a1_deg, z_bot, z_top, num_panels, mat_bezel, mat_screen, mat_chrome, coll):
    """Builds a multi-panel curved video wall with dark housing, hairline tile mullions, wall-mount brackets, and UVs."""
    span = (a1_deg - a0_deg) / num_panels
    gap = 0.8
    # Structural Rear Wall Frame Bar
    create_curved_arc_extrusion(
        f"{name}_RearFrame", cx, cy, r_in + 0.04, r_in + 0.09, a0_deg, a1_deg,
        z_bot - 0.04, z_top + 0.04, mat_bezel, coll, steps=20, bevel=0.01
    )
    for p_i in range(num_panels):
        pa0 = a0_deg + p_i * span + gap * 0.5
        pa1 = a0_deg + (p_i + 1) * span - gap * 0.5
        create_curved_arc_extrusion(
            f"{name}_PanelScreen_{p_i+1}", cx, cy, r_in, r_in + 0.045, pa0, pa1,
            z_bot, z_top, mat_screen, coll, steps=10, bevel=0.005, add_uv=True
        )
    # Brushed metal floor stanchions / rear wall anchor struts
    for f_i in [0.15, 0.5, 0.85]:
        a = math.radians(a0_deg + (a1_deg - a0_deg) * f_i)
        sx = cx + math.cos(a) * (r_in + 0.07)
        sy = cy + math.sin(a) * (r_in + 0.07)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=z_bot - 0.14, location=(sx, sy, 0.14 + (z_bot - 0.14) * 0.5), vertices=10)
        st = bpy.context.active_object
        st.name = f"{name}_Strut_{f_i:.2f}"
        st.data.materials.append(mat_chrome)
        set_collection(st, coll)


# ==============================================================================
# MAIN HIGH-DETAIL SCENE CONSTRUCTION (V4)
# ==============================================================================

def create_tripo_stand_v4():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'METERS'

    def get_coll(name):
        if name in bpy.data.collections:
            return bpy.data.collections[name]
        c = bpy.data.collections.new(name)
        scene.collection.children.link(c)
        return c

    coll_platform = get_coll("00_Platform_and_Boulevard")
    coll_core     = get_coll("01_Central_LED_Core_and_Halos")
    coll_nw       = get_coll("02_NW_IT_Command_Bay")
    coll_ne       = get_coll("03_NE_OT_Diorama_Bay")
    coll_sw       = get_coll("04_SW_Visitor_Lounge_Bar")
    coll_se       = get_coll("05_SE_Boardroom_VIP_Majlis")
    coll_lights   = get_coll("06_Cameras_and_Lighting")

    # --------------------------------------------------------------------------
    # 1. MATERIALS & PROCEDURAL GRAPHIC SHADERS
    # --------------------------------------------------------------------------
    mats = {}

    def make_pbr(name, base_color=(0.9, 0.9, 0.9, 1.0), roughness=0.25, metallic=0.0, alpha=1.0, transmission=0.0, emit_col=None, emit_str=1.0):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = transmission
        if emit_col and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emit_col
            bsdf.inputs["Emission Strength"].default_value = emit_str
        if alpha < 0.99:
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = 'BLENDED'
            elif hasattr(mat, "blend_method"):
                mat.blend_method = 'BLEND'
        mats[name] = mat
        return mat

    def make_uv_waterfall_shader(name):
        """Seamless UV-mapped 360-degree cascading cyan waterfall + subtle LED matrix grid."""
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.002, 0.008, 0.025, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.14
        bsdf.inputs["Metallic"].default_value = 0.45

        tex_coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (24.0, 2.2, 1.0)

        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 2.6
        noise.inputs["Detail"].default_value = 8.0
        noise.inputs["Roughness"].default_value = 0.72

        vor = nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 6.2

        # Fine vertical LED grid lines via UV Wave X
        grid_wave = nodes.new("ShaderNodeTexWave")
        grid_wave.wave_type = 'BANDS'
        grid_wave.bands_direction = 'X'
        grid_wave.inputs["Scale"].default_value = 64.0
        grid_wave.inputs["Distortion"].default_value = 0.0

        mix_stream = nodes.new("ShaderNodeMix")
        mix_stream.data_type = 'FLOAT'
        mix_stream.inputs[0].default_value = 0.35

        mult_grid = nodes.new("ShaderNodeMath")
        mult_grid.operation = 'MULTIPLY'

        grid_remap = nodes.new("ShaderNodeMapRange")
        grid_remap.inputs["From Min"].default_value = 0.0
        grid_remap.inputs["From Max"].default_value = 1.0
        grid_remap.inputs["To Min"].default_value = 0.65
        grid_remap.inputs["To Max"].default_value = 1.0

        ramp = nodes.new("ShaderNodeValToRGB")
        elems = ramp.color_ramp.elements
        elems[0].position = 0.25
        elems[0].color = (0.002, 0.012, 0.055, 1.0)
        elems[1].position = 0.56
        elems[1].color = (0.0, 0.72, 1.0, 1.0)
        e_mid = ramp.color_ramp.elements.new(0.40)
        e_mid.color = (0.006, 0.20, 0.62, 1.0)
        e_hi = ramp.color_ramp.elements.new(0.70)
        e_hi.color = (0.45, 0.96, 1.0, 1.0)

        links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
        links.new(tex_coord.outputs["UV"], grid_wave.inputs["Vector"])
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        links.new(mapping.outputs["Vector"], vor.inputs["Vector"])
        links.new(noise.outputs["Fac"], mix_stream.inputs[2])
        links.new(vor.outputs["Distance"], mix_stream.inputs[3])
        links.new(grid_wave.outputs["Fac"], grid_remap.inputs["Value"])
        links.new(mix_stream.outputs[0], mult_grid.inputs[0])
        links.new(grid_remap.outputs["Result"], mult_grid.inputs[1])
        links.new(mult_grid.outputs["Value"], ramp.inputs["Fac"])
        if "Emission Color" in bsdf.inputs:
            links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 2.8

        mats[name] = mat
        return mat

    def make_radar_ui_shader(name):
        """Detailed concentric HUD radar UI with bright cyan rings + grid."""
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.005, 0.02, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.08

        tex_coord = nodes.new("ShaderNodeTexCoord")
        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = 'RINGS'
        wave.rings_direction = 'SPHERICAL'
        wave.inputs["Scale"].default_value = 18.0
        wave.inputs["Distortion"].default_value = 1.4

        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = (0.004, 0.02, 0.065, 1.0)
        ramp.color_ramp.elements[1].position = 0.78
        ramp.color_ramp.elements[1].color = (0.03, 0.80, 1.0, 1.0)

        links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])
        links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        if "Emission Color" in bsdf.inputs:
            links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 2.0

        mats[name] = mat
        return mat

    def make_scada_ui_shader(name):
        """UV-mapped panoramic SCADA/OT telemetry screen graphics (charts & status matrices)."""
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.006, 0.018, 0.045, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.08

        tex_coord = nodes.new("ShaderNodeTexCoord")
        brick = nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 6.0
        brick.inputs["Mortar Size"].default_value = 0.04
        brick.inputs["Color1"].default_value = (0.008, 0.04, 0.10, 1.0)
        brick.inputs["Color2"].default_value = (0.015, 0.14, 0.30, 1.0)
        brick.inputs["Mortar"].default_value = (0.03, 0.72, 0.95, 1.0)

        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = 'BANDS'
        wave.inputs["Scale"].default_value = 12.0
        wave.inputs["Distortion"].default_value = 3.5

        mix_c = nodes.new("ShaderNodeMix")
        mix_c.data_type = 'RGBA'
        mix_c.inputs[0].default_value = 0.30

        links.new(tex_coord.outputs["UV"], brick.inputs["Vector"])
        links.new(tex_coord.outputs["UV"], wave.inputs["Vector"])
        links.new(brick.outputs["Color"], mix_c.inputs[6])
        links.new(wave.outputs["Color"], mix_c.inputs[7])
        if "Emission Color" in bsdf.inputs:
            links.new(mix_c.outputs[2], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.65

        mats[name] = mat
        return mat

    make_pbr("Mat_Concrete_Hall", (0.44, 0.45, 0.46, 1.0), roughness=0.90)
    make_pbr("Mat_Obsidian_Boulevard", (0.010, 0.012, 0.015, 1.0), roughness=0.14, metallic=0.06)
    make_pbr("Mat_Void_Black", (0.004, 0.004, 0.005, 1.0), roughness=0.96, metallic=0.0)
    make_pbr("Mat_Deck_White_Resin", (0.92, 0.925, 0.935, 1.0), roughness=0.18, metallic=0.02)
    make_pbr("Mat_Corian_White", (0.945, 0.95, 0.955, 1.0), roughness=0.19)
    make_pbr("Mat_Champagne_Gold", (0.78, 0.64, 0.42, 1.0), roughness=0.24, metallic=0.92)
    make_pbr("Mat_Mashrabiya_Gold", (0.82, 0.67, 0.40, 1.0), roughness=0.25, metallic=0.92)
    make_pbr("Mat_Halo_Metallic", (0.24, 0.27, 0.30, 1.0), roughness=0.22, metallic=0.88)
    make_pbr("Mat_Dark_Metal", (0.07, 0.08, 0.09, 1.0), roughness=0.28, metallic=0.85)
    make_pbr("Mat_Chrome", (0.91, 0.92, 0.94, 1.0), roughness=0.08, metallic=0.98)
    make_pbr("Mat_Glass_Boardroom", (0.30, 0.44, 0.46, 1.0), roughness=0.04, metallic=0.05, alpha=0.26, transmission=0.70)
    make_pbr("Mat_Glass_Diorama", (0.75, 0.90, 0.92, 1.0), roughness=0.02, alpha=0.20, transmission=0.80)
    make_pbr("Mat_Glass_Holo", (0.08, 0.55, 0.80, 1.0), roughness=0.06, alpha=0.48, transmission=0.55, emit_col=(0.02, 0.50, 0.82, 1.0), emit_str=1.3)
    make_pbr("Mat_Leather_Cream", (0.86, 0.79, 0.68, 1.0), roughness=0.52)
    make_pbr("Mat_Leather_Taupe", (0.22, 0.18, 0.16, 1.0), roughness=0.48)
    make_pbr("Mat_Pillow_Gold", (0.72, 0.58, 0.36, 1.0), roughness=0.65)
    make_pbr("Mat_Wood_Walnut", (0.18, 0.10, 0.055, 1.0), roughness=0.34)
    make_pbr("Mat_Wood_Majlis", (0.36, 0.21, 0.11, 1.0), roughness=0.36)
    make_pbr("Mat_Wood_Slats", (0.58, 0.40, 0.24, 1.0), roughness=0.38)
    make_pbr("Mat_Rug_Sand", (0.78, 0.72, 0.64, 1.0), roughness=0.82)
    make_pbr("Mat_Marble_White", (0.90, 0.90, 0.91, 1.0), roughness=0.12)
    make_pbr("Mat_Diorama_Green", (0.18, 0.48, 0.28, 1.0), roughness=0.68)
    make_pbr("Mat_Diorama_Tree", (0.12, 0.38, 0.20, 1.0), roughness=0.75)
    make_pbr("Mat_City_Building", (0.58, 0.68, 0.74, 1.0), roughness=0.22, metallic=0.35)
    make_pbr("Mat_Porcelain", (0.96, 0.96, 0.97, 1.0), roughness=0.10)

    make_pbr("Mat_Neon_Cyan", (0.0, 0.74, 0.95, 1.0), roughness=0.10, emit_col=(0.0, 0.78, 0.98, 1.0), emit_str=3.0)
    make_pbr("Mat_Neon_Turquoise", (0.0, 0.84, 0.76, 1.0), roughness=0.10, emit_col=(0.0, 0.86, 0.78, 1.0), emit_str=2.6)
    make_pbr("Mat_Warm_Lamp", (1.0, 0.75, 0.38, 1.0), roughness=0.2, emit_col=(1.0, 0.72, 0.34, 1.0), emit_str=4.5)

    make_uv_waterfall_shader("Mat_Cylinder_Waterfall")
    make_radar_ui_shader("Mat_Radar_UI")
    make_scada_ui_shader("Mat_SCADA_UI")

    # --------------------------------------------------------------------------
    # 2. PLATFORM BASE, OBSIDIAN BOULEVARD & DECK UNDER-GLOW
    # --------------------------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.02))
    hall = bpy.context.active_object
    hall.name = "Expo_Hall_Concrete_Floor"
    hall.scale = (140.0, 140.0, 0.04)
    hall.data.materials.append(mats["Mat_Concrete_Hall"])
    set_collection(hall, coll_platform)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.015))
    edge_glow = bpy.context.active_object
    edge_glow.name = "Stand_Perimeter_Cyan_Glow"
    edge_glow.scale = (20.12, 20.12, 0.03)
    edge_glow.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(edge_glow, coll_platform)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.065))
    obsidian_base = bpy.context.active_object
    obsidian_base.name = "Boulevard_Obsidian_Base_20x20m"
    obsidian_base.scale = (20.0, 20.0, 0.07)
    obsidian_base.data.materials.append(mats["Mat_Obsidian_Boulevard"])
    set_collection(obsidian_base, coll_platform)

    # 7 Concentric Glowing Cyan Floor Rings around Central Tower
    for idx, rad in enumerate([2.05, 2.25, 2.45, 2.65, 2.85, 3.05, 3.25]):
        create_annular_ring(f"Center_Floor_Ring_{idx+1}", 0, 0, rad - 0.013, rad + 0.013, 0.098, 0.104, mats["Mat_Neon_Cyan"], coll_platform, segs=72)

    # Swept Dual Cyan Boulevard Rails
    for sx, sy in [(-1, 1), (1, 1), (1, -1), (-1, -1)]:
        for t_idx, offset in enumerate([1.28, 0.92]):
            r_fil = 4.60 - offset
            pts_track = [(offset, 9.96), (offset, 4.60)]
            pts_track.extend(arc_points(4.60, 4.60, r_fil, math.pi, 1.5 * math.pi, steps=22)[1:-1])
            pts_track.extend([(4.60, offset), (9.96, offset)])
            pts_mirrored = [(sx * x, sy * y) for (x, y) in pts_track]
            extrude_2d_ribbon_strip(f"Boulevard_Swept_Track_{sx}_{sy}_{t_idx}", pts_mirrored, 0.015, 0.098, 0.104, mats["Mat_Neon_Cyan"], coll_platform)

    # 4 Raised White Satin Quadrant Floor Decks + Recessed Under-Step Cyan Rim Light
    deck_ne_raw = [(1.65, 4.60), (1.65, 10.0), (10.0, 10.0), (10.0, 1.65), (4.60, 1.65)]
    deck_ne_rounded = build_rounded_corner_points(deck_ne_raw, [0.0, 0.65, 1.85, 0.65, 0.0], closed=False, arc_steps=14)
    inner_flare = arc_points(4.60, 4.60, 2.95, 1.5 * math.pi, math.pi, steps=24)
    deck_ne_loop = deck_ne_rounded + inner_flare[1:-1]

    # Inner LED under-step offset slightly inward around corridor/hub edges
    deck_ne_glow_raw = [(1.71, 4.62), (1.71, 9.94), (9.94, 9.94), (9.94, 1.71), (4.62, 1.71)]
    deck_ne_glow_r = build_rounded_corner_points(deck_ne_glow_raw, [0.0, 0.60, 1.80, 0.60, 0.0], closed=False, arc_steps=12)
    deck_ne_glow_loop = deck_ne_glow_r + arc_points(4.62, 4.62, 2.91, 1.5 * math.pi, math.pi, steps=20)[1:-1]

    quad_specs = [
        ("Deck_NW_IT_Security", -1,  1, coll_nw),
        ("Deck_NE_OT_Security",  1,  1, coll_ne),
        ("Deck_SW_Visitor_Lounge", -1, -1, coll_sw),
        ("Deck_SE_Executive_Haven", 1, -1, coll_se),
    ]
    for q_name, sx, sy, q_coll in quad_specs:
        q_pts = [(sx * x, sy * y) for (x, y) in deck_ne_loop]
        qg_pts = [(sx * x, sy * y) for (x, y) in deck_ne_glow_loop]
        if sx * sy < 0:
            q_pts = list(reversed(q_pts))
            qg_pts = list(reversed(qg_pts))
        extrude_closed_2d_slab(f"{q_name}_UnderGlow", qg_pts, 0.098, 0.118, mats["Mat_Neon_Cyan"], q_coll, bevel_top=0.0)
        extrude_closed_2d_slab(q_name, q_pts, 0.115, 0.155, mats["Mat_Deck_White_Resin"], q_coll, bevel_top=0.012)

    # --------------------------------------------------------------------------
    # 3. CENTRAL 360° CORE FOUNTAIN PLINTH, WATERFALL TOWER & HALO CHANDELIER
    # --------------------------------------------------------------------------
    # Stepped 3-tier Illuminated Fountain Podium Base
    create_annular_ring("Core_Base_Step1_Dark", 0, 0, 1.70, 2.02, 0.10, 0.18, mats["Mat_Dark_Metal"], coll_core, segs=72)
    create_annular_ring("Core_Base_Step2_Gold", 0, 0, 1.65, 1.92, 0.18, 0.28, mats["Mat_Champagne_Gold"], coll_core, segs=72)
    create_annular_ring("Core_Base_WaterTrough_Glow", 0, 0, 1.68, 1.85, 0.28, 0.34, mats["Mat_Neon_Cyan"], coll_core, segs=72)
    create_annular_ring("Core_Base_LowerClampingRing", 0, 0, 1.68, 1.77, 0.34, 0.42, mats["Mat_Dark_Metal"], coll_core, segs=72)

    # Hollow 360° Waterfall Cylinder with Seamless UV Matrix & 16 Mullions
    create_hollow_cylinder_core(
        "Core_Tower", 0.0, 0.0, 1.72, 1.48, 0.42, 5.12,
        mats["Mat_Cylinder_Waterfall"], mats["Mat_Void_Black"], mats["Mat_Dark_Metal"], coll_core, segs=72
    )
    # Horizontal gold/metal architectural accent collars around top and bottom of cylinder
    create_annular_ring("Core_Top_Rim_Dark", 0, 0, 1.47, 1.77, 5.08, 5.16, mats["Mat_Halo_Metallic"], coll_core, segs=72, bevel_outer=0.008)
    create_annular_ring("Core_Top_Rim_CyanLED", 0, 0, 1.74, 1.78, 5.10, 5.14, mats["Mat_Neon_Cyan"], coll_core, segs=72)

    # Detailed 4-Tier Suspended Architectural Halo Chandelier (Z = 5.45m)
    halo_radii = [(2.00, 2.24), (2.42, 2.66), (2.84, 3.08), (3.26, 3.50)]
    for h_i, (r_in, r_out) in enumerate(halo_radii):
        z_h = 5.42 + h_i * 0.035
        # Brushed titanium sculpted upper housing
        create_annular_ring(f"Halo_Titanium_Body_{h_i+1}", 0, 0, r_in, r_out, z_h + 0.035, z_h + 0.145, mats["Mat_Halo_Metallic"], coll_core, segs=72, bevel_outer=0.01)
        # Champagne gold outer/top hairline ring accent
        create_annular_ring(f"Halo_Gold_Accent_{h_i+1}", 0, 0, r_out - 0.025, r_out + 0.005, z_h + 0.135, z_h + 0.155, mats["Mat_Champagne_Gold"], coll_core, segs=72)
        # Glowing Cyan LED lower diffuser lens
        create_annular_ring(f"Halo_Cyan_Diffuser_{h_i+1}", 0, 0, r_in + 0.025, r_out - 0.025, z_h, z_h + 0.038, mats["Mat_Neon_Cyan"], coll_core, segs=72)

    # 4 Structural Radial Truss Spoke Arms with Clamps & Downlight Canisters
    for a_deg in [45, 135, 225, 315]:
        a = math.radians(a_deg)
        sx, sy = math.cos(a) * 2.75, math.sin(a) * 2.75
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, 5.56))
        st = bpy.context.active_object
        st.name = f"Halo_Radial_Truss_{a_deg}"
        st.scale = (1.65, 0.06, 0.055)
        st.rotation_euler = (0, 0, a)
        st.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(st, coll_core)

        # Downlight LED spotlight nozzles beneath spokes
        for r_spot in [2.12, 2.96]:
            spx, spy = math.cos(a) * r_spot, math.sin(a) * r_spot
            bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.09, location=(spx, spy, 5.38), vertices=14)
            sp_can = bpy.context.active_object
            sp_can.name = f"Halo_Spotlight_{a_deg}_{r_spot:.1f}"
            sp_can.data.materials.append(mats["Mat_Dark_Metal"])
            set_collection(sp_can, coll_core)

    # 6 Fine Vertical Ceiling Rigging Cables with Brushed Chrome Turnbuckle Couplers
    cable_coords = [
        ( 2.40,  1.80, 5.8),
        (-2.40,  1.80, 5.8),
        ( 2.40, -1.80, 5.8),
        (-2.40, -1.80, 5.8),
        ( 0.00,  3.38, 5.2),
        ( 0.00, -3.38, 5.2),
    ]
    for c_i, (cx, cy, c_len) in enumerate(cable_coords):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.011, depth=c_len, location=(cx, cy, 5.56 + c_len * 0.5), vertices=10)
        cab = bpy.context.active_object
        cab.name = f"Ceiling_Rigging_Cable_{c_i+1}"
        cab.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(cab, coll_core)

        # Cable tension collar coupler
        bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.14, location=(cx, cy, 5.66), vertices=12)
        cpl = bpy.context.active_object
        cpl.name = f"Cable_Turnbuckle_{c_i+1}"
        cpl.data.materials.append(mats["Mat_Chrome"])
        set_collection(cpl, coll_core)

    # --------------------------------------------------------------------------
    # 4. 4 QUADRANT PERIMETER WALLS (WITH PANEL SEAMS, PILASTERS & MASHRABIYA)
    # --------------------------------------------------------------------------
    wall_ne_raw = [(1.94, 4.75), (1.94, 9.70), (9.70, 9.70), (9.70, 1.94), (4.75, 1.94)]
    wall_ne_path = build_rounded_corner_points(wall_ne_raw, [0.0, 0.55, 1.65, 0.55, 0.0], closed=False, arc_steps=16)

    def smooth_taper_end(arc_s, total_s, base_h=2.20, end_h=1.25, taper_m=0.55):
        if arc_s < taper_m:
            t = arc_s / taper_m
            return end_h + (base_h - end_h) * (t * t * (3 - 2 * t))
        if (total_s - arc_s) < taper_m:
            t = (total_s - arc_s) / taper_m
            return end_h + (base_h - end_h) * (t * t * (3 - 2 * t))
        return base_h

    def smooth_dip_interval(val, start_lo, start_hi, end_lo, end_hi, high_h, low_h):
        if val <= start_lo or val >= end_hi:
            return high_h
        if val < start_hi:
            t = (val - start_lo) / (start_hi - start_lo)
            return high_h - (high_h - low_h) * (t * t * (3 - 2 * t))
        if val <= end_lo:
            return low_h
        t = (val - end_lo) / (end_hi - end_lo)
        return low_h + (high_h - low_h) * (t * t * (3 - 2 * t))

    z_deck = 0.155
    # NW Wall
    wall_nw_path = [(-x, y) for (x, y) in wall_ne_path]
    create_profiled_ribbon_wall(
        "NW_Perimeter_Wall", wall_nw_path, 0.24, z_deck,
        lambda x, y, s, ts: smooth_taper_end(s, ts, 2.20, 1.38),
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Dark_Metal"], coll_nw
    )
    # NE Wall
    create_profiled_ribbon_wall(
        "NE_Perimeter_Wall", wall_ne_path, 0.24, z_deck,
        lambda x, y, s, ts: smooth_taper_end(s, ts, 2.20, 1.38),
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Dark_Metal"], coll_ne
    )

    # SW Wall with South foreground viewing dip
    sw_raw = [(-4.75, -1.94), (-9.70, -1.94), (-9.70, -9.70), (-1.94, -9.70), (-1.94, -4.75)]
    sw_path = build_rounded_corner_points(sw_raw, [0.0, 0.55, 1.65, 0.55, 0.0], closed=False, arc_steps=16)

    def sw_height_profile(x, y, s, ts):
        h = smooth_taper_end(s, ts, 2.20, 1.20)
        if y < -9.20:
            return smooth_dip_interval(x, -7.75, -7.15, -3.95, -3.35, h, 0.56)
        return h

    create_profiled_ribbon_wall(
        "SW_Perimeter_Wall", sw_path, 0.24, z_deck,
        sw_height_profile,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Dark_Metal"], coll_sw
    )

    # SE Wall with South Mashrabiya opening
    se_raw = [(4.75, -1.94), (9.70, -1.94), (9.70, -9.70), (1.94, -9.70), (1.94, -4.75)]
    se_path = build_rounded_corner_points(se_raw, [0.0, 0.55, 1.65, 0.55, 0.0], closed=False, arc_steps=16)

    def se_height_profile(x, y, s, ts):
        h = smooth_taper_end(s, ts, 2.20, 1.25)
        if y < -9.20:
            return smooth_dip_interval(x, 2.95, 3.55, 7.35, 7.95, h, 0.42)
        return h

    create_profiled_ribbon_wall(
        "SE_Perimeter_Wall", se_path, 0.24, z_deck,
        se_height_profile,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], mats["Mat_Dark_Metal"], coll_se
    )

    se_south_mash_pts = [(3.35 + (7.55 - 3.35) * (k / 14), -9.70) for k in range(15)]
    create_mashrabiya_curved_lattice(
        "SE_South_Window_Mashrabiya", se_south_mash_pts, z_deck + 0.42, z_deck + 2.20, 0.08,
        mats["Mat_Mashrabiya_Gold"], coll_se, n_diag_u=22, n_diag_v=6
    )

    # 4 Illuminated Glass/Gold Zone Entry Totem Signs at the Corridor Flanks
    totem_locs = [
        ("Totem_NW_IT", (-2.35, 4.45), math.radians(45), coll_nw),
        ("Totem_NE_OT", ( 2.35, 4.45), math.radians(-45), coll_ne),
        ("Totem_SW_Lounge", (-2.35, -4.45), math.radians(135), coll_sw),
        ("Totem_SE_VIP", ( 2.35, -4.45), math.radians(-135), coll_se),
    ]
    for t_name, (tx, ty), trot, tcoll in totem_locs:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx, ty, z_deck + 0.65))
        tb = bpy.context.active_object
        tb.name = f"{t_name}_Plinth"
        tb.scale = (0.14, 0.36, 1.30)
        tb.rotation_euler = (0, 0, trot)
        tb.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(tb, tcoll)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(tx, ty, z_deck + 0.72))
        tg = bpy.context.active_object
        tg.name = f"{t_name}_HoloBlade"
        tg.scale = (0.04, 0.30, 1.15)
        tg.rotation_euler = (0, 0, trot)
        tg.data.materials.append(mats["Mat_Glass_Holo"])
        set_collection(tg, tcoll)

    # --------------------------------------------------------------------------
    # 5. QUADRANT NW (Top-Left): HIGH-DETAIL IT SECURITY COMMAND BAY
    # --------------------------------------------------------------------------
    ang_nw = math.radians(-35)
    c_nw, s_nw = math.cos(ang_nw), math.sin(ang_nw)

    # Subtle glowing radar circle ring recessed in floor beneath touch table
    create_annular_ring("NW_Table_Floor_Cyan_Halo", -5.6, 5.6, 1.25, 1.30, z_deck - 0.002, z_deck + 0.004, mats["Mat_Neon_Cyan"], coll_nw, segs=48)

    # Bridged Arch Sculpted Cantilever Pedestal Legs (Left & Right sculpted feet with open center arch!)
    for leg_sign in [-0.58, 0.58]:
        lx = -5.6 + leg_sign * c_nw
        ly =  5.6 + leg_sign * s_nw
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, ly, z_deck + 0.03))
        shoe = bpy.context.active_object
        shoe.name = f"NW_TouchTable_GoldShoe_{leg_sign:.1f}"
        shoe.scale = (0.56, 0.92, 0.06)
        shoe.rotation_euler = (0, 0, ang_nw)
        shoe.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(shoe, coll_nw)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, ly, z_deck + 0.30))
        leg = bpy.context.active_object
        leg.name = f"NW_TouchTable_BridgeLeg_{leg_sign:.1f}"
        leg.scale = (0.48, 0.78, 0.48)
        leg.rotation_euler = (0, 0, ang_nw)
        leg.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(leg, coll_nw)

    # Sculpted Pill Top Housing + Black Gloss Bezel + High-Detail Concentric Radar UI
    pill_raw = [(-0.85, -0.58), (0.85, -0.58), (1.16, 0.0), (0.85, 0.58), (-0.85, 0.58), (-1.16, 0.0)]
    pill_rounded = build_rounded_corner_points(pill_raw, [0.35, 0.35, 0.45, 0.35, 0.35, 0.45], closed=True, arc_steps=10)
    pill_world = [(-5.6 + x * c_nw - y * s_nw, 5.6 + x * s_nw + y * c_nw) for (x, y) in pill_rounded]
    extrude_closed_2d_slab("NW_TouchTable_TopShell", pill_world, z_deck + 0.48, z_deck + 0.76, mats["Mat_Corian_White"], coll_nw, bevel_top=0.05)

    bezel_raw = [(-0.78, -0.51), (0.78, -0.51), (1.03, 0.0), (0.78, 0.51), (-0.78, 0.51), (-1.03, 0.0)]
    bezel_rounded = build_rounded_corner_points(bezel_raw, [0.28, 0.28, 0.36, 0.28, 0.28, 0.36], closed=True, arc_steps=10)
    bezel_world = [(-5.6 + x * c_nw - y * s_nw, 5.6 + x * s_nw + y * c_nw) for (x, y) in bezel_rounded]
    extrude_closed_2d_slab("NW_TouchTable_BlackBezel", bezel_world, z_deck + 0.75, z_deck + 0.785, mats["Mat_Dark_Metal"], coll_nw, bevel_top=0.008)

    scr_raw = [(-0.70, -0.43), (0.70, -0.43), (0.91, 0.0), (0.70, 0.43), (-0.70, 0.43), (-0.91, 0.0)]
    scr_rounded = build_rounded_corner_points(scr_raw, [0.24, 0.24, 0.30, 0.24, 0.24, 0.30], closed=True, arc_steps=10)
    scr_world = [(-5.6 + x * c_nw - y * s_nw, 5.6 + x * s_nw + y * c_nw) for (x, y) in scr_rounded]
    extrude_closed_2d_slab("NW_TouchTable_RadarUI", scr_world, z_deck + 0.78, z_deck + 0.80, mats["Mat_Radar_UI"], coll_nw, bevel_top=0.004)

    # Chrome Physical Rotary Dial Pucks on Touch Table Corner Bezel
    for p_off in [(-0.75, -0.35), (0.75, 0.35)]:
        px = -5.6 + p_off[0] * c_nw - p_off[1] * s_nw
        py =  5.6 + p_off[0] * s_nw + p_off[1] * c_nw
        bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.035, location=(px, py, z_deck + 0.815), vertices=20)
        puck = bpy.context.active_object
        puck.name = f"NW_TouchTable_Dial_{p_off[0]:.1f}"
        puck.data.materials.append(mats["Mat_Chrome"])
        set_collection(puck, coll_nw)

    # 3 Detailed Floating Holographic Wall Screens on Heavy Brushed Chrome Stanchions & Base Plates
    nw_screens = [
        ("NW_Holo_Wall_Left",   (-8.35, 6.25, z_deck + 1.42), (1.42, 0.04, 1.25), mats["Mat_Glass_Holo"], False),
        ("NW_Holo_Wall_Center", (-7.15, 7.95, z_deck + 1.48), (2.25, 0.055, 1.18), mats["Mat_Radar_UI"],   True),
        ("NW_Holo_Wall_Right",  (-4.75, 8.65, z_deck + 1.42), (1.42, 0.04, 1.25), mats["Mat_Glass_Holo"], False),
    ]
    for s_name, (sx, sy, sz), (sw, st, sh), s_mat, has_bezel in nw_screens:
        rot_z = math.atan2(5.6 - sy, -5.6 - sx) + math.pi * 0.5
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, sz))
        scr = bpy.context.active_object
        scr.name = s_name
        scr.scale = (sw, st, sh)
        scr.rotation_euler = (0, 0, rot_z)
        scr.data.materials.append(s_mat)
        set_collection(scr, coll_nw)

        if has_bezel:
            bx = sx - math.cos(rot_z - math.pi * 0.5) * 0.035
            by = sy - math.sin(rot_z - math.pi * 0.5) * 0.035
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, sz))
            bez = bpy.context.active_object
            bez.name = f"{s_name}_Bezel"
            bez.scale = (sw + 0.10, st + 0.02, sh + 0.10)
            bez.rotation_euler = (0, 0, rot_z)
            bez.data.materials.append(mats["Mat_Dark_Metal"])
            set_collection(bez, coll_nw)
        else:
            # Gold clamping bar along bottom of holographic glass blade
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, sz - sh * 0.5))
            clamp = bpy.context.active_object
            clamp.name = f"{s_name}_GoldClamp"
            clamp.scale = (sw + 0.04, st + 0.04, 0.07)
            clamp.rotation_euler = (0, 0, rot_z)
            clamp.data.materials.append(mats["Mat_Champagne_Gold"])
            set_collection(clamp, coll_nw)

        for leg_off in [-sw * 0.35, sw * 0.35]:
            lx = sx + math.cos(rot_z) * leg_off
            ly = sy + math.sin(rot_z) * leg_off
            bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=sz - z_deck, location=(lx, ly, z_deck + (sz - z_deck) * 0.5), vertices=14)
            leg = bpy.context.active_object
            leg.name = f"{s_name}_Leg"
            leg.data.materials.append(mats["Mat_Chrome"])
            set_collection(leg, coll_nw)

            bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.025, location=(lx, ly, z_deck + 0.012), vertices=16)
            bp = bpy.context.active_object
            bp.name = f"{s_name}_BasePlate"
            bp.data.materials.append(mats["Mat_Champagne_Gold"])
            set_collection(bp, coll_nw)

    # 2 High-Detail Curved Workstation Pods in NW with Dual Monitors & Stools
    create_detailed_console_station(
        "NW_Demo_Console_North", -5.2, 6.0, 2.40, -10, 35, z_deck,
        mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"],
        mats["Mat_Radar_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_nw, num_screens=2
    )
    create_detailed_console_station(
        "NW_Demo_Console_West", -5.8, 5.4, 2.55, 205, 255, z_deck,
        mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"],
        mats["Mat_Radar_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_nw, num_screens=2
    )

    # --------------------------------------------------------------------------
    # 6. QUADRANT NE (Top-Right): SMART CITY DIORAMA & SCADA COMMAND BAY
    # --------------------------------------------------------------------------
    bpy.ops.mesh.primitive_cylinder_add(radius=1.92, depth=0.022, location=(5.6, 5.6, z_deck + 0.01), vertices=64)
    ne_rug = bpy.context.active_object
    ne_rug.name = "NE_Diorama_Circular_Pad"
    ne_rug.data.materials.append(mats["Mat_Rug_Sand"])
    set_collection(ne_rug, coll_ne)

    create_annular_ring("NE_Diorama_GoldFloorRing", 5.6, 5.6, 1.88, 1.94, z_deck, z_deck + 0.024, mats["Mat_Champagne_Gold"], coll_ne, segs=64)

    dio_pts = build_rounded_corner_points([(4.50, 4.50), (6.70, 4.50), (6.70, 6.70), (4.50, 6.70)], 0.24, closed=True, arc_steps=10)
    extrude_closed_2d_slab("NE_Diorama_White_Podium", dio_pts, z_deck + 0.02, z_deck + 0.66, mats["Mat_Corian_White"], coll_ne, bevel_top=0.025)

    dio_glow_pts = build_rounded_corner_points([(4.56, 4.56), (6.64, 4.56), (6.64, 6.64), (4.56, 6.64)], 0.20, closed=True, arc_steps=10)
    extrude_closed_2d_slab("NE_Diorama_Turquoise_Glow", dio_glow_pts, z_deck + 0.64, z_deck + 0.72, mats["Mat_Neon_Turquoise"], coll_ne, bevel_top=0.0)

    dio_tray_pts = build_rounded_corner_points([(4.60, 4.60), (6.60, 4.60), (6.60, 6.60), (4.60, 6.60)], 0.16, closed=True, arc_steps=10)
    extrude_closed_2d_slab("NE_Diorama_Terrain_Bed", dio_tray_pts, z_deck + 0.72, z_deck + 0.76, mats["Mat_Diorama_Green"], coll_ne, bevel_top=0.0)

    # Low Glass Showcase Rim Curbing around Diorama Top Tray
    z_t = z_deck + 0.76
    for gw_name, (gx, gy), gsc in [
        ("NE_DioGlass_N", (5.60, 6.57), (1.88, 0.02, 0.22)),
        ("NE_DioGlass_S", (5.60, 4.63), (1.88, 0.02, 0.22)),
        ("NE_DioGlass_E", (6.57, 5.60), (0.02, 1.88, 0.22)),
        ("NE_DioGlass_W", (4.63, 5.60), (0.02, 1.88, 0.22)),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(gx, gy, z_t + 0.11))
        gg = bpy.context.active_object
        gg.name = gw_name
        gg.scale = gsc
        gg.data.materials.append(mats["Mat_Glass_Diorama"])
        set_collection(gg, coll_ne)

    # Miniature Winding Illuminated Water Canal + Asphalt Roads inside Smart City Diorama
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.6, 5.6, z_t + 0.005))
    rd_x = bpy.context.active_object
    rd_x.name = "NE_Dio_Road_Main_X"
    rd_x.scale = (1.88, 0.14, 0.01)
    rd_x.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(rd_x, coll_ne)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.6, 5.6, z_t + 0.006))
    rd_y = bpy.context.active_object
    rd_y.name = "NE_Dio_Road_Main_Y"
    rd_y.scale = (0.14, 1.88, 0.01)
    rd_y.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(rd_y, coll_ne)

    # Glowing Cyan River Water Channel across Diorama Corner
    river_pts = [(4.66, 5.20), (5.25, 5.28), (5.92, 5.95), (6.52, 6.08)]
    extrude_2d_ribbon_strip("NE_Dio_Cyan_WaterChannel", river_pts, 0.075, z_t + 0.002, z_t + 0.012, mats["Mat_Neon_Cyan"], coll_ne)

    # Rich Multi-Zone Micro-City Buildings, Cooling Domes, Tanks & Spires
    city_towers = [
        ("Tower_HQ_Tier1", (5.55, 5.75), (0.28, 0.28, 0.56), mats["Mat_City_Building"]),
        ("Tower_HQ_Tier2", (5.55, 5.75), (0.18, 0.18, 0.84), mats["Mat_Glass_Holo"]),
        ("Tower_North_A",  (5.98, 6.18), (0.22, 0.22, 0.64), mats["Mat_City_Building"]),
        ("Tower_North_B",  (6.24, 6.26), (0.16, 0.16, 0.44), mats["Mat_Corian_White"]),
        ("Tower_West_A",   (5.04, 6.08), (0.24, 0.20, 0.58), mats["Mat_Glass_Holo"]),
        ("Tower_West_B",   (4.86, 6.28), (0.18, 0.18, 0.36), mats["Mat_City_Building"]),
        ("Plant_Hall_E",   (6.16, 5.05), (0.34, 0.26, 0.28), mats["Mat_Corian_White"]),
        ("Substation_SW",  (4.98, 4.92), (0.26, 0.22, 0.22), mats["Mat_Dark_Metal"]),
        ("SolarArray_1",   (6.14, 5.42), (0.24, 0.16, 0.06), mats["Mat_Glass_Holo"]),
        ("SolarArray_2",   (6.14, 5.65), (0.24, 0.16, 0.06), mats["Mat_Glass_Holo"]),
    ]
    for b_name, (bx, by), (bw, bd, bh), b_mat in city_towers:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, z_t + bh * 0.5))
        bo = bpy.context.active_object
        bo.name = f"NE_City_{b_name}"
        bo.scale = (bw, bd, bh)
        bo.data.materials.append(b_mat)
        set_collection(bo, coll_ne)

    # Spire antenna on main skyscraper
    bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.35, location=(5.55, 5.75, z_t + 0.84 + 0.175), vertices=8)
    spire = bpy.context.active_object
    spire.name = "NE_City_HQ_Spire"
    spire.data.materials.append(mats["Mat_Chrome"])
    set_collection(spire, coll_ne)

    # Industrial Clarifier Tanks & Water Treatment Silos + Miniature Architectural Trees
    for t_i, (tx, ty, tr, th) in enumerate([
        (5.26, 4.88, 0.13, 0.24),
        (5.02, 5.38, 0.10, 0.34),
        (5.86, 4.90, 0.11, 0.28),
        (6.28, 4.84, 0.09, 0.20),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(radius=tr, depth=th, location=(tx, ty, z_t + th * 0.5), vertices=20)
        tk = bpy.context.active_object
        tk.name = f"NE_City_Silo_{t_i+1}"
        tk.data.materials.append(mats["Mat_Corian_White"])
        set_collection(tk, coll_ne)

    for tr_i, (trx, try_) in enumerate([
        (4.82, 5.68), (4.84, 5.88), (5.34, 6.26), (5.52, 6.32),
        (5.76, 6.32), (6.36, 5.92), (5.42, 4.78), (5.92, 5.26),
    ]):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.065, location=(trx, try_, z_t + 0.075), segments=10, ring_count=8)
        tree = bpy.context.active_object
        tree.name = f"NE_City_Tree_{tr_i+1}"
        tree.data.materials.append(mats["Mat_Diorama_Tree"])
        set_collection(tree, coll_ne)

    # Multi-Panel Curved SCADA Video Walls & Detailed Operator Consoles
    create_curved_video_wall_segments(
        "NE_VideoWall_UpperLeft", 4.6, 5.8, 3.30, 65, 118, z_deck + 1.15, z_deck + 2.15, 2,
        mats["Mat_Dark_Metal"], mats["Mat_SCADA_UI"], mats["Mat_Chrome"], coll_ne
    )
    create_detailed_console_station(
        "NE_Operator_Desk_UpperLeft", 4.6, 5.8, 2.65, 68, 118, z_deck,
        mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"],
        mats["Mat_SCADA_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_ne, num_screens=2
    )

    create_curved_video_wall_segments(
        "NE_VideoWall_Panoramic_Main", 5.6, 5.6, 3.62, 5, 72, z_deck + 1.15, z_deck + 2.18, 3,
        mats["Mat_Dark_Metal"], mats["Mat_SCADA_UI"], mats["Mat_Chrome"], coll_ne
    )
    create_detailed_console_station(
        "NE_Operator_Desk_Main", 5.6, 5.6, 2.95, 10, 68, z_deck,
        mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"],
        mats["Mat_SCADA_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_ne, num_screens=3
    )

    create_detailed_console_station(
        "NE_Operator_Desk_EastEntrance", 6.2, 5.0, 2.55, -80, -25, z_deck,
        mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"],
        mats["Mat_SCADA_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_ne, num_screens=3
    )

    # --------------------------------------------------------------------------
    # 7. QUADRANT SW (Bottom-Left): VISITOR LOUNGE & DETAILED BARISTA BAR
    # --------------------------------------------------------------------------
    # Area Rug beneath SW Lounge
    rug_sw_pts = arc_points(-7.20, -3.85, 1.70, 0.0, 2 * math.pi, steps=36)[:-1]
    extrude_closed_2d_slab("SW_Lounge_Area_Rug", rug_sw_pts, z_deck, z_deck + 0.015, mats["Mat_Rug_Sand"], coll_sw, bevel_top=0.004)

    # Tailored Segmented 5-Cushion C-Shaped Sectional Sofa with Pillows (Clean separation from Barista Bar!)
    create_segmented_curved_sofa(
        "SW_Lounge_Sofa", -7.35, -3.85, 0.85, 1.56, 105, 255, z_deck + 0.015, 5,
        mats["Mat_Champagne_Gold"], mats["Mat_Leather_Cream"], mats["Mat_Pillow_Gold"], mats["Mat_Leather_Taupe"], coll_sw
    )

    # Sculpted Organic Coffee Table + Coffee Cups Tray + 2 Stitched Poufs
    bpy.ops.mesh.primitive_cylinder_add(radius=0.50, depth=0.045, location=(-6.75, -3.85, z_deck + 0.34), vertices=32)
    sw_tbl = bpy.context.active_object
    sw_tbl.name = "SW_Coffee_Table_Top"
    sw_tbl.scale = (1.15, 0.68, 1.0)
    sw_tbl.rotation_euler = (0, 0, math.radians(-20))
    sw_tbl.data.materials.append(mats["Mat_Wood_Walnut"])
    set_collection(sw_tbl, coll_sw)

    for leg_x in [-0.24, 0.24]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.068, depth=0.31, location=(-6.75 + leg_x, -3.85, z_deck + 0.17), vertices=16)
        tl = bpy.context.active_object
        tl.name = f"SW_Coffee_Table_Leg_{leg_x:.2f}"
        tl.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(tl, coll_sw)

    # Ceramic Serving Tray & Espresso Cups on Lounge Coffee Table
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=0.02, location=(-6.77, -3.85, z_deck + 0.375), vertices=24)
    tray_sw = bpy.context.active_object
    tray_sw.name = "SW_Coffee_Tray"
    tray_sw.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(tray_sw, coll_sw)
    for c_off in [(-0.05, 0.03), (0.05, -0.03)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.032, depth=0.055, location=(-6.77 + c_off[0], -3.85 + c_off[1], z_deck + 0.415), vertices=14)
        cup = bpy.context.active_object
        cup.name = f"SW_Lounge_Cup_{c_off[0]:.2f}"
        cup.data.materials.append(mats["Mat_Porcelain"])
        set_collection(cup, coll_sw)

    for p_i, (px, py) in enumerate([(-6.20, -4.55), (-5.65, -4.05)]):
        create_fluted_cylinder_drum(f"SW_Pouf_Base_{p_i+1}", px, py, 0.25, z_deck + 0.015, z_deck + 0.06, 20, 0.006, mats["Mat_Champagne_Gold"], coll_sw)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.255, depth=0.24, location=(px, py, z_deck + 0.18), vertices=24)
        pouf = bpy.context.active_object
        pouf.name = f"SW_Lounge_Pouf_{p_i+1}"
        pouf.data.materials.append(mats["Mat_Leather_Cream"])
        set_collection(pouf, coll_sw)

    # Semi-Circular Barista Counter with Vertical Fluted Slats & Overhang Countertop
    create_curved_arc_extrusion(
        "SW_Barista_Kickplate", -7.35, -7.55, 1.18, 1.66, -55, 110, z_deck, z_deck + 0.08,
        mats["Mat_Champagne_Gold"], coll_sw, steps=26, bevel=0.0
    )
    create_curved_arc_extrusion(
        "SW_Barista_Counter_Body", -7.35, -7.55, 1.16, 1.68, -55, 110, z_deck + 0.08, z_deck + 0.92,
        mats["Mat_Corian_White"], coll_sw, steps=26, bevel=0.015
    )
    # 26 Vertical Timber/Gold Fluted Slats along Outer Bar Apron
    for sl_i in range(26):
        s_a = math.radians(-52 + (159) * (sl_i / 25))
        sx = -7.35 + math.cos(s_a) * 1.685
        sy = -7.55 + math.sin(s_a) * 1.685
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, z_deck + 0.50))
        sl = bpy.context.active_object
        sl.name = f"SW_Bar_Flute_{sl_i+1}"
        sl.scale = (0.025, 0.035, 0.84)
        sl.rotation_euler = (0, 0, s_a)
        sl.data.materials.append(mats["Mat_Wood_Slats"])
        set_collection(sl, coll_sw)

    create_curved_arc_extrusion(
        "SW_Barista_Counter_Top", -7.35, -7.55, 1.10, 1.76, -57, 112, z_deck + 0.92, z_deck + 1.00,
        mats["Mat_Marble_White"], coll_sw, steps=26, bevel=0.02
    )

    # Espresso Back-Bar Station + Multi-Group Commercial Espresso Machine + Grinders + Pastry Cloche
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.95, -7.45, z_deck + 0.46))
    esp_desk = bpy.context.active_object
    esp_desk.name = "SW_Espresso_BackCounter"
    esp_desk.scale = (0.68, 1.75, 0.92)
    esp_desk.data.materials.append(mats["Mat_Corian_White"])
    set_collection(esp_desk, coll_sw)

    # Espresso Machine Housing + Drip Tray + 2 Portafilter Group Heads + Cup Stack
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-9.00, -7.45, z_deck + 1.14))
    esp_mach = bpy.context.active_object
    esp_mach.name = "SW_Espresso_Machine_Chrome"
    esp_mach.scale = (0.44, 0.80, 0.44)
    esp_mach.data.materials.append(mats["Mat_Chrome"])
    set_collection(esp_mach, coll_sw)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.73, -7.45, z_deck + 0.96))
    drip = bpy.context.active_object
    drip.name = "SW_Espresso_DripTray"
    drip.scale = (0.14, 0.76, 0.06)
    drip.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(drip, coll_sw)

    for g_y in [-7.62, -7.28]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.048, depth=0.06, location=(-8.73, g_y, z_deck + 1.15), vertices=14)
        gh = bpy.context.active_object
        gh.name = f"SW_Espresso_GroupHead_{g_y:.2f}"
        gh.data.materials.append(mats["Mat_Chrome"])
        set_collection(gh, coll_sw)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.14, location=(-8.63, g_y, z_deck + 1.12), vertices=10)
        pf = bpy.context.active_object
        pf.name = f"SW_Espresso_Portafilter_{g_y:.2f}"
        pf.rotation_euler = (0, math.pi * 0.5, 0)
        pf.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(pf, coll_sw)

    # Coffee Grinder & Bean Hopper
    bpy.ops.mesh.primitive_cylinder_add(radius=0.085, depth=0.22, location=(-8.95, -6.85, z_deck + 1.03), vertices=16)
    gr_b = bpy.context.active_object
    gr_b.name = "SW_Coffee_Grinder_Body"
    gr_b.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(gr_b, coll_sw)
    bpy.ops.mesh.primitive_cone_add(radius1=0.055, radius2=0.105, depth=0.16, location=(-8.95, -6.85, z_deck + 1.22), vertices=16)
    gr_h = bpy.context.active_object
    gr_h.name = "SW_Coffee_Grinder_Hopper"
    gr_h.data.materials.append(mats["Mat_Glass_Boardroom"])
    set_collection(gr_h, coll_sw)

    # Fluted Display Podium inside Bar + Glass Pastry Cloche Dome
    create_fluted_cylinder_drum("SW_Bar_Center_Display_Island", -7.52, -7.55, 0.38, z_deck, z_deck + 0.88, 28, 0.012, mats["Mat_Champagne_Gold"], coll_sw)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.40, depth=0.04, location=(-7.52, -7.55, z_deck + 0.90), vertices=32)
    bar_isl_top = bpy.context.active_object
    bar_isl_top.name = "SW_Bar_Display_MarbleTop"
    bar_isl_top.data.materials.append(mats["Mat_Marble_White"])
    set_collection(bar_isl_top, coll_sw)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(-7.52, -7.55, z_deck + 0.94), segments=20, ring_count=12)
    cloche = bpy.context.active_object
    cloche.name = "SW_Bar_Pastry_Cloche"
    cloche.data.materials.append(mats["Mat_Glass_Diorama"])
    set_collection(cloche, coll_sw)

    # 4 Detailed Barstools with Chrome Footrings (cleanly outside r=1.76 bar edge)
    for st_i, s_ang_deg in enumerate([-32, 8, 48, 86]):
        sa = math.radians(s_ang_deg)
        sx = -7.35 + math.cos(sa) * 2.02
        sy = -7.55 + math.sin(sa) * 2.02
        create_detailed_chair(f"SW_BarStool_{st_i+1}", (sx, sy, z_deck), sa + math.pi, mats["Mat_Leather_Cream"], mats["Mat_Chrome"], mats["Mat_Dark_Metal"], coll_sw, style="stool")

    # 2 Detailed Curved Demo Pods + 2 Sculpted Multi-Cushion Dark-Taupe Visitor Benches
    create_detailed_console_station(
        "SW_Demo_Pod_North", -4.6, -5.2, 2.25, 50, 108, z_deck,
        mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"],
        mats["Mat_Radar_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_sw, num_screens=2, add_stools=False
    )
    create_detailed_console_station(
        "SW_Demo_Pod_East", -4.8, -5.8, 2.35, -35, 18, z_deck,
        mats["Mat_Corian_White"], mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"],
        mats["Mat_Radar_UI"], mats["Mat_Dark_Metal"], mats["Mat_Chrome"], mats["Mat_Leather_Cream"], coll_sw, num_screens=2, add_stools=False
    )

    for b_idx, (bcx, bcy, br0, br1, ba0, ba1) in enumerate([
        (-5.2, -5.2, 1.05, 1.56, 52, 112),
        (-5.0, -5.8, 1.15, 1.66, -42, 12),
    ]):
        create_curved_arc_extrusion(f"SW_Taupe_Bench_Base_{b_idx+1}", bcx, bcy, br0 + 0.04, br1 - 0.04, ba0 + 1, ba1 - 1, z_deck, z_deck + 0.07, mats["Mat_Champagne_Gold"], coll_sw, steps=16, bevel=0.0)
        b_span = (ba1 - ba0) / 3.0
        for seg_i in range(3):
            create_curved_arc_extrusion(
                f"SW_Taupe_Bench_{b_idx+1}_Cush_{seg_i+1}", bcx, bcy, br0, br1,
                ba0 + seg_i * b_span + 0.8, ba0 + (seg_i + 1) * b_span - 0.8,
                z_deck + 0.07, z_deck + 0.44, mats["Mat_Leather_Taupe"], coll_sw, steps=8, bevel=0.04
            )

    # --------------------------------------------------------------------------
    # 8. QUADRANT SE (Bottom-Right): ACOUSTIC GLASS BOARDROOM & LUXURY VIP MAJLIS
    # --------------------------------------------------------------------------
    br_cx, br_cy = 4.45, -6.35
    br_rot = math.radians(-28)
    cb, sb = math.cos(br_rot), math.sin(br_rot)

    def to_br_world(lx, ly):
        return (br_cx + lx * cb - ly * sb, br_cy + lx * sb + ly * cb)

    br_wall_segments = [
        ("SE_BR_Wall_Back",  ( 0.0, -1.35), (3.40, 0.04)),
        ("SE_BR_Wall_Right", ( 1.68,  0.00), (0.04, 2.70)),
        ("SE_BR_Wall_Left",  (-1.68,  0.00), (0.04, 2.70)),
        ("SE_BR_Wall_FrontL",(-1.12,  1.35), (1.12, 0.04)),
        ("SE_BR_Wall_FrontR",( 1.12,  1.35), (1.12, 0.04)),
    ]
    for w_name, (lx, ly), (w_len, w_thk) in br_wall_segments:
        wx, wy = to_br_world(lx, ly)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx, wy, z_deck + 1.08))
        gw = bpy.context.active_object
        gw.name = w_name
        gw.scale = (w_len, w_thk, 2.12)
        gw.rotation_euler = (0, 0, br_rot)
        gw.data.materials.append(mats["Mat_Glass_Boardroom"])
        set_collection(gw, coll_se)

        for ch_i, cz in enumerate([z_deck + 0.025, z_deck + 2.15]):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx, wy, cz))
            ch = bpy.context.active_object
            ch.name = f"{w_name}_GoldChannel_{ch_i}"
            ch.scale = (w_len + 0.02, w_thk + 0.03, 0.05)
            ch.rotation_euler = (0, 0, br_rot)
            ch.data.materials.append(mats["Mat_Champagne_Gold"])
            set_collection(ch, coll_se)

    for mp_i, (mx_l, my_l) in enumerate([(-1.68, -1.35), (1.68, -1.35), (1.68, 1.35), (-1.68, 1.35)]):
        mpx, mpy = to_br_world(mx_l, my_l)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mpx, mpy, z_deck + 1.09))
        mp = bpy.context.active_object
        mp.name = f"SE_BR_Corner_Post_{mp_i+1}"
        mp.scale = (0.06, 0.06, 2.18)
        mp.rotation_euler = (0, 0, br_rot)
        mp.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(mp, coll_se)

    hx, hy = to_br_world(0.0, 1.35)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(hx, hy, z_deck + 2.15))
    hdr = bpy.context.active_object
    hdr.name = "SE_BR_Door_Gold_Header"
    hdr.scale = (1.16, 0.07, 0.05)
    hdr.rotation_euler = (0, 0, br_rot)
    hdr.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(hdr, coll_se)

    # Ajar Hinged Glass Door Leaf with Gold Push/Pull Hardware Handle
    dx_d, dy_d = to_br_world(-0.56 + 0.42, 1.35 + 0.35)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(dx_d, dy_d, z_deck + 1.06))
    door = bpy.context.active_object
    door.name = "SE_BR_Open_Glass_Door"
    door.scale = (1.02, 0.03, 2.08)
    door.rotation_euler = (0, 0, br_rot + math.radians(38))
    door.data.materials.append(mats["Mat_Glass_Boardroom"])
    set_collection(door, coll_se)

    # Boat-Shaped Conference Table + AV Power Trough + Carafe & Glasses + 6 Detailed Star-Base Chairs
    tbl_pts = build_rounded_corner_points([(-1.22, -0.52), (1.22, -0.52), (1.22, 0.52), (-1.22, 0.52)], 0.22, closed=True, arc_steps=10)
    tbl_world = [to_br_world(x, y) for (x, y) in tbl_pts]
    extrude_closed_2d_slab("SE_BR_Conference_TableTop", tbl_world, z_deck + 0.70, z_deck + 0.755, mats["Mat_Wood_Walnut"], coll_se, bevel_top=0.015)

    # Inlaid obsidian/gold AV cable tray strip along center of table
    ax_t, ay_t = to_br_world(0.0, 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ax_t, ay_t, z_deck + 0.758))
    av_bar = bpy.context.active_object
    av_bar.name = "SE_BR_Table_AV_Tray"
    av_bar.scale = (1.35, 0.14, 0.012)
    av_bar.rotation_euler = (0, 0, br_rot)
    av_bar.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(av_bar, coll_se)

    # Water carafe + glasses on center of boardroom table
    cx_w, cy_w = to_br_world(0.25, 0.0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.22, location=(cx_w, cy_w, z_deck + 0.87), vertices=14)
    carafe = bpy.context.active_object
    carafe.name = "SE_BR_Water_Carafe"
    carafe.data.materials.append(mats["Mat_Glass_Diorama"])
    set_collection(carafe, coll_se)

    for gx_o in [-0.75, 0.75]:
        gx_w, gy_w = to_br_world(gx_o, 0.0)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=0.70, location=(gx_w, gy_w, z_deck + 0.35), vertices=20)
        leg = bpy.context.active_object
        leg.name = f"SE_BR_Table_Pedestal_{gx_o:.2f}"
        leg.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(leg, coll_se)

    # Suspended Linear Champagne-Gold & Warm LED Pendant Chandelier inside Boardroom
    px_l, py_l = to_br_world(0.0, 0.0)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px_l, py_l, z_deck + 1.85))
    pend = bpy.context.active_object
    pend.name = "SE_BR_Linear_Gold_Pendant"
    pend.scale = (1.65, 0.08, 0.06)
    pend.rotation_euler = (0, 0, br_rot)
    pend.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(pend, coll_se)

    for ch_i, (cx_l, cy_l, ang_l) in enumerate([
        (-0.74, -0.82, math.pi * 0.5), (0.0, -0.82, math.pi * 0.5), (0.74, -0.82, math.pi * 0.5),
        (-0.74,  0.82, -math.pi * 0.5), (0.0,  0.82, -math.pi * 0.5), (0.74,  0.82, -math.pi * 0.5),
    ]):
        wx, wy = to_br_world(cx_l, cy_l)
        create_detailed_chair(f"SE_BR_Chair_{ch_i+1}", (wx, wy, z_deck), br_rot + ang_l, mats["Mat_Leather_Cream"], mats["Mat_Chrome"], mats["Mat_Dark_Metal"], coll_se, style="office")

    # 2. LUXURY VIP MAJLIS SUITE (Outer-Right Wing of SE at 7.42, -4.18)
    maj_floor_pts = arc_points(7.42, -4.18, 2.04, 0.0, 2 * math.pi, steps=40)[:-1]
    extrude_closed_2d_slab("SE_VIP_Majlis_Wood_Floor", maj_floor_pts, z_deck, z_deck + 0.018, mats["Mat_Wood_Majlis"], coll_se, bevel_top=0.006)

    maj_rug_pts = arc_points(7.42, -4.18, 1.72, 0.0, 2 * math.pi, steps=36)[:-1]
    extrude_closed_2d_slab("SE_VIP_Majlis_Plush_Rug", maj_rug_pts, z_deck + 0.015, z_deck + 0.030, mats["Mat_Rug_Sand"], coll_se, bevel_top=0.005)

    mash_arc_pts = arc_points(7.42, -4.18, 2.06, math.radians(-42), math.radians(142), steps=28)
    create_mashrabiya_curved_lattice(
        "SE_VIP_Majlis_Curved_Mashrabiya", mash_arc_pts, z_deck + 0.01, z_deck + 2.24, 0.075,
        mats["Mat_Mashrabiya_Gold"], coll_se, n_diag_u=28, n_diag_v=7
    )

    # Tailored Segmented 6-Cushion Tufted Majlis Sofa with Luxury Gold/Cream Throw Pillows
    create_segmented_curved_sofa(
        "SE_Majlis_Sofa", 7.42, -4.18, 1.04, 1.85, -40, 140, z_deck + 0.030, 6,
        mats["Mat_Champagne_Gold"], mats["Mat_Leather_Cream"], mats["Mat_Pillow_Gold"], mats["Mat_Rug_Sand"], coll_se
    )

    # 3 Fluted Brass & Marble Majlis Nesting Tables
    for mt_i, (mx, my, mr, mh) in enumerate([
        (7.12, -4.28, 0.40, 0.34),
        (7.62, -3.78, 0.31, 0.28),
        (6.78, -3.84, 0.24, 0.24),
    ]):
        create_fluted_cylinder_drum(f"SE_Majlis_TableFluted_{mt_i+1}", mx, my, mr * 0.72, z_deck + 0.03, z_deck + mh - 0.01, 24, 0.014, mats["Mat_Champagne_Gold"], coll_se)
        bpy.ops.mesh.primitive_cylinder_add(radius=mr, depth=0.045, location=(mx, my, z_deck + mh + 0.01), vertices=32)
        mtop = bpy.context.active_object
        mtop.name = f"SE_Majlis_TableTop_{mt_i+1}"
        mtop.data.materials.append(mats["Mat_Marble_White"])
        set_collection(mtop, coll_se)

    # Traditional Arabic Gold Tray, Dallah Coffee Pot & 3 Porcelain Finjan Cups on Main Majlis Table
    tz = z_deck + 0.375
    bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=0.015, location=(7.12, -4.28, tz), vertices=24)
    m_tray = bpy.context.active_object
    m_tray.name = "SE_Majlis_Serving_Tray"
    m_tray.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(m_tray, coll_se)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.16, location=(7.10, -4.26, tz + 0.085), vertices=14)
    dallah = bpy.context.active_object
    dallah.name = "SE_Majlis_Gold_Dallah"
    dallah.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(dallah, coll_se)

    for f_i, f_ang in enumerate([30, 150, 270]):
        fa = math.radians(f_ang)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.038, location=(7.12 + math.cos(fa) * 0.10, -4.28 + math.sin(fa) * 0.10, tz + 0.025), vertices=12)
        fin = bpy.context.active_object
        fin.name = f"SE_Majlis_Finjan_{f_i+1}"
        fin.data.materials.append(mats["Mat_Porcelain"])
        set_collection(fin, coll_se)

    # Corner Armchair Nook + Fluted Side Table + Detailed Floor Lamp
    for ac_i, (ax, ay, a_rot) in enumerate([
        (7.05, -7.85, math.radians(35)),
        (8.45, -7.10, math.radians(150)),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.44, depth=0.34, location=(ax, ay, z_deck + 0.18), vertices=24)
        ac_seat = bpy.context.active_object
        ac_seat.name = f"SE_Corner_Armchair_{ac_i+1}_Seat"
        ac_seat.data.materials.append(mats["Mat_Leather_Cream"])
        set_collection(ac_seat, coll_se)

        create_curved_arc_extrusion(
            f"SE_Corner_Armchair_{ac_i+1}_Back", ax, ay, 0.32, 0.46, math.degrees(a_rot) + 115, math.degrees(a_rot) + 245,
            z_deck + 0.34, z_deck + 0.72, mats["Mat_Leather_Cream"], coll_se, steps=16, bevel=0.035
        )

    create_fluted_cylinder_drum("SE_Corner_SideTable_Base", 7.75, -7.65, 0.20, z_deck, z_deck + 0.36, 18, 0.01, mats["Mat_Champagne_Gold"], coll_se)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=0.04, location=(7.75, -7.65, z_deck + 0.38), vertices=24)
    c_tbl = bpy.context.active_object
    c_tbl.name = "SE_Corner_SideTable_Top"
    c_tbl.data.materials.append(mats["Mat_Marble_White"])
    set_collection(c_tbl, coll_se)

    # Designer Floor Lamp
    bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=0.035, location=(9.05, -6.15, z_deck + 0.018), vertices=20)
    lbase = bpy.context.active_object
    lbase.name = "SE_Majlis_Lamp_Base"
    lbase.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(lbase, coll_se)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=1.35, location=(9.05, -6.15, z_deck + 0.70), vertices=12)
    lpole = bpy.context.active_object
    lpole.name = "SE_Majlis_Lamp_Pole"
    lpole.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(lpole, coll_se)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.20, depth=0.38, location=(9.05, -6.15, z_deck + 1.44), vertices=24)
    lshade = bpy.context.active_object
    lshade.name = "SE_Majlis_Lamp_Shade"
    lshade.data.materials.append(mats["Mat_Warm_Lamp"])
    set_collection(lshade, coll_se)

    pt_data = bpy.data.lights.new("SE_Majlis_Warm_Accent_Light", type='POINT')
    pt_data.energy = 160.0
    pt_data.color = (1.0, 0.78, 0.45)
    pt_obj = bpy.data.objects.new("SE_Majlis_Warm_Accent_Light", pt_data)
    pt_obj.location = (8.75, -6.05, 1.85)
    coll_lights.objects.link(pt_obj)

    # --------------------------------------------------------------------------
    # 9. CAMERAS (4 STANDARD + 1 CLOSEUP ARCHITECTURAL DETAIL CAMERA)
    # --------------------------------------------------------------------------
    def add_aimed_camera(name, loc, target=(0, 0, 1.0), lens=42):
        cam_data = bpy.data.cameras.new(name)
        cam_data.lens = lens
        cam_data.clip_end = 250.0
        cam_obj = bpy.data.objects.new(name, cam_data)
        cam_obj.location = loc
        direction = Vector(target) - Vector(loc)
        cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        coll_lights.objects.link(cam_obj)
        return cam_obj

    cam_main = add_aimed_camera("Cam_01_Input_Isometric", (0.0, -25.5, 22.5), (0.0, 0.0, 1.2), lens=44)
    add_aimed_camera("Cam_02_Tripo_Elevated_Front", (-7.5, -24.0, 9.8), (0.0, 0.0, 1.6), lens=40)
    add_aimed_camera("Cam_03_TopDown_Plan", (0.0, -0.01, 29.5), (0.0, 0.0, 0.0), lens=42)
    add_aimed_camera("Cam_04_SE_Majlis_Side", (19.5, -13.5, 8.2), (3.5, -3.5, 1.2), lens=42)
    add_aimed_camera("Cam_05_Closeup_Diorama_And_Core", (-2.5, -11.5, 7.2), (2.2, 2.5, 1.2), lens=38)
    scene.camera = cam_main

    # --------------------------------------------------------------------------
    # 10. STUDIO DAYLIGHT WORLD & LIGHTS
    # --------------------------------------------------------------------------
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.20, 0.22, 0.24, 1.0)
    bg.inputs["Strength"].default_value = 0.42

    sun1_d = bpy.data.lights.new("Key_Exhibition_Sun", type='SUN')
    sun1_d.energy = 2.4
    sun1_d.angle = math.radians(4.5)
    sun1_d.color = (1.0, 0.99, 0.96)
    sun1 = bpy.data.objects.new("Key_Exhibition_Sun", sun1_d)
    sun1.location = (16, -16, 26)
    sun1.rotation_euler = (Vector((0, 0, 0)) - sun1.location).to_track_quat('-Z', 'Y').to_euler()
    coll_lights.objects.link(sun1)

    area_d = bpy.data.lights.new("Soft_Overhead_Softbox", type='AREA')
    area_d.energy = 3200.0
    area_d.size = 20.0
    area_d.color = (0.94, 0.97, 1.0)
    area_o = bpy.data.objects.new("Soft_Overhead_Softbox", area_d)
    area_o.location = (0.0, 0.0, 20.0)
    coll_lights.objects.link(area_o)

    # --------------------------------------------------------------------------
    # 11. SAVE .BLEND & EXPORT GLB / OBJ
    # --------------------------------------------------------------------------
    out_dir = r"C:\Users\KetanChandekar\Downloads\github"
    blend_path = os.path.join(out_dir, "tripo_stand_v4.blend")
    glb_path   = os.path.join(out_dir, "tripo_stand_v4.glb")
    obj_path   = os.path.join(out_dir, "tripo_stand_v4.obj")

    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"--> Saved Blender scene: {blend_path}")

    bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', export_materials='EXPORT', use_selection=False)
    print(f"--> Exported GLB: {glb_path}")

    bpy.ops.wm.obj_export(filepath=obj_path)
    print(f"--> Exported OBJ: {obj_path}")


if __name__ == "__main__":
    create_tripo_stand_v4()
