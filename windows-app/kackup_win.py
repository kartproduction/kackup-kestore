import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


TEXTS = {
    "en": {
        "title": "Kackup & Kestore — Windows ADB Companion",
        "header": "Kackup & Kestore",
        "sub": "Split-APK Backup & Missing-App Restore via ADB",
        "lang_btn": "EN • ने",
        "btn_devices": "Check ADB Devices",
        "btn_backup": "Backup Split APKs",
        "btn_load": "Load Manifest (.json)",
        "btn_restore": "Restore Missing Apps",
        "adb_bin": "ADB binary: {path}",
        "ready": "Ready. Enable USB Debugging on your phone and click 'Check ADB Devices'.",
        "adb_not_found": "adb not found. Install Android Platform Tools or place adb.exe next to this app.",
        "no_pkgs": "No third-party packages found or device not authorized.",
        "backing_up": "Found {count} third-party apps. Backing up split APKs to {dir} ...",
        "backup_done": "Backup complete! Saved {count} apps and {manifest}.",
        "loaded_manifest": "Loaded manifest ({count} apps) from {path}",
        "no_manifest": "No manifest loaded. Backup first or click 'Load Manifest (.json)'.",
        "skip_installed": "[SKIP] {pkg} is already installed.",
        "miss_local": "[MISS] No local APK files found for {pkg}; skipping.",
        "restored_ok": "[RESTORED] {pkg} ({splits} split APK(s)) -> {out}",
        "restore_fail": "[FAIL] {pkg}: {err}",
        "restore_done": "Restore finished: {restored} restored, {skipped} already installed.",
        "manifest_err": "Manifest Error"
    },
    "ne": {
        "title": "Kackup & Kestore — विन्डोज ADB कम्प्यानियन",
        "header": "Kackup & Kestore",
        "sub": "ADB मार्फत स्प्लिट-APK ब्याकअप र छुटेका एप रिस्टोर",
        "lang_btn": "ने • EN",
        "btn_devices": "ADB डिभाइस जाँच्नुहोस्",
        "btn_backup": "स्प्लिट APK ब्याकअप गर्नुहोस्",
        "btn_load": "म्यानिफेस्ट लोड (.json)",
        "btn_restore": "छुटेका एप रिस्टोर गर्नुहोस्",
        "adb_bin": "ADB फाइल: {path}",
        "ready": "तयार छ। फोनमा USB Debugging अन गर्नुहोस् र 'ADB डिभाइस जाँच्नुहोस्' थिच्नुहोस्।",
        "adb_not_found": "adb भेटिएन। Android Platform Tools इन्स्टल गर्नुहोस् वा adb.exe यही फोल्डरमा राख्नुहोस्।",
        "no_pkgs": "कुनै थर्ड-पार्टी एप भेटिएन वा डिभाइस अनुमति दिइएको छैन।",
        "backing_up": "{count} वटा एप भेटिए। {dir} मा स्प्लिट APK ब्याकअप हुँदैछ...",
        "backup_done": "ब्याकअप पूरा भयो! {count} एप र {manifest} सुरक्षित गरियो।",
        "loaded_manifest": "{path} बाट म्यानिफेस्ट लोड भयो ({count} एप)।",
        "no_manifest": "म्यानिफेस्ट लोड गरिएको छैन। पहिले ब्याकअप गर्नुहोस् वा 'म्यानिफेस्ट लोड (.json)' थिच्नुहोस्।",
        "skip_installed": "[छोडियो] {pkg} पहिले नै इन्स्टल छ।",
        "miss_local": "[फाइल छैन] {pkg} को लोकल APK फाइल भेटिएन; छोडियो।",
        "restored_ok": "[रिस्टोर भयो] {pkg} ({splits} स्प्लिट APK) -> {out}",
        "restore_fail": "[असफल] {pkg}: {err}",
        "restore_done": "रिस्टोर पूरा भयो: {restored} रिस्टोर भयो, {skipped} पहिले नै इन्स्टल थिए।",
        "manifest_err": "म्यानिफेस्ट त्रुटि"
    }
}


TEXTS["en"].update({"busy": "Please wait, a task is still running.", "no_device": "No authorized device. Connect the phone and accept the USB debugging prompt.",
    "partial": "[FAIL] {pkg}: incomplete or changed APK set; not used.", "data_note": "NOTE: only APKs are saved. App data, logins and chats are NOT backed up."})
TEXTS["ne"].update({"busy": "कृपया पर्खनुहोस्, काम चलिरहेको छ।", "no_device": "अनुमति प्राप्त डिभाइस छैन। फोन जोडेर USB debugging अनुमति दिनुहोस्।",
    "partial": "[असफल] {pkg}: APK फाइलहरू अधुरा वा बदलिएका छन्।", "data_note": "ध्यान दिनुहोस्: APK मात्र सेभ हुन्छ। एपको डाटा, लगइन र च्याट ब्याकअप हुँदैन।"})


def app_dir() -> str:
    # In a PyInstaller one-file EXE, __file__ is a temp folder, so use the EXE's own path.
    return os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))


def find_adb_executable() -> str:
    bundled = os.path.join(app_dir(), "adb.exe")
    return bundled if os.path.exists(bundled) else (shutil.which("adb") or "adb")


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class KackupWinApp:
    def __init__(self, root):
        self.root, self.lang, self.busy = root, "en", False
        self.adb_path = find_adb_executable()
        self.apps, self.base_dir = [], ""
        self.backup_root = os.path.join(app_dir(), "kackup_backup")
        self.messages = queue.Queue()
        root.geometry("760x520")

        top = tk.Frame(root)
        top.pack(fill="x", padx=12, pady=(10, 0))
        self.lang_btn = tk.Button(top, command=self.toggle_language)
        self.lang_btn.pack(side="right")
        self.device = ttk.Combobox(top, state="readonly", width=32)
        self.device.pack(side="left")
        self.lbl_header = tk.Label(root, font=("Segoe UI", 16, "bold"))
        self.lbl_header.pack()
        self.lbl_sub = tk.Label(root)
        self.lbl_sub.pack()

        bar = tk.Frame(root)
        bar.pack(pady=10)
        self.buttons = {}
        for col, (key, cmd) in enumerate([
                ("btn_devices", lambda: self.start(self.check_devices)),
                ("btn_backup", lambda: self.start(self.backup_split_apks)),
                ("btn_load", self.load_manifest),
                ("btn_restore", lambda: self.start(self.restore_missing_apps))]):
            self.buttons[key] = tk.Button(bar, command=cmd)
            self.buttons[key].grid(row=0, column=col, padx=5)
        self.log = tk.Text(root, height=18, width=82)
        self.log.pack(padx=12, pady=8, fill="both", expand=True)

        self.apply_translations()
        self.append_log(self.t("adb_bin", path=self.adb_path))
        self.append_log(self.t("ready"))
        self.append_log(self.t("data_note"))
        self.poll()

    def t(self, key, **kwargs):
        return TEXTS[self.lang][key].format(**kwargs)

    def apply_translations(self):
        self.root.title(self.t("title"))
        self.lang_btn.config(text=self.t("lang_btn"))
        self.lbl_header.config(text=self.t("header"))
        self.lbl_sub.config(text=self.t("sub"))
        for key, button in self.buttons.items():
            button.config(text=self.t(key))

    def toggle_language(self):
        self.lang = "ne" if self.lang == "en" else "en"
        self.apply_translations()

    def append_log(self, text):  # safe to call from the worker thread
        self.messages.put(text)

    def poll(self):
        while not self.messages.empty():
            self.log.insert("end", self.messages.get() + "\n")
            self.log.see("end")
        self.root.after(100, self.poll)

    def start(self, task):
        if self.busy:
            self.append_log(self.t("busy"))
            return
        self.busy = True
        serial = self.device.get()

        def work():
            try:
                task(serial)
            except Exception as exc:
                self.append_log(f"[ERROR] {exc}")
            finally:
                self.busy = False
        threading.Thread(target=work, daemon=True).start()

    def run_adb(self, args, serial="", timeout=60):
        cmd = [self.adb_path] + (["-s", serial] if serial else []) + args
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return p.returncode, p.stdout.strip(), p.stderr.strip()
        except FileNotFoundError:
            return 1, "", self.t("adb_not_found")
        except Exception as exc:
            return 1, "", str(exc)

    def check_devices(self, serial=""):
        code, out, err = self.run_adb(["devices"])
        self.append_log(out if code == 0 else f"[ERROR] {err}")
        found = [l.split()[0] for l in out.splitlines() if l.split()[1:] == ["device"]]
        chosen = serial if serial in found else (found[0] if found else "")
        self.root.after(0, lambda: (self.device.config(values=found), self.device.set(chosen)))
        if not chosen:
            self.append_log(self.t("no_device"))
        return chosen

    def list_packages(self, serial, *flags):
        """Returns None on failure, so a failed query is never read as 'nothing installed'."""
        code, out, err = self.run_adb(["shell", "pm", "list", "packages", *flags], serial)
        if code != 0:
            self.append_log(f"[ERROR] {err or out}")
            return None
        return {l.strip()[8:] for l in out.splitlines() if l.strip().startswith("package:")}

    def backup_split_apks(self, serial):
        serial = self.check_devices(serial)
        if not serial:
            return
        pkgs = self.list_packages(serial, "-3")
        if not pkgs:
            self.append_log(self.t("no_pkgs"))
            return
        # A new folder each time: backing up a wiped phone can't overwrite an older backup.
        folder = os.path.join(self.backup_root, time.strftime("%Y%m%d-%H%M%S"))
        os.makedirs(folder)
        self.append_log(self.t("backing_up", count=len(pkgs), dir=folder))
        apps = []
        for pkg in sorted(pkgs):
            code, out, _ = self.run_adb(["shell", "pm", "path", pkg], serial)
            remote = [l.strip()[8:] for l in out.splitlines() if l.strip().startswith("package:")]
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", pkg)
            os.makedirs(os.path.join(folder, safe), exist_ok=True)
            splits, hashes = [], {}
            for path in remote:
                rel = f"{safe}/{os.path.basename(path)}"
                dest = os.path.join(folder, rel)
                if self.run_adb(["pull", path, dest], serial, 600)[0] != 0 or not os.path.exists(dest):
                    break
                splits.append(rel)
                hashes[rel] = sha256(dest)
            if code != 0 or not remote or len(splits) != len(remote):
                self.append_log(self.t("partial", pkg=pkg))
                continue
            apps.append({"name": pkg.split(".")[-1].capitalize(), "packageName": pkg, "splits": splits, "sha256": hashes})
            self.append_log(f"  [OK] {pkg} ({len(splits)})")
        manifest = os.path.join(folder, "kackup-manifest.json")
        with open(manifest, "w", encoding="utf-8") as f:
            json.dump({"app": "Kackup & Kestore", "schemaVersion": 1, "apps": apps}, f, indent=2)
        self.apps, self.base_dir = apps, folder
        self.append_log(self.t("backup_done", count=len(apps), manifest=manifest))

    def read_manifest(self, path):
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        apps = data if isinstance(data, list) else data.get("apps")
        if not isinstance(apps, list) or not all(isinstance(a, dict) for a in apps):
            raise ValueError("Not a Kackup manifest")
        self.apps, self.base_dir = apps, os.path.dirname(os.path.abspath(path))

    def load_manifest(self):
        if self.busy:
            self.append_log(self.t("busy"))
            return
        path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            self.read_manifest(path)
            self.append_log(self.t("loaded_manifest", count=len(self.apps), path=path))
        except Exception as exc:
            messagebox.showerror(self.t("manifest_err"), str(exc))

    def local_apks(self, entry):
        """All split files of an app, or [] if any is missing, altered or outside the backup folder."""
        base = os.path.realpath(self.base_dir)
        paths = []
        for s in entry.get("splits") or []:
            path = os.path.realpath(os.path.join(base, str(s).replace("\\", "/")))
            expected = (entry.get("sha256") or {}).get(s)
            if not path.startswith(os.path.join(base, "")) or not os.path.isfile(path):
                return []
            if expected and sha256(path) != expected:
                return []
            paths.append(path)
        return paths

    def restore_missing_apps(self, serial):
        if not self.apps:
            self.append_log(self.t("no_manifest"))
            return
        serial = self.check_devices(serial)
        installed = self.list_packages(serial) if serial else None
        if installed is None:
            return
        restored = skipped = 0
        for entry in self.apps:
            pkg = entry.get("packageName")
            if not pkg:
                continue
            if pkg in installed:
                skipped += 1
                self.append_log(self.t("skip_installed", pkg=pkg))
                continue
            apks = self.local_apks(entry)
            if not apks:
                self.append_log(self.t("partial", pkg=pkg))
                continue
            code, out, err = self.run_adb(["install-multiple", "-r", *apks], serial, 600)
            if code == 0:
                restored += 1
                self.append_log(self.t("restored_ok", pkg=pkg, splits=len(apks), out=out))
            else:
                self.append_log(self.t("restore_fail", pkg=pkg, err=err or out))
        self.append_log(self.t("restore_done", restored=restored, skipped=skipped))


if __name__ == "__main__":
    root = tk.Tk()
    KackupWinApp(root)
    root.mainloop()
