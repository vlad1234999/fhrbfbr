# Создано APK Builder. Можно править руками.
from setuptools import setup

setup(
    name="gta6apk",
    version="1.0",
    options={
        "build_apps": {
            "include_patterns": ['assets/**/*'],
            "exclude_patterns": ["build/**/*", "dist/**/*", "**/*.bat", "**/__pycache__/**/*"],
            "gui_apps": {"gta6apk": "main.py"},
            "plugins": ['pandagles2', 'p3openal_audio', 'p3ffmpeg'],
            "platforms": ["android_21_arm64_v8a"],
            "log_filename": "$USER_APPDATA/gta6apk/output.log",
            "log_append": False,
        }
    },
)
