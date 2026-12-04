# -*- coding: utf-8 -*-
"""
Vectorworks 2026 - export per-object metadata, one JSON file per object.  (v3)

Layout it is built for:
    Data/1_vectorworks_obj/4_Chair/Chair_editor.vwx
    Data/1_vectorworks_obj/4_Chair/json/Chair_0.json, Chair_1.json, ...

Two modes (asked when the script starts; you click the objects AFTER running it):
  1 = ONE object: name the file (default = next free, e.g. Chair_5), then click it.
  2 = SEVERAL objects (a series): give prefix + start index once, then click the
      first object. After that, every run of the script exports ONE more object
      (no dialogs): run -> click -> prefix_1, run -> click -> prefix_2, ...
      Run the script and click EMPTY space to finish the series.
      (One click per run, because Vectorworks crashes when a script asks for
       a second click from inside the first click.)

What is exported for each object:
  - Plug-in object data (doors, windows, columns, structural members ...):
    plug-in name, STYLE (樣式), every parameter with its universal name AND its
    localized label as shown in the Object Info palette.
  - All attached records, records on the symbol definition (Revit family data),
    and plug-in objects / symbols / records nested inside symbols and groups.
  - "summary": one flat {label: value} dictionary of everything above, with
    "樣式" first, for easy use in the RAG prompts.
  - IFC entity, class, layer, dimensions, 3D centre.

How to run: Resource Manager > New Resource > Script, language Python,
paste this file, double-click the script in the Script Palette.
"""
import vs
import os
import re
import json
import datetime

# ---------------- settings ----------------
OUTPUT_SUBFOLDER = "json"     # created next to the .vwx file
SET_VW_NAME = False           # True: also write the file name into the object's Name field
MAX_DEPTH = 6                 # how deep to look inside symbols / groups
MAX_NESTED_OBJECTS = 3000     # safety limit per exported object
STYLE_LABEL = u"樣式"
# Extra keys added to "summary" (in your name_map.md wording), placed right after 樣式.
# universal parameter name -> key
KEY_ALIASES = [
    ("ProfileShape", u"形狀"),    # structural member: 剖面形态 (宽凸缘, 槽道, ...)
    ("ProfileSize", u"大小"),     # structural member: 剖面大小 (W12 x 30, ...)
    ("ProfileSeries", u"系列"),   # structural member: 剖面序列 (AISC ...)
]
HIDDEN_PREFIX = "__NNA"           # Vectorworks-internal parameters, left out of "summary"
# ------------------------------------------

TYPE_NAMES = {
    3: "Rectangle", 4: "Oval", 5: "Polygon", 11: "Group", 15: "Symbol",
    16: "Symbol Definition", 21: "Polyline", 24: "Extrude", 25: "3D Polygon",
    40: "Mesh", 68: "Wall", 71: "Generic Solid", 84: "Solid", 86: "Plug-in Object",
    89: "Round Wall", 95: "Viewport",
}


# ---------------- small helpers ----------------
def safe(fn, *args, default=None):
    """Call a vs function by name (or callable). Missing in this version or
    failing -> default, never an exception."""
    try:
        if isinstance(fn, str):
            fn = getattr(vs, fn, None)
            if fn is None:
                return default
        r = fn(*args)
        return default if r is None else r
    except Exception:
        return default


def unwrap(r):
    """vs functions sometimes return (ok, value); normalise to value or None."""
    if isinstance(r, tuple):
        if len(r) >= 2 and r[0] is False:
            return None
        return r[-1]
    return r


def text(v):
    v = unwrap(v)
    if v is None:
        return ""
    return v if isinstance(v, str) else str(v)


def get_uuid(h):
    for name in ("GetObjectUuid", "GetObjectUUID", "GetObjectUUIDN"):
        v = text(safe(name, h))
        if v:
            return v
    return ""


def to_posix(path):
    """Mac HFS path (Macintosh HD:Users:...) -> POSIX if needed."""
    if path and os.sep == "/" and ":" in path and "/" not in path:
        r = safe("ConvertHSF2PosixPath", path)
        if isinstance(r, tuple) and len(r) == 2 and r[0]:
            return r[1]
        if isinstance(r, str) and r:
            return r
    return path


def document_info():
    fname = text(safe("GetFName"))
    full = to_posix(text(safe("GetFPathName")))
    folder = os.path.dirname(full) if os.path.splitext(full)[1] else full
    if not folder or not os.path.isdir(folder):
        folder = os.path.join(os.path.expanduser("~"), "Desktop")
    return folder, fname


def sanitize(s):
    s = re.sub(r'[\\/:*?"<>|\s]+', "_", str(s)).strip("_.")
    return s[:120]


def ask(prompt, default):
    r = safe("StrDialog", prompt, default, default=None)
    if safe("DidCancel", default=False) or r is None:
        return None
    return str(r).strip()


def default_prefix(vwx_name, folder):
    stem = os.path.splitext(vwx_name or "")[0]
    stem = re.split(r"_editor", stem, flags=re.I)[0].strip("_ ")
    if not stem:
        stem = re.sub(r"^\d+_", "", os.path.basename(folder))
    return sanitize(stem) or "object"


def next_free_index(out_dir, prefix):
    pat = re.compile(r"^%s_(\d+)\.json$" % re.escape(prefix), re.I)
    used = []
    if os.path.isdir(out_dir):
        for f in os.listdir(out_dir):
            m = pat.match(f)
            if m:
                used.append(int(m.group(1)))
    return max(used) + 1 if used else 0


# ---------------- data readers ----------------
def read_records(h, skip=()):
    """Attached records (not the plug-in's own parametric record)."""
    out = {}
    n = safe("NumRecords", h, default=0) or 0
    for i in range(1, n + 1):
        rec = safe("GetRecord", h, i)
        if not rec:
            continue
        rname = text(safe("GetName", rec)) or "record_%d" % i
        if rname in skip:
            continue
        fields = {}
        nf = safe("NumFields", rec, default=0) or 0
        for j in range(1, nf + 1):
            fld = text(safe("GetFldName", rec, j))
            if fld:
                fields[fld] = text(safe("GetRField", h, rname, fld))
        out[rname] = fields
    return out


def read_plugin(h):
    """Plug-in object: name, style (樣式) and all parameters with OIP labels."""
    prec = safe("GetParametricRecord", h)
    if not prec:
        return None
    pname = text(safe("GetName", prec))
    if not pname:
        return None
    info = {
        "plugin": pname,
        "plugin_localized": text(safe("GetLocalizedPluginName", pname)) or pname,
        "style": text(safe("GetPluginStyle", h)),
        "parameters": {},            # universal name -> value
        "parameters_localized": {},  # label shown in the Object Info palette -> value
    }
    nf = safe("NumFields", prec, default=0) or 0
    for j in range(1, nf + 1):
        fld = text(safe("GetFldName", prec, j))
        if not fld:
            continue
        val = text(safe("GetRField", h, pname, fld))
        info["parameters"][fld] = val
        label = text(safe("GetLocalizedPluginParameter", pname, fld)) or fld
        if label in info["parameters_localized"] and info["parameters_localized"][label] != val:
            label = "%s (%s)" % (label, fld)
        info["parameters_localized"][label] = val
    return info


class Walker(object):
    """Describes an object and everything with data inside it."""

    def __init__(self):
        self.count = 0
        self.visited_defs = set()

    def describe(self, h, depth=0):
        self.count += 1
        t = safe("GetTypeN", h, default=-1)
        node = {"type_code": t, "type_name": TYPE_NAMES.get(t, "Other")}
        name = text(safe("GetName", h))
        if name:
            node["vw_name"] = name

        pio = read_plugin(h) if t == 86 else None
        if pio:
            node["plugin_object"] = pio
        recs = read_records(h, skip=(pio["plugin"],) if pio else ())
        if recs:
            node["records"] = recs

        if depth < MAX_DEPTH and self.count < MAX_NESTED_OBJECTS:
            if t == 15:
                sym = text(safe("GetSymName", h))
                node["symbol_name"] = sym
                d = self.describe_definition(sym, depth + 1)
                if d:
                    node["symbol_definition"] = d
            elif t in (11, 68, 89):  # group, wall (inserted doors/windows)
                kids = self.walk(safe("FInGroup", h), depth + 1)
                if kids:
                    node["contents"] = kids
        return node

    def describe_definition(self, sym, depth):
        if not sym or sym in self.visited_defs:
            return None
        self.visited_defs.add(sym)
        d = safe("GetObject", sym)
        if not d:
            return None
        out = {"symbol_name": sym}
        recs = read_records(d)
        if recs:
            out["records"] = recs
        kids = self.walk(safe("FInSymDef", d), depth)
        if kids:
            out["contents"] = kids
        return out

    def walk(self, first, depth):
        kids, obj = [], first
        while obj and self.count < MAX_NESTED_OBJECTS:
            node = self.describe(obj, depth)
            if has_data(node):
                kids.append(node)
            obj = safe("NextObj", obj)
        return kids


def has_data(node):
    return any(k in node for k in
               ("plugin_object", "records", "symbol_definition", "contents", "symbol_name"))


def build_summary(node, summary=None):
    """Flatten styles, parameters and records into {label: value}."""
    if summary is None:
        summary = {}
    pio = node.get("plugin_object")
    if pio:
        if pio.get("style") and STYLE_LABEL not in summary:
            summary[STYLE_LABEL] = pio["style"]
        for uni, key in KEY_ALIASES:
            v = pio.get("parameters", {}).get(uni)
            if v not in ("", None):
                summary.setdefault(key, v)
        summary.setdefault("plugin", pio.get("plugin_localized") or pio.get("plugin"))
        for k, v in pio.get("parameters_localized", {}).items():
            if v not in ("", None) and not k.startswith(HIDDEN_PREFIX):
                summary.setdefault(k, v)
    for rname, fields in node.get("records", {}).items():
        for k, v in fields.items():
            if v not in ("", None):
                summary.setdefault(k, v)
    sd = node.get("symbol_definition")
    if sd:
        summary.setdefault("symbol_name", sd.get("symbol_name"))
        build_summary(sd, summary)
    for kid in node.get("contents", []):
        build_summary(kid, summary)
    return summary


def find_style(node):
    pio = node.get("plugin_object")
    if pio and pio.get("style"):
        return pio["style"]
    for sub in [node.get("symbol_definition") or {}] + node.get("contents", []):
        s = find_style(sub) if sub else ""
        if s:
            return s
    return ""


def ifc_info(h):
    entity = text(safe("IFC_GetIFCEntity", h))
    if not entity:
        return None
    attrs = {}
    for p in ("GlobalId", "Name", "Description", "ObjectType", "Tag", "PredefinedType"):
        v = text(safe("IFC_GetEntityProp", h, p))
        if v:
            attrs[p] = v
    return {"entity": entity, "attributes": attrs}


def geometry_info(h):
    g = {}
    units = safe("GetUnits")
    if isinstance(units, tuple) and len(units) >= 5:
        g["units"] = units[4]
    dims = safe("Get3DInfo", h)
    if isinstance(dims, tuple) and len(dims) == 3:
        g["height"], g["width"], g["depth"] = dims
    try:
        (x, y), z = safe("Get3DCntr", h)
        g["center_3d"] = [x, y, z]
    except Exception:
        pass
    return g


def object_metadata(h, object_id, ctx):
    node = Walker().describe(h)
    summary = build_summary(node)
    first = [STYLE_LABEL] + [key for _, key in KEY_ALIASES]   # 樣式, 形狀, 大小 ... first
    summary = dict([(k, summary.pop(k)) for k in first if k in summary] + list(summary.items()))
    layer = safe("GetLayer", h)
    data = {
        "object_id": object_id,
        "category": re.sub(r"^\d+_", "", ctx["category_folder"]),
        "category_folder": ctx["category_folder"],
        "source_file": ctx["vwx_name"],
        "style": find_style(node),
        "summary": summary,
        "uuid": get_uuid(h),
        "class": text(safe("GetClass", h)),
        "layer": text(safe("GetLName", layer)) if layer else "",
        "geometry": geometry_info(h),
    }
    data.update(node)  # type, plug-in data, records, symbol definition, contents
    ifc = ifc_info(h)
    if ifc:
        data["ifc"] = ifc
    data["exported_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    return data


# ---------------- writing ----------------
def write_json(h, fname, ctx):
    """Write one object. No dialogs here: this also runs inside click callbacks."""
    data = object_metadata(h, fname, ctx)
    os.makedirs(ctx["out_dir"], exist_ok=True)
    with open(os.path.join(ctx["out_dir"], fname + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    if SET_VW_NAME:
        safe("SetName", h, fname)
    return fname + ".json"


def exists(ctx, fname):
    return os.path.exists(os.path.join(ctx["out_dir"], fname + ".json"))


def pick_at(pt):
    """Object under the clicked point."""
    tries = [(pt,)]
    if isinstance(pt, (tuple, list)) and len(pt) >= 2:
        tries.append((pt[0], pt[1]))
    for args in tries:
        h = safe("PickObject", *args)
        if h:
            return h
    return None


def finish(ctx, written):
    safe("ClrMessage")
    if written:
        safe("AlrtDialog", "Exported %d JSON file(s) to:\n%s\n\n%s" % (
            len(written), ctx["out_dir"], "\n".join(written[:40])))
    else:
        safe("AlrtDialog", "Nothing was exported.")


def has_getpt():
    if getattr(vs, "GetPt", None) is None:
        safe("AlrtDialog", "Clicking objects is not supported here (vs.GetPt is missing).")
        return False
    return True


# ---------------- mode 1: one object ----------------
ONE = {}


def export_one(ctx):
    default = "%s_%d" % (ctx["prefix"], next_free_index(ctx["out_dir"], ctx["prefix"]))
    base = ask("JSON file name (match the OBJ):", default)
    fname = sanitize(base or "")
    if not fname or fname.lower() == "none":
        return
    if exists(ctx, fname) and not safe("YNDialog", "%s.json already exists. Overwrite?" % fname,
                                       default=False):
        return
    if not has_getpt():
        return
    ONE.clear()
    ONE.update(ctx=ctx, fname=fname)
    safe("Message", "Click the object to export as %s.json  (Esc to cancel)" % fname)
    vs.GetPt(on_click_one)


def on_click_one(pt):
    h = pick_at(pt)
    if not h:
        safe("ClrMessage")
        safe("AlrtDialog", "No object under the click. Nothing was exported.")
        return
    finish(ONE["ctx"], [write_json(h, ONE["fname"], ONE["ctx"])])


# ---------------- mode 2: several objects, one click per run ----------------
# Vectorworks crashes if a new click is requested from inside a click callback,
# so a series is stored in a small session file next to the .vwx and every run
# of the script exports exactly ONE clicked object (like mode 1, no dialogs).
SESSION = {}


def session_path(ctx):
    return os.path.join(ctx["folder"], ".vw_json_export_session.json")


def load_session(ctx):
    try:
        with open(session_path(ctx), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_session(ctx, sess):
    with open(session_path(ctx), "w", encoding="utf-8") as f:
        json.dump(sess, f, ensure_ascii=False, indent=2)


def end_session(ctx):
    try:
        os.remove(session_path(ctx))
    except Exception:
        pass


def session_name(ctx, sess):
    while not sess["overwrite"] and exists(ctx, "%s_%d" % (sess["prefix"], sess["idx"])):
        sess["idx"] += 1
    return "%s_%d" % (sess["prefix"], sess["idx"])


def start_series(ctx):
    prefix = ask("File name prefix (files will be prefix_0, prefix_1, ...):", ctx["prefix"])
    prefix = sanitize(prefix or "")
    if not prefix:
        return
    start = ask("Start index:", str(next_free_index(ctx["out_dir"], prefix)))
    if start is None:
        return
    try:
        start = int(start)
    except ValueError:
        safe("AlrtDialog", "Start index must be a number.")
        return
    overwrite = True
    if next_free_index(ctx["out_dir"], prefix) > start:
        overwrite = bool(safe("YNDialog",
            "Some %s_N.json files from index %d already exist.\n"
            "Yes = overwrite them\nNo = keep them and skip to the next free numbers"
            % (prefix, start), default=False))
    sess = {"prefix": prefix, "idx": start, "overwrite": overwrite, "written": [], "seen": []}
    save_session(ctx, sess)
    continue_series(ctx, sess)


def continue_series(ctx, sess):
    if not has_getpt():
        return
    name = session_name(ctx, sess)
    last = (" Last saved: %s." % sess["written"][-1]) if sess["written"] else ""
    safe("Message", "SERIES %s: %d saved.%s  Click object for %s.json  |  "
         "click EMPTY space to finish the series" % (sess["prefix"], len(sess["written"]), last, name))
    SESSION.clear()
    SESSION.update(ctx=ctx, sess=sess, name=name)
    vs.GetPt(on_click_series)


def on_click_series(pt):
    # Same work as mode 1's callback: pick, write, done. No new click requested.
    ctx, sess = SESSION["ctx"], SESSION["sess"]
    h = pick_at(pt)
    if not h:
        end_session(ctx)
        finish(ctx, sess["written"])
        return
    key = get_uuid(h)
    if key and key in sess["seen"]:
        safe("ClrMessage")
        return                                  # same object clicked twice: ignored
    fname = write_json(h, SESSION["name"], ctx)
    sess["written"].append(fname)
    if key:
        sess["seen"].append(key)
    sess["idx"] += 1
    save_session(ctx, sess)
    safe("ClrMessage")


# ---------------- main ----------------
def main():
    folder, vwx_name = document_info()
    ctx = {
        "folder": folder,
        "vwx_name": vwx_name,
        "category_folder": os.path.basename(folder),
        "out_dir": os.path.join(folder, OUTPUT_SUBFOLDER),
        "prefix": default_prefix(vwx_name, folder),
    }
    sess = load_session(ctx)
    if sess:                       # a series is running: just export the next object
        continue_series(ctx, sess)
        return
    mode = ask("Mode:\n1 = export ONE object (you name the file)\n"
               "2 = export SEVERAL objects in click order (prefix_0, prefix_1, ...)", "1")
    if mode is None:
        return
    if mode.strip() == "2":
        start_series(ctx)
    else:
        export_one(ctx)


main()
