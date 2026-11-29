import bpy
import math
import os

def create_option4_stand():
    # -------------------------------------------------------------------------
    # 0. Clean Existing Scene
    # -------------------------------------------------------------------------
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'METERS'
    
    # -------------------------------------------------------------------------
    # 1. Helper Functions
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

    coll_platform = get_or_create_collection("00_Platform_and_Flooring")
    coll_beacon   = get_or_create_collection("01_Central_Atrium_Beacon")
    coll_quad_a   = get_or_create_collection("02_Quadrant_A_IT_Security")
    coll_quad_b   = get_or_create_collection("03_Quadrant_B_OT_Security")
    coll_quad_c   = get_or_create_collection("04_Quadrant_C_Visitor_Lounge_Pods")
    coll_quad_d   = get_or_create_collection("05_Quadrant_D_Executive_Haven")
    coll_canopy   = get_or_create_collection("06_Suspended_Canopy_Rigging")
    coll_lights   = get_or_create_collection("07_Lights_and_Cameras")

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

    # Define color palette
    make_material("Mat_Floor_Resin", base_color=(0.94, 0.96, 0.98, 1.0), roughness=0.12, metallic=0.05)
    make_material("Mat_Floor_Boulevard", base_color=(0.91, 0.93, 0.96, 1.0), roughness=0.18)
    make_material("Mat_LED_Water_Cyan", base_color=(0.0, 0.8, 1.0, 1.0), emission_color=(0.0, 0.8, 1.0, 1.0), emission_strength=7.0)
    make_material("Mat_LED_Water_Teal", base_color=(0.0, 0.9, 0.7, 1.0), emission_color=(0.0, 0.9, 0.7, 1.0), emission_strength=5.5)
    make_material("Mat_Corian_White", base_color=(0.95, 0.95, 0.96, 1.0), roughness=0.2, metallic=0.0)
    make_material("Mat_Champagne_Gold", base_color=(0.86, 0.73, 0.54, 1.0), roughness=0.22, metallic=0.92)
    make_material("Mat_Dark_Obsidian", base_color=(0.03, 0.04, 0.05, 1.0), roughness=0.08, metallic=0.3)
    make_material("Mat_Glass_Clear", base_color=(0.95, 0.98, 1.0, 1.0), roughness=0.02, transmission=0.95)
    make_material("Mat_SmartGlass_Frosted", base_color=(0.90, 0.95, 0.98, 1.0), roughness=0.35, transmission=0.72)
    make_material("Mat_LED_Cylinder_Screen", base_color=(0.05, 0.65, 0.95, 1.0), emission_color=(0.05, 0.65, 0.95, 1.0), emission_strength=5.0)
    make_material("Mat_Screen_UI", base_color=(0.02, 0.45, 0.85, 1.0), emission_color=(0.02, 0.45, 0.85, 1.0), emission_strength=3.5)
    make_material("Mat_Leather_Sand", base_color=(0.84, 0.78, 0.71, 1.0), roughness=0.55)
    make_material("Mat_Leather_PetrolBlue", base_color=(0.05, 0.18, 0.25, 1.0), roughness=0.5)
    make_material("Mat_Dark_Metal", base_color=(0.12, 0.13, 0.15, 1.0), roughness=0.3, metallic=0.85)
    make_material("Mat_Wood_Executive", base_color=(0.28, 0.16, 0.08, 1.0), roughness=0.35)
    make_material("Mat_Canopy_Fin", base_color=(0.92, 0.93, 0.95, 1.0), roughness=0.25)

    def set_coll(obj, collection):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        collection.objects.link(obj)

    # -------------------------------------------------------------------------
    # 3. Base Platform & Cross-Axis Floor (20m x 20m)
    # -------------------------------------------------------------------------
    # Main 20m x 20m raised deck (100mm height)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.05))
    floor = bpy.context.active_object
    floor.name = "Floor_20x20m_Deck"
    floor.scale = (20.0, 20.0, 0.1)
    floor.data.materials.append(materials["Mat_Floor_Resin"])
    set_coll(floor, coll_platform)

    # Perimeter ramp edge (bevel trim)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.025))
    ramp = bpy.context.active_object
    ramp.name = "Floor_Ramp_Trim"
    ramp.scale = (20.3, 20.3, 0.05)
    ramp.data.materials.append(materials["Mat_Dark_Metal"])
    set_coll(ramp, coll_platform)

    # Cross-Axis Boulevard Inlays (3.5m wide, 4 corridors radiating North, South, East, West)
    # North Boulevard
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 5.8, 0.101))
    b_north = bpy.context.active_object
    b_north.name = "Boulevard_North_3.5m"
    b_north.scale = (3.5, 8.4, 0.005)
    b_north.data.materials.append(materials["Mat_Floor_Boulevard"])
    set_coll(b_north, coll_platform)

    # South Boulevard
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -5.8, 0.101))
    b_south = bpy.context.active_object
    b_south.name = "Boulevard_South_3.5m"
    b_south.scale = (3.5, 8.4, 0.005)
    b_south.data.materials.append(materials["Mat_Floor_Boulevard"])
    set_coll(b_south, coll_platform)

    # East Boulevard
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.8, 0, 0.101))
    b_east = bpy.context.active_object
    b_east.name = "Boulevard_East_3.5m"
    b_east.scale = (8.4, 3.5, 0.005)
    b_east.data.materials.append(materials["Mat_Floor_Boulevard"])
    set_coll(b_east, coll_platform)

    # West Boulevard
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-5.8, 0, 0.101))
    b_west = bpy.context.active_object
    b_west.name = "Boulevard_West_3.5m"
    b_west.scale = (8.4, 3.5, 0.005)
    b_west.data.materials.append(materials["Mat_Floor_Boulevard"])
    set_coll(b_west, coll_platform)

    # Embedded LED Water Ripple Lines (strips running toward center)
    led_offsets = [
        ((0, 5.8, 0.105), (0.2, 8.0, 0.008)),
        ((0, -5.8, 0.105), (0.2, 8.0, 0.008)),
        ((5.8, 0, 0.105), (8.0, 0.2, 0.008)),
        ((-5.8, 0, 0.105), (8.0, 0.2, 0.008))
    ]
    for i, (pos, sc) in enumerate(led_offsets):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=pos)
        led_line = bpy.context.active_object
        led_line.name = f"Floor_LED_Water_Stream_{i+1}"
        led_line.scale = sc
        led_line.data.materials.append(materials["Mat_LED_Water_Cyan"])
        set_coll(led_line, coll_platform)

    # Central Atrium Circular Floor Inset (6.5m diameter)
    bpy.ops.mesh.primitive_cylinder_add(radius=3.25, depth=0.008, location=(0, 0, 0.104), vertices=64)
    atrium_ring = bpy.context.active_object
    atrium_ring.name = "Atrium_Floor_Circle_6.5m"
    atrium_ring.data.materials.append(materials["Mat_Dark_Obsidian"])
    set_coll(atrium_ring, coll_platform)

    # Glowing Concentric Floor Ripple Rings
    for r_idx, rad in enumerate([2.4, 2.9]):
        bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=0.025, location=(0, 0, 0.108), major_segments=64)
        c_ring = bpy.context.active_object
        c_ring.name = f"Floor_Ripple_Ring_{r_idx+1}"
        c_ring.data.materials.append(materials["Mat_LED_Water_Teal"])
        set_coll(c_ring, coll_platform)

    # -------------------------------------------------------------------------
    # 4. Central 360° Cylindrical LED Tower (4.0m Ø × 5.0m H)
    # -------------------------------------------------------------------------
    # Plinth Base (0.5m height, 4.4m diameter)
    bpy.ops.mesh.primitive_cylinder_add(radius=2.2, depth=0.4, location=(0, 0, 0.3), vertices=64)
    plinth = bpy.context.active_object
    plinth.name = "Central_Beacon_Plinth"
    plinth.data.materials.append(materials["Mat_Champagne_Gold"])
    set_coll(plinth, coll_beacon)

    # Cylindrical LED Screen (4.0m diameter, 5.0m height, elevated 0.5m to 5.5m)
    bpy.ops.mesh.primitive_cylinder_add(radius=2.0, depth=5.0, location=(0, 0, 3.0), vertices=96)
    cyl_screen = bpy.context.active_object
    cyl_screen.name = "Central_360_Cylindrical_LED_Screen"
    cyl_screen.data.materials.append(materials["Mat_LED_Cylinder_Screen"])
    set_coll(cyl_screen, coll_beacon)

    # Top Crown Ring
    bpy.ops.mesh.primitive_cylinder_add(radius=2.05, depth=0.25, location=(0, 0, 5.625), vertices=64)
    crown = bpy.context.active_object
    crown.name = "Central_Beacon_Crown_Ring"
    crown.data.materials.append(materials["Mat_Champagne_Gold"])
    set_coll(crown, coll_beacon)

    # -------------------------------------------------------------------------
    # 5. Suspended Circular Canopy Halo (13.5m Ø, Suspended at Z=6.2m)
    # -------------------------------------------------------------------------
    # Outer Ring (13.5m Outer Diameter -> radius 6.75m)
    bpy.ops.mesh.primitive_torus_add(major_radius=6.75, minor_radius=0.18, location=(0, 0, 6.2), major_segments=96, minor_segments=16)
    halo_outer = bpy.context.active_object
    halo_outer.name = "Canopy_Outer_Halo_13.5m"
    halo_outer.data.materials.append(materials["Mat_Canopy_Fin"])
    set_coll(halo_outer, coll_canopy)

    # Middle Ring (10.0m Diameter -> radius 5.0m)
    bpy.ops.mesh.primitive_torus_add(major_radius=5.0, minor_radius=0.12, location=(0, 0, 6.2), major_segments=80, minor_segments=16)
    halo_mid = bpy.context.active_object
    halo_mid.name = "Canopy_Middle_Halo_10m"
    halo_mid.data.materials.append(materials["Mat_LED_Water_Cyan"])
    set_coll(halo_mid, coll_canopy)

    # Inner Ring (6.5m Diameter -> radius 3.25m)
    bpy.ops.mesh.primitive_torus_add(major_radius=3.25, minor_radius=0.14, location=(0, 0, 6.2), major_segments=64, minor_segments=16)
    halo_inner = bpy.context.active_object
    halo_inner.name = "Canopy_Inner_Halo_6.5m"
    halo_inner.data.materials.append(materials["Mat_Champagne_Gold"])
    set_coll(halo_inner, coll_canopy)

    # 8 Radial Aerodynamic Connecting Blades
    for i in range(8):
        angle = i * (math.pi / 4.0)
        bx = math.cos(angle) * 5.0
        by = math.sin(angle) * 5.0
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, 6.2))
        blade = bpy.context.active_object
        blade.name = f"Canopy_Radial_Fin_{i+1}"
        blade.scale = (3.5, 0.08, 0.25)
        blade.rotation_euler = (0, 0, angle)
        blade.data.materials.append(materials["Mat_Canopy_Fin"])
        set_coll(blade, coll_canopy)

    # 4 Steel Suspension Rigging Cables (to Z=7.8m)
    for i, c_angle in enumerate([math.pi/4, 3*math.pi/4, 5*math.pi/4, 7*math.pi/4]):
        cx = math.cos(c_angle) * 6.5
        cy = math.sin(c_angle) * 6.5
        bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=1.6, location=(cx, cy, 7.0), vertices=12)
        cable = bpy.context.active_object
        cable.name = f"Rigging_Cable_{i+1}"
        cable.data.materials.append(materials["Mat_Dark_Metal"])
        set_coll(cable, coll_canopy)

    # -------------------------------------------------------------------------
    # 6. QUADRANT A: Interactive IT Security Hub & Demo Pod 1 (North-West)
    # Center around (-5.8, +5.8)
    # -------------------------------------------------------------------------
    # Low Curved Boundary Wave Wall (1.1m H)
    bpy.ops.mesh.primitive_cylinder_add(radius=4.8, depth=1.1, location=(-9.8, 9.8, 0.65), vertices=32)
    wave_a = bpy.context.active_object
    wave_a.name = "QuadA_Curved_Wave_Wall"
    wave_a.scale = (1.0, 1.0, 1.0)
    wave_a.data.materials.append(materials["Mat_Corian_White"])
    set_coll(wave_a, coll_quad_a)

    # 85" Curved Multi-Touch IT Table
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-5.5, 5.5, 0.45))
    table_base = bpy.context.active_object
    table_base.name = "IT_TouchTable_Pedestal"
    table_base.scale = (1.6, 0.9, 0.7)
    table_base.data.materials.append(materials["Mat_Dark_Obsidian"])
    set_coll(table_base, coll_quad_a)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-5.5, 5.5, 0.82))
    table_screen = bpy.context.active_object
    table_screen.name = "IT_TouchTable_85in_Surface"
    table_screen.scale = (2.2, 1.2, 0.05)
    table_screen.data.materials.append(materials["Mat_Screen_UI"])
    set_coll(table_screen, coll_quad_a)

    # 3 Transparent Holographic OLED Display Stands
    oled_coords = [(-3.6, 7.8), (-5.2, 8.4), (-6.8, 8.4)]
    for i, (ox, oy) in enumerate(oled_coords):
        # Post
        bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=1.8, location=(ox, oy, 1.0), vertices=16)
        post = bpy.context.active_object
        post.name = f"IT_OLED_Post_{i+1}"
        post.data.materials.append(materials["Mat_Champagne_Gold"])
        set_coll(post, coll_quad_a)
        # 55" Glass Panel
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ox, oy, 1.45))
        panel = bpy.context.active_object
        panel.name = f"IT_OLED_Panel_55in_{i+1}"
        panel.scale = (1.2, 0.03, 0.7)
        panel.data.materials.append(materials["Mat_Glass_Clear"])
        set_coll(panel, coll_quad_a)

    # Demo Pod 1 (Cloud & AI Security Counter)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.0, 3.8, 0.55))
    pod1 = bpy.context.active_object
    pod1.name = "Demo_Pod_1_Counter"
    pod1.scale = (1.0, 2.8, 1.0)
    pod1.data.materials.append(materials["Mat_Corian_White"])
    set_coll(pod1, coll_quad_a)

    # Dual 43" Screens on Pod 1
    for s_idx, sy in enumerate([3.1, 4.5]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.0, sy, 1.4))
        scr = bpy.context.active_object
        scr.name = f"Pod1_Display_{s_idx+1}"
        scr.scale = (0.05, 0.95, 0.55)
        scr.data.materials.append(materials["Mat_Screen_UI"])
        set_coll(scr, coll_quad_a)

    # -------------------------------------------------------------------------
    # 7. QUADRANT B: Interactive OT Security Hub & Demo Pod 2 (North-East)
    # Center around (+5.8, +5.8)
    # -------------------------------------------------------------------------
    # Critical Infrastructure SCADA Scale Model Showcase (2.6m x 1.6m x 1.45m H)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.5, 5.5, 0.45))
    ot_pedestal = bpy.context.active_object
    ot_pedestal.name = "OT_SCADA_Model_Pedestal"
    ot_pedestal.scale = (2.6, 1.6, 0.7)
    ot_pedestal.data.materials.append(materials["Mat_Corian_White"])
    set_coll(ot_pedestal, coll_quad_b)

    # Clear Glass Showcase Cover
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(5.5, 5.5, 1.15))
    ot_glass = bpy.context.active_object
    ot_glass.name = "OT_Model_Glass_Vitrines"
    ot_glass.scale = (2.5, 1.5, 0.65)
    ot_glass.data.materials.append(materials["Mat_Glass_Clear"])
    set_coll(ot_glass, coll_quad_b)

    # Micro Industrial City/Grid Models Inside Showcase
    for g_idx, (gx, gy, gz_h) in enumerate([(4.8, 5.1, 0.35), (5.5, 5.8, 0.5), (6.0, 5.0, 0.28), (5.0, 6.0, 0.4)]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=gz_h, location=(gx, gy, 0.82 + gz_h/2.0), vertices=16)
        sub_plant = bpy.context.active_object
        sub_plant.name = f"OT_Substation_Turbine_{g_idx+1}"
        sub_plant.data.materials.append(materials["Mat_Dark_Metal"])
        set_coll(sub_plant, coll_quad_b)

    # Live OT Cyber-Attack Simulation HMI Station
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.2, 8.0, 0.6))
    hmi = bpy.context.active_object
    hmi.name = "OT_HMI_Interactive_Console"
    hmi.scale = (1.6, 0.7, 1.0)
    hmi.data.materials.append(materials["Mat_Dark_Obsidian"])
    set_coll(hmi, coll_quad_b)

    # Demo Pod 2 (Industrial & Utilities Security)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(8.0, 3.8, 0.55))
    pod2 = bpy.context.active_object
    pod2.name = "Demo_Pod_2_Counter"
    pod2.scale = (1.0, 2.8, 1.0)
    pod2.data.materials.append(materials["Mat_Corian_White"])
    set_coll(pod2, coll_quad_b)

    for s_idx, sy in enumerate([3.1, 4.5]):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(8.0, sy, 1.4))
        scr = bpy.context.active_object
        scr.name = f"Pod2_Display_{s_idx+1}"
        scr.scale = (0.05, 0.95, 0.55)
        scr.data.materials.append(materials["Mat_Screen_UI"])
        set_coll(scr, coll_quad_b)

    # -------------------------------------------------------------------------
    # 8. QUADRANT C: Visitor Lounge & Demo Pods 3 & 4 (South-West)
    # Center around (-5.8, -5.8)
    # -------------------------------------------------------------------------
    # Demo Pod 3 (Threat Intelligence & SOC)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-8.0, -3.5, 0.55))
    pod3 = bpy.context.active_object
    pod3.name = "Demo_Pod_3_Counter"
    pod3.scale = (1.0, 2.4, 1.0)
    pod3.data.materials.append(materials["Mat_Corian_White"])
    set_coll(pod3, coll_quad_c)

    # Demo Pod 4 (Incident Response & SecOps)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-3.8, -8.0, 0.55))
    pod4 = bpy.context.active_object
    pod4.name = "Demo_Pod_4_Counter"
    pod4.scale = (2.4, 1.0, 1.0)
    pod4.data.materials.append(materials["Mat_Corian_White"])
    set_coll(pod4, coll_quad_c)

    # Barista & Hydration Bar (Corner -7.8, -7.8)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-7.5, -7.5, 0.575))
    barista_bar = bpy.context.active_object
    barista_bar.name = "Visitor_Barista_Hydration_Bar"
    barista_bar.scale = (2.4, 1.2, 1.05)
    barista_bar.data.materials.append(materials["Mat_Corian_White"])
    set_coll(barista_bar, coll_quad_c)

    # Espresso Machine Model on Bar
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-7.5, -7.5, 1.3))
    espresso = bpy.context.active_object
    espresso.name = "Barista_Espresso_Machine"
    espresso.scale = (0.8, 0.5, 0.45)
    espresso.data.materials.append(materials["Mat_Champagne_Gold"])
    set_coll(espresso, coll_quad_c)

    # Curved Banquette Lounge Seating (Crescent Sofa around -5.5, -5.0)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.8, depth=0.45, location=(-5.5, -5.0, 0.325), vertices=32)
    sofa_c = bpy.context.active_object
    sofa_c.name = "Visitor_Lounge_Curved_Sofa"
    sofa_c.scale = (1.2, 1.0, 1.0)
    sofa_c.data.materials.append(materials["Mat_Leather_Sand"])
    set_coll(sofa_c, coll_quad_c)

    # Low Marble Coffee Table
    bpy.ops.mesh.primitive_cylinder_add(radius=0.6, depth=0.35, location=(-5.5, -5.0, 0.28), vertices=32)
    c_table = bpy.context.active_object
    c_table.name = "Lounge_Coffee_Table"
    c_table.data.materials.append(materials["Mat_Dark_Obsidian"])
    set_coll(c_table, coll_quad_c)

    # -------------------------------------------------------------------------
    # 9. QUADRANT D: The Executive Haven (South-East)
    # Enclosed Boardroom + VIP Majlis Suite
    # -------------------------------------------------------------------------
    # ENCLOSED BOARDROOM (4.5m x 4.0m x 3.2m H) at (+4.5, -7.6)
    # Glass Walls
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.5, -7.6, 1.7))
    br_walls = bpy.context.active_object
    br_walls.name = "Boardroom_SmartGlass_Enclosure"
    br_walls.scale = (4.4, 3.8, 3.2)
    br_walls.data.materials.append(materials["Mat_SmartGlass_Frosted"])
    set_coll(br_walls, coll_quad_d)

    # Boardroom Ceiling Cap (Acoustic Plaster)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.5, -7.6, 3.32))
    br_roof = bpy.context.active_object
    br_roof.name = "Boardroom_Acoustic_Ceiling"
    br_roof.scale = (4.45, 3.85, 0.1)
    br_roof.data.materials.append(materials["Mat_Corian_White"])
    set_coll(br_roof, coll_quad_d)

    # Conference Table for 10 Pax (3.0m x 1.2m)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(4.5, -7.6, 0.45))
    conf_table = bpy.context.active_object
    conf_table.name = "Boardroom_10Pax_Table"
    conf_table.scale = (3.0, 1.2, 0.75)
    conf_table.data.materials.append(materials["Mat_Wood_Executive"])
    set_coll(conf_table, coll_quad_d)

    # 85" Collaboration Display on Inner Wall
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(2.35, -7.6, 1.8))
    br_screen = bpy.context.active_object
    br_screen.name = "Boardroom_85in_Conference_Screen"
    br_screen.scale = (0.05, 2.0, 1.1)
    br_screen.data.materials.append(materials["Mat_Screen_UI"])
    set_coll(br_screen, coll_quad_d)

    # VIP MAJLIS SUITE (+7.2, -4.2)
    # Curved Sand Leather Majlis Sectional (L-Curved wrap)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(7.8, -4.2, 0.4))
    majlis_sofa1 = bpy.context.active_object
    majlis_sofa1.name = "VIP_Majlis_Sofa_Back"
    majlis_sofa1.scale = (1.2, 3.8, 0.7)
    majlis_sofa1.data.materials.append(materials["Mat_Leather_Sand"])
    set_coll(majlis_sofa1, coll_quad_d)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(6.2, -2.4, 0.4))
    majlis_sofa2 = bpy.context.active_object
    majlis_sofa2.name = "VIP_Majlis_Sofa_Return"
    majlis_sofa2.scale = (2.4, 1.2, 0.7)
    majlis_sofa2.data.materials.append(materials["Mat_Leather_Sand"])
    set_coll(majlis_sofa2, coll_quad_d)

    # Circular Marble Majlis Tables
    for t_idx, tx in enumerate([6.2, 7.2]):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=0.35, location=(tx, -4.0, 0.28), vertices=32)
        m_tbl = bpy.context.active_object
        m_tbl.name = f"VIP_Majlis_Table_{t_idx+1}"
        m_tbl.data.materials.append(materials["Mat_Champagne_Gold"])
        set_coll(m_tbl, coll_quad_d)

    # Vertical Mashrabiya Brass Privacy Fins (along outer East perimeter of Majlis)
    for fin_idx in range(12):
        fy = -2.2 - (fin_idx * 0.32)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(9.5, fy, 1.65))
        fin = bpy.context.active_object
        fin.name = f"Mashrabiya_Fin_{fin_idx+1}"
        fin.scale = (0.05, 0.12, 3.1)
        fin.data.materials.append(materials["Mat_Champagne_Gold"])
        set_coll(fin, coll_quad_d)

    # -------------------------------------------------------------------------
    # 10. Cameras & Studio Lighting
    # -------------------------------------------------------------------------
    # High-Angle Axonometric / Isometric 3D Camera
    cam_data_axon = bpy.data.cameras.new("Cam_Axonometric_Overview")
    cam_data_axon.lens = 45
    cam_obj_axon = bpy.data.objects.new("Cam_Axonometric_Overview", cam_data_axon)
    cam_obj_axon.location = (20.0, -20.0, 18.0)
    # Rotation facing center (0,0, 2.5)
    cam_obj_axon.rotation_euler = (math.radians(52), 0, math.radians(45))
    coll_lights.objects.link(cam_obj_axon)
    scene.camera = cam_obj_axon

    # Eye-Level North Entrance Camera
    cam_data_eye = bpy.data.cameras.new("Cam_EyeLevel_North_Entrance")
    cam_data_eye.lens = 28
    cam_obj_eye = bpy.data.objects.new("Cam_EyeLevel_North_Entrance", cam_data_eye)
    cam_obj_eye.location = (0.0, -13.5, 1.65)
    cam_obj_eye.rotation_euler = (math.radians(82), 0, 0)
    coll_lights.objects.link(cam_obj_eye)

    # Studio Sun Light
    sun_data = bpy.data.lights.new(name="Studio_Sun", type='SUN')
    sun_data.energy = 4.0
    sun_data.color = (0.98, 0.98, 1.0)
    sun_obj = bpy.data.objects.new("Studio_Sun", sun_data)
    sun_obj.location = (15.0, -15.0, 25.0)
    sun_obj.rotation_euler = (math.radians(45), math.radians(20), math.radians(45))
    coll_lights.objects.link(sun_obj)

    # 4 Quadrant Accent Lights (Warm & Cyan)
    light_specs = [
        ("Light_QuadA_Cyan", (-6.0, 6.0, 5.0), (0.0, 0.8, 1.0), 350),
        ("Light_QuadB_Teal", (6.0, 6.0, 5.0), (0.0, 0.9, 0.7), 350),
        ("Light_QuadC_Lounge", (-6.0, -6.0, 4.5), (1.0, 0.95, 0.85), 280),
        ("Light_QuadD_Majlis", (6.5, -6.0, 4.5), (1.0, 0.88, 0.72), 320),
    ]
    for l_name, l_pos, l_col, l_power in light_specs:
        l_data = bpy.data.lights.new(name=l_name, type='POINT')
        l_data.energy = l_power
        l_data.color = l_col
        l_obj = bpy.data.objects.new(l_name, l_data)
        l_obj.location = l_pos
        coll_lights.objects.link(l_obj)

    # -------------------------------------------------------------------------
    # 11. Save .blend & Export GLB / OBJ
    # -------------------------------------------------------------------------
    out_dir = r"C:\Users\KetanChandekar\Downloads\github"
    blend_path = os.path.join(out_dir, "option4_central_atrium_stand.blend")
    glb_path   = os.path.join(out_dir, "option4_central_atrium_stand.glb")
    obj_path   = os.path.join(out_dir, "option4_central_atrium_stand.obj")

    # Save Blend file
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"Successfully saved Blender file: {blend_path}")

    # Export GLB
    try:
        bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', export_materials='EXPORT', use_selection=False)
        print(f"Successfully exported GLB: {glb_path}")
    except Exception as e:
        print(f"GLTF Export note: {e}")

    # Export OBJ
    try:
        bpy.ops.wm.obj_export(filepath=obj_path)
        print(f"Successfully exported OBJ: {obj_path}")
    except Exception as e:
        print(f"OBJ Export note: {e}")

if __name__ == "__main__":
    create_option4_stand()
