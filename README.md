# Futuristic Exhibition Stand 3D Model (`v1`–`v10`)

Procedural Blender 4.3 (`bmesh` + NumPy procedural PBR) 20 m × 20 m exhibition pavilion built cleanly from scratch across ten progressive iterations (`option4` / `v1` through `v10`).

![Isometric Exhibition Stand View](v10_final/tripo_stand_v10_renders/v10_01_isometric.png)

## Highlights (`v10` Final — Full HD `1920 × 1080` Renders)

- **Central Atrium Core & Halo Chandelier:** 360° seamless LED column cascading cyan waterfall visuals over an obsidian reflective corridor base, crowned with a matte black inner bore and 4 coplanar brushed dark-titanium suspended halo rings featuring dual inner/outer cyan edge emitters and thin suspension cables.
- **NW — IT Security Command Bay:** BMesh-lofted white Corian hourglass saddle touch table with an arched charcoal-grey recessed waist pocket and flush Radar HUD touchscreen, facing 3 monolithic tempered glass steles mounted in floor channels with upper holographic displays.
- **NE — Smart City OT Diorama Bay:** Rounded-square white Corian diorama plinth with cyan floor-foot underglow atop a brushed champagne-bronze floor disc, framing deep emerald park lawns, dark asphalt avenues, dark slate & smoked-glass skyscrapers, and a glowing ice-cyan central complex.
- **SW — Visitor Lounge & Specialty Espresso Bar:** Curved fluted champagne-gold espresso counter (`SW_Espresso_Machine_Chrome` with PID OLED readout, twin pressure gauges, and articulated steam wands), digital coffee grinder, POS station with contactless NFC tap terminal, vaulted Mashrabiya lattice seating, and tilted tablet docks with Qi charging pads.
- **SE — Curved Bent-Glass Boardroom & VIP Majlis:** Curved bent-glass executive boardroom housing 6 open 110° anodized ultrabooks with glowing UI displays, a 360° Conference Smart Speakerphone & Camera Hub, 4K presentation TV with rear cooling pod & overhead AI camera soundbar, adjacent vaulted filigree brass Mashrabiya Majlis with hanging lanterns, and multi-tier branched botanical planters across every corner.

---

## Full HD Gallery (`1920 × 1080` Cycles CPU, 64 Samples, AgX)

| View | Preview |
|---|---|
| Isometric Hero | ![Isometric](v10_final/tripo_stand_v10_renders/v10_01_isometric.png) |
| Elevated Front | ![Elevated Front](v10_final/tripo_stand_v10_renders/v10_02_front_tripo.png) |
| Top-Down Floor Plan | ![Top Down](v10_final/tripo_stand_v10_renders/v10_03_topdown.png) |
| SE Majlis Side | ![SE Majlis](v10_final/tripo_stand_v10_renders/v10_04_se_majlis_side.png) |
| Central Core & NE Diorama | ![Diorama & Core](v10_final/tripo_stand_v10_renders/v10_05_closeup_diorama_core.png) |
| NW Command Bay | ![NW Command Bay](v10_final/tripo_stand_v10_renders/v10_06_closeup_nw_screens.png) |
| SW Bar & Lounge | ![SW Lounge & Bar](v10_final/tripo_stand_v10_renders/v10_07_closeup_sw_bar.png) |
| SE Boardroom & VIP Majlis | ![SE Boardroom & Majlis](v10_final/tripo_stand_v10_renders/v10_08_closeup_se_boardroom_majlis.png) |

---

## Repository Structure

```text
├── README.md
├── scripts/                      # All generator scripts from v1 (option4) to v10
├── v10_final/                    # Latest v10 exports (.blend, .glb, .obj, .mtl, textures, 1080p renders)
└── versions/                     # Full evolution archive (v01_option4 through v09)
    ├── v01_option4/
    ├── v03/
    ├── v04/
    ├── v05/
    ├── v06/
    ├── v07/
    ├── v08/
    └── v09/
```

> **Note:** Complete bundled ZIP archive (`tripo_stand_v10_package.zip`) is attached under **GitHub Releases** (`v10.0`). Every `.mtl` file uses relative `tripo_stand_v*_textures/` paths so opening any `.obj` loads textures cleanly in-place.

## Version Evolution

| Version | Generator Script | Major Upgrade |
|---|---|---|
| `v1` (`option4`) | `scripts/generate_option4_stand.py` | Initial 4-quadrant stand layout and central LED atrium column |
| `v2` (`detailed`) | `scripts/build_detailed_stand.py`, `scripts/build_exact_stand_v2.py` | Expanded architectural furniture, desks, screens, and lighting |
| `v3`–`v5` | `scripts/build_tripo_stand_v3.py` .. `v5.py` | Tripo3D-matched quadrant geometry, sculpted sofa/counters, close-up cameras |
| `v6` | `scripts/build_tripo_stand_v6.py` | Procedural NumPy UI textures (Radar HUD, SCADA telemetry, waterfall, executive UI) |
| `v7` | `scripts/build_tripo_stand_v7.py` | Vaulted 3D octagram filigree Mashrabiya geometry and architectural furniture detailing |
| `v8` | `scripts/build_tripo_stand_v8.py` | Angle-aware smooth shading + seamless PBR surface textures (`AgX` studio lighting) |
| `v9` | `scripts/build_tripo_stand_v9.py` | Multi-tier botanical leaf plants, articulated monitor arms/backpacks, espresso hardware & open laptops |
| **`v10` (Final)** | `scripts/build_tripo_stand_v10.py` | Dual-edge cyan halo rings, sculpted charcoal-pocket saddle touch table, floor glass steles, high-contrast NE city diorama, and `1920 × 1080` renders |

## Regenerating in Blender

```bash
"C:/Program Files/Blender Foundation/Blender 4.3/blender.exe" -b -P scripts/build_tripo_stand_v10.py
```
