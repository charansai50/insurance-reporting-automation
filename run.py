#!/usr/bin/env python3
"""Convenience entry point:  python run.py --period daily"""
import sys
from src.pipeline import main

if __name__ == "__main__":
    sys.exit(main())
