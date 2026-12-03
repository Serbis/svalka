#!/usr/bin/env python3

import sys
from pathlib import Path
from kikit.panelize import Panel, Origin
from pcbnewTransition import pcbnew
from pcbnewTransition.pcbnew import LoadBoard, VECTOR2I

# ---------- НАСТРОЙКИ ----------
BOARDS = {
    "board1": Path("../E73_Adapter/E73_Adapter.kicad_pcb"),
    "board2": Path("../nRF52833_HW/nRF52833_HW.kicad_pcb"),
    "board3": Path("../wch_buck_mp/wch_buck_mp.kicad_pcb"),
    "board4": Path("../esp32_constand/esp32_constand.kicad_pcb"),
}

QUANTITIES = {
    "board1": 1, "board2": 2, "board3": 1, "board4": 1
}

SPACING_MM     = 2.0     # Зазор между платами и рядами
MAX_WIDTH_MM   = 190.0   # Макс. ширина панели
MAX_HEIGHT_MM  = 160.0   # Макс. высота панели
OUTPUT_PANEL   = Path("panel_custom.kicad_pcb")

# ---------- ЗАГРУЗКА ----------
loaded = {}
for name, path in BOARDS.items():
    if not path.exists():
        print(f"ОШИБКА: файл {path} не найден"); sys.exit(1)
    loaded[name] = LoadBoard(str(path))

# ---------- ФОРМИРОВАНИЕ СПИСКА ПЛАТ ----------
items = []
for name, qty in QUANTITIES.items():
    bbox = loaded[name].GetBoardEdgesBoundingBox()
    w, h = pcbnew.ToMM(bbox.GetWidth()), pcbnew.ToMM(bbox.GetHeight())
    for _ in range(qty):
        items.append({"name": name, "path": str(BOARDS[name]), "w": w, "h": h})

# Сортировка по убыванию высоты — классический приём для shelf packing
items.sort(key=lambda it: -it["h"])

# ---------- ФУНКЦИЯ УКЛАДКИ ----------
def pack_shelves(items, max_width_mm):
    """Возвращает (rows, used_width_mm, used_height_mm)."""
    rows, cur_row, cur_w = [], [], 0.0
    for it in items:
        extra = SPACING_MM if cur_row else 0.0
        if cur_row and cur_w + extra + it["w"] > max_width_mm:
            rows.append(cur_row); cur_row, cur_w = [it], it["w"]
        else:
            cur_row.append(it); cur_w += extra + it["w"]
    if cur_row:
        rows.append(cur_row)

    total_h, max_w = 0.0, 0.0
    for i, row in enumerate(rows):
        row_h = max(it["h"] for it in row)
        row_w = sum(it["w"] for it in row) + SPACING_MM * (len(row) - 1)
        total_h += row_h + (SPACING_MM if i < len(rows) - 1 else 0.0)
        max_w = max(max_w, row_w)
    return rows, max_w, total_h

# ---------- ПОДБОР ОПТИМАЛЬНОЙ ШИРИНЫ ----------
best = None  # (ratio, chosen_width, rows, used_w, used_h)
candidate = 100.0
while candidate <= MAX_WIDTH_MM:
    rows, used_w, used_h = pack_shelves(items, candidate)
    if used_h <= MAX_HEIGHT_MM:
        ratio = max(used_w, used_h) / min(used_w, used_h)
        if best is None or ratio < best[0]:
            best = (ratio, candidate, rows, used_w, used_h)
    candidate += 2.0

if best is None:
    print(f"ОШИБКА: при зазоре {SPACING_MM} мм компоновка не вписывается в "
          f"{MAX_WIDTH_MM}x{MAX_HEIGHT_MM} мм. Уменьшите количество плат.")
    sys.exit(2)

_, chosen_width, rows, used_w, used_h = best
print(f"Выбрана ширина полки: {chosen_width:.0f} мм")
print(f"Итоговый размер панели: {used_w:.2f} x {used_h:.2f} мм  "
      f"(пропорция {used_w/used_h:.2f})")
print(f"Рядов: {len(rows)}")

# ---------- СОЗДАНИЕ ПАНЕЛИ ----------
panel = Panel(str(OUTPUT_PANEL))
first = loaded["board1"]
panel.inheritDesignSettings(first)
panel.inheritProperties(first)
panel.inheritTitleBlock(first)

# ---------- РАЗМЕЩЕНИЕ ----------
y = 0.0
for row in rows:
    row_h = max(it["h"] for it in row)
    x = 0.0
    for it in row:
        panel.appendBoard(
            it["path"],
            VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)),
            origin=Origin.TopLeft,
            inheritDrc=False,
        )
        print(f"  {it['name']:>8} @ ({x:7.2f}, {y:7.2f})  "
              f"{it['w']:5.1f} x {it['h']:5.1f} мм")
        x += it["w"] + SPACING_MM
    y += row_h + SPACING_MM

# ---------- СОХРАНЕНИЕ ----------
panel.save()
print(f"\nГотово: {OUTPUT_PANEL}")
