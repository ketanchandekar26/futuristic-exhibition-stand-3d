# Futuristic Exhibition Stand 3D Model (`v1`–`v10` & Post-Production)

Procedural Blender 4.3 / 4.5 LTS (`bmesh` + NumPy procedural PBR) 20 m × 20 m exhibition pavilion built cleanly from scratch across all progressive iterations (`option4`/`v1` through `v10`), culminating in photorealistic **Post-Production & Photoshop** renders. Every version's script, `.blend`, `.glb`, `.obj`/`.mtl`, procedural textures, Cycles renders, and post-production finals are included to show the complete visual evolution.

![Isometric Exhibition Stand View](v10_final/tripo_stand_v10_renders/v10_01_isometric.png)

---

## Visual Progress Timeline (`v1` → `Post-Production & Photoshop`)

| Version | Preview Render | Key Milestones | Assets & Script |
|---|---|---|---|
| **v1 (`option4` Initial)** | ![v1](versions/v01_option4/v01_v02_renders/v01_option4_initial.png) | Initial 4-quadrant floorplan blockout, glowing center cylinder, basic white slab deck | [scripts/generate_option4_stand.py](scripts/generate_option4_stand.py) · [v01_v02_renders](versions/v01_option4/v01_v02_renders) |
| **v1b (`detailed`)** | ![v1b](versions/v01_option4/v01_v02_renders/v01b_detailed_stand.png) | Added perimeter curved walls, obsidian cross-corridor tracks, and concentric ring halos | [scripts/build_detailed_stand.py](scripts/build_detailed_stand.py) |
| **v2 (`exact`)** | ![v2](versions/v01_option4/v01_v02_renders/v02_exact_isometric.png) | Refined curved quadrant walls, early NE diorama cube cluster, SW pergola slats, and topdown view ([topdown](versions/v01_option4/v01_v02_renders/v02_exact_topdown.png)) | [scripts/build_exact_stand_v2.py](scripts/build_exact_stand_v2.py) · [v01_option4](versions/v01_option4) |
| **v3 (Tripo Layout)** | ![v3](versions/v03/tripo_stand_v3_renders/preview_01_isometric.png) | Rebuilt around Tripo3D silhouette: sculpted perimeter wall tapers, obsidian boulevard tracks, NW radar table + 3 walls | [scripts/build_tripo_stand_v3.py](scripts/build_tripo_stand_v3.py) · [v03 renders (4)](versions/v03/tripo_stand_v3_renders) |
| **v4 (Arch Detailing)** | ![v4](versions/v04/tripo_stand_v4_renders/v4_01_isometric.png) | Detailed zone totems, console monitors/stools, NE smart-city diorama elements, SW espresso bar & lounge seating | [scripts/build_tripo_stand_v4.py](scripts/build_tripo_stand_v4.py) · [v04 renders (5)](versions/v04/tripo_stand_v4_renders) |
| **v5 (Sculpted Furniture)** | ![v5](versions/v05/tripo_stand_v5_renders/v5_01_isometric.png) | Segmented curved Majlis/lounge sofas, fluted brass tables, bent-glass boardroom enclosure, barstools & bottles | [scripts/build_tripo_stand_v5.py](scripts/build_tripo_stand_v5.py) · [v05 renders (6)](versions/v05/tripo_stand_v5_renders) |
| **v6 (Procedural UI Textures)** | ![v6](versions/v06/tripo_stand_v6_renders/v6_01_isometric.png) | Packed NumPy-generated UV textures: Radar HUD, SCADA telemetry, holographic glass overlay, executive brief, LED waterfall | [scripts/build_tripo_stand_v6.py](scripts/build_tripo_stand_v6.py) · [v06 renders (7)](versions/v06/tripo_stand_v6_renders) |
| **v7 (Mashrabiya Filigree)** | ![v7](versions/v07/tripo_stand_v7_renders/v7_01_isometric.png) | Vaulted 3D octagram lattice filigree Mashrabiya arcades across SE/SW facades, portal accent screens, lantern chandelier trio | [scripts/build_tripo_stand_v7.py](scripts/build_tripo_stand_v7.py) · [v07 renders (8)](versions/v07/tripo_stand_v7_renders) |
| **v8 (Smooth PBR & AgX)** | ![v8](versions/v08/tripo_stand_v8_renders/v8_01_isometric.png) | Angle-aware BMesh edge-split smoothing, seamless surface PBR textures (concrete, Calacatta marble, walnut, oak slats, woven rug, cream leather) & `AgX` studio lighting | [scripts/build_tripo_stand_v8.py](scripts/build_tripo_stand_v8.py) · [v08 renders (8)](versions/v08/tripo_stand_v8_renders) |
| **v9 (Botanical & Electronics)** | ![v9](versions/v09/tripo_stand_v9_renders/v9_01_isometric.png) | Branched trunks + multi-tone botanical leaf planters, articulated VESA arms/backpacks/webcams, backlit keyboards, espresso gauges/PID OLED, NFC totems, 6 open laptops + 360° speaker hub | [scripts/build_tripo_stand_v9.py](scripts/build_tripo_stand_v9.py) · [v09 renders (8)](versions/v09/tripo_stand_v9_renders) |
| **v10 (Final — 1920 × 1080 GPU)** | ![v10](v10_final/tripo_stand_v10_renders/v10_01_isometric.png) | Isolated 20 m × 20 m studio plinth (outer concrete hall floor removed), restored 4-tier radial-truss Halo + waterfall Core with turnbuckles & seam brackets, enlarged axis-aligned glass boardroom, widened south Mashrabiya facades, repositioned SW island pods, updated `Cam_01`–`Cam_08`, and `1920 × 1080` OptiX GPU Cycles renders | [scripts/build_tripo_stand_v10.py](scripts/build_tripo_stand_v10.py) · [v10 renders (8)](v10_final/tripo_stand_v10_renders) |
| **Post-Production & Photoshop** | ![Post-Production](post_production_photoshop/v10_01_isometric.png) | Realistic exhibition-hall context compositing, overhead lighting trusses, visitors, barista & live meetings, floor scuff/reflection realism & final color grading | [post_production_photoshop (8)](post_production_photoshop) |

---

## Key Detail Evolution (`v6` → `v10` → Post-Production & Photoshop)

| Area | Earlier Iteration | Latest (`v10` at `1920 × 1080`) | Post-Production & Photoshop |
|---|---|---|---|
| **Central Core & NE Diorama** | ![v6 Core](versions/v06/tripo_stand_v6_renders/v6_05_closeup_diorama_core.png) | ![v10 Core](v10_final/tripo_stand_v10_renders/v10_05_closeup_diorama_core.png) | ![Post-Production Core](post_production_photoshop/v10_05_closeup_diorama_core.jpg) |
| **NW Command Bay** | ![v7 NW](versions/v07/tripo_stand_v7_renders/v7_06_closeup_nw_screens.png) | ![v10 NW](v10_final/tripo_stand_v10_renders/v10_06_closeup_nw_screens.png) | ![Post-Production NW](post_production_photoshop/v10_06_closeup_nw_screens.png) |
| **SW Lounge & Espresso Bar** | ![v5 SW](versions/v05/tripo_stand_v5_renders/v5_06_closeup_sw_bar.png) | ![v10 SW](v10_final/tripo_stand_v10_renders/v10_07_closeup_sw_bar.png) | ![Post-Production SW](post_production_photoshop/v10_07_closeup_sw_bar.png) |
| **SE Boardroom & VIP Majlis** | ![v8 SE](versions/v08/tripo_stand_v8_renders/v8_08_closeup_se_boardroom_majlis.png) | ![v10 SE](v10_final/tripo_stand_v10_renders/v10_08_closeup_se_boardroom_majlis.png) | ![Post-Production SE](post_production_photoshop/v10_08_closeup_se_boardroom_majlis.png) |

---

## Full HD Gallery (`v10` 3D GPU `OPTIX` vs Post-Production & Photoshop)

| View | `v10` 3D Render (`1920 × 1080`, `OPTIX`, 1000 Samples) | Post-Production & Photoshop |
|---|---|---|
| Isometric Hero | ![Isometric](v10_final/tripo_stand_v10_renders/v10_01_isometric.png) | ![Isometric Post](post_production_photoshop/v10_01_isometric.png) |
| Elevated Front | ![Elevated Front](v10_final/tripo_stand_v10_renders/v10_02_front_tripo.png) | ![Elevated Front Post](post_production_photoshop/v10_02_front_tripo.png) |
| Top-Down Floor Plan | ![Top Down](v10_final/tripo_stand_v10_renders/v10_03_topdown.png) | ![Top Down Post](post_production_photoshop/v10_03_topdown.png) |
| SE Majlis Side | ![SE Majlis](v10_final/tripo_stand_v10_renders/v10_04_se_majlis_side.png) | ![SE Majlis Post](post_production_photoshop/v10_04_se_majlis_side.png) |
| Central Core & NE Diorama | ![Diorama & Core](v10_final/tripo_stand_v10_renders/v10_05_closeup_diorama_core.png) | ![Diorama & Core Post](post_production_photoshop/v10_05_closeup_diorama_core.jpg) |
| NW Command Bay | ![NW Command Bay](v10_final/tripo_stand_v10_renders/v10_06_closeup_nw_screens.png) | ![NW Command Bay Post](post_production_photoshop/v10_06_closeup_nw_screens.png) |
| SW Bar & Lounge | ![SW Lounge & Bar](v10_final/tripo_stand_v10_renders/v10_07_closeup_sw_bar.png) | ![SW Lounge & Bar Post](post_production_photoshop/v10_07_closeup_sw_bar.png) |
| SE Boardroom & VIP Majlis | ![SE Boardroom & Majlis](v10_final/tripo_stand_v10_renders/v10_08_closeup_se_boardroom_majlis.png) | ![SE Boardroom & Majlis Post](post_production_photoshop/v10_08_closeup_se_boardroom_majlis.png) |

---

## Repository Structure

```text
├── README.md
├── post_production_photoshop/    # Realistic Post-Production & Photoshop renders (all 8 views)
├── scripts/                      # All generator scripts from v1 (option4) to v10
├── v10_final/                    # Latest v10 exports (.blend, .glb, .obj, .mtl, textures, 1080p GPU renders)
└── versions/                     # Full evolution archive (v01_option4 through v09)
    ├── v01_option4/              # Includes v01_v02_renders/
    ├── v03/                      # Includes tripo_stand_v3_renders/
    ├── v04/                      # Includes tripo_stand_v4_renders/
    ├── v05/                      # Includes tripo_stand_v5_renders/
    ├── v06/                      # Includes tripo_stand_v6_renders/ & textures/
    ├── v07/                      # Includes tripo_stand_v7_renders/ & textures/
    ├── v08/                      # Includes tripo_stand_v8_renders/ & textures/
    └── v09/                      # Includes tripo_stand_v9_renders/ & textures/
```

> **Note:** Complete bundled ZIP archive (`tripo_stand_v10_package.zip`) is attached under **GitHub Releases** ([v10.0](https://github.com/ketanchandekar26/futuristic-exhibition-stand-3d/releases/tag/v10.0)). Every `.mtl` file uses relative `tripo_stand_v*_textures/` paths so opening any `.obj` loads textures cleanly in-place.

## Regenerating in Blender

```bash
"C:/Program Files/Blender Foundation/Blender 4.5/blender.exe" -b -P scripts/build_tripo_stand_v10.py
```
