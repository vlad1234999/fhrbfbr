from setuptools import setup

PRC_DATA = """
load-display pandagles2
aux-display pandagles
"""

setup(
    name="MyGame",
    version="1.0",
    options={
        "build_apps": {
            "application_id": "com.vlad.mygame",
            "android_version_code": 1,
            "android_abis": ["arm64-v8a"],
            "gui_apps": {
                "MyGame": "main.py",
            },
            "platforms": [
                "android",
            ],
            "plugins": [
                "pandagles2",
                "pandagles",
                "p3openal_audio",
            ],
            "extra_prc_data": PRC_DATA,
            "include_patterns": [
                "**/*.png",
                "**/*.jpg",
                "**/*.egg",
                "**/*.bam",
                "**/*.gltf",
                "**/*.glb",
                "**/*.wav",
                "**/*.ogg",
                "**/*.mp3",
                "**/*.ttf",
            ],
        }
    },
)
