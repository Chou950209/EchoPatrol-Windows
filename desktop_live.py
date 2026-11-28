"""Traditional Chinese desktop controls for continuous playback analysis."""
from datetime import datetime
from queue import Empty, Queue
from threading import Event, Thread
from time import monotonic
import tkinter as tk
from tkinter import ttk

from live_monitor import monitor, playback_devices


class Desktop:
    def __init__(self, root):
        self.root = root
        root.title('聲巡 EchoPatrol｜播放語音偵測')
        root.minsize(610, 490)
        root.option_add('*Font', ('Microsoft JhengHei UI', 10))
        try:
            from pathlib import Path
            root.iconbitmap(str(Path(__file__).with_name('voice_app.ico')))
        except tk.TclError:
            pass
        self.stop = None
        self.popup = None
        self.events = Queue()
        self.generation = 0
        self.state = tk.StringVar(value='尚未開始')
        self.detail = tk.StringVar(value='請選擇與 LINE、瀏覽器或播放器相同的播放裝置。')
        self.level = tk.DoubleVar(value=0)
        self.score = tk.StringVar(value='—')
        self.cutoff = tk.StringVar(value='0.80')
        body = ttk.Frame(root, padding=(24, 18))
        body.pack(expand=True, fill='both')
        ttk.Label(body, text='聲巡｜播放語音偵測', font=('Microsoft JhengHei UI', 20, 'bold')).pack(anchor='w')
        ttk.Label(body, text='即時分析所選耳機或喇叭播放的聲音。').pack(anchor='w', pady=(0, 12))
        ttk.Label(body, text='播放裝置').pack(anchor='w')
        device_row = ttk.Frame(body)
        device_row.pack(fill='x', pady=(3, 10))
        self.devices = ttk.Combobox(device_row, state='readonly', width=45)
        self.devices.pack(side='left', expand=True, fill='x')
        self.refresh_button = ttk.Button(device_row, text='重新整理', command=self.refresh)
        self.refresh_button.pack(side='left', padx=(8, 0))
        bar = ttk.Frame(body)
        bar.pack(fill='x')
        self.start_button = ttk.Button(bar, text='開始偵測', command=self.start)
        self.start_button.pack(side='left')
        self.stop_button = ttk.Button(bar, text='停止', command=self.end, state='disabled')
        self.stop_button.pack(side='left', padx=8)
        ttk.Label(bar, text='提醒門檻').pack(side='left', padx=(12, 4))
        self.threshold = ttk.Combobox(bar, state='readonly', textvariable=self.cutoff,
                                      values=('0.50', '0.65', '0.80', '0.90'), width=5)
        self.threshold.pack(side='left')
        ttk.Separator(body).pack(fill='x', pady=13)
        ttk.Label(body, textvariable=self.state, font=('Microsoft JhengHei UI', 15, 'bold'),
                  wraplength=550).pack(anchor='w')
        ttk.Label(body, textvariable=self.detail, wraplength=550).pack(anchor='w', pady=(2, 9))
        meter = ttk.Frame(body)
        meter.pack(fill='x')
        ttk.Label(meter, text='播放音量').pack(side='left')
        ttk.Progressbar(meter, variable=self.level, maximum=60).pack(side='left', padx=8, fill='x', expand=True)
        ttk.Label(meter, text='AI 分數').pack(side='left')
        ttk.Label(meter, textvariable=self.score, width=6).pack(side='left', padx=(6, 0))
        ttk.Label(body, text='本次提醒', font=('Microsoft JhengHei UI', 11, 'bold')).pack(anchor='w', pady=(16, 4))
        self.history = tk.Listbox(body, height=4, borderwidth=1, highlightthickness=0)
        self.history.pack(fill='both', expand=True)
        ttk.Label(body, text='分數只反映模型對合成語音的傾向。音樂、多人重疊或壓縮可能影響結果。',
                  wraplength=560).pack(anchor='w', pady=(8, 0))
        self.refresh()
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.after(100, self.poll)

    def refresh(self):
        try:
            self.choices = playback_devices()
            names = [f"{d['name']}  (#{d['index']})" for d in self.choices]
            self.devices.configure(values=names)
            if names:
                self.devices.current(0)
                self.start_button.configure(state='normal')
                self.state.set('準備就緒')
                self.detail.set('請選擇與 LINE、瀏覽器或播放器相同的播放裝置。')
            else:
                raise RuntimeError('請連接耳機或喇叭，再按「重新整理」。')
        except Exception as exc:
            self.choices = []
            self.devices.set('')
            self.devices.configure(values=[])
            self.start_button.configure(state='disabled')
            self.state.set('找不到可用的播放裝置')
            self.detail.set(str(exc))

    def start(self):
        if self.stop is not None or self.devices.current() < 0:
            return
        self.stop = Event()
        self.events = Queue()
        self.generation = 0
        self.history.delete(0, 'end')
        self.score.set('—')
        self.level.set(0)
        self.state.set('正在啟動')
        self.detail.set('首次下載模型可能需要幾分鐘。')
        for w in (self.start_button, self.threshold, self.refresh_button, self.devices):
            w.configure(state='disabled')
        self.stop_button.configure(state='normal')
        args = (self.choices[self.devices.current()], float(self.cutoff.get()), self.events, self.stop)
        Thread(target=monitor, args=args, daemon=True).start()

    def end(self):
        if self.stop is not None:
            self.stop.set()
            self.state.set('正在停止')
            self.detail.set('等待目前的載入或分析結束。')
            self.stop_button.configure(state='disabled')
            self.hide_popup()

    def hide_popup(self):
        if self.popup is not None:
            self.popup.destroy()
            self.popup = None

    def notify(self):
        self.hide_popup()
        popup = tk.Toplevel(self.root)
        self.popup = popup
        popup.title('聲巡 EchoPatrol 提醒')
        popup.attributes('-topmost', True)
        popup.resizable(False, False)
        frame = ttk.Frame(popup, padding=14)
        frame.pack()
        ttk.Label(frame, text='近期播放語音有合成跡象', font=('Microsoft JhengHei UI', 13, 'bold')).pack(anchor='w')
        ttk.Label(frame, text='如涉及金錢或身分，請透過其他管道確認。').pack(anchor='w', pady=5)
        ttk.Button(frame, text='知道了', command=self.hide_popup).pack(anchor='e')
        popup.update_idletasks()
        x = max(0, popup.winfo_screenwidth() - popup.winfo_width() - 24)
        y = max(0, popup.winfo_screenheight() - popup.winfo_height() - 90)
        popup.geometry(f'+{x}+{y}')
        popup.protocol('WM_DELETE_WINDOW', self.hide_popup)
        popup.after(9000, lambda: self.hide_popup() if self.popup is popup else None)

    def poll(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except Empty:
                break
            if kind == 'error':
                self.state.set('偵測中斷')
                self.detail.set(value + '　請確認網路、模型或播放裝置後重試。')
            elif kind == 'done':
                if self.state.get() != '偵測中斷':
                    self.state.set('已停止')
                    self.detail.set('可更換裝置或再次開始。')
                self.stop = None
                self.level.set(0)
                self.score.set('—')
                self.stop_button.configure(state='disabled')
                self.start_button.configure(state='normal')
                self.refresh_button.configure(state='normal')
                self.threshold.configure(state='readonly')
                self.devices.configure(state='readonly')
            elif self.stop is None or self.stop.is_set():
                continue
            elif kind == 'state':
                self.state.set(value)
                if value == '等待播放聲音':
                    self.detail.set('播放一段對話並觀察音量。程式最小化後仍會分析。')
            elif kind == 'level':
                self.level.set(min(60, max(0, value + 60)))
            elif kind == 'reset':
                self.generation, message = value
                self.level.set(0)
                self.score.set('—')
                self.state.set(message)
                self.detail.set('恢復播放人聲後將繼續評估。')
            elif kind == 'result':
                generation, stamp, score, count, alert = value
                if generation != self.generation:
                    continue
                if monotonic() - stamp > 8:
                    self.score.set('—')
                    self.state.set('目前分析延遲較高')
                    self.detail.set('已略過過時的結果，正處理較新的聲音。')
                    continue
                self.score.set('—' if score is None else f'{score:.3f}')
                if score is None:
                    self.state.set('人聲不足')
                    self.detail.set('等待更清楚的人聲再評分。')
                elif count >= 2:
                    self.state.set('近期語音持續高分')
                    self.detail.set('多個相鄰片段出現合成跡象。')
                elif count == 1:
                    self.state.set('單段分數偏高')
                    self.detail.set('等待下一段確認。')
                else:
                    self.state.set('本段未達門檻')
                    self.detail.set('持續分析下一段。')
                if alert:
                    clock = datetime.now().strftime('%H:%M:%S')
                    self.history.insert(0, f'{clock}　連續片段出現合成跡象　分數 {score:.3f}')
                    self.history.delete(100, 'end')
                    self.notify()
        self.root.after(100, self.poll)

    def close(self):
        if self.stop is not None:
            self.stop.set()
        self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk()
    Desktop(root)
    root.mainloop()
