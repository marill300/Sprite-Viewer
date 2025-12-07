import tkinter as tk
from tkinterdnd2 import TkinterDnD
from gui import SpriteViewerApp
import os
import sys

if __name__ == "__main__":
    root = TkinterDnD.Tk()

    if getattr(sys, 'frozen', False):
        icon_path = os.path.join(sys._MEIPASS, 'my_icon.png')
    else:
        icon_path = 'my_icon.png'

    try:
        icon = tk.PhotoImage(file=icon_path)
        root.tk.call('wm', 'iconphoto', root._w, icon)
    except Exception as e:
        print(f"Error loading icon: {e}")

    app = SpriteViewerApp(root)
    root.mainloop()
