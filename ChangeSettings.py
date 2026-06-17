"""
Flask server for configuring the Dual Probe Task experiment.

Start via RunServer.bat or:  python ChangeSettings.py
Then open http://localhost:{PORT} in your browser.
"""

# ---- Change this to use a different port ----
PORT = 5001

import ast
import itertools
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import webbrowser

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = "dpt-config-server"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(BASE_DIR, "Settings.py")
DEFAULTS_PATH = os.path.join(BASE_DIR, "defaults", "Settings.py")
RUNEXPERIMENT_PATH = os.path.join(BASE_DIR, "RunExperiment.py")
VIDEOS_DIR = os.path.join(BASE_DIR, "Resources", "Videos")
IMAGES_DIR = os.path.join(BASE_DIR, "Resources", "Images")
PRACTICE_DIR = os.path.join(BASE_DIR, "Resources", "Practice")
LANGUAGE_PATH = os.path.join(BASE_DIR, "Resources", "Language", "language.json")

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp")


# ---------------------------------------------------------------------------
#  Concrete, plain-language examples shown under each field in the web UI.
#  Keyed by Config field name; fields without an entry simply show no example.
# ---------------------------------------------------------------------------

FIELD_EXAMPLES = {
    "demo": "Before any video, the participant first sees the number-pad mapping screen and practices identifying probes.",
    "practice": "The participant runs through the clips in Resources/Practice/ (e.g. Spider1.mp4 vs Butterfly1.mp4) before the real trials.",
    "feedback": "After each video pair a screen like \"Accuracy: 80%\" is shown for about 2 seconds.",
    "anti_sidedness": "If someone pressed left-side keys 90% of the time, they get a warning to balance their responses. Probe placement stays random.",
    "anti_sidedness_threshold": "0.7 warns when |left% \u2212 right%| exceeds 70% (e.g. 85% left vs 15% right).",
    "language": "\"en\" shows \"Accuracy\"; \"de\" shows \"Genauigkeit\".",
    "sessions": "Lets you tag a run as session 1, 2, \u2026 for the same participant ID.",
    "adjust_to_participant_capabilities": "Someone who keeps missing probes is offered slower, brighter probes each practice round until they can cope.",
    "modification": "In ABM training, probes in the target conditions are swapped for a blank grid so attention is steered away from them.",
    "modification_probability": "0.5 replaces the probe with the blank grid on roughly half of the eligible trials.",
    "modification_conditions": "['Spider'] means only Spider-condition videos get the modification grid.",
    "manual_condition_pairs": "[('Spider', 'Butterfly')] compares each Spider video against each Butterfly video.",
    "manual_video_order": "[('Spider1.mp4', 'Butterfly1.mp4')] plays those two clips side by side as one trial.",
    "video_divider_proportion": "8 \u2192 bar width = screen_width / 8 (about 240 px on a 1920-px-wide screen).",
    "audio": "On: plays Spider1.wav alongside Spider1.mp4.",
    "audio_creation": "On the first run, extracts Spider1.wav from Spider1.mp4 automatically.",
    "start_limit": "2000 means no probe can appear in the first 2 s of a video.",
    "end_limit": "500 keeps the last 0.5 s of a video probe-free.",
    "min_gap": "3000 forces at least 3 s between consecutive probes.",
    "probe_display_time": "0.2 shows each probe for about 200 ms.",
    "switch_limit": "1000 means the next probe cannot start until 1 s after a side switch.",
    "min_switch_gap": "2000 forces at least 2 s between successive switches.",
    "pause_number": "1 with 4 condition pairs \u2192 one break after the first 2 pairs.",
}


# ---------------------------------------------------------------------------
#  Video / condition scanning  (mirrors Script.py logic)
# ---------------------------------------------------------------------------

def scan_stimuli(folder, exts):
    """Scan *folder* for files ending in *exts* and return {condition: [filenames]}.

    Condition = letters before the first non-alphabetic character (matches Script.py).
    """
    by_condition = {}
    if not os.path.isdir(folder):
        return by_condition
    for fname in sorted(os.listdir(folder)):
        if not fname.lower().endswith(exts):
            continue
        condition = ""
        for ch in fname:
            if ch.isalpha():
                condition += ch
            else:
                break
        if not condition:
            condition = fname  # fallback: whole filename
        by_condition.setdefault(condition, []).append(fname)
    return by_condition


def scan_videos():
    """Scan Resources/Videos/ and return {condition: [filenames]}."""
    return scan_stimuli(VIDEOS_DIR, (".mp4",))


def scan_images():
    """Scan Resources/Images/ and return {condition: [filenames]}."""
    return scan_stimuli(IMAGES_DIR, IMAGE_EXTS)


# ---------------------------------------------------------------------------
#  MP4 duration  (used for the probe-count recommendation)
# ---------------------------------------------------------------------------

def _find_moov(f):
    """Walk the top-level MP4 boxes and return the raw bytes of the 'moov' box.

    Only box headers (and the small 'moov' box) are read; the large 'mdat'
    media payload is skipped, so this stays fast even for big videos.
    """
    while True:
        header = f.read(8)
        if len(header) < 8:
            return None
        size, box_type = struct.unpack(">I4s", header)
        if size == 1:                       # 64-bit extended size
            size = struct.unpack(">Q", f.read(8))[0]
            content = size - 16
        elif size == 0:                     # box runs to end of file
            content = -1
        else:
            content = size - 8
        if box_type == b"moov":
            return f.read() if content == -1 else f.read(content)
        if content == -1:
            return None
        f.seek(content, 1)


def get_video_duration_ms(path):
    """Return an MP4's duration in milliseconds by parsing its 'mvhd' box,
    or None if it can't be determined. Avoids heavy dependencies."""
    try:
        with open(path, "rb") as f:
            moov = _find_moov(f)
        if moov is None:
            return None
        idx = moov.find(b"mvhd")
        if idx == -1:
            return None
        version = moov[idx + 4]
        if version == 1:
            timescale = struct.unpack(">I", moov[idx + 24:idx + 28])[0]
            duration = struct.unpack(">Q", moov[idx + 28:idx + 36])[0]
        else:
            timescale = struct.unpack(">I", moov[idx + 16:idx + 20])[0]
            duration = struct.unpack(">I", moov[idx + 20:idx + 24])[0]
        if not timescale:
            return None
        return (duration / timescale) * 1000.0
    except (OSError, struct.error):
        return None


def scan_durations(folder):
    """Return {filename: duration_ms} for every readable MP4 in *folder*."""
    durations = {}
    if not os.path.isdir(folder):
        return durations
    for fname in sorted(os.listdir(folder)):
        if fname.lower().endswith(".mp4"):
            d = get_video_duration_ms(os.path.join(folder, fname))
            if d is not None:
                durations[fname] = round(d)
    return durations


# ---------------------------------------------------------------------------
#  Parse Settings.py
# ---------------------------------------------------------------------------

def parse_settings():
    """Read Settings.py and return a list of sections with their fields."""
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()

    sections = []
    current_section = None
    current_fields = []

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # ---- section header (# ========) ----
        if re.match(r"#\s*={10,}", stripped):
            j = i + 1
            title = None
            while j < len(lines):
                s = lines[j].strip()
                if re.match(r"#\s*={10,}", s):
                    j += 1
                    break
                if s.startswith("#") and len(s) > 2 and title is None:
                    candidate = s.lstrip("#").strip()
                    if candidate and not re.match(r"={5,}", candidate):
                        title = candidate
                j += 1
            if title:
                if current_section is not None:
                    sections.append({"title": current_section, "fields": current_fields})
                    current_fields = []
                current_section = title
            i = j
            continue

        # ---- dataclass field:  name: type = default ----
        m = re.match(r"    (\w+):\s*(.+?)\s*=\s*(.*)", line)
        if m:
            name = m.group(1)
            ftype = m.group(2).strip()
            default_str = m.group(3).rstrip("\n")

            # collect multi-line default
            open_c = default_str.count("(") + default_str.count("[")
            close_c = default_str.count(")") + default_str.count("]")
            while open_c > close_c and i + 1 < len(lines):
                i += 1
                default_str += "\n" + lines[i].rstrip("\n")
                open_c = default_str.count("(") + default_str.count("[")
                close_c = default_str.count(")") + default_str.count("]")

            raw_default = default_str.strip()

            # evaluate the actual Python value
            try:
                if "field(default_factory=" in raw_default:
                    lm = re.search(r"lambda:\s*(.+)\)\s*$", raw_default, re.DOTALL)
                    if lm:
                        value = ast.literal_eval(lm.group(1).strip())
                    else:
                        value = []
                else:
                    value = ast.literal_eval(raw_default)
            except (ValueError, SyntaxError):
                value = raw_default

            # collect docstring (triple-quoted string on the next line(s))
            doc = ""
            if i + 1 < len(lines) and '"""' in lines[i + 1]:
                i += 1
                doc_line = lines[i].strip()
                if doc_line.count('"""') >= 2:
                    doc = doc_line.replace('"""', "").strip()
                else:
                    doc = doc_line.replace('"""', "").strip()
                    while i + 1 < len(lines):
                        i += 1
                        dl = lines[i].strip()
                        if '"""' in dl:
                            doc += " " + dl.replace('"""', "").strip()
                            break
                        doc += " " + dl
            doc = doc.strip()

            # choose the right HTML input type
            if ftype == "bool":
                input_type = "checkbox"
            elif ftype == "int":
                input_type = "number_int"
            elif ftype == "float":
                input_type = "number_float"
            elif ftype == "str":
                if name == "language":
                    input_type = "select"
                elif name == "id_validation":
                    input_type = "id_validation"
                else:
                    input_type = "text"
            else:
                input_type = "textarea"

            display_value = repr(value) if input_type == "textarea" else value

            current_fields.append({
                "name": name,
                "type": ftype,
                "input_type": input_type,
                "value": value,
                "display_value": display_value,
                "raw": raw_default,
                "doc": doc,
            })

        i += 1

    if current_section and current_fields:
        sections.append({"title": current_section, "fields": current_fields})

    return sections


# ---------------------------------------------------------------------------
#  Write Settings.py
# ---------------------------------------------------------------------------

def save_settings(updates):
    """Replace field defaults in Settings.py with *updates* (name -> source str)."""
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        lines = f.readlines()

    new_lines = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"(    (\w+):\s*.+?=\s*)(.*)", line)
        if m and m.group(2) in updates:
            prefix = m.group(1)
            name = m.group(2)
            old_tail = m.group(3).rstrip("\n")

            # consume multi-line old default
            open_c = old_tail.count("(") + old_tail.count("[")
            close_c = old_tail.count(")") + old_tail.count("]")
            while open_c > close_c and i + 1 < len(lines):
                i += 1
                old_tail += "\n" + lines[i].rstrip("\n")
                open_c = old_tail.count("(") + old_tail.count("[")
                close_c = old_tail.count(")") + old_tail.count("]")

            new_lines.append(f"{prefix}{updates[name]}\n")
        else:
            new_lines.append(line)
        i += 1

    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        f.writelines(new_lines)


def apply_form(form):
    """Validate form inputs, convert to Python source, and write Settings.py.

    Returns a list of error strings (empty on success).
    """
    sections = parse_settings()
    updates = {}
    errors = []

    # Fields that are handled by the drag-and-drop UI (sent as JSON hidden inputs)
    drag_drop_fields = {
        "manual_condition_pairs",
        "manual_video_order",
        "modification_conditions",
    }

    for section in sections:
        for f in section["fields"]:
            name = f["name"]
            ftype = f["type"]
            raw = f["raw"]

            if name in drag_drop_fields:
                # These come as JSON from hidden inputs
                text = form.get(name, "").strip()
                if not text:
                    # Keep the existing value
                    continue
                try:
                    val = json.loads(text)
                    # Convert inner lists to tuples for pair fields
                    if name in ("manual_condition_pairs", "manual_video_order"):
                        val = [tuple(p) for p in val if isinstance(p, list)]
                    formatted = repr(val)
                    if "field(" in raw or isinstance(val, (list, dict)):
                        if isinstance(val, list) and len(val) == 0:
                            updates[name] = "field(default_factory=list)"
                        else:
                            updates[name] = f"field(default_factory=lambda: {formatted})"
                    else:
                        updates[name] = formatted
                except (ValueError, json.JSONDecodeError) as e:
                    errors.append(f"Invalid data for '{name}': {e}")
                continue

            if ftype == "bool":
                updates[name] = "True" if name in form else "False"

            elif ftype == "int":
                try:
                    updates[name] = str(int(form.get(name, "0")))
                except ValueError:
                    errors.append(f"Invalid integer for '{name}'")

            elif ftype == "float":
                try:
                    updates[name] = str(float(form.get(name, "0.0")))
                except ValueError:
                    errors.append(f"Invalid number for '{name}'")

            elif ftype == "str":
                updates[name] = f'"{form.get(name, "")}"'

            else:  # complex types (lists, tuples) NOT in drag_drop_fields
                text = form.get(name, "[]").strip()
                try:
                    val = ast.literal_eval(text)
                    formatted = repr(val)
                    if "field(" in raw or isinstance(val, (list, dict)):
                        if isinstance(val, list) and len(val) == 0:
                            updates[name] = "field(default_factory=list)"
                        else:
                            updates[name] = f"field(default_factory=lambda: {formatted})"
                    else:
                        updates[name] = formatted
                except (ValueError, SyntaxError) as e:
                    errors.append(f"Invalid Python expression for '{name}': {e}")

    if not errors:
        save_settings(updates)
    return errors


# ---------------------------------------------------------------------------
#  Pre-flight validation (run before launching the experiment)
# ---------------------------------------------------------------------------

def current_config_values():
    """Return {field_name: evaluated_value} for the saved Settings.py."""
    values = {}
    for section in parse_settings():
        for f in section["fields"]:
            values[f["name"]] = f["value"]
    return values


def valid_languages():
    """Return the set of language codes defined in language.json."""
    try:
        with open(LANGUAGE_PATH, "r", encoding="utf-8") as f:
            return set(json.load(f).keys())
    except (OSError, ValueError):
        return {"en", "de"}


def _count_video_pairs(values, by_condition):
    """Best-effort count of how many video pairs the run will produce."""
    try:
        if values.get("manual_video"):
            return len(values.get("manual_video_order") or [])
        if values.get("manual_condition"):
            cond_pairs = values.get("manual_condition_pairs") or []
        else:
            cond_pairs = list(itertools.combinations(sorted(by_condition.keys()), 2))
        total = 0
        for pair in cond_pairs:
            if len(pair) < 2:
                continue
            total += len(by_condition.get(pair[0], [])) * len(by_condition.get(pair[1], []))
        return total
    except Exception:
        return None


def validate_config():
    """Check the saved settings against the available stimuli and the
    experiment's hard requirements. Returns a list of plain-language error
    strings (empty if the experiment is safe to run)."""
    v = current_config_values()
    errors = []

    image_mode = bool(v.get("image_mode"))
    manual_condition = bool(v.get("manual_condition"))
    manual_video = bool(v.get("manual_video"))

    # --- mutually exclusive options that raise in Script.py ---
    if manual_condition and manual_video:
        errors.append(
            "Manual condition pairs and manual video order cannot both be on. "
            "Turn one of them off."
        )
    # --- probe timing hard requirement ---
    min_gap = v.get("min_gap", 0) or 0
    ktd = v.get("key_tracking_duration", 0) or 0
    vpd = v.get("video_pause_duration", 0) or 0
    required_gap = ktd * 1000 + vpd * 1000 + 0.4
    if min_gap < required_gap:
        errors.append(
            f"min_gap ({min_gap} ms) is too small. It must be at least "
            f"{required_gap:.0f} ms = key_tracking_duration ({ktd}s) + "
            f"video_pause_duration ({vpd}s). Raise min_gap or lower those two."
        )

    # --- language must exist in language.json ---
    langs = valid_languages()
    if v.get("language") not in langs:
        errors.append(
            f"Language '{v.get('language')}' is not available. Choose one of: "
            f"{', '.join(sorted(langs))}."
        )

    # --- stimuli must be present ---
    by_condition = scan_images() if image_mode else scan_videos()
    has_stimuli = any(by_condition.values())
    if image_mode:
        if not has_stimuli:
            errors.append("Image mode is on but no images were found in Resources/Images/.")
    else:
        if not has_stimuli:
            errors.append("No videos were found in Resources/Videos/. Add .mp4 files.")

    # --- enough conditions / non-empty manual lists ---
    if manual_condition and not (v.get("manual_condition_pairs") or []):
        errors.append("Manual condition pairs is on but the list is empty. Add at least one pair.")
    if manual_video and not (v.get("manual_video_order") or []):
        errors.append("Manual video order is on but the list is empty. Add at least one pair.")
    if not manual_condition and not manual_video and has_stimuli and len(by_condition) < 2:
        errors.append(
            "Automatic pairing needs at least two conditions (filenames that differ "
            "before their first digit, e.g. Spider1 vs Butterfly1)."
        )

    # --- modification on but nothing to modify ---
    if v.get("modification") and not (v.get("modification_conditions") or []):
        errors.append("Modification is on but no modification conditions are set.")

    # --- num_probes must fit the shortest video ---
    if not image_mode and has_stimuli:
        durations = scan_durations(VIDEOS_DIR)
        if durations and min_gap > 0:
            shortest = min(durations.values())
            usable = shortest - (v.get("start_limit", 0) or 0) - (v.get("end_limit", 0) or 0)
            max_probes = int(usable // min_gap) if usable > 0 else 0
            if v.get("num_probes", 0) > max_probes:
                errors.append(
                    f"num_probes ({v.get('num_probes')}) will not fit the shortest video "
                    f"({shortest} ms). At most {max_probes} probe(s) fit with the current "
                    f"min_gap / start_limit / end_limit. Lower num_probes or those limits."
                )
        # practice videos
        if v.get("practice"):
            p_durations = scan_durations(PRACTICE_DIR)
            if not p_durations:
                errors.append("Practice is on but no practice videos were found in Resources/Practice/.")
            elif min_gap > 0:
                shortest_p = min(p_durations.values())
                usable_p = shortest_p - (v.get("start_limit", 0) or 0) - (v.get("end_limit", 0) or 0)
                max_p = int(usable_p // min_gap) if usable_p > 0 else 0
                if v.get("practice_probes", 0) > max_p:
                    errors.append(
                        f"practice_probes ({v.get('practice_probes')}) will not fit the shortest "
                        f"practice video ({shortest_p} ms). At most {max_p} probe(s) fit."
                    )

    # --- pause must divide the trials evenly ---
    if v.get("pause"):
        pn = v.get("pause_number", 0) or 0
        if pn < 1:
            errors.append("Pause is on but pause_number is less than 1.")
        else:
            total = _count_video_pairs(v, by_condition)
            if total is not None and total > 0:
                chunks = pn + 1
                if total % chunks != 0:
                    errors.append(
                        f"pause_number ({pn}) does not split the {total} video pairs evenly "
                        f"into {chunks} blocks. Choose a pause_number so that "
                        f"{total} is divisible by (pause_number + 1)."
                    )

    return errors


# ---------------------------------------------------------------------------
#  Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    sections = parse_settings()
    videos_by_condition = scan_videos()
    all_videos = sorted(
        f for flist in videos_by_condition.values() for f in flist
    )
    conditions = sorted(videos_by_condition.keys())

    # Extract current condition pairs and video order from parsed settings
    current_condition_pairs = []
    current_video_order = []
    current_mod_conditions = []
    for section in sections:
        for f in section["fields"]:
            if f["name"] == "manual_condition_pairs":
                val = f["value"]
                if isinstance(val, list):
                    current_condition_pairs = val
            elif f["name"] == "manual_video_order":
                val = f["value"]
                if isinstance(val, list):
                    current_video_order = val
            elif f["name"] == "modification_conditions":
                val = f["value"]
                if isinstance(val, list):
                    current_mod_conditions = val

    experiment_durations = scan_durations(VIDEOS_DIR)
    practice_durations = scan_durations(PRACTICE_DIR)

    # Image-mode data: when image_mode is on, the web UI scans Resources/Images/
    # (and image files in Resources/Practice/) instead of the Videos folder. The
    # client picks which dataset to use live, based on the image_mode checkbox.
    images_by_condition = scan_images()
    all_images = sorted(f for flist in images_by_condition.values() for f in flist)
    image_conditions = sorted(images_by_condition.keys())
    practice_images = sorted(
        f for flist in scan_stimuli(PRACTICE_DIR, IMAGE_EXTS).values() for f in flist
    )

    return render_template(
        "settings.html",
        sections=sections,
        conditions=conditions,
        all_videos=all_videos,
        videos_by_condition=videos_by_condition,
        images_by_condition=images_by_condition,
        all_images=all_images,
        image_conditions=image_conditions,
        practice_images=practice_images,
        current_condition_pairs=json.dumps(current_condition_pairs),
        current_video_order=json.dumps(current_video_order),
        current_mod_conditions=json.dumps(current_mod_conditions),
        experiment_durations=json.dumps(experiment_durations),
        practice_durations=json.dumps(practice_durations),
        examples=FIELD_EXAMPLES,
    )


@app.route("/api/videos")
def api_videos():
    """Return video/condition data as JSON for the drag-and-drop UI."""
    videos_by_condition = scan_videos()
    return jsonify(videos_by_condition)


@app.route("/save", methods=["POST"])
def save():
    errors = apply_form(request.form)
    if errors:
        for e in errors:
            flash(e, "error")
    else:
        flash("Settings saved.", "success")
    return redirect(url_for("index"))


@app.route("/run", methods=["POST"])
def run_experiment():
    is_ajax = request.headers.get("X-Requested-With") == "DPTConfig"

    # Type/parse errors first (these also save Settings.py when clean) ...
    errors = apply_form(request.form)
    # ... then pre-flight checks against the stimuli and hard requirements.
    if not errors:
        errors = validate_config()

    if errors:
        if is_ajax:
            return jsonify({"ok": False, "errors": errors})
        for e in errors:
            flash(e, "error")
        return redirect(url_for("index"))

    runtime_py = os.path.join(BASE_DIR, "runtime", "python", "python.exe")
    python_exe = runtime_py if os.path.isfile(runtime_py) else sys.executable

    popen_kwargs = {"cwd": BASE_DIR}
    if sys.platform == "win32":
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_CONSOLE

    subprocess.Popen([python_exe, RUNEXPERIMENT_PATH], **popen_kwargs)
    flash("Experiment launched in a new window.", "success")
    if is_ajax:
        return jsonify({"ok": True})
    return redirect(url_for("index"))


@app.route("/reset", methods=["POST"])
def reset():
    """Restore Settings.py from the defaults folder."""
    if os.path.isfile(DEFAULTS_PATH):
        shutil.copy2(DEFAULTS_PATH, SETTINGS_PATH)
        flash("Settings reset to defaults.", "success")
    else:
        flash("No defaults file found in defaults/Settings.py", "error")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
#  Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    url = f"http://localhost:{PORT}"
    print(f"\n  Dual Probe Task - Settings Server")
    print(f"  Open {url} in your browser.\n")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(debug=False, port=PORT)