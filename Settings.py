"""
DUAL PROBE TASK - Experiment Configuration
============================================

Version 1.0
Based on the work of Ben Grafton, Stephanie Teng, and Colin MacLeod (2021)
https://doi.org/10.1016/j.brat.2021.103805

Requirements:
  - Videos must be MP4 format, placed in the Resources/Videos folder
  - Videos in each pair must be the same length
  - Condition names are derived from video filenames (everything before the first digit)
  - Videos sharing a condition name (except for trailing numbers) are grouped together

Modify the settings in the Config class below, then run RunExperiment.bat.
"""

from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class Config:
    """All experiment settings in one place. Change the defaults below to configure your experiment."""

    # ==========================================
    #  Experiment Flow
    # ==========================================

    demo: bool = True
    """Show an explanation and exercise on how probes relate to numberpad responses
    (once with unlimited time, once with limited presentation time)."""

    practice: bool = True
    """Present practice videos before the actual experiment starts."""

    feedback: bool = True
    """Show accuracy feedback after each video pair (displayed for 2 seconds)."""

    flash_feedback: bool = False
    """Flash a small 'correct' / 'incorrect' message immediately after each probe response."""

    anti_sidedness: bool = False
    """Warn after each video pair if the participant's responses were too one-sided.
    Evaluated PER VIDEO PAIR (per trial) and reset each trial - it is NOT cumulative
    across the experiment, and the warning clears before the next pair. It only shows a
    warning; it does NOT change probe placement, which is always random."""

    anti_sidedness_threshold: float = 0.7
    """Imbalance threshold (0.0 - 1.0) above which the anti-sidedness warning is shown.
    Compared against |p_left - p_right| of that trial's responses (at most num_probes of
    them), so with few probes it is a coarse, easily-tripped flag."""

    id_validation: str = "numeric"
    """How the participant ID is checked before the experiment can start. Type one of
    the option keywords (like the language field): "numeric" = digits only (e.g. 1024);
    "alphabetic" = letters/names only (e.g. AnnaB); "alphanumeric" = letters and digits
    (e.g. AB12); "none" = no check, any text (even an empty box) is accepted. In the web
    settings page this is chosen with the buttons."""

    language: str = "en"
    """Language for instructions and feedback. Supported: 'de' (German), 'en' (English)."""

    sessions: bool = True
    """Provide the option to run multiple sessions for the same participant."""

    # ==========================================
    #  Practice & Participant Adjustment
    # ==========================================

    practice_probes: int = 1
    """Number of probes displayed during each practice video pair."""

    adjust_to_participant_capabilities: bool = False
    """Adapt the task to the participant during practice (requires practice = True).
    After each practice run, if the participant got fewer probes correct than
    correct_practice_probes_target, they are offered an EASIER round: probes are
    shown for longer and brighter. This repeats until they reach the target or until
    number_of_increments easier rounds have been used. The four settings below only
    take effect when this is True."""

    correct_practice_probes_target: int = 4
    """How many probes the participant must identify correctly (totalled across the
    whole practice run) to finish practice without being offered an easier round.
    Lower = easier to pass; higher = stricter."""

    number_of_increments: int = 3
    """Maximum number of easier rounds offered. Once this many rounds have been used,
    the experiment continues with whatever probe time / brightness has been reached,
    even if the participant never hit correct_practice_probes_target."""

    max_probe_time: float = 0.4
    """Upper limit (seconds) for probe display time while making the task easier.
    Each easier round lengthens the probe by up to ~0.05 s but never past this value."""

    max_brightness: float = 1.0
    """Upper limit for probe brightness while making the task easier (1.0 = original
    brightness). Each easier round brightens probes but never past this value;
    raise it (e.g. 2.0) to allow brighter probes."""

    # ==========================================
    #  Modification (Attentional Bias Modification)
    # ==========================================

    modification: bool = False
    """When enabled, probes in the specified conditions are replaced with an empty grid."""

    modification_probability: float = 1.0
    """Probability (0.0 - 1.0) that a probe is replaced with the modification icon."""

    modification_conditions: List[str] = field(default_factory=list)
    """Condition names that trigger the modification display."""

    # ==========================================
    #  Video & Condition Handling
    # ==========================================
    #
    # The experiment recognizes conditions from video filenames.
    # Everything before the first number in the name = condition.
    # Condition pairs are auto-generated and counterbalanced.

    manual_condition: bool = False
    """Manually define condition pairs instead of auto-generating them."""

    manual_condition_pairs: List[Tuple[str, str]] = field(default_factory=list)
    """Condition pairs when manual_condition = True.
    Order = display order (unless shuffle_conditions is True).
    Each video of condition 1 is compared with all videos of condition 2.
    In image mode these are image conditions (from the Resources/Images/ filenames)
    instead of video conditions."""

    shuffle_conditions: bool = True
    """Shuffle the manual condition pairs before presenting them."""

    manual_video: bool = True
    """Manually define video pairs and their order."""

    manual_video_order: list = field(default_factory=lambda: [('Butterfly2.mp4', 'Spider1.mp4'), ('Spider2.mp4', 'Butterfly2.mp4')])
    """Video pairs when manual_video = True:
    [('video1.mp4', 'video2.mp4'), ('video3.mp4', 'video4.mp4'), ...]
    In image mode, list image file names from Resources/Images/ here instead of
    video file names (e.g. [('Spider1.png', 'Butterfly1.png'), ...])."""

    shuffle_videos: bool = True
    """Shuffle the manual video pairs before presenting them."""

    video_divider: bool = False
    """Show a black bar between the two videos."""

    video_divider_proportion: int = 10
    """Divider bar width as a divisor of the screen width (width = screen_width / value).
    E.g. 8 gives a bar 1/8 of the screen wide."""

    equalize_length: bool = False
    """Play every video at the same length: the shortest video found in
    Resources/Videos/. Each pair's playback (and its probe/switch timing) is capped to
    that shortest duration, so videos of slightly different lengths can be combined.
    Non-destructive - the original files are not modified. Ignored in image mode."""

    # ==========================================
    #  Image Mode
    # ==========================================

    image_mode: bool = False
    """Use static images instead of videos. Place images in Resources/Images/ folder.
    Condition names are derived from image filenames (letters before first digit)."""

    image_display_duration: float = 10.0
    """Duration (seconds) to display each image pair when using image mode."""

    # ==========================================
    #  Audio
    # ==========================================

    audio: bool = False
    """Play audio during the experiment. Audio files must be .wav and share the
    same base name as the corresponding video files."""

    audio_creation: bool = True
    """Automatically extract .wav audio from video files on first run."""

    # ==========================================
    #  Probe Timing
    # ==========================================
    #
    # Probe and switch times are randomly generated for each video pair.

    num_probes: int = 3
    """Number of probes displayed per video pair."""

    start_limit: int = 2000
    """Minimum delay (ms) from video start before the first probe can appear."""

    end_limit: int = 500
    """Minimum remaining time (ms) before video end for the last probe."""

    min_gap: int = 3000
    """Minimum time (ms) between consecutive probes."""

    probe_display_time: float = 0.2
    """Target probe display duration (seconds). Actual duration depends on system
    performance."""

    brightness_factor: float = 1.0
    """Probe brightness multiplier. 1.0 = original, 2.0 = double brightness."""

    probe_proportion: int = 4
    """Probe size divisor. 4 means width and height are each divided by 4."""

    key_tracking_duration: float = 2.0
    """Time (seconds) to record key presses after each probe.
    No switches can occur during this window."""

    video_pause_duration: float = 0.5
    """Black-screen duration (seconds) shown after each probe before the video resumes."""

    # ==========================================
    #  Switch Timing
    # ==========================================
    #
    # Switches are generated for each gap between probes.

    switch_limit: int = 1000
    """Minimum time (ms) after a switch before the next probe can appear."""

    multiswitch: bool = True
    """Allow multiple switches between two probes."""

    min_switch_gap: int = 2000
    """Minimum time (ms) between consecutive switches (when multiswitch = True)."""

    # ==========================================
    #  Pause
    # ==========================================

    pause: bool = False
    """Insert pauses between condition blocks.
    E.g., 2 conditions allow up to 1 pause, 4 conditions allow up to 3 pauses."""

    pause_number: int = 1
    """Number of pauses to distribute across the experiment."""


# ============================================================
#  Active configuration
# ============================================================
#
# RunExperiment.py imports `config` from here and runs the experiment.

config = Config()