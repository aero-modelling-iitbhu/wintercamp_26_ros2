#!/usr/bin/env python3
"""Run this once:  python3 set_name.py     -> your name goes into every result file."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rescue_core.results import set_student_name

name = input("Your full name: ").strip()
if name:
    set_student_name(name)
    print(f"Saved. Result files will say: {name}")
