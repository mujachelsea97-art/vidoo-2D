"""Titik masuk Naskah2Video: jalankan server lokal, buka browser, tampilkan jendela kecil."""
import sys, os, webbrowser
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from server import serve, OUT_DIR, APP

def main():
    httpd = serve()
    url = f'http://127.0.0.1:{httpd.server_address[1]}/'
    webbrowser.open(url)
    if '--nogui' in sys.argv:
        print(APP, 'berjalan di', url)
        try:
            import time
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return
    try:
        import tkinter as tk
    except Exception:
        input(f'{APP} berjalan di {url}\nTekan Enter untuk keluar...')
        return
    root = tk.Tk()
    root.title(APP)
    root.geometry('360x170')
    root.resizable(False, False)
    tk.Label(root, text=f'{APP} sedang berjalan', font=('Segoe UI', 12, 'bold')).pack(pady=(16, 4))
    tk.Label(root, text='Aplikasi terbuka di browser.\nTutup jendela ini untuk keluar.', font=('Segoe UI', 9)).pack()
    row = tk.Frame(root)
    row.pack(pady=12)
    tk.Button(row, text='Buka lagi di browser', command=lambda: webbrowser.open(url)).pack(side='left', padx=4)
    tk.Button(row, text='Folder video', command=lambda: os.startfile(OUT_DIR) if os.name == 'nt' else None).pack(side='left', padx=4)
    tk.Button(row, text='Keluar', command=root.destroy).pack(side='left', padx=4)
    root.mainloop()
    httpd.shutdown()

if __name__ == '__main__':
    main()
