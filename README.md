# DPTCore - Open Dual-Probe Task

A PsychoPy-based implementation of the Dual Probe Task for attention bias research, based on the work of Ben Grafton, Stephanie Teng, and Colin MacLeod (2021). See [https://doi.org/10.1016/j.brat.2021.103805](https://doi.org/10.1016/j.brat.2021.103805).

Participants view two simultaneously presented videos (or images) while 3x3 pattern probes appear at random intervals. They identify the probes using the number pad, providing a measure of attentional allocation between stimulus categories.

## Mission

The Open Dual-Probe Task exists to make the Dual Probe Task **easy to access and run**. The goal is a reliable, ready-to-use implementation that researchers can pick up with a low technical entry barrier, no Python setup on Windows, and a browser-based settings UI, and sensible defaults.

## Quick Start (Windows)

**No Python installation required.** The experiment includes everything needed to run.

1. Download or clone this repository
2. Double-click **`RunExperiment.bat`**

On first launch, the script automatically downloads and configures a portable Python environment with all dependencies (~500 MB, one-time only). Subsequent launches start immediately.

### Manual Setup (Optional)

If you prefer to run the setup step separately:

1. Run `setup.bat` (one-time)
2. Run `RunExperiment.bat` (each time)

## macOS / Linux

The `.bat` launchers and the bundled portable Python are Windows-only, but the experiment code itself is cross-platform. To run it on macOS or Linux you manage Python and the dependencies yourself:

1. Install **Python 3** (a [Conda](https://docs.conda.io/) environment or the official [PsychoPy](https://www.psychopy.org/download.html) install is recommended — PsychoPy can be awkward to install via plain `pip`).
2. From the project folder, install the dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Run the scripts directly (instead of the `.bat` files):
   ```
   python ChangeSettings.py     # opens the settings web UI at http://localhost:5001
   python RunExperiment.py      # runs the experiment
   ```

**macOS notes**

- On Apple Silicon, `wxPython` (a PsychoPy dependency) can be tricky to install — prefer the Conda or official PsychoPy route over `pip`.
- Video playback may require the `ffpyplayer` backend (`pip install ffpyplayer`); verify the dual videos actually render before collecting data.
- A keyboard with a number pad is still required for probe responses.

## Project Structure

```
DPTCore/
├── RunExperiment.bat              <- Double-click to run the experiment
├── RunExperiment.py               <- Entry point: loads Settings.py and runs the experiment
├── ChangeSettings.bat             <- Double-click to edit settings in your browser
├── ChangeSettings.py              <- Flask settings server (web UI)
├── setup.bat                      <- Environment setup (called automatically)
├── Settings.py                    <- Experiment parameters (edit this)
├── Script.py                      <- Core experiment logic
├── requirements.txt               <- Python package dependencies
├── defaults/
│   └── Settings.py                <- Factory defaults (used by the web UI "Reset" button)
├── templates/
│   └── settings.html              <- Web UI template
│
├── Resources/
│   ├── Videos/                    <- Place experiment videos here (.mp4)
│   ├── Images/                    <- Place experiment images here (image mode)
│   ├── Practice/                  <- Place practice videos/images here
│   ├── Probes/                    <- 3x3 pattern probe images (.bmp)
│   ├── ModificationIcon/          <- Modification overlay image
│   └── Language/
│       └── language.json          <- UI strings (English & German)
│
├── Data Files/
│   ├── ExperimentData/            <- Output: experiment trial data (.csv)
│   ├── ExperimentConfig/          <- Output: experiment config + run log per participant (.json)
│   ├── PracticeData/              <- Output: practice trial data (.csv)
│   └── PracticeConfig/            <- Output: practice config + run log per participant (.json)
│
└── runtime/                       <- Portable Python (auto-created, not tracked in git)
```

## Configuration

There are two ways to configure the experiment:

- **Web UI (recommended):** Double-click **`ChangeSettings.bat`**. This starts a local settings server and opens `http://localhost:5001` in your browser, where you can edit every parameter through a form. It includes live probe-count recommendations, a timeline preview, an experiment-flow overview, and drag-and-drop builders for condition pairs and video order. Saving writes the values back to `Settings.py`.
- **Text editor:** Open **`Settings.py`** directly and change the defaults.

All experiment parameters live in **`Settings.py`** and are organized into the following sections. The defaults below match the shipped `Settings.py`.

### Experiment Flow

| Parameter                    | Default       | Description                                                                                                                                                                            |
| ---------------------------- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `demo`                     | `True`      | Show an explanation and exercise on probe-to-numpad mapping (once untimed, once timed). Nested inside practice, so it only runs when `practice = True`                               |
| `practice`                 | `True`      | Run practice videos before the main experiment                                                                                                                                         |
| `feedback`                 | `True`      | Show accuracy feedback after each video pair (2 seconds)                                                                                                                               |
| `flash_feedback`           | `False`     | Flash correct/incorrect immediately after each probe response                                                                                                                          |
| `anti_sidedness`           | `False`     | Warn after each video pair if responses were too one-sided. Evaluated per pair and reset each trial; shows a warning only and does**not** change probe placement (always random) |
| `anti_sidedness_threshold` | `0.7`       | Imbalance threshold (0.0-1.0) above which the warning is shown, compared against\|p_left - p_right\| of that trial's responses                                                         |
| `id_validation`            | `"numeric"` | Participant ID check:`"numeric"` (digits only), `"alphabetic"` (letters/names), `"alphanumeric"` (letters+digits), or `"none"` (no check)                                      |
| `language`                 | `"en"`      | UI language:`"en"` (English) or `"de"` (German)                                                                                                                                    |
| `sessions`                 | `True`      | Offer running multiple sessions for the same participant (output file becomes `{id}_{session}.csv`)                                                                                  |

### Practice Adjustment

| Parameter                              | Default   | Description                                                                               |
| -------------------------------------- | --------- | ----------------------------------------------------------------------------------------- |
| `practice_probes`                    | `1`     | Number of probes per practice video pair                                                  |
| `adjust_to_participant_capabilities` | `False` | Auto-adjust probe difficulty based on practice performance (requires `practice = True`) |
| `correct_practice_probes_target`     | `4`     | Correct probes needed to pass practice without an easier round                            |
| `number_of_increments`               | `3`     | Maximum number of easier rounds offered                                                   |
| `max_probe_time`                     | `0.4`   | Maximum probe display time (seconds) during adjustment                                    |
| `max_brightness`                     | `1.0`   | Maximum probe brightness during adjustment                                                |

### Probe & Switch Timing

| Parameter                 | Default  | Description                                                                     |
| ------------------------- | -------- | ------------------------------------------------------------------------------- |
| `num_probes`            | `3`    | Number of probes per video pair                                                 |
| `start_limit`           | `2000` | Delay (ms) before first probe can appear                                        |
| `end_limit`             | `500`  | Buffer (ms) before video end for last probe                                     |
| `min_gap`               | `3000` | Minimum time (ms) between probes                                                |
| `probe_display_time`    | `0.2`  | Target probe display duration (seconds)                                         |
| `brightness_factor`     | `1.0`  | Probe brightness multiplier                                                     |
| `probe_proportion`      | `4`    | Probe size divisor (higher = smaller probes)                                    |
| `key_tracking_duration` | `2.0`  | Time (seconds) to record responses after each probe                             |
| `video_pause_duration`  | `0.5`  | Black screen duration (seconds) shown after each probe before the video resumes |
| `switch_limit`          | `1000` | Minimum time (ms) after a switch before the next probe                          |
| `multiswitch`           | `True` | Allow multiple switches between two probes                                      |
| `min_switch_gap`        | `2000` | Minimum time (ms) between consecutive switches                                  |

**Probe vs. switch spacing.** A position switch can only be inserted between two probes when the gap is at least `switch_limit + key_tracking_duration + video_pause_duration` (3500 ms with the defaults). Because `min_gap` (3000 ms) is smaller, tightly-packed probes may leave some gaps with no switch — this is expected, not a data-loss bug. The web UI's probe recommender already spaces probes using the larger of the two so a switch can fit; to *guarantee* a switch in every gap, raise `min_gap` to at least the switch window. Gaps with no room for a switch are recorded as warnings in the run log (see Output Data) and the `Switch_time` cell is left empty.

### Video & Condition Handling

Videos are placed in `Resources/Videos/` as `.mp4` files. The experiment determines conditions from the video filenames: everything before the first digit is treated as the condition name (e.g., `OCD1.mp4` and `OCD2.mp4` both belong to condition `OCD`).

By default, the experiment automatically generates all possible condition pairs and counterbalances them. To override this:

| Parameter                    | Default   | Description                                                                                                                                                                                                                                                                       |
| ---------------------------- | --------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `manual_condition`         | `False` | Manually define condition pairs                                                                                                                                                                                                                                                   |
| `manual_condition_pairs`   | `[]`    | List of condition pair tuples, e.g.`[("Spider", "Butterfly"), ("Snake", "Flower")]`                                                                                                                                                                                             |
| `shuffle_conditions`       | `True`  | Randomize condition pair order                                                                                                                                                                                                                                                    |
| `manual_video`             | `False` | Manually define video pairs (cannot be used together with `manual_condition`)                                                                                                                                                                                                   |
| `manual_video_order`       | `[]`    | List of video pair tuples, e.g.`[("Spider1.mp4", "Butterfly1.mp4")]`                                                                                                                                                                                                            |
| `shuffle_videos`           | `True`  | Randomize video pair order                                                                                                                                                                                                                                                        |
| `video_divider`            | `False` | Show a black bar between the two videos                                                                                                                                                                                                                                           |
| `video_divider_proportion` | `10`    | Divider bar width as a divisor of screen width (width = screen_width / value)                                                                                                                                                                                                     |
| `equalize_length`          | `False` | Play every video at the length of the shortest video in `Resources/Videos/`. Each pair's playback and probe/switch timing are capped to that duration so videos of slightly different lengths can be combined. Non-destructive (originals are unchanged); ignored in image mode |

### Image Mode

Use static images instead of videos. Place images in `Resources/Images/`; condition names are derived the same way as for videos (letters before the first digit).

| Parameter                  | Default   | Description                                   |
| -------------------------- | --------- | --------------------------------------------- |
| `image_mode`             | `False` | Use static images instead of videos           |
| `image_display_duration` | `10.0`  | Duration (seconds) to display each image pair |

### Audio

| Parameter          | Default   | Description                                               |
| ------------------ | --------- | --------------------------------------------------------- |
| `audio`          | `False` | Play audio during the experiment                          |
| `audio_creation` | `True`  | Auto-extract `.wav` audio from video files on first run |

Audio files must be `.wav` format with the same base name as their corresponding video and placed in the same folder. Audio extraction uses `moviepy` (installed automatically). Image mode has no audio.

### Modification

| Parameter                    | Default   | Description                                                          |
| ---------------------------- | --------- | -------------------------------------------------------------------- |
| `modification`             | `False` | Replace probes with a modification icon for the specified conditions |
| `modification_probability` | `1.0`   | Probability of replacement (0.0 - 1.0)                               |
| `modification_conditions`  | `[]`    | Conditions that trigger the modification                             |

### Pausing

| Parameter        | Default   | Description                                                                                                                               |
| ---------------- | --------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `pause`        | `False` | Insert pauses between condition blocks                                                                                                    |
| `pause_number` | `1`     | Number of pauses to distribute across the experiment (the number of condition blocks must divide evenly into `pause_number + 1` chunks) |

## Adding Videos

1. Place your `.mp4` video files in `Resources/Videos/`
2. Videos within a pair **must be the same length** (within 1 second), unless `equalize_length = True`
3. Name videos so that the text before the first digit indicates the condition:
   - `Threat1.mp4`, `Threat2.mp4` -> condition `Threat`
   - `Neutral1.mp4`, `Neutral2.mp4` -> condition `Neutral`
4. For auto-pairing, each condition needs the same number of videos
5. For practice, place stimuli in `Resources/Practice/` using the same naming convention (exactly two conditions). In image mode, practice uses only the practice images

## Output Data

### Trial data (CSV)

Experiment data is saved to `Data Files/ExperimentData/` as CSV files (one per participant; `{id}_{session}.csv` when `sessions = True`). Each row represents a single probe event with the following columns:

| Column                                   | Description                                                                |
| ---------------------------------------- | -------------------------------------------------------------------------- |
| `subjectid`                            | Participant identifier                                                     |
| `Comparison`                           | Condition pair label                                                       |
| `Condition 1` / `Condition 2`        | The two conditions being compared                                          |
| `video_name1` / `video_name2`        | Filenames of the two videos in the pair                                    |
| `video_duration`                       | Duration of the video pair (ms)                                            |
| `probe_time`                           | When the probe appeared (ms into the video)                                |
| `Switch_time`                          | When a video position switch occurred (empty if no switch fit in that gap) |
| `probe_left` / `probe_right`         | Probe pattern shown on each side                                           |
| `key_pressed`                          | Participant's numpad response                                              |
| `reaction_time`                        | Response latency (seconds)                                                 |
| `RESPONSE`                             | The condition responded to,`False` (wrong key), or `No Response`       |
| `probe_display_time`                   | Actual probe display duration                                              |
| `Lag`                                  | System timing lag                                                          |
| `Condition_Left` / `Condition_Right` | Which condition was on which side when the probe was shown                 |
| `Response_Left_or_Right`               | Which side the participant responded to                                    |

**Note on extra rows.** When more than one switch occurs between two probes, each additional switch writes a row with `probe_time = "No probe"` (and `No probe` placeholders) but a numeric `Switch_time`. Filter out rows where `probe_time == "No probe"` when analyzing probe responses.

### Config + run log (JSON)

Each participant also gets a JSON file in `Data Files/ExperimentConfig/` (and `PracticeConfig/` for practice runs) holding per-pair accuracy, mean accuracy, and a `log` array. The `log` records timestamped, ID-tagged INFO / WARNING / ERROR messages from the run (run start, switch scheduling, probes that could not be placed, video-duration mismatches, anti-sidedness imbalance, errors, etc.) — useful for diagnosing what happened during a session. The same messages are also printed to the console / `experiment_log.txt`.

## Troubleshooting

**Setup fails to download Python**

- Check your internet connection
- Ensure no antivirus or firewall is blocking PowerShell downloads
- Try running `setup.bat` as administrator

**To reset the environment**

- Delete the `runtime/` folder and run `RunExperiment.bat` again

**Videos don't play**

- Ensure videos are in `.mp4` format
- Videos within a pair must be the same length (or set `equalize_length = True`)

**Diagnosing a failed or odd run**

- Open the participant's JSON in `Data Files/ExperimentConfig/` and read the `log` array
- The full console output of the last run is in `experiment_log.txt`

## Requirements

- **Windows 10 or later** — runs out of the box; no Python install needed (portable runtime downloaded on first run). Internet connection required on first run only.
- **macOS / Linux** — supported via manual setup: install Python 3 and `pip install -r requirements.txt`, then run `RunExperiment.py` / `ChangeSettings.py` directly (see the *macOS / Linux* section above). The `.bat` launchers and portable runtime are Windows-only.
- A keyboard with a **number pad** (for probe responses).

## Authorship & Contributions

- **The author(s)** wrote the **core Dual-Probe Task logic** — the experiment design and the full task implementation (video/probe/switch handling, trial loop, response collection, and data output)
- **Claude (Anthropic)** contributed the **settings front end / web UI**, **code audits and bug fixes**, and **non-essential convenience features** (e.g. the per-participant run log, `equalize_length`, and image mode).

No experiment runs were executed and no participant data was collected or analyzed by Claude — its contributions were limited to code, configuration, and documentation, all reviewed by the author(s).
