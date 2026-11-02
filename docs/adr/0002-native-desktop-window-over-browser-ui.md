# MeshMaster is a native desktop window, not a browser-based app

MeshMaster runs as a native desktop window built with PySide6, not as a Python server with a browser front end or a hosted web app. A native window runs on Windows, macOS, and Linux from one Python codebase, and it draws the 3D view directly, which keeps the trackball and face picking simple. A browser front end would need a bridge between the page and Python on every interaction, and a hosted app is unnecessary for personal use.
