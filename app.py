import customtkinter as ctk
from pytubefix import YouTube
from pytubefix.cli import on_progress
import os
import sys
from moviepy import AudioFileClip

# --- 1. 資源路徑設定 (打包 EXE 的關鍵) ---
def resource_path(relative_path):
    """ 取得資源的絕對路徑，確保在開發環境與打包後的 EXE 都能找到檔案 """
    try:
        # PyInstaller 執行時會將檔案解壓至 _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # 正常 Python 執行環境
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

# --- 設定 FFmpeg 路徑 ---
# 強制指定 moviepy 使用我們打包進去的 ffmpeg.exe
ffmpeg_path = resource_path("ffmpeg.exe")
os.environ["IMAGEIO_FFMPEG_EXE"] = ffmpeg_path

# --- 2. 初始化 GUI (確保變數優先產生) ---
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("YouTube MP3 下載器")
app.geometry("600x450")

# --- 3. 定義狀態標籤與更新函式 (避免 NameError) ---
status_label = ctk.CTkLabel(app, text="準備就緒", text_color="gray", wraplength=550)

def update_status(message, color="gray"):
    status_label.configure(text=message, text_color=color)
    app.update()

# --- 4. 主邏輯函式 ---
def download_and_convert():
    youtube_url = url_entry.get()
    
    if not youtube_url:
        update_status("⚠️ 請輸入 YouTube 網址！", "orange")
        return

    # 判斷儲存路徑：如果是 exe，存到 exe 旁邊；如果是腳本，存到腳本旁邊
    if getattr(sys, 'frozen', False):
        application_path = os.path.dirname(sys.executable)
    else:
        application_path = os.path.dirname(os.path.abspath(__file__))

    update_status("▶️ 正在連接 YouTube...", "blue")

    try:
        # A. 初始化 YouTube (使用 pytubefix)
        yt = YouTube(youtube_url, on_progress_callback=on_progress)
        update_status(f"🔎 找到影片：{yt.title}", "blue")

        # B. 取得音頻串流
        audio_stream = yt.streams.filter(only_audio=True).first()
        if not audio_stream:
            update_status("❌ 找不到音頻串流", "red")
            return

        # C. 下載原始檔
        update_status("⬇️ 正在下載...", "blue")
        temp_file_path = audio_stream.download(output_path=application_path, filename_prefix='temp_')
        
        # D. 轉檔 (FFmpeg)
        update_status("🎵 正在轉檔...", "blue")
        
        # 檔名處理 (移除非法字元)
        safe_title = "".join([c for c in yt.title if c.isalnum() or c in (' ', '-', '_')]).strip()
        if not safe_title: safe_title = "audio_output"
        mp3_file_name = os.path.join(application_path, f"{safe_title}.mp3")
        
        try:
            # 這裡會用到上方設定好的 os.environ["IMAGEIO_FFMPEG_EXE"]
            with AudioFileClip(temp_file_path) as audio_clip:
                audio_clip.write_audiofile(mp3_file_name)
            update_status(f"🎉 成功！\n檔案位置：{mp3_file_name}", "green")
        except Exception as e:
            update_status(f"❌ 轉檔失敗: {str(e)}", "red")
            # 如果轉檔失敗，保留原始檔以便檢查，不刪除
            return 

        # E. 清理臨時檔
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        
    except Exception as e:
        error_msg = str(e)
        if "400" in error_msg:
            update_status("❌ 錯誤 400：YouTube 拒絕連線 (請確認使用 pytubefix)", "red")
        else:
            update_status(f"❌ 發生錯誤：{error_msg}", "red")
        print(f"Error: {e}")

# --- 5. 完成剩餘 GUI 佈局 ---
title_label = ctk.CTkLabel(app, text="YouTube 轉 MP3 下載器 (免安裝版)", font=("Arial", 22, "bold"))
title_label.pack(pady=20)

url_entry = ctk.CTkEntry(app, width=400, placeholder_text="請貼上 YouTube 影片網址...")
url_entry.pack(pady=10)

submit_button = ctk.CTkButton(app, text="開始轉檔並下載", command=download_and_convert, height=40, font=("Arial", 14))
submit_button.pack(pady=10)

# 最後再 pack status_label
status_label.pack(pady=15)

if __name__ == "__main__":
    app.mainloop()