from setuptools import setup

setup(
    name="PandaGame",
    version="1.0.0",
    options={
        "build_apps": {
            "gui_apps": {
                "PandaGame": "main.py",
            },
            "include_patterns": [
                "**/*.png",
                "**/*.jpg",
                "**/*.egg",
                "**/*.bam",
                "**/*.gltf",
                "**/*.glb",
                "**/*.ogg",
                "**/*.wav",
                "**/*.ttf",
            ],
            "plugins": [
                "pandagl",
                "p3openal_audio",
            ],
            "platforms": [
                "win_amd64",
                "manylinux2014_x86_64",
            ],
        }
    }
)

