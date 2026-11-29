import bpy
import bmesh
import math
import os

def create_exact_option4_stand():
    # -------------------------------------------------------------------------
    # 0. Clean Existing Scene
    # -------------------------------------------------------------------------
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'METERS'

    # -------------------------------------------------------------------------
    # 1. Collections Hierarchy
    # -------------------------------------------------------------------------
    def get_or_create_collection(name, parent=None):
        if name in bpy.data.collections:
            coll = bpy.data.collections[name]
        else:
            coll = bpy.data.collections.new(name)
            if parent:
                parent.children.link(coll)
            else:
                scene.collection.children.link(coll)
        return coll

    coll_platform = get_or_create_collection("00_Platform_Flooring")
    coll_beacon   = get_or_create_collection("01_Central_Tower_Halos")
    coll_quad_nw  = get_or_create_collection("02_Quadrant_NW_IT_Security")
    coll_quad_ne  = get_or_create_collection("03_Quadrant_NE_OT_Security")
    coll_quad_sw  = get_or_create_collection("04_Quadrant_SW_Visitor_Lounge")
    coll_quad_se  = get_or_create_collection("05_Quadrant_SE_Executive_Haven")
    coll_lights   = get_or_create_collection("06_Lights_and_Cameras")

    def set_coll(obj, collection):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        collection.objects.link(obj)

    # -------------------------------------------------------------------------
    # 2. Materials Setup
    # -------------------------------------------------------------------------
    materials = {}

    def make_material(name, base_color=(0.8,0.8,0.8,1.0), roughness=0.2, metallic=0.0, transmission=0.0, emission_color=None, emission_strength=1.0):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs['Base Color'].default_value = base_color
            bsdf.inputs['Roughness'].default_value = roughness
            bsdf.inputs['Metallic'].default_value = metallic
            if 'Transmission Weight' in bsdf.inputs:
                bsdf.inputs['Transmission Weight'].default_value = transmission
            elif 'Transmission' in bsdf.inputs:
                bsdf.inputs['Transmission'].default_value = transmission
            
            if emission_color:
                if 'Emission Color' in bsdf.inputs:
                    bsdf.inputs['Emission Color'].default_value = emission_color
                    bsdf.inputs['Emission Strength'].default_value = emission_strength
                elif 'Emission' in bsdf.inputs:
                    bsdf.inputs['Emission'].default_value = emission_color
                    if 'Emission Strength' in bsdf.inputs:
                        bsdf.inputs['Emission Strength'].default_value = emission_strength
        materials[name] = mat
        return mat

    # Accurate Material Palette matching the Image
    make_material("Mat_Surround_Concrete", base_color=(0.68, 0.69, 0.70, 1.0), roughness=0.85)
    make_material("Mat_Floor_White_Resin", base_color=(0.95, 0.95, 0.96, 1.0), roughness=0.15, metallic=0.02)
    make_material("Mat_Floor_Black_Obsidian", base_color=(0.03, 0.035, 0.04, 1.0), roughness=0.07, metallic=0.25)
    make_material("Mat_Corian_White", base_color=(0.96, 0.96, 0.97, 1.0), roughness=0.18, metallic=0.0)
    make_material("Mat_Champagne_Gold_Trim", base_color=(0.88, 0.74, 0.52, 1.0), roughness=0.22, metallic=0.95)
    make_material("Mat_Mashrabiya_Gold", base_color=(0.90, 0.76, 0.48, 1.0), roughness=0.24, metallic=0.92)
    make_material("Mat_Glass_Clear", base_color=(0.92, 0.97, 0.98, 1.0), roughness=0.02, transmission=0.96)
    make_material("Mat_Leather_Cream", base_color=(0.92, 0.88, 0.82, 1.0), roughness=0.55)
    make_material("Mat_Wood_Boardroom", base_color=(0.35, 0.22, 0.14, 1.0), roughness=0.35)
    make_material("Mat_Wood_Floor_Majlis", base_color=(0.42, 0.26, 0.16, 1.0), roughness=0.4)
    make_material("Mat_Dark_Metal", base_color=(0.10, 0.11, 0.12, 1.0), roughness=0.25, metallic=0.85)
    make_material("Mat_Silver_Chrome", base_color=(0.94, 0.94, 0.95, 1.0), roughness=0.08, metallic=0.98)
    make_material("Mat_Marble_White", base_color=(0.92, 0.93, 0.94, 1.0), roughness=0.12)

    # Emissive Neon / Digital Display Materials
    make_material("Mat_Neon_Cyan", base_color=(0.0, 0.88, 1.0, 1.0), emission_color=(0.0, 0.92, 1.0, 1.0), emission_strength=9.0)
    make_material("Mat_Neon_Turquoise", base_color=(0.0, 0.95, 0.82, 1.0), emission_color=(0.0, 0.95, 0.82, 1.0), emission_strength=7.0)
    make_material("Mat_Cylinder_Waterfall", base_color=(0.0, 0.65, 0.95, 1.0), emission_color=(0.0, 0.7, 1.0, 1.0), emission_strength=5.5)
    make_material("Mat_Screen_UI_Cyan", base_color=(0.0, 0.8, 0.95, 1.0), emission_color=(0.0, 0.82, 0.98, 1.0), emission_strength=4.5)
    make_material("Mat_Screen_UI_Blue", base_color=(0.05, 0.45, 0.88, 1.0), emission_color=(0.05, 0.5, 0.92, 1.0), emission_strength=4.0)
    make_material("Mat_Diorama_Green", base_color=(0.18, 0.62, 0.32, 1.0), roughness=0.6)

    # -------------------------------------------------------------------------
    # 3. Surrounding Expo Floor & Stand Platform
    # -------------------------------------------------------------------------
    # Outer surrounding floor (30m x 30m grey concrete)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, -0.01))
    surround = bpy.context.active_object
    surround.name = "Expo_Hall_Concrete_Floor"
    surround.scale = (32.0, 32.0, 0.02)
    surround.data.materials.append(materials["Mat_Surround_Concrete"])
    set_coll(surround, coll_platform)

    # 20m x 20m Main Stand Deck (0.1m raised platform)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.05))
    main_deck = bpy.context.active_object
    main_deck.name = "Stand_Main_Deck_20x20m"
    main_deck.scale = (20.0, 20.0, 0.1)
    main_deck.data.materials.append(materials["Mat_Floor_White_Resin"])
    set_coll(main_deck, coll_platform)

    # Stand Perimeter Cyan Glow Base Trim
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.015))
    base_glow = bpy.context.active_object
    base_glow.name = "Stand_Perimeter_Cyan_Trim"
    base_glow.scale = (20.12, 20.12, 0.03)
    base_glow.data.materials.append(materials["Mat_Neon_Cyan"])
    set_coll(base_glow, coll_platform)

    # -------------------------------------------------------------------------
    # 4. Cross-Axis Boulevard & Concentric Floor Rings
    # -------------------------------------------------------------------------
    # Black Obsidian Cruciform Walkways
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.101))
    ns_walk = bpy.context.active_object
    ns_walk.name = "Boulevard_North_South_Obsidian"
    ns_walk.scale = (3.4, 20.0, 0.005)
    ns_walk.data.materials.append(materials["Mat_Floor_Black_Obsidian"])
    set_coll(ns_walk, coll_platform)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.101))
    ew_walk = bpy.context.active_object
    ew_walk.name = "Boulevard_East_West_Obsidian"
    ew_walk.scale = (20.0, 3.4, 0.005)
    ew_walk.data.materials.append(materials["Mat_Floor_Black_Obsidian"])
    set_coll(ew_walk, coll_platform)

    # Central Circular Obsidian Plaza (Diameter 6.8m, radius 3.4m)
    bpy.ops.mesh.primitive_cylinder_add(radius=3.4, depth=0.008, location=(0, 0, 0.103), vertices=64)
    atrium_circle = bpy.context.active_object
    atrium_circle.name = "Central_Atrium_Obsidian_Circle"
    atrium_circle.data.materials.append(materials["Mat_Floor_Black_Obsidian"])
    set_coll(atrium_circle, coll_platform)

    # 8 Concentric Cyan Glowing Floor Rings in Atrium
    ring_radii = [2.05, 2.25, 2.45, 2.65, 2.85, 3.05, 3.25, 3.42]
    for idx, r in enumerate(ring_radii):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.014, location=(0, 0, 0.106), major_segments=64)
        c_ring = bpy.context.active_object
        c_ring.name = f"Atrium_Concentric_Cyan_Ring_{idx+1}"
        c_ring.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(c_ring, coll_platform)

    # Dual Cyan Glowing Floor Lines Running Down Each of the 4 Boulevards
    # North Boulevard Lines
    for offset_x in [-0.85, 0.85]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(offset_x, 6.2, 0.106))
        c_line = bpy.context.active_object
        c_line.name = f"North_Boulevard_Neon_{offset_x}"
        c_line.scale = (0.04, 7.6, 0.006)
        c_line.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(c_line, coll_platform)

    # South Boulevard Lines
    for offset_x in [-0.85, 0.85]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(offset_x, -6.2, 0.106))
        c_line = bpy.context.active_object
        c_line.name = f"South_Boulevard_Neon_{offset_x}"
        c_line.scale = (0.04, 7.6, 0.006)
        c_line.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(c_line, coll_platform)

    # East Boulevard Lines
    for offset_y in [-0.85, 0.85]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(6.2, offset_y, 0.106))
        c_line = bpy.context.active_object
        c_line.name = f"East_Boulevard_Neon_{offset_y}"
        c_line.scale = (7.6, 0.04, 0.006)
        c_line.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(c_line, coll_platform)

    # West Boulevard Lines
    for offset_y in [-0.85, 0.85]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.2, offset_y, 0.106))
        c_line = bpy.context.active_object
        c_line.name = f"West_Boulevard_Neon_{offset_y}"
        c_line.scale = (7.6, 0.04, 0.006)
        c_line.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(c_line, coll_platform)

    # -------------------------------------------------------------------------
    # 5. Central 360° Cylindrical LED Tower & Suspended 4-Tier Halos
    # -------------------------------------------------------------------------
    # Tower Plinth Collar (Champagne Gold / Dark Obsidian)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.85, depth=0.35, location=(0, 0, 0.275), vertices=64)
    tower_plinth = bpy.context.active_object
    tower_plinth.name = "Center_Tower_Base_Plinth"
    tower_plinth.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(tower_plinth, coll_beacon)

    # Exterior 360° Cylindrical LED Screen (R=1.75m, H=4.8m)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.75, depth=4.8, location=(0, 0, 2.85), vertices=64)
    cyl_screen = bpy.context.active_object
    cyl_screen.name = "Central_360_Cylindrical_LED_Waterfall"
    cyl_screen.data.materials.append(materials["Mat_Cylinder_Waterfall"])
    set_coll(cyl_screen, coll_beacon)

    # Interior Hollow Black Cavity (visible from above as in the image)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.55, depth=4.82, location=(0, 0, 2.85), vertices=48)
    cyl_cavity = bpy.context.active_object
    cyl_cavity.name = "Center_Tower_Hollow_Black_Cavity"
    cyl_cavity.data.materials.append(materials["Mat_Floor_Black_Obsidian"])
    set_coll(cyl_cavity, coll_beacon)

    # Gold Top Lip Collar
    bpy.ops.mesh.primitive_torus_add(major_radius=1.75, minor_radius=0.08, location=(0, 0, 5.25), major_segments=64)
    top_rim = bpy.context.active_object
    top_rim.name = "Center_Tower_Top_Gold_Collar"
    top_rim.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(top_rim, coll_beacon)

    # 4 Floating Concentric Rings/Halos directly above the cylinder
    halo_tiers = [
        (2.1, 5.75, 0.035),
        (2.55, 5.75, 0.035),
        (3.0, 5.75, 0.035),
        (3.45, 5.75, 0.035)
    ]
    for idx, (rad, hz, thick) in enumerate(halo_tiers):
        bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=thick, location=(0, 0, hz), major_segments=64)
        halo_ring = bpy.context.active_object
        halo_ring.name = f"Floating_Halo_Ring_{idx+1}"
        halo_ring.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(halo_ring, coll_beacon)

    # Vertical Suspension Rigging Wires (thin cables extending up into the ceiling)
    for idx, angle_deg in enumerate([45, 135, 225, 315]):
        ang = math.radians(angle_deg)
        wx = math.cos(ang) * 2.75
        wy = math.sin(ang) * 2.75
        bpy.ops.mesh.primitive_cylinder_add(radius=0.01, depth=3.5, location=(wx, wy, 7.3), vertices=12)
        wire = bpy.context.active_object
        wire.name = f"Ceiling_Suspension_Cable_{idx+1}"
        wire.data.materials.append(materials["Mat_Dark_Metal"])
        set_coll(wire, coll_beacon)

    # -------------------------------------------------------------------------
    # 6. Detailed Quadrant Pavilion Enclosure Walls (Matching Reference Geometry)
    # -------------------------------------------------------------------------
    def create_curved_enclosure_wall(name, center_xy, arc_start, arc_end, radius_outer, wall_h=2.8, wall_thick=0.35, coll=None):
        """Creates a smooth curved architectural wall with a gold coping rim and cyan LED strip"""
        mesh = bpy.data.meshes.new(f"{name}_Mesh")
        obj = bpy.data.objects.new(name, mesh)
        set_coll(obj, coll)

        steps = 28
        verts = []
        faces = []

        # Generate outer and inner cylindrical arc vertices
        for i in range(steps + 1):
            t = arc_start + (arc_end - arc_start) * (i / steps)
            # Outer point
            ox = center_xy[0] + math.cos(t) * radius_outer
            oy = center_xy[1] + math.sin(t) * radius_outer
            # Inner point
            ix = center_xy[0] + math.cos(t) * (radius_outer - wall_thick)
            iy = center_xy[1] + math.sin(t) * (radius_outer - wall_thick)

            # 4 vertices per step: bottom-outer, bottom-inner, top-outer, top-inner
            verts.append((ox, oy, 0.1))
            verts.append((ix, iy, 0.1))
            verts.append((ox, oy, 0.1 + wall_h))
            verts.append((ix, iy, 0.1 + wall_h))

        # Build quad faces
        for i in range(steps):
            b0 = i * 4
            b1 = (i + 1) * 4
            # Outer face (0, 2, 6, 4)
            faces.append((b0, b0 + 2, b1 + 2, b1))
            # Inner face (1, 5, 7, 3)
            faces.append((b0 + 1, b1 + 1, b1 + 3, b0 + 3))
            # Top face (2, 3, 7, 6)
            faces.append((b0 + 2, b0 + 3, b1 + 3, b1 + 2))
            # Bottom face
            faces.append((b0, b1, b1 + 1, b0 + 1))

        # End caps
        faces.append((0, 1, 3, 2))
        last_b = steps * 4
        faces.append((last_b, last_b + 2, last_b + 3, last_b + 1))

        mesh.from_pydata(verts, [], faces)
        mesh.update()

        # Smooth shading
        for p in mesh.polygons:
            p.use_smooth = True

        obj.data.materials.append(materials["Mat_Corian_White"])

        # Top Gold Coping Rim
        mesh_gold = bpy.data.meshes.new(f"{name}_GoldLip_Mesh")
        obj_gold = bpy.data.objects.new(f"{name}_GoldLip", mesh_gold)
        set_coll(obj_gold, coll)

        g_verts = []
        g_faces = []
        lip_h = 0.14
        for i in range(steps + 1):
            t = arc_start + (arc_end - arc_start) * (i / steps)
            ox = center_xy[0] + math.cos(t) * (radius_outer + 0.02)
            oy = center_xy[1] + math.sin(t) * (radius_outer + 0.02)
            ix = center_xy[0] + math.cos(t) * (radius_outer - wall_thick - 0.02)
            iy = center_xy[1] + math.sin(t) * (radius_outer - wall_thick - 0.02)
            z_bot = 0.1 + wall_h
            z_top = z_bot + lip_h

            g_verts.extend([(ox, oy, z_bot), (ix, iy, z_bot), (ox, oy, z_top), (ix, iy, z_top)])

        for i in range(steps):
            b0 = i * 4
            b1 = (i + 1) * 4
            g_faces.append((b0, b0 + 2, b1 + 2, b1))
            g_faces.append((b0 + 1, b1 + 1, b1 + 3, b0 + 3))
            g_faces.append((b0 + 2, b0 + 3, b1 + 3, b1 + 2))
            g_faces.append((b0, b1, b1 + 1, b0 + 1))
        g_faces.append((0, 1, 3, 2))
        last_b = steps * 4
        g_faces.append((last_b, last_b + 2, last_b + 3, last_b + 1))

        mesh_gold.from_pydata(g_verts, [], g_faces)
        mesh_gold.update()
        obj_gold.data.materials.append(materials["Mat_Champagne_Gold_Trim"])

        # Recessed Cyan LED Under-Lip Strip
        mesh_neon = bpy.data.meshes.new(f"{name}_NeonStrip_Mesh")
        obj_neon = bpy.data.objects.new(f"{name}_NeonStrip", mesh_neon)
        set_coll(obj_neon, coll)

        n_verts = []
        n_faces = []
        neon_h = 0.04
        for i in range(steps + 1):
            t = arc_start + (arc_end - arc_start) * (i / steps)
            ix0 = center_xy[0] + math.cos(t) * (radius_outer - wall_thick + 0.01)
            iy0 = center_xy[1] + math.sin(t) * (radius_outer - wall_thick + 0.01)
            ix1 = center_xy[0] + math.cos(t) * (radius_outer - wall_thick - 0.03)
            iy1 = center_xy[1] + math.sin(t) * (radius_outer - wall_thick - 0.03)
            z_bot = 0.1 + wall_h - 0.08
            z_top = z_bot + neon_h
            n_verts.extend([(ix0, iy0, z_bot), (ix1, iy1, z_bot), (ix0, iy0, z_top), (ix1, iy1, z_top)])

        for i in range(steps):
            b0 = i * 4
            b1 = (i + 1) * 4
            n_faces.append((b0, b0 + 2, b1 + 2, b1))
            n_faces.append((b0 + 1, b1 + 1, b1 + 3, b0 + 3))
            n_faces.append((b0 + 2, b0 + 3, b1 + 3, b1 + 2))
            n_faces.append((b0, b1, b1 + 1, b0 + 1))
        n_faces.append((0, 1, 3, 2))
        last_b = steps * 4
        n_faces.append((last_b, last_b + 2, last_b + 3, last_b + 1))

        mesh_neon.from_pydata(n_verts, [], n_faces)
        mesh_neon.update()
        obj_neon.data.materials.append(materials["Mat_Neon_Cyan"])

        return obj

    # Build the 4 Quadrant Outer Curved Shells
    # NW Shell (Top-Left): Arc from 0 to pi/2 centered around (-2.5, 2.5), radius ~7.2m
    create_curved_enclosure_wall("NW_Curved_Wall", (-2.0, 2.0), math.radians(2), math.radians(88), 7.6, wall_h=2.8, coll=coll_quad_nw)
    # NE Shell (Top-Right): Arc from pi/2 to pi centered around (2.0, 2.0)
    create_curved_enclosure_wall("NE_Curved_Wall", (2.0, 2.0), math.radians(92), math.radians(178), 7.6, wall_h=2.8, coll=coll_quad_ne)
    # SW Shell (Bottom-Left): Arc from -pi/2 to 0 centered around (-2.0, -2.0)
    create_curved_enclosure_wall("SW_Curved_Wall", (-2.0, -2.0), math.radians(182), math.radians(268), 7.6, wall_h=2.8, coll=coll_quad_sw)
    # SE Shell (Bottom-Right): Outer wall along the South/East
    create_curved_enclosure_wall("SE_Curved_Wall", (2.0, -2.0), math.radians(272), math.radians(358), 7.6, wall_h=2.8, coll=coll_quad_se)

    # -------------------------------------------------------------------------
    # 7. QUADRANT NW (Top-Left): IT Security Hub Assets
    # -------------------------------------------------------------------------
    # 1. CENTERPIECE: Organic Slanted Multi-Touch Cyber Table at (-5.6, 5.6)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-5.6, 5.6, 0.48))
    table_pedestal = bpy.context.active_object
    table_pedestal.name = "NW_TouchTable_Pedestal_White"
    table_pedestal.scale = (2.2, 1.25, 0.76)
    table_pedestal.rotation_euler = (0, 0, math.radians(-35))
    table_pedestal.data.materials.append(materials["Mat_Corian_White"])
    set_coll(table_pedestal, coll_quad_nw)

    # Glowing Circular Cyber Radar Screen on Table Surface
    bpy.ops.mesh.primitive_cylinder_add(radius=0.55, depth=0.03, location=(-5.6, 5.6, 0.88), vertices=48)
    table_scr = bpy.context.active_object
    table_scr.name = "NW_TouchTable_Screen_Display"
    table_scr.scale = (1.45, 0.85, 1.0)
    table_scr.rotation_euler = (0, 0, math.radians(-35))
    table_scr.data.materials.append(materials["Mat_Screen_UI_Cyan"])
    set_coll(table_scr, coll_quad_nw)

    # 2. Wall-Mounted Display Screens (Left Glass, Center Panoramic, Right Glass)
    # Center Wide Screen on NW Wall
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-5.6, 8.8, 1.85))
    nw_scr_mid = bpy.context.active_object
    nw_scr_mid.name = "NW_Wall_Panoramic_Screen_Center"
    nw_scr_mid.scale = (2.4, 0.06, 1.15)
    nw_scr_mid.rotation_euler = (0, 0, math.radians(5))
    nw_scr_mid.data.materials.append(materials["Mat_Screen_UI_Cyan"])
    set_coll(nw_scr_mid, coll_quad_nw)

    # Left Angled Glass Display
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.2, 7.5, 1.8))
    nw_scr_left = bpy.context.active_object
    nw_scr_left.name = "NW_Glass_Display_Left"
    nw_scr_left.scale = (1.6, 0.05, 1.1)
    nw_scr_left.rotation_euler = (0, 0, math.radians(35))
    nw_scr_left.data.materials.append(materials["Mat_Glass_Clear"])
    set_coll(nw_scr_left, coll_quad_nw)

    # Right Angled Glass Display
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-3.2, 8.4, 1.8))
    nw_scr_right = bpy.context.active_object
    nw_scr_right.name = "NW_Glass_Display_Right"
    nw_scr_right.scale = (1.5, 0.05, 1.1)
    nw_scr_right.rotation_euler = (0, 0, math.radians(-25))
    nw_scr_right.data.materials.append(materials["Mat_Glass_Clear"])
    set_coll(nw_scr_right, coll_quad_nw)

    # 3. Two Curved Demo Workstation Desks (Top-Right & Bottom-Left of NW Quad)
    # Desk 1: Top-Right near North Boulevard
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(-3.2, 4.2, 0.55), vertices=32)
    nw_desk1 = bpy.context.active_object
    nw_desk1.name = "NW_Demo_Desk_Upper"
    nw_desk1.scale = (0.55, 1.4, 1.0)
    nw_desk1.rotation_euler = (0, 0, math.radians(40))
    nw_desk1.data.materials.append(materials["Mat_Corian_White"])
    set_coll(nw_desk1, coll_quad_nw)

    # Desk 2: Bottom-Left near West Boulevard
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(-8.2, 4.0, 0.55), vertices=32)
    nw_desk2 = bpy.context.active_object
    nw_desk2.name = "NW_Demo_Desk_Lower"
    nw_desk2.scale = (0.55, 1.4, 1.0)
    nw_desk2.rotation_euler = (0, 0, math.radians(-30))
    nw_desk2.data.materials.append(materials["Mat_Corian_White"])
    set_coll(nw_desk2, coll_quad_nw)

    # Laptops/Monitors on NW Desks
    for d_idx, pos in enumerate([(-3.2, 4.2, 1.1), (-8.2, 4.0, 1.1)]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=pos)
        lap = bpy.context.active_object
        lap.name = f"NW_Desk_Device_{d_idx+1}"
        lap.scale = (0.45, 0.3, 0.15)
        lap.data.materials.append(materials["Mat_Dark_Metal"])
        set_coll(lap, coll_quad_nw)

    # -------------------------------------------------------------------------
    # 8. QUADRANT NE (Top-Right): OT Security Hub Assets
    # -------------------------------------------------------------------------
    # 1. CENTERPIECE: Critical Infrastructure & Smart City Diorama
    # Circular Floor Collar (Turquoise / Gold Base)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.9, depth=0.12, location=(5.8, 5.8, 0.16), vertices=48)
    ne_dio_base = bpy.context.active_object
    ne_dio_base.name = "NE_Diorama_Circular_Collar"
    ne_dio_base.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(ne_dio_base, coll_quad_ne)

    # Main Square White Pedestal (2.2m x 2.2m x 0.75m H)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.8, 5.8, 0.55))
    ne_plinth = bpy.context.active_object
    ne_plinth.name = "NE_Diorama_Square_Plinth"
    ne_plinth.scale = (2.2, 2.2, 0.7)
    ne_plinth.data.materials.append(materials["Mat_Corian_White"])
    set_coll(ne_plinth, coll_quad_ne)

    # Turquoise Glowing Base Inset
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.8, 5.8, 0.88))
    ne_bed_glow = bpy.context.active_object
    ne_bed_glow.name = "NE_Diorama_Turquoise_Glow_Bed"
    ne_bed_glow.scale = (2.05, 2.05, 0.05)
    ne_bed_glow.data.materials.append(materials["Mat_Neon_Turquoise"])
    set_coll(ne_bed_glow, coll_quad_ne)

    # Green Diorama Landscape Surface
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.8, 5.8, 0.92))
    ne_landscape = bpy.context.active_object
    ne_landscape.name = "NE_Diorama_Landscape_Green"
    ne_landscape.scale = (2.0, 2.0, 0.04)
    ne_landscape.data.materials.append(materials["Mat_Diorama_Green"])
    set_coll(ne_landscape, coll_quad_ne)

    # 3D Micro-Skyscrapers & Industrial Turbines inside Diorama
    micro_towers = [
        ((5.4, 5.4, 1.25), (0.28, 0.28, 0.6)),
        ((5.9, 5.3, 1.45), (0.32, 0.32, 0.95)),
        ((6.3, 5.5, 1.2), (0.26, 0.26, 0.5)),
        ((5.5, 6.2, 1.35), (0.34, 0.34, 0.75)),
        ((6.2, 6.2, 1.3), (0.3, 0.3, 0.7))
    ]
    for b_idx, (tpos, tsc) in enumerate(micro_towers):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=tpos)
        tower_m = bpy.context.active_object
        tower_m.name = f"NE_Diorama_Tower_{b_idx+1}"
        tower_m.scale = tsc
        tower_m.data.materials.append(materials["Mat_Glass_Clear"])
        set_coll(tower_m, coll_quad_ne)

    # 2. Two Panoramic Ultra-Wide Curved Video Walls on NE Curved Wall
    # Left Panoramic Video Wall
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.2, 8.4, 1.95))
    ne_wall1 = bpy.context.active_object
    ne_wall1.name = "NE_VideoWall_Curved_Left"
    ne_wall1.scale = (2.0, 0.06, 1.05)
    ne_wall1.rotation_euler = (0, 0, math.radians(20))
    ne_wall1.data.materials.append(materials["Mat_Screen_UI_Blue"])
    set_coll(ne_wall1, coll_quad_ne)

    # Right Panoramic Video Wall
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(7.8, 7.0, 1.95))
    ne_wall2 = bpy.context.active_object
    ne_wall2.name = "NE_VideoWall_Curved_Right"
    ne_wall2.scale = (2.6, 0.06, 1.05)
    ne_wall2.rotation_euler = (0, 0, math.radians(-35))
    ne_wall2.data.materials.append(materials["Mat_Screen_UI_Cyan"])
    set_coll(ne_wall2, coll_quad_ne)

    # 3. Two Curved Operator Consoles in NE Quad
    # Top Operator Console
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(4.0, 8.0, 0.55), vertices=32)
    ne_op1 = bpy.context.active_object
    ne_op1.name = "NE_Operator_Desk_Upper"
    ne_op1.scale = (0.55, 1.5, 1.0)
    ne_op1.rotation_euler = (0, 0, math.radians(-30))
    ne_op1.data.materials.append(materials["Mat_Corian_White"])
    set_coll(ne_op1, coll_quad_ne)

    # Bottom Curved Operator Console with Triple Monitor Array
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(8.0, 3.8, 0.55), vertices=32)
    ne_op2 = bpy.context.active_object
    ne_op2.name = "NE_Operator_Desk_Triple_Monitor"
    ne_op2.scale = (0.55, 1.6, 1.0)
    ne_op2.rotation_euler = (0, 0, math.radians(-65))
    ne_op2.data.materials.append(materials["Mat_Corian_White"])
    set_coll(ne_op2, coll_quad_ne)

    # Triple Curved Screens on Console 2
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(8.0, 3.8, 1.25))
    ne_triple_scr = bpy.context.active_object
    ne_triple_scr.name = "NE_Triple_Monitor_Array"
    ne_triple_scr.scale = (0.05, 1.8, 0.45)
    ne_triple_scr.rotation_euler = (0, 0, math.radians(-65))
    ne_triple_scr.data.materials.append(materials["Mat_Screen_UI_Cyan"])
    set_coll(ne_triple_scr, coll_quad_ne)

    # -------------------------------------------------------------------------
    # 9. QUADRANT SW (Bottom-Left): Visitor Lounge & Barista Bar
    # -------------------------------------------------------------------------
    # 1. Curved C-Shaped Lounge Sofa (Upper Area of SW Quad, around -7.4, -3.8)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.8, minor_radius=0.48, location=(-7.4, -3.8, 0.36), major_segments=32)
    sw_sofa = bpy.context.active_object
    sw_sofa.name = "SW_Lounge_C_Shaped_Sofa"
    sw_sofa.scale = (1.2, 0.85, 0.8)
    sw_sofa.data.materials.append(materials["Mat_Leather_Cream"])
    set_coll(sw_sofa, coll_quad_sw)

    # Accent Throw Pillows
    for p_i, p_off in enumerate([-0.6, 0.0, 0.6]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-7.8, -3.8 + p_off, 0.65))
        pillow = bpy.context.active_object
        pillow.name = f"SW_Sofa_Pillow_{p_i+1}"
        pillow.scale = (0.25, 0.25, 0.15)
        pillow.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
        set_coll(pillow, coll_quad_sw)

    # Kidney-Shaped Wooden Coffee Table
    bpy.ops.mesh.primitive_cylinder_add(radius=0.6, depth=0.32, location=(-6.8, -3.8, 0.26), vertices=32)
    sw_c_table = bpy.context.active_object
    sw_c_table.name = "SW_Lounge_Coffee_Table"
    sw_c_table.scale = (1.2, 0.7, 1.0)
    sw_c_table.data.materials.append(materials["Mat_Wood_Boardroom"])
    set_coll(sw_c_table, coll_quad_sw)

    # Two Round Poufs/Ottomans
    for pouf_i, pouf_pos in enumerate([(-7.6, -4.8, 0.24), (-7.0, -4.8, 0.24)]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=0.3, location=pouf_pos, vertices=24)
        pouf = bpy.context.active_object
        pouf.name = f"SW_Lounge_Pouf_{pouf_i+1}"
        pouf.data.materials.append(materials["Mat_Leather_Cream"])
        set_coll(pouf, coll_quad_sw)

    # 2. Semi-Circular Barista Bar Counter (Bottom-Left at -7.0, -7.2)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.8, minor_radius=0.48, location=(-7.0, -7.2, 0.55), major_segments=32)
    bar_main = bpy.context.active_object
    bar_main.name = "SW_Barista_Curved_Counter"
    bar_main.rotation_euler = (0, 0, math.radians(45))
    bar_main.data.materials.append(materials["Mat_Corian_White"])
    set_coll(bar_main, coll_quad_sw)

    # Commercial Chrome Espresso Machine & Grinder
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.3, -7.2, 1.25))
    espresso_m = bpy.context.active_object
    espresso_m.name = "SW_Espresso_Machine_Chrome"
    espresso_m.scale = (0.7, 0.45, 0.4)
    espresso_m.data.materials.append(materials["Mat_Silver_Chrome"])
    set_coll(espresso_m, coll_quad_sw)

    # Circular Bar Display Island Plinth
    bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=0.88, location=(-7.2, -7.2, 0.54), vertices=32)
    bar_plinth = bpy.context.active_object
    bar_plinth.name = "SW_Bar_Display_Podium"
    bar_plinth.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(bar_plinth, coll_quad_sw)

    # 4 Modern Bar Stools with Leather Tops
    for s_i, s_ang in enumerate([-25, 5, 35, 65]):
        rad_ang = math.radians(s_ang)
        sx = -7.0 + math.cos(rad_ang) * 2.35
        sy = -7.2 + math.sin(rad_ang) * 2.35
        bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.75, location=(sx, sy, 0.475), vertices=16)
        stool = bpy.context.active_object
        stool.name = f"SW_Bar_Stool_{s_i+1}"
        stool.data.materials.append(materials["Mat_Leather_Cream"])
        set_coll(stool, coll_quad_sw)

    # 3. Two Curved Demonstration Pods in SW Quad (Center and Right)
    # Demo Pod C1 (Top-Center of SW Quad)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(-4.2, -3.4, 0.55), vertices=32)
    pod_c1 = bpy.context.active_object
    pod_c1.name = "SW_Demo_Pod_C1"
    pod_c1.scale = (0.55, 1.4, 1.0)
    pod_c1.rotation_euler = (0, 0, math.radians(20))
    pod_c1.data.materials.append(materials["Mat_Corian_White"])
    set_coll(pod_c1, coll_quad_sw)

    # Demo Pod C2 (Right-Center of SW Quad near South Boulevard)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(-4.8, -6.0, 0.55), vertices=32)
    pod_c2 = bpy.context.active_object
    pod_c2.name = "SW_Demo_Pod_C2"
    pod_c2.scale = (0.55, 1.3, 1.0)
    pod_c2.rotation_euler = (0, 0, math.radians(10))
    pod_c2.data.materials.append(materials["Mat_Corian_White"])
    set_coll(pod_c2, coll_quad_sw)

    # Central Island Bench in SW Quad
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-4.6, -4.8, 0.45))
    island_bench = bpy.context.active_object
    island_bench.name = "SW_Central_Island_Bench"
    island_bench.scale = (1.4, 0.6, 0.75)
    island_bench.rotation_euler = (0, 0, math.radians(-30))
    island_bench.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(island_bench, coll_quad_sw)

    # -------------------------------------------------------------------------
    # 10. QUADRANT SE (Bottom-Right): Executive Haven (Boardroom & VIP Majlis)
    # -------------------------------------------------------------------------
    # 1. ENCLOSED GLASS BOARDROOM (Triangular/Trapezoidal Angle at +4.6, -7.0)
    # Ultra-clear Low-Iron Glass Enclosure Walls
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.6, -7.0, 1.5))
    br_glass_box = bpy.context.active_object
    br_glass_box.name = "SE_Boardroom_Glass_Walls"
    br_glass_box.scale = (3.4, 2.7, 2.6)
    br_glass_box.rotation_euler = (0, 0, math.radians(-32))
    br_glass_box.data.materials.append(materials["Mat_Glass_Clear"])
    set_coll(br_glass_box, coll_quad_se)

    # Champagne Gold Structural Top Edge Framing
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.6, -7.0, 2.82))
    br_gold_frame = bpy.context.active_object
    br_gold_frame.name = "SE_Boardroom_Gold_Frame_Trim"
    br_gold_frame.scale = (3.44, 2.74, 0.08)
    br_gold_frame.rotation_euler = (0, 0, math.radians(-32))
    br_gold_frame.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(br_gold_frame, coll_quad_se)

    # Executive Conference Table (Rich Walnut Teak Wood)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.6, -7.0, 0.45))
    br_table_obj = bpy.context.active_object
    br_table_obj.name = "SE_Boardroom_Walnut_Table"
    br_table_obj.scale = (2.4, 0.95, 0.75)
    br_table_obj.rotation_euler = (0, 0, math.radians(-32))
    br_table_obj.data.materials.append(materials["Mat_Wood_Boardroom"])
    set_coll(br_table_obj, coll_quad_se)

    # 8 Executive Chairs with Chrome Star Bases around Table
    chair_locs = [
        (-0.75, -0.62), (0.0, -0.62), (0.75, -0.62),
        (-0.75, 0.62), (0.0, 0.62), (0.75, 0.62),
        (-1.25, 0.0), (1.25, 0.0)
    ]
    br_rot = math.radians(-32)
    for c_i, (cx, cy) in enumerate(chair_locs):
        rx = cx * math.cos(br_rot) - cy * math.sin(br_rot) + 4.6
        ry = cx * math.sin(br_rot) + cy * math.cos(br_rot) - 7.0
        # Chair Seat
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, ry, 0.5))
        chair_seat = bpy.context.active_object
        chair_seat.name = f"SE_Boardroom_Chair_{c_i+1}"
        chair_seat.scale = (0.36, 0.36, 0.8)
        chair_seat.rotation_euler = (0, 0, br_rot)
        chair_seat.data.materials.append(materials["Mat_Leather_Cream"])
        set_coll(chair_seat, coll_quad_se)

    # 2. THE VIP MAJLIS SUITE (Outer Curved Section of SE Quad)
    # Warm Wood/Carpet Floor Inset under Majlis
    bpy.ops.mesh.primitive_cylinder_add(radius=2.6, depth=0.008, location=(7.8, -3.8, 0.104), vertices=32)
    majlis_floor = bpy.context.active_object
    majlis_floor.name = "SE_VIP_Majlis_Floor_Wood"
    majlis_floor.data.materials.append(materials["Mat_Wood_Floor_Majlis"])
    set_coll(majlis_floor, coll_quad_se)

    # Magnificent Curved Golden Mashrabiya Lattice Screen (18 vertical perforated brass fins)
    m_cx, m_cy = 7.8, -3.8
    m_rad = 2.85
    for m_i in range(18):
        m_ang = math.radians(5 + m_i * 9)
        fx = m_cx + math.cos(m_ang) * m_rad
        fy = m_cy + math.sin(m_ang) * m_rad
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(fx, fy, 1.55))
        fin_obj = bpy.context.active_object
        fin_obj.name = f"SE_Mashrabiya_Fin_{m_i+1}"
        fin_obj.scale = (0.05, 0.16, 2.9)
        fin_obj.rotation_euler = (0, 0, m_ang + math.pi/2)
        fin_obj.data.materials.append(materials["Mat_Mashrabiya_Gold"])
        set_coll(fin_obj, coll_quad_se)

    # Semicircular Luxury Cream Leather Majlis Sofa
    bpy.ops.mesh.primitive_torus_add(major_radius=2.2, minor_radius=0.58, location=(7.8, -3.8, 0.46), major_segments=36)
    maj_sofa = bpy.context.active_object
    maj_sofa.name = "SE_VIP_Majlis_Curved_Sofa"
    maj_sofa.scale = (1.0, 1.0, 0.8)
    maj_sofa.rotation_euler = (0, 0, math.radians(25))
    maj_sofa.data.materials.append(materials["Mat_Leather_Cream"])
    set_coll(maj_sofa, coll_quad_se)

    # 3 Tiered Circular Marble & Brass Majlis Coffee Tables
    table_coords = [(7.4, -4.2, 0.45, 0.32), (8.1, -3.5, 0.35, 0.26), (7.0, -3.4, 0.28, 0.22)]
    for t_i, (tx, ty, tr, th) in enumerate(table_coords):
        bpy.ops.mesh.primitive_cylinder_add(radius=tr, depth=th, location=(tx, ty, th/2 + 0.1), vertices=32)
        m_tbl = bpy.context.active_object
        m_tbl.name = f"SE_VIP_Majlis_Table_{t_i+1}"
        m_tbl.data.materials.append(materials["Mat_Marble_White"])
        set_coll(m_tbl, coll_quad_se)

    # Warm Designer Floor Lamp in Majlis Corner
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=1.6, location=(9.2, -6.5, 0.9), vertices=16)
    lamp_pole = bpy.context.active_object
    lamp_pole.name = "SE_VIP_Majlis_Floor_Lamp_Base"
    lamp_pole.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(lamp_pole, coll_quad_se)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(9.2, -6.5, 1.75))
    lamp_bulb = bpy.context.active_object
    lamp_bulb.name = "SE_VIP_Majlis_Floor_Lamp_Glow"
    lamp_bulb.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(lamp_bulb, coll_quad_se)

    # -------------------------------------------------------------------------
    # 11. Studio Camera & Lighting (Exact Match to Image Perspective)
    # -------------------------------------------------------------------------
    # Camera matching exact axonometric bird's eye view
    cam_data = bpy.data.cameras.new("Cam_Axonometric_HighAngle")
    cam_data.lens = 42
    cam_obj = bpy.data.objects.new("Cam_Axonometric_HighAngle", cam_data)
    cam_obj.location = (20.5, -20.5, 21.0)
    cam_obj.rotation_euler = (math.radians(52.5), 0, math.radians(45.0))
    coll_lights.objects.link(cam_obj)
    scene.camera = cam_obj

    # Key Sunlight from Upper Right / Front
    sun_data = bpy.data.lights.new(name="Key_Studio_Sun", type='SUN')
    sun_data.energy = 5.5
    sun_data.color = (0.98, 0.98, 1.0)
    sun_obj = bpy.data.objects.new("Key_Studio_Sun", sun_data)
    sun_obj.location = (18.0, -18.0, 28.0)
    sun_obj.rotation_euler = (math.radians(45), math.radians(18), math.radians(48))
    coll_lights.objects.link(sun_obj)

    # Soft Fill Sky Light
    fill_data = bpy.data.lights.new(name="Fill_Sky_Light", type='SUN')
    fill_data.energy = 2.2
    fill_data.color = (0.94, 0.96, 1.0)
    fill_obj = bpy.data.objects.new("Fill_Sky_Light", fill_data)
    fill_obj.location = (-18.0, 18.0, 22.0)
    fill_obj.rotation_euler = (math.radians(-35), math.radians(-15), math.radians(-135))
    coll_lights.objects.link(fill_obj)

    # -------------------------------------------------------------------------
    # 12. Save .blend & Export GLB / OBJ
    # -------------------------------------------------------------------------
    out_dir = r"C:\Users\KetanChandekar\Downloads\github"
    blend_path = os.path.join(out_dir, "option4_central_atrium_stand.blend")
    glb_path   = os.path.join(out_dir, "option4_central_atrium_stand.glb")
    obj_path   = os.path.join(out_dir, "option4_central_atrium_stand.obj")

    # Save Native Blender File
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"--> Saved Blender file: {blend_path}")

    # Export GLB (glTF 2.0 Binary)
    try:
        bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', export_materials='EXPORT', use_selection=False)
        print(f"--> Exported GLB: {glb_path}")
    except Exception as e:
        print(f"GLTF Export note: {e}")

    # Export OBJ
    try:
        bpy.ops.wm.obj_export(filepath=obj_path)
        print(f"--> Exported OBJ: {obj_path}")
    except Exception as e:
        print(f"OBJ Export note: {e}")

if __name__ == "__main__":
    create_exact_option4_stand()
