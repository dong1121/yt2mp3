import customtkinter as ctk
from pytubefix import YouTube
import os
import sys
import threading
import time
import re


# ========== 1) 資源路徑（支援 PyInstaller）==========
def resource_path(relative_path: str) -> str:
    """
    取得資源的絕對路徑，確保在開發環境與打包後的 EXE 都能找到檔案
    PyInstaller onefile 會把資源解壓到 sys._MEIPASS
    """
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


# ========== 2) 應用程式所在資料夾（下載輸出位置）==========
def get_application_dir() -> str:
    """
    回傳程式所在資料夾：
    - 打包後：exe 所在資料夾
    - 開發時：app.py 所在資料夾
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


APPLICATION_DIR = get_application_dir()


# ========== 3) 設定 FFmpeg（一定要在 import moviepy 前）==========
FFMPEG_PATH = resource_path("ffmpeg.exe")  # 你已經把 ffmpeg.exe 加進同資料夾並用 --add-binary 打包

if os.path.exists(FFMPEG_PATH):
    os.environ["IMAGEIO_FFMPEG_EXE"] = FFMPEG_PATH
    # 有些情況 ffmpeg 也會從 PATH 取，順手加一下更穩
    os.environ["PATH"] = os.pathsep.join([os.path.dirname(FFMPEG_PATH), os.environ.get("PATH", "")])
else:
    # 找不到也先不炸，後面轉檔時會再拋錯提示
    pass

# ✅ 修正 import 順序：確定環境變數設定完成後，再 import moviepy
from moviepy import AudioFileClip


# ========== 4) 小工具：檔名清理（避免 Windows 無法建立檔案）==========
def sanitize_filename(name: str, max_len: int = 120) -> str:
    """
    移除 Windows 不允許的字元，並限制長度
    """
    name = name.strip()
    name = re.sub(r'[\\/:*?"<>|]+', "_", name)  # Windows forbidden chars
    name = re.sub(r"\s+", " ", name)
    if len(name) > max_len:
        name = name[:max_len].rstrip()
    return name or "output"


# ========== 5) GUI ==========
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("YouTube 轉 MP3 下載器")
app.geometry("560x320")
app.resizable(False, False)

title_label = ctk.CTkLabel(app, text="YouTube 轉 MP3 下載器 (免安裝版)", font=("Arial", 22, "bold"))
title_label.pack(pady=18)

url_entry = ctk.CTkEntry(app, width=480, placeholder_text="請貼上 YouTube 影片網址...")
url_entry.pack(pady=10)

# ===== 訊息區塊（固定高度，不影響按鈕）=====
status_frame = ctk.CTkFrame(
    app,
    width=500,
    height=70,
    fg_color="transparent"   # ⭐ 關鍵
)
status_frame.pack(pady=(12, 12))
status_frame.pack_propagate(False)

status_label = ctk.CTkLabel(
    status_frame,
    text="",
    font=("Arial", 14),
    wraplength=480,
    justify="left"
)
status_label.pack(expand=True, fill="both", padx=10, pady=6)

def update_status(text: str, color: str = "white") -> None:
    status_label.configure(text=text, text_color=color)
    status_label.update_idletasks()


def download_and_convert() -> None:
    """
    按鈕觸發：開 thread 執行下載/轉檔，避免 GUI 卡住
    """
    youtube_url = url_entry.get().strip()
    if not youtube_url:
        update_status("❌ 請先貼上 YouTube 網址", "red")
        return

    submit_button.configure(state="disabled")
    update_status("⏳ 準備中...", "blue")

    def worker():
        try:
            # ---------- 修法 1：自寫 GUI 進度 callback（不要用 pytubefix.cli.on_progress） ----------
            last_ui_update = 0.0

            def gui_on_progress(stream, chunk, bytes_remaining):
                nonlocal last_ui_update
                now = time.monotonic()
                # 限制更新頻率，避免太頻繁造成 GUI 卡頓
                if now - last_ui_update < 0.2:
                    return
                last_ui_update = now

                total = getattr(stream, "filesize", 0) or 0
                if total > 0:
                    downloaded = total - bytes_remaining
                    pct = downloaded / total * 100
                    update_status(f"⬇️ 正在下載... {pct:.1f}%", "blue")
                else:
                    update_status("⬇️ 正在下載...", "blue")

            # A. 初始化 YouTube
            yt = YouTube(youtube_url, on_progress_callback=gui_on_progress)
            update_status(f"🔎 找到影片：{yt.title}", "blue")

            # B. 取得音訊串流（選擇最高音質）
            audio_stream = (
                yt.streams.filter(only_audio=True)
                .order_by("abr")
                .desc()
                .first()
            )
            if not audio_stream:
                update_status("❌ 找不到音頻串流", "red")
                return

            # C. 下載原始音訊檔（通常是 webm/mp4）
            update_status("⬇️ 正在下載...", "blue")
            temp_path = audio_stream.download(
                output_path=APPLICATION_DIR,
                filename="__temp_audio__"
            )

            if not os.path.exists(temp_path):
                update_status("❌ 下載失敗：找不到暫存檔", "red")
                return

            # D. 轉成 MP3
            if not os.path.exists(FFMPEG_PATH):
                update_status("❌ 找不到 ffmpeg.exe（請確認已打包/放置）", "red")
                return

            safe_title = sanitize_filename(yt.title)
            out_mp3 = os.path.join(APPLICATION_DIR, f"{safe_title}.mp3")

            update_status("🎵 正在轉檔為 MP3...", "blue")

            # moviepy 讀取/輸出
            clip = AudioFileClip(temp_path)

            # logger=None：避免 moviepy 嘗試輸出 console progress（noconsole 時更穩）
            clip.write_audiofile(
                out_mp3,
                codec="mp3",
                bitrate="192k",
                logger=None
            )
            clip.close()

            # E. 清掉暫存檔
            try:
                os.remove(temp_path)
            except Exception:
                pass

            update_status(f"✅ 完成！已儲存：{out_mp3}", "green")

        except Exception as e:
            update_status(f"❌ 發生錯誤：{e}", "red")
        finally:
            submit_button.configure(state="normal")

    threading.Thread(target=worker, daemon=True).start()


submit_button = ctk.CTkButton(
    app,
    text="開始轉檔並下載",
    command=download_and_convert,
    height=42,
    font=("Arial", 14)
)
submit_button.pack(pady=(0, 12))

if __name__ == "__main__":
    app.mainloop()
