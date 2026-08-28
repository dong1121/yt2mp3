import customtkinter as ctk
from pytubefix import YouTube
import os
import sys
import threading
import time
import re
import subprocess

# 用於選資料夾
from tkinter import filedialog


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


# ========== 5) GUI ==========
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("YouTube 轉 MP3 下載器 ( yt2mp3 )")
app.geometry("700x430")
app.resizable(False, False)

title_label = ctk.CTkLabel(app, text="帥東自製 YouTube 轉 MP3 下載器 (免安裝版)", font=("Arial", 24, "bold"))
title_label.pack(pady=(18, 10))

url_entry = ctk.CTkEntry(app, width=620, placeholder_text="請貼上 YouTube 影片網址...")
url_entry.pack(pady=(6, 10))


# ===== 輸出資料夾選擇區 =====
output_var = ctk.StringVar(value=APPLICATION_DIR)

output_row = ctk.CTkFrame(app, fg_color="transparent")
output_row.pack(pady=(2, 6))

output_label = ctk.CTkLabel(output_row, text="輸出資料夾：", font=("Arial", 13))
output_label.pack(side="left", padx=(0, 8))

output_entry = ctk.CTkEntry(output_row, width=470, textvariable=output_var)
output_entry.pack(side="left")

def choose_output_dir():
    folder = filedialog.askdirectory(initialdir=output_var.get() or APPLICATION_DIR)
    if folder:
        output_var.set(folder)

browse_button = ctk.CTkButton(output_row, text="選擇...", width=90, command=choose_output_dir)
browse_button.pack(side="left", padx=(10, 0))


# ===== 訊息區塊（固定高度 + 視覺透明）=====
status_frame = ctk.CTkFrame(app, width=650, height=110, fg_color="transparent")
status_frame.pack(pady=(12, 10))
status_frame.pack_propagate(False)

status_label = ctk.CTkLabel(
    status_frame,
    text=" ",
    font=("Arial", 14),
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

            # A. 初始化 YouTube (此處加入了 use_po_token=True 解決機器人阻擋問題)
            yt = YouTube(youtube_url, on_progress_callback=gui_on_progress, use_po_token=True)
            ui_set_status(f"🔎 找到影片：{yt.title}", "blue")

            # B. 取得音訊串流（最高音質）
            audio_stream = (
                yt.streams.filter(only_audio=True)
                .order_by("abr")
                .desc()
                .first()
            )
            if not audio_stream:
                ui_set_status("❌ 找不到音頻串流", "red")
                ui_progress_stop(0.0)
                return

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
    font=("Arial", 15)
)
submit_button.pack(pady=(6, 16))

if __name__ == "__main__":
    app.mainloop()