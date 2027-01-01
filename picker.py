import tkinter as tk
from tkinter import filedialog
root=tk.Tk()
root.withdraw()
root.attributes('-topmost',True)
path=filedialog.askdirectory(parent=root,title='RepoNexa — select project folder')
root.destroy()
print(path)
