import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix

# ==============================================================================
# HELPER GEOMETRY & PROCEDURAL BUILDERS
# ==============================================================================

def set_collection(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def recalc_normals_and_smooth(mesh, smooth=True):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True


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

        # Bisector direction for circle center
        bis = (u1 + u2).normalized()
        center_dist = r / math.sin(angle / 2.0)
        center = p_curr + bis * center_dist

        a1 = math.atan2(t1.y - center.y, t1.x - center.x)
        a2 = math.atan2(t2.y - center.y, t2.x - center.x)
        # Ensure shortest angular sweep
        da = a2 - a1
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi

        for k in range(arc_steps + 1):
            ang = a1 + da * (k / arc_steps)
            result.append((center.x + math.cos(ang) * r, center.y + math.sin(ang) * r))
    return result


def extrude_closed_2d_slab(name, pts_2d, z_bot, z_top, mat, coll, bevel_top=0.0):
    """Creates a clean solid slab from a 2D closed polygon using BMesh."""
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


def compute_polyline_arc_lengths(pts):
    lengths = [0.0]
    total = 0.0
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i - 1][0]
        dy = pts[i][1] - pts[i - 1][1]
        total += math.hypot(dx, dy)
        lengths.append(total)
    return lengths, total


def resample_polyline(pts, max_step=0.16):
    """Subdivides straight spans so height profiles and sculpted dips stay razor-sharp."""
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


def create_annular_ring(name, cx, cy, r_in, r_out, z_bot, z_top, mat, coll, segs=72):
    """Creates a manifold quad-loop flat ring with zero n-gon pinching."""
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
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    set_collection(obj, coll)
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
    coll,
    add_neon=True,
    neon_min_h=1.85,
):
    """Builds a smooth double-sided ribbon wall with gold coping cap and optional inner cyan under-strip."""
    clean_c = []
    for p in pts_center:
        if not clean_c or math.hypot(p[0] - clean_c[-1][0], p[1] - clean_c[-1][1]) > 1e-4:
            clean_c.append(p)
    pts_center = resample_polyline(clean_c, max_step=0.14)
    n = len(pts_center)
    arc_lens, total_len = compute_polyline_arc_lengths(pts_center)

    # Compute smooth normals (inward/outward perpendiculars) at each point
    normals = []
    for i in range(n):
        if i == 0:
            tx, ty = pts_center[1][0] - pts_center[0][0], pts_center[1][1] - pts_center[0][1]
        elif i == n - 1:
            tx, ty = pts_center[-1][0] - pts_center[-2][0], pts_center[-1][1] - pts_center[-2][1]
        else:
            tx, ty = pts_center[i + 1][0] - pts_center[i - 1][0], pts_center[i + 1][1] - pts_center[i - 1][1]
        tl = math.hypot(tx, ty) or 1.0
        # Left normal (-ty, tx) and Right normal (ty, -tx)
        normals.append((-ty / tl, tx / tl))

    half_t = wall_thick * 0.5
    heights = [height_fn(pts_center[i][0], pts_center[i][1], arc_lens[i], total_len) for i in range(n)]

    # 1. Main Corian White Wall Body (resting cleanly above a 0.04m dark reveal gap)
    z_wall_bot = z_base + 0.04
    bm = bmesh.new()
    rows = []
    for i in range(n):
        cx, cy = pts_center[i]
        nx, ny = normals[i]
        h = max(0.25, heights[i])
        zt = z_base + h - 0.08  # leaves room for gold coping cap
        p_out_x, p_out_y = cx + nx * half_t, cy + ny * half_t
        p_in_x, p_in_y = cx - nx * half_t, cy - ny * half_t
        v_bo = bm.verts.new((p_out_x, p_out_y, z_wall_bot))
        v_bi = bm.verts.new((p_in_x, p_in_y, z_wall_bot))
        v_to = bm.verts.new((p_out_x, p_out_y, zt))
        v_ti = bm.verts.new((p_in_x, p_in_y, zt))
        rows.append((v_bo, v_bi, v_to, v_ti))

    for i in range(n - 1):
        a0, a1, a2, a3 = rows[i]
        b0, b1, b2, b3 = rows[i + 1]
        bm.faces.new((a0, b0, b2, a2))  # side 1
        bm.faces.new((a1, a3, b3, b1))  # side 2
        bm.faces.new((a2, b2, b3, a3))  # top
        bm.faces.new((a0, a1, b1, b0))  # bottom

    # End caps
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

    # 2. Continuous Champagne Gold Top Coping Lip
    gold_half = half_t + 0.02
    bm_g = bmesh.new()
    g_rows = []
    for i in range(n):
        cx, cy = pts_center[i]
        nx, ny = normals[i]
        h = max(0.25, heights[i])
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

    # 3. Recessed Cyan LED Under-Lip Strip (placed inside wall where h >= neon_min_h)
    if add_neon:
        bm_n = bmesh.new()
        n_rows = []
        # Determine orientation: find whether -normal or +normal faces closer to stand origin (0,0)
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


def create_curved_arc_extrusion(name, cx, cy, r_in, r_out, a_start_deg, a_end_deg, z_bot, z_top, mat, coll, steps=28, bevel=0.02):
    """Creates a clean partial-arc block (NEVER a full 360 donut) for sofas, barista bars, curved desks."""
    a0 = math.radians(a_start_deg)
    a1 = math.radians(a_end_deg)
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * (i / steps)
        pts.append((cx + math.cos(a) * r_out, cy + math.sin(a) * r_out))
    for i in range(steps, -1, -1):
        a = a0 + (a1 - a0) * (i / steps)
        pts.append((cx + math.cos(a) * r_in, cy + math.sin(a) * r_in))
    return extrude_closed_2d_slab(name, pts, z_bot, z_top, mat, coll, bevel_top=bevel)


def create_hollow_cylinder_core(name, cx, cy, r_out, r_in, z_bot, z_top, mat_outer, mat_inner, coll, segs=64):
    """Creates a true hollow open-top cylinder core (no overlapping faces / z-fighting)."""
    # Outer shell wall (open top/bottom, joined with top rim)
    bm = bmesh.new()
    outer_b = [bm.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_bot)) for i in range(segs)]
    outer_t = [bm.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_top)) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((outer_b[i], outer_b[j], outer_t[j], outer_t[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_out = bpy.data.meshes.new(f"{name}_Outer_Mesh")
    bm.to_mesh(m_out)
    bm.free()
    for p in m_out.polygons:
        p.use_smooth = True
    obj_out = bpy.data.objects.new(f"{name}_LED_Shell", m_out)
    obj_out.data.materials.append(mat_outer)
    set_collection(obj_out, coll)

    # Inner dark cavity wall + dark floor + top lip ring
    bm_i = bmesh.new()
    in_b = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_in, cy + math.sin(2 * math.pi * i / segs) * r_in, z_bot + 0.05)) for i in range(segs)]
    in_t = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_in, cy + math.sin(2 * math.pi * i / segs) * r_in, z_top)) for i in range(segs)]
    out_t2 = [bm_i.verts.new((cx + math.cos(2 * math.pi * i / segs) * r_out, cy + math.sin(2 * math.pi * i / segs) * r_out, z_top)) for i in range(segs)]
    for i in range(segs):
        j = (i + 1) % segs
        bm_i.faces.new((in_b[j], in_b[i], in_t[i], in_t[j]))  # inward facing
        bm_i.faces.new((in_t[i], out_t2[i], out_t2[j], in_t[j]))  # top rim annular face
    bm_i.faces.new(in_b)  # dark pit bottom
    bmesh.ops.recalc_face_normals(bm_i, faces=bm_i.faces)
    m_in = bpy.data.meshes.new(f"{name}_Inner_Mesh")
    bm_i.to_mesh(m_in)
    bm_i.free()
    for p in m_in.polygons:
        p.use_smooth = True
    obj_in = bpy.data.objects.new(f"{name}_InnerVoid", m_in)
    obj_in.data.materials.append(mat_inner)
    set_collection(obj_in, coll)
    return obj_out, obj_in


def create_mashrabiya_curved_lattice(name, pts_2d, z_bot, z_top, thick, mat_gold, coll, n_diag_u=22, n_diag_v=7):
    """Creates an open architectural diamond-fretwork golden Mashrabiya lattice screen along a 2D curve."""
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

    def add_bar(u0, z0, u1, z1, bar_w=0.028, bar_t=thick):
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

    # Top and bottom frame rails + vertical end stiles
    rail_steps = max(12, n_pts)
    for k in range(rail_steps):
        u0 = k / rail_steps
        u1 = (k + 1) / rail_steps
        add_bar(u0, z_top - 0.03, u1, z_top - 0.03, bar_w=0.06, bar_t=thick + 0.02)
        add_bar(u0, z_bot + 0.03, u1, z_bot + 0.03, bar_w=0.06, bar_t=thick + 0.02)
    add_bar(0.0, z_bot, 0.0, z_top, bar_w=0.07, bar_t=thick + 0.02)
    add_bar(1.0, z_bot, 1.0, z_top, bar_w=0.07, bar_t=thick + 0.02)

    # Diagonal crisscrossed diamond fretwork
    h_span = z_top - z_bot - 0.06
    z0_b = z_bot + 0.03
    for iu in range(n_diag_u):
        u_a = iu / n_diag_u
        u_b = (iu + 1) / n_diag_u
        for iv in range(n_diag_v):
            za = z0_b + h_span * (iv / n_diag_v)
            zb = z0_b + h_span * ((iv + 1) / n_diag_v)
            add_bar(u_a, za, u_b, zb, bar_w=0.024, bar_t=thick * 0.7)
            add_bar(u_a, zb, u_b, za, bar_w=0.024, bar_t=thick * 0.7)

    # Secondary slim horizontal brass accent lines
    for iv in range(1, n_diag_v):
        zh = z0_b + h_span * (iv / n_diag_v)
        for iu in range(0, rail_steps, 2):
            u0 = iu / rail_steps
            u1 = min(1.0, (iu + 2) / rail_steps)
            add_bar(u0, zh, u1, zh, bar_w=0.014, bar_t=thick * 0.5)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_gold)
    set_collection(obj, coll)
    return obj


def create_curved_console_with_seat(name, cx, cy, r_mid, a0_deg, a1_deg, z_floor, mat_body, mat_trim, mat_screen, coll, num_screens=2):
    """Creates a clean curved exhibition desk/pod with cantilevered Corian counter, gold kickplate, and screen monitors."""
    desk_body = create_curved_arc_extrusion(
        f"{name}_Body", cx, cy, r_mid - 0.28, r_mid + 0.28, a0_deg, a1_deg,
        z_floor + 0.06, z_floor + 0.96, mat_body, coll, steps=18, bevel=0.03
    )
    kick = create_curved_arc_extrusion(
        f"{name}_Kickplate", cx, cy, r_mid - 0.22, r_mid + 0.22, a0_deg + 2, a1_deg - 2,
        z_floor, z_floor + 0.06, mat_trim, coll, steps=16, bevel=0.0
    )
    # Place angled thin monitors along the counter arc
    for m_i in range(num_screens):
        frac = (m_i + 1) / (num_screens + 1)
        ang = math.radians(a0_deg + (a1_deg - a0_deg) * frac)
        mx = cx + math.cos(ang) * r_mid
        my = cy + math.sin(ang) * r_mid
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx, my, z_floor + 1.12))
        mon = bpy.context.active_object
        mon.name = f"{name}_Monitor_{m_i+1}"
        mon.scale = (0.04, 0.52, 0.30)
        mon.rotation_euler = (0.0, math.radians(-16), ang)
        mon.data.materials.append(mat_screen)
        set_collection(mon, coll)
    return desk_body


def create_chair(name, loc, rot_z, mat_seat, mat_chrome, coll, style="office"):
    """Creates a clean stylized ergonomic chair or barstool."""
    x, y, z = loc
    objs = []
    if style == "stool":
        # Slim pedestal + round footring + cushion seat + low curved back
        bpy.ops.mesh.primitive_cylinder_add(radius=0.20, depth=0.03, location=(x, y, z + 0.015), vertices=20)
        base = bpy.context.active_object
        base.name = f"{name}_Base"
        base.data.materials.append(mat_chrome)
        set_collection(base, coll)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=0.68, location=(x, y, z + 0.35), vertices=12)
        stem = bpy.context.active_object
        stem.name = f"{name}_Stem"
        stem.data.materials.append(mat_chrome)
        set_collection(stem, coll)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.20, depth=0.09, location=(x, y, z + 0.72), vertices=20)
        seat = bpy.context.active_object
        seat.name = f"{name}_Seat"
        seat.data.materials.append(mat_seat)
        set_collection(seat, coll)

        bx = x - math.cos(rot_z) * 0.16
        by = y - math.sin(rot_z) * 0.16
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, z + 0.85))
        back = bpy.context.active_object
        back.name = f"{name}_Back"
        back.scale = (0.06, 0.32, 0.18)
        back.rotation_euler = (0, 0, rot_z)
        back.data.materials.append(mat_seat)
        set_collection(back, coll)
        objs.extend([base, stem, seat, back])
    else:
        # Office / boardroom chair with beveled seat, reclined back, and chrome pedestal
        bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=0.04, location=(x, y, z + 0.02), vertices=16)
        base = bpy.context.active_object
        base.name = f"{name}_Base"
        base.data.materials.append(mat_chrome)
        set_collection(base, coll)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.40, location=(x, y, z + 0.22), vertices=12)
        stem = bpy.context.active_object
        stem.name = f"{name}_Stem"
        stem.data.materials.append(mat_chrome)
        set_collection(stem, coll)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z + 0.44))
        seat = bpy.context.active_object
        seat.name = f"{name}_Seat"
        seat.scale = (0.44, 0.44, 0.08)
        seat.rotation_euler = (0, 0, rot_z)
        seat.data.materials.append(mat_seat)
        set_collection(seat, coll)

        bx = x - math.cos(rot_z) * 0.20
        by = y - math.sin(rot_z) * 0.20
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, z + 0.68))
        back = bpy.context.active_object
        back.name = f"{name}_Back"
        back.scale = (0.07, 0.42, 0.46)
        back.rotation_euler = (0, math.radians(-8), rot_z)
        back.data.materials.append(mat_seat)
        set_collection(back, coll)
        objs.extend([base, stem, seat, back])
    return objs


# ==============================================================================
# MAIN SCENE CONSTRUCTION (MATCHING TRIPO3D MODEL & REFERENCE RENDER)
# ==============================================================================

def create_tripo_matched_stand():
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
    # 1. MATERIALS (With Procedural Digital Waterfall & HUD Shaders)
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
        if emit_col:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = emit_col
                bsdf.inputs["Emission Strength"].default_value = emit_str
        if alpha < 0.99:
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = 'BLENDED'
            elif hasattr(mat, "blend_method"):
                mat.blend_method = 'BLEND'
        mats[name] = mat
        return mat

    def make_waterfall_led_material(name):
        """Procedural 360-degree uniform glowing navy-cyan data waterfall shader."""
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.002, 0.008, 0.025, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.14
        bsdf.inputs["Metallic"].default_value = 0.55

        tex_coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (9.5, 9.5, 0.65)

        noise1 = nodes.new("ShaderNodeTexNoise")
        noise1.inputs["Scale"].default_value = 2.8
        noise1.inputs["Detail"].default_value = 8.0
        noise1.inputs["Roughness"].default_value = 0.70

        vor = nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 6.5

        mix_val = nodes.new("ShaderNodeMix")
        mix_val.data_type = 'FLOAT'
        mix_val.inputs["Factor"].default_value = 0.35

        ramp = nodes.new("ShaderNodeValToRGB")
        elems = ramp.color_ramp.elements
        elems[0].position = 0.38
        elems[0].color = (0.002, 0.012, 0.055, 1.0)
        elems[1].position = 0.62
        elems[1].color = (0.0, 0.70, 0.98, 1.0)
        e_mid = ramp.color_ramp.elements.new(0.49)
        e_mid.color = (0.005, 0.18, 0.55, 1.0)
        e_hi = ramp.color_ramp.elements.new(0.75)
        e_hi.color = (0.30, 0.95, 1.0, 1.0)

        links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], noise1.inputs["Vector"])
        links.new(mapping.outputs["Vector"], vor.inputs["Vector"])
        links.new(noise1.outputs["Fac"], mix_val.inputs["A"])
        links.new(vor.outputs["Distance"], mix_val.inputs["B"])
        links.new(mix_val.outputs["Result"], ramp.inputs["Fac"])
        if "Emission Color" in bsdf.inputs:
            links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 2.8

        mats[name] = mat
        return mat

    def make_radar_screen_material(name):
        """Procedural concentric cyan radar / HUD telemetry shader."""
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nodes = nt.nodes
        links = nt.links
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = 0.08

        tex_coord = nodes.new("ShaderNodeTexCoord")
        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = 'RINGS'
        wave.rings_direction = 'SPHERICAL'
        wave.inputs["Scale"].default_value = 14.0
        wave.inputs["Distortion"].default_value = 1.6

        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = (0.006, 0.025, 0.075, 1.0)
        ramp.color_ramp.elements[1].position = 0.80
        ramp.color_ramp.elements[1].color = (0.02, 0.72, 0.95, 1.0)

        links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])
        links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        if "Emission Color" in bsdf.inputs:
            links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.85

        mats[name] = mat
        return mat

    make_pbr("Mat_Concrete_Hall", (0.42, 0.43, 0.44, 1.0), roughness=0.90)
    make_pbr("Mat_Obsidian_Boulevard", (0.010, 0.012, 0.016, 1.0), roughness=0.14, metallic=0.06)
    make_pbr("Mat_Void_Black", (0.004, 0.004, 0.005, 1.0), roughness=0.96, metallic=0.0)
    make_pbr("Mat_Deck_White_Resin", (0.92, 0.925, 0.935, 1.0), roughness=0.18, metallic=0.02)
    make_pbr("Mat_Corian_White", (0.94, 0.945, 0.95, 1.0), roughness=0.20, metallic=0.0)
    make_pbr("Mat_Champagne_Gold", (0.78, 0.64, 0.42, 1.0), roughness=0.25, metallic=0.92)
    make_pbr("Mat_Mashrabiya_Gold", (0.80, 0.65, 0.38, 1.0), roughness=0.26, metallic=0.90)
    make_pbr("Mat_Halo_Metallic", (0.24, 0.27, 0.30, 1.0), roughness=0.24, metallic=0.88)
    make_pbr("Mat_Dark_Metal", (0.07, 0.08, 0.09, 1.0), roughness=0.28, metallic=0.85)
    make_pbr("Mat_Chrome", (0.90, 0.91, 0.93, 1.0), roughness=0.08, metallic=0.98)
    make_pbr("Mat_Glass_Boardroom", (0.30, 0.44, 0.46, 1.0), roughness=0.04, metallic=0.05, alpha=0.28, transmission=0.68)
    make_pbr("Mat_Glass_Holo", (0.10, 0.55, 0.78, 1.0), roughness=0.06, metallic=0.0, alpha=0.48, transmission=0.55, emit_col=(0.02, 0.48, 0.78, 1.0), emit_str=1.2)
    make_pbr("Mat_Leather_Cream", (0.86, 0.79, 0.68, 1.0), roughness=0.52)
    make_pbr("Mat_Leather_Taupe", (0.22, 0.18, 0.16, 1.0), roughness=0.48)
    make_pbr("Mat_Wood_Walnut", (0.18, 0.10, 0.055, 1.0), roughness=0.34)
    make_pbr("Mat_Wood_Majlis", (0.36, 0.21, 0.11, 1.0), roughness=0.38)
    make_pbr("Mat_Rug_Sand", (0.78, 0.72, 0.64, 1.0), roughness=0.80)
    make_pbr("Mat_Marble_White", (0.89, 0.89, 0.90, 1.0), roughness=0.14)
    make_pbr("Mat_Diorama_Green", (0.18, 0.48, 0.28, 1.0), roughness=0.68)
    make_pbr("Mat_City_Building", (0.58, 0.68, 0.74, 1.0), roughness=0.22, metallic=0.35)

    # Emissive Neon & Display Materials
    make_pbr("Mat_Neon_Cyan", (0.0, 0.74, 0.95, 1.0), roughness=0.10, emit_col=(0.0, 0.76, 0.96, 1.0), emit_str=3.2)
    make_pbr("Mat_Neon_Turquoise", (0.0, 0.82, 0.74, 1.0), roughness=0.10, emit_col=(0.0, 0.85, 0.76, 1.0), emit_str=2.6)
    make_pbr("Mat_Screen_DarkBlue", (0.01, 0.08, 0.18, 1.0), roughness=0.08, emit_col=(0.02, 0.34, 0.68, 1.0), emit_str=1.6)
    make_pbr("Mat_Warm_Lamp", (1.0, 0.75, 0.38, 1.0), roughness=0.2, emit_col=(1.0, 0.72, 0.34, 1.0), emit_str=4.5)

    make_waterfall_led_material("Mat_Cylinder_Waterfall")
    make_radar_screen_material("Mat_Radar_UI")

    # --------------------------------------------------------------------------
    # 2. PLATFORM BASE, OBSIDIAN BOULEVARD & SWEPT CYAN TRACKS
    # --------------------------------------------------------------------------
    # Expo hall floor (Seamless large studio floor)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.02))
    hall = bpy.context.active_object
    hall.name = "Expo_Hall_Concrete_Floor"
    hall.scale = (140.0, 140.0, 0.04)
    hall.data.materials.append(mats["Mat_Concrete_Hall"])
    set_collection(hall, coll_platform)

    # Perimeter base glowing cyan strip
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.015))
    edge_glow = bpy.context.active_object
    edge_glow.name = "Stand_Perimeter_Cyan_Glow"
    edge_glow.scale = (20.10, 20.10, 0.03)
    edge_glow.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(edge_glow, coll_platform)

    # Main 20x20m Black Obsidian Sub-Base (Top at Z = 0.10m)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.065))
    obsidian_base = bpy.context.active_object
    obsidian_base.name = "Boulevard_Obsidian_Base_20x20m"
    obsidian_base.scale = (20.0, 20.0, 0.07)
    obsidian_base.data.materials.append(mats["Mat_Obsidian_Boulevard"])
    set_collection(obsidian_base, coll_platform)

    # Concentric Glowing Cyan Floor Rings around Central Tower (Z = 0.102m)
    for idx, rad in enumerate([2.05, 2.26, 2.47, 2.68, 2.89, 3.10]):
        bm_r = bmesh.new()
        segs = 72
        r_in, r_out = rad - 0.013, rad + 0.013
        pts = [(math.cos(2 * math.pi * i / segs) * r_out, math.sin(2 * math.pi * i / segs) * r_out) for i in range(segs)]
        pts_in = [(math.cos(2 * math.pi * i / segs) * r_in, math.sin(2 * math.pi * i / segs) * r_in) for i in range(segs)]
        v_bo = [bm_r.verts.new((x, y, 0.098)) for (x, y) in pts]
        v_to = [bm_r.verts.new((x, y, 0.104)) for (x, y) in pts]
        v_bi = [bm_r.verts.new((x, y, 0.098)) for (x, y) in pts_in]
        v_ti = [bm_r.verts.new((x, y, 0.104)) for (x, y) in pts_in]
        for i in range(segs):
            j = (i + 1) % segs
            bm_r.faces.new((v_to[i], v_to[j], v_ti[j], v_ti[i]))
            bm_r.faces.new((v_bo[i], v_bo[j], v_to[j], v_to[i]))
            bm_r.faces.new((v_bi[j], v_bi[i], v_ti[i], v_ti[j]))
        bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
        rm = bpy.data.meshes.new(f"Center_Floor_Ring_{idx+1}_Mesh")
        bm_r.to_mesh(rm)
        bm_r.free()
        ro = bpy.data.objects.new(f"Center_Floor_Ring_{idx+1}", rm)
        ro.data.materials.append(mats["Mat_Neon_Cyan"])
        set_collection(ro, coll_platform)

    # Swept Dual Hyperbolic-Fillet Cyan Tracks in all 4 Quadrant Corners of Boulevard
    # Each arc connects X = offset to Y = offset tangentially around center (4.60, 4.60)!
    for sx, sy in [(-1, 1), (1, 1), (1, -1), (-1, -1)]:
        for t_idx, offset in enumerate([1.28, 0.92]):
            r_fil = 4.60 - offset
            pts_track = [(offset, 9.96), (offset, 4.60)]
            pts_track.extend(arc_points(4.60, 4.60, r_fil, math.pi, 1.5 * math.pi, steps=22)[1:-1])
            pts_track.extend([(4.60, offset), (9.96, offset)])
            pts_mirrored = [(sx * x, sy * y) for (x, y) in pts_track]

            # Extrude thin 0.028m wide neon rail at Z = 0.103m
            bm_t = bmesh.new()
            nt_pts = len(pts_mirrored)
            half_w = 0.015
            strip_rows = []
            for i in range(nt_pts):
                if i == 0:
                    tx, ty = pts_mirrored[1][0] - pts_mirrored[0][0], pts_mirrored[1][1] - pts_mirrored[0][1]
                elif i == nt_pts - 1:
                    tx, ty = pts_mirrored[-1][0] - pts_mirrored[-2][0], pts_mirrored[-1][1] - pts_mirrored[-2][1]
                else:
                    tx, ty = pts_mirrored[i + 1][0] - pts_mirrored[i - 1][0], pts_mirrored[i + 1][1] - pts_mirrored[i - 1][1]
                tl = math.hypot(tx, ty) or 1.0
                nx, ny = -ty / tl, tx / tl
                cx, cy = pts_mirrored[i]
                v0 = bm_t.verts.new((cx + nx * half_w, cy + ny * half_w, 0.098))
                v1 = bm_t.verts.new((cx - nx * half_w, cy - ny * half_w, 0.098))
                v2 = bm_t.verts.new((cx + nx * half_w, cy + ny * half_w, 0.104))
                v3 = bm_t.verts.new((cx - nx * half_w, cy - ny * half_w, 0.104))
                strip_rows.append((v0, v1, v2, v3))
            for i in range(nt_pts - 1):
                a0, a1, a2, a3 = strip_rows[i]
                b0, b1, b2, b3 = strip_rows[i + 1]
                bm_t.faces.new((a2, b2, b3, a3))
                bm_t.faces.new((a0, b0, b2, a2))
                bm_t.faces.new((a1, a3, b3, b1))
            bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
            tm = bpy.data.meshes.new(f"Boulevard_Swept_Track_{sx}_{sy}_{t_idx}_Mesh")
            bm_t.to_mesh(tm)
            bm_t.free()
            tobj = bpy.data.objects.new(f"Boulevard_Swept_Track_{sx}_{sy}_{t_idx}", tm)
            tobj.data.materials.append(mats["Mat_Neon_Cyan"])
            set_collection(tobj, coll_platform)

    # 4 Raised White Satin Quadrant Floor Decks (Cleanly shaped with inner circular hub flare!)
    deck_ne_raw = [(1.65, 4.60), (1.65, 10.0), (10.0, 10.0), (10.0, 1.65), (4.60, 1.65)]
    deck_ne_rounded = build_rounded_corner_points(deck_ne_raw, [0.0, 0.65, 1.85, 0.65, 0.0], closed=False, arc_steps=14)
    # Add the exact tangent inner quarter-circle fillet centered at (4.60, 4.60), R=2.95 from 270 deg back to 180 deg
    inner_flare = arc_points(4.60, 4.60, 2.95, 1.5 * math.pi, math.pi, steps=24)
    deck_ne_loop = deck_ne_rounded + inner_flare[1:-1]

    quad_specs = [
        ("Deck_NW_IT_Security", -1,  1, coll_nw),
        ("Deck_NE_OT_Security",  1,  1, coll_ne),
        ("Deck_SW_Visitor_Lounge", -1, -1, coll_sw),
        ("Deck_SE_Executive_Haven", 1, -1, coll_se),
    ]
    for q_name, sx, sy, q_coll in quad_specs:
        q_pts = [(sx * x, sy * y) for (x, y) in deck_ne_loop]
        if sx * sy < 0:
            q_pts = list(reversed(q_pts))
        extrude_closed_2d_slab(q_name, q_pts, 0.098, 0.14, mats["Mat_Deck_White_Resin"], q_coll, bevel_top=0.012)

    # --------------------------------------------------------------------------
    # 3. CENTRAL 360° HOLLOW CYLINDRICAL CORE & CONCENTRIC HALO ASSEMBLY
    # --------------------------------------------------------------------------
    # Base Plinth Collar
    bpy.ops.mesh.primitive_cylinder_add(radius=1.88, depth=0.22, location=(0, 0, 0.21), vertices=64)
    plinth = bpy.context.active_object
    plinth.name = "Core_Base_Gold_Plinth"
    plinth.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(plinth, coll_core)

    bpy.ops.mesh.primitive_cylinder_add(radius=1.82, depth=0.05, location=(0, 0, 0.33), vertices=64)
    plinth_rim = bpy.context.active_object
    plinth_rim.name = "Core_Base_Cyan_Collar"
    plinth_rim.data.materials.append(mats["Mat_Neon_Cyan"])
    set_collection(plinth_rim, coll_core)

    # True Hollow 360° Waterfall LED Screen Cylinder (Z = 0.35m to Z = 5.10m)
    create_hollow_cylinder_core(
        "Core_Tower", 0.0, 0.0, 1.72, 1.48, 0.35, 5.10,
        mats["Mat_Cylinder_Waterfall"], mats["Mat_Void_Black"], coll_core, segs=72
    )

    # Upper Metallic Gold/Silver Cap Rim at Z = 5.10m (Clean Quad-Loop Ring)
    create_annular_ring(
        "Core_Top_Rim_Collar", 0.0, 0.0, 1.47, 1.76, 5.07, 5.16,
        mats["Mat_Halo_Metallic"], coll_core, segs=72
    )

    # 4 Suspended Concentric Architectural Halo Rings at Z = 5.45m
    # Each ring has brushed metallic outer frame + glowing cyan underside/inner band
    halo_radii = [(2.00, 2.24), (2.42, 2.66), (2.84, 3.08), (3.26, 3.50)]
    for h_i, (r_in, r_out) in enumerate(halo_radii):
        z_h = 5.42 + h_i * 0.03
        # Brushed Titanium Upper Ring
        bm_h = bmesh.new()
        segs = 72
        p_out = [(math.cos(2 * math.pi * k / segs) * r_out, math.sin(2 * math.pi * k / segs) * r_out) for k in range(segs)]
        p_in  = [(math.cos(2 * math.pi * k / segs) * r_in, math.sin(2 * math.pi * k / segs) * r_in) for k in range(segs)]
        bo = [bm_h.verts.new((x, y, z_h + 0.03)) for (x, y) in p_out]
        to = [bm_h.verts.new((x, y, z_h + 0.14)) for (x, y) in p_out]
        bi = [bm_h.verts.new((x, y, z_h + 0.03)) for (x, y) in p_in]
        ti = [bm_h.verts.new((x, y, z_h + 0.14)) for (x, y) in p_in]
        for k in range(segs):
            nk = (k + 1) % segs
            bm_h.faces.new((bo[k], bo[nk], to[nk], to[k]))
            bm_h.faces.new((bi[nk], bi[k], ti[k], ti[nk]))
            bm_h.faces.new((to[k], to[nk], ti[nk], ti[k]))
            bm_h.faces.new((bi[k], bi[nk], bo[nk], bo[k]))
        bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
        hm = bpy.data.meshes.new(f"Suspended_Halo_Metal_{h_i+1}_Mesh")
        bm_h.to_mesh(hm)
        bm_h.free()
        ho = bpy.data.objects.new(f"Suspended_Halo_Metal_{h_i+1}", hm)
        ho.data.materials.append(mats["Mat_Halo_Metallic"])
        set_collection(ho, coll_core)

        # Glowing Cyan LED Lower Ring Band
        bm_hl = bmesh.new()
        r_lo = r_out - 0.02
        r_li = r_in + 0.02
        po = [(math.cos(2 * math.pi * k / segs) * r_lo, math.sin(2 * math.pi * k / segs) * r_lo) for k in range(segs)]
        pi_ = [(math.cos(2 * math.pi * k / segs) * r_li, math.sin(2 * math.pi * k / segs) * r_li) for k in range(segs)]
        lbo = [bm_hl.verts.new((x, y, z_h)) for (x, y) in po]
        lto = [bm_hl.verts.new((x, y, z_h + 0.032)) for (x, y) in po]
        lbi = [bm_hl.verts.new((x, y, z_h)) for (x, y) in pi_]
        lti = [bm_hl.verts.new((x, y, z_h + 0.032)) for (x, y) in pi_]
        for k in range(segs):
            nk = (k + 1) % segs
            bm_hl.faces.new((lbo[k], lbo[nk], lto[nk], lto[k]))
            bm_hl.faces.new((lbi[nk], lbi[k], lti[k], lti[nk]))
            bm_hl.faces.new((lbi[k], lbi[nk], lbo[nk], lbo[k]))
        bmesh.ops.recalc_face_normals(bm_hl, faces=bm_hl.faces)
        hlm = bpy.data.meshes.new(f"Suspended_Halo_LED_{h_i+1}_Mesh")
        bm_hl.to_mesh(hlm)
        bm_hl.free()
        hlo = bpy.data.objects.new(f"Suspended_Halo_LED_{h_i+1}", hlm)
        hlo.data.materials.append(mats["Mat_Neon_Cyan"])
        set_collection(hlo, coll_core)

    # 4 Slim Radial Tension Struts tying Halos cleanly together
    for a_deg in [45, 135, 225, 315]:
        a = math.radians(a_deg)
        sx = math.cos(a) * 2.55
        sy = math.sin(a) * 2.55
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, 5.52))
        st = bpy.context.active_object
        st.name = f"Halo_Radial_Strut_{a_deg}"
        st.scale = (1.85, 0.045, 0.04)
        st.rotation_euler = (0, 0, a)
        st.data.materials.append(mats["Mat_Halo_Metallic"])
        set_collection(st, coll_core)

    # 6 Fine Vertical Ceiling Rigging Cables (Matching Tripo3D & Render Vertical Rods)
    cable_coords = [
        ( 2.40,  1.80, 5.8),
        (-2.40,  1.80, 5.8),
        ( 2.40, -1.80, 5.8),
        (-2.40, -1.80, 5.8),
        ( 0.00,  3.35, 5.2),
        ( 0.00, -3.35, 5.2),
    ]
    for c_i, (cx, cy, c_len) in enumerate(cable_coords):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=c_len, location=(cx, cy, 5.5 + c_len * 0.5), vertices=10)
        cab = bpy.context.active_object
        cab.name = f"Ceiling_Rigging_Cable_{c_i+1}"
        cab.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(cab, coll_core)

    # --------------------------------------------------------------------------
    # 4. 4 QUADRANT PERIMETER RIBBON WALLS (WITH SCULPTED DIPS & MASHRABIYA BAY)
    # --------------------------------------------------------------------------
    # Wall centerline in NE prototype (+X, +Y): starts at North corridor, wraps 3 outer corners, ends at East corridor
    wall_ne_raw = [
        (1.94, 4.75),
        (1.94, 9.70),
        (9.70, 9.70),
        (9.70, 1.94),
        (4.75, 1.94),
    ]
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

    # NW Enclosure Wall (Full sleek U-wrap)
    wall_nw_path = [(-x, y) for (x, y) in wall_ne_path]
    create_profiled_ribbon_wall(
        "NW_Perimeter_Wall", wall_nw_path, 0.24, 0.14,
        lambda x, y, s, ts: smooth_taper_end(s, ts, 2.20, 1.40),
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], coll_nw
    )

    # NE Enclosure Wall (Full sleek U-wrap)
    create_profiled_ribbon_wall(
        "NE_Perimeter_Wall", wall_ne_path, 0.24, 0.14,
        lambda x, y, s, ts: smooth_taper_end(s, ts, 2.20, 1.40),
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], coll_ne
    )

    # SW Enclosure Wall (Sculpted low architectural viewing dip along the South foreground edge Y = -9.70)
    def sw_height_profile(x, y, s, ts):
        h = smooth_taper_end(s, ts, 2.20, 1.15)
        if y < -9.20:
            return smooth_dip_interval(x, -7.75, -7.15, -3.95, -3.35, h, 0.56)
        return h

    sw_raw = [
        (-4.75, -1.94),  # West corridor wing
        (-9.70, -1.94),  # NW-SW corner
        (-9.70, -9.70),  # Outer SW corner
        (-1.94, -9.70),  # South-corridor corner
        (-1.94, -4.75),  # South corridor wing
    ]
    sw_path = build_rounded_corner_points(sw_raw, [0.0, 0.55, 1.65, 0.55, 0.0], closed=False, arc_steps=16)
    create_profiled_ribbon_wall(
        "SW_Perimeter_Wall", sw_path, 0.24, 0.14,
        sw_height_profile,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], coll_sw
    )

    # SE Enclosure Wall (Foreground South Dip filled with Golden Mashrabiya Window + East Curved Shell)
    se_raw = [
        ( 4.75, -1.94),  # East corridor wing
        ( 9.70, -1.94),  # Outer NE-SE corner
        ( 9.70, -9.70),  # Outer SE corner
        ( 1.94, -9.70),  # South corridor corner
        ( 1.94, -4.75),  # South corridor wing
    ]
    se_path = build_rounded_corner_points(se_raw, [0.0, 0.55, 1.65, 0.55, 0.0], closed=False, arc_steps=16)

    def se_height_profile(x, y, s, ts):
        h = smooth_taper_end(s, ts, 2.20, 1.25)
        if y < -9.20:
            return smooth_dip_interval(x, 2.95, 3.55, 7.35, 7.95, h, 0.42)
        return h

    create_profiled_ribbon_wall(
        "SE_Perimeter_Wall", se_path, 0.24, 0.14,
        se_height_profile,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Neon_Cyan"], coll_se
    )

    # Golden Mashrabiya Lattice Window Screen inset inside the SE South Wall Opening (X = +3.35 to +7.55, Y = -9.70)
    se_south_mash_pts = [(3.35 + (7.55 - 3.35) * (k / 14), -9.70) for k in range(15)]
    create_mashrabiya_curved_lattice(
        "SE_South_Window_Mashrabiya", se_south_mash_pts, 0.56, 2.34, 0.08,
        mats["Mat_Mashrabiya_Gold"], coll_se, n_diag_u=20, n_diag_v=6
    )

    # --------------------------------------------------------------------------
    # 5. QUADRANT NW (Top-Left): IT SECURITY BRIEFING BAY
    # --------------------------------------------------------------------------
    # Centerpiece: Cantilevered Sculpted Pill-Shaped Multi-Touch Cyber Table at (-5.6, 5.6)
    ang_nw = math.radians(-35)
    c_nw, s_nw = math.cos(ang_nw), math.sin(ang_nw)

    # Tapered Dark Cantilevered Foot Plinth
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-5.6, 5.6, 0.40))
    nw_ped_base = bpy.context.active_object
    nw_ped_base.name = "NW_TouchTable_Base"
    nw_ped_base.scale = (1.65, 0.90, 0.52)
    nw_ped_base.rotation_euler = (0, 0, ang_nw)
    nw_ped_base.data.materials.append(mats["Mat_Dark_Metal"])
    set_collection(nw_ped_base, coll_nw)

    # Rounded White Pill Shell Top
    pill_raw = [(-0.82, -0.58), (0.82, -0.58), (1.12, 0.0), (0.82, 0.58), (-0.82, 0.58), (-1.12, 0.0)]
    pill_rounded = build_rounded_corner_points(pill_raw, [0.35, 0.35, 0.45, 0.35, 0.35, 0.45], closed=True, arc_steps=8)
    pill_world = [(-5.6 + x * c_nw - y * s_nw, 5.6 + x * s_nw + y * c_nw) for (x, y) in pill_rounded]
    extrude_closed_2d_slab("NW_TouchTable_TopShell", pill_world, 0.64, 0.92, mats["Mat_Corian_White"], coll_nw, bevel_top=0.05)

    # Beveled Glossy Black Display Frame + Glowing Cyan Radar Screen
    bezel_raw = [(-0.78, -0.52), (0.78, -0.52), (1.02, 0.0), (0.78, 0.52), (-0.78, 0.52), (-1.02, 0.0)]
    bezel_rounded = build_rounded_corner_points(bezel_raw, [0.28, 0.28, 0.36, 0.28, 0.28, 0.36], closed=True, arc_steps=8)
    bezel_world = [(-5.6 + x * c_nw - y * s_nw, 5.6 + x * s_nw + y * c_nw) for (x, y) in bezel_rounded]
    extrude_closed_2d_slab("NW_TouchTable_BlackBezel", bezel_world, 0.90, 0.935, mats["Mat_Dark_Metal"], coll_nw, bevel_top=0.01)

    scr_raw = [(-0.70, -0.44), (0.70, -0.44), (0.91, 0.0), (0.70, 0.44), (-0.70, 0.44), (-0.91, 0.0)]
    scr_rounded = build_rounded_corner_points(scr_raw, [0.24, 0.24, 0.30, 0.24, 0.24, 0.30], closed=True, arc_steps=8)
    scr_world = [(-5.6 + x * c_nw - y * s_nw, 5.6 + x * s_nw + y * c_nw) for (x, y) in scr_rounded]
    extrude_closed_2d_slab("NW_TouchTable_RadarUI", scr_world, 0.93, 0.95, mats["Mat_Radar_UI"], coll_nw, bevel_top=0.006)

    # 3 Floating Holographic Glass & LED Displays facing Touch Table (-5.6, 5.6)
    nw_screens = [
        ("NW_Holo_Wall_Left",   (-8.35, 6.25, 1.55), (1.40, 0.04, 1.25), mats["Mat_Glass_Holo"], False),
        ("NW_Holo_Wall_Center", (-7.15, 7.95, 1.62), (2.20, 0.06, 1.15), mats["Mat_Radar_UI"],   True),
        ("NW_Holo_Wall_Right",  (-4.75, 8.65, 1.55), (1.40, 0.04, 1.25), mats["Mat_Glass_Holo"], False),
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
            # Dark bezel surround behind screen
            bx = sx - math.cos(rot_z - math.pi * 0.5) * 0.035
            by = sy - math.sin(rot_z - math.pi * 0.5) * 0.035
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, sz))
            bez = bpy.context.active_object
            bez.name = f"{s_name}_Bezel"
            bez.scale = (sw + 0.08, st + 0.02, sh + 0.08)
            bez.rotation_euler = (0, 0, rot_z)
            bez.data.materials.append(mats["Mat_Dark_Metal"])
            set_collection(bez, coll_nw)
        # Dual Chrome Stanchion Legs
        for leg_off in [-sw * 0.35, sw * 0.35]:
            lx = sx + math.cos(rot_z) * leg_off
            ly = sy + math.sin(rot_z) * leg_off
            bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=sz - 0.14, location=(lx, ly, 0.14 + (sz - 0.14) * 0.5), vertices=12)
            leg = bpy.context.active_object
            leg.name = f"{s_name}_Leg"
            leg.data.materials.append(mats["Mat_Chrome"])
            set_collection(leg, coll_nw)

    # 2 Curved Ergonomic Demo Desks flanking NW entrance wings
    create_curved_console_with_seat(
        "NW_Demo_Console_North", -5.2, 6.0, 2.40, -10, 35, 0.14,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Radar_UI"], coll_nw, num_screens=2
    )
    create_curved_console_with_seat(
        "NW_Demo_Console_West", -5.8, 5.4, 2.55, 205, 255, 0.14,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Radar_UI"], coll_nw, num_screens=2
    )

    # --------------------------------------------------------------------------
    # 6. QUADRANT NE (Top-Right): OT SECURITY & SMART CITY DIORAMA BAY
    # --------------------------------------------------------------------------
    # Centerpiece at (5.6, 5.6): Gold Floor Collar + Square Podium + Illuminated 3D City
    bpy.ops.mesh.primitive_cylinder_add(radius=1.88, depth=0.02, location=(5.6, 5.6, 0.15), vertices=64)
    ne_rug = bpy.context.active_object
    ne_rug.name = "NE_Diorama_Circular_Pad"
    ne_rug.data.materials.append(mats["Mat_Rug_Sand"])
    set_collection(ne_rug, coll_ne)

    dio_pts = build_rounded_corner_points(
        [(4.52, 4.52), (6.68, 4.52), (6.68, 6.68), (4.52, 6.68)],
        0.24, closed=True, arc_steps=8
    )
    extrude_closed_2d_slab("NE_Diorama_White_Podium", dio_pts, 0.16, 0.80, mats["Mat_Corian_White"], coll_ne, bevel_top=0.02)

    dio_glow_pts = build_rounded_corner_points(
        [(4.58, 4.58), (6.62, 4.58), (6.62, 6.62), (4.58, 6.62)],
        0.20, closed=True, arc_steps=8
    )
    extrude_closed_2d_slab("NE_Diorama_Turquoise_Glow", dio_glow_pts, 0.78, 0.86, mats["Mat_Neon_Turquoise"], coll_ne, bevel_top=0.0)

    dio_tray_pts = build_rounded_corner_points(
        [(4.62, 4.62), (6.58, 4.62), (6.58, 6.58), (4.62, 6.58)],
        0.16, closed=True, arc_steps=8
    )
    extrude_closed_2d_slab("NE_Diorama_Terrain_Bed", dio_tray_pts, 0.86, 0.90, mats["Mat_Diorama_Green"], coll_ne, bevel_top=0.0)

    # Dark Roadways Grid inside the Diorama
    for r_axis, loc, sc in [
        ("Road_X", (5.6, 5.6, 0.905), (1.88, 0.14, 0.01)),
        ("Road_Y", (5.6, 5.6, 0.905), (0.14, 1.88, 0.01)),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        rd = bpy.context.active_object
        rd.name = f"NE_Diorama_{r_axis}"
        rd.scale = sc
        rd.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(rd, coll_ne)

    # 12 Detailed 3D Architectural Towers & Industrial Infrastructure inside Diorama
    city_blocks = [
        ("Skyscraper_Central", (5.55, 5.65, 0.90), (0.28, 0.28, 0.78), mats["Mat_City_Building"]),
        ("Skyscraper_North",   (5.95, 6.05, 0.90), (0.24, 0.24, 0.62), mats["Mat_City_Building"]),
        ("Skyscraper_West",    (5.10, 5.95, 0.90), (0.26, 0.22, 0.54), mats["Mat_Glass_Holo"]),
        ("Plant_East",         (6.15, 5.15, 0.90), (0.34, 0.26, 0.32), mats["Mat_Corian_White"]),
        ("Plant_SouthWest",    (5.05, 5.05, 0.90), (0.30, 0.30, 0.42), mats["Mat_City_Building"]),
        ("Substation_NW",      (4.95, 6.20, 0.90), (0.22, 0.22, 0.36), mats["Mat_Corian_White"]),
        ("Substation_SE",      (6.18, 6.22, 0.90), (0.20, 0.22, 0.48), mats["Mat_Glass_Holo"]),
        ("Tower_SE_Corner",    (6.22, 5.72, 0.90), (0.18, 0.18, 0.44), mats["Mat_City_Building"]),
    ]
    for b_name, (bx, by, bz), (bw, bd, bh), b_mat in city_blocks:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, bz + bh * 0.5))
        b_obj = bpy.context.active_object
        b_obj.name = f"NE_City_{b_name}"
        b_obj.scale = (bw, bd, bh)
        b_obj.data.materials.append(b_mat)
        set_collection(b_obj, coll_ne)

    # Cylindrical Industrial Cooling Tanks / Refinery Domes inside Diorama
    for t_i, (tx, ty, tr, th) in enumerate([
        (5.22, 5.32, 0.14, 0.34),
        (5.45, 4.98, 0.12, 0.28),
        (5.90, 5.02, 0.13, 0.38),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(radius=tr, depth=th, location=(tx, ty, 0.90 + th * 0.5), vertices=20)
        tank = bpy.context.active_object
        tank.name = f"NE_City_Industrial_Tank_{t_i+1}"
        tank.data.materials.append(mats["Mat_Corian_White"])
        set_collection(tank, coll_ne)

    # Panoramic Curved Multi-Panel Video Walls along NE Outer Curved Perimeter (with Dark Bezels)
    # 1. North-West Wall Video Screen + Bezel + Console
    create_curved_arc_extrusion(
        "NE_VideoWall_UpperLeft_Bezel", 4.6, 5.8, 3.35, 3.43, 64, 119, 1.25, 2.25,
        mats["Mat_Dark_Metal"], coll_ne, steps=18, bevel=0.015
    )
    create_curved_arc_extrusion(
        "NE_VideoWall_UpperLeft", 4.6, 5.8, 3.30, 3.36, 66, 117, 1.30, 2.20,
        mats["Mat_Screen_DarkBlue"], coll_ne, steps=18, bevel=0.01
    )
    create_curved_console_with_seat(
        "NE_Operator_Desk_UpperLeft", 4.6, 5.8, 2.65, 68, 118, 0.14,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Radar_UI"], coll_ne, num_screens=2
    )

    # 2. North-East Panoramic 3-Segment Curved Video Wall + Bezel
    create_curved_arc_extrusion(
        "NE_VideoWall_Panoramic_Bezel", 5.6, 5.6, 3.67, 3.76, 4, 73, 1.25, 2.28,
        mats["Mat_Dark_Metal"], coll_ne, steps=24, bevel=0.015
    )
    create_curved_arc_extrusion(
        "NE_VideoWall_Panoramic_Main", 5.6, 5.6, 3.62, 3.68, 6, 71, 1.30, 2.23,
        mats["Mat_Screen_DarkBlue"], coll_ne, steps=24, bevel=0.01
    )
    create_curved_console_with_seat(
        "NE_Operator_Desk_Main", 5.6, 5.6, 2.95, 10, 68, 0.14,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Radar_UI"], coll_ne, num_screens=3
    )

    # 3. Bottom-Right Curved Operator Console facing Diorama near East Boulevard
    create_curved_console_with_seat(
        "NE_Operator_Desk_EastEntrance", 6.2, 5.0, 2.55, -80, -25, 0.14,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Radar_UI"], coll_ne, num_screens=3
    )

    # --------------------------------------------------------------------------
    # 7. QUADRANT SW (Bottom-Left): VISITOR LOUNGE & BARISTA BAR
    # --------------------------------------------------------------------------
    # 1. Curved C-Shaped Cream-Taupe Sectional Sofa (Upper-Left of SW at -7.35, -4.25)
    # True open C-arc (105 deg to 275 deg)!
    create_curved_arc_extrusion(
        "SW_Sofa_Plinth", -7.35, -4.25, 0.98, 1.72, 105, 275, 0.14, 0.24,
        mats["Mat_Champagne_Gold"], coll_sw, steps=24, bevel=0.01
    )
    create_curved_arc_extrusion(
        "SW_Sofa_Cushion_Base", -7.35, -4.25, 0.95, 1.75, 102, 278, 0.24, 0.54,
        mats["Mat_Leather_Cream"], coll_sw, steps=26, bevel=0.05
    )
    create_curved_arc_extrusion(
        "SW_Sofa_Backrest", -7.35, -4.25, 1.50, 1.77, 102, 278, 0.52, 0.92,
        mats["Mat_Leather_Cream"], coll_sw, steps=26, bevel=0.05
    )

    # Kidney/Oval Wooden Coffee Table + 2 Round Poufs
    bpy.ops.mesh.primitive_cylinder_add(radius=0.55, depth=0.06, location=(-6.8, -4.35, 0.44), vertices=32)
    sw_tbl = bpy.context.active_object
    sw_tbl.name = "SW_Coffee_Table_Top"
    sw_tbl.scale = (1.15, 0.68, 1.0)
    sw_tbl.rotation_euler = (0, 0, math.radians(-20))
    sw_tbl.data.materials.append(mats["Mat_Wood_Walnut"])
    set_collection(sw_tbl, coll_sw)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.20, depth=0.30, location=(-6.8, -4.35, 0.29), vertices=20)
    sw_tbl_ped = bpy.context.active_object
    sw_tbl_ped.name = "SW_Coffee_Table_Base"
    sw_tbl_ped.data.materials.append(mats["Mat_Wood_Walnut"])
    set_collection(sw_tbl_ped, coll_sw)

    for p_i, (px, py) in enumerate([(-7.15, -5.20), (-6.30, -5.15)]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.26, depth=0.28, location=(px, py, 0.28), vertices=24)
        pouf = bpy.context.active_object
        pouf.name = f"SW_Lounge_Pouf_{p_i+1}"
        pouf.data.materials.append(mats["Mat_Leather_Cream"])
        set_collection(pouf, coll_sw)

    # 2. Semi-Circular Barista Counter & Espresso Station (-7.1, -7.2)
    # Open 165-degree curved barista counter facing NE into the quadrant!
    create_curved_arc_extrusion(
        "SW_Barista_Counter_Body", -7.1, -7.2, 1.38, 1.96, -55, 115, 0.14, 1.06,
        mats["Mat_Corian_White"], coll_sw, steps=26, bevel=0.02
    )
    create_curved_arc_extrusion(
        "SW_Barista_Counter_Top", -7.1, -7.2, 1.32, 2.04, -57, 117, 1.06, 1.13,
        mats["Mat_Wood_Majlis"], coll_sw, steps=26, bevel=0.02
    )
    # Rear Espresso Counter against West Wall
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.85, -7.1, 0.62))
    esp_desk = bpy.context.active_object
    esp_desk.name = "SW_Espresso_BackCounter"
    esp_desk.scale = (0.72, 1.85, 0.96)
    esp_desk.data.materials.append(mats["Mat_Corian_White"])
    set_collection(esp_desk, coll_sw)

    # Detailed Commercial Espresso Machine on Back Counter & Pastry Podium inside Bar
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.85, -7.1, 1.32))
    esp_mach = bpy.context.active_object
    esp_mach.name = "SW_Espresso_Machine_Chrome"
    esp_mach.scale = (0.48, 0.85, 0.44)
    esp_mach.data.materials.append(mats["Mat_Chrome"])
    set_collection(esp_mach, coll_sw)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.45, depth=0.92, location=(-7.35, -7.25, 0.60), vertices=32)
    bar_isl = bpy.context.active_object
    bar_isl.name = "SW_Bar_Center_Display_Island"
    bar_isl.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(bar_isl, coll_sw)

    # 4 Sleek Bar Stools around Outer Arc of Barista Counter
    for st_i, s_ang_deg in enumerate([-32, 8, 48, 88]):
        sa = math.radians(s_ang_deg)
        sx = -7.1 + math.cos(sa) * 2.32
        sy = -7.2 + math.sin(sa) * 2.32
        create_chair(f"SW_BarStool_{st_i+1}", (sx, sy, 0.14), sa + math.pi, mats["Mat_Leather_Cream"], mats["Mat_Chrome"], coll_sw, style="stool")

    # 3. Curved Demo Pods & Dark-Taupe Visitor Benches (East/Corridor half of SW)
    create_curved_console_with_seat(
        "SW_Demo_Pod_North", -4.6, -5.2, 2.25, 50, 108, 0.14,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Radar_UI"], coll_sw, num_screens=2
    )
    create_curved_console_with_seat(
        "SW_Demo_Pod_East", -4.8, -5.8, 2.35, -35, 18, 0.14,
        mats["Mat_Corian_White"], mats["Mat_Champagne_Gold"], mats["Mat_Radar_UI"], coll_sw, num_screens=2
    )

    # 2 Dark-Taupe Curved Lounge Pods between Bar and Demo Counters (Matching Tripo3D & Render!)
    create_curved_arc_extrusion(
        "SW_Taupe_Visitor_Bench_Top", -5.2, -5.2, 1.05, 1.58, 52, 112, 0.18, 0.56,
        mats["Mat_Leather_Taupe"], coll_sw, steps=18, bevel=0.06
    )
    create_curved_arc_extrusion(
        "SW_Taupe_Visitor_Bench_Right", -5.0, -5.8, 1.15, 1.68, -42, 12, 0.18, 0.56,
        mats["Mat_Leather_Taupe"], coll_sw, steps=18, bevel=0.06
    )

    # --------------------------------------------------------------------------
    # 8. QUADRANT SE (Bottom-Right): GLASS BOARDROOM & VIP MAJLIS SUITE
    # --------------------------------------------------------------------------
    # 1. HOLLOW ENCLOSED GLASS BOARDROOM at (4.45, -6.35), rotated -28 deg
    br_cx, br_cy = 4.45, -6.35
    br_rot = math.radians(-28)
    cb, sb = math.cos(br_rot), math.sin(br_rot)

    def to_br_world(lx, ly):
        return (br_cx + lx * cb - ly * sb, br_cy + lx * sb + ly * cb)

    # Boardroom Dimensions: 3.4m wide (X), 2.75m deep (Y), Height 2.55m
    # Left wall, Back wall, Right wall, Front wall with a 1.15m doorway facing the central hub!
    br_wall_segments = [
        ("SE_BR_Wall_Back",  ( 0.0, -1.35), (3.40, 0.04)),
        ("SE_BR_Wall_Right", ( 1.68,  0.00), (0.04, 2.70)),
        ("SE_BR_Wall_Left",  (-1.68,  0.00), (0.04, 2.70)),
        ("SE_BR_Wall_FrontL",(-1.12,  1.35), (1.12, 0.04)),
        ("SE_BR_Wall_FrontR",( 1.12,  1.35), (1.12, 0.04)),
    ]
    for w_name, (lx, ly), (w_len, w_thk) in br_wall_segments:
        wx, wy = to_br_world(lx, ly)
        # Glass Panel
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx, wy, 0.14 + 1.08))
        gw = bpy.context.active_object
        gw.name = w_name
        gw.scale = (w_len, w_thk, 2.12)
        gw.rotation_euler = (0, 0, br_rot)
        gw.data.materials.append(mats["Mat_Glass_Boardroom"])
        set_collection(gw, coll_se)

        # Champagne Gold Top & Bottom Channels
        for ch_i, cz in enumerate([0.16, 2.30]):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(wx, wy, cz))
            ch = bpy.context.active_object
            ch.name = f"{w_name}_GoldChannel_{ch_i}"
            ch.scale = (w_len + 0.02, w_thk + 0.03, 0.05)
            ch.rotation_euler = (0, 0, br_rot)
            ch.data.materials.append(mats["Mat_Champagne_Gold"])
            set_collection(ch, coll_se)

    # 4 Vertical Champagne Gold Corner Mullion Posts on Boardroom
    for mp_i, (mx_l, my_l) in enumerate([(-1.68, -1.35), (1.68, -1.35), (1.68, 1.35), (-1.68, 1.35)]):
        mpx, mpy = to_br_world(mx_l, my_l)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mpx, mpy, 1.23))
        mp = bpy.context.active_object
        mp.name = f"SE_BR_Corner_Post_{mp_i+1}"
        mp.scale = (0.06, 0.06, 2.18)
        mp.rotation_euler = (0, 0, br_rot)
        mp.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(mp, coll_se)

    # Top Doorway Header Transom Beam across Glass Entrance
    hx, hy = to_br_world(0.0, 1.35)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(hx, hy, 2.30))
    hdr = bpy.context.active_object
    hdr.name = "SE_BR_Door_Gold_Header"
    hdr.scale = (1.16, 0.07, 0.05)
    hdr.rotation_euler = (0, 0, br_rot)
    hdr.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(hdr, coll_se)

    # Walnut Executive Conference Table (rounded-corner top + dual pedestal legs)
    tbl_pts = build_rounded_corner_points(
        [(-1.18, -0.50), (1.18, -0.50), (1.18, 0.50), (-1.18, 0.50)],
        0.18, closed=True, arc_steps=8
    )
    tbl_world = [to_br_world(x, y) for (x, y) in tbl_pts]
    extrude_closed_2d_slab("SE_BR_Conference_TableTop", tbl_world, 0.84, 0.90, mats["Mat_Wood_Walnut"], coll_se, bevel_top=0.015)

    for leg_x in [-0.65, 0.65]:
        lx, ly = to_br_world(leg_x, 0.0)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=0.70, location=(lx, ly, 0.49), vertices=20)
        leg = bpy.context.active_object
        leg.name = f"SE_BR_Table_Pedestal_{leg_x}"
        leg.data.materials.append(mats["Mat_Dark_Metal"])
        set_collection(leg, coll_se)

    # 6 Minimalist Beige Ergonomic Chairs around Boardroom Table (3 per side, matching Tripo3D Top View!)
    for ch_i, (cx_l, cy_l, ang_l) in enumerate([
        (-0.72, -0.78, math.pi * 0.5), (0.0, -0.78, math.pi * 0.5), (0.72, -0.78, math.pi * 0.5),
        (-0.72,  0.78, -math.pi * 0.5), (0.0,  0.78, -math.pi * 0.5), (0.72,  0.78, -math.pi * 0.5),
    ]):
        wx, wy = to_br_world(cx_l, cy_l)
        create_chair(f"SE_BR_Chair_{ch_i+1}", (wx, wy, 0.14), br_rot + ang_l, mats["Mat_Leather_Cream"], mats["Mat_Chrome"], coll_se, style="office")

    # 2. VIP MAJLIS SUITE (Outer-Right / East Wing of SE at 7.42, -4.18)
    # Warm Wood Floor Inset & Soft Rug under Majlis (flush cleanly inside curved screen)
    maj_floor_pts = arc_points(7.42, -4.18, 2.04, 0.0, 2 * math.pi, steps=40)[:-1]
    extrude_closed_2d_slab("SE_VIP_Majlis_Wood_Floor", maj_floor_pts, 0.135, 0.155, mats["Mat_Wood_Majlis"], coll_se, bevel_top=0.008)

    maj_rug_pts = arc_points(7.42, -4.18, 1.72, 0.0, 2 * math.pi, steps=36)[:-1]
    extrude_closed_2d_slab("SE_VIP_Majlis_Plush_Rug", maj_rug_pts, 0.152, 0.165, mats["Mat_Rug_Sand"], coll_se, bevel_top=0.005)

    # Grand Curved Perforated Golden Mashrabiya Screen Partition behind Majlis Sofa
    mash_arc_pts = arc_points(7.42, -4.18, 2.06, math.radians(-42), math.radians(142), steps=28)
    create_mashrabiya_curved_lattice(
        "SE_VIP_Majlis_Curved_Mashrabiya", mash_arc_pts, 0.15, 2.38, 0.07,
        mats["Mat_Mashrabiya_Gold"], coll_se, n_diag_u=26, n_diag_v=6
    )

    # Semicircular Luxury Cream Leather Majlis Sofa (True open 184-deg arc, NEVER a closed donut!)
    create_curved_arc_extrusion(
        "SE_Majlis_Sofa_Plinth", 7.42, -4.18, 1.06, 1.82, -40, 140, 0.16, 0.25,
        mats["Mat_Champagne_Gold"], coll_se, steps=28, bevel=0.01
    )
    create_curved_arc_extrusion(
        "SE_Majlis_Sofa_Seat", 7.42, -4.18, 1.04, 1.84, -40, 140, 0.25, 0.56,
        mats["Mat_Leather_Cream"], coll_se, steps=30, bevel=0.055
    )
    create_curved_arc_extrusion(
        "SE_Majlis_Sofa_Backrest", 7.42, -4.18, 1.56, 1.86, -40, 140, 0.54, 0.96,
        mats["Mat_Leather_Cream"], coll_se, steps=30, bevel=0.055
    )

    # 3 Tiered Circular Marble & Brass Majlis Coffee Tables
    for mt_i, (mx, my, mr, mh) in enumerate([
        (7.12, -4.28, 0.40, 0.34),
        (7.62, -3.78, 0.31, 0.28),
        (6.78, -3.84, 0.24, 0.24),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(radius=mr * 0.72, depth=mh - 0.04, location=(mx, my, 0.16 + (mh - 0.04) * 0.5), vertices=24)
        drum = bpy.context.active_object
        drum.name = f"SE_Majlis_TableBase_{mt_i+1}"
        drum.data.materials.append(mats["Mat_Champagne_Gold"])
        set_collection(drum, coll_se)

        bpy.ops.mesh.primitive_cylinder_add(radius=mr, depth=0.045, location=(mx, my, 0.16 + mh - 0.02), vertices=28)
        mtop = bpy.context.active_object
        mtop.name = f"SE_Majlis_TableTop_{mt_i+1}"
        mtop.data.materials.append(mats["Mat_Marble_White"])
        set_collection(mtop, coll_se)

    # Corner Conversation Nook (2 Lounge Armchairs + Side Table + Warm Glowing Floor Lamp)
    for ac_i, (ax, ay, a_rot) in enumerate([
        (7.05, -7.85, math.radians(35)),
        (8.45, -7.10, math.radians(150)),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.44, depth=0.34, location=(ax, ay, 0.33), vertices=24)
        ac_seat = bpy.context.active_object
        ac_seat.name = f"SE_Corner_Armchair_{ac_i+1}_Seat"
        ac_seat.data.materials.append(mats["Mat_Leather_Cream"])
        set_collection(ac_seat, coll_se)

        create_curved_arc_extrusion(
            f"SE_Corner_Armchair_{ac_i+1}_Back", ax, ay, 0.32, 0.46, math.degrees(a_rot) + 115, math.degrees(a_rot) + 245, 0.48, 0.85,
            mats["Mat_Leather_Cream"], coll_se, steps=14, bevel=0.03
        )

    bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=0.40, location=(7.75, -7.65, 0.36), vertices=24)
    c_tbl = bpy.context.active_object
    c_tbl.name = "SE_Corner_SideTable"
    c_tbl.data.materials.append(mats["Mat_Marble_White"])
    set_collection(c_tbl, coll_se)

    # Designer Glowing Floor Lamp near Majlis Corner (9.05, -6.15)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=0.04, location=(9.05, -6.15, 0.17), vertices=20)
    lbase = bpy.context.active_object
    lbase.name = "SE_Majlis_Lamp_Base"
    lbase.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(lbase, coll_se)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=1.35, location=(9.05, -6.15, 0.85), vertices=12)
    lpole = bpy.context.active_object
    lpole.name = "SE_Majlis_Lamp_Pole"
    lpole.data.materials.append(mats["Mat_Champagne_Gold"])
    set_collection(lpole, coll_se)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.20, depth=0.38, location=(9.05, -6.15, 1.58), vertices=24)
    lshade = bpy.context.active_object
    lshade.name = "SE_Majlis_Lamp_Shade"
    lshade.data.materials.append(mats["Mat_Warm_Lamp"])
    set_collection(lshade, coll_se)

    # Warm Accent Point Light in Majlis
    pt_data = bpy.data.lights.new("SE_Majlis_Warm_Accent_Light", type='POINT')
    pt_data.energy = 180.0
    pt_data.color = (1.0, 0.78, 0.45)
    pt_obj = bpy.data.objects.new("SE_Majlis_Warm_Accent_Light", pt_data)
    pt_obj.location = (8.75, -6.05, 1.85)
    coll_lights.objects.link(pt_obj)

    # --------------------------------------------------------------------------
    # 9. CAMERAS (MATCHING BOTH INPUT RENDER & TRIPO3D VIEWPORT ANGLES)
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
    add_aimed_camera("Cam_04_SE_Majlis_Side", (21.5, -14.5, 9.2), (2.0, -2.0, 1.4), lens=40)
    scene.camera = cam_main

    # --------------------------------------------------------------------------
    # 10. STUDIO DAYLIGHT WORLD & LIGHTS (BALANCED HIGH-CONTRAST EXPOSURE)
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
    blend_path = os.path.join(out_dir, "tripo_stand_v3.blend")
    glb_path   = os.path.join(out_dir, "tripo_stand_v3.glb")
    obj_path   = os.path.join(out_dir, "tripo_stand_v3.obj")

    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"--> Saved Blender scene: {blend_path}")

    bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', export_materials='EXPORT', use_selection=False)
    print(f"--> Exported GLB: {glb_path}")

    bpy.ops.wm.obj_export(filepath=obj_path)
    print(f"--> Exported OBJ: {obj_path}")


if __name__ == "__main__":
    create_tripo_matched_stand()
