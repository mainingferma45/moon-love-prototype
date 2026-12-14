# Техническое задание: Генерация каменного поздравления на поверхности Луны (Ячейка 1/1 000 000)

---

## 1. Контекст и границы задачи

Задача полностью изолирована от глобальной модели проекта и сведена к одной конкретной кадастровой ячейке поверхности Луны. Другой ИИ не требуется изучать код всего веб-приложения или сферические координаты: вся работа ведется исключительно в рамках предоставленных ассетов одной ячейки.

### Паспорт ячейки
* **Идентификатор сектора:** `SEC-LV-0000001` (Сектор Любви).
* **Селенографические координаты центра:** Широта `2.00° N`, Долгота `0.00° E` (экваториальная зона, центральный меридиан видимой стороны Луны).
* **Физический линейный размер ячейки:** $4.85 \times 10.92\text{ км}$ ($\Delta\text{lat} = 0.16^\circ$, $\Delta\text{lon} = 0.36^\circ$).
* **Базовое разрешение холста:** $2048 \times 1152\text{ px}$ (соотношение сторон 16:9).
* **Основной текст надписи:** `Я ТЕБЯ ЛЮБЛЮ` (дополнительные варианты: `АЛЕКСЕЙ & МАРИЯ`, `ДАНИЛ & КАТЯ`).

---

## 2. Структура файлов в директории `standalone_cell/`

Все исходные материалы, тестовые скрипты и просмотрщик находятся в папке `moon_love_prototype/standalone_cell/`:

1. `lunar_cell_surface.png` — эталонная поверхность лунного реголита данной ячейки (2048 × 1152 px, калиброванный минеральный реголит миссии Artemis 2).
2. `lunar_cell_surface_square.png` — квадратный вариант текстуры грунта (2048 × 2048 px) для генеративных нейросетей с форматом 1:1.
3. `benchmark_reference.png` — утвержденный эталон визуального стиля (шрифт, фактура камня, фаски, падение теней и впекание в грунт).
4. `current_extracted_monument.png` — текущий пример прозрачной декали надписи (RGBA, 2048 × 1152 px).
5. `render_congratulation.py` — автономный скрипт постобработки, дефринжинга, устранения ореолов и сборки композита.
6. `preview_cell.html` — автономный 3D-просмотрщик Three.js для мгновенной проверки результата в браузере.

---

## 3. Физические и оптические требования к результату

1. **Материал букв:**
   * Монолитный лунный базальт/анортозит.
   * Выветренная скальная фактура, микротрещины, фаски на сколах граней, следы микрометеоритной эрозии.
   * Цвет камня должен гармонировать с окружающим реголитом (нейтральный серо-пепельный базальт с легким теплым минеральным оттенком).
2. **Освещение и тени (лунный вакуум):**
   * Жесткий прямой солнечный свет под низким углом (высота солнца $20^\circ - 25^\circ$, азимут $135^\circ$, падение теней на северо-запад).
   * Полное отсутствие атмосферного рассеяния: тени абсолютно черные (`RGB = [0, 0, 0]`), контрастные, с минимальной полутенью.
   * На вертикальных теневых гранях букв допускается слабый рефлекс от окружающего освещенного реголита (альбедо Луны $\approx 0.12$).
3. **Контакт с грунтом:**
   * Каменные блоки букв должны быть заглублены в лунный реголит. Исключена любая иллюзия левитации или наложения «поверх» картинки.
   * У основания букв должна читаться насыпь лунной пыли, мелкие осколки камней и выбросы реголита.
4. **Формат сдачи результата (на выбор исполнителя):**
   * **Вариант А (Прозрачная декаль RGBA PNG):** Разрешение $2048 \times 1152\text{ px}$. Каменные буквы и их тени на 100% прозрачном фоне (`Alpha = 0` по всем внешним краям холста). Полное отсутствие белых или серых ореолов (дефринжинг).
   * **Вариант Б (Полный композит RGB PNG/JPG):** Разрешение $2048 \times 1152\text{ px}$. Каменная надпись, интегрированная непосредственно в текстуру `lunar_cell_surface.png` без смещения и изменения текстуры реголита по краям кадра.

---

## 4. Готовые промпты для передачи в ИИ

### 4.1. Промпт для диффузионных нейросетей (Midjourney v6)

Использовать `benchmark_reference.png` и `lunar_cell_surface.png` в качестве image-prompts:

```text
https://s.mj.run/benchmark_reference.png https://s.mj.run/lunar_cell_surface.png Giant monumental 3D carved lunar stone monolith letters spelling "Я ТЕБЯ ЛЮБЛЮ" chiseled out of dark gray lunar basalt rock, permanently embedded into the authentic powdery lunar regolith surface of Moon. Harsh direct low-angle directional sunlight from the right, creating long dramatic pitch-black vacuum cast shadows with sharp silhouette onto the cratered moon dust. Realistic micro-craters, fractures and weathered stone bevels on each Cyrillic glyph. Apollo 17 lunar landing surface photography, 8k Hasselblad medium format detail, macro aerial perspective, zero atmospheric haze, authentic moon landscape --ar 16:9 --style raw --v 6.0 --iw 2.0 --s 250
```

### 4.2. Промпт для FLUX.1 [dev] / Stable Diffusion XL Inpainting

* **Base Image:** `lunar_cell_surface.png`
* **Mask:** Прямоугольная область по центру холста (координаты X: $200..1848$, Y: $250..950$).
* **Prompt:**
```text
Massive monolithic chiseled stone block letters spelling "Я ТЕБЯ ЛЮБЛЮ" carved from ancient porous lunar basalt, grounded deep into the powdery gray lunar regolith floor, sharp chipped edges, mineral micro-fractures, harsh raking sunlight from east at 22 degree altitude, stark deep black cast shadows on dusty cratered lunar ground, authentic Apollo lunar surface macro photograph, extreme detail, photorealistic, no floating, physically embedded into moon soil
```
* **Negative Prompt:**
```text
levitating letters, smooth plastic, neon, glowing edges, soft indoor lighting, white background, blurry, low resolution, atmospheric fog, blue sky, fake 3d render, distorted text, wrong letters
```
* **Denoising strength:** `0.68 - 0.75`

### 4.3. Промпт для текстовых LLM (Claude 3.5 Sonnet / GPT-4o / Python-разработка)

```text
Задача: Создать автономный генератор фотореалистичной каменной 3D-надписи на лунной поверхности для одной ячейки (SEC-LV-0000001, 2048x1152).
Исходные файлы:
- lunar_cell_surface.png (текстура лунного грунта)
- benchmark_reference.png (визуальный эталон шрифта и камня)

Требования:
1. Сгенерировать или вырезать монолитные буквы текста "Я ТЕБЯ ЛЮБЛЮ" из лунного камня с фасками, микрорельефом и жесткими тенями.
2. Реализовать скрипт (Python OpenCV/PIL или Three.js/WebGL шейдер), который:
   - Формирует корректную маску альфа-канала с полным дефринжингом (RGB пикселей тени строго [0,0,0], альфа плавно затухает к 0).
   - Исключает прямоугольные швы и обрезку по краям 2048x1152.
   - Заглубляет буквы в реголит с добавлением контактной окклюзии у основания блоков.
3. Проверить результат через preview_cell.html и предоставить итоговый файл.
```

---

## 5. Регламент проверки и интеграции

1. Для проверки сгенерированного файла запустить локальный сервер в папке проекта:
   ```bash
   cd c:\Projects\MyProject\moon_love_prototype
   python -m http.server 8080
   ```
2. Открыть в браузере: `http://localhost:8080/standalone_cell/preview_cell.html`.
3. Нажать кнопку **«Загрузить декаль»** и выбрать созданный файл. Проверить отсутствие левитации, резких квадратных срезов и корректность направления теней при вращении камеры.
4. При использовании скрипта сборки выполнить:
   ```bash
   python standalone_cell/render_congratulation.py <путь_к_новому_изображению>
   ```
   Скрипт автоматически проверит краевые пиксели альфа-канала и сгенерирует композит `output_cell_composite.png`.
5. После утверждения файла достаточно скопировать полученный PNG в корень прототипа с именем `assembled_ya_tebya_lyublyu.png` (или для соответствующего участка `assembled_alexey_maria.png`). Основное приложение автоматически подхватит его без изменения структуры кода.
