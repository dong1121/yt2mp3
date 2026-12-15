# 開發與交接指南（DEVELOPMENT / HANDOFF）

這份文件記錄 `yt2mp3` 目前的架構、已踩過的技術坑、日常開發與自動發佈流程，方便未來自己或 AI 助理接手時可以無縫接軌。

---

## 1. 目前專案狀態（截至 2026-12-15）

- **GitHub Repository**：`https://github.com/dong1121/yt2mp3`（公開 repo，預設分支 `main`）
- **最新發佈版本**：`v20261215.1`（已由 GitHub Actions 自動打包 Windows 單檔 `yt2mp3.exe` 並發佈至 GitHub Releases）
- **版本管理策略**：
  - 僅追蹤原始碼與專案設定檔（`.py`、`.spec`、`requirements.txt`、`.gitignore`、`README.md`、`DEVELOPMENT.md`、`.github/workflows/release.yml`）。
  - `ffmpeg.exe`、`build/`、`dist/`、`*.exe`、`*.zip`、`*.mp3`、本機腳本 `start-gemini.bat` 均列於 `.gitignore`，不進入 Git。
  - Windows 執行檔統一透過 **GitHub Releases** 發佈。

### 專案目錄結構

```text
yt2mp3/
├── .github/
│   └── workflows/
│       └── release.yml     # 推 v* tag 自動打包 Windows yt2mp3.exe 並發佈 Release
├── app.py                  # 主程式（單檔涵蓋 GUI、右鍵選單、下載轉檔、檢查更新）
├── app.spec                # PyInstaller 打包設定（內建 ffmpeg.exe 與 imageio/moviepy metadata）
├── requirements.txt        # Python 相依套件清單
├── .gitignore              # 排除大檔、編譯產物、音訊檔與本機私人腳本
├── README.md               # 給使用者的公開說明文件
└── DEVELOPMENT.md          # 本文件：開發／維護／交接指南
```

---

## 2. `app.py` 模組分區速查

| 區塊 | 用途說明 |
| :--- | :--- |
| **Section 0** | `console=False` 防呆：當 `sys.stdin/stdout/stderr` 為 `None` 時導向 `os.devnull`，避免無主控台 `.exe` 崩潰 |
| **Section 0.2** | 版本常數 `APP_VERSION` 與 GitHub Releases API 網址設定 |
| **Section 0.5** | 跨平台中文字型常數 `UI_FONT`（Windows 使用 `Microsoft JhengHei UI`） |
| **Section 1–3** | `resource_path()`（支援 PyInstaller `sys._MEIPASS`）、`get_application_dir()`、在 `import moviepy` **之前** 設定 `IMAGEIO_FFMPEG_EXE` 與 `PATH` |
| **Section 4** | 工具函式：`sanitize_filename()`、`open_folder()`、`parse_version()`、`is_newer_version()`、`fetch_latest_release()` |
| **Section 5** | CustomTkinter GUI 介面、`attach_context_menu()`（右鍵貼上／複製／剪下／全選／清空）、UI 安全更新函式（皆用 `app.after(0, ...)`） |
| **主功能** | `download_and_convert()`：背景執行緒下載最高音質音訊 → MoviePy 轉 192k MP3 → 清除暫存檔 → 開啟資料夾 |
| **底部更新列** | `check_for_updates(manual=...)`：啟動後 0.8 秒背景靜默檢查更新＋「檢查更新」手動按鈕 |

---

## 3. 重要設計原則與已解決的踩坑紀錄（請勿回退）

1. **禁止直接啟用無 verifier 的 `use_po_token=True`**
   - **現象**：打包成 `console=False` 的視窗版 `.exe` 後，執行下載會立刻報 `❌ 發生錯誤：lost sys.stdin`。
   - **原因**：`pytubefix` 的 `use_po_token=True`（未傳 `po_token_verifier`）會在終端機呼叫 `input()` 要求手動輸入 token，但無主控台 `.exe` 的 `sys.stdin` 為 `None`。
   - **目前解法**：程式開頭補齊 `sys.stdin/stdout/stderr` 導向 `os.devnull`，並改用免互動的多 client 備援順序 `(None, "IOS", "ANDROID_VR", "WEB")`。
2. **所有元件皆須明確指定中文字型 `UI_FONT`**
   - **現象**：未指定 `font` 的 `CTkEntry` 與 `CTkButton` 會套用 CustomTkinter 預設的純英數字型 `Roboto`，導致 Windows 繁中顯示變形、`選擇...` 缺字變 `選 ...`。
   - **目前解法**：全介面統一使用 `ctk.CTkFont(family=UI_FONT, ...)`（Windows 為 `Microsoft JhengHei UI`）。
3. **`FFMPEG_PATH` 必須在 `from moviepy import AudioFileClip` 之前設定**
   - `moviepy>=2.0.0` 在 import 時會讀取 `IMAGEIO_FFMPEG_EXE` 環境變數；若調整 import 順序會導致打包後的 `.exe` 找不到內建 FFmpeg。
4. **MoviePy 2.x 語法**
   - `requirements.txt` 指定 `moviepy>=2.0.0`，使用 `from moviepy import AudioFileClip`（不要改回 v1 的 `moviepy.editor`）。
5. **單檔 `.exe` 已內建 `ffmpeg.exe`**
   - `app.spec` 已設定 `binaries=[('ffmpeg.exe', '.')]`，打包出的 `yt2mp3.exe`（約 108 MB）可直接單檔執行，不需要在同資料夾再多附一份 183 MB 的外置 `ffmpeg.exe`。
6. **GitHub Actions workflow 的 PowerShell 字串轉義**
   - `.github/workflows/release.yml` 使用 `pwsh` 雙引號 here-string（`@" ... "@`）產生 Release Notes，其中的 Markdown 反引號必須寫成雙反引號（```` `` ````），否則 `` `f `` 會被 PowerShell 轉義成控制字元（form feed）。
7. **不要將自動更新改成 `.exe` 自行覆蓋下載**
   - Windows 桌面小工具若自行下載並覆蓋自身 `.exe`，極易被 Windows Defender / SmartScreen 誤判為惡意軟體；目前採用「偵測新版本 → 彈窗提示 → 開啟 GitHub Release 網頁下載」最安全穩定。

---

## 4. 本機開發與測試 SOP

### 首次建置本機開發環境

```powershell
# 1. 建立並啟用虛擬環境（建議 Python 3.10+，CI 使用 3.13）
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 安裝相依套件
pip install -r requirements.txt

# 3. 確認專案根目錄有 ffmpeg.exe（若沒有請從 gyan.dev / BtbN 下載 essentials 版放入根目錄）
# 4. 啟動測試
python app.py
```

### 本機手動打包測試（選用）

```powershell
pyinstaller --clean --noconfirm app.spec
# 輸出檔案位於 dist\app.exe（可重命名為 yt2mp3.exe）
```

---

## 5. 日常修改與發佈新版 Release SOP

### 步驟 A：修改並推送程式碼到 `main`

```powershell
git status
git add app.py
git commit -m "feat: 描述這次的修改內容"
git push origin main
```

### 步驟 B：發佈新版 Windows 執行檔（全自動）

版號慣例採用日期格式：
- 當天首版：`vYYYYMMDD`（例如 `v20261220`）
- 當天修訂版：`vYYYYMMDD.1`、`vYYYYMMDD.2`（`parse_version()` 已支援正確數值比對）

```powershell
git tag -a v20261220 -m "Release v20261220"
git push origin v20261220
```

推送 `v*` tag 後，GitHub Actions（`.github/workflows/release.yml`）會在約 2～3 分鐘內自動完成：
1. 安裝 Python 3.13 與 `requirements.txt`
2. 取得有效 Windows `ffmpeg.exe`
3. 自動將 `app.py` 內的 `APP_VERSION` 寫入對應 tag 版號（不怕忘記手動更新版號）
4. 執行 `pyinstaller --clean --noconfirm app.spec` 編譯單檔 `yt2mp3.exe`
5. 壓縮 `yt2mp3_<tag>_win64.zip`、彙整前一版至今的 commit changelog，並自動建立 GitHub Release

可至 `https://github.com/dong1121/yt2mp3/actions` 查看建置進度，完成後至 `https://github.com/dong1121/yt2mp3/releases` 下載驗證。

---

## 6. 下次開發交接提示（給未來的自己／AI）

如果下次開啟新對話要繼續開發，可以直接告訴 AI：
> 「請先閱讀 `DEVELOPMENT.md` 和 `app.py` 了解專案架構與規則，接著幫我實作……（需求）」

### 後續可考慮擴充的功能（Backlog）

- [ ] **音質選擇**：下拉選單支援 `128k` / `192k` / `320k` MP3 位元率
- [ ] **MP3 封面與中繼資料（ID3 Tag）**：寫入影片標題、頻道作者與影片縮圖封面
- [ ] **YouTube 播放清單／多網址批次下載**：支援貼上多行網址或 playlist URL 依序轉檔
- [ ] **自訂應用程式圖示（`.ico`）**：為視窗與打包出的 `yt2mp3.exe` 加上專屬圖示
- [ ] **記住上次的輸出資料夾**：將偏好設定儲存在 `%APPDATA%\yt2mp3\config.json`
- [ ] **切換或備援 `yt-dlp`**：若未來 YouTube 再次大規模改版導致 `pytubefix` 暫時失效，可將下載引擎抽象化或整合 `yt-dlp` 作為第二備援引擎
