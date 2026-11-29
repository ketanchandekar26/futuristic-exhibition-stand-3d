import bpy
import bmesh
import math
import os

def create_detailed_option4_stand():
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
    # 2. Materials Library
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

    # Surface Materials
    make_material("Mat_Floor_White_Resin", base_color=(0.95, 0.95, 0.96, 1.0), roughness=0.15, metallic=0.0)
    make_material("Mat_Floor_Black_Obsidian", base_color=(0.04, 0.05, 0.06, 1.0), roughness=0.08, metallic=0.2)
    make_material("Mat_Corian_White", base_color=(0.96, 0.96, 0.97, 1.0), roughness=0.18, metallic=0.0)
    make_material("Mat_Champagne_Gold_Trim", base_color=(0.88, 0.74, 0.52, 1.0), roughness=0.22, metallic=0.92)
    make_material("Mat_Mashrabiya_Gold", base_color=(0.90, 0.76, 0.50, 1.0), roughness=0.25, metallic=0.90)
    make_material("Mat_Glass_Clear", base_color=(0.95, 0.98, 1.0, 1.0), roughness=0.02, transmission=0.95)
    make_material("Mat_Glass_Frosted", base_color=(0.92, 0.96, 0.98, 1.0), roughness=0.35, transmission=0.75)
    make_material("Mat_Leather_Cream", base_color=(0.90, 0.86, 0.80, 1.0), roughness=0.6)
    make_material("Mat_Wood_Table", base_color=(0.32, 0.20, 0.12, 1.0), roughness=0.35)
    make_material("Mat_Dark_Metal", base_color=(0.12, 0.13, 0.15, 1.0), roughness=0.25, metallic=0.85)
    make_material("Mat_Silver_Chrome", base_color=(0.92, 0.92, 0.92, 1.0), roughness=0.1, metallic=0.95)

    # Glowing Emissive Materials
    make_material("Mat_Neon_Cyan", base_color=(0.0, 0.85, 1.0, 1.0), emission_color=(0.0, 0.9, 1.0, 1.0), emission_strength=8.0)
    make_material("Mat_Neon_Teal", base_color=(0.0, 0.95, 0.8, 1.0), emission_color=(0.0, 0.95, 0.8, 1.0), emission_strength=6.0)
    make_material("Mat_Cylinder_Waterfall", base_color=(0.0, 0.65, 0.95, 1.0), emission_color=(0.0, 0.7, 1.0, 1.0), emission_strength=4.5)
    make_material("Mat_Screen_UI_Blue", base_color=(0.05, 0.5, 0.9, 1.0), emission_color=(0.05, 0.55, 0.95, 1.0), emission_strength=3.5)
    make_material("Mat_Screen_UI_Cyan", base_color=(0.0, 0.75, 0.9, 1.0), emission_color=(0.0, 0.8, 0.95, 1.0), emission_strength=4.0)
    make_material("Mat_Model_Greenery", base_color=(0.15, 0.65, 0.35, 1.0), roughness=0.5)

    # -------------------------------------------------------------------------
    # 3. Base Platform & Cross-Axis Flooring
    # -------------------------------------------------------------------------
    # 20m x 20m Raised Base Deck
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.05))
    base_deck = bpy.context.active_object
    base_deck.name = "Base_Deck_20x20m"
    base_deck.scale = (20.0, 20.0, 0.1)
    base_deck.data.materials.append(materials["Mat_Floor_White_Resin"])
    set_coll(base_deck, coll_platform)

    # Perimeter dark beveled trim
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.025))
    rim = bpy.context.active_object
    rim.name = "Base_Deck_Perimeter_Trim"
    rim.scale = (20.25, 20.25, 0.05)
    rim.data.materials.append(materials["Mat_Dark_Metal"])
    set_coll(rim, coll_platform)

    # Cross-Axis Boulevard (Black Obsidian Surface)
    # North-South Corridor (width 3.4m, length 20m)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.101))
    ns_corridor = bpy.context.active_object
    ns_corridor.name = "Corridor_North_South_Black"
    ns_corridor.scale = (3.4, 20.0, 0.005)
    ns_corridor.data.materials.append(materials["Mat_Floor_Black_Obsidian"])
    set_coll(ns_corridor, coll_platform)

    # East-West Corridor (width 20m, length 3.4m)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.101))
    ew_corridor = bpy.context.active_object
    ew_corridor.name = "Corridor_East_West_Black"
    ew_corridor.scale = (20.0, 3.4, 0.005)
    ew_corridor.data.materials.append(materials["Mat_Floor_Black_Obsidian"])
    set_coll(ew_corridor, coll_platform)

    # Central Atrium Circular Floor Inset (diameter 6.4m, radius 3.2m)
    bpy.ops.mesh.primitive_cylinder_add(radius=3.2, depth=0.008, location=(0, 0, 0.103), vertices=64)
    atrium_circle = bpy.context.active_object
    atrium_circle.name = "Atrium_Center_Black_Circle"
    atrium_circle.data.materials.append(materials["Mat_Floor_Black_Obsidian"])
    set_coll(atrium_circle, coll_platform)

    # Concentric Glowing Floor Rings (Cyan Neon in Atrium)
    ring_radii = [2.2, 2.5, 2.8, 3.1]
    for idx, r in enumerate(ring_radii):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.02, location=(0, 0, 0.106), major_segments=64)
        ring_obj = bpy.context.active_object
        ring_obj.name = f"Floor_Concentric_Neon_Ring_{idx+1}"
        ring_obj.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(ring_obj, coll_platform)

    # Linear Cyan Glowing Floor Tracks along Boulevards
    # Dual parallel strips along each of the 4 corridors
    corridor_lines = [
        # North corridor dual lines
        ((-0.8, 6.2, 0.106), (0.04, 7.6, 0.005)),
        ((0.8, 6.2, 0.106), (0.04, 7.6, 0.005)),
        # South corridor dual lines
        ((-0.8, -6.2, 0.106), (0.04, 7.6, 0.005)),
        ((0.8, -6.2, 0.106), (0.04, 7.6, 0.005)),
        # East corridor dual lines
        ((6.2, -0.8, 0.106), (7.6, 0.04, 0.005)),
        ((6.2, 0.8, 0.106), (7.6, 0.04, 0.005)),
        # West corridor dual lines
        ((-6.2, -0.8, 0.106), (7.6, 0.04, 0.005)),
        ((-6.2, 0.8, 0.106), (7.6, 0.04, 0.005))
    ]
    for idx, (pos, sc) in enumerate(corridor_lines):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=pos)
        c_line = bpy.context.active_object
        c_line.name = f"Floor_Boulevard_Neon_Line_{idx+1}"
        c_line.scale = sc
        c_line.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(c_line, coll_platform)

    # -------------------------------------------------------------------------
    # 4. Central Cylindrical LED Tower & Suspended Concentric Halo Canopy
    # -------------------------------------------------------------------------
    # Base Pedestal / Plinth (Champagne Gold / Dark Obsidian collar)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.85, depth=0.35, location=(0, 0, 0.275), vertices=64)
    tower_base = bpy.context.active_object
    tower_base.name = "Center_Tower_Base_Collar"
    tower_base.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(tower_base, coll_beacon)

    # Cylindrical LED Screen Column (Hollow Interior like the image)
    # Outer LED Screen (R=1.75m, Height=4.8m, Z from 0.45m to 5.25m)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.75, depth=4.8, location=(0, 0, 2.85), vertices=64)
    cyl_screen = bpy.context.active_object
    cyl_screen.name = "Central_360_Cylindrical_LED_Waterfall"
    cyl_screen.data.materials.append(materials["Mat_Cylinder_Waterfall"])
    set_coll(cyl_screen, coll_beacon)

    # Inner Core (Dark Hollow interior cavity)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.55, depth=4.82, location=(0, 0, 2.85), vertices=48)
    cyl_inner = bpy.context.active_object
    cyl_inner.name = "Center_Tower_Dark_Inner_Core"
    cyl_inner.data.materials.append(materials["Mat_Floor_Black_Obsidian"])
    set_coll(cyl_inner, coll_beacon)

    # Top Trim Ring
    bpy.ops.mesh.primitive_torus_add(major_radius=1.75, minor_radius=0.08, location=(0, 0, 5.25), major_segments=64)
    top_collar = bpy.context.active_object
    top_collar.name = "Center_Tower_Top_Collar"
    top_collar.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(top_collar, coll_beacon)

    # Floating Overhead Concentric Neon Halos (4 tiers hovering directly above the cylinder)
    halo_specs = [
        (2.1, 5.75, 0.04),
        (2.55, 5.75, 0.04),
        (3.0, 5.75, 0.04),
        (3.45, 5.75, 0.04)
    ]
    for idx, (rad, hz, thick) in enumerate(halo_specs):
        bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=thick, location=(0, 0, hz), major_segments=64)
        halo_ring = bpy.context.active_object
        halo_ring.name = f"Floating_Concentric_Halo_{idx+1}"
        halo_ring.data.materials.append(materials["Mat_Neon_Cyan"])
        set_coll(halo_ring, coll_beacon)

    # Vertical Suspension Rigging Wires (thin cables extending to ceiling Z=8.5m)
    wire_angles = [math.radians(a) for a in [45, 135, 225, 315]]
    for idx, ang in enumerate(wire_angles):
        wx = math.cos(ang) * 2.75
        wy = math.sin(ang) * 2.75
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=3.2, location=(wx, wy, 7.1), vertices=12)
        wire = bpy.context.active_object
        wire.name = f"Suspension_Cable_{idx+1}"
        wire.data.materials.append(materials["Mat_Dark_Metal"])
        set_coll(wire, coll_beacon)

    # -------------------------------------------------------------------------
    # 5. Helper: Procedural Curved Pavilion Outer Enclosure Wall
    # -------------------------------------------------------------------------
    def build_pavilion_outer_wall(name, center_corner, rot_z, coll, has_south_cutout=False):
        # Create an L-shaped curved architectural enclosure wall
        # center_corner: location of the outer corner e.g. (-9.5, 9.5)
        bm = bmesh.new()
        
        # Wall profile dimensions
        wall_h = 2.8
        wall_thick = 0.28
        gold_lip_h = 0.12
        neon_lip_h = 0.04

        # Generate a curved L-arc profile
        # Segment 1: Outer arc
        arc_radius = 2.4
        steps = 10
        pts_outer = []
        for s in range(steps + 1):
            theta = (math.pi / 2.0) * (s / steps)
            x = arc_radius * (1.0 - math.cos(theta))
            y = arc_radius * (1.0 - math.sin(theta))
            pts_outer.append((x, y))

        # Main wall mesh object
        mesh_wall = bpy.data.meshes.new(f"{name}_Mesh")
        obj_wall = bpy.data.objects.new(name, mesh_wall)
        set_coll(obj_wall, coll)

        # Build clean curved extruded wall
        # We can create using Blender primitives for exact geometry:
        # A curved corner segment + two straight wall segments
        # Let's create an elegant modular container object
        return obj_wall

    # -------------------------------------------------------------------------
    # 6. QUADRANT NW (Top-Left): IT Security Hub
    # -------------------------------------------------------------------------
    # Outer Curved Architectural Enclosure Wall (White with Gold Top Lip & Cyan Glow)
    # Main White Shell Wall
    bpy.ops.mesh.primitive_cylinder_add(radius=7.5, depth=2.8, location=(-9.8, 9.8, 1.5), vertices=32)
    shell_nw = bpy.context.active_object
    shell_nw.name = "NW_Pavilion_Outer_Wall_White"
    shell_nw.scale = (1.0, 1.0, 1.0)
    shell_nw.data.materials.append(materials["Mat_Corian_White"])
    set_coll(shell_nw, coll_quad_nw)

    # Gold Coping Lip on Top Rim
    bpy.ops.mesh.primitive_cylinder_add(radius=7.52, depth=0.14, location=(-9.8, 9.8, 2.92), vertices=32)
    shell_nw_gold = bpy.context.active_object
    shell_nw_gold.name = "NW_Pavilion_Top_Gold_Lip"
    shell_nw_gold.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(shell_nw_gold, coll_quad_nw)

    # Recessed Cyan LED Under-Glow Strip
    bpy.ops.mesh.primitive_cylinder_add(radius=7.48, depth=0.04, location=(-9.8, 9.8, 2.82), vertices=32)
    shell_nw_neon = bpy.context.active_object
    shell_nw_neon.name = "NW_Pavilion_Recessed_Neon_Strip"
    shell_nw_neon.data.materials.append(materials["Mat_Neon_Cyan"])
    set_coll(shell_nw_neon, coll_quad_nw)

    # 3 Large Transparent Floating OLED Display Screens (mounted on the curve)
    oled_specs_nw = [
        ((-7.5, 7.8, 1.8), (1.6, 0.04, 1.0), math.radians(20)),
        ((-5.4, 8.5, 1.8), (1.8, 0.04, 1.0), math.radians(5)),
        ((-3.4, 8.0, 1.8), (1.5, 0.04, 1.0), math.radians(-15))
    ]
    for idx, (opos, osc, orot) in enumerate(oled_specs_nw):
        # Glass Panel
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=opos)
        oled_p = bpy.context.active_object
        oled_p.name = f"NW_OLED_Screen_Panel_{idx+1}"
        oled_p.scale = osc
        oled_p.rotation_euler = (0, 0, orot)
        oled_p.data.materials.append(materials["Mat_Glass_Clear"])
        set_coll(oled_p, coll_quad_nw)

        # Emissive UI Graphics Layer inside glass
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(opos[0], opos[1], opos[2]))
        oled_ui = bpy.context.active_object
        oled_ui.name = f"NW_OLED_UI_Layer_{idx+1}"
        oled_ui.scale = (osc[0] * 0.95, osc[1] * 0.5, osc[2] * 0.9)
        oled_ui.rotation_euler = (0, 0, orot)
        oled_ui.data.materials.append(materials["Mat_Screen_UI_Cyan"])
        set_coll(oled_ui, coll_quad_nw)

        # Sleek Floor Support Struts
        bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=1.4, location=(opos[0], opos[1], 0.8), vertices=12)
        oled_strut = bpy.context.active_object
        oled_strut.name = f"NW_OLED_Floor_Strut_{idx+1}"
        oled_strut.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
        set_coll(oled_strut, coll_quad_nw)

    # CENTERPIECE: Futuristic Ergonomic Multi-Touch Cyber Table
    # Sculpted Organic Console at (-5.6, 5.6)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-5.6, 5.6, 0.5))
    touch_body = bpy.context.active_object
    touch_body.name = "NW_Interactive_TouchTable_Body"
    touch_body.scale = (2.2, 1.3, 0.8)
    touch_body.rotation_euler = (0, 0, math.radians(-35))
    touch_body.data.materials.append(materials["Mat_Corian_White"])
    set_coll(touch_body, coll_quad_nw)

    # Angled 4K Touch Screen Surface (Cyan circular radar UI)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.65, depth=0.04, location=(-5.6, 5.6, 0.92), vertices=32)
    touch_screen = bpy.context.active_object
    touch_screen.name = "NW_TouchTable_Interactive_Display"
    touch_screen.scale = (1.4, 0.85, 1.0)
    touch_screen.rotation_euler = (0, 0, math.radians(-35))
    touch_screen.data.materials.append(materials["Mat_Screen_UI_Cyan"])
    set_coll(touch_screen, coll_quad_nw)

    # Two Curved Demo Desks in Quadrant NW
    # Demo Pod A1 (Inner curve near boulevard)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(-3.8, 3.8, 0.55), vertices=32)
    desk_a1 = bpy.context.active_object
    desk_a1.name = "NW_Demo_Desk_A1"
    desk_a1.scale = (0.7, 1.4, 1.0)
    desk_a1.rotation_euler = (0, 0, math.radians(45))
    desk_a1.data.materials.append(materials["Mat_Corian_White"])
    set_coll(desk_a1, coll_quad_nw)

    # Demo Pod A2 (Outer perimeter)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(-7.8, 3.8, 0.55), vertices=32)
    desk_a2 = bpy.context.active_object
    desk_a2.name = "NW_Demo_Desk_A2"
    desk_a2.scale = (0.6, 1.4, 1.0)
    desk_a2.rotation_euler = (0, 0, math.radians(-25))
    desk_a2.data.materials.append(materials["Mat_Corian_White"])
    set_coll(desk_a2, coll_quad_nw)

    # Displays on Demo Desks
    for d_idx, d_pos in enumerate([(-3.8, 3.8, 1.25), (-7.8, 3.8, 1.25)]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=d_pos)
        m_disp = bpy.context.active_object
        m_disp.name = f"NW_Desk_Monitor_{d_idx+1}"
        m_disp.scale = (0.05, 0.85, 0.45)
        m_disp.data.materials.append(materials["Mat_Screen_UI_Blue"])
        set_coll(m_disp, coll_quad_nw)

    # -------------------------------------------------------------------------
    # 7. QUADRANT NE (Top-Right): OT Security Hub
    # -------------------------------------------------------------------------
    # Outer Curved Architectural Enclosure Wall (White with Gold Top & Cyan Glow)
    bpy.ops.mesh.primitive_cylinder_add(radius=7.5, depth=2.8, location=(9.8, 9.8, 1.5), vertices=32)
    shell_ne = bpy.context.active_object
    shell_ne.name = "NE_Pavilion_Outer_Wall_White"
    shell_ne.data.materials.append(materials["Mat_Corian_White"])
    set_coll(shell_ne, coll_quad_ne)

    bpy.ops.mesh.primitive_cylinder_add(radius=7.52, depth=0.14, location=(9.8, 9.8, 2.92), vertices=32)
    shell_ne_gold = bpy.context.active_object
    shell_ne_gold.name = "NE_Pavilion_Top_Gold_Lip"
    shell_ne_gold.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(shell_ne_gold, coll_quad_ne)

    bpy.ops.mesh.primitive_cylinder_add(radius=7.48, depth=0.04, location=(9.8, 9.8, 2.82), vertices=32)
    shell_ne_neon = bpy.context.active_object
    shell_ne_neon.name = "NE_Pavilion_Recessed_Neon_Strip"
    shell_ne_neon.data.materials.append(materials["Mat_Neon_Cyan"])
    set_coll(shell_ne_neon, coll_quad_ne)

    # Panoramic Curved Ultra-Wide Video Ribbon Screens along NE Wall
    ne_screens = [
        ((4.2, 8.2, 1.9), (1.8, 0.05, 0.9), math.radians(25)),
        ((6.8, 8.5, 1.9), (2.0, 0.05, 0.9), math.radians(5)),
        ((8.4, 6.8, 1.9), (1.8, 0.05, 0.9), math.radians(-45))
    ]
    for idx, (spos, ssc, srot) in enumerate(ne_screens):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=spos)
        v_scr = bpy.context.active_object
        v_scr.name = f"NE_VideoWall_Curved_Screen_{idx+1}"
        v_scr.scale = ssc
        v_scr.rotation_euler = (0, 0, srot)
        v_scr.data.materials.append(materials["Mat_Screen_UI_Cyan"])
        set_coll(v_scr, coll_quad_ne)

    # CENTERPIECE: Critical Infrastructure & Smart City Diorama Plinth
    # Elevated White Circular Base Collar
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.18, location=(5.8, 5.8, 0.19), vertices=48)
    dio_collar = bpy.context.active_object
    dio_collar.name = "NE_Diorama_Base_Collar"
    dio_collar.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(dio_collar, coll_quad_ne)

    # Square Main Plinth (2.2m x 2.2m x 0.75m H)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.8, 5.8, 0.55))
    dio_plinth = bpy.context.active_object
    dio_plinth.name = "NE_Diorama_Square_Plinth"
    dio_plinth.scale = (2.2, 2.2, 0.7)
    dio_plinth.data.materials.append(materials["Mat_Corian_White"])
    set_coll(dio_plinth, coll_quad_ne)

    # Turquoise Illuminated Model Bed
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.8, 5.8, 0.92))
    dio_bed = bpy.context.active_object
    dio_bed.name = "NE_Diorama_Illuminated_Bed"
    dio_bed.scale = (2.0, 2.0, 0.06)
    dio_bed.data.materials.append(materials["Mat_Model_Greenery"])
    set_coll(dio_bed, coll_quad_ne)

    # 3D Micro-Towers / Industrial Turbines inside Diorama
    micro_buildings = [
        ((5.3, 5.3, 1.2), (0.28, 0.28, 0.55)),
        ((5.8, 5.2, 1.35), (0.32, 0.32, 0.8)),
        ((6.3, 5.4, 1.15), (0.25, 0.25, 0.45)),
        ((5.4, 6.2, 1.25), (0.35, 0.35, 0.65)),
        ((6.2, 6.2, 1.3), (0.3, 0.3, 0.75))
    ]
    for b_idx, (bpos, bsc) in enumerate(micro_buildings):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=bpos)
        b_obj = bpy.context.active_object
        b_obj.name = f"NE_Diorama_Tower_{b_idx+1}"
        b_obj.scale = bsc
        b_obj.data.materials.append(materials["Mat_Glass_Clear"])
        set_coll(b_obj, coll_quad_ne)

    # Curved Control Desks / Operator Consoles in NE Quadrant
    # Inner curved console
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(4.2, 7.8, 0.55), vertices=32)
    c_desk1 = bpy.context.active_object
    c_desk1.name = "NE_Operator_Console_1"
    c_desk1.scale = (0.6, 1.5, 1.0)
    c_desk1.rotation_euler = (0, 0, math.radians(-30))
    c_desk1.data.materials.append(materials["Mat_Corian_White"])
    set_coll(c_desk1, coll_quad_ne)

    # Outer curved console (near East boulevard)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(7.8, 3.8, 0.55), vertices=32)
    c_desk2 = bpy.context.active_object
    c_desk2.name = "NE_Operator_Console_2"
    c_desk2.scale = (0.6, 1.6, 1.0)
    c_desk2.rotation_euler = (0, 0, math.radians(-65))
    c_desk2.data.materials.append(materials["Mat_Corian_White"])
    set_coll(c_desk2, coll_quad_ne)

    # -------------------------------------------------------------------------
    # 8. QUADRANT SW (Bottom-Left): Visitor Lounge & Barista Bar
    # -------------------------------------------------------------------------
    # Outer Curved Architectural Enclosure Wall with Entrance Cutouts
    bpy.ops.mesh.primitive_cylinder_add(radius=7.5, depth=2.8, location=(-9.8, -9.8, 1.5), vertices=32)
    shell_sw = bpy.context.active_object
    shell_sw.name = "SW_Pavilion_Outer_Wall_White"
    shell_sw.data.materials.append(materials["Mat_Corian_White"])
    set_coll(shell_sw, coll_quad_sw)

    bpy.ops.mesh.primitive_cylinder_add(radius=7.52, depth=0.14, location=(-9.8, -9.8, 2.92), vertices=32)
    shell_sw_gold = bpy.context.active_object
    shell_sw_gold.name = "SW_Pavilion_Top_Gold_Lip"
    shell_sw_gold.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(shell_sw_gold, coll_quad_sw)

    bpy.ops.mesh.primitive_cylinder_add(radius=7.48, depth=0.04, location=(-9.8, -9.8, 2.82), vertices=32)
    shell_sw_neon = bpy.context.active_object
    shell_sw_neon.name = "SW_Pavilion_Recessed_Neon_Strip"
    shell_sw_neon.data.materials.append(materials["Mat_Neon_Cyan"])
    set_coll(shell_sw_neon, coll_quad_sw)

    # Curved Modular Lounge Sofa (Upper-Left corner of SW Quad)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.8, minor_radius=0.45, location=(-7.6, -3.8, 0.35), major_segments=32)
    lounge_sofa = bpy.context.active_object
    lounge_sofa.name = "SW_Lounge_Curved_Sofa"
    lounge_sofa.scale = (1.2, 0.8, 0.8)
    lounge_sofa.data.materials.append(materials["Mat_Leather_Cream"])
    set_coll(lounge_sofa, coll_quad_sw)

    # Lounge Coffee Tables (Low circular marble & wood)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.55, depth=0.32, location=(-7.2, -3.8, 0.26), vertices=32)
    lounge_tbl = bpy.context.active_object
    lounge_tbl.name = "SW_Lounge_Coffee_Table"
    lounge_tbl.data.materials.append(materials["Mat_Floor_White_Resin"])
    set_coll(lounge_tbl, coll_quad_sw)

    # Semi-Circular Barista Bar Counter (Bottom-Left corner at -6.8, -7.2)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.8, minor_radius=0.5, location=(-6.8, -7.2, 0.55), major_segments=32)
    bar_counter = bpy.context.active_object
    bar_counter.name = "SW_Barista_Curved_Counter"
    bar_counter.scale = (1.0, 1.0, 1.0)
    bar_counter.rotation_euler = (0, 0, math.radians(45))
    bar_counter.data.materials.append(materials["Mat_Corian_White"])
    set_coll(bar_counter, coll_quad_sw)

    # Commercial Espresso Machine Model
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.2, -7.2, 1.25))
    espresso = bpy.context.active_object
    espresso.name = "SW_Barista_Espresso_Machine"
    espresso.scale = (0.7, 0.45, 0.4)
    espresso.data.materials.append(materials["Mat_Silver_Chrome"])
    set_coll(espresso, coll_quad_sw)

    # Small Circular Display Island Pod in front of Bar
    bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=0.9, location=(-7.2, -7.2, 0.55), vertices=32)
    bar_pod = bpy.context.active_object
    bar_pod.name = "SW_Bar_Island_Pod"
    bar_pod.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(bar_pod, coll_quad_sw)

    # 4 Bar Stools along the Barista Counter
    for b_i, b_ang in enumerate([-20, 10, 40, 70]):
        ang_rad = math.radians(b_ang)
        bx = -6.8 + math.cos(ang_rad) * 2.3
        by = -7.2 + math.sin(ang_rad) * 2.3
        bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.75, location=(bx, by, 0.475), vertices=16)
        b_stool = bpy.context.active_object
        b_stool.name = f"SW_Bar_Stool_{b_i+1}"
        b_stool.data.materials.append(materials["Mat_Leather_Cream"])
        set_coll(b_stool, coll_quad_sw)

    # Two Curved Demo Pods in SW Quadrant
    # Demo Pod C1
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(-4.0, -3.4, 0.55), vertices=32)
    demo_c1 = bpy.context.active_object
    demo_c1.name = "SW_Demo_Pod_C1"
    demo_c1.scale = (0.6, 1.4, 1.0)
    demo_c1.rotation_euler = (0, 0, math.radians(15))
    demo_c1.data.materials.append(materials["Mat_Corian_White"])
    set_coll(demo_c1, coll_quad_sw)

    # Demo Pod C2
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.95, location=(-4.8, -5.8, 0.55), vertices=32)
    demo_c2 = bpy.context.active_object
    demo_c2.name = "SW_Demo_Pod_C2"
    demo_c2.scale = (0.6, 1.3, 1.0)
    demo_c2.rotation_euler = (0, 0, math.radians(10))
    demo_c2.data.materials.append(materials["Mat_Corian_White"])
    set_coll(demo_c2, coll_quad_sw)

    # -------------------------------------------------------------------------
    # 9. QUADRANT SE (Bottom-Right): Executive Haven (Boardroom & VIP Majlis)
    # -------------------------------------------------------------------------
    # Outer Curved Architectural Enclosure Wall with Gold Lip
    bpy.ops.mesh.primitive_cylinder_add(radius=7.5, depth=2.8, location=(9.8, -9.8, 1.5), vertices=32)
    shell_se = bpy.context.active_object
    shell_se.name = "SE_Pavilion_Outer_Wall_White"
    shell_se.data.materials.append(materials["Mat_Corian_White"])
    set_coll(shell_se, coll_quad_se)

    bpy.ops.mesh.primitive_cylinder_add(radius=7.52, depth=0.14, location=(9.8, -9.8, 2.92), vertices=32)
    shell_se_gold = bpy.context.active_object
    shell_se_gold.name = "SE_Pavilion_Top_Gold_Lip"
    shell_se_gold.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(shell_se_gold, coll_quad_se)

    # PART 1: THE ENCLOSED GLASS BOARDROOM (Inner quadrant at +4.6, -7.0)
    # Glass Walls forming the angled boardroom
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.6, -7.0, 1.5))
    br_glass = bpy.context.active_object
    br_glass.name = "SE_Boardroom_Acoustic_Glass_Box"
    br_glass.scale = (3.4, 2.8, 2.6)
    br_glass.rotation_euler = (0, 0, math.radians(-32))
    br_glass.data.materials.append(materials["Mat_Glass_Clear"])
    set_coll(br_glass, coll_quad_se)

    # Boardroom Gold Frame Trim
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.6, -7.0, 2.82))
    br_trim = bpy.context.active_object
    br_trim.name = "SE_Boardroom_Roof_Trim_Gold"
    br_trim.scale = (3.45, 2.85, 0.08)
    br_trim.rotation_euler = (0, 0, math.radians(-32))
    br_trim.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
    set_coll(br_trim, coll_quad_se)

    # Executive Conference Table for 8-10 Pax (Wood Finish)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.6, -7.0, 0.45))
    br_table = bpy.context.active_object
    br_table.name = "SE_Boardroom_Conference_Table"
    br_table.scale = (2.4, 0.95, 0.75)
    br_table.rotation_euler = (0, 0, math.radians(-32))
    br_table.data.materials.append(materials["Mat_Wood_Table"])
    set_coll(br_table, coll_quad_se)

    # 8 Executive Chairs around the table
    # Chair offsets relative to table center
    chair_offsets = [
        (-0.8, -0.65), (0.0, -0.65), (0.8, -0.65),
        (-0.8, 0.65), (0.0, 0.65), (0.8, 0.65),
        (-1.3, 0.0), (1.3, 0.0)
    ]
    rot_table = math.radians(-32)
    for c_i, (cx, cy) in enumerate(chair_offsets):
        # Rotate coordinates
        rx = cx * math.cos(rot_table) - cy * math.sin(rot_table) + 4.6
        ry = cx * math.sin(rot_table) + cy * math.cos(rot_table) - 7.0
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, ry, 0.5))
        chair = bpy.context.active_object
        chair.name = f"SE_Boardroom_Chair_{c_i+1}"
        chair.scale = (0.38, 0.38, 0.8)
        chair.rotation_euler = (0, 0, rot_table)
        chair.data.materials.append(materials["Mat_Leather_Cream"])
        set_coll(chair, coll_quad_se)

    # PART 2: THE VIP MAJLIS SUITE (Outer curve of SE quadrant)
    # Magnificent Curved Golden Mashrabiya Lattice Screen
    # Curved wall of vertical perforated gold fins
    mash_center = (7.8, -3.8)
    mash_radius = 2.8
    for m_i in range(16):
        m_theta = math.radians(10 + m_i * 10)
        mx = mash_center[0] + math.cos(m_theta) * mash_radius
        my = mash_center[1] + math.sin(m_theta) * mash_radius
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mx, my, 1.5))
        fin = bpy.context.active_object
        fin.name = f"SE_VIP_Mashrabiya_Fin_{m_i+1}"
        fin.scale = (0.06, 0.18, 2.8)
        fin.rotation_euler = (0, 0, m_theta + math.pi/2)
        fin.data.materials.append(materials["Mat_Mashrabiya_Gold"])
        set_coll(fin, coll_quad_se)

    # Large Semicircular Plush Cream Leather Majlis Sofa hugging the Mashrabiya screen
    bpy.ops.mesh.primitive_torus_add(major_radius=2.2, minor_radius=0.55, location=(7.8, -3.8, 0.45), major_segments=32)
    majlis_sofa = bpy.context.active_object
    majlis_sofa.name = "SE_VIP_Majlis_Curved_Sofa"
    majlis_sofa.scale = (1.0, 1.0, 0.8)
    majlis_sofa.rotation_euler = (0, 0, math.radians(25))
    majlis_sofa.data.materials.append(materials["Mat_Leather_Cream"])
    set_coll(majlis_sofa, coll_quad_se)

    # Tiered Round Marble & Gold Majlis Coffee Tables
    for t_i, (tx, ty, tr) in enumerate([(7.4, -4.2, 0.45), (8.0, -3.5, 0.35)]):
        bpy.ops.mesh.primitive_cylinder_add(radius=tr, depth=0.32, location=(tx, ty, 0.22), vertices=32)
        m_tbl = bpy.context.active_object
        m_tbl.name = f"SE_VIP_Majlis_Table_{t_i+1}"
        m_tbl.data.materials.append(materials["Mat_Champagne_Gold_Trim"])
        set_coll(m_tbl, coll_quad_se)

    # Accent Armchairs in Majlis
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(6.2, -5.2, 0.45))
    maj_armchair = bpy.context.active_object
    maj_armchair.name = "SE_VIP_Majlis_Armchair"
    maj_armchair.scale = (0.6, 0.6, 0.7)
    maj_armchair.data.materials.append(materials["Mat_Leather_Cream"])
    set_coll(maj_armchair, coll_quad_se)

    # -------------------------------------------------------------------------
    # 10. Studio Cameras & Lighting
    # -------------------------------------------------------------------------
    # Match the exact Camera angle from the reference render (High-Angle Axonometric)
    cam_data = bpy.data.cameras.new("Cam_Axonometric_HighAngle")
    cam_data.lens = 42
    cam_obj = bpy.data.objects.new("Cam_Axonometric_HighAngle", cam_data)
    # Position elevated looking directly down at stand center
    cam_obj.location = (20.5, -20.5, 21.0)
    cam_obj.rotation_euler = (math.radians(52.5), 0, math.radians(45.0))
    coll_lights.objects.link(cam_obj)
    scene.camera = cam_obj

    # Studio Sun Light
    sun_data = bpy.data.lights.new(name="Key_Studio_Sun", type='SUN')
    sun_data.energy = 5.0
    sun_data.color = (0.98, 0.98, 1.0)
    sun_obj = bpy.data.objects.new("Key_Studio_Sun", sun_data)
    sun_obj.location = (16.0, -16.0, 26.0)
    sun_obj.rotation_euler = (math.radians(42), math.radians(18), math.radians(48))
    coll_lights.objects.link(sun_obj)

    # Secondary Ambient Soft Fill Light
    fill_data = bpy.data.lights.new(name="Fill_Sky_Light", type='SUN')
    fill_data.energy = 2.0
    fill_data.color = (0.92, 0.95, 1.0)
    fill_obj = bpy.data.objects.new("Fill_Sky_Light", fill_data)
    fill_obj.location = (-16.0, 16.0, 20.0)
    fill_obj.rotation_euler = (math.radians(-35), math.radians(-15), math.radians(-135))
    coll_lights.objects.link(fill_obj)

    # -------------------------------------------------------------------------
    # 11. Save File & Universal Exports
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
    create_detailed_option4_stand()
