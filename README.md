# YouTube 轉 MP3 下載器 (yt2mp3)

一款使用 Python 與 CustomTkinter 開發的輕量級桌面工具，可將 YouTube 影片下載最高音質音訊並轉換為 MP3（192 kbps），並透過 GitHub Actions 自動打包為內建 FFmpeg 的 Windows 免安裝單檔 `.exe`。

## 直接下載使用（Windows 免安裝版）

不需安裝 Python 或 FFmpeg，直接前往 [**GitHub Releases**](https://github.com/dong1121/yt2mp3/releases) 下載最新版本的 `yt2mp3.exe`（或對應 `.zip` 解壓縮）即可點擊執行。

## 功能特色

- **現代化桌面介面**：使用 `customtkinter` 與 Windows 原生微軟正黑體（`Microsoft JhengHei UI`），自動跟隨系統深色／淺色模式。
- **便利操作體驗**：網址與路徑輸入框支援滑鼠右鍵選單（貼上／複製／剪下／全選／清空），貼上網址後按 `Enter` 可直接開始轉檔。
- **最高音質擷取**：自動篩選最高位元率（`abr`）的純音訊串流，並透過內建 FFmpeg 轉為 192k MP3。
- **多 Client 自動備援**：整合 `pytubefix` 並內建多 client 自動切換機制，避免單一端點遭到阻擋。
- **不卡頓的背景下載與轉檔**：獨立執行緒運作，即時顯示下載百分比進度條與轉檔動態狀態。
- **自訂輸出資料夾**：可自由選擇儲存位置，轉檔完成後自動清理暫存檔並開啟資料夾。
- **檔名自動清理**：自動移除 Windows 不允許的特殊字元並限制檔名長度。
- **自動與手動檢查更新**：啟動時背景靜默檢查 GitHub 最新 Release，視窗底部亦可隨時點擊「檢查更新」。

## 從原始碼執行（開發者）

### 環境需求

- **Python 3.10+**
- **FFmpeg**（Windows 需準備 `ffmpeg.exe` 放於專案根目錄）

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

由於 `ffmpeg.exe` 超過 GitHub 單檔 100 MB 上限，本專案原始碼未直接內含該執行檔。請自行下載後放到專案根目錄（與 `app.py` 同一層）：

1. 前往 [FFmpeg 官方下載頁](https://ffmpeg.org/download.html)（Windows 推薦下載 [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) 或 [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds/releases) 的 `essentials` 版本）。
2. 解壓縮後，將 `bin/ffmpeg.exe` 複製到本專案根目錄。

### 3. 執行程式

```bash
python app.py
```

## 打包與發佈

- **本機打包**：確認根目錄已有 `ffmpeg.exe` 後執行 `pyinstaller --clean --noconfirm app.spec`，產出之單檔執行檔位於 `dist/app.exe`（已內建 `ffmpeg.exe`）。
- **雲端自動發佈**：本專案已設定 [`.github/workflows/release.yml`](.github/workflows/release.yml)，只要推送 `v*` 格式的 Git tag，GitHub Actions 會自動編譯 Windows 單檔 `yt2mp3.exe` 並發佈至 GitHub Releases。
- 完整的架構說明、踩坑紀錄與發佈流程請參考 [`DEVELOPMENT.md`](DEVELOPMENT.md)。

## 專案結構

```text
yt2mp3/
├── .github/workflows/
│   └── release.yml     # GitHub Actions 自動打包與發佈 Release
├── app.py              # 主程式（GUI、下載轉檔、檢查更新）
├── app.spec            # PyInstaller 打包設定
├── requirements.txt    # Python 相依套件清單
├── .gitignore          # Git 忽略規則（排除 ffmpeg.exe、編譯暫存與音訊檔）
├── README.md           # 專案說明文件
└── DEVELOPMENT.md      # 開發與交接指南
```

## 免責聲明

本工具僅供個人學習、研究與合法授權內容之備份使用，請遵守 YouTube 服務條款及相關著作權法規。
