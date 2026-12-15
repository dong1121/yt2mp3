# YouTube 轉 MP3 下載器 (yt2mp3)

一款使用 Python 與 CustomTkinter 開發的輕量級桌面工具，可將 YouTube 影片下載最高音質音訊並轉換為 MP3（192 kbps），同時支援透過 PyInstaller 打包為 Windows 免安裝單檔 `.exe`。

## 功能特色

- **現代化桌面介面**：使用 `customtkinter`，自動跟隨系統深色／淺色模式。
- **最高音質擷取**：自動篩選最高位元率（`abr`）的純音訊串流，並透過 FFmpeg 轉為 192k MP3。
- **不卡頓的背景下載與轉檔**：獨立執行緒運作，即時顯示下載百分比進度條與轉檔動態狀態。
- **自訂輸出資料夾**：可自由選擇儲存位置，轉檔完成後自動清理暫存檔並開啟資料夾。
- **檔名自動清理**：自動移除 Windows 不允許的特殊字元並限制檔名長度。
- **反機器人驗證支援**：整合 `pytubefix` 並啟用 `use_po_token=True`。

## 環境需求

- **Python 3.10+**
- **FFmpeg**（Windows 需準備 `ffmpeg.exe`）
- **Node.js**（選用，若 `pytubefix` 自動產生 PO Token 時需要）

## 快速開始

### 1. 取得專案並安裝相依套件

```bash
git clone https://github.com/dong1121/yt2mp3.git
cd yt2mp3

# 建議建立虛擬環境
python -m venv .venv
.venv\Scripts\activate

pip install -r requirements.txt
```

### 2. 準備 `ffmpeg.exe`

由於 `ffmpeg.exe` 檔案超過 GitHub 單檔 100 MB 上限，本專案未直接內含該執行檔。請自行下載後放到專案根目錄（與 `app.py` 同一層）：

1. 前往 [FFmpeg 官方下載頁](https://ffmpeg.org/download.html)（Windows 推薦下載 [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) 或 [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds/releases) 的 `essentials` 版本）。
2. 解壓縮後，將 `bin/ffmpeg.exe` 複製到本專案根目錄。

### 3. 執行程式

```bash
python app.py
```

## 打包為 Windows 免安裝版（`.exe`）

專案已附帶 PyInstaller 設定檔 `app.spec`，會自動將根目錄的 `ffmpeg.exe` 與 `imageio`/`moviepy` 所需的 metadata 一起封裝為單一執行檔：

```bash
# 確認專案根目錄已有 ffmpeg.exe 後執行
pyinstaller app.spec
```

打包完成後，執行檔會輸出在 `dist/app.exe`（可自行重新命名為 `yt2mp3.exe` 並發佈至 GitHub Releases）。

## 專案結構

```text
yt2mp3/
├── app.py              # 主程式（GUI、下載與轉檔邏輯）
├── app.spec            # PyInstaller 打包設定
├── requirements.txt    # Python 相依套件清單
├── .gitignore          # Git 忽略規則（排除 ffmpeg.exe、編譯暫存與音訊檔）
└── README.md           # 專案說明文件
```

## 免責聲明

本工具僅供個人學習、研究與合法授權內容之備份使用，請遵守 YouTube 服務條款及相關著作權法規。
