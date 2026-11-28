# 聲巡 EchoPatrol Windows 語音合成偵測工具

聲巡 EchoPatrol 在 Windows 11 上分析耳機或喇叭播放的人聲，並在多個片段持續高分時提示使用者。另提供本機網頁，用於分析檔案及比較雜訊、壓縮對分數的影響。通話在原本的應用程式中接聽，聲巡 EchoPatrol 分析同一播放裝置的混合音訊。桌面模式在本機推論，音訊只在記憶體暫存。

## 啟動即時偵測

安裝 64 位元 Python 3.12，將專案完整解壓縮並雙擊 `Start_EchoPatrol.cmd`。首次需連網安裝套件與下載模型。選取目前的播放裝置後按「開始偵測」。操作細節見 [Windows 操作說明](WINDOWS_即時偵測.txt)。

## 開發與模型來源

本專案使用 AI 工具協助開發。應用程式整合 Windows 播放擷取、連續片段分析及提醒介面。偵測使用 [Limitless-8 的量化模型](https://huggingface.co/Limitless-8/spectra-aasist3-int8-audio-deepfake)，基礎模型為 [lab260/Spectra-AASIST3](https://huggingface.co/lab260/Spectra-AASIST3)。應用程式碼使用 [MIT 授權](LICENSE)，外部模型和套件各依其授權，見 [第三方聲明](THIRD_PARTY_NOTICES.md)。

## 網頁版功能

1. 單檔分析：WAV、MP3、M4A、FLAC、OGG、AAC 和含音軌的 MP4、MOV、WebM；可直接麥克風錄音。
2. 分窗檢測：16kHz mono、pre-emphasis 0.97、64,600 samples，長音訊以滑動視窗分析；預設 16 段，上限 24 段。
3. 波形、STFT 頻譜、分窗 AI 分數時間軸、音訊 RMS／削波診斷。
4. 批次處理：每次最多 8 個檔案，CSV 匯出。
5. 抗干擾：原始、SNR 20 dB／10 dB 白雜訊及 MP3 64 kbps 壓縮比較，CSV 匯出。
6. 單檔分析報告可下載 PDF、HTML、JSON，記錄 SHA-256、UTC 時間、模型及閾值。
7. Windows 一鍵安裝及桌面捷徑。

## 啟動本機網頁

1. 安裝 [64-bit Python 3.12](https://www.python.org/downloads/)；要能執行 `py -3.12 --version`。
2. 安裝 [FFmpeg](https://ffmpeg.org/download.html)，將 `bin` 目錄加入 PATH；新開終端機測試 `ffmpeg -version`。
3. 將 ZIP **完整解壓縮**到固定資料夾，例如 `D:\EchoPatrol-Windows`。不要把 `.cmd` 或 `.ps1` 單獨移出資料夾。
4. 雙擊 `setup_windows.cmd`，程式會安裝套件、建立桌面捷徑及啟動網站。
5. 以後雙擊桌面 **「聲巡 EchoPatrol AI 語音偵測」** 圖示即可打開 `http://localhost:8501`。
6. 結束網站時在命令提示字元按 `Ctrl+C` 或關閉該視窗。

如果無法安裝，可以在專案資料夾的 CMD 手動執行：

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

## 模型下載

第一次分析時會連上 Hugging Face 下載約數百 MB 的 ONNX 模型，檢查固定 SHA-256 後使用 ONNX Runtime CPU。請預留網路、硬碟空間。沒有網路時第一次無法使用；之後可沿用 Hugging Face 快取。

模型： https://huggingface.co/Limitless-8/spectra-aasist3-int8-audio-deepfake

## 運作限制與注意事項

- **音訊檔限制：** 單一檔最大 40 MB、最長僅處理前 120 秒。有 120 秒以上內容會被截去。長音檔在分段上限內會採樣部分視窗，不能保證涵蓋所有片段。
- **分數含義：** 顯示 softmax 原始分數，**不是校準後的 AI 機率**。預設閾值 0.50 只供展示，正式研究需用有標記的校準集選取閾值，並在獨立測試集驗證。
- **模型環境：** 模型卡將量化 INT8 ONNX 版本定位於 CPU；本版不支援 CUDA。
- **影音上傳：** 支援含有音軌的影片，不做影像真偽判斷；沒有 YouTube URL 下載。
- **抗干擾：** 雜訊條件使用固定 seed；音訊編碼依賴 FFmpeg 的 `libmp3lame` 支援。
- **安全與隱私：** 僅適合可信任環境的本機使用。公開部署前須加上驗證、資源限制、惡意檔案處理、上傳隱私聲明等。解碼暫存檔在程序正常完成後自動清理。
- **報告：** PDF 報告以 Unicode CID 字型呈現中英文，未嵌入原音訊；SHA-256 只是內容雜湊，並非數位簽章。

## 測試完整專案

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

基本測試使用模擬推論結果，不能取代實際 ONNX 模型下載、Windows 桌面捷徑與真實錄音的整合測試。

