# -*- coding: utf-8 -*-
# Лаунчер с графическим интерфейсом: сам находит рабочий стол, создаёт папку,
# ставит ursina, сохраняет игру и запускает её. Показывает новости обновлений.
# Центр Обновлений от TimoNiki
import os
import queue
import subprocess
import threading
import venv
import tkinter as tk
from tkinter import messagebox
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

FOLDER_NAME = 'BlockPy'
GAME_VERSION = '2.1'

VERSION_URL = 'https://0r1g-iambitcoin.github.io/BlockPy/game/version/vers.conf'
RELEASES_URL = 'https://github.com/0r1g-iambitcoin/BlockPy/releases'

BG = '#1e1f22'
PANEL = '#2a2b30'
FG = '#e8e8e8'
MUTED = '#9a9a9a'
ACCENT = '#4caf50'
YELLOW = '#ffd54f'

NEWS = [
    ('2.1', [
        'Добавлены Автоматические Обновления ПО (от TimoNiki).',
    ]),
    ('2.0', [
        'Esc закрывает игру — как и было задумано',
        'Меню настроек теперь открывается по клавише Tab',
        'Подсказка по клавишам в правом верхнем углу экрана',
    ]),
    ('1.9', [
        'Меню настроек: чувствительность мыши, скорость ходьбы, поле зрения, FPS',
        'Настройки сохраняются в settings.json и не сбрасываются между запусками',
    ]),
    ('1.8', [
        'Починен запуск: убран несуществующий цвет white70',
        'Прозрачность обводок теперь через color.rgba — работает в любой версии ursina',
    ]),
    ('1.7', [
        'Хотбар 2.0: обводка у каждой ячейки',
        'Живая RGB-подсветка выбранного блока — переливается всеми цветами радуги',
        'Тёмная панель под хотбаром и номер на каждой ячейке',
    ]),
    ('1.6', [
        'Исправлена ошибка запуска хотбара (NameError)',
        'Клетка выбранного блока подсвечивается белым',
    ]),
    ('1.5', [
        'Хотбар в игре: выбор блока мышью, колесом и клавишами 1-5',
        'Окно лаунчера с кнопкой «Играть» и статусом установки',
        'Эта панель новостей об обновлениях',
    ]),
    ('1.4', [
        'Исправлены цвета блоков (раньше все были белыми)',
        'Невидимые бортики по краям мира — больше не упасть',
        'Пятый материал: листва',
    ]),
    ('1.3', [
        'Скрытые блоки не рисуются — игра заметно быстрее',
        'Счётчик FPS и статистика отрисовки',
    ]),
    ('1.2', [
        'Страховка от провала под землю и диагностика на экране',
    ]),
    ('1.1', [
        'Холмы, деревья и небо вместо пустого поля',
    ]),
    ('1.0', [
        'Первый запуск: ходьба, постройка и разрушение блоков',
    ]),
]

GAME_CODE = r'''
from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
import math
import random
import json
import os
import time

GAME_VERSION = '2.0'
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(BASE_DIR, 'settings.json')

DEFAULT_SETTINGS = {
    'mouse_sensitivity': 40,
    'walk_speed': 8,
    'fov': 90,
    'show_fps': True,
}

def load_settings():
    try:
        with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        data = {}
    out = dict(DEFAULT_SETTINGS)
    for k in DEFAULT_SETTINGS:
        if k in data:
            out[k] = data[k]
    return out

settings = load_settings()

def save_settings():
    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(settings, f)
    except Exception:
        pass

app = Ursina()
window.title = 'Мини-BlockPy v' + GAME_VERSION
window.fps_counter.enabled = bool(settings['show_fps'])
Sky()

BLOCK_COLORS = {
    'grass': color.rgb(0.35, 0.65, 0.24),
    'dirt':  color.rgb(0.52, 0.38, 0.26),
    'stone': color.rgb(0.50, 0.50, 0.50),
    'wood':  color.rgb(0.40, 0.26, 0.13),
    'leaf':  color.rgb(0.23, 0.49, 0.16),
}
KINDS = ('grass', 'dirt', 'stone', 'wood', 'leaf')
NAMES = {'grass': 'Трава', 'dirt': 'Земля', 'stone': 'Камень',
         'wood': 'Дерево', 'leaf': 'Листва'}
KIND_KEYS = {'1': 0, '2': 1, '3': 2, '4': 3, '5': 4}

DIRS = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))

world = {}
tops = {}
wall_entities = []

def neighbors_filled(pos):
    x, y, z = pos
    return all((x + dx, y + dy, z + dz) in world for dx, dy, dz in DIRS)

def make_block(pos, kind='grass'):
    pos = (int(pos[0]), int(pos[1]), int(pos[2]))
    b = Entity(model='cube', color=BLOCK_COLORS[kind],
               position=pos, collider='box')
    b.kind = kind
    b.pos_key = pos
    world[pos] = b
    for dx, dy, dz in DIRS:
        n = world.get((pos[0] + dx, pos[1] + dy, pos[2] + dz))
        if n is not None and n.enabled and neighbors_filled(n.pos_key):
            n.enabled = False
    return b

def destroy_block(b):
    pos = b.pos_key
    del world[pos]
    destroy(b)
    for dx, dy, dz in DIRS:
        n = world.get((pos[0] + dx, pos[1] + dy, pos[2] + dz))
        if n is not None and not n.enabled:
            n.enabled = True

random.seed(7)
size = 16

def ground_height(x, z):
    h = (math.sin(x * 0.35) + math.sin(z * 0.3)) * 1.2 + math.sin((x + z) * 0.18) * 1.4
    return int(round(h)) + 1

for x in range(size):
    for z in range(size):
        h = ground_height(x, z)
        make_block((x, h, z), 'grass')
        make_block((x, h - 1, z), 'dirt')
        make_block((x, h - 2, z), 'stone')
        tops[(x, z)] = h

spawn_x, spawn_z = size // 2, size // 2
spawn_pos = Vec3(spawn_x, tops[(spawn_x, spawn_z)] + 2, spawn_z)

tree_spots = []
attempts = 0
while len(tree_spots) < 7 and attempts < 200:
    x = random.randint(2, size - 3)
    z = random.randint(2, size - 3)
    attempts += 1
    if abs(x - spawn_x) < 4 and abs(z - spawn_z) < 4:
        continue
    if any(abs(x - tx) < 4 and abs(z - tz) < 4 for tx, tz in tree_spots):
        continue
    tree_spots.append((x, z))

for x, z in tree_spots:
    h = tops[(x, z)]
    trunk_h = 4
    for y in range(h + 1, h + 1 + trunk_h):
        make_block((x, y, z), 'wood')
    for dx in range(-1, 2):
        for dz in range(-1, 2):
            for dy in range(trunk_h - 1, trunk_h + 1):
                if dx == 0 and dz == 0 and dy < trunk_h:
                    continue
                pos = (x + dx, h + 1 + dy, z + dz)
                if pos not in world:
                    make_block(pos, 'leaf')
    make_block((x, h + 1 + trunk_h, z), 'leaf')

wall_h = 12
wall_center = size / 2 - 0.5
wall_specs = (
    (Vec3(wall_center, wall_h / 2 - 2, -0.5), Vec3(size + 2, wall_h, 1)),
    (Vec3(wall_center, wall_h / 2 - 2, size - 0.5), Vec3(size + 2, wall_h, 1)),
    (Vec3(-0.5, wall_h / 2 - 2, wall_center), Vec3(1, wall_h, size + 2)),
    (Vec3(size - 0.5, wall_h / 2 - 2, wall_center), Vec3(1, wall_h, size + 2)),
)
for wpos, wscl in wall_specs:
    e = Entity(model='cube', position=wpos, scale=wscl,
               collider='box', color=color.clear)
    wall_entities.append(e)

player = FirstPersonController()
player.position = spawn_pos
player.speed = settings['walk_speed']
player.jump_height = 2
player.camera_pivot.rotation_x = -15
player.mouse_sensitivity = Vec2(settings['mouse_sensitivity'],
                                settings['mouse_sensitivity'])
camera.fov = settings['fov']

highlight = Entity(model='wireframe_cube', color=color.white,
                   scale=1.001, enabled=False)

info_text = Text('', position=(-0.85, 0.48), origin=(0, 0), scale=1)
hint_text = Text('Tab — настройки, Esc — выход', position=(0.85, 0.44),
                 origin=(1, 0), scale=0.9, color=color.white)
version_text = Text('v' + GAME_VERSION, position=(0.85, 0.48), origin=(1, 0),
                    scale=1, color=color.yellow)

fall_jumps = [0]
last_info = [0.0]

current_kind = ['grass']
selected = [0]

panel = Entity(parent=camera.ui, model='quad', color=color.rgba(0, 0, 0, 0.55),
               scale=(0.68, 0.095), position=(0, -0.45))
hand_label = Text('В руках: Трава', position=(0, -0.38), origin=(0, 0),
                  scale=1.1, color=color.white)

slot_x = []

def select_slot(i):
    selected[0] = i
    current_kind[0] = KINDS[i]
    hand_label.text = 'В руках: ' + NAMES[KINDS[i]]

for i, k in enumerate(KINDS):
    x = -0.24 + i * 0.12
    slot_x.append(x)
    Entity(parent=camera.ui, model='quad', color=color.rgba(1, 1, 1, 0.35),
           scale=(0.112, 0.075), position=(x, -0.45))
    btn = Button(parent=camera.ui, model='quad', color=BLOCK_COLORS[k],
                 scale=(0.104, 0.067), position=(x, -0.45),
                 highlight_color=BLOCK_COLORS[k], pressed_color=BLOCK_COLORS[k],
                 on_click=Func(select_slot, i))
    btn.is_hotbar = True
    Text(str(i + 1), parent=camera.ui, position=(x - 0.047, -0.473),
         scale=0.7, color=color.white)

sel_ring = Entity(parent=camera.ui, model='wireframe_cube',
                  color=color.rgb(1, 0, 0),
                  scale=(0.125, 0.085, 1), position=(slot_x[0], -0.45))

menu_root = Entity(parent=camera.ui, enabled=False)
menu_bg = Entity(parent=menu_root, model='quad',
                 color=color.rgba(0, 0, 0, 0.75), scale=(1.2, 1.2))
menu_title = Text('НАСТРОЙКИ', parent=menu_root, position=(0, 0.42),
                  origin=(0, 0), scale=2, color=color.white)
menu_hint = Text('Tab — закрыть меню', parent=menu_root, position=(0, -0.44),
                 origin=(0, 0), scale=0.9, color=color.rgba(1, 1, 1, 0.7))

menu_open = [False]

def apply_settings():
    player.mouse_sensitivity = Vec2(settings['mouse_sensitivity'],
                                    settings['mouse_sensitivity'])
    player.speed = settings['walk_speed']
    camera.fov = settings['fov']
    window.fps_counter.enabled = bool(settings['show_fps'])

def open_menu():
    menu_open[0] = True
    menu_root.enabled = True
    player.enabled = False
    mouse.locked = False
    mouse.visible = True

def close_menu():
    menu_open[0] = False
    menu_root.enabled = False
    save_settings()
    apply_settings()
    player.enabled = True
    mouse.locked = True
    mouse.visible = False

def change(key, delta, lo, hi, step, fmt):
    settings[key] = max(lo, min(hi, settings[key] + delta * step))
    apply_settings()
    save_settings()
    return fmt.format(settings[key])

row_y = [0.28, 0.16, 0.04, -0.08]
row_specs = [
    ('Чувствительность мыши', 'mouse_sensitivity', 5, 60, 5, '{:.0f}'),
    ('Скорость ходьбы', 'walk_speed', 2, 20, 1, '{:.0f}'),
    ('Поле зрения', 'fov', 60, 110, 5, '{:.0f}'),
    ('Счётчик FPS', 'show_fps', None, None, None, ''),
]

for i, (label, key, lo, hi, step, fmt) in enumerate(row_specs):
    y = row_y[i]
    Text(label, parent=menu_root, position=(-0.34, y), origin=(-0.5, 0),
         scale=1.1, color=color.white)
    if key == 'show_fps':
        st = ['вкл', 'выкл']
        value_lbl = Text(st[0 if settings[key] else 1],
                         parent=menu_root, position=(0, y), origin=(0, 0),
                         scale=1.1, color=color.yellow)
        def toggle_fps(k=key, lbl=value_lbl, states=st):
            settings[k] = not settings[k]
            apply_settings()
            save_settings()
            lbl.text = states[0 if settings[k] else 1]
        Button(parent=menu_root, text='вкл/выкл', scale=(0.16, 0.05),
               position=(0.32, y), color=color.rgba(0.2, 0.35, 0.2, 0.9),
               on_click=toggle_fps)
    else:
        value_lbl = Text(fmt.format(settings[key]), parent=menu_root,
                         position=(0, y), origin=(0, 0), scale=1.1,
                         color=color.yellow)
        def dec(k=key, l=lo, h=hi, s=step, f=fmt, lbl=value_lbl):
            lbl.text = change(k, -1, l, h, s, f)
        def inc(k=key, l=lo, h=hi, s=step, f=fmt, lbl=value_lbl):
            lbl.text = change(k, 1, l, h, s, f)
        Button(parent=menu_root, text='-', scale=(0.055, 0.05),
               position=(-0.12, y),
               color=color.rgba(0.25, 0.25, 0.28, 0.95), on_click=dec)
        Button(parent=menu_root, text='+', scale=(0.055, 0.05),
               position=(0.12, y),
               color=color.rgba(0.25, 0.25, 0.28, 0.95), on_click=inc)

Button(parent=menu_root, text='Продолжить', scale=(0.26, 0.06),
       position=(0, -0.22), color=color.rgba(0.16, 0.45, 0.2, 0.95),
       on_click=close_menu)
Button(parent=menu_root, text='Выйти из игры', scale=(0.26, 0.06),
       position=(0, -0.32), color=color.rgba(0.5, 0.2, 0.2, 0.95),
       on_click=application.quit)

def fps_now():
    return round(1 / time.dt) if time.dt > 0 else 0

def update():
    t = time.time() * 2.5
    r = (math.sin(t) + 1) / 2
    g = (math.sin(t + 2.094) + 1) / 2
    b = (math.sin(t + 4.188) + 1) / 2
    sel_ring.color = color.rgb(r, g, b)
    sel_ring.position = (slot_x[selected[0]], -0.45)

    if not menu_open[0]:
        if player.y < -5:
            player.position = spawn_pos
            fall_jumps[0] += 1
            print('Игрок провалился! Возвращаю на старт.')

        if time.time() - last_info[0] > 0.25:
            last_info[0] = time.time()
            drawn = sum(1 for e in world.values() if e.enabled)
            info_text.text = ('FPS: ' + str(fps_now()) +
                              '  |  Y: ' + str(round(player.y, 1)) +
                              '  |  Всего блоков: ' + str(len(world)) +
                              '  |  Отрисовано: ' + str(drawn) +
                              '  |  Возвратов: ' + str(fall_jumps[0]))

        hit_info = raycast(camera.world_position, camera.forward, distance=5,
                           ignore=(highlight, sel_ring))
        if hit_info.hit and hit_info.entity not in wall_entities:
            highlight.position = hit_info.entity.position
            highlight.enabled = True
        else:
            highlight.enabled = False

def over_hotbar():
    return (mouse.hovered_entity is not None and
            getattr(mouse.hovered_entity, 'is_hotbar', False))

def input(key):
    if key == 'escape':
        application.quit()
        return
    if key == 'tab':
        if menu_open[0]:
            close_menu()
        else:
            open_menu()
        return
    if menu_open[0]:
        return
    if key in KIND_KEYS:
        select_slot(KIND_KEYS[key])
    if key == 'scroll up':
        select_slot((selected[0] - 1) % len(KINDS))
    if key == 'scroll down':
        select_slot((selected[0] + 1) % len(KINDS))
    if key in ('right mouse down', 'b'):
        if over_hotbar():
            return
        hit_info = raycast(camera.world_position, camera.forward, distance=5,
                           ignore=(highlight, sel_ring))
        if hit_info.hit and hit_info.entity not in wall_entities:
            p = hit_info.entity.position + hit_info.normal
            key_pos = (int(round(p.x)), int(round(p.y)), int(round(p.z)))
            if key_pos not in world:
                make_block(key_pos, current_kind[0])
    if key == 'left mouse down':
        if over_hotbar():
            return
        hit_info = raycast(camera.world_position, camera.forward, distance=5,
                           ignore=(highlight, sel_ring))
        if hit_info.hit and hit_info.entity in world:
            destroy_block(hit_info.entity)

app.run()
'''

READ_ME = r"""Мини-BlockPy на Python — как запустить

Всё лежит в этой папке: игра (game.py) и виртуальное окружение (.venv).

Windows:
  1. Дважды кликни game.bat
  2. Жди, пока лаунчер сам поставит всё нужное (один раз)
  3. Играй!

Управление:
  WASD — ходьба, мышь — обзор, пробел — прыжок
  ЛКМ — сломать блок, ПКМ (или B) — поставить блок
  1-5, колесо мыши или клик по ячейке — выбор блока
  Tab — настройки (чувствительность, скорость, поле зрения, FPS)
  Esc — выход из игры

Настройки сохраняются в settings.json и не сбрасываются.

Если Python не установлен: скачай с python.org,
при установке отметь галочку "Add python.exe to PATH".
"""

GAME_BAT = r"""@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo Python не найден! Скачай с python.org и поставь, отметив галочку "Add to PATH".
    pause
    exit /b 1
)
python game.py
pause
"""


def find_desktop():
    home = os.path.expanduser('~')
    candidates = []
    onedrive = os.environ.get('OneDrive') or os.environ.get('ONEDRIVE')
    if onedrive:
        candidates.append(os.path.join(onedrive, 'Рабочий стол'))
        candidates.append(os.path.join(onedrive, 'Desktop'))
    if os.name == 'nt':
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r'Software\Microsoft\Windows\CurrentVersion'
                r'\Explorer\User Shell Folders')
            val, _ = winreg.QueryValueEx(key, 'Desktop')
            val = os.path.expandvars(val)
            if val not in candidates:
                candidates.insert(0, val)
            winreg.CloseKey(key)
        except Exception:
            pass
    candidates.append(os.path.join(home, 'Рабочий стол'))
    candidates.append(os.path.join(home, 'Desktop'))
    for c in candidates:
        if os.path.isdir(c):
            return c
    return home


def open_folder(path):
    if os.name == 'nt':
        os.startfile(path)
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', path])
    else:
        subprocess.Popen(['xdg-open', path])


def open_url(url):
    import webbrowser
    webbrowser.open(url)


def version_tuple(v):
    parts = []
    for chunk in str(v).strip().split('.'):
        digits = ''
        for ch in chunk:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)
    return tuple(parts) if parts else (0,)


def fetch_latest_version(timeout=6):
    try:
        req = Request(VERSION_URL, headers={'User-Agent': 'BlockPyLauncher/' + GAME_VERSION})
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode('utf-8', errors='ignore')
    except (URLError, HTTPError, OSError, ValueError):
        return None
    line = raw.replace('\ufeff', '').strip().splitlines()
    if not line:
        return None
    text = line[0].strip()
    cleaned = ''.join(ch for ch in text if ch.isdigit() or ch == '.')
    cleaned = cleaned.strip('.')
    return cleaned or None


def check_for_update(result_holder, done_event):
    latest = fetch_latest_version()
    result_holder['latest'] = latest
    done_event.set()


def install_and_run(base, q):
    try:
        import sys
        game_path = os.path.join(base, 'game.py')
        venv_dir = os.path.join(base, '.venv')
        marker = os.path.join(venv_dir, 'ursina_installed')
        is_win = os.name == 'nt'
        py_exe = os.path.join(venv_dir, 'Scripts', 'python.exe') if is_win \
            else os.path.join(venv_dir, 'bin', 'python')

        if not os.path.exists(venv_dir):
            q.put(('status', 'Создаю виртуальное окружение...'))
            venv.create(venv_dir, with_pip=True)
        if not os.path.exists(marker):
            q.put(('status', 'Устанавливаю ursina (минута-две)...'))
            subprocess.check_call([py_exe, '-m', 'pip', 'install', '--upgrade',
                                   'pip', 'wheel', 'setuptools'])
            subprocess.check_call([py_exe, '-m', 'pip', 'install', 'ursina'])
            open(marker, 'w').write('ok')
        q.put(('status', 'Записываю игру...'))
        with open(game_path, 'w', encoding='utf-8') as f:
            f.write(GAME_CODE)
        with open(os.path.join(base, 'README.txt'), 'w', encoding='utf-8') as f:
            f.write(READ_ME)
        with open(os.path.join(base, 'game.bat'), 'w', encoding='utf-8') as f:
            f.write(GAME_BAT)
        q.put(('ready', None))
        q.put(('status', 'Игра запущена! Окно откроется через пару секунд.'))
        subprocess.Popen([py_exe, game_path], cwd=base)
    except Exception as e:
        q.put(('error', str(e)))


def show_update_dialog(root, latest_version, on_continue):
    dialog = tk.Toplevel(root)
    dialog.title('Пора обновиться')
    dialog.configure(bg=BG)
    dialog.resizable(False, False)
    dialog.transient(root)
    dialog.grab_set()
    dialog.geometry('460x300')
    dialog.protocol('WM_DELETE_WINDOW', lambda: (dialog.destroy(), on_continue()))

    tk.Label(dialog, text='ПОРА ОБНОВИТЬСЯ', bg=BG, fg=YELLOW,
             font=('Segoe UI', 18, 'bold')).pack(pady=(22, 8))

    msg = ('Доступна новая версия BlockPy: {new}\n'
           'У вас установлена: {cur}\n\n'
           'Обновите лаунчер и игру, чтобы получить свежие исправления '
           'и новые возможности.').format(new=latest_version, cur=GAME_VERSION)

    tk.Label(dialog, text=msg, bg=BG, fg=FG, font=('Segoe UI', 10),
             justify='center', wraplength=400).pack(padx=20, pady=6)

    btns = tk.Frame(dialog, bg=BG)
    btns.pack(pady=16)

    def do_update():
        open_url(RELEASES_URL)
        dialog.destroy()
        on_continue()

    def do_cancel():
        dialog.destroy()
        on_continue()

    tk.Button(btns, text='Обновить', bg=ACCENT, fg='white',
              activebackground='#43a047', activeforeground='white',
              font=('Segoe UI', 11, 'bold'), relief='flat',
              cursor='hand2', width=14, height=1, command=do_update).pack(
        side='left', padx=8)

    tk.Button(btns, text='Отмена', bg=PANEL, fg=FG,
              activebackground='#3a3b40', activeforeground=FG,
              font=('Segoe UI', 11), relief='flat',
              cursor='hand2', width=14, height=1, command=do_cancel).pack(
        side='left', padx=8)

    dialog.update_idletasks()
    try:
        px = root.winfo_rootx() + (root.winfo_width() - dialog.winfo_width()) // 2
        py = root.winfo_rooty() + (root.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry('+%d+%d' % (max(px, 0), max(py, 0)))
    except Exception:
        pass


def main():
    base = os.path.join(find_desktop(), FOLDER_NAME)
    os.makedirs(base, exist_ok=True)

    q = queue.Queue()
    root = tk.Tk()
    root.title('Мини-BlockPy — лаунчер')
    root.geometry('540x620')
    root.configure(bg=BG)
    root.resizable(False, False)

    tk.Label(root, text='МИНИ-BlockPy', bg=BG, fg=FG,
             font=('Segoe UI', 22, 'bold')).pack(pady=(18, 2))
    tk.Label(root, text='Версия игры ' + GAME_VERSION, bg=BG, fg=MUTED,
             font=('Segoe UI', 10)).pack()

    status = tk.Label(root, text='Готов к запуску', bg=BG, fg=MUTED,
                      font=('Segoe UI', 10))
    status.pack(pady=(6, 10))

    def on_play():
        play_btn.config(state='disabled')
        threading.Thread(target=install_and_run, args=(base, q),
                         daemon=True).start()

    play_btn = tk.Button(root, text='ИГРАТЬ', bg=ACCENT, fg='white',
                         activebackground='#43a047', activeforeground='white',
                         font=('Segoe UI', 14, 'bold'), relief='flat',
                         cursor='hand2', width=18, height=2, command=on_play)
    play_btn.pack()

    tk.Button(root, text='Открыть папку игры', bg=PANEL, fg=FG,
              font=('Segoe UI', 10), relief='flat', cursor='hand2',
              command=lambda: open_folder(base)).pack(pady=8)

    news_frame = tk.Frame(root, bg=PANEL)
    news_frame.pack(fill='both', expand=True, padx=16, pady=(4, 14))

    tk.Label(news_frame, text='Новости обновлений', bg=PANEL, fg=FG,
             font=('Segoe UI', 12, 'bold')).pack(anchor='w', padx=12,
                                                 pady=(10, 4))

    body = tk.Frame(news_frame, bg=PANEL)
    body.pack(fill='both', expand=True, padx=12, pady=(0, 10))

    canvas = tk.Canvas(body, bg=PANEL, highlightthickness=0)
    sb = tk.Scrollbar(body, orient='vertical', command=canvas.yview)
    inner = tk.Frame(canvas, bg=PANEL)
    inner.bind('<Configure>',
               lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.create_window((0, 0), window=inner, anchor='nw')
    canvas.configure(yscrollcommand=sb.set)
    canvas.pack(side='left', fill='both', expand=True)
    sb.pack(side='right', fill='y')

    state_path = os.path.join(base, 'last_run_version')
    already_run = (os.path.exists(state_path) and
                   open(state_path, encoding='utf-8').read().strip()
                   == GAME_VERSION)

    for ver_num, items in NEWS:
        is_new = (ver_num == GAME_VERSION and not already_run)
        head_text = 'v' + ver_num + ('   НОВОЕ' if is_new else '')
        tk.Label(inner, text=head_text, bg=PANEL,
                 fg=YELLOW if is_new else ACCENT,
                 font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(8, 0))
        for it in items:
            tk.Label(inner, text='  •  ' + it, bg=PANEL, fg=FG,
                     font=('Segoe UI', 9), wraplength=440,
                     justify='left').pack(anchor='w')

    update_result = {}
    update_done = threading.Event()

    def run_update_check():
        check_for_update(update_result, update_done)

    threading.Thread(target=run_update_check, daemon=True).start()

    def after_update_check():
        latest = update_result.get('latest')
        if latest:
            try:
                if version_tuple(latest) > version_tuple(GAME_VERSION):
                    status.config(text='Доступна версия ' + latest)
                    show_update_dialog(root, latest, lambda: None)
            except Exception:
                pass

    def wait_update():
        if update_done.is_set():
            after_update_check()
        else:
            root.after(200, wait_update)

    root.after(300, wait_update)

    def poll():
        try:
            while True:
                kind, payload = q.get_nowait()
                if kind == 'status':
                    status.config(text=payload)
                elif kind == 'ready':
                    with open(state_path, 'w', encoding='utf-8') as f:
                        f.write(GAME_VERSION)
                elif kind == 'error':
                    messagebox.showerror('Ошибка', payload)
                    status.config(text='Ошибка установки')
                    play_btn.config(state='normal')
        except queue.Empty:
            pass
        root.after(120, poll)

    poll()
    root.mainloop()


if __name__ == '__main__':
    main()
