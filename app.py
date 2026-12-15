import os
import sys

# ========== 0) 防止 PyInstaller --noconsole (console=False) 缺少標準串流導致 lost sys.stdin ==========
if sys.stdin is None:
    sys.stdin = open(os.devnull, "r", encoding="utf-8")
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import threading
import time
import re
import json
import subprocess
import webbrowser
import urllib.request
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from pytubefix import YouTube


# ========== 0.2) 版本與更新檢查設定 ==========
APP_VERSION = "v20261215.1"
GITHUB_REPO = "dong1121/yt2mp3"
GITHUB_LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
GITHUB_RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases"


# ========== 0.5) 跨平台中文字型（避免 CustomTkinter 預設 Roboto 造成繁中缺字/變形）==========
if sys.platform.startswith("win"):
    UI_FONT = "Microsoft JhengHei UI"
elif sys.platform == "darwin":
    UI_FONT = "PingFang TC"
else:
    UI_FONT = "Noto Sans CJK TC"


# ========== 1) 資源路徑（支援 PyInstaller）==========
def resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


# ========== 2) 應用程式所在資料夾（預設輸出位置）==========
def get_application_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


APPLICATION_DIR = get_application_dir()


# ========== 3) 設定 FFmpeg（一定要在 import moviepy 前）==========
FFMPEG_PATH = resource_path("ffmpeg.exe")

if os.path.exists(FFMPEG_PATH):
    os.environ["IMAGEIO_FFMPEG_EXE"] = FFMPEG_PATH
    os.environ["PATH"] = os.pathsep.join([os.path.dirname(FFMPEG_PATH), os.environ.get("PATH", "")])

from moviepy import AudioFileClip


# ========== 4) 小工具：檔名清理 ==========
def sanitize_filename(name: str, max_len: int = 120) -> str:
    name = name.strip()
    name = re.sub(r'[\\/:*?"<>|]+', "_", name)
    name = re.sub(r"\s+", " ", name)
    if len(name) > max_len:
        name = name[:max_len].rstrip()
    return name or "output"


def open_folder(path: str) -> None:
    """完成後自動打開資料夾（Windows 為主；其他平台也盡量支援）"""
    try:
        if sys.platform.startswith("win"):
            subprocess.Popen(["explorer", path])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


def parse_version(tag: str) -> tuple[int, ...]:
    """將 v20261215 / v20261215.1 / v1.2.3 轉為整數 tuple 以便正確比對大小"""
    nums = [int(n) for n in re.findall(r"\d+", tag or "")]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest_tag: str, current_tag: str) -> bool:
    latest = parse_version(latest_tag)
    current = parse_version(current_tag)
    max_len = max(len(latest), len(current))
    latest_padded = latest + (0,) * (max_len - len(latest))
    current_padded = current + (0,) * (max_len - len(current))
    return latest_padded > current_padded


def fetch_latest_release(timeout: int = 5) -> tuple[str, str]:
    """向 GitHub API 查詢最新 Release，回傳 (tag_name, html_url)"""
    req = urllib.request.Request(
        GITHUB_LATEST_RELEASE_API,
        headers={
            "User-Agent": f"yt2mp3/{APP_VERSION}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    tag_name = str(data.get("tag_name") or "").strip()
    html_url = str(data.get("html_url") or GITHUB_RELEASES_URL).strip()
    if not tag_name:
        raise ValueError("無法取得最新版本資訊")
    return tag_name, html_url


# ========== 5) GUI ==========
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title(f"YouTube 轉 MP3 下載器 ( yt2mp3 {APP_VERSION} )")
app.geometry("700x465")
app.resizable(False, False)

title_label = ctk.CTkLabel(
    app,
    text="帥東自製 YouTube 轉 MP3 下載器 (免安裝版)",
    font=ctk.CTkFont(family=UI_FONT, size=22, weight="bold")
)
title_label.pack(pady=(18, 10))

url_entry = ctk.CTkEntry(
    app,
    width=620,
    placeholder_text="請貼上 YouTube 影片網址...",
    font=ctk.CTkFont(family=UI_FONT, size=14)
)
url_entry.pack(pady=(6, 10))


# ===== 輸入框滑鼠右鍵選單（貼上／複製／剪下／全選／清空）=====
def attach_context_menu(entry: ctk.CTkEntry, strip_paste: bool = False) -> None:
    menu = tk.Menu(app, tearoff=0, font=(UI_FONT, 10))

    def _has_selection() -> bool:
        try:
            return bool(entry._entry.selection_present())
        except Exception:
            return False

    def _has_clipboard() -> bool:
        try:
            return bool(app.clipboard_get())
        except Exception:
            return False

    def _clear_placeholder_if_needed() -> None:
        if getattr(entry, "_placeholder_text_active", False):
            if hasattr(entry, "_deactivate_placeholder"):
                entry._deactivate_placeholder()
            elif hasattr(entry, "_entry_focus_in"):
                entry._entry_focus_in()

    def _do_paste() -> None:
        try:
            text = app.clipboard_get()
        except Exception:
            return
        if not text:
            return
        if strip_paste:
            text = text.strip()
        inner = entry._entry
        inner.focus_set()
        _clear_placeholder_if_needed()
        try:
            inner.delete("sel.first", "sel.last")
        except Exception:
            pass
        inner.insert("insert", text)

    def _do_copy() -> None:
        entry._entry.focus_set()
        if _has_selection():
            entry._entry.event_generate("<<Copy>>")

    def _do_cut() -> None:
        entry._entry.focus_set()
        if _has_selection():
            entry._entry.event_generate("<<Cut>>")

    def _do_select_all() -> None:
        inner = entry._entry
        inner.focus_set()
        if not getattr(entry, "_placeholder_text_active", False):
            inner.select_range(0, "end")
            inner.icursor("end")

    def _do_clear() -> None:
        entry.delete(0, "end")
        entry._entry.focus_set()

    menu.add_command(label="貼上", command=_do_paste)
    menu.add_command(label="複製", command=_do_copy)
    menu.add_command(label="剪下", command=_do_cut)
    menu.add_separator()
    menu.add_command(label="全選", command=_do_select_all)
    menu.add_command(label="清空", command=_do_clear)

    def _show_menu(event):
        if str(entry.cget("state")) == "disabled":
            return "break"
        entry._entry.focus_set()
        has_sel = _has_selection()
        has_text = bool(entry.get()) and not getattr(entry, "_placeholder_text_active", False)
        menu.entryconfigure("貼上", state="normal" if _has_clipboard() else "disabled")
        menu.entryconfigure("複製", state="normal" if has_sel else "disabled")
        menu.entryconfigure("剪下", state="normal" if has_sel else "disabled")
        menu.entryconfigure("全選", state="normal" if has_text else "disabled")
        menu.entryconfigure("清空", state="normal" if has_text else "disabled")
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    right_click = "<Button-2>" if sys.platform == "darwin" else "<Button-3>"
    entry.bind(right_click, _show_menu)
    entry._entry.bind(right_click, _show_menu)


attach_context_menu(url_entry, strip_paste=True)


# ===== 輸出資料夾選擇區 =====
output_var = ctk.StringVar(value=APPLICATION_DIR)

output_row = ctk.CTkFrame(app, fg_color="transparent")
output_row.pack(pady=(2, 6))

output_label = ctk.CTkLabel(
    output_row,
    text="輸出資料夾：",
    font=ctk.CTkFont(family=UI_FONT, size=14)
)
output_label.pack(side="left", padx=(0, 8))

output_entry = ctk.CTkEntry(
    output_row,
    width=455,
    textvariable=output_var,
    font=ctk.CTkFont(family=UI_FONT, size=13)
)
output_entry.pack(side="left")
attach_context_menu(output_entry, strip_paste=True)

def choose_output_dir():
    folder = filedialog.askdirectory(initialdir=output_var.get() or APPLICATION_DIR)
    if folder:
        output_var.set(folder)

browse_button = ctk.CTkButton(
    output_row,
    text="選擇...",
    width=96,
    font=ctk.CTkFont(family=UI_FONT, size=13),
    command=choose_output_dir
)
browse_button.pack(side="left", padx=(10, 0))


# ===== 訊息區塊（固定高度 + 視覺透明）=====
status_frame = ctk.CTkFrame(app, width=650, height=110, fg_color="transparent")
status_frame.pack(pady=(12, 10))
status_frame.pack_propagate(False)

status_label = ctk.CTkLabel(
    status_frame,
    text=" ",
    font=ctk.CTkFont(family=UI_FONT, size=14),
    wraplength=620,
    justify="left"
)
status_label.pack(fill="x", padx=12, pady=(8, 6))

progress_bar = ctk.CTkProgressBar(status_frame)
#先不要pack，讓它一開始看不到
progress_bar.set(0)
progress_bar.configure(mode="determinate")


# ===== UI 安全更新（避免 thread 直接碰 Tk）=====
def ui_set_status(text: str, color: str = "white") -> None:
    def _do():
        status_label.configure(text=text, text_color=color)
    app.after(0, _do)
    
def ui_progress_show() -> None:
    def _do():
        # 若已顯示就不重複 pack
        if not progress_bar.winfo_ismapped():
            progress_bar.pack(fill="x", padx=12, pady=(2, 10))
    app.after(0, _do)

def ui_progress_hide() -> None:
    def _do():
        try:
            progress_bar.stop()
        except Exception:
            pass
        progress_bar.pack_forget()   # ✅ 隱藏
        progress_bar.configure(mode="determinate")
        progress_bar.set(0)
    app.after(0, _do)

def ui_progress(value: float | None) -> None:
    """
    value:
      - 0.0~1.0 => determinate
      - None => indeterminate（跑馬燈）
    """
    def _do():
        if value is None:
            progress_bar.configure(mode="indeterminate")
            progress_bar.start()
        else:
            if str(progress_bar.cget("mode")) != "determinate":
                progress_bar.stop()
                progress_bar.configure(mode="determinate")
            progress_bar.set(max(0.0, min(1.0, float(value))))
    app.after(0, _do)

def ui_progress_stop(final_value: float = 0.0) -> None:
    def _do():
        try:
            progress_bar.stop()
        except Exception:
            pass
        progress_bar.configure(mode="determinate")
        progress_bar.set(max(0.0, min(1.0, float(final_value))))
    app.after(0, _do)


# ===== 主功能 =====
def download_and_convert() -> None:
    youtube_url = url_entry.get().strip()
    if not youtube_url:
        ui_set_status("❌ 請先貼上 YouTube 網址", "red")
        return

    out_dir = output_var.get().strip() or APPLICATION_DIR
    if not os.path.isdir(out_dir):
        ui_set_status("❌ 輸出資料夾不存在，請重新選擇", "red")
        return

    submit_button.configure(state="disabled")
    browse_button.configure(state="disabled")
    ui_set_status("⏳ 準備中...", "blue")
    ui_progress_hide()  # 準備中先不顯示

    def worker():
        try:
            # 下載進度 callback（GUI 版）
            last_ui_update = 0.0

            def gui_on_progress(stream, chunk, bytes_remaining):
                nonlocal last_ui_update
                now = time.monotonic()
                if now - last_ui_update < 0.15:
                    return
                last_ui_update = now
                
                ui_progress_show() #下載時才顯示進度條

                total = getattr(stream, "filesize", 0) or 0
                if total > 0:
                    downloaded = total - bytes_remaining
                    pct = downloaded / total
                    ui_set_status(f"⬇️ 正在下載... {pct * 100:.1f}%", "blue")
                    ui_progress(pct)
                else:
                    ui_set_status("⬇️ 正在下載...", "blue")
                    ui_progress(0.0)

            # A. 初始化 YouTube（不啟用會觸發終端機 input() 的 use_po_token=True，
            # 改由免互動 client 依序自動嘗試，避免 console=False 打包版出現 lost sys.stdin）
            yt = None
            audio_stream = None
            last_err = None

            for client in (None, "IOS", "ANDROID_VR", "WEB"):
                try:
                    if client is None:
                        candidate = YouTube(youtube_url, on_progress_callback=gui_on_progress)
                    else:
                        candidate = YouTube(
                            youtube_url,
                            client=client,
                            on_progress_callback=gui_on_progress
                        )
                    _ = candidate.title
                    stream = (
                        candidate.streams.filter(only_audio=True)
                        .order_by("abr")
                        .desc()
                        .first()
                    )
                    if stream:
                        yt = candidate
                        audio_stream = stream
                        break
                except Exception as err:
                    last_err = err
                    continue

            if yt is None or audio_stream is None:
                if last_err is not None:
                    raise last_err
                ui_set_status("❌ 找不到音頻串流", "red")
                ui_progress_stop(0.0)
                return

            ui_set_status(f"🔎 找到影片：{yt.title}", "blue")

            # C. 下載原始音訊（暫存到輸出資料夾）
            ui_set_status("⬇️ 正在下載...", "blue")
            ui_progress(0.0)

            temp_path = audio_stream.download(
                output_path=out_dir,
                filename="__temp_audio__"
            )

            if not os.path.exists(temp_path):
                ui_set_status("❌ 下載失敗：找不到暫存檔", "red")
                ui_progress_hide()
                return

            # D. 轉成 MP3
            if not os.path.exists(FFMPEG_PATH):
                ui_set_status("❌ 找不到 ffmpeg.exe（請確認已打包/放置）", "red")
                ui_progress_hide()
                return

            safe_title = sanitize_filename(yt.title)
            out_mp3 = os.path.join(out_dir, f"{safe_title}.mp3")

            ui_set_status("🎵 正在轉檔為 MP3...", "blue")
            ui_progress(None)  # 轉檔改跑馬燈（無法精準得知百分比）

            clip = AudioFileClip(temp_path)
            clip.write_audiofile(
                out_mp3,
                codec="mp3",
                bitrate="192k",
                logger=None
            )
            clip.close()

            # E. 清暫存
            try:
                os.remove(temp_path)
            except Exception:
                pass

            ui_progress_stop(1.0)
            ui_set_status(f"✅ 轉換完成！\n📁 儲存位置：\n{out_mp3}", "green")

            # 3) 完成後自動打開資料夾
            open_folder(out_dir)

        except Exception as e:
            ui_progress_hide()
            ui_set_status(f"❌ 發生錯誤：{e}", "red")
        finally:
            ui_progress_hide()
            def _enable():
                submit_button.configure(state="normal")
                browse_button.configure(state="normal")
            app.after(0, _enable)

    threading.Thread(target=worker, daemon=True).start()


submit_button = ctk.CTkButton(
    app,
    text="開始轉檔並下載",
    command=download_and_convert,
    height=44,
    width=260,
    font=ctk.CTkFont(family=UI_FONT, size=15, weight="bold")
)
submit_button.pack(pady=(6, 12))

# 在網址輸入框按 Enter 也可直接開始轉檔
url_entry.bind("<Return>", lambda _e: download_and_convert() if str(submit_button.cget("state")) == "normal" else None)


# ===== 底部版本與檢查更新列 =====
footer_row = ctk.CTkFrame(app, width=620, fg_color="transparent")
footer_row.pack(fill="x", padx=40, pady=(4, 12))

version_label = ctk.CTkLabel(
    footer_row,
    text=f"目前版本：{APP_VERSION}",
    font=ctk.CTkFont(family=UI_FONT, size=12),
    text_color=("gray40", "gray70")
)
version_label.pack(side="left")


def check_for_updates(manual: bool = False) -> None:
    if manual:
        update_button.configure(state="disabled", text="檢查中...")

    def _worker():
        try:
            latest_tag, release_url = fetch_latest_release(timeout=6)
            has_update = is_newer_version(latest_tag, APP_VERSION)

            def _on_success():
                if manual:
                    update_button.configure(state="normal", text="檢查更新")
                if has_update:
                    version_label.configure(
                        text=f"目前版本：{APP_VERSION}（有新版本 {latest_tag}）",
                        text_color=("#D97706", "#FBBF24")
                    )
                    should_open = messagebox.askyesno(
                        "發現新版本",
                        f"偵測到新版本：{latest_tag}\n目前版本：{APP_VERSION}\n\n是否前往 GitHub 下載最新版本？"
                    )
                    if should_open:
                        webbrowser.open(release_url)
                elif manual:
                    messagebox.showinfo(
                        "檢查更新",
                        f"目前已是最新版本（{APP_VERSION}）。"
                    )

            app.after(0, _on_success)
        except Exception as err:
            def _on_error():
                if manual:
                    update_button.configure(state="normal", text="檢查更新")
                    messagebox.showwarning(
                        "檢查更新失敗",
                        f"無法連線至 GitHub 檢查更新：\n{err}"
                    )

            app.after(0, _on_error)

    threading.Thread(target=_worker, daemon=True).start()


update_button = ctk.CTkButton(
    footer_row,
    text="檢查更新",
    width=96,
    height=28,
    font=ctk.CTkFont(family=UI_FONT, size=12),
    fg_color=("gray80", "gray28"),
    hover_color=("gray70", "gray36"),
    text_color=("gray15", "gray90"),
    command=lambda: check_for_updates(manual=True)
)
update_button.pack(side="right")

if __name__ == "__main__":
    # 啟動後 0.8 秒自動在背景檢查一次更新（離線或最新版時靜默不打擾）
    app.after(800, lambda: check_for_updates(manual=False))
    app.mainloop()