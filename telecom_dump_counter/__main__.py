import tkinter as tk
from .app import TGCounter

def main():
    root = tk.Tk()
    TGCounter(root)
    root.mainloop()

if __name__ == '__main__':
    main()
