from setuptools import setup

setup(
    name="MyGame",
    version="1.0",
    options={
        "build_apps": {
            "application_id": "com.vlad.mygame",
            "android_version_code": 1,
            "gui_apps": {
                "MyGame": "main.py",
            },
            "platforms": [
                "win_amd64",
                "android_arm64",
            ],
            "plugins": [
                "pandagl",
                "pandagles2",
                "p3openal_audio",
            ],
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
