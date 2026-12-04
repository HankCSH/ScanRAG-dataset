"""Step 1: write a HELIOS++ scene and survey XML file for each BIM object.

Input : work/helios/data/sceneparts/   OBJ parts exported from Blender with the
                                         Blender2Helios add-on, named <ID>_*.obj
Output: work/helios/data/scenes/<ID>.xml
        work/helios/data/surveys/<ID>.xml

The scanner and platform definitions (platforms.xml, scanners_tls.xml) are
copied from tls_configuration/ next to the scenes and surveys.

Usage: python 1_Helios_generate_xml.py [--classes Door Window]
"""
import argparse
import math
import shutil
import xml.etree.ElementTree as ET

from common import CLASSES, HELIOS_DATA, SCANNER_ANGLES, TLS_DIR, object_ids

SCENE_ID = "BIM_Retrieval_PCD"
SURVEY_NAME = "BIM_Retrieval_Embedding"

# Object placement: sceneparts are in millimetres; beams are raised to 3 m
SCALE = "0.0010000000474974513"
TRANSLATE = {"Beam": "0.0;0.0;3.0"}
DEFAULT_TRANSLATE = "0.0;0.0;0.0"

# Scanner: Riegl VZ-400 on a 1.5 m tripod, on a circle of 3.5 m radius
RADIUS_M = 3.5
HEIGHT_M = 1.5
SCANNER_SETTINGS = {
    "verticalAngleMin_deg": "-90",
    "verticalAngleMax_deg": "90",
    "headRotateStart_deg": "0",
    "headRotateStop_deg": "360",
    "trajectoryTimeInterval_s": "1.0",
    "verticalResolution_deg": "0.2",
    "horizontalResolution_deg": "0.2",
}
PULSE_FREQ_HZ = "100000"
SCAN_ANGLE_DEG = "50.0"


def write_xml(root, path):
    ET.indent(root, space="    ")
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="UTF-8", xml_declaration=True)


def scene_xml(object_id, cls, sceneparts):
    parts = sorted(p for p in sceneparts.rglob("*.obj")
                   if p.stem == object_id or p.stem.startswith(object_id + "_"))
    if not parts:
        raise FileNotFoundError(f"No sceneparts found for {object_id} in {sceneparts}")

    document = ET.Element("document")
    scene = ET.SubElement(document, "scene", {"id": SCENE_ID, "name": SCENE_ID})
    for p in parts:
        part = ET.SubElement(scene, "part")
        loader = ET.SubElement(part, "filter", {"type": "objloader"})
        ET.SubElement(loader, "param", {"type": "string", "key": "filepath", "value": str(p.resolve())})
        rotate = ET.SubElement(part, "filter", {"type": "rotate"})
        rot = ET.SubElement(rotate, "param", {"type": "rotation", "key": "rotation"})
        for axis in "xyz":
            ET.SubElement(rot, "rot", {"axis": axis, "angle_deg": "0.0"})
        translate = ET.SubElement(part, "filter", {"type": "translate"})
        ET.SubElement(translate, "param", {"type": "vec3", "key": "offset",
                                           "value": TRANSLATE.get(cls, DEFAULT_TRANSLATE)})
        scale = ET.SubElement(part, "filter", {"type": "scale"})
        ET.SubElement(scale, "param", {"type": "double", "key": "scale", "value": SCALE})
    return document


def survey_xml(object_id, cls):
    document = ET.Element("document")
    ET.SubElement(document, "scannerSettings", {
        "id": "profile1", "active": "true",
        "pulseFreq_hz": PULSE_FREQ_HZ, "scanAngle_deg": SCAN_ANGLE_DEG,
    })
    survey = ET.SubElement(document, "survey", {
        "defaultScannerSettings": "profile1",
        "name": SURVEY_NAME,
        "scene": f"../scenes/{object_id}.xml#{SCENE_ID}",
        "platform": "../platforms.xml#tripod",
        "scanner": "../scanners_tls.xml#riegl_vz400",
    })
    for angle in SCANNER_ANGLES[cls]:
        a = math.radians(angle)            # 0 deg at +Y, clockwise
        leg = ET.SubElement(survey, "leg")
        ET.SubElement(leg, "platformSettings", {
            "x": f"{RADIUS_M * math.sin(a):.2f}", "y": f"{RADIUS_M * math.cos(a):.2f}",
            "z": f"{HEIGHT_M:.1f}", "onGround": "false",
        })
        ET.SubElement(leg, "scannerSettings", {"template": "profile1", **SCANNER_SETTINGS})
    return document


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--classes", nargs="+", default=CLASSES, choices=CLASSES)
    args = parser.parse_args()

    HELIOS_DATA.mkdir(parents=True, exist_ok=True)
    for f in ["platforms.xml", "scanners_tls.xml"]:
        shutil.copy2(TLS_DIR / f, HELIOS_DATA / f)

    sceneparts = HELIOS_DATA / "sceneparts"
    for object_id in object_ids(args.classes):
        cls = object_id.split("_")[0]
        write_xml(scene_xml(object_id, cls, sceneparts), HELIOS_DATA / "scenes" / f"{object_id}.xml")
        write_xml(survey_xml(object_id, cls), HELIOS_DATA / "surveys" / f"{object_id}.xml")
        print(f"{object_id}: {len(SCANNER_ANGLES[cls])} scanner(s)")


if __name__ == "__main__":
    main()
