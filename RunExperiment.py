"""
DUAL PROBE TASK - Experiment Runner
============================================

Entry point for running the experiment. Launch via RunExperiment.bat
(or: python RunExperiment.py). Edit experiment parameters in Settings.py.

Version 1.0
Based on the work of Ben Grafton, Stephanie Teng, and Colin MacLeod (2021)
https://doi.org/10.1016/j.brat.2021.103805
"""

import random
import warnings
from psychopy import logging

logging.console.setLevel(logging.ERROR)
warnings.filterwarnings("ignore")

from Settings import config
from Script import Experiment

if config.shuffle_videos:
    random.shuffle(config.manual_video_order)
if config.shuffle_conditions:
    random.shuffle(config.manual_condition_pairs)

experiment = Experiment(config)
experiment.run()
