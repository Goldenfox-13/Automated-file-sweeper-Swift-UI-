import os, time, json, math, shutil, tkinter as tk
from tkinter import messagebox, filedialog

# ---------------- CONFIG ----------------
FOLDER = os.path.expanduser("~/Downloads")
MEMORY_FILE = "ai_memory.json"
HISTORY_FILE = "delete_history.json"
TRASH_FOLDER = os.path.join(FOLDER, "AI_Trash")

SAFE_EXT = [".tmp",".log",".bak",".old",".cache"]
AUTO_DELETE = False

os.makedirs(TRASH_FOLDER, exist_ok=True)

# ---------------- MEMORY & HISTORY ----------------
memory = json.load(open(MEMORY_FILE,"r")) if os.path.exists(MEMORY_FILE) else {"weights":[0.5,0.5,0.5]}
history = json.load(open(HISTORY_FILE,"r")) if os.path.exists(HISTORY_FILE) else []

# ---------------- NEURAL FUNCTIONS ----------------
def sigmoid(x): return 1/(1+math.exp(-x))
def features(path):
    size = os.path.getsize(path)/100_000_000
    age = (time.time()-os.path.getatime(path))/86400/365
    ext = os.path.splitext(path)[1].lower()
    junk = 1 if ext in SAFE_EXT else 0
    return [size, age, junk]
def predict(x):
    w = memory["weights"]
    return sigmoid(w[0]*x[0]+w[1]*x[1]+w[2]*x[2])
def train(x,y):
    lr=0.3
    pred=predict(x)
    error=y-pred
    for i in range(3): memory["weights"][i]+=lr*error*x[i]
    json.dump(memory, open(MEMORY_FILE,"w"))
def save_history(): json.dump(history, open(HISTORY_FILE,"w"))

# ---------------- SCAN FILES ----------------
def scan_files():
    file_list=[]
    score_map={}
    for root_dir, dirs, files in os.walk(FOLDER):
        if TRASH_FOLDER in root_dir: continue
        for f in files:
            path = os.path.join(root_dir,f)
            ext = os.path.splitext(path)[1].lower()
            if ext not in SAFE_EXT: continue
            try:
                x = features(path)
                s = predict(x)
                if s>0.4:
                    file_list.append(path)
                    score_map[path]=s
            except: pass
    return file_list, score_map

files,scores = scan_files()

# ---------------- GUI ----------------
root = tk.Tk()
root.title("🤖 Ultimate Safe AI File Cleaner")
root.configure(bg="#111")

listbox = tk.Listbox(root,width=120,bg="#222",fg="lime",selectbackground="#555")
listbox.pack()
history_box = tk.Listbox(root,width=120,bg="#111",fg="cyan")
history_box.pack()

live_status = tk.Label(root,text="Live: 0 files detected",bg="#111",fg="cyan")
live_status.pack()

def refresh_list():
    global files,scores
    files,scores = scan_files()
    listbox.delete(0,tk.END)
    for f in files: listbox.insert(tk.END,f"{f} → {int(scores[f]*100)}% junk")
    history_box.delete(0,tk.END)
    for h in history: history_box.insert(tk.END,h)
    live_status.config(text=f"Live: {len(files)} junk files detected")

refresh_list()

# ---------------- BUTTON FUNCTIONS ----------------
def pick_folder():
    global FOLDER, TRASH_FOLDER
    folder = filedialog.askdirectory()
    if folder:
        FOLDER = folder
        TRASH_FOLDER = os.path.join(FOLDER,"AI_Trash")
        os.makedirs(TRASH_FOLDER, exist_ok=True)
        refresh_list()

def explain():
    sel=listbox.curselection()
    if not sel: messagebox.showinfo("Select file","Click a file first."); return
    path=files[sel[0]]
    messagebox.showinfo("AI Reason",
        f"File:\n{path}\n\nJunk probability: {int(scores[path]*100)}%\nBased on: Size, Age, Type, Past choices")

def delete_file():
    sel=listbox.curselection()
    if not sel: messagebox.showinfo("Select file","Click a file first."); return
    path=files[sel[0]]
    dest=os.path.join(TRASH_FOLDER, os.path.basename(path))
    counter=1
    while os.path.exists(dest):
        dest=os.path.join(TRASH_FOLDER, f"{counter}_{os.path.basename(path)}")
        counter+=1
    shutil.move(path,dest)
    history.append({"deleted":dest,"original":path})
    save_history()
    train(features(path),1)
    refresh_list()

def keep_file():
    sel=listbox.curselection()
    if not sel: messagebox.showinfo("Select file","Click a file first."); return
    path=files[sel[0]]
    train(features(path),0)
    refresh_list()

def panic_undo():
    for item in history[:]:
        try:
            shutil.move(item["deleted"],item["original"])
            history_box.insert(tk.END,f"Restored: {item['original']}")
            history.remove(item)
        except: pass
    save_history()
    refresh_list()
    messagebox.showinfo("Undo","All junk files restored to original locations.")

def toggle_auto():
    global AUTO_DELETE
    AUTO_DELETE = not AUTO_DELETE
    status.config(text=f"AUTO DELETE: {'ON' if AUTO_DELETE else 'OFF'}")
    if AUTO_DELETE:
        for f in files[:]: delete_file()

# ---------------- BUTTONS ----------------
tk.Button(root,text="📂 Pick Folder",command=pick_folder,bg="#333",fg="white").pack()
tk.Button(root,text="🧠 Explain WHY",command=explain,bg="#003",fg="white").pack()
tk.Button(root,text="🗑 Delete (Safe Trash)",command=delete_file,bg="#300",fg="white").pack()
tk.Button(root,text="❌ Keep",command=keep_file,bg="#033",fg="white").pack()
tk.Button(root,text="🚨 PANIC UNDO",command=panic_undo,bg="red",fg="white").pack()
status=tk.Label(root,text=f"AUTO DELETE: {'ON' if AUTO_DELETE else 'OFF'}",bg="#111",fg="cyan")
status.pack()
tk.Button(root,text="⚡ Toggle Auto-Delete",command=toggle_auto,bg="#550",fg="white").pack()

root.mainloop()
