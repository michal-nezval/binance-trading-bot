"""Local Windows enrollment for CryptoHFTData. Never log inputs or responses."""
import json
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk
from urllib.error import HTTPError, URLError

from history24_mobile import session_token
from history24_source import USDC_ROOT
from history24_transfer import TARGET, Transfer
from paper_runner import single_instance
from report import atomic


def verify(key):
    if not key or not all(32 < ord(c) < 127 for c in key):
        return "format"
    phase = "login"
    try:
        client = Transfer(time.sleep, key, quote="USDC")
        client.token()
        phase = "download"
        body = client.hour("https://api.cryptohftdata.com/download?file=binance_spot/2026-11-01/00/ADAUSDC_orderbook.parquet", 8_000_000)
        if body.startswith(bytes.fromhex("28b52ffd")):
            import zstandard
            from io import BytesIO
            with zstandard.ZstdDecompressor(max_window_size=128*1024**2).stream_reader(BytesIO(body)) as r:
                body = r.read(8_000_001)
        if len(body)>8_000_000 or not (body.startswith(b"PAR1") and body.endswith(b"PAR1")):
            return "invalid_file"
        phase = "windows"
        session_token(key, target=TARGET)
        if session_token(target=TARGET) != key:
            return "windows"
        return "verified"
    except HTTPError as exc:
        return f"{phase}_HTTP_{exc.code}"
    except (TimeoutError, URLError):
        return phase+"_network"
    except Exception:
        return phase


def record(state):
    atomic(USDC_ROOT/"connect.json", json.dumps(dict(state=state,at=int(time.time()))))


def window():
    root = tk.Tk()
    root.title("CryptoHFTData • archiv USDC")
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=22)
    frame.pack()
    ttk.Label(frame, text="API klíč CryptoHFTData", font=("Segoe UI", 14, "bold")).pack(anchor="w")
    ttk.Label(frame, text="Pouze pro archiv dat. Nevkládej klíč Binance.").pack(anchor="w", pady=(4,12))
    entry = ttk.Entry(frame, show="*", width=53, exportselection=False)
    entry.pack(fill="x")
    ttk.Label(frame, text="Ověření proběhne přímo na api.cryptohftdata.com.\nKlíč se uloží do odhlášení z Windows.").pack(anchor="w", pady=12)
    message = ttk.Label(frame, text="Vlož klíč a potvrď klávesou Enter.", wraplength=420)
    message.pack(anchor="w", pady=4)
    responses = queue.Queue()

    def poll():
        if responses.empty():
            root.after(200, poll)
            return
        state = responses.get()
        record(state)
        if state == "verified":
            message.configure(text="Přístup ověřen. Testovací soubor ADA/USDC stažen.", foreground="green")
            button.configure(text="Zavřít", command=root.destroy, state="normal")
            root.after(12000, root.destroy)
        else:
            message.configure(text=f"Ověření se nezdařilo ({state}). Můžeš zkusit znovu.", foreground="firebrick")
            button.configure(state="normal")
            entry.configure(state="normal")
            entry.focus_set()

    def submit(event=None):
        if entry.instate(["disabled"]):
            return
        key = entry.get().strip()
        entry.delete(0, "end")
        entry.configure(state="disabled")
        button.configure(state="disabled")
        message.configure(text="Ověřuji přístup a stažení ADA/USDC…", foreground="#155999")
        record("checking")
        threading.Thread(target=lambda: responses.put(verify(key)), daemon=True).start()
        root.after(200, poll)

    def close():
        if str(button.cget("text")) != "Zavřít":
            record("closed")
        root.destroy()

    button = ttk.Button(frame, text="Ověřit a uložit pro tuto relaci", command=submit)
    button.pack(fill="x", pady=(12,0))
    root.protocol("WM_DELETE_WINDOW", close)
    root.bind("<Return>", submit)
    root.update_idletasks()
    root.geometry(f"+{max(0,(root.winfo_screenwidth()-root.winfo_width())//2)}+{max(0,(root.winfo_screenheight()-root.winfo_height())//2)}")
    root.attributes("-topmost", True)
    root.after(1500, lambda: root.attributes("-topmost", False))
    entry.focus_force()
    record("waiting")
    root.after(900000, close)
    root.mainloop()


if __name__ == "__main__":
    USDC_ROOT.mkdir(exist_ok=True, parents=True)
    with single_instance(USDC_ROOT/"connect.lock") as acquired:
        if acquired:
            window()
