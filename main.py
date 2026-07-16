"""
Программа: добавляешь через "+" несколько отдельных текстов,
жмёшь "Скачать" — выбираешь папку, и в неё сохраняются квадратные
PNG-картинки: чёрный текст на белом фоне, с переносом по словам
(если текст не влезает по ширине — он продолжается на следующей строке).

Запуск:
    pip install pillow
    python text_to_image.py
"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageDraw, ImageFont

# ---------- настройки картинки ----------
IMAGE_SIZE = 1080      # сторона квадрата в пикселях
PADDING = 70           # отступы от краёв
MAX_FONT_SIZE = 400    # верхняя граница поиска (подбирается автоматически под текст)
MIN_FONT_SIZE = 18
LINE_SPACING = 12      # доп. расстояние между строками
SAFETY_MARGIN = 0.88   # запас по краям (чтобы влезла пара лишних букв, не впритык)


def find_font_path():
    """Пытаемся найти системный шрифт с поддержкой кириллицы."""
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:\\Windows\\Fonts\\arial.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


FONT_PATH = find_font_path()


def get_font(size):
    if FONT_PATH:
        try:
            return ImageFont.truetype(FONT_PATH, size)
        except Exception:
            pass
    try:
        return ImageFont.truetype("arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def wrap_text(draw, text, font, max_width):
    """Разбивает текст на строки так, чтобы каждая помещалась по ширине.
    Родные переносы строк (Enter) тоже сохраняются."""
    result_lines = []
    for paragraph in text.split("\n"):
        if paragraph.strip() == "":
            result_lines.append("")
            continue

        words = paragraph.split(" ")
        current_line = ""
        for word in words:
            candidate = (current_line + " " + word).strip()
            bbox = draw.textbbox((0, 0), candidate, font=font)
            width = bbox[2] - bbox[0]
            if width <= max_width or current_line == "":
                current_line = candidate
            else:
                result_lines.append(current_line)
                current_line = word
        result_lines.append(current_line)
    return result_lines


def render_text_image(text, out_path):
    """Создаёт квадратное изображение с текстом и сохраняет его."""
    img = Image.new("RGB", (IMAGE_SIZE, IMAGE_SIZE), "white")
    draw = ImageDraw.Draw(img)

    max_width = IMAGE_SIZE - PADDING * 2
    max_height = IMAGE_SIZE - PADDING * 2

    # при подборе размера используем зону чуть меньше реальной (запас по краям,
    # чтобы текст не был впритык и осталось место на пару лишних букв)
    fit_width = max_width * SAFETY_MARGIN
    fit_height = max_height * SAFETY_MARGIN

    def measure(font_size):
        font = get_font(font_size)
        lines = wrap_text(draw, text, font, fit_width)
        top, bottom = draw.textbbox((0, 0), "Ay", font=font)[1], draw.textbbox((0, 0), "Ay", font=font)[3]
        line_height = (bottom - top) + LINE_SPACING
        total_height = line_height * len(lines)
        max_line_width = 0
        for line in lines:
            if line:
                bbox = draw.textbbox((0, 0), line, font=font)
                max_line_width = max(max_line_width, bbox[2] - bbox[0])
        return font, lines, line_height, total_height, max_line_width

    # ищем максимальный размер шрифта, при котором текст ещё помещается
    # (и по ширине каждой строки, и по высоте всего блока)
    best = None
    for font_size in range(MAX_FONT_SIZE, MIN_FONT_SIZE - 1, -2):
        font, lines, line_height, total_height, max_line_width = measure(font_size)
        if total_height <= fit_height and max_line_width <= fit_width:
            best = (font, lines, line_height, total_height)
            break

    if best is None:
        # даже минимальный размер не помещается по высоте - берём минимальный
        # размер как есть, текст будет продолжаться ниже, а не обрезаться
        font, lines, line_height, total_height, _ = measure(MIN_FONT_SIZE)
    else:
        font, lines, line_height, total_height = best

    # если текст небольшой и помещается с запасом - центрируем по вертикали,
    # если текста много (он длиннее картинки) - начинаем сверху и продолжаем вниз
    total_height = line_height * len(lines)
    if total_height <= max_height:
        y = PADDING + (max_height - total_height) // 2
    else:
        y = PADDING

    for line in lines:
        if line:
            bbox = draw.textbbox((0, 0), line, font=font)
            line_width = bbox[2] - bbox[0]
        else:
            line_width = 0
        x = PADDING + (max_width - line_width) // 2
        draw.text((x, y), line, font=font, fill="black")
        y += line_height

    img.save(out_path, "PNG")


class App:
    def __init__(self, root):
        self.root = root
        root.title("Текст → квадратные картинки")
        root.geometry("640x520")
        root.minsize(480, 360)

        top_frame = tk.Frame(root)
        top_frame.pack(fill="x", pady=8, padx=8)

        tk.Button(top_frame, text="+ Добавить текст", command=self.add_text_box,
                  font=("Arial", 11)).pack(side="left")
        tk.Button(top_frame, text="Скачать", command=self.download,
                  font=("Arial", 11, "bold"), bg="#4CAF50", fg="white").pack(side="right")

        container = tk.Frame(root)
        container.pack(fill="both", expand=True, padx=8, pady=4)

        self.canvas = tk.Canvas(container, highlightthickness=0)
        self.scrollbar = tk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        self.scroll_frame = tk.Frame(self.canvas)

        self.scroll_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.scroll_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # прокрутка колесом мыши
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)       # Windows/Mac
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))  # Linux
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))   # Linux

        self.blocks = []  # список (frame, text_widget)
        self.add_text_box()

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def add_text_box(self):
        frame = tk.Frame(self.scroll_frame, bd=1, relief="solid", padx=6, pady=6)
        frame.pack(fill="x", padx=6, pady=6)

        header = tk.Frame(frame)
        header.pack(fill="x")

        label = tk.Label(header, text=f"Текст {len(self.blocks) + 1}", font=("Arial", 10, "bold"))
        label.pack(side="left")

        remove_btn = tk.Button(header, text="Удалить", fg="red",
                                command=lambda: self.remove_text_box(frame, text_widget))
        remove_btn.pack(side="right")

        text_widget = tk.Text(frame, height=5, width=60, wrap="word", font=("Arial", 11))
        text_widget.pack(fill="x", pady=(4, 0))

        self.blocks.append((frame, text_widget))
        self._renumber_labels()

    def remove_text_box(self, frame, text_widget):
        if len(self.blocks) <= 1:
            messagebox.showinfo("Инфо", "Должен остаться хотя бы один текст.")
            return
        self.blocks = [(f, t) for (f, t) in self.blocks if t != text_widget]
        frame.destroy()
        self._renumber_labels()

    def _renumber_labels(self):
        for i, (frame, _) in enumerate(self.blocks, start=1):
            header = frame.winfo_children()[0]
            label = header.winfo_children()[0]
            label.config(text=f"Текст {i}")

    def download(self):
        texts = []
        for _, tw in self.blocks:
            content = tw.get("1.0", "end-1c")
            if content.strip():
                texts.append(content)

        if not texts:
            messagebox.showwarning("Внимание", "Нет ни одного заполненного текста.")
            return

        folder = filedialog.askdirectory(title="Выберите папку для сохранения")
        if not folder:
            return

        try:
            saved = 0
            for i, text in enumerate(texts, start=1):
                out_path = os.path.join(folder, f"text_{i}.png")
                render_text_image(text, out_path)
                saved += 1
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить изображения:\n{e}")
            return

        messagebox.showinfo("Готово", f"Сохранено картинок: {saved}\nПапка: {folder}")


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()