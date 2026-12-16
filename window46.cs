using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: System.Reflection.AssemblyVersion("1.6.2.0")]
[assembly: System.Reflection.AssemblyProduct("宋體組字室")]

class StudioWindow : Form
{
    readonly Label status = new Label { Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter,
        Text = "正在準備字型和部件庫，請稍候…" };
    Process server;

    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new StudioWindow());
    }

    public StudioWindow()
    {
        Text = "宋體組字室";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Font = new Font("Microsoft JhengHei UI", 11);
        BackColor = Color.White;
        StartPosition = FormStartPosition.CenterScreen;
        var area = Screen.FromPoint(Cursor.Position).WorkingArea;
        using (var graphics = Graphics.FromHwnd(IntPtr.Zero)) {
            float scale = graphics.DpiX / 96;
            Size = new Size(Math.Min((int)(1090 * scale), area.Width), Math.Min((int)(720 * scale), area.Height));
        }
        Controls.Add(status);
    }

    protected override async void OnShown(EventArgs e)
    {
        base.OnShown(e);
        string url;
        try {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            server = Process.Start(new ProcessStartInfo(Path.Combine(root, "python.exe"),
                @"-X utf8 -B -u studio\start35.py --desktop") {
                WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true,
                StandardOutputEncoding = System.Text.Encoding.UTF8
            });
            url = await server.StandardOutput.ReadLineAsync();
            if (IsDisposed) return;
            if (url == null || !url.StartsWith("http://127.0.0.1:", StringComparison.Ordinal))
                throw new Exception(url ?? "無法啟動本機組字服務，請修復安裝。");
            server.Exited += delegate {
                if (!IsDisposed && IsHandleCreated) BeginInvoke((Action)delegate {
                    if (!IsDisposed) MessageBox.Show(this, "本機服務已停止。請先儲存組字稿，再重新開啟程式。", Text);
                });
            };
            server.EnableRaisingEvents = true;
        } catch (Exception ex) {
            if (!IsDisposed) { MessageBox.Show(this, ex.Message, Text); Close(); }
            return;
        }
        try {
            await OpenEditor(url);
        } catch (Exception ex) {
            if (!IsDisposed) OfferBrowser(url, ex);
        }
    }

    async Task OpenEditor(string url)
    {
        string version = CoreWebView2Environment.GetAvailableBrowserVersionString();
        if (CoreWebView2Environment.CompareBrowserVersions(version, "108.0.0.0") < 0)
            throw new Exception("WebView2 版本過舊，請更新。");
        var view = new WebView2 {
            Dock = DockStyle.Fill,
            CreationProperties = new CoreWebView2CreationProperties {
                UserDataFolder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "SongStudioWindow", "WebView2"),
                IsInPrivateModeEnabled = true
            }
        };
        Controls.Add(view);
        await view.EnsureCoreWebView2Async();
        if (IsDisposed) return;
        var core = view.CoreWebView2;
        core.Settings.IsStatusBarEnabled = false;
        core.Settings.AreDefaultContextMenusEnabled = false;
        core.Settings.AreBrowserAcceleratorKeysEnabled = false;
        core.Settings.IsWebMessageEnabled = false;
        core.Settings.IsGeneralAutofillEnabled = false;
        core.Settings.IsPasswordAutosaveEnabled = false;
        core.NewWindowRequested += (s, a) => a.Handled = true;
        core.NavigationStarting += (s, a) => a.Cancel = a.Uri != url;
        core.NavigationCompleted += (s, a) => {
            if (a.IsSuccess) { view.BringToFront(); view.Focus(); }
            else if (a.WebErrorStatus != CoreWebView2WebErrorStatus.OperationCanceled)
                BeginInvoke((Action)delegate { OfferBrowser(url, new Exception(a.WebErrorStatus.ToString())); });
        };
        core.Navigate(url);
    }

    void OfferBrowser(string url, Exception ex)
    {
        status.BringToFront();
        status.Text = "無法開啟獨立視窗";
        string message = "找不到 Microsoft Edge WebView2 執行階段，或元件無法啟動。\n\n"
            + "要暫用預設瀏覽器組字嗎？\n選「否」會結束程式，不會下載或安裝任何元件。";
        if (!(ex is WebView2RuntimeNotFoundException)) message += "\n\n" + ex.Message;
        if (MessageBox.Show(this, message, Text, MessageBoxButtons.YesNo, MessageBoxIcon.Information) != DialogResult.Yes) {
            Close();
            return;
        }
        Size = new Size(Math.Min(640, Width), Math.Min(240, Height));
        CenterToScreen();
        status.Text = "暫用瀏覽器組字時，請保留此視窗。\n若頁面未開啟，請複製下方網址到新版 Chrome 或 Edge。";
        Controls.Add(new TextBox { Dock = DockStyle.Bottom, ReadOnly = true, Text = url, TextAlign = HorizontalAlignment.Center });
        try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); }
        catch (System.ComponentModel.Win32Exception) { /* The local address remains available. */ }
    }

    protected override void OnFormClosed(FormClosedEventArgs e)
    {
        if (server != null) {
            server.EnableRaisingEvents = false;
            server.StandardInput.Close();
            server.Dispose();
        }
        base.OnFormClosed(e);
    }
}
