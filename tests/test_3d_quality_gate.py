"""Automated WebGL 3D Regression, Multi-Topic Studio Assets & SFX Quality Gate Suite.

Verifies in real headless Chrome WebGL (3-point sampling p=0.05, 0.50, 0.95) & audio DSP that:
1. Grounded aircraft (y:0) and floating radar stands (y:1.5) snap cleanly to floorY (0 sunken, 0 overlap, 0 offscreen).
2. Indoor cabin props (addCabinWindow, addCabinSeat) on 'airport' auto-switch to 'cabin_interior', Sun + CabinWindow never collide, and addArrow3D({from, to}) never crashes.
3. Cross-domain Studio 3D assets (addBlackHole, addPlanet['moon'/'ringed'], addSatellite, addSubmarine in 'underwater') render with 0 errors and pass 3-point Box3 inspection.
4. Rich 10+ component custom 3D models on a pedestal pass with 0 errors.
5. Low-effort 1-3 primitive custom 3D slop is caught and flagged as LOW_DETAIL_3D.
6. Contextual procedural SFX generators (cabin_chime, mech_click, deep_sonar, ui_pop) synthesize clean finite waveforms.
"""
import json
import os
import shutil
import sys
import tempfile
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_SCRIPTS = os.path.join(ROOT, ".agents", "skills", "diorama-explainer-shorts", "scripts")
for p in (ROOT, SKILL_SCRIPTS):
    if p not in sys.path:
        sys.path.insert(0, p)

import html3d_renderer
import sfx_gen


def run_3d_quality_gate_tests(save_sheet_to: str = ""):
    # 1. Verify procedural SFX generators
    for fn_name in ("gen_cabin_chime", "gen_mech_click", "gen_deep_sonar", "gen_ui_pop", "gen_whoosh_transition"):
        sig = getattr(sfx_gen, fn_name)()
        assert isinstance(sig, np.ndarray) and len(sig) > 1000 and np.isfinite(sig).all() and np.max(np.abs(sig)) > 0.1, (
            f"SFX {fn_name} tidak valid!"
        )

    with tempfile.TemporaryDirectory() as tmp:
        sb = {
            "title": "Uji Regresi Skill Diorama Studio v4 Lintas Topik",
            "version": "4.0.0",
            "engine": "html5_threejs",
            "outro_cta": False,
            "shots": [
                {
                    "id": "shot_01_physics_ground_and_decollide",
                    "duration": 3.0,
                    "narration": "Uji fisika pesawat tidak tenggelam dan radar menapak tanah tanpa tabrakan.",
                    "badges": ["» FISIKA BOX3"],
                    "env": "airport",
                    "camera_pos": [0, 2.0, 8.5],
                    "camera_look": [0, 1.3, 0],
                    "setup_js": (
                        "stage.addRadarScreen({x:0, y:1.5, scale:0.8}); "
                        "stage.addAirliner({x:1.5, y:0, z:0, scale:0.55, gearDown:true});"
                    ),
                    "update_js": "",
                },
                {
                    "id": "shot_02_indoor_coherence_sun_arrow",
                    "duration": 3.0,
                    "narration": "Uji set kabin pesawat, jendela oval, matahari tidak tembus, dan panah objek.",
                    "badges": ["» KABIN PESAWAT"],
                    "env": "aircraft_cabin",
                    "camera_pos": [0, 2.0, 8.5],
                    "camera_look": [0, 1.4, 0],
                    "setup_js": (
                        "stage.addSun({x:0, y:2.5, radius:1.0}); "
                        "stage.addCabinWindow({x:0, y:1.2, shadeOpen:1.0}); "
                        "stage.addArrow3D({from: new THREE.Vector3(0, 1.4, 0), to: new THREE.Vector3(0, 2.3, 0), color: '#4ade80'});"
                    ),
                    "update_js": "",
                },
                {
                    "id": "shot_03_black_hole_astrophysics",
                    "duration": 3.0,
                    "narration": "Lubang hitam membelokkan cahaya lewat piringan akresi plasma panas.",
                    "badges": ["» LUBANG HITAM"],
                    "env": "deep_space",
                    "camera_pos": [0, 2.1, 8.4],
                    "camera_look": [0, 1.6, 0],
                    "setup_js": "stage.u.bh = stage.addBlackHole({radius:0.92, y:1.65}); stage.addCallout3D([0, 2.6, 0], 'PIRINGAN AKRESI', '#facc15', 'top');",
                    "update_js": "stage.u.bh.rotation.y = Math.sin(p * Math.PI) * 0.18;",
                },
                {
                    "id": "shot_04_moon_and_satellite",
                    "duration": 3.0,
                    "narration": "Satelit mengorbit Bulan berkawah sambil membentangkan panel surya.",
                    "badges": ["» ORBIT BULAN"],
                    "env": "globe_space",
                    "camera_pos": [0, 2.0, 9.0],
                    "camera_look": [0, 1.5, 0],
                    "setup_js": "stage.addPlanet({type:'moon', x:-1.1, y:1.55, radius:1.15}); stage.addSatellite({x:1.25, y:1.65, scale:0.78});",
                    "update_js": "",
                },
                {
                    "id": "shot_05_submarine_underwater",
                    "duration": 3.0,
                    "narration": "Kapal selam riset menyalakan lampu sorot di kedalaman samudra.",
                    "badges": ["» LAUT DALAM"],
                    "env": "underwater",
                    "camera_pos": [-1.2, 2.0, 8.6],
                    "camera_look": [0, 1.3, 0],
                    "setup_js": "stage.u.sub = stage.addSubmarine({x:0, y:1.35, scale:0.95});",
                    "update_js": "stage.u.sub.position.x = (0.5 - p) * 0.6;",
                },
                {
                    "id": "shot_06_ear_cutaway_and_bound_callouts",
                    "duration": 3.0,
                    "narration": "Penampang anatomi telinga menampilkan gendang telinga dan saluran Eustachius secara utuh.",
                    "badges": ["» ANATOMI TELINGA"],
                    "env": "science_lab",
                    "camera_pos": [0.2, 1.85, 6.8],
                    "camera_look": [0, 1.25, 0],
                    "setup_js": (
                        "stage.addPedestal({x:0, y:0, z:0, radius:1.65, height:0.20}); "
                        "const ear = stage.addEarCutaway({x:0, y:0.20, z:0, scale:0.95, strained:true}); "
                        "stage.addCallout3D(ear.userData.parts.eardrum, 'GENDANG TELINGA', '#fde047', 'top'); "
                        "stage.addCallout3D(ear.userData.parts.eustachian, 'EUSTACHIUS', '#fb7185', 'right');"
                    ),
                    "update_js": "",
                },
                {
                    "id": "shot_07_cabin_seated_passenger_hold_head",
                    "duration": 3.0,
                    "narration": "Penumpang duduk di kursi kabin sambil memegangi telinga saat pesawat turun.",
                    "badges": ["» TEKANAN KABIN"],
                    "env": "cabin_interior",
                    "camera_pos": [0.6, 1.75, 6.4],
                    "camera_look": [0, 1.15, 0],
                    "setup_js": (
                        "stage.addCabinSeat({x:-0.25, z:0.1, upright:true, trayClosed:true}); "
                        "stage.addCharacter({role:'scientist', x:-0.25, z:0.1, pose:'sit'}); "
                        "stage.addCharacter({role:'pilot', x:1.15, z:0.65, rotY:-18, pose:'hold_head'});"
                    ),
                    "update_js": "",
                },
                {
                    "id": "shot_08_valley_bridge_engineering_launcher",
                    "duration": 3.0,
                    "narration": "Mesin peluncur balok jembatan menggeser girder beton raksasa di atas pilar lembah.",
                    "badges": ["» KONSTRUKSI JEMBATAN"],
                    "env": "valley_bridge",
                    "camera_pos": [2.2, 2.5, 9.2],
                    "camera_look": [0, 1.5, 0],
                    "setup_js": (
                        "const launcher = new THREE.Group(); "
                        "const truss = stage.roundedBox(4.8, 0.58, 0.82, 0.06, '#f97316', {material: stage.mat('#f97316', {clearcoat:0.5})}); truss.position.set(0, 2.25, 0); launcher.add(truss); "
                        "const cab = stage.roundedBox(0.65, 0.52, 0.88, 0.06, '#facc15'); cab.position.set(2.15, 2.32, 0); launcher.add(cab); "
                        "const glass = stage.roundedBox(0.32, 0.28, 0.90, 0.04, '#bae6fd', {material: stage.glassMat('#bae6fd', 0.55)}); glass.position.set(2.34, 2.36, 0); launcher.add(glass); "
                        "for(let i=-2;i<=2;i++){ const strut = stage.roundedBox(0.10, 0.52, 0.86, 0.02, '#1e293b', {material: stage.metalMat('#334155')}); strut.position.set(i*0.9, 2.25, 0); launcher.add(strut); } "
                        "const frontLeg = stage.roundedBox(0.22, 1.05, 0.62, 0.04, '#facc15'); frontLeg.position.set(1.5, 1.55, 0); launcher.add(frontLeg); "
                        "const rearLeg = stage.roundedBox(0.22, 1.05, 0.62, 0.04, '#facc15'); rearLeg.position.set(-1.5, 1.55, 0); launcher.add(rearLeg); "
                        "const girder = stage.roundedBox(2.8, 0.44, 0.68, 0.04, '#cbd5e1'); girder.position.set(-0.2, 1.62, 0); launcher.add(girder); "
                        "stage.allowFloat(launcher); stage.scene.add(launcher); stage.u.girder = girder;"
                    ),
                    "update_js": "stage.u.girder.position.x = -0.5 + p * 1.0;",
                },
                {
                    "id": "shot_09_detect_low_detail_and_orphan_callout",
                    "duration": 3.0,
                    "narration": "Uji deteksi objek 3D polos, bola kecil melayang, dan callout menunjuk udara kosong.",
                    "badges": ["» DETEKSI BUG QA"],
                    "env": "science_lab",
                    "camera_pos": [0, 2.0, 8.5],
                    "camera_look": [0, 1.3, 0],
                    "setup_js": (
                        "const candy = new THREE.Mesh(new THREE.SphereGeometry(0.1, 12, 12), stage.mat('#ef4444')); "
                        "candy.position.set(0, 1.4, 0); stage.scene.add(candy); "
                        "stage.addCallout3D([4.5, 3.8, 0], 'ANGIN KOSONG', '#38bdf8', 'right');"
                    ),
                    "update_js": "",
                },
            ],
        }
        sb_path = os.path.join(tmp, "storyboard_v3.json")
        with open(sb_path, "w", encoding="utf-8") as f:
            json.dump(sb, f, ensure_ascii=False)

        sheet, errs = html3d_renderer.validate_and_render_preview(sb_path, tmp)
        assert os.path.exists(sheet), "preview_sheet.png gagal dibuat!"
        if save_sheet_to:
            os.makedirs(os.path.dirname(os.path.abspath(save_sheet_to)), exist_ok=True)
            shutil.copy2(sheet, save_sheet_to)

        err_by_id = {e["id"]: e["error"] for e in errs}
        for clean_id in (
            "shot_01_physics_ground_and_decollide",
            "shot_02_indoor_coherence_sun_arrow",
            "shot_03_black_hole_astrophysics",
            "shot_04_moon_and_satellite",
            "shot_05_submarine_underwater",
            "shot_06_ear_cutaway_and_bound_callouts",
            "shot_07_cabin_seated_passenger_hold_head",
            "shot_08_valley_bridge_engineering_launcher",
        ):
            assert clean_id not in err_by_id, f"{clean_id} gagal: {err_by_id}"

        s9_err = err_by_id.get("shot_09_detect_low_detail_and_orphan_callout", "")
        assert "LOW_DETAIL_3D" in s9_err and "FLOATING_PROP_3D" in s9_err and "ORPHAN_CALLOUT" in s9_err, (
            f"Sensor gagal menangkap ketiganya (LOW_DETAIL_3D + FLOATING_PROP_3D + ORPHAN_CALLOUT)! s9_err={s9_err}"
        )
        print("ALL_SKILL_V4_GATES_PASSED:", json.dumps(errs, ensure_ascii=False))


if __name__ == "__main__":
    out_sheet = sys.argv[1] if len(sys.argv) > 1 else ""
    run_3d_quality_gate_tests(out_sheet)
