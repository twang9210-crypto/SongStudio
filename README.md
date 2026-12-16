# 宋體組字室 · SongStudio

一款用於古文字隸定和論文寫作的 Windows 桌面工具。輸入組字式或圈取部件，調整位置和比例，再把字圖插入文章。輸出為圖片，不會新增 Unicode 字碼，也不會安裝或修改系統字型。

**[下載 Windows x64 試用版 1.6.1](https://github.com/twang9210-crypto/SongStudio/releases/download/v1.6.1/SongStudio-1.6.1-x64.msi)** · [發行說明及 SHA-256](https://github.com/twang9210-crypto/SongStudio/releases/tag/v1.6.1) · [完整使用說明](使用說明.txt)

本專案公開試用版原始碼，採非商業授權。安裝包不含微軟宋體，會讀取電腦上已安裝的字型。

## 從一個例子開始

1. 開啟宋體組字室，在輸入欄貼上 `⿰⿱尾少阝`，也可以先選左右構型，再把左格分為上下兩格。
2. 在預覽區選「拖動微調」，點選「尾」或「少」。拖動框線調整大小，放手後等程式校正筆形。
3. 按「校樣」比較候選結果。請對照原拓、原圖或可靠文獻檢查字形，尤其留意缺筆、多筆、異體、筆畫粗細和部件間距。程式結果不能單獨作為釋讀依據。
4. 按「下載 PNG」或在旁邊的選單選 SVG。若想日後繼續調整，請在「更多」儲存 JSON 組字稿。

## 兩個版本

| 版本 | 字型來源 | GitHub 提供內容 |
| --- | --- | --- |
| 試用版 | 本機 Windows 已安裝的宋體 | 程式原始碼、部件索引和 Windows x64 安裝包 |
| 自用版 | 另行備妥的字型 | 採用同一套組字演算法，不提供自用版安裝包或字型 |

本倉庫不含微軟宋體檔案。部件索引記錄母字、輪廓序號及位置等資料，程式在使用時讀取本機字型。`glyphs.bin` 用於比對字形指紋。字型版本或擴充字集不同，可能造成候選部件及組字效果不同。

## 安裝與使用

適用於 Windows 10 或 11 的 x64 電腦。請先確認系統已安裝宋體（`simsun.ttc`）。部分罕用字另需擴充字型。安裝時可選目的地資料夾。升級前請儲存組字稿並關閉舊版。

獨立視窗使用 .NET Framework 4.6.2 以上版本及 WebView2 執行階段（108 以上，建議最新版）。若無法啟動 WebView2，可選擇暫用瀏覽器或離開。瀏覽器模式請保留顯示本機網址的視窗。關閉組字室視窗會停止本機服務。

## 排印尺寸

| 用途 | 像素（寬 × 高） | 字間留白 |
| --- | --- | --- |
| 橫排（預設） | 220 × 200 | 左右各 10 像素 |
| 直排 | 200 × 220 | 上下各 10 像素 |
| 正方形 | 200 × 200 | 無額外留白 |

在 Word 中選擇「嵌入型」並鎖定比例。標準全形字距下，每字佔位約為「磅數 × 2.54 ÷ 72」公分。橫排設寬，直排設高。可在下載選單展開「常用字號與連排校準」，查閱初號到八號的換算值。文件格線、字距和尺寸取整都可能影響連排，正式使用前請在原稿試排。

## 本機處理與隱私

組字時僅透過本機回送位址 `127.0.0.1` 通訊，程式不收集個人資訊或使用統計，也不會向外部伺服器或線上 AI 傳送稿件。瀏覽器、WebView2、防毒軟體及雲端同步服務可能依自身設定連線或留存紀錄。請勿在公開問題回報中附上未公開圖版、論文或個人資料。

## 執行原始碼

在 Windows 上使用 64 位元 Python 3.12。以下 PowerShell 指令會建立虛擬環境並下載相依套件，首次安裝相依套件時需要連線。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 -B -u studio\start35.py --open
```

上述指令以瀏覽器開啟本機工作臺。結束時在終端按 Ctrl+C。桌面視窗的原始碼見 `window46.cs` 和 `window46.manifest`。

若要執行獨立視窗，完成上述環境設定後，在專案根目錄執行 `.\build-window.ps1`，再執行 `.\.venv\Scripts\SongStudio.exe`。建置腳本會從 NuGet 下載指定版本的 WebView2 SDK 並核對 SHA-256。修改程式後請重新建置。此開發方式使用本機虛擬環境，不會產生 MSI。

## 程式與文件授權

試用版與自用版採用相同的原創內容授權。自用版的字型檔不在授權範圍內，也不在 GitHub 發布。

| 適用內容 | 授權 | 使用及分享 |
| --- | --- | --- |
| 原創程式、演算法實作及專案自有資料 | [PolyForm Noncommercial 1.0.0](licenses/PolyForm-Noncommercial-1.0.0.txt) | 可依條款使用、修改及分享。散布時請提供授權全文或其網址，並保留指定的必要聲明。 |
| 原創 README、使用說明及教程 | [CC BY-NC 4.0](licenses/CC-BY-NC-4.0.txt) | 限非商業用途。可分享及改編，請署名、附授權連結並標示修改。 |

文件署名範例：〈[宋體組字室](https://github.com/twang9210-crypto/SongStudio)〉，twang9210-crypto，[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)，未修改。若有改編，請據實標註。

使用程式輔助寫作不會使整篇論文自動適用上述授權。引用他人字圖、圖版或文獻時，請另行核對使用權利和出處。完整條款見 [LICENSE](LICENSE) 所列的授權原文。

## 第三方資料與程式

白氏 IDS 資料遵循 [Yi Bai 的 MIT 授權](licenses/Yi-Bai-IDS.txt)。部分部件索引參考 [GlyphWiki](https://glyphwiki.org/) 的構形記錄。分析用的輪廓序號須配合本機字型使用。

安裝包使用 Python、FontTools、NumPy、OpenCV、Pillow、Shapely 和 Microsoft WebView2 SDK。Shapely 使用的 [GEOS 3.13.1](https://github.com/libgeos/geos/tree/3.13.1) 依 LGPL 2.1 授權。各項授權及聲明隨安裝包附在 `licenses` 和 `packages` 目錄，第三方元件各自的使用權利不受專案原創部分的條款限制。使用者另行提供的字型及圖版仍須遵循各自授權。
