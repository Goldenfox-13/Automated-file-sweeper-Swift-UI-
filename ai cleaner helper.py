import os, time, json, math, shutil, tkinter as tk
from tkinter import messagebox, filedialog

# ---------------- CONFIG ----------------
FOLDER = os.path.expanduser("~/Downloads")
MEMORY_FILE = "ai_memory.json"
HISTORY_FILE = "delete_history.json"
TRASH_FOLDER = os.path.join(FOLDER, "AI_Trash")

SAFE_EXT = [".tmp",".log",".bak",".old",".cache"]
TEXT_EXT = [".txt", ".log", ".csv", ".json"]
AUTO_DELETE = False
TOP_N = 10  # number of top suspicious files to highlight

os.makedirs(TRASH_FOLDER, exist_ok=True)

# ---------------- MEMORY & HISTORY ----------------
memory = json.load(open(MEMORY_FILE,"r")) if os.path.exists(MEMORY_FILE) else {"weights":[0.5,0.5,0.5,0.5]}
history = json.load(open(HISTORY_FILE,"r")) if os.path.exists(HISTORY_FILE) else []

# ---------------- NEURAL FUNCTIONS ----------------
def sigmoid(x): return 1/(1+math.exp(-x))

def content_analysis(path):
    ext = os.path.splitext(path)[1].lower()
    if ext not in TEXT_EXT: return 0
    try:
        with open(path, "r", errors="ignore") as f:
            text = f.read(5000)
        if not text.strip(): return 1
        junk_chars = sum(c in "~`!@#$%^&*()_+=[]{}\\|;:'\",.<>/?0123456789" for c in text)
        return min(1, junk_chars/len(text))
    except: return 0

def features(path):
    size = os.path.getsize(path)/100_000_000
    age = (time.time()-os.path.getatime(path))/86400/365
    ext = os.path.splitext(path)[1].lower()
    junk = 1 if ext in SAFE_EXT else 0
    content_score = content_analysis(path)
    return [size, age, junk, content_score]

def predict(x):
    return sigmoid(sum(memory["weights"][i]*x[i] for i in range(4)))

def train(x,y):
    lr = 0.3
    pred = predict(x)
    error = y - pred
    for i in range(4): memory["weights"][i] += lr*error*x[i]
    json.dump(memory, open(MEMORY_FILE,"w"))

def save_history(): json.dump(history, open(HISTORY_FILE,"w"))

# ---------------- SCAN FILES ----------------
def scan_files():
    file_list=[]
    score_map={}
    for root_dir, dirs, files_in_dir in os.walk(FOLDER):
        if TRASH_FOLDER in root_dir: continue
        for f in files_in_dir:
            path = os.path.join(root_dir,f)
            ext = os.path.splitext(path)[1].lower()
            if ext not in SAFE_EXT+TEXT_EXT: continue
            try:
                x = features(path)
                s = predict(x)
                if s>0.4:
                    file_list.append(path)
                    score_map[path]=s
            except: pass
    return file_list, score_map

# ---------------- GUI ----------------
root = tk.Tk()
root.title("🤖 Tandem AI File Cleaner with Suspicious Panel")
root.configure(bg="#111")

listbox = tk.Listbox(root,width=120,bg="#222",fg="lime",selectbackground="#555")
listbox.pack()
history_box = tk.Listbox(root,width=120,bg="#111",fg="cyan")
history_box.pack()
suspicious_box = tk.Listbox(root,width=120,bg="#111",fg="orange")
suspicious_box.pack()
live_status = tk.Label(root,text="Live: 0 files detected",bg="#111",fg="cyan")
live_status.pack()
status=tk.Label(root,text=f"AUTO DELETE: {'ON' if AUTO_DELETE else 'OFF'}",bg="#111",fg="cyan")
status.pack()

files, scores = scan_files()

# ---------------- FILE OPERATIONS ----------------
def delete_file_by_path(path):
    if path not in files: return
    dest = os.path.join(TRASH_FOLDER, os.path.basename(path))
    counter = 1
    while os.path.exists(dest):
        dest = os.path.join(TRASH_FOLDER, f"{counter}_{os.path.basename(path)}")
        counter += 1
    shutil.move(path, dest)
    history.append({"deleted": dest, "original": path})
    save_history()
    train(features(path),1)

def keep_file_by_path(path):
    if path not in files: return
    train(features(path),0)

# ---------------- LIVE SCAN ----------------
def live_scan():
    global files,scores
    files,scores = scan_files()
    files.sort(key=lambda f: scores[f], reverse=True)
    
    # Update main listbox
    listbox.delete(0, tk.END)
    for f in files: listbox.insert(tk.END,f"{f} → {int(scores[f]*100)}% junk")
    
    # Update history
    history_box.delete(0, tk.END)
    for h in history: history_box.insert(tk.END,h)
    
    # Update suspicious panel
    suspicious_box.delete(0, tk.END)
    top_files = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:TOP_N]
    for f,s in top_files:
        suspicious_box.insert(tk.END,f"{f} → {int(s*100)}% junk")
    
    live_status.config(text=f"Live: {len(files)} junk files detected")
    
    # Auto-delete
    if AUTO_DELETE:
        for f in files[:]:
            delete_file_by_path(f)
    
    root.after(5000, live_scan)

# ---------------- BUTTON FUNCTIONS ----------------
def pick_folder():
    global FOLDER, TRASH_FOLDER
    folder = filedialog.askdirectory()
    if folder:
        FOLDER = folder
        TRASH_FOLDER = os.path.join(FOLDER,"AI_Trash")
        os.makedirs(TRASH_FOLDER, exist_ok=True)
        live_scan()

def explain():
    sel=listbox.curselection()
    if not sel: messagebox.showinfo("Select file","Click a file first."); return
    path=files[sel[0]]
    messagebox.showinfo("AI Reason",
        f"File:\n{path}\n\nJunk probability: {int(scores[path]*100)}%\nBased on: Size, Age, Type, Content, Past choices")

def delete_file():
    sel=listbox.curselection()
    if not sel: messagebox.showinfo("Select file","Click a file first."); return
    path=files[sel[0]]
    delete_file_by_path(path)
    live_scan()

def keep_file():
    sel=listbox.curselection()
    if not sel: messagebox.showinfo("Select file","Click a file first."); return
    path=files[sel[0]]
    keep_file_by_path(path)
    live_scan()

def panic_undo():
    for item in history[:]:
        try:
            shutil.move(item["deleted"], item["original"])
            history_box.insert(tk.END,f"Restored: {item['original']}")
            train(features(item["original"]),0)
            history.remove(item)
        except: pass
    save_history()
    live_scan()
    messagebox.showinfo("Undo","All junk files restored to original locations.")

def toggle_auto():
    global AUTO_DELETE
    AUTO_DELETE = not AUTO_DELETE
    status.config(text=f"AUTO DELETE: {'ON' if AUTO_DELETE else 'OFF'}")

def preview_document():
    sel=listbox.curselection()
    if not sel: messagebox.showinfo("Select file","Click a file first."); return
    path = files[sel[0]]
    ext = os.path.splitext(path)[1].lower()
    if ext not in TEXT_EXT:
        messagebox.showinfo("Preview Failed","Cannot preview this file type."); return
    try:
        with open(path,"r",errors="ignore") as f:
            content = f.read(2000)
        messagebox.showinfo(f"Preview: {os.path.basename(path)}", content)
    except:
        messagebox.showinfo("Preview Failed","Cannot read this file.")

# ---------------- BUTTONS ----------------
tk.Button(root,text="📂 Pick Folder",command=pick_folder,bg="#333",fg="white").pack()
tk.Button(root,text="🔍 Preview Document",command=preview_document,bg="#555",fg="white").pack()
tk.Button(root,text="🧠 Explain WHY",command=explain,bg="#003",fg="white").pack()
tk.Button(root,text="🗑 Delete (Safe Trash)",command=delete_file,bg="#300",fg="white").pack()
tk.Button(root,text="❌ Keep",command=keep_file,bg="#033",fg="white").pack()
tk.Button(root,text="🚨 PANIC UNDO",command=panic_undo,bg="red",fg="white").pack()
tk.Button(root,text="⚡ Toggle Auto-Delete",command=toggle_auto,bg="#550",fg="white").pack()

# Start live scanning
live_scan()
root.mainloop()

