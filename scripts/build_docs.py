"""Compile Russian 12-slide presentation PDF and Defense Cheat Sheet PDF via headless Chrome."""

from __future__ import annotations

import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = PROJECT_ROOT / "docs"
FIG_DIR = PROJECT_ROOT / "results" / "figures"
SCRATCH_DIR = PROJECT_ROOT / "results" / "_html_build"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


def _file_uri(p: Path) -> str:
    return p.resolve().as_uri()


def build_presentation_html() -> Path:
    f1 = _file_uri(FIG_DIR / "fig1_wiping_forces_and_tracking.png")
    f2 = _file_uri(FIG_DIR / "fig2_hookes_law_check.png")
    f3 = _file_uri(FIG_DIR / "fig3_vic_stability_kronander_billard.png")
    f4 = _file_uri(FIG_DIR / "fig4_nullspace_dynamic_consistency.png")
    f5 = _file_uri(FIG_DIR / "fig5_scene_overview_strip.png")

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<title>FORC Track 1 — Презентация курсового проекта</title>
<style>
  @page {{
    size: 297mm 167mm;
    margin: 0;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0;
    font-family: "Segoe UI", "DejaVu Sans", Arial, sans-serif;
    color: #1A2332;
    background: #FFFFFF;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .slide {{
    width: 297mm;
    height: 167mm;
    padding: 11mm 14mm 10mm 14mm;
    position: relative;
    page-break-after: always;
    break-after: page;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .slide:last-child {{ page-break-after: auto; break-after: auto; }}
  .title-slide {{
    background: linear-gradient(135deg, #0F2342 0%, #1C3D6E 60%, #27588E 100%);
    color: #FFFFFF;
    justify-content: center;
    padding: 18mm 20mm;
  }}
  .title-slide .tag {{
    display: inline-block;
    background: rgba(255,255,255,0.16);
    border: 1px solid rgba(255,255,255,0.35);
    padding: 4px 12px;
    border-radius: 16px;
    font-size: 11pt;
    letter-spacing: 0.4px;
    margin-bottom: 14px;
  }}
  .title-slide h1 {{
    font-size: 25pt;
    line-height: 1.18;
    margin: 0 0 14px 0;
    font-weight: 700;
  }}
  .title-slide .subtitle {{
    font-size: 13pt;
    line-height: 1.4;
    color: #D8E6F7;
    max-width: 88%;
    margin-bottom: 24px;
  }}
  .title-meta {{
    display: flex;
    gap: 28px;
    font-size: 10.5pt;
    color: #C8DCF2;
    border-top: 1px solid rgba(255,255,255,0.25);
    padding-top: 14px;
  }}
  .slide-header {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    border-bottom: 2px solid #1C3D6E;
    padding-bottom: 5px;
    margin-bottom: 10px;
  }}
  .slide-header h2 {{
    font-size: 17pt;
    margin: 0;
    color: #0F2342;
    font-weight: 700;
  }}
  .slide-num {{
    font-size: 10pt;
    color: #5A6B82;
    font-weight: 600;
  }}
  .content {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
  }}
  .two-col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
    align-items: start;
  }}
  .col-60-40 {{
    display: grid;
    grid-template-columns: 1.35fr 1fr;
    gap: 14px;
    align-items: start;
  }}
  .col-40-60 {{
    display: grid;
    grid-template-columns: 0.85fr 1.45fr;
    gap: 14px;
    align-items: center;
  }}
  .card {{
    background: #F6F8FB;
    border: 1px solid #D9E2EC;
    border-radius: 8px;
    padding: 10px 13px;
    margin-bottom: 8px;
  }}
  .card.accent-red {{
    background: #FFF5F5;
    border-color: #F3B8B8;
  }}
  .card.accent-green {{
    background: #F2FBF4;
    border-color: #B4E2BE;
  }}
  .card.accent-blue {{
    background: #F0F6FD;
    border-color: #B8D4F4;
  }}
  .card h3 {{
    font-size: 11.5pt;
    margin: 0 0 6px 0;
    color: #0F2342;
  }}
  ul {{
    margin: 0;
    padding-left: 17px;
    font-size: 10.3pt;
    line-height: 1.38;
  }}
  li {{ margin-bottom: 4px; }}
  p {{ margin: 0 0 6px 0; font-size: 10.3pt; line-height: 1.38; }}
  .eq-box {{
    background: #FFFFFF;
    border-left: 3.5px solid #1C3D6E;
    padding: 6px 10px;
    margin: 6px 0;
    font-family: "Cambria Math", "Times New Roman", serif;
    font-size: 11pt;
    color: #0F2342;
  }}
  .code-tag {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 9pt;
    background: #E8EEF5;
    padding: 1px 5px;
    border-radius: 4px;
    color: #16325C;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 9.2pt;
    margin-top: 4px;
  }}
  th {{
    background: #1C3D6E;
    color: #FFFFFF;
    padding: 5px 7px;
    text-align: left;
    font-weight: 600;
  }}
  td {{
    padding: 4.5px 7px;
    border-bottom: 1px solid #DCE4EE;
  }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  .bad {{ color: #B91C1C; font-weight: 700; }}
  .good {{ color: #15803D; font-weight: 700; }}
  .fig-wrap {{
    text-align: center;
    margin: 2px 0;
  }}
  .fig-wrap img {{
    max-width: 100%;
    border: 1px solid #DCE4EE;
    border-radius: 6px;
  }}
  .slide-footer {{
    position: absolute;
    bottom: 4.5mm;
    left: 14mm;
    right: 14mm;
    display: flex;
    justify-content: space-between;
    font-size: 8.2pt;
    color: #6B7B90;
    border-top: 0.7px solid #DCE4EE;
    padding-top: 3px;
  }}
  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-top: 6px;
  }}
  .kpi {{
    background: #F6F8FB;
    border: 1px solid #D9E2EC;
    border-top: 3px solid #1C3D6E;
    border-radius: 6px;
    padding: 7px 9px;
    text-align: center;
  }}
  .kpi .val {{ font-size: 14pt; font-weight: 700; color: #0F2342; }}
  .kpi .lbl {{ font-size: 8.3pt; color: #52657D; margin-top: 2px; }}
</style>
</head>
<body>

<!-- SLIDE 1: TITLE -->
<section class="slide title-slide">
  <div class="tag">FORC — Курсовой проект · Трек 1: Движение манипулятора и контактное взаимодействие</div>
  <h1>Точный трекинг против безопасного контакта:<br>OSC, импедансное, гибридное и устойчивое переменное импедансное управление UR5e</h1>
  <div class="subtitle">
    Сравнительное исследование классических и современных методов управления взаимодействием манипулятора в MuJoCo (500 Гц, CPU): протирание поверхности при ошибках модели, неустойчивость переменного импеданса (Kronander &amp; Billard, 2016) и динамическая согласованность в нуль-пространстве (Khatib, 1987).
  </div>
  <div class="title-meta">
    <div><b>Симулятор:</b> MuJoCo 4.1 (CPU, 500 Гц)</div>
    <div><b>Робот:</b> Universal Robots UR5e (6 DoF, моментное управление)</div>
    <div><b>Литература:</b> 5 базовых + 5 доп. статей (1980–2020)</div>
  </div>
</section>

<!-- SLIDE 2: PROBLEM & ASSUMPTIONS -->
<section class="slide">
  <div class="slide-header">
    <h2>1. Постановка задачи и допущения модели</h2>
    <span class="slide-num">2 / 12</span>
  </div>
  <div class="content two-col">
    <div>
      <div class="card accent-blue">
        <h3>Центральные исследовательские вопросы</h3>
        <ul>
          <li><b>Вопрос из каталога:</b> когда точный трекинг в свободном пространстве помогает при контакте, а когда делает взаимодействие небезопасным?</li>
          <li><b>Устойчивость переменного импеданса:</b> почему онлайн-адаптация жёсткости <i>K(t)</i> способна накачивать энергию и разрушать систему, и как это гарантированно предотвратить?</li>
          <li><b>Избыточность:</b> зачем нужна динамическая согласованность Хатиба при управлении позой в нуль-пространстве?</li>
        </ul>
      </div>
      <div class="card">
        <h3>Сценарий и метрики оценки</h3>
        <ul>
          <li>4-фазный цикл: <b>волна в воздухе → посадка → протирание стола (10 Н) → отрыв</b>.</li>
          <li>3 геометрии стола: номинальный (<i>z</i> = 0.200 м), сдвинутый <b>+15 мм</b> (ошибка калибровки), наклонённый на <b>5°</b> (±8 мм вдоль хода).</li>
          <li>Метрики: точность в воздухе (RMSE), ошибка в плоскости <i>xy</i>, пиковая и средняя сила <i>F<sub>z</sub></i>, непрерывность контакта, энергия и устойчивость.</li>
        </ul>
      </div>
    </div>
    <div>
      <div class="card">
        <h3>Физическая модель и допущения</h3>
        <ul>
          <li><b>Модель UR5e:</b> официальные массы, тензоры инерции, лимиты моментов (±150 Н·м база, ±28 Н·м запястье) из MuJoCo Menagerie.</li>
          <li><b>Прямое моментное управление (500 Гц):</b> известны точные <i>M(q)</i>, <i>h(q, q̇)</i> и геометрический якобиан <i>J(q)</i>.</li>
          <li><b>Сенсор силы (F/T):</b> 3-осевой датчик на фланце запястья с компенсацией веса инструмента (0.25 кг).</li>
          <li><b>Податливая контактная накладка:</b> сферический наконечник Ø40 мм, трение μ = 0.12, плавный контакт MuJoCo (<span class="code-tag">solref="0.025 1.0"</span>, <span class="code-tag">solimp="0.01 0.95 0.003"</span>).</li>
          <li><b>Без тяжёлого обучения:</b> детерминированные физические законы управления на CPU — прозрачная связь «формула ↔ строка кода».</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Постановка задачи и допущения</span></div>
</section>

<!-- SLIDE 3: LITERATURE -->
<section class="slide">
  <div class="slide-header">
    <h2>2. Обзор литературы: 5 статей каталога + 5 дополнительных работ</h2>
    <span class="slide-num">3 / 12</span>
  </div>
  <div class="content">
    <table>
      <thead>
        <tr>
          <th style="width:23%">Работа</th>
          <th style="width:14%">Источник</th>
          <th style="width:36%">Ключевой механизм и допущения</th>
          <th style="width:27%">Роль в нашем проекте</th>
        </tr>
      </thead>
      <tbody>
        <tr><td><b>Luh, Walker &amp; Paul (1980)</b></td><td>Каталог</td><td>Resolved-acceleration control: обратная динамика по ускорениям</td><td>База контроллера <b>Stiff OSC</b></td></tr>
        <tr><td><b>Raibert &amp; Craig (1981)</b></td><td>Доп. #1</td><td>Гибридное сило-позиционное управление, матрица выбора <i>S</i></td><td>База <b>Hybrid Pos/Force</b> (Эксп. 1)</td></tr>
        <tr><td><b>Hogan (1985)</b></td><td>Каталог</td><td>Импедансное управление: виртуальная пружина-демпфер <i>K<sub>p</sub>, K<sub>d</sub></i></td><td>База <b>Fixed Impedance</b> (Эксп. 1, 2)</td></tr>
        <tr><td><b>Khatib (1987)</b></td><td>Каталог</td><td>Операционное пространство Λ(<i>q</i>), проекция в нуль-пространство <i>N<sup>T</sup></i></td><td>Ядро всех контроллеров + Эксп. 4</td></tr>
        <tr><td><b>Nakanishi et al. (2008)</b></td><td>Доп. #2</td><td>Сравнение вариантов OSC и проекторов в нуль-пространство (IJRR)</td><td>Анализ развязки и ошибок модели</td></tr>
        <tr><td><b>Ott, Mukherjee &amp; Nakamura (2010)</b></td><td>Доп. #3</td><td>Дуальность импеданса и адмиттанса на мягких и жёстких средах</td><td>Обсуждение переноса на реальный UR5e</td></tr>
        <tr><td><b>Kronander &amp; Billard (2016)</b></td><td>Доп. #4</td><td>Теорема устойчивости переменного импеданса: <i>K̇ ≤ 2αK</i> и Energy Tank</td><td>Ядро <b>Эксп. 3</b> (отказ + стабилизация)</td></tr>
        <tr><td><b>Martín-Martín et al. (2019, VICES)</b></td><td>Доп. #5</td><td>Переменный декартов импеданс в MuJoCo на задаче <i>Surface Wiping</i></td><td>Постановка задачи и выбор пространства</td></tr>
        <tr><td><b>Bogdanovic et al. (2020)</b></td><td>Каталог</td><td>Адаптивная жёсткость: высокая в воздухе, низкая в контакте</td><td>Стратегия модуляции <i>K<sub>z</sub>(t)</i> в Эксп. 1</td></tr>
        <tr><td><b>Cheng et al. (2018/2021, RMPflow)</b></td><td>Каталог</td><td>Реактивная композиция политик через римановы метрики</td><td>Сравнительный контекст (альтернатива OSC)</td></tr>
      </tbody>
    </table>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Связь классической и современной литературы</span></div>
</section>

<!-- SLIDE 4: MATH PART 1 -->
<section class="slide">
  <div class="slide-header">
    <h2>3. Методы (ч. 1): Операционное пространство, импеданс и гибридный регулятор</h2>
    <span class="slide-num">4 / 12</span>
  </div>
  <div class="content two-col">
    <div>
      <div class="card">
        <h3>Динамика манипулятора и инерция задачи (Khatib, 1987)</h3>
        <div class="eq-box">M(q) q̈ + h(q, q̇) = τ + J(q)<sup>T</sup> F<sub>ext</sub></div>
        <div class="eq-box">Λ(q) = (J M<sup>−1</sup> J<sup>T</sup> + εI)<sup>−1</sup>, &nbsp; J̄ = M<sup>−1</sup> J<sup>T</sup> Λ, &nbsp; N<sup>T</sup> = I − J<sup>T</sup> J̄<sup>T</sup></div>
        <p>Динамически согласованный проектор <i>N<sup>T</sup></i> гарантирует <b>J M<sup>−1</sup> N<sup>T</sup> = 0</b>: моменты вторичной задачи не создают ускорения рабочего органа.</p>
      </div>
      <div class="card">
        <h3>1. Жёсткий OSC (Luh 1980 / Khatib 1987)</h3>
        <div class="eq-box">τ = J<sup>T</sup> Λ(q) [ a<sub>des</sub> + K<sub>p</sub> e<sub>x</sub> + K<sub>d</sub> (v<sub>des</sub> − ẋ) ] + h(q, q̇)</div>
        <p>Высокая эквивалентная жёсткость (~4500 Н/м) → точность &lt; 0.1 мм в воздухе, но опасный рост силы при сдвиге поверхности.</p>
      </div>
    </div>
    <div>
      <div class="card accent-blue">
        <h3>2. Декартов импеданс (Hogan, 1985)</h3>
        <div class="eq-box">F<sub>imp</sub> = K<sub>p</sub> e<sub>x</sub> + K<sub>d</sub>(q) (v<sub>des</sub> − ẋ) − F<sub>ff</sub>, &nbsp; τ = J<sup>T</sup> F<sub>imp</sub> + h</div>
        <p>Анизотропная жёсткость: жёстко по <i>x, y</i> (800 Н/м) и мягко по нормали <i>z</i> (250 Н/м); демпфирование согласовано с Λ<sub>ii</sub>(<i>q</i>). В статике точно выполняется закон Гука <b>F<sub>z</sub> = K<sub>p,z</sub> Δz</b>.</p>
      </div>
      <div class="card accent-green">
        <h3>3. Гибридное управление (Raibert &amp; Craig, 1981)</h3>
        <div class="eq-box">S = diag(1, 1, 0, 1, 1, 1), &nbsp;&nbsp; S̄ = I − S = diag(0, 0, 1, 0, 0, 0)</div>
        <div class="eq-box">F<sub>cmd</sub> = S · F<sub>motion</sub> + S̄ · [ −(F<sub>d</sub> + K<sub>fp</sub> e<sub>f</sub> + K<sub>fi</sub> ∫e<sub>f</sub> dt) − K<sub>fv</sub> ż ]</div>
        <p>По <i>x, y</i> и ориентации держит траекторию, а по оси <i>z</i> — целевую силу <i>F<sub>d</sub></i> = 10 Н по показаниям F/T-датчика, даже на наклонном столе.</p>
      </div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Классические законы управления</span></div>
</section>

<!-- SLIDE 5: MATH PART 2 (KRONANDER & BILLARD) -->
<section class="slide">
  <div class="slide-header">
    <h2>4. Методы (ч. 2): Переменный импеданс и устойчивость (Kronander &amp; Billard, 2016)</h2>
    <span class="slide-num">5 / 12</span>
  </div>
  <div class="content two-col">
    <div>
      <div class="card accent-red">
        <h3>Почему «наивный» переменный импеданс неустойчив?</h3>
        <p>Для оси <i>z</i> с эффективной массой <i>m</i> = Λ<sub>zz</sub>(<i>q</i>) и переменной жёсткостью <i>K(t)</i>:</p>
        <div class="eq-box">m ë + D ė + K(t) e = 0, &nbsp;&nbsp; H = ½ m ė² + ½ K(t) e²</div>
        <div class="eq-box">Ḣ = −D ė² + <span style="color:#B91C1C; font-weight:700">½ K̇(t) e²</span></div>
        <ul>
          <li>Снижение жёсткости (<i>K̇</i> &lt; 0) безопасно — оно <b>уносит</b> энергию.</li>
          <li>Быстрый <b>рост жёсткости (<i>K̇</i> &gt; 0) при <i>e</i> ≠ 0</b> вкачивает энергию: если ½<i>K̇e²</i> &gt; <i>Dė²</i>, колебания раскачиваются!</li>
        </ul>
      </div>
      <div class="card">
        <h3>Мотивация для контакта (Bogdanovic 2020 / VICES)</h3>
        <p>В воздухе нужна высокая <i>K<sub>z</sub></i> = 1400 Н/м (точность), в контакте — мягкая <i>K<sub>z</sub></i> = 250 Н/м (безопасность), а при отрыве или адаптации рост <i>K<sub>z</sub></i> обязан быть защищён от накачки энергии.</p>
      </div>
    </div>
    <div>
      <div class="card accent-blue">
        <h3>Решение A: Ограничение по Ляпунову (Теорема 1)</h3>
        <p>Модифицированная функция Ляпунова с параметром 0 &lt; α &lt; <i>D/m</i>:</p>
        <div class="eq-box">V<sub>α</sub> = ½ m (ė + αe)² + ½ (K + αD − α²m) e²</div>
        <div class="eq-box">V̇<sub>α</sub> = −(D − αm) ė² + (½ K̇ + ½ αḊ − αK) e² ≤ 0</div>
        <p><b>Достаточное условие экспоненциальной устойчивости:</b></p>
        <div class="eq-box"><b>K̇(t) + α Ḋ(t) ≤ 2 α K(t)</b> &nbsp; (при D = const: <b>K̇ ≤ 2αK</b>)</div>
      </div>
      <div class="card accent-green">
        <h3>Решение B: Пассивный Energy Tank</h3>
        <div class="eq-box">dE<sub>tank</sub> = D ė² dt − ½ ΔK · e², &nbsp;&nbsp; E<sub>tank</sub> ∈ [E<sub>min</sub>, E<sub>max</sub>]</div>
        <p>Демпфер пополняет «бак энергии», а рост жёсткости расходует его. При <i>E<sub>tank</sub></i> → <i>E<sub>min</sub></i> рост Δ<i>K</i> ограничивается → строгая пассивность <i>H + E<sub>tank</sub></i>.</p>
      </div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Теория устойчивости переменного импеданса</span></div>
</section>

<!-- SLIDE 6: IMPLEMENTATION -->
<section class="slide">
  <div class="slide-header">
    <h2>5. Реализация в MuJoCo (UR5e, 500 Гц, CPU) и связь с кодом</h2>
    <span class="slide-num">6 / 12</span>
  </div>
  <div class="content">
    <div class="fig-wrap">
      <img src="{f5}" style="max-height: 70mm;">
    </div>
    <div class="two-col" style="margin-top: 6px;">
      <div class="card">
        <h3>Модули проекта (<span class="code-tag">forc_ur5e_interaction/</span>)</h3>
        <ul>
          <li><span class="code-tag">models/ur5e_wiping_scene.xml</span> — моментный UR5e + наконечник + F/T-датчик + стол.</li>
          <li><span class="code-tag">src/kinematics.py</span> — SO(3)-лог ошибки ориентации, Λ(<i>q</i>), проекторы <i>N</i><sub>dyn</sub><sup>T</sup> и <i>N</i><sub>kin</sub><sup>T</sup>.</li>
          <li><span class="code-tag">src/controllers.py</span> — все 5 контроллеров (StiffOSC, Impedance, Hybrid, VIC×3, NullSpace).</li>
          <li><span class="code-tag">scripts/run_experiments.py</span> — 4 эксперимента (~19 с на CPU) + <span class="code-tag">metrics.json</span>.</li>
        </ul>
      </div>
      <div class="card accent-blue">
        <h3>Ключевые инженерные детали</h3>
        <ul>
          <li><b>Совместимость MuJoCo 3/4:</b> универсальный вызов матрицы масс <span class="code-tag">mj_fullM</span>.</li>
          <li><b>Компенсация гравитации датчика:</b> <span class="code-tag">F_ext = [0,0,m_tool·g] − R_ft·F_sensor</span>.</li>
          <li><b>Устранение дребезга контакта:</b> переход от жёсткого <span class="code-tag">d0=0.9</span> к плавному <span class="code-tag">solimp="0.01 0.95 0.003"</span> поднял непрерывность контакта с 70% до <b>100.0%</b>.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Архитектура прототипа реализации</span></div>
</section>

<!-- SLIDE 7: EXP 1 -->
<section class="slide">
  <div class="slide-header">
    <h2>6. Эксперимент 1: Протирание поверхности и отказ жёсткого OSC</h2>
    <span class="slide-num">7 / 12</span>
  </div>
  <div class="content">
    <div class="fig-wrap">
      <img src="{f1}" style="max-height: 105mm;">
    </div>
    <div class="kpi-row">
      <div class="kpi"><div class="val bad">63.8 Н (6.4×)</div><div class="lbl">Пик силы Stiff OSC при сдвиге +15 мм (ошибка xy выросла в 27×)</div></div>
      <div class="kpi"><div class="val bad">49.0%</div><div class="lbl">Контакт Stiff OSC на наклоне 5° (теряет поверхность на спуске)</div></div>
      <div class="kpi"><div class="val good">10.03 ± 0.33 Н</div><div class="lbl">Сила Hybrid Pos/Force на сдвиге +15 мм и 10.10 Н на наклоне</div></div>
      <div class="kpi"><div class="val good">3.5× точнее</div><div class="lbl">Stable VIC в воздухе (1.46 vs 5.14 мм) при той же безопасности (14.1 Н)</div></div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>См. также GIF: results/videos/exp1_shifted_stiff_vs_hybrid.gif</span></div>
</section>

<!-- SLIDE 8: EXP 2 -->
<section class="slide">
  <div class="slide-header">
    <h2>7. Эксперимент 2: Численная проверка закона Гука и F/T-датчика</h2>
    <span class="slide-num">8 / 12</span>
  </div>
  <div class="content">
    <div class="fig-wrap">
      <img src="{f2}" style="max-height: 78mm;">
    </div>
    <div class="two-col" style="margin-top: 6px;">
      <div class="card accent-green">
        <h3>Подтверждение линейности импеданса</h3>
        <ul>
          <li>Проверено 15 установившихся точек: <i>K<sub>p,z</sub></i> ∈ {{100, 250, 500}} Н/м, Δ<i>z</i> ∈ [5, 25] мм.</li>
          <li>Измеренный наклон: <b>100.00 / 250.00 / 500.00 Н/м</b> (погрешность <b>&lt; 0.005%</b>, <i>R²</i> = 1.000000).</li>
          <li>Подтверждает отсутствие ошибок в якобиане <i>J<sup>T</sup></i>, знаках и компенсации гравитации <i>h(q, q̇)</i>.</li>
        </ul>
      </div>
      <div class="card accent-blue">
        <h3>Валидация датчика силы на запястье</h3>
        <ul>
          <li>После компенсации веса инструмента (0.25 кг) показания F/T-датчика совпадают с эталонным <span class="code-tag">mj_contactForce</span> с ошибкой <b>&lt; 0.0001 Н</b> в статике и <b>0.002 Н</b> при протирании.</li>
          <li>Позволяет честно замкнуть контур <b>Hybrid Pos/Force</b> по реальному сенсору, а не по «читерским» контактам симулятора.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Численная верификация реализации</span></div>
</section>

<!-- SLIDE 9: EXP 3 -->
<section class="slide">
  <div class="slide-header">
    <h2>8. Эксперимент 3: Неустойчивость переменного импеданса и стабилизация</h2>
    <span class="slide-num">9 / 12</span>
  </div>
  <div class="content">
    <div class="fig-wrap">
      <img src="{f3}" style="max-height: 105mm;">
    </div>
    <div class="kpi-row">
      <div class="kpi"><div class="val bad">455.1 мм (11.4×)</div><div class="lbl">Наивный VIC: накачка энергии, H<sub>mech</sub> = 124.7 Дж (дефицит −426 Дж)</div></div>
      <div class="kpi"><div class="val good">0.00 мм</div><div class="lbl">Kronander–Billard Lyapunov VIC: V<sub>α</sub> монотонно убывает на 10<sup>8</sup></div></div>
      <div class="kpi"><div class="val good">0.00 мм</div><div class="lbl">Energy-Tank VIC: E<sub>tank</sub> ≥ E<sub>min</sub> = 0.002 Дж, строгая пассивность</div></div>
      <div class="kpi"><div class="val">D<sub>z</sub> = 16 Н·с/м</div><div class="lbl">Одинаковое демпфирование для всех (фиксированный K стабилен)</div></div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>См. также GIF: results/videos/exp3_naive_vs_lyapunov_vic.gif</span></div>
</section>

<!-- SLIDE 10: EXP 4 -->
<section class="slide">
  <div class="slide-header">
    <h2>9. Эксперимент 4: Проекция в нуль-пространство (Khatib, 1987)</h2>
    <span class="slide-num">10 / 12</span>
  </div>
  <div class="content">
    <div class="fig-wrap">
      <img src="{f4}" style="max-height: 82mm;">
    </div>
    <div class="col-60-40" style="margin-top: 8px;">
      <table>
        <thead>
          <tr><th>Режим проекции в нуль-пространство</th><th>RMSE круга [мм]</th><th>Утечка уск. [м/с²]</th><th>‖J<sub>p</sub>M<sup>−1</sup>N<sup>T</sup>‖</th><th>Ошибка позы [рад]</th></tr>
        </thead>
        <tbody>
          <tr><td>Без управления позой (<i>N<sup>T</sup></i> = 0)</td><td>0.64</td><td>0.000</td><td>0.0</td><td class="bad">0.765 (дрейф)</td></tr>
          <tr><td>Кинематическая <i>I − J<sub>p</sub><sup>T</sup>(J<sub>p</sub><sup>+</sup>)<sup>T</sup></i></td><td class="bad">18.32</td><td class="bad">6.28 (макс 13.8)</td><td class="bad">1.896</td><td>0.421</td></tr>
          <tr><td><b>Динамическая Хатиба</b> <i>I − J<sub>p</sub><sup>T</sup>J̄<sub>p</sub><sup>T</sup></i></td><td class="good"><b>1.80 (10× лучше)</b></td><td class="good"><b>&lt; 10<sup>−6</sup></b></td><td class="good"><b>6.7×10<sup>−8</sup></b></td><td class="good"><b>0.431</b></td></tr>
        </tbody>
      </table>
      <div class="card accent-blue" style="margin-bottom:0;">
        <h3>Физический смысл</h3>
        <p>При 3D-позиционировании у 6-DoF UR5e остаются 3 избыточные степени свободы. Кинематический проектор игнорирует матрицу масс <i>M(q)</i> и вбрасывает паразитное ускорение в наконечник; проектор Хатиба полностью развязывает задачи.</p>
      </div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Экспериментальная проверка теоремы динамической согласованности</span></div>
</section>

<!-- SLIDE 11: DISCUSSION & LIMITATIONS -->
<section class="slide">
  <div class="slide-header">
    <h2>10. Ответ на главный вопрос, ограничения и незавершённая работа</h2>
    <span class="slide-num">11 / 12</span>
  </div>
  <div class="content two-col">
    <div>
      <div class="card accent-blue">
        <h3>Ответ на вопрос трека 1</h3>
        <ul>
          <li><b>Когда точный трекинг помогает:</b> в свободном пространстве (ошибка 0.02 мм vs 5.17 мм) и вдоль <i>касательных</i> осей <i>x, y</i> при скольжении (0.36–1.95 мм).</li>
          <li><b>Когда он делает контакт опасным:</b> вдоль <i>нормали</i> к жёсткой среде при ошибке высоты/наклона — регулятор пытается «пробить» поверхность (64 Н при +15 мм) или отрывается на спуске.</li>
          <li><b>Как выбирать метод:</b> нет F/T-датчика → <b>импеданс / стабильный VIC</b>; нужен точный прижим на неизвестном профиле + есть датчик → <b>гибридное управление</b>; при модуляции <i>K(t)</i> обязательна защита по <b>Kronander–Billard / Energy Tank</b>.</li>
        </ul>
      </div>
    </div>
    <div>
      <div class="card accent-red">
        <h3>Честные ограничения текущей реализации</h3>
        <ul>
          <li><b>Моментный интерфейс UR5e:</b> реальные UR5e управляются по позиции/скорости с большим трением редукторов Harmonic Drive — на железе требуется внешний контур <b>адмиттанса</b> (Ott et al., 2010).</li>
          <li><b>Нормаль поверхности:</b> гибридный контроллер предполагает нормаль ≈ +<i>z</i>; для крутых/кривых поверхностей нужна онлайн-оценка нормали.</li>
          <li><b>Идеальные измерения:</b> не моделировались шум, дрейф и задержки F/T-датчика (фазовый сдвиг сужает запас устойчивости по силе).</li>
          <li><b>Дискретность 500 Гц:</b> доказательство Ляпунова — непрерывное; на низких частотах (&lt; 200 Гц) или с задержкой шаг интегрирования ослабляет пассивность.</li>
        </ul>
      </div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Критический анализ и ограничения</span></div>
</section>

<!-- SLIDE 12: CONCLUSION -->
<section class="slide">
  <div class="slide-header">
    <h2>11. Итоги проекта и воспроизводимость</h2>
    <span class="slide-num">12 / 12</span>
  </div>
  <div class="content two-col">
    <div>
      <div class="card accent-green">
        <h3>Главные результаты</h3>
        <ul>
          <li>Построен воспроизводимый CPU-бенчмарк UR5e в MuJoCo (500 Гц) с 5 контроллерами, связывающий работы 1980–2020 гг.</li>
          <li>Показаны <b>2 наглядных отказа (failure cases)</b>: скачок силы до 64 Н / потеря контакта у Stiff OSC и 11.4× раскачка наивного переменного импеданса.</li>
          <li>Проведены <b>2 точные численные проверки</b>: закон Гука (<i>R²</i> = 1.000, &lt;0.01%) и динамическая согласованность Хатиба (‖<i>JM<sup>−1</sup>N<sup>T</sup></i>‖ = 6.7×10<sup>−8</sup>).</li>
          <li>Оба метода стабилизации (Lyapunov rate bound и Energy Tank) гарантированно устранили неустойчивость VIC при том же законе <i>K<sup>des</sup>(t)</i>.</li>
        </ul>
      </div>
    </div>
    <div>
      <div class="card">
        <h3>Запуск и артефакты (GitHub)</h3>
        <div class="eq-box" style="font-family:Consolas,monospace; font-size:9.3pt;">
          pip install -r requirements.txt<br>
          python scripts/run_experiments.py<br>
          python scripts/make_plots.py<br>
          python scripts/render_videos.py
        </div>
        <ul>
          <li>Полное время прогона всех 4 экспериментов: <b>~19 секунд на CPU</b>.</li>
          <li>В репозитории: код, <span class="code-tag">metrics.json</span>, 5 графиков, 2 GIF-анимации, документация и разбор формул.</li>
        </ul>
      </div>
      <div class="card accent-blue" style="text-align:center; padding: 14px;">
        <h3 style="margin:0; font-size:14pt;">Спасибо за внимание!</h3>
        <p style="margin:4px 0 0 0;">Готов ответить на вопросы по статьям, выводам формул и коду.</p>
      </div>
    </div>
  </div>
  <div class="slide-footer"><span>FORC · Трек 1: UR5e Operational Space &amp; Interaction</span><span>Итоги и вопросы</span></div>
</section>

</body>
</html>
"""
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    out_html = SCRATCH_DIR / "presentation_slides_ru.html"
    out_html.write_text(html, encoding="utf-8")
    return out_html


def build_defense_html() -> Path:
    html = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<title>Шпаргалка к индивидуальной технической защите (FORC — Трек 1)</title>
<style>
  @page { size: A4 portrait; margin: 13mm 15mm 14mm 15mm; }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 0;
    font-family: "Segoe UI", "DejaVu Sans", Arial, sans-serif;
    font-size: 9.2pt;
    line-height: 1.38;
    color: #1A2332;
  }
  h1 {
    font-size: 15.5pt;
    color: #0F2342;
    border-bottom: 2px solid #1C3D6E;
    padding-bottom: 5px;
    margin: 0 0 8px 0;
  }
  h2 {
    font-size: 11.8pt;
    color: #1C3D6E;
    margin: 12px 0 5px 0;
    border-left: 3.5px solid #1C3D6E;
    padding-left: 7px;
    page-break-after: avoid;
  }
  .meta { font-size: 8.8pt; color: #52657D; margin-bottom: 10px; }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 8.6pt;
    margin: 6px 0 10px 0;
    page-break-inside: auto;
  }
  th {
    background: #1C3D6E;
    color: #FFFFFF;
    padding: 5px 6px;
    text-align: left;
  }
  td {
    padding: 4.5px 6px;
    border-bottom: 1px solid #DCE4EE;
    vertical-align: top;
  }
  tr { page-break-inside: avoid; }
  tr:nth-child(even) td { background: #F7F9FC; }
  code {
    font-family: Consolas, "Courier New", monospace;
    font-size: 8.2pt;
    background: #EBF0F6;
    padding: 1px 4px;
    border-radius: 3px;
    color: #102A4C;
  }
  .eq {
    background: #F4F7FB;
    border-left: 3px solid #2B6CB0;
    padding: 5px 9px;
    margin: 5px 0;
    font-family: "Cambria Math", "Times New Roman", serif;
    font-size: 9.5pt;
    page-break-inside: avoid;
  }
  .deriv-block { page-break-inside: avoid; margin-bottom: 6px; }
  .qa {
    background: #FAFBFD;
    border: 1px solid #DCE4EE;
    border-radius: 6px;
    padding: 6px 9px;
    margin-bottom: 6px;
    page-break-inside: avoid;
  }
  .qa .q { font-weight: 700; color: #0F2342; margin-bottom: 3px; }
  .qa .a { margin: 0; }
  .page-break { page-break-before: always; }
</style>
</head>
<body>

<h1>Шпаргалка к индивидуальной технической защите</h1>
<div class="meta">Проект: <b>FORC · Трек 1 — UR5e Operational Space, Impedance, Hybrid Force &amp; Variable Impedance Stability</b></div>

<h2>1. Карта «Формула из статьи → Точное место в коде»</h2>
<p>На защите преподаватель часто просит: <i>«Покажи в коде, где именно реализована вот эта формула»</i>. Держи эту таблицу перед глазами:</p>

<table>
  <thead>
    <tr><th style="width:28%">Механизм / формула</th><th style="width:22%">Статья</th><th style="width:27%">Файл и функция</th><th style="width:23%">Что показать строчкой</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><b>Ошибка ориентации SO(3)</b><br><i>e<sub>r</sub> = log(R<sub>d</sub> R<sup>T</sup>)<sup>∨</sup></i></td>
      <td>Стандартная геометрия SO(3)</td>
      <td><code>src/kinematics.py</code><br><code>rotation_error_world()</code></td>
      <td>Строки 9–29: <code>R_err = R_des @ R_cur.T</code>, точный ось-угол без сингулярности при малых углах.</td>
    </tr>
    <tr>
      <td><b>Инерция операционного пространства</b><br><i>Λ(q) = (J M<sup>−1</sup> J<sup>T</sup> + εI)<sup>−1</sup></i></td>
      <td>Khatib (1987), ур. (7)–(10)</td>
      <td><code>src/kinematics.py</code><br><code>operational_space_inertia()</code></td>
      <td>Строки 61–72: <code>A = J @ M_inv @ J.T</code> + регуляризация <code>reg*I</code> от сингулярностей.</td>
    </tr>
    <tr>
      <td><b>Динамически согласованный проектор</b><br><i>J̄ = M<sup>−1</sup>J<sup>T</sup>Λ, N<sup>T</sup> = I − J<sup>T</sup>J̄<sup>T</sup></i></td>
      <td>Khatib (1987), разд. 4</td>
      <td><code>src/kinematics.py</code><br><code>dynamically_consistent_nullspace()</code></td>
      <td>Строки 75–93: сравни с наивным <code>kinematic_nullspace()</code> на строках 96–106.</td>
    </tr>
    <tr>
      <td><b>Жёсткий OSC / Resolved-Acceleration</b><br><i>τ = J<sup>T</sup> Λ (a<sub>d</sub> + K<sub>p</sub>e + K<sub>d</sub>ė) + h</i></td>
      <td>Luh et al. (1980); Khatib (1987)</td>
      <td><code>src/controllers.py</code><br><code>StiffOSCController</code></td>
      <td>Строки 31–77: <code>F_cmd = Lambda @ a_cmd</code>, <code>tau = J.T @ F_cmd + state["h"]</code>.</td>
    </tr>
    <tr>
      <td><b>Декартов импеданс</b><br><i>F<sub>imp</sub> = K<sub>p</sub>e + K<sub>d</sub>ė, K<sub>d</sub> = 2ζ√(Λ<sub>ii</sub>K<sub>p</sub>)</i></td>
      <td>Hogan (1985); Khatib (1987)</td>
      <td><code>src/controllers.py</code><br><code>CartesianImpedanceController</code></td>
      <td>Строки 80–137: демпфирование подбирается по диагонали Λ(<i>q</i>), момент <code>J.T @ F_imp + h</code>.</td>
    </tr>
    <tr>
      <td><b>Гибридное сило-позиционное упр.</b><br><i>F = S·F<sub>motion</sub> + S̄·F<sub>force</sub></i></td>
      <td>Raibert &amp; Craig (1981); Khatib (1987)</td>
      <td><code>src/controllers.py</code><br><code>HybridForcePositionController</code></td>
      <td>Строки 140–236: <code>self.S = [1,1,0,1,1,1]</code>, PI-контур силы с анти-виндапом + демпфирование <code>-k_fv * ż</code>.</td>
    </tr>
    <tr>
      <td><b>Устойчивый переменный импеданс</b><br><i>K̇ ≤ 2αK</i> (Ляпунов) и <b>Energy Tank</b></td>
      <td>Kronander &amp; Billard (2016); Bogdanovic (2020)</td>
      <td><code>src/controllers.py</code><br><code>VariableImpedanceController</code></td>
      <td>Строки 239–419: три ветки <code>naive</code>, <code>lyapunov</code> (<code>max_k_dot</code>), <code>energy_tank</code> (<code>dK_allowed</code>).</td>
    </tr>
    <tr>
      <td><b>Гравитационная компенсация F/T</b><br><i>F<sub>ext</sub> = [0,0,m<sub>tool</sub>g] − R<sub>ft</sub> F<sub>sensor</sub></i></td>
      <td>Практика сило-моментных датчиков</td>
      <td><code>src/env.py</code><br><code>get_wrist_sensor_force_world()</code></td>
      <td>Строки 192–207: вычитаем вес инструмента (0.25 кг), сравниваем с <code>mj_contactForce</code> (L171–190).</td>
    </tr>
  </tbody>
</table>

<div class="page-break"></div>
<h2>2. Быстрый вывод двух главных формул «у доски за 60 секунд»</h2>

<div class="deriv-block">
<p><b>Вывод 1 — Почему <i>N<sup>T</sup> = I − J<sup>T</sup>J̄<sup>T</sup></i> не портит основную задачу (Khatib, 1987):</b></p>
<div class="eq">
  1) Ускорение рабочего органа: ẍ = J q̈ + J̇ q̇ = J M<sup>−1</sup> (τ − h) + J̇ q̇.<br>
  2) Подставим момент нуль-пространства τ<sub>null</sub> = N<sup>T</sup> τ<sub>0</sub>. Его вклад в ускорение: Δẍ = J M<sup>−1</sup> N<sup>T</sup> τ<sub>0</sub>.<br>
  3) Проверим: J M<sup>−1</sup> (I − J<sup>T</sup> (M<sup>−1</sup> J<sup>T</sup> Λ)<sup>T</sup>) = J M<sup>−1</sup> − (J M<sup>−1</sup> J<sup>T</sup>) Λ<sup>T</sup> J M<sup>−1</sup> = J M<sup>−1</sup> − Λ<sup>−1</sup> Λ J M<sup>−1</sup> = <b>0</b>!<br>
  4) А для кинематического проектора J M<sup>−1</sup>(I − J<sup>T</sup>(JJ<sup>T</sup>)<sup>−1</sup>J) ≠ 0, потому что M<sup>−1</sup> не сокращается — отсюда наши 13.5 м/с² утечки!
</div>
</div>

<div class="deriv-block">
<p><b>Вывод 2 — Теорема устойчивости переменного импеданса (Kronander &amp; Billard, 2016):</b></p>
<div class="eq">
  1) Уравнение ошибки по оси z: m ë + D ė + K(t) e = 0. Обычная энергия H = ½ m ė² + ½ K e² даёт Ḣ = −D ė² + ½ K̇ e² (при K̇ &gt; 0 может расти!).<br>
  2) Берём модифицированную функцию Ляпунова V<sub>α</sub> = ½ m (ė + αe)² + ½ β(t) e² с константой 0 &lt; α &lt; D/m.<br>
  3) Дифференцируем и выбираем β(t) = K(t) + αD − α²m, чтобы перекрёстный член e·ė сократился тождественно.<br>
  4) Получаем: V̇<sub>α</sub> = −(D − αm) ė² + (½ K̇ + ½ αḊ − αK) e².<br>
  5) Чтобы V<sub>α</sub> &gt; 0 и V̇<sub>α</sub> ≤ 0 для любых (e, ė), достаточно: <b>α &lt; D/m</b> и <b>K̇ + αḊ ≤ 2αK</b>.
</div>
</div>

<h2>3. Топ-10 каверзных вопросов преподавателя на защите и чёткие ответы</h2>

<div class="qa">
  <div class="q">В1: Зачем в формуле Stiff OSC вы умножаете на Λ(q), а в Cartesian Impedance — нет?</div>
  <p class="a"><b>Ответ:</b> В Stiff OSC (обратная динамика по ускорениям) мы хотим получить заданное ускорение <i>ẍ = a<sub>cmd</sub></i>, поэтому умножаем на инерцию задачи Λ(<i>q</i>) — это делает динамику одинаковой во всех направлениях. В чистом импедансном управлении Хогана (<code>F = K_p e + K_d ė</code>) мы не отменяем естественную инерцию робота Λ(<i>q</i>) (чтобы сохранить пассивность без обратной связи по силе контакта!), а лишь формируем желаемую виртуальную пружину и демпфер; матрицу Λ(<i>q</i>) мы используем только для расчёта критического демпфирования <i>K<sub>d</sub> = 2ζ√(Λ<sub>ii</sub> K<sub>p</sub>)</i>.</p>
</div>

<div class="qa">
  <div class="q">В2: Почему в Stiff OSC вы опустили член −J̇ q̇? Не ломает ли это точность?</div>
  <p class="a"><b>Ответ:</b> На наших скоростях движения (до 0.25 м/с) и высоких коэффициентах усиления (<i>K<sub>p</sub></i> = 1200 с<sup>−2</sup>) вклад <i>J̇ q̇</i> пренебрежимо мал по сравнению с обратной связью — в свободном пространстве RMSE составил всего <b>0.08 мм</b> (а по <i>z</i> — <b>0.02 мм</b>). Но это честное упрощение (и Nakanishi et al., 2008 отмечают, что опускание <i>J̇ q̇</i> часто даже повышает устойчивость при шуме скоростей).</p>
</div>

<div class="qa">
  <div class="q">В3: Почему в Эксперименте 1 на сдвинутом столе (+15 мм) у Stiff OSC выросла ошибка ещё и в плоскости x–y (с 0.40 до 10.84 мм)?</div>
  <p class="a"><b>Ответ:</b> Из-за кулоновского трения! При силе прижима ~59 Н и коэффициенте трения μ = 0.12 возникает касательная сила сопротивления ~7 Н, которая тормозит движение вдоль стола, плюс в декартовой матрице Λ(<i>q</i>) есть недиагональная связь между вертикальным ограничением и горизонтальными ускорениями.</p>
</div>

<div class="qa">
  <div class="q">В4: Если Hybrid Position/Force так хорошо держит 10 Н везде, зачем вообще нужен импеданс?</div>
  <p class="a"><b>Ответ:</b> У гибридного управления три реальных ограничения: 1) нужен дорогой и шумный F/T-датчик на запястье; 2) нужно точно знать направление нормали (матрицу выбора <i>S</i>) и момент переключения режимов «воздух ↔ контакт» (на жёстком ударе силовой контур легко начинает звенеть); 3) при неизвестной геометрии (например, вставка детали в отверстие) жёсткое разделение осей невозможно. Импеданс работает <b>без датчика силы</b> и безусловно устойчив при переходе в контакт.</p>
</div>

<div class="qa">
  <div class="q">В5: Почему вы добавили преднатяг −F<sub>d</sub> в формулу импеданса на фазе протирания? Не «читерство» ли это?</div>
  <p class="a"><b>Ответ:</b> Нет, это математически тождественно сдвигу виртуальной точки равновесия внутрь стола на <i>δ = F<sub>d</sub>/K<sub>p,z</sub></i>, потому что <i>K<sub>p,z</sub>(z<sub>nom</sub> − δ − z) = K<sub>p,z</sub>(z<sub>nom</sub> − z) − F<sub>d</sub></i> (классический способ задания силы в импедансе Хогана). Зато так все 4 контроллера прикладывают одинаковые номинальные 10 Н на ровном столе, и сравнение на сдвинутом (+15 мм) и наклонном (5°) столах полностью честное.</p>
</div>

<div class="qa">
  <div class="q">В6: Откуда берётся энергия в Эксперименте 3 (Naive VIC), если внешнего воздействия и стола там нет?</div>
  <p class="a"><b>Ответ:</b> Из моторов манипулятора! Переменная жёсткость <i>K<sub>z</sub>(t)</i> — это активный виртуальный закон управления. Когда робот отклоняется на <i>e</i> при мягкой пружине <i>K<sub>min</sub></i>, а в точке разворота контроллер резко включает <i>K<sub>max</sub></i>, актуаторы совершают дополнительную работу, добавляя в потенциальную энергию <b>+½(K<sub>max</sub> − K<sub>min</sub>)e²</b> каждый полупериод. Это параметрическое возбуждение (как раскачка на качелях).</p>
</div>

<div class="qa">
  <div class="q">В7: Чем отличается стабилизация по Ляпунову (Kronander–Billard) от Energy Tank? Что лучше?</div>
  <p class="a"><b>Ответ:</b>
    <b>Ляпунов (<i>K̇ ≤ 2αK</i>)</b> — не зависит от текущего состояния (<i>state-independent</i>), даёт строгую <i>экспоненциальную</i> сходимость и не требует отслеживать энергию, но консервативен: ограничивает скорость роста <i>K</i> даже если система почти неподвижна (<i>e ≈ 0</i>).
    <b>Energy Tank</b> — зависит от состояния: при <i>e ≈ 0</i> позволяет поднять <i>K</i> почти мгновенно (тратит ½Δ<i>K·e² ≈ 0</i>) и сохраняет пассивность при внешних контактах, но при опустошении бака резко замораживает жёсткость и не гарантирует конкретную скорость экспоненциального затухания.</p>
</div>

<div class="qa">
  <div class="q">В8: Как вы поняли, что в первом прогоне Эксп. 1 было дребезжание контакта, и как починили?</div>
  <p class="a"><b>Ответ:</b> Мы проверили сырой временной ряд <i>F<sub>z</sub>(t)</i> пошагово (каждые 2 мс) и увидели, что из-за жёсткого параметра MuJoCo <code>solimp="0.90 0.95 0.001"</code> равновесное вдавливание при 10 Н составляло всего 10 мкм, и малейшее колебание на 0.01 мм обрывало контакт на 1 шаг (<i>F<sub>z</sub></i> = 0). Переход к плавному профилю накладки <code>solimp="0.01 0.95 0.003"</code> (податливость ~1.5 мм) дал 100% непрерывный контакт без искусственного дребезга.</p>
</div>

<div class="qa">
  <div class="q">В9: Как перенести этот проект на реальный манипулятор UR5e? Что сломается в первую очередь?</div>
  <p class="a"><b>Ответ:</b> Реальный UR5e не даёт открытого высокочастотного моментного управления и имеет сильное трение в волновых редукторах (Harmonic Drive), поэтому прямой импеданс <code>tau = J^T F</code> на нём будет «залипать» в воздухе. Как показали <b>Ott et al. (2010)</b>, на промышленных роботах с внутренним позиционным/скоростным контуром используют <b>адмиттанс</b> (датчик силы → виртуальная масса-пружина-демпфер → желаемая скорость/позиция), но его нужно аккуратно ограничивать на очень жёстких поверхностях.</p>
</div>

<div class="qa">
  <div class="q">В10: Как ваша работа связана с современными статьями трека (RMPflow, Bogdanovic 2020, VICES, STORM)?</div>
  <p class="a"><b>Ответ:</b> Bogdanovic et al. (2020) и VICES (Martín-Martín et al., 2019) используют <b>именно такой декартов переменный импеданс</b> в качестве пространства действий для RL-политики (политика сама выдаёт <i>x<sub>des</sub></i> и <i>K<sub>p</sub></i>). Наш проект изолирует и доказывает на физике, <i>почему</i> это пространство действий работает (Эксп. 1) и <i>какой фильтр устойчивости</i> (Kronander &amp; Billard, Эксп. 3) необходимо ставить между нейросетью и роботом, чтобы выученная модуляция <i>K(t)</i> не раскачала манипулятор.</p>
</div>

</body>
</html>
"""
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    out_html = SCRATCH_DIR / "defense_cheat_sheet_ru.html"
    out_html.write_text(html, encoding="utf-8")
    return out_html


def render_pdf(html_path: Path, pdf_path: Path) -> None:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(CHROME_EXE),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        _file_uri(html_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not pdf_path.exists():
        raise RuntimeError(f"Chrome PDF export failed for {pdf_path}: {res.stderr}")
    print(f"Built {pdf_path} ({pdf_path.stat().st_size:,} bytes)")


def main() -> None:
    slides_html = build_presentation_html()
    defense_html = build_defense_html()
    render_pdf(slides_html, DOCS_DIR / "PRESENTATION_SLIDES_RU.pdf")
    render_pdf(defense_html, DOCS_DIR / "DEFENSE_CHEAT_SHEET_RU.pdf")


if __name__ == "__main__":
    main()
