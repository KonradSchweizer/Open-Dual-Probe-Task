#This task was programmed in Python 3.8.10 64-bit and is based on https://doi.org/10.1016/j.brat.2021.103805

from psychopy import visual, core, event
import random
import os
import csv
import warnings
import re
import glob
import itertools
import pygame
import json
import struct
import datetime
from pygame.locals import *
import sys
import traceback
import numpy as np
from PIL import Image
from dataclasses import replace
warnings.filterwarnings("ignore")


def _find_moov(f):
    """Walk the top-level MP4 boxes and return the raw bytes of the 'moov' box,
    skipping the large 'mdat' payload so it stays fast on big videos."""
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

class LanguageHandler:
    def __init__(self, language):
        """
        Initialize the language handler with the specified language.
        Loads translations from a JSON file.
        """
        self.language = language
        base_path = os.path.dirname(__file__)
        file_path = os.path.join(base_path, "Resources", "Language", "language.json")
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Translation file '{file_path}' not found.")
        with open(file_path, "r", encoding="utf-8") as file:
            self.translations = json.load(file)

    def get_translation(self, key):
        """
        Get the translation for the specified key in the current language.
        Falls back to key itself if not found.
        """
        return self.translations.get(self.language, {}).get(key, key)


def show_break_screen(win, language, allow_redo=False):
    """Break menu shown when ESC is pressed once.

    Returns 'continue', 'redo', or 'quit'. Pressing ESC again on this screen
    returns 'quit', so two ESC presses in a row end the script.

    ``language`` is a LanguageHandler. ``allow_redo`` enables the option to
    redo the current video pair (only meaningful during the main trials).
    """
    event.clearEvents()
    key = "break_menu_redo" if allow_redo else "break_menu"
    menu = visual.TextStim(win, text=language.get_translation(key),
                           pos=(0, 0), height=30, color="yellow")
    key_list = ['space', 'escape'] + (['r'] if allow_redo else [])
    while True:
        menu.draw()
        win.flip()
        keys = event.waitKeys(keyList=key_list)
        if 'escape' in keys:
            return 'quit'
        if 'space' in keys:
            return 'continue'
        if allow_redo and 'r' in keys:
            return 'redo'

class DataHandler:
    def create_csv_file(self, participant_id, Practice):
        """
        Create a new CSV file with the required structure.
        The file will be saved in the specified directory.
        """

        if not Practice:
            directory = os.path.join(os.path.dirname(__file__), "Data Files", "ExperimentData")
        if Practice:
            directory = os.path.join(os.path.dirname(__file__), "Data Files", "PracticeData")
        os.makedirs(directory, exist_ok=True)

        filename = os.path.join(directory, f"{participant_id}.csv")
        file_exists = os.path.isfile(filename)

        headers = [
            "subjectid",
            "Comparison",
            "Condition 1",
            "Condition 2",
            "video_name1",
            "video_name2",
            "video_duration",
            "probe_time",
            "Switch_time",
            "probe_left",
            "probe_right",
            "key_pressed",
            "reaction_time",
            "RESPONSE",
            "probe_display_time",
            "Lag",
            "Condition_Left",
            "Condition_Right",
            "Response_Left_or_Right"
        ]

        mode = 'a' if file_exists else 'w'
        with open(filename, mode=mode, newline='', encoding='utf-8') as file:
            writer = csv.writer(file)

            if not file_exists:
                writer.writerow(headers)

        return len(headers)

    def save_data_to_csv(self, participant_id, data, headers, Practice):
        """
        Save data to a CSV file. Writes rows of data incrementally.

        Parameters:
            participant_id (str): Unique ID of the participant.
            data (list): A list of values representing a single row of data.
        """
        if not isinstance(data, list):
            raise ValueError("Data must be a list.")
        if len(data) != headers:
            raise ValueError(f"Data must have exactly {headers} elements. Received {len(data)} elements.")

        if not Practice:
            directory = os.path.join(os.path.dirname(__file__), "Data Files", "ExperimentData")
        if Practice:
            directory = os.path.join(os.path.dirname(__file__), "Data Files", "PracticeData")
        os.makedirs(directory, exist_ok=True)

        filename = os.path.join(directory, f"{participant_id}.csv")

        with open(filename, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(data)
    
    def create_participant_json(self, participant_id, Practice):
        """
        Ensure there’s an empty JSON file ready to hold this participant’s metadata.
        """
        if not Practice:
            directory = os.path.join(os.path.dirname(__file__), "Data Files", "ExperimentConfig")
        if Practice:
            directory = os.path.join(os.path.dirname(__file__), "Data Files", "PracticeConfig")
        os.makedirs(directory, exist_ok=True)

        filename = os.path.join(directory, f"{participant_id}.json")
        if not os.path.isfile(filename):
            with open(filename, 'w') as f:
                json.dump({}, f, indent=4)


    def write_participant_data(
        self,
        participant_id,
        data=None,
        key: str = None,
        value=None,
        Practice: bool = False,
        overwrite: bool = False
    ):
        """
        Write `data` into the participant’s JSON.
        
        Modes:
        - If overwrite=True: dump `data` (any JSON-serializable object) to replace the whole file.
        - Elif key is provided: set json[key] = value (value can be any JSON object).
        - Elif data is a dict: merge its keys into the root JSON.
        
        Examples:
            write_participant_data(pid, {'age':29, 'group':'A'})     # merge
            write_participant_data(pid, key='trials', value=trial_list)  # set list
            write_participant_data(pid, big_dict, overwrite=True)    # replace everything
        """
        self.create_participant_json(participant_id, Practice)
        
        if Practice:
            filepath = os.path.join(
                os.path.dirname(__file__),
                "Data Files",
                "PracticeConfig",
                f"{participant_id}.json"
            )
        if not Practice:
            filepath = os.path.join(
                os.path.dirname(__file__),
                "Data Files", "ExperimentConfig",
                f"{participant_id}.json"
            )

        if overwrite:
            to_write = data
        else:
            try:
                with open(filepath, 'r') as f:
                    existing = json.load(f)
            except (json.JSONDecodeError, FileNotFoundError):
                existing = {}

            if key is not None:
                existing[key] = value
                to_write = existing
            elif isinstance(data, dict):
                existing.update(data)
                to_write = existing
            else:
                to_write = existing

        with open(filepath, 'w') as f:
            json.dump(to_write, f, indent=4)

    def append_log(self, participant_id, message, Practice=False, level="INFO"):
        """Print a timestamped log line AND persist it to the participant's config
        JSON under the "log" key, so warnings/errors/info travel with the ID into
        ExperimentConfig (or PracticeConfig for practice runs).

        level is a free-text tag ("INFO", "WARNING", "ERROR") shown in the output
        and stored alongside the message.
        """
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"[{timestamp}] [{level}] {message}"
        print(entry)

        self.create_participant_json(participant_id, Practice)
        if Practice:
            directory = os.path.join(os.path.dirname(__file__), "Data Files", "PracticeConfig")
        else:
            directory = os.path.join(os.path.dirname(__file__), "Data Files", "ExperimentConfig")
        filepath = os.path.join(directory, f"{participant_id}.json")

        try:
            with open(filepath, 'r') as f:
                existing = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            existing = {}
        existing.setdefault("log", []).append(entry)
        with open(filepath, 'w') as f:
            json.dump(existing, f, indent=4)


class Introduction:
    def __init__(self, win, language, sessions, ID_Validation):
        self.win = win
        self.sessions = sessions
        self.ID_validation = ID_Validation
        self.language = LanguageHandler(language)
        self.Header = visual.TextStim(
            self.win,
            text = "Experiment",
            pos=(0, 230),
            height=40,
            color="yellow"
        )
        self.instruction = visual.TextStim(
            win,
            text=self.language.get_translation("welcome"),
            pos=(0, 140),
            height=26,
            color="white",
            wrapWidth=900
        )
        self.id_label = visual.TextStim(
            win,
            text=self.language.get_translation("participantLabel"),
            pos=(0, 60),
            height=26,
            color="white"
        )
        self.id_box = visual.TextBox2(
            win,
            text="",
            font='Arial',
            pos=(0, 20),
            letterHeight=30,
            size=(300, 45),
            alignment='center',
            anchor='center',
            borderWidth=2.0,
            color="white",
            borderColor="grey",
            fillColor="black",
            editable=True
        )
        if self.sessions:
            self.session_label = visual.TextStim(
                win,
                text=self.language.get_translation("sessionLabel"),
                pos=(0, -50),
                height=26,
                color="white"
            )
            self.sessionbox = visual.TextBox2(
                win,
                text="",
                font='Arial',
                pos=(0, -90),
                letterHeight=30,
                size=(300, 45),
                alignment='center',
                anchor='center',
                borderWidth=2.0,
                color="white",
                borderColor="grey",
                fillColor="black",
                editable=True
            )
        
    def get_participant_id(self):
        """Display introduction screen and collect participant ID"""
        participant_id = None
        keys = []
        while not participant_id:
            event.clearEvents()
            self.Header.draw()
            self.instruction.draw()
            self.id_label.draw()
            self.id_box.draw()
            if self.sessions:
                self.session_label.draw()
                self.sessionbox.draw()
            self.win.flip()

            keys = event.getKeys()
            if 'return' in keys:
                raw_id = self.id_box.text.strip()
                id_error_key = self._validate_id(raw_id)
                session = ""
                session_error = False
                if self.sessions:
                    session = re.sub(r'\D', '', self.sessionbox.text.strip())
                    session_error = not session
                if id_error_key or session_error:
                    parts = []
                    if id_error_key:
                        parts.append(self.language.get_translation(id_error_key))
                    if session_error:
                        parts.append(self.language.get_translation("errorSession"))
                    error_msg = visual.TextStim(
                        self.win,
                        text="\n".join(parts),
                        pos=(0, -150),
                        height=25,
                        color="red"
                    )
                    error_msg.draw()
                    self.win.flip()
                    core.wait(2)
                else:
                    participant_id = raw_id
                    if self.sessions:
                        participant_id += f"_{session}"
                    break
            if 'escape' in keys:
                if show_break_screen(self.win, self.language) == 'quit':
                    print("Experiment exited by the participant.")
                    self.win.close()
                    core.quit()
                event.clearEvents()

        return participant_id

    def _validate_id(self, raw_id):
        """Check raw_id against the configured ID-validation mode (self.ID_validation,
        a keyword string from Settings.py).

        Returns None if the ID is acceptable, otherwise the translation key of the error
        message to display:
          "numeric"      -> digits only           (else "errorID_numeric")
          "alphabetic"   -> letters/names only     (else "errorID_alphabetic")
          "alphanumeric" -> letters and digits     (else "errorID_alphanumeric")
          "none"/"off"   -> no check (anything, even empty, is accepted)
        Legacy boolean configs are honoured: True -> "numeric", False -> no check.
        """
        mode = self.ID_validation
        if mode is True:
            mode = "numeric"
        if mode in (False, None, "", "none", "off"):
            return None
        if not raw_id:
            return "errorID"
        if mode == "numeric":
            return None if raw_id.isdigit() else "errorID_numeric"
        if mode in ("alphabetic", "names"):
            return None if raw_id.isalpha() else "errorID_alphabetic"
        if mode == "alphanumeric":
            return None if raw_id.isalnum() else "errorID_alphanumeric"
        return None

    def get_continue_to_experiment(self):
        """
        Displays a prompt. The participant can press:
        - SPACE  => return True
        - RETURN => return False (but keep window open)
        - ESC    => close window, quit, and return False
        """
        instruction = visual.TextStim(
            self.win,
            text= self.language.get_translation("continue"),
            pos=(0, -100),
            height=30,
            color="white"
        )

        while True:
            instruction.draw()
            self.win.flip()

            keys = event.getKeys()
            if 'space' in keys:
                return True
            elif 'return' in keys:
                return False
            elif 'escape' in keys:
                if show_break_screen(self.win, self.language) == 'quit':
                    self.win.close()
                    core.quit()
                    return False

    def demo_of_probes(self, header, demo_text):
        """Display a demo screen with instructions."""
        Header = visual.TextStim(
            self.win,
            text=header,
            pos=(0, 200),
            height=40,
            color="yellow"
        )
        demo_text = visual.TextStim(
            self.win,
            text=demo_text,
            pos=(0, 0),
            height=30,
            color="white"
        )

        while True:
            Header.draw()
            demo_text.draw()
            self.win.flip()
            keys = event.waitKeys(keyList=['space', 'escape'])
            if 'space' in keys:
                break
            if 'escape' in keys:
                if show_break_screen(self.win, self.language) == 'quit':
                    self.win.close()
                    core.quit()

    def adjust_to_capabilities(self, header, demo_text):
        """Display a demo screen with instructions for adjusting to participant capabilities."""
        Header = visual.TextStim(
            self.win,
            text=header,
            pos=(0, 200),
            height=40,
            color="yellow"
        )
        demo_text = visual.TextStim(
            self.win,
            text=demo_text,
            pos=(0, 0),
            height=30,
            color="white"
        )

        instruction = visual.TextStim(
            self.win,
            text= self.language.get_translation("continueAdjustToParticipant"),
            pos=(0, -200),
            height=30,
            color="grey"
        )

        while True:
            instruction.draw()
            Header.draw()
            demo_text.draw()
            self.win.flip()

            keys = event.getKeys()
            if 'space' in keys:
                return True
            elif 'return' in keys:
                return False
            elif 'escape' in keys:
                if show_break_screen(self.win, self.language) == 'quit':
                    self.win.close()
                    core.quit()
                    return False

class VideoHandler:
    def __init__(self, win, video_path1, video_path2, audio):
        """
        :param win: PsychoPy window
        :param video_path1: Path to first video file
        :param video_path2: Path to second video file
        :param audio: Boolean. If True, load separate audio files for each video
                      and route them to left/right ear.
        """
        self.win = win
        self.video_path1 = video_path1
        self.video_path2 = video_path2
        self.audio = audio

        self.movie1 = None
        self.movie2 = None

        self.positions = {
            "left":  (-self.win.size[0] // 4, 0),
            "right": ( self.win.size[0] // 4, 0)
        }

        self.sound1 = None
        self.sound2 = None
        if self.audio:
            pygame.mixer.init() 
            self.left_channel = None
            self.right_channel = None
        

    def load_videos(self):
        """Load two silent MovieStim objects, plus separate audio if requested."""
        if not os.path.isfile(self.video_path1):
            raise FileNotFoundError(f"File not found: {self.video_path1}")
        if not os.path.isfile(self.video_path2):
            raise FileNotFoundError(f"File not found: {self.video_path2}")

        # Pass a dummy size to work around a PsychoPy bug where size=None crashes the
        # size setter. The real size is set below after reading frameSize.
        self.movie1 = visual.MovieStim(
            win=self.win,
            filename=self.video_path1,
            size=(1, 1),
            pos=self.positions["left"],
            noAudio=True
        )
        self.movie2 = visual.MovieStim(
            win=self.win,
            filename=self.video_path2,
            size=(1, 1),
            pos=self.positions["right"],
            noAudio=True
        )

        movie1_width, movie1_height = self.movie1.frameSize
        movie2_width, movie2_height = self.movie2.frameSize

        scale_factor_1 = min(
            (self.win.size[0] // 2) / movie1_width,
            self.win.size[1] / movie1_height
        )
        scale_factor_2 = min(
            (self.win.size[0] // 2) / movie2_width,
            self.win.size[1] / movie2_height
        )
        self.movie1.size = (int(movie1_width * scale_factor_1),
                            int(movie1_height * scale_factor_1))
        self.movie2.size = (int(movie2_width * scale_factor_2),
                            int(movie2_height * scale_factor_2))

        if self.audio:
            audio_path1 = self._derive_audio_path(self.video_path1)
            audio_path2 = self._derive_audio_path(self.video_path2)
            print(audio_path1)
            print(audio_path2)

            if not os.path.isfile(audio_path1):
                raise FileNotFoundError(f"Audio file not found: {audio_path1}")
            if not os.path.isfile(audio_path2):
                raise FileNotFoundError(f"Audio file not found: {audio_path2}")

            self.sound1 = pygame.mixer.Sound(audio_path1)
            self.sound2 = pygame.mixer.Sound(audio_path2)
            self.left_channel = pygame.mixer.Channel(0)
            self.right_channel = pygame.mixer.Channel(1)
            self.audio_volumes = {
                "left": (1.0, 0.0),
                "right": (0.0, 1.0)
            }
            self.left_channel.set_volume(*self.audio_volumes["left"])
            self.right_channel.set_volume(*self.audio_volumes["right"])
            
    def _derive_audio_path(self, video_path):
        """Helper function to get the audio file path for a given video."""
        base, ext = os.path.splitext(video_path)
        return f"{base}.wav"

    def play_videos(self):
        """Play both silent videos, plus their separate audio if present."""
        if self.movie1 is None or self.movie2 is None:
            raise RuntimeError("Videos not loaded. Call load_videos() first.")

        self.movie1.play()
        self.movie2.play()

        if self.audio and self.sound1 and self.sound2:
            self.left_channel.play(self.sound1)
            self.right_channel.play(self.sound2)

            

    def stop_videos(self):
        """Pause both videos and stop their audio."""
        if self.movie1:
            self.movie1.pause()
        if self.movie2:
            self.movie2.pause()

        if self.audio and self.sound1 and self.sound2:
            self.left_channel.stop()
            self.right_channel.stop()

    def draw_frame(self):
        """Draw current frames (if not finished) for both videos."""
        if self.movie1 and self.movie1.status != visual.FINISHED:
            self.movie1.draw()
        if self.movie2 and self.movie2.status != visual.FINISHED:
            self.movie2.draw()

    def switch_positions(self):
        """Switch the positions of the two videos (and their audio pans)."""
        if self.movie1 and self.movie2:
            current_left_pos = self.movie1.pos
            current_right_pos = self.movie2.pos
            self.movie1.pos = current_right_pos
            self.movie2.pos = current_left_pos

            if self.audio and self.sound1 and self.sound2:
                self.audio_volumes["left"], self.audio_volumes["right"] = \
                    self.audio_volumes["right"], self.audio_volumes["left"]

                self.left_channel.set_volume(*self.audio_volumes["left"])
                self.right_channel.set_volume(*self.audio_volumes["right"])


class ImageHandler:
    """Drop-in replacement for VideoHandler that displays static images.

    Exposes the same interface the trial loop uses (load_videos, play_videos,
    stop_videos, draw_frame, switch_positions, movie1.size, movie1.duration), so
    the trial loop works without changes. Images are drawn directly with
    visual.ImageStim - no conversion to video files is needed. Display time comes
    from image_display_duration (images have no intrinsic duration).
    """

    class _ImageStub:
        """Mimics the minimal MovieStim interface the trial loop reads."""
        def __init__(self):
            self.size = (0, 0)
            self.frameSize = (0, 0)
            self.duration = 0
            self.status = 0  # not FINISHED
            self.pos = (0, 0)

    def __init__(self, win, image_path1, image_path2, audio, duration):
        self.win = win
        self.image_path1 = image_path1
        self.image_path2 = image_path2
        self.audio = False
        self.duration = duration

        self.movie1 = self._ImageStub()
        self.movie2 = self._ImageStub()

        self.positions = {
            "left":  (-self.win.size[0] // 4, 0),
            "right": ( self.win.size[0] // 4, 0),
        }
        self._stim1 = None
        self._stim2 = None

    def load_videos(self):
        """Load two ImageStim objects (named 'load_videos' for interface compat)."""
        if not os.path.isfile(self.image_path1):
            raise FileNotFoundError(f"File not found: {self.image_path1}")
        if not os.path.isfile(self.image_path2):
            raise FileNotFoundError(f"File not found: {self.image_path2}")

        self._stim1 = visual.ImageStim(
            win=self.win, image=self.image_path1, pos=self.positions["left"], units='pix')
        self._stim2 = visual.ImageStim(
            win=self.win, image=self.image_path2, pos=self.positions["right"], units='pix')

        # Scale each image to fit half the window (same formula as VideoHandler)
        for stim, stub in [(self._stim1, self.movie1), (self._stim2, self.movie2)]:
            img_w, img_h = stim.size
            stub.frameSize = (img_w, img_h)
            scale = min((self.win.size[0] // 2) / img_w, self.win.size[1] / img_h)
            new_size = (int(img_w * scale), int(img_h * scale))
            stim.size = new_size
            stub.size = new_size

        # Images have no intrinsic duration; use the configured display time.
        self.movie1.duration = self.duration
        self.movie2.duration = self.duration
        self.movie1.pos = self.positions["left"]
        self.movie2.pos = self.positions["right"]

    def play_videos(self):
        """No-op for images - they're always ready to draw."""
        pass

    def stop_videos(self):
        """No-op for images."""
        pass

    def draw_frame(self):
        """Draw both images at their current positions."""
        if self._stim1:
            self._stim1.pos = self.movie1.pos
            self._stim1.draw()
        if self._stim2:
            self._stim2.pos = self.movie2.pos
            self._stim2.draw()

    def switch_positions(self):
        """Swap left/right positions of the two images."""
        self.movie1.pos, self.movie2.pos = self.movie2.pos, self.movie1.pos


class ProbeHandler:
    def __init__(self, win, probe_paths):
        self.win = win
        self.probe_paths = probe_paths

    def display_probe(self, duration, first_quartile_x, third_quartile_x, probe_left_path, probe_right_path, proportion, brightness_factor):
        
        """Display two distinct probes on the left and right sides of the screen for a specified duration."""
        if len(self.probe_paths) < 2:
            raise ValueError("At least two probe paths are required to display probes on both sides.")
        if not os.path.isfile(probe_left_path) or not os.path.isfile(probe_right_path):
            raise FileNotFoundError("One or both probe files do not exist.")
        def load_and_brighten(path):
            img = Image.open(path).convert('RGB')
            arr = np.array(img, dtype=np.float32)

            mask = np.any(arr > 0, axis=-1)
            arr[mask] = np.clip(arr[mask] * brightness_factor, 0, 255)

            # black out edge pixels so grid lines don't show at the image border
            arr[0, :] = 0; arr[-1, :] = 0
            arr[:, 0] = 0; arr[:, -1] = 0

            return Image.fromarray(arr.astype(np.uint8))

        pil_left  = load_and_brighten(probe_left_path)
        pil_right = load_and_brighten(probe_right_path)
        probe_left = visual.ImageStim(self.win, image=pil_left, pos=(first_quartile_x, 0), interpolate=False)
        probe_right = visual.ImageStim(self.win, image=pil_right, pos=(third_quartile_x, 0), interpolate=False)

        original_width, original_height = probe_left.size

        probe_left.size = (original_width / proportion, original_height / proportion)
        probe_right.size = (original_width / proportion, original_height / proportion)
        timer = core.Clock()
        time1 = timer.getTime()
        probetimer = core.Clock()
        while probetimer.getTime() < duration:
            probe_left.draw()
            probe_right.draw()
            self.win.flip()
        time2 = timer.getTime()
        real_probe_display_time = time2 - time1

        self.win.flip()
        return os.path.basename(probe_left_path), os.path.basename(probe_right_path), real_probe_display_time
    
    def display_probe_single(self, probe_path):
        """Display a single probe at a specified position for a specified duration."""
        if not os.path.isfile(probe_path):
            raise FileNotFoundError("Probe file does not exist.")

        img = Image.open(probe_path).convert('RGB')
        arr = np.array(img, dtype=np.uint8)
        arr[0, :] = 0; arr[-1, :] = 0
        arr[:, 0] = 0; arr[:, -1] = 0
        pil_img = Image.fromarray(arr)

        probe = visual.ImageStim(self.win, image=pil_img, pos=(0, 0), interpolate=False)

        probe.size = (probe.size[0] / 4, probe.size[1] / 4)
        probe.draw()
        self.win.flip()


    def define_probe_pairs(self, num_probes):

        probe_pairs = []
        count = 0
        
        while count < num_probes:
            """
            Display two distinct probes on the left and right sides of the screen for a specified duration.
            According to the keypad layout:

                7 8 9
                4 5 6
                1 2 3

            If the left probe is chosen, any probes corresponding to its keypad neighbors 
            are removed from the candidate pool for the right probe.
            """
            if len(self.probe_paths) < 2:
                raise ValueError("At least two probe paths are required to display probes on both sides.")

            def extract_number(p):
                nums = re.findall(r'\d+', p)
                if not nums:
                    raise ValueError(f"No numeric value found in probe path: {p}")
                return int(nums[0])

            keypad_neighbors = {
                1: [2,4],
                2: [1,3],
                3: [2,6],
                4: [1,7],
                6: [3,9],
                7: [4,8],
                8: [7,9],
                9: [6,8]
            }

            probe_left_path = random.choice(self.probe_paths)
            left_num = extract_number(probe_left_path)

            excluded_numbers = keypad_neighbors[left_num] + [left_num]

            remaining_probes = [
                p for p in self.probe_paths
                if extract_number(p) not in excluded_numbers
            ]
            
            probe_right_path = random.choice(remaining_probes)

            probe_pairs.append((probe_left_path, probe_right_path))
            
            count += 1
            
        return probe_pairs




class DualProbeExperimentHandler:
    def __init__(self, win, config, participant_id, headers, video_paths, probe_paths,
                 audio_list, is_practice=False):
        """Initialize the experiment handler.

        Parameters
        ----------
        win : psychopy.visual.Window
        config : Config dataclass with all experiment settings
        participant_id : str
        headers : list
        video_paths : dict
        probe_paths : list
        audio_list : list
        is_practice : bool  -- True for practice runs, False for the real experiment
        """
        self.win = win
        self.video_paths = video_paths
        self.probe_paths = probe_paths
        self.audio_list = audio_list
        self.video_handler = None
        self.participant_id = participant_id
        self.headers = headers

        # Unpack config into instance attributes (preserves internal variable names)
        self.video_pause_duration = config.video_pause_duration
        self.min_gap = config.min_gap
        self.num_probes = config.num_probes
        self.start_limit = config.start_limit
        self.end_limit = config.end_limit
        self.key_tracking_duration = config.key_tracking_duration
        self.switch_limit = config.switch_limit
        self.multi_switch = config.multiswitch
        self.Min_switch_gap = config.min_switch_gap
        self.probe_display_time = config.probe_display_time
        self.audio = config.audio
        self.Manual_Condition = config.manual_condition
        self.Manual_Condition_Pairs = config.manual_condition_pairs
        self.Manual_Video_Order = config.manual_video_order
        self.Manual_Video = config.manual_video
        self.Feedback = config.feedback
        self.Pause = config.pause
        self.Pause_Number = config.pause_number
        self.Video_devider = config.video_divider
        self.Video_devider_proportion = config.video_divider_proportion
        self.Probe_Proportion = config.probe_proportion
        self.Practice = is_practice
        self.brightness_factor = config.brightness_factor
        self.language = LanguageHandler(config.language)
        self.Modification = config.modification
        self.Modification_Condition = config.modification_conditions
        self.Modification_Probability = config.modification_probability
        self.Flash_Feedback = config.flash_feedback
        self.Anti_Sidedness = config.anti_sidedness
        self.Anti_Sidedness_Threshold = config.anti_sidedness_threshold
        self.image_mode = config.image_mode
        self.image_display_duration = config.image_display_duration
        self.equalize_length = config.equalize_length
        # Shortest video duration (ms) across all stimulus videos; computed lazily in
        # run() when equalize_length is on (video mode only). None = no equalization.
        self.equalized_duration = None
        self._redo = False

        self.data = []
        self.data.append(self.participant_id)
        self.data.append("Comparison")
        self.data.append("Condition 1")
        self.data.append("Condition 2")

    def _log(self, message, level="INFO"):
        """Print `message` and persist it (with the participant ID) to this run's
        config JSON. Practice runs go to PracticeConfig, real runs to
        ExperimentConfig. Use level="WARNING"/"ERROR" for problems."""
        DataHandler().append_log(self.participant_id, message, self.Practice, level)

    def run(self):
        """Play each video and display probes."""
        video_pause_duration = self.video_pause_duration
        min_gap = self.min_gap
        num_probes = self.num_probes
        start_limit = self.start_limit
        end_limit = self.end_limit
        key_tracking_duration = self.key_tracking_duration
        switch_limit = self.switch_limit
        multi_switch = self.multi_switch
        probe_display_time = self.probe_display_time
        Min_switch_gap = self.Min_switch_gap
        audio = self.audio
        proportion = self.Probe_Proportion
        Practice = self.Practice

        # Equalize length: find the shortest video (ms) across all stimulus videos so
        # every pair can be capped to it. Video mode only; images use their own duration.
        if self.equalize_length and not self.image_mode:
            all_durations = [
                d for paths in self.video_paths.values() for p in paths
                if (d := get_video_duration_ms(p)) is not None
            ]
            self.equalized_duration = min(all_durations) if all_durations else None


        screen_width = self.win.size[0]
        first_quartile_x = -0.5 * screen_width + 0.25 * screen_width
        third_quartile_x = -0.5 * screen_width + 0.75 * screen_width

        #Countdown
        visual.TextStim(self.win, text="3", pos=(first_quartile_x, 0), height=30, color="white").draw()
        visual.TextStim(self.win, text="3", pos=(third_quartile_x , 0), height=30, color="white").draw()
        self.win.flip()
        core.wait(1)
        visual.TextStim(self.win, text="2", pos=(first_quartile_x, 0), height=30, color="white").draw()
        visual.TextStim(self.win, text="2", pos=(third_quartile_x , 0), height=30, color="white").draw()
        self.win.flip()
        core.wait(1)
        visual.TextStim(self.win, text="1", pos=(first_quartile_x, 0), height=30, color="white").draw()
        visual.TextStim(self.win, text="1", pos=(third_quartile_x , 0), height=30, color="white").draw()
        self.win.flip()
        visual.TextStim(self.win, text="1", pos=(first_quartile_x, 0), height=30, color="white").draw()
        visual.TextStim(self.win, text="1", pos=(third_quartile_x , 0), height=30, color="white").draw()  
        self.win.flip()
        core.wait(1)
        visual.TextStim(self.win, text="Go!", pos=(first_quartile_x, 0), height=30, color="white").draw()
        visual.TextStim(self.win, text="Go!", pos=(third_quartile_x , 0), height=30, color="white").draw()
        self.win.flip()
        core.wait(1)
        self.win.flip()
        
        if self.Manual_Condition and not self.Manual_Video:
            condition_pairs = self.Manual_Condition_Pairs
        if self.Manual_Video and not self.Manual_Condition:
            condition_pairs = []
            for video_pair in self.Manual_Video_Order:
                condition_pairs.append(video_pair)
        if self.Manual_Condition and self.Manual_Video:
            self._log("Both manual_condition and manual_video are True - cannot run.", level="ERROR")
            raise ValueError("Both Manual_Condition and Manual_Video cannot be True at the same time.")
        if not self.Manual_Condition and not self.Manual_Video:
            video_conditions = list(self.video_paths.keys())
            condition_pairs = list(itertools.combinations(video_conditions, 2))
            random.shuffle(condition_pairs)

        correctness_Tracker = 0
        if self.Manual_Video:
            
            video_pairs_manual = []
            stim_subdir = "Images" if self.image_mode else "Videos"
            for video_pair in self.Manual_Video_Order:
                path_pair = []
                for video_name in video_pair:
                    script_dir = os.path.dirname(os.path.abspath(__file__))
                    video_path = os.path.join(script_dir, "Resources", stim_subdir, video_name)
                    if not os.path.isfile(video_path):
                        raise FileNotFoundError(f"File not found: {video_path}")
                    path_pair.append(video_path)
                video_pairs_manual.append(path_pair)

        if self.Pause:

            if self.Manual_Video:
                total_pairs = len(self.Manual_Video_Order)
                print(total_pairs)
            else:
                total_pairs = len(condition_pairs)
            number_of_chunks = self.Pause_Number + 1

            if total_pairs % number_of_chunks != 0:
                self._log(
                    f"Pause distribution failed: {total_pairs} pairs not divisible into "
                    f"{number_of_chunks} chunks.", level="ERROR")
                raise ValueError(
                    f"Cannot evenly distribute pauses among condition pairs: "
                    f"{total_pairs} pairs cannot be divided into {number_of_chunks} chunks based on {condition_pairs} (or Manual video Order)."
                )
            
            chunk_size = total_pairs // number_of_chunks
            pause_indices = [chunk_size * i for i in range(1, number_of_chunks)]
        else:
            pause_indices = []
        
        run_kind = "practice" if Practice else "experiment"
        mode = "image" if self.image_mode else "video"
        self._log(
            f"Starting {run_kind} run for ID {self.participant_id}: "
            f"{len(condition_pairs)} condition pair(s), {mode} mode, "
            f"{num_probes} probe(s)/pair, multiswitch={multi_switch}.")

        Accuracy_Tracker = []
        cond_counter = 0
        for condition1, condition2 in condition_pairs:
            if self.Pause and pause_indices and cond_counter == pause_indices[0]:
                    self.pause_screen()
                    pause_indices.pop(0)

            self.data[1] = f"{condition1} vs. {condition2}"
            self.data[2] = condition1
            self.data[3] = condition2
            if not self.Manual_Video:
                video_number_condition1 = len(self.video_paths[condition1])
                video_number_condition2 = len(self.video_paths[condition2])
                
                if video_number_condition1 != video_number_condition2:
                    self._log(
                        f"Unequal video counts: {condition1}={video_number_condition1}, "
                        f"{condition2}={video_number_condition2}.", level="ERROR")
                    raise ValueError(f"Number of videos in {condition1} and {condition2} must be equal.")
            
                videos_condition1 = self.video_paths[condition1]
                videos_condition2 = self.video_paths[condition2]
            
                video_pairs = list(itertools.product(videos_condition1, videos_condition2))
                random.shuffle(video_pairs) 
            else:
                Pair = video_pairs_manual.pop(0)
                video_pairs = [tuple(Pair)]


                
            pair_index = 0
            while pair_index < len(video_pairs):
                video_path1, video_path2 = video_pairs[pair_index]
                pair_index += 1
                redo_pair = False
                correctness_Tracker = 0
                # anti-sidedness is evaluated per pair, so reset the tracker each pair
                Sidedness_Tracker = []
                try:
                    video_specific_data = self.data.copy()
                    video_name1 = os.path.basename(video_path1)
                    video_name2 = os.path.basename(video_path2)
                    video_specific_data.append(video_name1)
                    video_specific_data.append(video_name2)

                    if self.image_mode:
                        self.video_handler = ImageHandler(self.win, video_path1, video_path2, audio, self.image_display_duration)
                    else:
                        self.video_handler = VideoHandler(self.win, video_path1, video_path2, audio)
                    self.video_handler.load_videos()

                    video_duration = self.video_handler.movie1.duration*1000
                    if self.equalized_duration is not None:
                        # cap this pair to the shortest video; the equal-length check is
                        # skipped because every video is at least this long
                        video_duration = self.equalized_duration
                    elif abs(video_duration - self.video_handler.movie2.duration * 1000) > 1000:
                        self._log(
                            f"Video durations differ >1s: {video_name1}={video_duration/1000:.2f}s, "
                            f"{video_name2}={self.video_handler.movie2.duration:.2f}s.", level="ERROR")
                        raise ValueError(f"Video durations differ by more than one second. Video 1: {video_duration/1000:.2f}s, Video 2: {self.video_handler.movie2.duration:.2f}s")

                    video_specific_data.append(video_duration)
                    
                    end_limit1 = video_duration - end_limit

                    probe_times = self.RandomProbeCreator(video_duration = video_duration, num_probes = num_probes, min_gap = min_gap, start_limit = start_limit, end_limit = end_limit1, probe_display_time = probe_display_time, video_pause_duration = video_pause_duration, key_tracking_duration = key_tracking_duration)

                    if len(probe_times) < num_probes:
                        self._log(
                            f"{video_name1} vs {video_name2}: only {len(probe_times)}/{num_probes} "
                            f"probes placed (video too short for min_gap={min_gap}ms). "
                            f"Fewer probe rows will be logged.", level="WARNING")

                    probe_pairs = ProbeHandler(self.win, self.probe_paths).define_probe_pairs(num_probes)

                    switch_times = self.SwitchCreator(video_duration, probe_times, switch_limit, multi_switch, Min_switch_gap, key_tracking_duration, video_pause_duration)

                    # an empty gap means there was no room for a switch between two
                    # probes, so that probe's Switch_time cell stays empty (expected)
                    scheduled_gaps = sum(1 for g in switch_times if g)
                    self._log(
                        f"{video_name1} vs {video_name2}: {scheduled_gaps}/{len(switch_times)} "
                        f"probe gap(s) received a switch.")
                    for gap_idx, gap in enumerate(switch_times):
                        if not gap:
                            self._log(
                                f"No switch fit between probe {gap_idx + 1} and probe "
                                f"{gap_idx + 2} (gap < switch_limit + key_tracking + "
                                f"video_pause window = "
                                f"{switch_limit + int(key_tracking_duration*1000) + int(video_pause_duration*1000)}ms).",
                                level="WARNING")

                    self.video_handler.play_videos()

                    start_time = core.getTime() * 1000
                    Condition_Set = False
                    switch_times += [[] for _ in range(len(probe_times) - len(switch_times))]

                    # create the divider once; reused by every probe iteration and the
                    # end-of-video drain loop
                    if self.Video_devider:
                        devider = visual.Rect(
                            win=self.win,
                            width=self.win.size[0]/self.Video_devider_proportion,
                            height=self.win.size[1],
                            fillColor='black',
                            lineColor='black',
                            units='pix'
                        )

                    for probe_time, switch_times_list, (probe_left_path, probe_right_path) in zip(probe_times, switch_times, probe_pairs):
                        print((os.path.basename(probe_left_path), os.path.basename(probe_right_path)))

                        if not Condition_Set:
                            TCondition1 = condition1
                            TCondition2 = condition2
                            Condition_Set = True

                        # wait until probe time before processing any switches
                        while (core.getTime() * 1000) - start_time < probe_time:
                            if event.getKeys(keyList=['escape']):
                                start_time += self._break_pause(allow_redo=True)
                                if self._redo:
                                    redo_pair = True
                                    break
                            self.video_handler.draw_frame()
                            devider.draw() if self.Video_devider else None
                            self.win.flip()
                        if redo_pair:
                            break
                        
                        black_rect = visual.Rect(
                                                win=self.win,
                                                width=self.win.size[0],
                                                height=self.win.size[1],
                                                fillColor='black',
                                                lineColor='black',
                                                units='pix'
                                                )
                        
                        #self.video_handler.stop_videos()
                        #black_rect.draw()
                        #self.win.flip()

                        if switch_times_list:
                            first_switch_time = switch_times_list.pop(0)
                        else:
                            first_switch_time = None
                            
                        print("a probe with the time of", probe_time, "is displayed", "the real time is", core.getTime() * 1000 - start_time)
                        if self.Modification:
                            print("Modification is active, applying modifications to the probe display.")
                            probe_left_path, probe_right_path = self.Modification_Creator(TCondition1, TCondition2, self.Modification_Condition, probe_left_path, probe_right_path)

                        pre_probe_time = core.getTime()
                        probe_left, probe_right, real_probe_display_time = ProbeHandler.display_probe(
                            self,
                            probe_display_time,
                            first_quartile_x,
                            third_quartile_x,
                            probe_left_path,
                            probe_right_path,
                            proportion,
                            self.brightness_factor
                        )
                        post_probe_time = core.getTime()

                        timer = core.Clock()
                        pressed_keys = []
                        time_tracked = False
                        reaction_time = None
                        switch_triggered = False
                        Correct = "No Response"
                        event.clearEvents()

                        while timer.getTime() < key_tracking_duration:
                            keys = event.getKeys()
                            if 'escape' in keys:
                                start_time += self._break_pause(allow_redo=True)
                                if self._redo:
                                    redo_pair = True
                                break
                            if keys:
                                if not time_tracked:
                                    reaction_time = timer.getTime()
                                    time_tracked = True
                                pressed_keys.extend(keys)
                                Correct = self.Check_keys(pressed_keys,
                                                            probe_left,
                                                            probe_right,
                                                            TCondition1,
                                                            TCondition2)
                                if self.Flash_Feedback and Correct != "No Response":
                                    feedback_stim = visual.TextStim(self.win, text=self.language.get_translation("incorrect"), pos=(0, 0), height=50, color="red")
                                    if Correct == TCondition2:
                                        feedback_stim.pos = (third_quartile_x, 0)
                                        feedback_stim.text = self.language.get_translation("correct")
                                        feedback_stim.color = "green"
                                    if Correct == TCondition1:
                                        feedback_stim.pos = (first_quartile_x, 0)
                                        feedback_stim.text = self.language.get_translation("correct")
                                        feedback_stim.color = "green"
                            if timer.getTime() <= video_pause_duration:
                                black_rect.draw()
                                feedback_stim.draw() if self.Flash_Feedback and Correct != "No Response" else None
                            else: 
                                self.video_handler.draw_frame()
                                devider.draw() if self.Video_devider else None
                            self.win.flip()
                        if Correct == TCondition1 or Correct == TCondition2:
                            correctness_Tracker += 1

                        # capture the layout before the switch block below swaps the
                        # conditions, since this probe was answered in the current layout
                        Condition_Left = TCondition1
                        Condition_Right = TCondition2
                        Response_Left_or_Right = False
                        if Correct == TCondition1:
                            Response_Left_or_Right = "Left"
                            Sidedness_Tracker.append("Left")
                        if Correct == TCondition2:
                            Response_Left_or_Right = "Right"
                            Sidedness_Tracker.append("Right")

                        if redo_pair:
                            break

                        if first_switch_time is not None:
                            switch_triggered = False
                            while not switch_triggered:
                                now = (core.getTime() * 1000) - start_time

                                if now >= first_switch_time:
                                    self.video_handler.switch_positions()
                                    TCondition1, TCondition2 = TCondition2, TCondition1
                                    self._log(f"Switch occurred at {first_switch_time}ms; actual time: {now:.0f}ms.")
                                    switch_triggered = True
                                else:
                                    self.video_handler.draw_frame()
                                    if self.Video_devider:
                                        devider.draw()
                                    self.win.flip()
                        lag = post_probe_time - pre_probe_time - real_probe_display_time
                        probe_data = video_specific_data.copy()
                        probe_data.append(probe_time)
                        probe_data.append(first_switch_time)

                        probe_data.extend([probe_left, probe_right, pressed_keys, reaction_time,Correct,real_probe_display_time,lag, Condition_Left, Condition_Right, Response_Left_or_Right])
                        DataHandler().save_data_to_csv(self.participant_id, probe_data, self.headers, Practice)

                        for sw_time in switch_times_list:
                            while (core.getTime() * 1000) - start_time < sw_time:
                                self.video_handler.draw_frame()
                                devider.draw() if self.Video_devider else None
                                self.win.flip()
                            self.video_handler.switch_positions()
                            TCondition1, TCondition2 = TCondition2, TCondition1
                            self._log(f"Additional switch occurred at {sw_time}ms; actual time: {core.getTime() * 1000 - start_time:.0f}ms.")
                            
                            probe_data = video_specific_data.copy()
                            probe_data.append("No probe")
                            probe_data.append(sw_time)
                            probe_data.extend(["No probe", "No probe", "No probe", "No probe", "No probe", "No probe", "No probe", "No probe","No probe", "No probe"])
                            DataHandler().save_data_to_csv(self.participant_id, probe_data, self.headers, Practice)

                        if event.getKeys(keyList=['escape']):
                            start_time += self._break_pause(allow_redo=True)
                            if self._redo:
                                redo_pair = True
                                break
                except Exception as e:
                    self._log(
                        f"Error during pair {condition1} vs {condition2}: {e}", level="ERROR")
                    traceback.print_exc()
                    continue
                if not redo_pair and self.video_handler.movie1 is not None and self.video_handler.movie2 is not None:
                    video_end_time = start_time + video_duration
                    while (core.getTime() * 1000) < video_end_time:
                        if event.getKeys(keyList=['escape']):
                            video_end_time += self._break_pause(allow_redo=True)
                            if self._redo:
                                redo_pair = True
                                break
                        self.video_handler.draw_frame()
                        devider.draw() if self.Video_devider else None
                        self.win.flip()
                if redo_pair:
                    self.video_handler.stop_videos()
                    pair_index -= 1
                    continue
                actual_end = (core.getTime() * 1000) - start_time
                self._log(f"{video_name1} vs {video_name2} ended at {actual_end:.0f}ms (expected {video_duration:.0f}ms).")
                self.video_handler.stop_videos()
                self.win.flip()
                percentage = (correctness_Tracker / num_probes) * 100
                self._log(f"{video_name1} vs {video_name2}: {correctness_Tracker}/{num_probes} correct ({percentage:.1f}%).")
                DataHandler().write_participant_data(self.participant_id, key= f"Correct in comparing {video_name1} with {video_name2}", value= percentage, Practice=Practice)
                Accuracy_Tracker.append(percentage)
                rounded_percentage = round(percentage, 2)
                if self.Feedback:
                    if percentage > 80:
                        color = "green"
                    elif percentage > 60:
                        color = "yellow"
                    elif percentage > 40:
                        color = "orange"
                    else:
                        color = "red"
                    display_feedback = visual.TextStim(self.win, text=f"{self.language.get_translation('Accuracy')}:{rounded_percentage}%", pos=(0, 0), height=40, color=color)
                    display_feedback.draw()
                    self.win.flip()
                    core.wait(2)
                    
                # warn (per pair) if the participant favoured one side; does not
                # rebalance probe placement, which stays random
                if self.Anti_Sidedness:
                    right_responses = Sidedness_Tracker.count("Right")
                    left_responses = Sidedness_Tracker.count("Left")
                    total_responses = right_responses + left_responses
                    if total_responses > 0:
                        p_left = left_responses / total_responses
                        p_right = right_responses / total_responses
                        sidedness_index = abs(p_left - p_right)
                        if sidedness_index > self.Anti_Sidedness_Threshold:
                            self._log(
                                f"Anti-sidedness: response imbalance {sidedness_index:.2f} > "
                                f"threshold {self.Anti_Sidedness_Threshold} "
                                f"(Left={left_responses}, Right={right_responses}).", level="WARNING")
                            warning_text = self.language.get_translation("sidedness_warning")
                            warning_stim = visual.TextStim(self.win, text=warning_text, pos=(0, 0), height=30, color="red")
                            warning_stim.draw()
                            self.win.flip()
                            core.wait(5)
                            self.win.flip()
            cond_counter += 1

        DataHandler().write_participant_data(self.participant_id,key= "Accuracy", value= Accuracy_Tracker, Practice=Practice)
        mean_accuracy = np.mean(Accuracy_Tracker) if Accuracy_Tracker else 0
        DataHandler().write_participant_data(self.participant_id, key="Mean Accuracy", value=mean_accuracy, Practice=Practice)
        return correctness_Tracker

    def Check_keys(self, pressed_keys, probe_left, probe_right, TCondition1, TCondition2):
        key_list = ["num_1", "num_2", "num_3", "num_4", "num_6", "num_7", "num_8", "num_9", "right", "left", "up", "down","pageup", "pagedown","end", "home"]
        if pressed_keys:
            first_key = pressed_keys[0]
            if first_key in key_list:
                correct = self.check_response(probe_left, probe_right, key_list, first_key,TCondition1, TCondition2)
                return correct
            else:
                return False
        else:
            return False
    
    def check_response(self, probe_left, probe_right, key_list, first_key, TCondition1, TCondition2):
        left_probe_number = probe_left.split('.')[0]
        right_probe_number = probe_right.split('.')[0]
        numpad_mapping = {
            "num_1": "1",
            "num_2": "2",
            "num_3": "3",
            "num_4": "4",
            "num_6": "6",
            "num_7": "7",
            "num_8": "8",
            "num_9": "9",
            "end": "1",
            "down": "2",
            "pagedown": "3",
            "left": "4",
            "right": "6",
            "home": "7",
            "up": "8",
            "pageup": "9"
        }
        response_number = numpad_mapping.get(first_key, None)

        if response_number == left_probe_number:
            return TCondition1
        elif response_number == right_probe_number:
            return TCondition2
        else:
            return False

    def RandomProbeCreator(self, video_duration, num_probes, min_gap, start_limit, end_limit, probe_display_time, video_pause_duration, key_tracking_duration):
        """
        Generate random timestamps for probe interruptions.
        Ensures a minimum gap between probes.
        """
        min_gap_ms = min_gap
        if min_gap_ms < key_tracking_duration * 1000 + video_pause_duration * 1000 + 0.4:
            self._log(
                f"min_gap ({min_gap_ms}ms) is smaller than key_tracking + video_pause + 0.4s "
                f"({key_tracking_duration*1000 + video_pause_duration*1000 + 0.4:.0f}ms).", level="ERROR")
            raise ValueError("Minimum gap must be larger than the sum of key tracking duration, video pause duration and 0.4 seconds (in case of adjustment to participant capabilities).")
        
        interval = (end_limit - start_limit) // num_probes
        probe_times = []

        for i in range(num_probes):
            start = max(start_limit + i * interval, probe_times[-1] + min_gap_ms if probe_times else start_limit)
            end = start_limit + (i + 1) * interval - 1

            if start > end:
                self._log(
                    f"Could not place probe {i + 1}/{num_probes} with the given constraints "
                    f"(min_gap={min_gap_ms}ms, video too short). No probes will run for this pair.",
                    level="WARNING")
                return []

            candidate_time = random.randint(start, end)
            probe_times.append(candidate_time)

        return probe_times

        
    def SwitchCreator(self,
                    video_duration,
                    probe_times,
                    switch_limit,
                    multi_switch,
                    Min_switch_gap,
                    key_tracking_duration,
                    video_pause_duration):
        """
        Generate random timestamps for video position switches,
        ensuring no switch falls within the pause+tracking window
        after each probe.

        Args:
            video_duration (int): Total video duration (ms). (unused here)
            probe_times (list of int): Sorted list of probe timestamps (ms).
            switch_limit (int): Min ms before/end of interval to avoid.
            multi_switch (bool): If True, allow multiple switches per gap.
            Min_switch_gap (int): Min ms between two switches.
            key_tracking_duration (float): Seconds of key-tracking after probe.
            video_pause_duration (float): Seconds of black‐pause after probe.

        Returns:
            List[List[int]]: For each gap, a (possibly empty) sorted list of switch times.
        """

        # ensure sorted
        probe_times = sorted(probe_times)

        # convert your durations to ms
        track_ms = int(key_tracking_duration * 1000)
        pause_ms = int(video_pause_duration * 1000)

        switch_times = []

        # iterate over each gap between successive probes
        for i in range(len(probe_times) - 1):
            start_probe = probe_times[i]
            next_probe  = probe_times[i + 1]

            # earliest we can switch is after pause + tracking
            interval_start = start_probe + pause_ms + track_ms
            # latest is just before next_probe minus your switch_limit
            interval_end   = next_probe - switch_limit

            # if there’s no room, give back an empty list
            if interval_start > interval_end:
                switch_times.append([])
                continue

            if not multi_switch:
                # single random switch in the available window
                t = random.randint(interval_start, interval_end)
                switch_times.append([t])
            else:
                # generate multiple switches at least Min_switch_gap apart
                times = []
                current = interval_start
                while current <= interval_end:
                    sw = random.randint(current, interval_end)
                    times.append(sw)
                    current = sw + Min_switch_gap
                switch_times.append(sorted(times))

        return switch_times
    
    def _break_pause(self, allow_redo=True):
        """Handle an ESC press during the trials.

        Pauses the videos, shows the break menu, and acts on the choice:
        quit (closes the script), redo (sets ``self._redo``), or continue
        (resumes playback). Returns the number of milliseconds spent paused,
        to be added to the trial's time reference so playback continues from
        the same point.
        """
        self._redo = False
        self.video_handler.stop_videos()
        paused_at = core.getTime()
        action = show_break_screen(self.win, self.language, allow_redo=allow_redo)
        if action == 'quit':
            print("Experiment exited by the participant.")
            self.win.close()
            core.quit()
        if action == 'redo':
            self._redo = True
            return 0
        self.video_handler.play_videos()
        return (core.getTime() - paused_at) * 1000

    def pause_screen(self):
        """Pause the experiment and wait for user input to resume."""
        Header = visual.TextStim(
            self.win,
            text= "Pause",
            pos=(0, 200),
            height=40,
            color="yellow"
        )
        pause_text = visual.TextStim(self.win, text=self.language.get_translation("Pause"), pos=(0, 0), height=40)
        Header.draw()
        pause_text.draw()
        self.win.flip()

        event.waitKeys()
    
    def Modification_Creator(self, tcondition1, tcondition2, Modification_Condition, probe_left_path, probe_right_path):
        
        probe_left_path = probe_left_path
        probe_right_path = probe_right_path
        base_dir = os.path.dirname(os.path.abspath(__file__))
        Modification_probe = os.path.join(base_dir, "Resources", "ModificationIcon", "Modification.bmp")
        random_value = random.random()
        if random_value > self.Modification_Probability:
            print("No modification applied based on probability check.")
            return probe_left_path, probe_right_path
        if tcondition1 in Modification_Condition:
            probe_left_path = Modification_probe
            print("Probe left path modified to", probe_left_path)

        if tcondition2 in Modification_Condition:
            probe_right_path = Modification_probe
            print("Probe right path modified to", probe_right_path)
        if tcondition1 not in Modification_Condition and tcondition2 not in Modification_Condition:
            print(f"Modification condition {Modification_Condition} does not match any of the current conditions: {tcondition1}, {tcondition2}. No modification applied.")
        return probe_left_path, probe_right_path
    
class StimuliManager:
    IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp")
    VIDEO_EXTENSIONS = (".mp4",)

    def __init__(self, image_mode=False):
        """Initialize the stimuli manager.

        When image_mode is True the experiment stimuli are loaded from
        Resources/Images/ (image files only); otherwise from Resources/Videos/
        (.mp4 only). The Practice folder is scanned with the matching extension
        set, so with image_mode on only the images there are used, and with it
        off only the videos there are used.
        """
        script_dir = os.path.dirname(os.path.abspath(__file__))

        self.image_mode = image_mode
        self.stimulus_extensions = self.IMAGE_EXTENSIONS if image_mode else self.VIDEO_EXTENSIONS

        stim_folder = "Images" if image_mode else "Videos"
        self.video_path = os.path.join(script_dir, "Resources", stim_folder)
        if not os.path.exists(self.video_path):
            raise FileNotFoundError(f"Stimulus folder not found: {self.video_path}")

        self.probe_path = os.path.join(script_dir, "Resources", "Probes")
        if not os.path.exists(self.probe_path):
            raise FileNotFoundError(f"Probe folder not found: {self.probe_path}")

        self.practice_path = os.path.join(script_dir, "Resources", "Practice")
        if not os.path.exists(self.practice_path):
            raise FileNotFoundError(f"Practice folder not found: {self.practice_path}")

        self.probes = self.load_stimuli(self.probe_path, extensions=[".bmp"])

        self.videos = self.load_videos_by_condition(self.video_path)

        self.practice_videos = self.load_videos_by_condition(self.practice_path)


    def load_stimuli(self, path, extensions):
        """Load stimuli files with specified extensions"""
        return [os.path.join(path, f) for f in os.listdir(path) if any(f.endswith(ext) for ext in extensions)]

    def load_videos_by_condition(self, path):
        """
        Load stimulus files (videos or images, per the active mode) and group
        them by condition (e.g., A1, B1, etc.). Conditions are determined by the
        leading letters before any digits.
        """
        videos_by_condition = {}
        for video in os.listdir(path):
            if video.lower().endswith(self.stimulus_extensions):
                # condition is the leading letters before the first digit
                condition = ""
                for char in video:
                    if char.isalpha():
                        condition += char
                    else:
                        break

                if condition not in videos_by_condition:
                    videos_by_condition[condition] = []
                videos_by_condition[condition].append(os.path.join(path, video))

        return videos_by_condition

class Experiment:
    def __init__(self, config):
        """Initialize the experiment with a Config dataclass."""
        self.config = config

        self.win = visual.Window(
                    size=(1536, 960),
                    fullscr=True,
                    screen=1,
                    units='pix',
                    color="black")

        self.language = LanguageHandler(config.language)
        self.Introduction = Introduction(self.win, config.language, config.sessions, config.id_validation)
        self.StimuliManager = StimuliManager(image_mode=config.image_mode)


    def run(self):
        """Run the experiment"""
        config = self.config

        # some of these are modified during the capability adjustment below
        probe_display_time = config.probe_display_time
        brightness_factor = config.brightness_factor
        Practice = config.practice
        Demo = config.demo
        audio = config.audio
        create_audio = config.audio_creation
        adjust_to_participant_capabilities = config.adjust_to_participant_capabilities
        practice_probes = config.practice_probes
        correct_practice_probes_target = config.correct_practice_probes_target
        number_of_increments = config.number_of_increments
        max_probe_time = config.max_probe_time
        max_brightness = config.max_brightness

        stimuli_manager = StimuliManager(image_mode=config.image_mode)

        probes = stimuli_manager.probes
        videos = stimuli_manager.videos

        participant_id = self.Introduction.get_participant_id()

        if Practice:
            practice_videos = stimuli_manager.practice_videos
            if audio:
                stimuli = stimuli_manager.practice_videos.items()
                audio_list, break_point = self.Audio_creator(create_audio, stimuli)
                if break_point:
                    print("Please run the experiment again.")
                    self.win.close()
                    core.quit()
            else:
                audio_list = []
                    
            practice_ID = f"{participant_id}_practice"
            headers = DataHandler().create_csv_file(practice_ID, Practice= True)
            
            if Demo:
                self.Introduction.demo_of_probes(header= self.language.get_translation("DemoIntroHeader"), demo_text = self.language.get_translation("DemoIntroText"))

                probes = stimuli_manager.probes
                probe_practice = False
                while not probe_practice:
                    random.shuffle(probes)
                    number_of_probes = len(probes)
                    correct_tracker = 0
                    for probe in probes:
                        ProbeHandler.display_probe_single(self, probe)
                        probe = os.path.basename(probe)
                        key = event.waitKeys()
                        if key:
                            key = key[0]
                            Evaluation = DualProbeExperimentHandler.check_response(self, probe, probe, [], key, True, True)

                            if Evaluation:
                                visual.TextStim(self.win, text=self.language.get_translation("correct"), pos=(0, 0), height=40, color="green").draw()
                                self.win.flip()
                                core.wait(1)
                                correct_tracker += 1
                            else:
                                visual.TextStim(self.win, text=self.language.get_translation("incorrect"), pos=(0, 0), height=40, color="red").draw()
                                self.win.flip()
                                core.wait(1)
                    percentage = (correct_tracker / number_of_probes) * 100
                    if percentage > 80:
                        color = "green"
                    elif percentage > 60:
                        color = "yellow"
                    elif percentage > 40:
                        color = "orange"
                    else:
                        color = "red"
                    display_feedback = visual.TextStim(self.win, text=f"{self.language.get_translation('Accuracy')}:{percentage}%", pos=(0, 0), height=40, color=color)
                    display_feedback.draw()
                    self.win.flip()
                    core.wait(2)
                    probe_practice = self.Introduction.get_continue_to_experiment()


                self.Introduction.demo_of_probes(header= self.language.get_translation("DemoIntroFastProbeHeader"), demo_text = self.language.get_translation("DemoIntroFastProbeText"))
                self.win.flip()
                core.wait(2)
                correct_tracker = 0
                timed_practice = False
                while not timed_practice:
                    random.shuffle(probes)
                    number_of_probes = len(probes)
                    for probe in probes:
                        wait_time = random.choice([1, 1, 1, 1, 2, 2, 3])
                        core.wait(wait_time)
                        ProbeHandler.display_probe_single(self, probe)
                        probe = os.path.basename(probe)
                        core.wait(0.2)
                        self.win.flip()
                        key = event.waitKeys()
                        if key:
                            key = key[0]
                            Evaluation = DualProbeExperimentHandler.check_response(self, probe, probe, [], key, True, True)
                            
                            if Evaluation:
                                visual.TextStim(self.win, text=self.language.get_translation("correct"), pos=(0, 0), height=40, color="green").draw()
                                self.win.flip()
                                core.wait(1)
                                correct_tracker += 1
                                self.win.flip()
                            else:
                                visual.TextStim(self.win, text=self.language.get_translation("incorrect"), pos=(0, 0), height=40, color="red").draw()
                                self.win.flip()
                                core.wait(1)
                                self.win.flip()
                    percentage = (correct_tracker / number_of_probes) * 100
                    rounded_percentage = round(percentage, 2)
                    if percentage > 80:
                        color = "green"
                    elif percentage > 60:
                        color = "yellow"
                    elif percentage > 40:
                        color = "orange"
                    else:
                        color = "red"
                    display_feedback = visual.TextStim(self.win, text=f"{self.language.get_translation('Accuracy')}:{rounded_percentage}%", pos=(0, 0), height=40, color=color)
                    display_feedback.draw()
                    self.win.flip()
                    core.wait(2)
                    self.win.flip()
                    timed_practice = self.Introduction.get_continue_to_experiment()

            self.Introduction.demo_of_probes(header= self.language.get_translation("DemoIntroHeaderVideoPractice"), demo_text = self.language.get_translation("DemoIntroTextVideoPractice"))

            continue_to_experiment = False
            
            # PRACTICE
            self.practice_rounds = 0
            while continue_to_experiment == False:
                if not adjust_to_participant_capabilities:
                    practice_config = replace(config,
                        num_probes=practice_probes,
                        manual_condition=False,
                        manual_video=False,
                        feedback=True,
                        modification=False,
                        probe_display_time=probe_display_time,
                        brightness_factor=brightness_factor,
                    )
                    correctness_Tracker = DualProbeExperimentHandler(
                        self.win, practice_config, practice_ID, headers,
                        video_paths=practice_videos,
                        probe_paths=probes,
                        audio_list=audio_list,
                        is_practice=True,
                    ).run()

                    continue_to_experiment = self.Introduction.get_continue_to_experiment()

                if adjust_to_participant_capabilities:
                    practice_config = replace(config,
                        num_probes=practice_probes,
                        manual_condition=False,
                        manual_video=False,
                        feedback=True,
                        modification=False,
                        probe_display_time=probe_display_time,
                        brightness_factor=brightness_factor,
                    )
                    correctness_Tracker = DualProbeExperimentHandler(
                        self.win, practice_config, practice_ID, headers,
                        video_paths=practice_videos,
                        probe_paths=probes,
                        audio_list=audio_list,
                        is_practice=True,
                    ).run()


                    if correctness_Tracker < correct_practice_probes_target and self.practice_rounds < number_of_increments:
                        print(correctness_Tracker)
                        correctPercentage = round((correct_practice_probes_target/ practice_probes) * 100, 2)
                        print(correctPercentage)
                        inverse_percentage = round((1 - (correctness_Tracker / practice_probes)), 2)
                        print(inverse_percentage)
                        Increase_or_not = self.Introduction.adjust_to_capabilities(
                            header=self.language.get_translation("AdjustDifficultyHeaader"),
                            demo_text=f"{self.language.get_translation('AdjustDifficultyText1')} {(correctness_Tracker / practice_probes)*100}%. {self.language.get_translation('AdjustDifficultyText2')} {correctPercentage}%."
                        )
                        
                        if Increase_or_not:

                            self.practice_rounds += 1

                            base_bright_step = 1
                            base_time_step = 0.05

                            time_step = base_time_step *inverse_percentage
                            bright_step = base_bright_step *inverse_percentage

                            new_time = min(max_probe_time, probe_display_time + time_step)
                            new_brightness = min(max_brightness, brightness_factor + bright_step)

                            probe_display_time = new_time
                            brightness_factor = new_brightness

                            print(f"Probe display time adjusted to {probe_display_time:.2f}s with a step of {time_step:.2f}")
                            print(f"Brightness factor adjusted to {brightness_factor:.2f} with a step of {bright_step:.2f}")
                        
                        if not Increase_or_not:
                            self.practice_rounds += 1
                            print("Participant did not want to adjust the probe display time. The experiment will continue with the current settings.")

                    else:
                        DataHandler().write_participant_data(
                            practice_ID,
                            key='Adjustment',
                            value={
                                "probe_display_time": probe_display_time,
                                "practice_rounds": self.practice_rounds,
                                "brightness_factor": brightness_factor
                            },
                            Practice = True
                        )

                        break
        break_point = False
        if audio:
            stimuli = stimuli_manager.videos.items()
            audio_list, break_point = self.Audio_creator(create_audio, stimuli)
        else:
            audio_list = []

        if break_point:
            print("Please run the experiment again.")
            self.win.close()
            core.quit()
        


        headers = DataHandler().create_csv_file(participant_id, Practice= False)
        self.Introduction.demo_of_probes(header= self.language.get_translation("ExperimentIntroHeader"), demo_text = self.language.get_translation("ExperimentIntroText")) if Practice else None

        experiment_config = replace(config,
            probe_display_time=probe_display_time,
            brightness_factor=brightness_factor,
        )
        DualProbeExperimentHandler(
            self.win, experiment_config, participant_id, headers,
            video_paths=videos,
            probe_paths=probes,
            audio_list=audio_list,
        ).run()

        self.Introduction.demo_of_probes(header= self.language.get_translation("EndMessageHeader"), demo_text = self.language.get_translation("EndMessageText"))

    def Audio_creator(self, create_audio, stimuli):

        def extract_audio_in_python(video_path, out_path):
            """Extracts the audio track from video_path and saves it as out_path."""
            from moviepy import VideoFileClip # THIS BREAKS THE EXPERIMENT LATER SO IT CANNOT RUN IN THE SAME ITERATION AS THE EXPERIMENT THUS THE BREAKPOINT
            clip = VideoFileClip(video_path)
            if clip.audio is None:
                raise ValueError(f"No audio track found in {video_path}")
            clip.audio.write_audiofile(out_path, logger=None)
            clip.close()
            
        audio_list = []
        break_point = False
        for condition_name, video_list in stimuli:
                print(f"Condition: {condition_name}")
                for vid_path in video_list:
                    print(f"  Video path: {vid_path}")
                    base, _ = os.path.splitext(vid_path)
                    out_path = f"{base}.wav"
                    if not os.path.isfile(out_path):
                        if create_audio:
                            extract_audio_in_python(vid_path, out_path)
                            print(f"Extracted audio from {vid_path} to {out_path}")
                            break_point = True
                        else:
                            print(f"Audio file not found: {out_path}")
                            break_point = True
                    audio_list.append(out_path)
        return audio_list, break_point

