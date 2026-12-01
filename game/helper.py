"""
Helper for the chess game: finds the project folders and makes sure the
libraries (pygame-ce, python-chess) are available before the game imports them.

Folder layout (ROOT is the main folder):
    ROOT/game/        chess_game.py, helper.py
    ROOT/images/      the 12 piece PNGs
    ROOT/installers/  installer.py, requirements.txt
    ROOT/libs/        win/, linux/, mac/   (filled by the installer)
"""
import os
import subprocess
import sys

# --- Project folders ---
GAME_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(GAME_DIR)
IMAGE_DIR = os.path.join(ROOT_DIR, "images")
LIBS_DIR = os.path.join(ROOT_DIR, "libs")
INSTALLER_SCRIPT = os.path.join(ROOT_DIR, "installers", "installer.py")


def get_platform_folder():
    """Name of the libs sub-folder that matches this computer's OS."""
    if sys.platform.startswith("win"):
        return "win"
    if sys.platform == "darwin":
        return "mac"
    return "linux"


def libs_are_ready(libs_path):
    """True if the bundled pygame and chess libraries are already in place."""
    return (os.path.isdir(os.path.join(libs_path, "pygame")) and
            os.path.isdir(os.path.join(libs_path, "chess")))


def first_run_setup():
    """
    Call this BEFORE importing chess / pygame.
    Downloads the libraries on the first run (by running the installer),
    then tells Python to look in the bundled libs folder.
    """
    folder = get_platform_folder()
    libs_path = os.path.join(LIBS_DIR, folder)

    if not libs_are_ready(libs_path):
        print("First run: downloading required libraries (needs internet)...")
        result = subprocess.run([sys.executable, INSTALLER_SCRIPT, folder])

        if result.returncode != 0 or not libs_are_ready(libs_path):
            print("Could not download the libraries. "
                  "Trying libraries installed on this computer instead...")

    # Make Python look in the bundled folder first
    if os.path.isdir(libs_path):
        sys.path.insert(0, libs_path)
