[app]
title = KOC.AI Studio
package.name = kocaistudio
package.domain = org.pbl6
source.dir = .
source.include_exts = py,png,jpg,ttf,txt,md
source.exclude_dirs = tests,scripts,bin,.buildozer,__pycache__
version = 0.1.0
requirements = python3,kivy==2.3.1,httpx==0.28.1,certifi,tzdata
orientation = portrait
fullscreen = 0
android.permissions = INTERNET
android.minapi = 24
android.archs = arm64-v8a

[buildozer]
log_level = 2
warn_on_root = 1
