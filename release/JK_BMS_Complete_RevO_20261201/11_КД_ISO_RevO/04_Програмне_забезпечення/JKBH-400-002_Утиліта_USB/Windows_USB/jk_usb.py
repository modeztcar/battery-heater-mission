"""JK heater USB desktop console, protocol 1. Python 3.10+, pyserial, Tk."""
import json
import math
import time
import tkinter as tk
from tkinter import ttk, messagebox
import serial
from serial.tools import list_ports

FIELDS = [('on', 'Увімкнення BMS, °C', '5'), ('off', 'Вимкнення BMS, °C', '10'),
          ('limit', 'Захисна межа BMS, °C', '35'), ('ntclimit', 'Межа DS18B20 сумки, °C', '40'),
          ('ntcdelta', 'Гістерезис DS18B20, °C', '3'), ('minutes', 'Ліміт циклу, хв (1–360)', '360'),
          ('sensors', 'Маска датчиків BMS (1–31)', '3')]

def config_command(values, mode):
    data = {k: float(values[k].replace(',', '.')) for k, _, _ in FIELDS}
    if not all(math.isfinite(v) for v in data.values()):
        raise ValueError('Значення мають бути скінченними числами')
    if not (-30 <= data['on'] and data['on']+1 <= data['off'] and
            data['off']+1 <= data['limit'] <= 50):
        raise ValueError('Потрібно: on ≥ −30; off ≥ on+1; limit ≥ off+1 та ≤ 50')
    if not (5 <= data['ntclimit'] <= 50 and 1 <= data['ntcdelta'] <= 15):
        raise ValueError('Межа DS18B20: 5–50 °C; гістерезис: 1–15 °C')
    for k, maximum in [('minutes', 360), ('sensors', 31)]:
        if not (1 <= data[k] <= maximum and data[k].is_integer()):
            raise ValueError(f'{k}: ціле число 1–{maximum}')
    if mode not in (0, 1, 2):
        raise ValueError('Виберіть LIGHT/MEDIUM/BOOST')
    return 'config ' + ' '.join(f'{k}={v:g}' for k, v in data.items()) + f' mode={mode}'

class App:
    def __init__(self, root):
        self.root = root
        root.title('JK BMS — USB керування підігрівом v4.3.0')
        root.geometry('860x850')
        self.port = None
        self.pending = None
        self.queue = []
        self.buffer = bytearray()
        self.next_poll = 0
        self.loaded = False
        self.last_status = 0
        self.device_values = []
        self.state = tk.StringVar(value='USB від’єднано')
        top = ttk.Frame(root, padding=10); top.pack(fill='x')
        self.ports = ttk.Combobox(top, width=18, state='readonly'); self.ports.pack(side='left')
        ttk.Button(top, text='Оновити COM', command=self.refresh).pack(side='left')
        ttk.Button(top, text='Підключити', command=self.connect).pack(side='left')
        ttk.Button(top, text='Від’єднати', command=self.disconnect).pack(side='left')
        ttk.Label(root, textvariable=self.state, padding=8).pack(fill='x')
        self.telemetry = tk.StringVar(value='Немає даних')
        ttk.Label(root, textvariable=self.telemetry, padding=10, font=('Segoe UI', 11)).pack(fill='x')
        actions = ttk.Frame(root); actions.pack(fill='x', padx=10)
        ttk.Button(actions, text='▶ Запустити підігрів', command=lambda: self.send('heat start')).pack(side='left', padx=3)
        ttk.Button(actions, text='■ СТОП', command=self.stop).pack(side='left', padx=3)
        ttk.Button(actions, text='Зчитати налаштування', command=self.reload).pack(side='left', padx=3)
        form = ttk.LabelFrame(root, text='Налаштування — збереження зупиняє підігрів', padding=10); form.pack(fill='x', padx=10, pady=10)
        self.fields = {}
        for row, (key, label, default) in enumerate(FIELDS):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky='w', pady=2)
            var = tk.StringVar(value=default); self.fields[key] = var
            ttk.Entry(form, textvariable=var, width=18).grid(row=row, column=1, padx=15)
        ttk.Label(form, text='Режим потужності').grid(row=7, column=0, sticky='w')
        self.mode = ttk.Combobox(form, values=['LIGHT', 'MEDIUM', 'BOOST'], state='readonly', width=16)
        self.mode.current(0); self.mode.grid(row=7, column=1)
        ttk.Button(form, text='Перевірити й зберегти', command=self.save).grid(row=8, column=0, columnspan=2, pady=8)
        ttk.Label(form, text='Маска: T1=1, T2=2, T3=4, T4=8, T5=16. T1+T2 = 3.').grid(row=9, column=0, columnspan=2, sticky='w')
        bms = ttk.LabelFrame(root, text='Bluetooth BMS (сканування/зміна BMS зупиняє підігрів)', padding=8); bms.pack(fill='x', padx=10)
        ttk.Button(bms, text='Сканувати', command=lambda: self.send('bms scan')).pack(side='left')
        ttk.Button(bms, text='Отримати список', command=lambda: self.send('bms list')).pack(side='left')
        self.devices = ttk.Combobox(bms, state='readonly', width=26); self.devices.pack(side='left', padx=4)
        ttk.Button(bms, text='Підключити BMS', command=self.bms_connect).pack(side='left')
        line = ttk.Frame(root, padding=10); line.pack(fill='x')
        self.command = ttk.Entry(line); self.command.pack(side='left', fill='x', expand=True)
        self.command.bind('<Return>', lambda e: self.manual())
        ttk.Button(line, text='Надіслати', command=self.manual).pack(side='left')
        ttk.Button(line, text='Help', command=lambda: self.send('help')).pack(side='left')
        self.log = tk.Text(root, height=8, wrap='word'); self.log.pack(fill='both', expand=True, padx=10, pady=5)
        ttk.Label(root, text='Від’єднання USB НЕ зупиняє підігрів. Закрийте Serial Monitor перед підключенням.').pack(pady=4)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.refresh(); root.after(40, self.tick)

    def note(self, text):
        self.log.insert('end', time.strftime('%H:%M:%S ') + text + '\n')
        if int(self.log.index('end-1c').split('.')[0]) > 250:
            self.log.delete('1.0', '50.0')
        self.log.see('end')

    def refresh(self):
        self.ports['values'] = [p.device for p in list_ports.comports()]
        if self.ports['values'] and not self.ports.get(): self.ports.current(0)

    def connect(self):
        self.disconnect()
        try:
            p = serial.Serial(port=None, baudrate=115200, timeout=0, write_timeout=0.2)
            p.dtr = False; p.rts = False; p.port = self.ports.get(); p.open()
            self.port = p; self.loaded = False; self.last_status = 0
            self.next_poll = time.monotonic()+1
            self.state.set('COM відкрито. Очікування відповіді прошивки…')
        except (serial.SerialException, OSError, ValueError) as exc:
            messagebox.showerror('COM', str(exc))

    def disconnect(self):
        if self.port:
            self.port.close()
        self.port = None; self.pending = None; self.queue.clear(); self.buffer.clear()
        self.state.set('USB від’єднано — стан реле невідомий')
        self.telemetry.set('Немає поточних даних; від’єднання USB не зупиняє підігрів')

    def send(self, command):
        if not self.port:
            self.note('Спочатку підключіть COM-порт'); return
        if '\n' in command or '\r' in command or len(command.encode('ascii', errors='replace')) > 380:
            self.note('Некоректна/задовга команда'); return
        try: command.encode('ascii')
        except UnicodeEncodeError:
            self.note('Команди вводяться латиницею'); return
        if len(self.queue) >= 8:
            self.note('Черга заповнена'); return
        self.queue.append(command)

    def stop(self):
        self.queue.clear(); self.send('heat stop')

    def reload(self):
        self.loaded = False; self.send('status')

    def save(self):
        try: cmd = config_command({k:v.get() for k,v in self.fields.items()}, self.mode.current())
        except ValueError as exc:
            messagebox.showerror('Налаштування', str(exc)); return
        self.send(cmd)

    def manual(self):
        cmd = self.command.get().strip()
        if cmd: self.send(cmd); self.command.delete(0, 'end')

    def bms_connect(self):
        i = self.devices.current()
        if 0 <= i < len(self.device_values):
            d = self.device_values[i]; self.send(f"bms connect {d['mac']} {d['type']}")

    def receive(self, data):
        if not isinstance(data, dict): return
        if data.get('kind') == 'status':
            if data.get('protocol') != 1:
                self.note('Несумісний протокол'); return
            self.last_status = time.monotonic()
            self.state.set('USB на зв’язку · '+data.get('firmware',''))
            h = data['heater']
            fmt = lambda v: '—' if v is None else str(v)
            temps = ' / '.join(fmt(v) for v in data['temperatures'])
            self.telemetry.set(f"BMS: {data['selected'] or 'не вибрана'} · зв’язок: {data['connected']} · свіжі дані: {data['fresh']}\n"
                f"Напруга: {fmt(data['voltage'])} В   Струм: {fmt(data['current'])} А   Потужність: {fmt(data['power'])} Вт\n"
                f"BMS T1–T5: {temps} °C   Сумка DS18B20: {fmt(h['ntc'])} °C ({h['ntc_status']})\n"
                f"Підігрів дозволено: {h['armed']}   Реле: {'УВІМКНЕНО' if h['relay'] else 'ВИМКНЕНО'}   {h['mode_name']} · {h['reason']}")
            if not self.loaded:
                for key, var in self.fields.items():
                    source = {'ntclimit':'ntc_limit','ntcdelta':'ntc_delta'}.get(key,key)
                    var.set(str(h[source]))
                self.mode.current(h['mode']); self.loaded = True
        elif data.get('kind') == 'devices':
            self.device_values = data['devices']
            self.devices['values'] = [f"{d['mac']} / type {d['type']}" for d in self.device_values]
            if self.device_values: self.devices.current(0)
            self.note(f'Знайдено: {len(self.device_values)}. Якщо сканування триває — оновіть список пізніше.')
        else:
            self.note(('OK: ' if data.get('ok') else 'ПОМИЛКА: ') + str(data.get('message', data)))

    def tick(self):
        try:
            if self.port:
                now = time.monotonic()
                self.buffer.extend(self.port.read(min(self.port.in_waiting, 4096)))
                if len(self.buffer) > 16384: raise ValueError('Переповнення приймального буфера')
                while b'\n' in self.buffer:
                    raw, _, rest = self.buffer.partition(b'\n'); self.buffer = bytearray(rest)
                    try: data = json.loads(raw)
                    except (ValueError, UnicodeDecodeError): continue  # boot diagnostics
                    if not isinstance(data,dict) or 'ok' not in data: continue
                    self.receive(data); self.pending = None
                if self.pending and now-self.pending[1] > 4:
                    raise TimeoutError('Немає відповіді. Результат команди невідомий; повторного запуску автоматично немає.')
                if self.last_status and now-self.last_status > 4:
                    self.state.set('Дані застаріли — поточний стан не підтверджений')
                    self.telemetry.set('Немає свіжої телеметрії. Попередній стан реле не є поточним.')
                if not self.pending and (self.queue or now >= self.next_poll):
                    cmd = self.queue.pop(0) if self.queue else 'status'
                    packet = (cmd+'\n').encode('ascii')
                    if self.port.write(packet) != len(packet): raise OSError('Неповне надсилання команди')
                    self.pending = (cmd,now); self.next_poll = now+1
                    if cmd != 'status': self.note('> '+cmd)
        except (serial.SerialException, OSError, ValueError, KeyError, TypeError) as exc:
            self.note(str(exc)); self.disconnect()
        finally:
            self.root.after(40, self.tick)

    def close(self):
        self.disconnect(); self.root.destroy()

if __name__ == '__main__':
    root = tk.Tk(); App(root); root.mainloop()
