"""Entry point for the installed, isolated runtime."""
from pathlib import Path
from contextlib import redirect_stdout
import os,sys,threading,webbrowser
os.environ['OPENBLAS_NUM_THREADS']='1'
os.chdir(Path(__file__).resolve().parent)
desktop='--desktop' in sys.argv
if sys.platform=='win32' and not desktop:
    import ctypes
    ctypes.windll.kernel32.SetConsoleTitleW('宋體組字室 1.6.2 · 使用期間請保留此視窗')

def run():
    if not desktop:print('宋體組字室 1.6.2　｜　啟動時會檢查本機宋體。')
    import engine
    if not (engine.FONTDIR/'simsun.ttc').exists():
        raise RuntimeError('此電腦找不到 simsun.ttc。請先檢查或修復 Windows 內建的宋體，完成後重新開啟。')
    # Reserve the first line of the desktop pipe for the address or startup error.
    with redirect_stdout(None if desktop else sys.stdout):
        import studio22 as app
    if not desktop and app.font_warnings:
        print('僅使用核對一致的字形。缺少可用母字時，排版可能不同。')
    class Handler(app.Local):
        def log_message(self,*a):pass
    with app.ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        url=f'http://127.0.0.1:{server.server_port}/'
        if desktop:
            # The window owns the write end. EOF also covers an unexpected exit.
            def watch_window():
                try:sys.stdin.buffer.read(1)
                finally:server.shutdown()
            threading.Thread(target=watch_window,daemon=True).start()
            print(url,flush=True)
            server.serve_forever(poll_interval=.15)
            return
        print('請保留此視窗，結束時關閉視窗即可。')
        print('若未自動開啟，請用 Chrome 或 Edge 開啟以下網址。')
        print(url,flush=True)
        if '--no-browser' not in sys.argv:webbrowser.open(url)
        server.serve_forever()

if __name__=='__main__':
    try:run()
    except KeyboardInterrupt:pass
    except Exception as e:
        print('啟動失敗。',e,flush=True)
        if sys.stdin.isatty():input('按 Enter 關閉。')
        sys.exit(1)
