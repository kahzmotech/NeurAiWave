#!/usr/bin/python3 -I
"""Starts NeurAiWave. -I keeps files in the current folder from being loaded."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from neuraiwave.__main__ import main  # noqa: E402

main()
