
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import glob
import subprocess
import threading
import json
import hashlib
import platform
import ctypes
from datetime import datetime

APP_NAME = "NEXUS ANTIVIRUS"
VERSION = "4.1"

BG = "#101321"
PANEL = "#191e30"
CARD = "#222a40"
CYAN = "#00ffcc"
WHITE = "#f4f7ff"
MUTED = "#aab4ce"
RED = "#ff647c"
GREEN = "#5cff9d"
YELLOW = "#ffd166"

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE = os.path.join(ROOT_DIR, "nexus_history.json")
MAX_HISTORY = 100

history = []
scan_active = False
scan_buttons = []


def ui(callback, *args):
    root.after(0, lambda: callback(*args))


def defender_path():
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pd = os.environ.get("ProgramData", r"C:\ProgramData")

    paths = [
        os.path.join(
            pf, "Windows Defender", "MpCmdRun.exe"
        )
    ]

    paths += glob.glob(os.path.join(
        pd,
        "Microsoft",
        "Windows Defender",
        "Platform",
        "*",
        "MpCmdRun.exe"
    ))

    paths = [p for p in paths if os.path.isfile(p)]

    return max(
        paths,
        key=os.path.getmtime,
        default=None
    )


def set_status(text, color=MUTED):
    status_label.config(text=text, fg=color)


def render_history():
    history_box.config(state="normal")
    history_box.delete("1.0", tk.END)

    history_box.insert(
        tk.END,
        "\n".join(history) if history else "Henüz kayıt yok."
    )

    history_box.config(state="disabled")


def save_history():
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(
                history[:MAX_HISTORY],
                f,
                ensure_ascii=False,
                indent=2
            )
    except OSError as e:
        set_status("Geçmiş kaydedilemedi: " + str(e), YELLOW)


def add_history(kind, result):
    stamp = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

    history.insert(
        0,
        f"[{stamp}] {kind}: {result}"
    )

    del history[MAX_HISTORY:]

    save_history()
    render_history()
    # Ana menü sayaçlarını ve son işlem bilgisini canlı güncelle.
    if "home_widgets" in globals():
        home_refresh()


def load_history():
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            history.extend(
                str(x) for x in data[:MAX_HISTORY]
            )

    except (OSError, json.JSONDecodeError):
        pass

    render_history()


def set_scan_controls(disabled):
    state = "disabled" if disabled else "normal"

    for button in scan_buttons:
        button.config(state=state)

    security_button.config(state=state)
    hash_button.config(state=state)


# ---------------- DEFENDER TARAMASI ----------------

def scan_done(kind, code, out, err):
    global scan_active

    scan_active = False
    progress.stop()
    set_scan_controls(False)

    if code == 0:
        set_status(
            "Defender tarama komutu tamamlandı.",
            GREEN
        )

        add_history(kind, "Komut tamamlandı")

        details = out or "Defender komutu tamamlandı."

        if err:
            details += "\n\nEk bilgi:\n" + err

        messagebox.showinfo(
            APP_NAME,
            kind + " tamamlandı.\n\n" + details
        )

    else:
        set_status(
            f"Tarama başarısız. Hata kodu: {code}",
            RED
        )

        add_history(
            kind,
            f"Başarısız (kod {code})"
        )

        messagebox.showerror(
            APP_NAME,
            f"{kind} başarısız oldu.\n"
            f"Hata kodu: {code}\n\n"
            f"{err or out or 'Ayrıntı yok.'}"
        )


def scan_error(kind, error):
    global scan_active

    scan_active = False
    progress.stop()
    set_scan_controls(False)

    set_status(
        "Tarama sırasında hata oluştu.",
        RED
    )

    add_history(kind, "Hata")

    messagebox.showerror(APP_NAME, error)


def start_scan(scan_type, target=None):
    global scan_active

    if scan_active:
        messagebox.showwarning(
            APP_NAME,
            "Bir tarama zaten çalışıyor."
        )
        return

    exe = defender_path()

    if not exe:
        messagebox.showerror(
            APP_NAME,
            "Windows Defender tarama aracı bulunamadı."
        )
        return

    command = [
        exe,
        "-Scan",
        "-ScanType",
        str(scan_type)
    ]

    if scan_type == 3:
        if not target or not os.path.exists(target):
            messagebox.showerror(
                APP_NAME,
                "Geçerli bir dosya veya klasör seçilmedi."
            )
            return

        command += ["-File", target]

    kind = {
        1: "Hızlı tarama",
        2: "Tam tarama",
        3: "Özel tarama"
    }[scan_type]

    scan_active = True

    set_scan_controls(True)
    progress.start(12)

    set_status(kind + " çalışıyor...", CYAN)

    add_history(kind, "Başlatıldı")

    def worker():
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=None,
                creationflags=getattr(
                    subprocess,
                    "CREATE_NO_WINDOW",
                    0
                )
            )

            ui(
                scan_done,
                kind,
                result.returncode,
                (result.stdout or "").strip(),
                (result.stderr or "").strip()
            )

        except Exception as e:
            ui(scan_error, kind, str(e))

    threading.Thread(
        target=worker,
        daemon=True
    ).start()


def quick_scan():
    start_scan(1)


def full_scan():
    if messagebox.askyesno(
        APP_NAME,
        "Tam tarama uzun sürebilir. Başlatılsın mı?"
    ):
        start_scan(2)


def custom_scan():
    target = filedialog.askopenfilename(
        title="Taranacak dosyayı seç"
    )

    if not target:
        target = filedialog.askdirectory(
            title="Taranacak klasörü seç"
        )

    if target:
        start_scan(3, target)


# ---------------- WINDOWS GÜVENLİĞİ ----------------

def open_security():
    try:
        os.startfile("windowsdefender:")

    except Exception:
        try:
            subprocess.Popen(
                ["explorer.exe", "windowsdefender:"]
            )

        except Exception as e:
            messagebox.showerror(APP_NAME, str(e))


def security_error(error):
    security_button.config(state="normal")

    set_status(
        "Güvenlik durumu okunamadı.",
        RED
    )

    messagebox.showerror(APP_NAME, error)


def security_result(data):
    security_button.config(state="normal")

    service = data.get("AMServiceEnabled")
    antivirus = data.get("AntivirusEnabled")
    realtime = data.get("RealTimeProtectionEnabled")

    updated = data.get(
        "AntivirusSignatureLastUpdated",
        "Bilinmiyor"
    )

    def status(value):
        if value is True:
            return "Açık"
        if value is False:
            return "Kapalı"
        return "Bilinmiyor"

    all_on = (
        service is True
        and antivirus is True
        and realtime is True
    )

    set_status(
        "Güvenlik durumu kontrol edildi.",
        GREEN if all_on else YELLOW
    )

    messagebox.showinfo(
        APP_NAME + " | Güvenlik",
        f"Defender servisi: {status(service)}\n"
        f"Antivirüs: {status(antivirus)}\n"
        f"Gerçek zamanlı koruma: {status(realtime)}\n"
        f"Son imza güncellemesi: {updated}"
    )


def check_security():
    set_status(
        "Windows güvenliği kontrol ediliyor...",
        CYAN
    )

    security_button.config(state="disabled")

    def worker():
        try:
            ps = (
                "Get-MpComputerStatus | Select-Object "
                "AMServiceEnabled,"
                "AntivirusEnabled,"
                "RealTimeProtectionEnabled,"
                "AntivirusSignatureLastUpdated "
                "| ConvertTo-Json -Compress"
            )

            result = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    ps
                ],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=20,
                creationflags=getattr(
                    subprocess,
                    "CREATE_NO_WINDOW",
                    0
                )
            )

            if result.returncode or not result.stdout.strip():
                raise RuntimeError(
                    result.stderr.strip()
                    or "Defender durumu okunamadı."
                )

            ui(
                security_result,
                json.loads(result.stdout)
            )

        except Exception as e:
            ui(security_error, str(e))

    threading.Thread(
        target=worker,
        daemon=True
    ).start()


# ---------------- DOSYA ANALİZİ ----------------

def hash_file():
    path = filedialog.askopenfilename(
        title="Analiz edilecek dosyayı seç"
    )

    if not path:
        return

    hash_button.config(state="disabled")

    set_status(
        "Dosya bilgileri ve SHA-256 hesaplanıyor...",
        CYAN
    )

    def worker():
        try:
            digest = hashlib.sha256()

            with open(path, "rb") as f:
                for block in iter(
                    lambda: f.read(1024 * 1024),
                    b""
                ):
                    digest.update(block)

            size = os.path.getsize(path)

            ui(
                hash_result,
                path,
                size,
                digest.hexdigest()
            )

        except Exception as e:
            ui(hash_error, str(e))

    threading.Thread(
        target=worker,
        daemon=True
    ).start()


def hash_result(path, size, digest):
    hash_button.config(state="normal")

    set_status(
        "Dosya analizi tamamlandı.",
        GREEN
    )

    add_history(
        "Dosya analizi",
        os.path.basename(path)
    )

    messagebox.showinfo(
        "NEXUS | Dosya Analizi",
        f"Dosya: {os.path.basename(path)}\n"
        f"Konum: {path}\n"
        f"Boyut: {size:,} bayt "
        f"({size / (1024 ** 2):.2f} MB)\n\n"
        f"SHA-256:\n{digest}\n\n"
        "Not: SHA-256 dosyayı tanımlar; "
        "tek başına zararlı olup olmadığını belirlemez."
    )


def hash_error(error):
    hash_button.config(state="normal")

    set_status(
        "Dosya analizi başarısız.",
        RED
    )

    messagebox.showerror(APP_NAME, error)


# ---------------- SİSTEM BİLGİLERİ ----------------

def system_info():
    ram = "Bilinmiyor"

    if os.name == "nt":

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)
            ]

        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(mem)

        if ctypes.windll.kernel32.GlobalMemoryStatusEx(
            ctypes.byref(mem)
        ):
            ram = (
                f"{mem.ullTotalPhys / (1024 ** 3):.1f} GB toplam, "
                f"%{mem.dwMemoryLoad} kullanım"
            )

    messagebox.showinfo(
        "NEXUS | Sistem Bilgileri",
        f"İşletim sistemi: {platform.system()} "
        f"{platform.release()}\n"
        f"Sürüm: {platform.version()}\n"
        f"İşlemci: {platform.processor() or 'Bilinmiyor'}\n"
        f"Mimari: {platform.machine()}\n"
        f"RAM: {ram}\n"
        f"Python: {platform.python_version()}"
    )


# ---------------- NEXUS AI ----------------

def ai_add(text, tag):
    chat.config(state="normal")

    chat.insert(
        tk.END,
        text + "\n\n",
        tag
    )

    chat.config(state="disabled")
    chat.see(tk.END)


def ai_send(event=None):
    raw = ai_entry.get().strip()
    q = raw.lower()

    if not q:
        return

    ai_add("Siz: " + raw, "user")

    ai_entry.delete(0, tk.END)

    if any(x in q for x in ("selam", "merhaba", "hey")):
        answer = (
            "Merhaba! Ben Nexus AI 2.0. 🛡️ "
            "Nasıl yardımcı olayım?"
        )

    elif "nasılsın" in q:
        answer = (
            "Sistemler hazır! "
            "NEXUS v4.1 görev başında. 😎"
        )

    elif "kimsin" in q or "ismin ne" in q:
        answer = (
            "Ben NEXUS AI 2.0, uygulama içindeki "
            "yerleşik komut asistanıyım. "
            "Bağımsız bir çevrim içi yapay zekâ değilim."
        )

    elif "geçmiş" in q or "son tarama" in q:
        answer = (
            history[0]
            if history
            else "Henüz kayıt bulunmuyor."
        )

    elif "durum" in q or "koruma" in q or "defender" in q:
        answer = "Windows Defender durumu kontrol ediliyor."
        root.after(250, check_security)

    elif "tam tarama" in q or "kapsamlı" in q:
        answer = "Tam tarama için onay penceresi açılıyor."
        root.after(250, full_scan)

    elif "klasör" in q or "özel tara" in q or "dosya tara" in q:
        answer = "Taranacak dosyayı veya klasörü seçebilirsin."
        root.after(250, custom_scan)

    elif "dosya analiz" in q or "sha256" in q or "hash" in q:
        answer = "Analiz edilecek dosyayı seçebilirsin."
        root.after(250, hash_file)

    elif "sistem bilgi" in q or "bilgisayarım" in q:
        answer = "Sistem bilgileri açılıyor."
        root.after(250, system_info)

    elif "hızlı tarama" in q or q == "tara" or "virüs" in q:
        answer = "Hızlı tarama başlatılıyor."
        root.after(250, quick_scan)

    elif "yardım" in q or "komut" in q or "ne yap" in q:
        answer = (
            "Komutlarım:\n"
            "• hızlı tarama\n"
            "• tam tarama\n"
            "• klasör tara\n"
            "• güvenlik durumu\n"
            "• tarama geçmişi\n"
            "• dosya analiz\n"
            "• sistem bilgileri\n"
            "• Defender aç"
        )

    elif "aç" in q and "güvenlik" in q:
        answer = "Windows Güvenliği açılıyor."
        root.after(250, open_security)

    else:
        answer = (
            "Bu komutu henüz tanımıyorum. "
            "'yardım' yazarak komutları görebilirsin."
        )

    ai_add(
        "Nexus AI: " + answer,
        "ai"
    )


# ---------------- YENİ ANA MENÜ / ARAYÜZ ----------------

root = tk.Tk()
root.title(f"{APP_NAME} v{VERSION}")
try:
    # Windows ekran ölçeklendirmesinde bulanıklığı azaltmayı dener.
    if os.name == "nt":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
root.geometry("1120x760")
root.minsize(940, 650)
root.configure(bg=BG)

style = ttk.Style()
style.theme_use("clam")
style.configure(
    "Nexus.Horizontal.TProgressbar",
    troughcolor=CARD,
    background=CYAN,
    bordercolor=CARD,
    lightcolor=CYAN,
    darkcolor=CYAN
)

# Ana iskelet
sidebar = tk.Frame(root, bg="#0b0e19", width=220)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

main_area = tk.Frame(root, bg=BG)
main_area.pack(side="right", fill="both", expand=True)

# Sol menü başlığı
brand = tk.Frame(sidebar, bg="#0b0e19")
brand.pack(fill="x", padx=18, pady=(24, 28))

tk.Label(
    brand, text="⬡ NEXUS", font=("Arial", 23, "bold"),
    bg="#0b0e19", fg=CYAN
).pack(anchor="w")

tk.Label(
    brand, text="ANTIVIRUS  /  v4.1", font=("Arial", 8, "bold"),
    bg="#0b0e19", fg=MUTED
).pack(anchor="w", pady=(5, 0))

tk.Frame(sidebar, bg="#293149", height=1).pack(fill="x", padx=16, pady=(0, 18))

# Sayfaların yer aldığı alan
page_host = tk.Frame(main_area, bg=BG)
page_host.pack(fill="both", expand=True, padx=24, pady=(18, 10))

pages = {}
nav_buttons = {}
current_page = None


def create_page(name):
    frame = tk.Frame(page_host, bg=BG)
    pages[name] = frame
    return frame


def show_page(name):
    global current_page
    if name not in pages:
        return
    for page in pages.values():
        page.pack_forget()
    pages[name].pack(fill="both", expand=True)
    current_page = name

    for key, button in nav_buttons.items():
        active = key == name
        button.config(
            bg="#173b3b" if active else "#0b0e19",
            fg=CYAN if active else MUTED,
            activebackground="#173b3b"
        )


def nav_button(label, page_name, icon):
    button = tk.Button(
        sidebar,
        text=f"{icon}   {label}",
        command=lambda: show_page(page_name),
        bg="#0b0e19",
        fg=MUTED,
        activebackground="#173b3b",
        activeforeground=CYAN,
        font=("Arial", 10, "bold"),
        anchor="w",
        relief="flat",
        bd=0,
        cursor="hand2",
        padx=18,
        pady=13
    )
    button.pack(fill="x", padx=10, pady=3)
    nav_buttons[page_name] = button


# Alt kısım menüsü
tk.Frame(sidebar, bg="#293149", height=1).pack(
    side="bottom", fill="x", padx=16, pady=(10, 12)
)
tk.Button(
    sidebar, text="⏻   ÇIKIŞ", command=root.destroy,
    bg="#0b0e19", fg=RED, activebackground="#351c2a",
    activeforeground=WHITE, font=("Arial", 10, "bold"),
    anchor="w", relief="flat", bd=0, cursor="hand2",
    padx=18, pady=14
).pack(side="bottom", fill="x", padx=10, pady=(0, 12))

# Sayfaları oluştur
home_page = create_page("Ana Menü")
security_page = create_page("Güvenlik")
history_page = create_page("Geçmiş")
ai_page = create_page("NEXUS AI")
system_page = create_page("Sistem")

nav_button("Ana Menü", "Ana Menü", "⌂")
nav_button("Güvenlik Merkezi", "Güvenlik", "◈")
nav_button("Tarama Geçmişi", "Geçmiş", "▤")
nav_button("NEXUS AI", "NEXUS AI", "✧")
nav_button("Sistem Bilgileri", "Sistem", "⚙")


def page_heading(parent, title, subtitle):
    tk.Label(
        parent, text=title, font=("Arial", 22, "bold"),
        bg=BG, fg=WHITE
    ).pack(anchor="w")
    tk.Label(
        parent, text=subtitle, font=("Arial", 10),
        bg=BG, fg=MUTED
    ).pack(anchor="w", pady=(5, 18))


def make_card(parent, title, value, detail, accent=CYAN):
    card = tk.Frame(parent, bg=PANEL, padx=16, pady=14)
    tk.Label(
        card, text=title.upper(), font=("Arial", 8, "bold"),
        bg=PANEL, fg=MUTED
    ).pack(anchor="w")
    tk.Label(
        card, text=value, font=("Arial", 19, "bold"),
        bg=PANEL, fg=accent
    ).pack(anchor="w", pady=(7, 2))
    tk.Label(
        card, text=detail, font=("Arial", 8),
        bg=PANEL, fg=MUTED
    ).pack(anchor="w")
    return card


def home_refresh():
    if "history_count" in home_widgets:
        home_widgets["history_count"].config(
            text=str(len(history))
        )
    if "last_record" in home_widgets:
        home_widgets["last_record"].config(
            text=history[0] if history else "Henüz işlem yapılmadı."
        )


# ANA MENÜ
page_heading(
    home_page,
    "Kontrol Paneli",
    "NEXUS güvenlik merkezine hoş geldin. Sistem durumunu buradan yönet."
)

stats = tk.Frame(home_page, bg=BG)
stats.pack(fill="x", pady=(0, 18))
stats.grid_columnconfigure((0, 1, 2), weight=1, uniform="stats")

home_widgets = {}
for col, (title, value, detail, color) in enumerate([
    ("Koruma", "DEFENDER", "Windows güvenliği altyapısı", GREEN),
    ("Sürüm", "4.1", "NEXUS ANTIVIRUS", CYAN),
    ("Kayıtlar", "0", "Bu bilgisayardaki işlem geçmişi", YELLOW)
]):
    card = make_card(stats, title, value, detail, color)
    card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
    if title == "Kayıtlar":
        home_widgets["history_count"] = card.winfo_children()[1]

quick_panel = tk.Frame(home_page, bg=PANEL, padx=18, pady=17)
quick_panel.pack(fill="x", pady=(0, 16))

tk.Label(
    quick_panel, text="HIZLI İŞLEMLER", font=("Arial", 11, "bold"),
    bg=PANEL, fg=CYAN
).pack(anchor="w", pady=(0, 12))

quick_row = tk.Frame(quick_panel, bg=PANEL)
quick_row.pack(fill="x")


def quick_action(parent, text, command, color=WHITE):
    button = tk.Button(
        parent, text=text, command=command,
        bg=CARD, fg=color, activebackground="#34445d",
        activeforeground=CYAN, font=("Arial", 9, "bold"),
        relief="flat", bd=0, cursor="hand2",
        padx=13, pady=12
    )
    button.pack(side="left", fill="x", expand=True, padx=4)
    return button


quick_action(quick_row, "⚡  Hızlı Tara", quick_scan)
quick_action(quick_row, "🔎  Tam Tara", full_scan)
quick_action(quick_row, "📁  Özel Tara", custom_scan)
quick_action(quick_row, "🛡  Güvenlik Durumu", check_security)

overview = tk.Frame(home_page, bg=PANEL, padx=18, pady=15)
overview.pack(fill="both", expand=True)

tk.Label(
    overview, text="SON İŞLEM", font=("Arial", 10, "bold"),
    bg=PANEL, fg=CYAN
).pack(anchor="w", pady=(0, 8))

home_widgets["last_record"] = tk.Label(
    overview,
    text="Henüz işlem yapılmadı.",
    font=("Consolas", 9),
    bg=PANEL, fg=WHITE,
    anchor="w", justify="left",
    wraplength=700
)
home_widgets["last_record"].pack(fill="x")

tk.Label(
    home_page,
    text="Bilgi: NEXUS, tarama işlemleri için Windows Defender'ı kullanır.",
    font=("Arial", 8), bg=BG, fg=MUTED
).pack(anchor="w", pady=(12, 0))


# GÜVENLİK SAYFASI
page_heading(
    security_page,
    "Güvenlik Merkezi",
    "Tarama başlat, Defender durumunu kontrol et veya bir dosyanın özetini incele."
)

security_panel = tk.Frame(security_page, bg=PANEL, padx=18, pady=18)
security_panel.pack(fill="x")

tk.Label(
    security_panel, text="VİRÜS TARAMASI", font=("Arial", 11, "bold"),
    bg=PANEL, fg=CYAN
).pack(anchor="w", pady=(0, 12))

security_buttons_frame = tk.Frame(security_panel, bg=PANEL)
security_buttons_frame.pack(fill="x")

button_style = {
    "bg": CARD, "fg": WHITE,
    "activebackground": "#34445d", "activeforeground": CYAN,
    "font": ("Arial", 10, "bold"), "relief": "flat",
    "bd": 0, "cursor": "hand2", "pady": 11
}


def add_scan_button(label, command):
    button = tk.Button(
        security_buttons_frame,
        text=label,
        command=command,
        **button_style
    )
    button.pack(fill="x", pady=4)
    scan_buttons.append(button)
    return button


add_scan_button("⚡  Hızlı Tarama", quick_scan)
add_scan_button("🔎  Tam Tarama", full_scan)
add_scan_button("📁  Özel Dosya / Klasör Tara", custom_scan)

security_button = add_scan_button(
    "🛡  Güvenlik Durumunu Kontrol Et",
    check_security
)

hash_button = tk.Button(
    security_buttons_frame,
    text="🔬  Dosya Analizi (SHA-256)",
    command=hash_file,
    **button_style
)
hash_button.pack(fill="x", pady=4)

tk.Button(
    security_buttons_frame,
    text="Windows Güvenliği'ni Aç",
    command=open_security,
    **button_style
).pack(fill="x", pady=4)

status_panel = tk.Frame(security_page, bg=PANEL, padx=16, pady=14)
status_panel.pack(fill="x", pady=(15, 0))

tk.Label(
    status_panel, text="İŞLEM DURUMU",
    font=("Arial", 9, "bold"), bg=PANEL, fg=MUTED
).pack(anchor="w")

status_label = tk.Label(
    status_panel,
    text="Hazır • Bir işlem seç",
    bg=PANEL, fg=MUTED,
    font=("Arial", 10),
    wraplength=700,
    justify="left"
)
status_label.pack(anchor="w", pady=(8, 10))

progress = ttk.Progressbar(
    status_panel,
    mode="indeterminate",
    style="Nexus.Horizontal.TProgressbar"
)
progress.pack(fill="x")


# GEÇMİŞ SAYFASI
page_heading(
    history_page,
    "İşlem Geçmişi",
    "Tarama ve dosya analiz kayıtların burada saklanır."
)

history_panel = tk.Frame(history_page, bg=PANEL, padx=14, pady=14)
history_panel.pack(fill="both", expand=True)

history_box = tk.Text(
    history_panel, bg="#0b0e19", fg=WHITE,
    insertbackground=WHITE, font=("Consolas", 9),
    wrap="word", bd=0, state="disabled"
)
history_box.pack(fill="both", expand=True)


# NEXUS AI SAYFASI
page_heading(
    ai_page,
    "NEXUS AI 2.0",
    "Yerleşik komut asistanı. Yardım için 'yardım' yazabilirsin."
)

ai_panel = tk.Frame(ai_page, bg=PANEL, padx=14, pady=14)
ai_panel.pack(fill="both", expand=True)

chat = tk.Text(
    ai_panel, bg="#0b0e19", fg=WHITE,
    font=("Arial", 10), state="disabled",
    wrap="word", bd=0
)
chat.pack(fill="both", expand=True, pady=(0, 12))

chat.tag_config("user", foreground=WHITE)
chat.tag_config("ai", foreground=CYAN)

entry_frame = tk.Frame(ai_panel, bg=PANEL)
entry_frame.pack(fill="x")

ai_entry = tk.Entry(
    entry_frame, bg="#0b0e19", fg=WHITE,
    insertbackground=WHITE, font=("Arial", 11), bd=0
)
ai_entry.pack(side="left", fill="x", expand=True, ipady=10, padx=(0, 8))
ai_entry.bind("<Return>", ai_send)

tk.Button(
    entry_frame, text="GÖNDER", command=ai_send,
    bg=CYAN, fg=BG, activebackground=WHITE,
    font=("Arial", 9, "bold"), relief="flat",
    bd=0, cursor="hand2", padx=18, pady=9
).pack(side="right")


# SİSTEM SAYFASI
page_heading(
    system_page,
    "Sistem Araçları",
    "Bilgisayarın hakkındaki temel bilgileri görüntüle."
)

system_panel = tk.Frame(system_page, bg=PANEL, padx=18, pady=18)
system_panel.pack(fill="x")

tk.Label(
    system_panel, text="BİLGİSAYAR BİLGİLERİ",
    font=("Arial", 11, "bold"), bg=PANEL, fg=CYAN
).pack(anchor="w", pady=(0, 12))

tk.Button(
    system_panel, text="💻  Sistem Bilgilerini Görüntüle",
    command=system_info, **button_style
).pack(fill="x", pady=4)

tk.Button(
    system_panel, text="🛡  Windows Güvenliği'ni Aç",
    command=open_security, **button_style
).pack(fill="x", pady=4)

# Alt bilgi
footer = tk.Frame(main_area, bg=BG)
footer.pack(fill="x", padx=24, pady=(0, 12))

tk.Label(
    footer,
    text="NEXUS ANTIVIRUS  •  DEFENDER DESTEKLİ GÜVENLİK ARAYÜZÜ",
    font=("Arial", 8, "bold"),
    bg=BG, fg=MUTED
).pack(side="left")

# AI başlangıç mesajı
ai_add(
    "Nexus AI: NEXUS v4.1 hazır! 🛡️\n\n"
    "Komutlar:\n"
    "• hızlı tarama\n"
    "• tam tarama\n"
    "• klasör tara\n"
    "• güvenlik durumu\n"
    "• tarama geçmişi\n"
    "• dosya analiz\n"
    "• sistem bilgileri\n"
    "• yardım",
    "ai"
)

load_history()
home_refresh()
show_page("Ana Menü")
root.mainloop()
