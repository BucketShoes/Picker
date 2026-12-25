"""Builds docs/games.js: the games in src/ for the website (docs/index.html?games). Run it again after changing a game.

    py hardware/firmware/web/build.py

Needs Emscripten: git clone https://github.com/emscripten-core/emsdk, then in it `py emsdk.py install latest` and
`py emsdk.py activate latest`. Looked for in EMSDK, or ~/emsdk.
"""
import os
import subprocess
import sys

FW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(os.path.dirname(FW)), "docs", "games.js")
SDK = os.environ.get("EMSDK", os.path.expanduser("~/emsdk"))
SRC = ["main", "ui", "scores", "buttons", "picker", "dice", "turns", "quiz", "react", "potato", "moles", "simon"]

cmd = [sys.executable, os.path.join(SDK, "upstream", "emscripten", "emcc.py"), "-std=c++17", "-O2", "-Wall", "-Wextra",
       "-Iweb/shim", "-Isim/shim", "-Isrc", "web/web.cpp", *(f"src/{s}.cpp" for s in SRC),
       "-sASYNCIFY",                # the games wait in loops; this lets the browser run in between
       "-sMODULARIZE", "-sEXPORT_NAME=PickerGames", "-sENVIRONMENT=web", "-sSINGLE_FILE",
       "-sEXPORTED_RUNTIME_METHODS=HEAPU8", "-o", OUT]
subprocess.run(cmd, cwd=FW, check=True, env={**os.environ, "EM_CONFIG": os.path.join(SDK, ".emscripten")})
print(OUT, os.path.getsize(OUT), "bytes")
