BUILD INSTRUCTIONS

You open the terminal in the path and do the command:

pyinstaller --onefile --windowed --icon=my_icon.png --add-data "animations.py;." --add-data "exporter.py;." --add-data "gui.py;." sprite_viewer.py
