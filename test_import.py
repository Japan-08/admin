#!/usr/bin/env python3
"""
Test script to verify backend imports work correctly.
"""
import sys
import os

# Add current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from backend.main import app
    print("✅ Backend imports successfully!")
    print(f"✅ FastAPI app created: {app.title}")
    print(f"✅ App version: {app.version}")
except Exception as e:
    print(f"❌ Import failed: {e}")
    sys.exit(1)
