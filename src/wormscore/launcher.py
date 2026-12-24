"""Classic launcher: a small window that runs each step without typing commands.

Kept as a fallback for the home screen (home.py): wormscore.exe --classic or
wormscore-launcher --classic. It does the same thing as the command line.
"""
import json
import os
import queue
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __version__

SETTINGS = Path.home() / ".wormscore.json"


class Launcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"wormscore {__version__}")
        self.geometry("760x560")
        self.minsize(640, 460)
        self.project = tk.StringVar(value=self._last_project())
        self.finished = tk.BooleanVar(value=False)
        self.msgs = queue.Queue()
        self.server = None
        self.server_project = None   # the project self.server serves
        self.busy = False
        self._build()
        self._status()
        self.after(100, self._drain)
        self.protocol("WM_DELETE_WINDOW", self._close)

    # -------------------------------------------------------------- layout
    def _build(self):
        pad = {"padx": 12, "pady": 6}
        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="Project folder").pack(side="left")
        ttk.Entry(top, textvariable=self.project).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(top, text="Open...", command=self._choose).pack(side="left")
        ttk.Button(top, text="New...", command=self._new).pack(side="left", padx=(6, 0))
        ttk.Button(top, text="Demo...", command=self._demo).pack(side="left", padx=(6, 0))

        steps = ttk.LabelFrame(self, text="Steps")
        steps.pack(fill="x", **pad)
        rows = [
            ("1. Scan data", "List every file and image; identify channels from metadata.", self._inventory),
            ("2. Build blind set", "Apply inclusion rules, assign random codes, measure suggested spots.", self._prepare),
            ("3. Score", "Open the scoring app in your browser.", self._app),
            ("4. Unblind", "Join scores, numbers and the key. Only after scoring is finished.", self._unblind),
        ]
        for i, (label, hint, fn) in enumerate(rows):
            ttk.Button(steps, text=label, width=20, command=fn).grid(row=i, column=0, sticky="w", padx=8, pady=4)
            ttk.Label(steps, text=hint, foreground="#555").grid(row=i, column=1, sticky="w")
        ttk.Checkbutton(steps, text="I have finished scoring", variable=self.finished).grid(
            row=3, column=2, sticky="w", padx=8)

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", padx=12)
        ttk.Button(bottom, text="Open project folder", command=self._open_folder).pack(side="left")
        ttk.Button(bottom, text="Edit config.json", command=self._edit_config).pack(side="left", padx=6)

        self.log = tk.Text(self, height=14, wrap="word", state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, **pad)

    # -------------------------------------------------------------- helpers
    def _last_project(self):
        try:
            return json.loads(SETTINGS.read_text(encoding="utf-8")).get("project", "")
        except (OSError, ValueError):
            return ""

    def _remember(self):
        # review of 1.26.31: this wrote {"project"} only, wiping the home screen's recent projects, theme,
        # skipped version, window sizes and the update check; the project is now merged in
        try:
            s = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            s = {}
        if not isinstance(s, dict):
            s = {}
        path = str(Path(self.project.get()))
        key = os.path.normcase(os.path.normpath(path))
        recent = [q for q in s.get("recent", []) if isinstance(q, str) and q
                  and os.path.normcase(os.path.normpath(q)) != key]
        s["project"], s["recent"] = path, ([path] + recent)[:8]
        try:
            SETTINGS.write_text(json.dumps(s, indent=1), encoding="utf-8")
        except OSError:
            pass

    def _stop_server(self):
        """review of 1.26.31: the scoring server is closed before Build and Unblind (as the home screen
        does) and when another project is chosen, so 3. Score never serves the previous project."""
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            self.say("Scoring app closed. Open it again with 3. Score.")

    def say(self, text):
        self.msgs.put(str(text))

    def _drain(self):
        while not self.msgs.empty():
            self.log.configure(state="normal")
            self.log.insert("end", self.msgs.get() + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.after(100, self._drain)

    def _need_project(self):
        p = Path(self.project.get())
        if not (p / "config.json").exists():
            messagebox.showwarning("wormscore", "Choose a project folder that has a config.json (or make a new one).")
            return None
        self._remember()
        return p

    def _run(self, title, fn):
        if self.busy:
            messagebox.showinfo("wormscore", "Another step is still running.")
            return
        self.busy = True
        self.say(f"--- {title} ---")

        def work():
            try:
                fn()
                self.say(f"--- {title}: done ---")
            except SystemExit as exc:
                self.say(f"Stopped: {exc}")
            except Exception as exc:  # shown to the user rather than lost
                self.say(f"Error: {type(exc).__name__}: {exc}")
            finally:
                self.busy = False
        threading.Thread(target=work, daemon=True).start()

    # -------------------------------------------------------------- actions
    def _status(self):
        """Say which steps are already done, so nobody reruns a long step by accident."""
        p = Path(self.project.get())
        if not (p / "config.json").exists():
            return
        done = []
        if (p / "outputs" / "inventory.csv").exists():
            done.append("1")
        if (p / "key" / "key.csv").exists() and (p / "blind").is_dir():
            done.append("2")
        if done:
            self.say(f"Project: {p}. Already done: step {' and '.join(done)}."
                     + (" Go to 3. Score." if "2" in done else ""))

    def _choose(self):
        d = filedialog.askdirectory(title="Choose a project folder")
        if d:
            self.project.set(d)
            self._remember()
            self._status()

    def _new(self):
        d = filedialog.askdirectory(title="Choose an empty folder for the new project")
        if not d:
            return
        from .config import template
        cfg = Path(d) / "config.json"
        if cfg.exists():
            messagebox.showinfo("wormscore", "That folder already has a config.json; opening it.")
        else:
            cfg.write_text(json.dumps(template(Path(d).name), indent=2), encoding="utf-8")
            self.say(f"Created {cfg}. Edit 'sources' so it points at your images, then run step 1.")
        self.project.set(d)
        self._remember()
        self._edit_config()

    def _demo(self):
        d = filedialog.askdirectory(title="Choose an empty folder for the demo project")
        if not d:
            return
        real = messagebox.askyesno("Demo", "Use real worm images? This downloads 4 heads (about 230 MB, "
                                           "CC BY 4.0).\n\nNo makes 20 simulated worms instead.")
        self.project.set(d)
        self._remember()
        if real:
            from .realdemo import make_real_demo
            self._run("make demo", lambda: make_real_demo(d, log=self.say))
        else:
            from .demo import make_demo
            self._run("make demo", lambda: make_demo(d, log=self.say))

    def _inventory(self):
        p = self._need_project()
        if p:
            from .pipeline import inventory
            self._run("scan data", lambda: inventory(p, log=self.say))

    def _prepare(self):
        p = self._need_project()
        if not p:
            return
        from .pipeline import prepare
        reassign = add = False
        if (p / "key" / "key.csv").exists():
            scored = (p / "scoring").exists() and any((p / "scoring").iterdir())
            if scored:
                answer = messagebox.askyesnocancel(
                    "wormscore", "A blind set already exists and scoring has started.\n\n"
                    "Yes: ADD new images (run 1. Scan data first). Existing codes and images stay the same; "
                    "new images get codes after the last one.\n"
                    "No: rebuild keeping the current codes (only if settings changed; takes a while).\n"
                    "Cancel: do nothing.\n\nDo not score while it runs.")
                if answer is None:
                    return
                add = answer
            else:
                answer = messagebox.askyesnocancel(
                    "wormscore", "A blind set already exists, so you can go straight to 3. Score.\n\n"
                    "Rebuilding takes a while; only do it if images or settings changed. "
                    "Do not score while it runs.\n\n"
                    "Yes: rebuild with NEW codes (only if images were added or removed).\n"
                    "No: rebuild keeping the current codes.\n"
                    "Cancel: do nothing.")
                if answer is None:
                    return
                reassign = answer
        if not self.busy:
            self._stop_server()
        self._run("build blind set", lambda: prepare(p, reassign=reassign, add=add, log=self.say))

    def _app(self):
        p = self._need_project()
        if not p:
            return
        if self.busy:
            messagebox.showinfo("wormscore", "A step is still running. Wait until the log says it is done, "
                                "then open the scoring app.")
            return
        if self.server is not None and self.server_project != p:
            self._stop_server()               # another project was chosen since
        if self.server is not None:
            webbrowser.open(self.server_url)
            return
        from .server import make_server
        try:
            self.server = make_server(p, port=0)
        except SystemExit as exc:
            self.say(f"Stopped: {exc}")
            return
        self.server_project = p
        self.server_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.say(f"Scoring app running at {self.server_url} (keep this window open while scoring)")
        webbrowser.open(self.server_url)

    def _unblind(self):
        p = self._need_project()
        if not p:
            return
        if not self.finished.get():
            messagebox.showinfo("wormscore", "Tick 'I have finished scoring' first. Unblinding reveals genotypes.")
            return
        from . import config as C
        from .unblind import unblind
        scores = p / "scoring" / "scores.json"
        n = len(json.loads(scores.read_text(encoding="utf-8"))) if scores.exists() else 0
        need = C.load(p)["unblinding"]["min_scored_worms"]
        coded = sum(d.is_dir() for d in (p / "blind").iterdir()) if (p / "blind").is_dir() else 0
        anyway = False
        if n < need:
            anyway = messagebox.askyesno(
                "wormscore", f"Only {n} images are scored; {C.minimum_said(p, need, coded)}.\n\n"
                "Unblind anyway? (Choosing Yes is recorded in log.md.)")
            if not anyway:
                return
        if not self.busy:
            self._stop_server()
        self._run("unblind", lambda: unblind(p, finished=True, anyway=anyway, log=self.say))

    def _open_folder(self):
        p = Path(self.project.get())
        if p.is_dir():
            os.startfile(p) if hasattr(os, "startfile") else webbrowser.open(p.as_uri())

    def _edit_config(self):
        p = Path(self.project.get()) / "config.json"
        if p.exists():
            os.startfile(p) if hasattr(os, "startfile") else webbrowser.open(p.as_uri())

    def _close(self):
        if self.server is not None:
            self.server.shutdown()
        self.destroy()


def main():
    from .home import dpi_aware
    dpi_aware()
    Launcher().mainloop()


if __name__ == "__main__":
    main()
