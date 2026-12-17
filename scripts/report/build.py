"""Typeset the PDF registry course report from the project and its verified evidence."""

import argparse
import json
from html import escape
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image as PillowImage
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib.colors import black
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parents[2]
TITLE = "Реестр хешей PDF-документов для проверки целостности"
FIGURES = (
    ("01-registered", "Регистрация документа", "После регистрации первой версии report.pdf приложение показало номер блока и хеш транзакции."),
    ("02-matches", "Проверка точной копии", "Для копии report.pdf приложение показало тот же номер блока, что и при регистрации оригинала."),
    ("03-not-found", "Проверка изменённого PDF", "Во второй версии документа цифру 1 заменили на 2. Имя файла и адрес остались прежними, но для нового хеша контракт не нашёл записи."),

)


class Report(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        heading = getattr(flowable, "toc_entry", None)
        if heading:
            level, key = heading
            self.canv.bookmarkPage(key)
            self.notify("TOCEntry", (level, flowable.getPlainText(), self.page, key))


class CodeListing(Flowable):
    size = 14
    leading = 16

    def __init__(self, source):
        super().__init__()
        self.source = source

    def wrap(self, available_width, available_height):
        self.width = available_width
        self.lines = []
        for line in self.source.splitlines():
            indent = len(line) - len(line.lstrip())
            offset = indent * 3
            parts = simpleSplit(line.strip(), "Times", self.size, available_width - 24 - offset - 12)
            for index, part in enumerate(parts):
                self.lines.append((offset + (12 if index else 0), part))
        self.height = 24 + self.leading * len(self.lines)
        return self.width, self.height

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setStrokeColor(black)
        canvas.setLineWidth(0.6)
        canvas.roundRect(0, 0, self.width, self.height, 4, fill=0, stroke=1)
        canvas.setFillColor(black)
        canvas.setFont("Times", self.size)
        for index, (offset, line) in enumerate(self.lines):
            canvas.drawString(12 + offset, self.height - 21 - index * self.leading, line)
        canvas.restoreState()


def make_styles(fonts):
    for name, file_name in (
        ("Times", "Times New Roman.ttf"),
        ("TimesBold", "Times New Roman Bold.ttf"),
    ):
        pdfmetrics.registerFont(TTFont(name, str(fonts / file_name)))
    pdfmetrics.registerFontFamily("Times", normal="Times", bold="TimesBold")
    body = ParagraphStyle(
        "Body", fontName="Times", fontSize=14, leading=20, textColor=black,
        spaceAfter=8, alignment=TA_JUSTIFY, firstLineIndent=7 * mm,
    )

    def style(name, **options):
        return ParagraphStyle(name, parent=body, **options)

    return {
        "body": body,
        "flush": style("Flush", firstLineIndent=0, alignment=TA_LEFT),
        "cover": style("Cover", alignment=TA_CENTER, firstLineIndent=0),
        "title": style("Title", fontName="TimesBold", fontSize=16, leading=21, alignment=TA_CENTER, firstLineIndent=0),
        "section": style("Section", fontName="TimesBold", fontSize=16, leading=21, spaceBefore=11, spaceAfter=9, firstLineIndent=0, alignment=TA_LEFT, keepWithNext=True),
        "subsection": style("Subsection", fontName="TimesBold", fontSize=16, leading=20, spaceBefore=7, firstLineIndent=0, alignment=TA_LEFT, keepWithNext=True),
        "caption": style("Caption", fontSize=12, leading=15, alignment=TA_CENTER, firstLineIndent=0, spaceBefore=6, spaceAfter=10),
        "toc": style("Contents", leading=23, spaceAfter=5, alignment=TA_LEFT, firstLineIndent=0, rightIndent=18),
        "toc_sub": style("ContentsSub", fontSize=14, leading=21, spaceAfter=3, alignment=TA_LEFT, firstLineIndent=0, leftIndent=16, rightIndent=18),
        "note": style("Note", firstLineIndent=0, leftIndent=12, rightIndent=12, alignment=TA_LEFT, borderPadding=(8, 12, 8, 12), borderColor=black, borderWidth=0.6, spaceBefore=17, spaceAfter=15),
        "status": style("Status", fontSize=12, leading=16, alignment=TA_CENTER, firstLineIndent=0),
        "letterhead": style("Letterhead", fontSize=9, leading=10.4, firstLineIndent=0, alignment=TA_LEFT, spaceAfter=0),
        "step": style("Step", firstLineIndent=0, alignment=TA_LEFT, spaceBefore=4),
    }


def numbered_page(canvas, doc):
    if doc.page >= 3:
        canvas.setFont("Times", 12)
        canvas.setFillColor(black)
        canvas.drawCentredString(A4[0] / 2, 12 * mm, str(doc.page))


def architecture():
    drawing = Drawing(450, 160)
    drawing.hAlign = "CENTER"

    def box(x, y, width, title, detail):
        drawing.add(Rect(x, y, width, 42, rx=4, ry=4, fillColor=None, strokeColor=black, strokeWidth=0.6))
        centre = x + width / 2
        drawing.add(String(centre, y + 25, title, fontName="TimesBold", fontSize=12, fillColor=black, textAnchor="middle"))
        drawing.add(String(centre, y + 11, detail, fontName="Times", fontSize=12, fillColor=black, textAnchor="middle"))

    def arrow(start, finish, y):
        drawing.add(Line(start, y, finish, y, strokeColor=black, strokeWidth=1))
        drawing.add(Polygon([finish, y, finish - 5, y + 2.8, finish - 5, y - 2.8], fillColor=black, strokeColor=None))

    drawing.add(String(0, 148, "Регистрация", fontName="TimesBold", fontSize=12, fillColor=black))
    box(0, 97, 134, "Браузер", "PDF → SHA-256")
    box(158, 97, 134, "Кошелёк", "Подпись транзакции")
    box(316, 97, 134, "PdfRegistry", "Сохранение записи")
    arrow(139, 153, 118)
    arrow(297, 311, 118)
    drawing.add(String(0, 71, "Проверка", fontName="TimesBold", fontSize=12, fillColor=black))
    box(0, 20, 134, "Браузер", "Хеш и адрес")
    box(158, 20, 134, "PdfRegistry", "Поиск записи")
    box(316, 20, 134, "Результат", "Статус и номер блока")
    arrow(139, 153, 41)
    arrow(297, 311, 41)
    return drawing


def grayscale_image(path):
    output = BytesIO()
    with PillowImage.open(path) as source:
        source.convert("L").save(output, format="PNG")
    output.seek(0)
    return output


def build(args):
    styles = make_styles(args.fonts_dir)
    student = json.loads(args.student_file.read_text(encoding="utf-8"))
    author, group = student["author"], student["group"]
    story = []
    toc_count = 0

    def para(text, kind="body"):
        story.append(Paragraph(text, styles[kind]))

    def heading(text, level=0, in_contents=True):
        nonlocal toc_count
        item = Paragraph(text, styles["subsection" if level else "section"])
        if in_contents:
            toc_count += 1
            item.toc_entry = level, f"section-{toc_count}"
        story.append(item)

    def new_page():
        story.append(PageBreak())

    story.append(Spacer(1, 67 * mm))
    para("ОТЧЁТ", "title")
    para("по итоговому проекту по дисциплине<br/>«Основы технологии блокчейн»", "cover")
    story.append(Spacer(1, 5 * mm))
    para("по теме «" + TITLE + "»", "title")
    if args.draft and not args.evidence_dir:
        para("Черновик. Результаты испытаний и материалы для сдачи дополняются.", "status")
    story.append(Spacer(1, 24 * mm))
    para("<b>Работу выполнил</b><br/>" + escape(author) + "<br/>Группа " + escape(group), "flush")
    para("<b>Преподаватель</b> — Саиф М. А.", "flush")
    story.append(Spacer(1, 38 * mm))
    para("Екатеринбург<br/>2026", "cover")
    new_page()

    para("Содержание", "title")
    story.append(Spacer(1, 5 * mm))
    contents = TableOfContents()
    contents.levelStyles = [styles["toc"], styles["toc_sub"]]
    contents.dotsMinLevel = 0
    story.append(contents)
    new_page()

    heading("1. Введение")
    para("После исправления отчёта у студента могут остаться два файла с одним названием. "
         "Если преподаватель получил оба, по имени файла трудно понять, какую версию студент сдавал. "
         "Даже при сравнении страниц легко пропустить одну исправленную цифру.")
    para("Цель работы — разработать приложение, с помощью которого можно зафиксировать конкретную "
         "версию PDF и позднее проверить, совпадает ли с ней полученный файл.")

    heading("2. Постановка задачи и обоснование выбора решения")
    para("Для сравнения файлов выбран алгоритм SHA-256. Браузер вычисляет хеш по всем байтам PDF. "
         "Переименование файла на результат не влияет. При повторном сохранении хеш может измениться, "
         "даже если страницы выглядят так же, поскольку редактор может обновить служебные данные внутри PDF.")
    para("Студент регистрирует хеш в смарт-контракте и передаёт отчёт преподавателю обычным способом. "
         "Сам PDF остаётся на устройстве во время регистрации. Преподаватель выбирает полученный файл "
         "и вводит адрес кошелька студента. Браузер вычисляет хеш и запрашивает запись в блокчейне.")
    para("Один и тот же файл может быть у нескольких студентов. Поэтому при поиске записи учитывается "
         "и адрес кошелька. Если другой студент зарегистрирует у себя копию, его запись не повлияет "
         "на результат проверки по исходному адресу.")
    para("Адрес кошелька стоит получить от студента отдельно, например через личный кабинет вуза. "
         "Сама запись в реестре не устанавливает личность автора документа.", "note")
    new_page()

    heading("3. Проектирование и реализация DApp")
    heading("3.1. Архитектура и движение данных", level=1)
    para("Приложение построено на Scaffold-ETH-2. Обе страницы работают на Next.js. "
         "Браузер вычисляет SHA-256 с помощью Web Crypto. Для связи со смарт-контрактом "
         "используются библиотеки wagmi и viem.")
    story.append(Spacer(1, 5))
    story.append(architecture())
    para("Рисунок 1 — Регистрация и проверка PDF в локальной сети", "caption")
    para("При регистрации кошелёк подписывает транзакцию с хешем файла. Контракт получает адрес "
         "отправителя из самой транзакции. Вводить его вручную на этом этапе не нужно.")
    para("При проверке адрес указывает получатель. Браузер обращается к узлу Hardhat напрямую, "
         "поэтому для чтения записи не нужны подпись и средства на кошельке.")
    para("Веб-приложение и локальный узел Hardhat запускаются в Docker. После развёртывания контракта "
         "Scaffold-ETH-2 передаёт интерфейсу его адрес и описание функций (ABI). При остановке узла "
         "данные учебной сети сбрасываются.")
    para("Веб-интерфейс — localhost:3000.<br/>Локальный RPC — 127.0.0.1:8545, идентификатор сети — 31337.", "note")
    new_page()

    heading("3.2. Смарт-контракт PdfRegistry", level=1)
    para("Для каждой пары «адрес и хеш» контракт хранит номер блока. Функция <b>registerPdf</b> "
         "отклоняет нулевой хеш и повторную регистрацию с того же адреса. При успешной записи "
         "контракт создаёт событие <b>PdfRegistered</b>.")
    contract = (ROOT / "packages/hardhat/contracts/PdfRegistry.sol").read_text(encoding="utf-8")
    story.append(CodeListing(contract))
    para("Листинг 1 — Смарт-контракт PdfRegistry", "caption")
    para("Функция <b>getRegistration</b> возвращает два значения. Если запись найдена, "
         "это true и номер блока регистрации. Если записи нет, функция возвращает false и 0. "
         "Другой кошелёк может зарегистрировать тот же хеш независимо от первого.")
    new_page()

    heading("3.3. Интерфейс регистрации и проверки", level=1)
    para("<b>Выбор файла.</b> Обе страницы принимают PDF размером до 20 МБ. Перед вычислением хеша "
         "приложение проверяет, начинается ли файл с символов %PDF-. Простое переименование "
         "текстового файла в .pdf такую проверку не пройдёт. Структура страниц при этом не проверяется.")
    para("<b>Подключение кошелька.</b> В учебной сети доступен Burner Wallet. Чтобы перейти на MetaMask, "
         "нужно отключить текущий кошелёк через меню адреса и нажать «Подключить кошелёк». "
         "Кнопка «+1 тестовый ETH» пополняет баланс для оплаты комиссии в Hardhat.")
    para("<b>Регистрация.</b> После выбора файла под его именем появляется хеш SHA-256. "
         "Когда пользователь нажимает «Зарегистрировать PDF», приложение запрашивает подпись "
         "и ждёт подтверждения сети. Затем оно сверяет адрес и хеш в событии PdfRegistered "
         "с данными формы и показывает номер блока.")
    para("<b>Проверка.</b> Получатель выбирает PDF, вводит адрес отправителя и нажимает «Проверить PDF». "
         "При совпадении он видит номер блока. Если изменить файл или адрес, прежний результат исчезает.")
    para("При обрыве связи с узлом интерфейс сообщает об ошибке и предлагает повторить запрос. "
         "Сообщение об отсутствии записи появляется только после ответа контракта.", "note")
    new_page()

    heading("4. Тестирование смарт-контракта и интерфейса")
    para("Тесты контракта выполнялись в отдельной сети Hardhat. Для проверки обеих страниц "
         "в Chromium использовался локальный узел с развёрнутым контрактом PdfRegistry.")
    para("<b>Запись и событие.</b> После вызова registerPdf тест сравнивает номер блока в квитанции "
         "с ответом getRegistration. Отдельно проверяются три поля события PdfRegistered — адрес "
         "отправителя, хеш файла и номер блока.", "step")
    para("<b>Повторная регистрация.</b> Контракт должен отклонить нулевой хеш и повторную запись "
         "с одного адреса. В тесте с двумя транзакциями в одном блоке первая запись проходит, "
         "а вторая отклоняется. Номер блока первой записи сохраняется.", "step")
    para("<b>Проверка без кошелька.</b> В браузерном тесте после регистрации кошелёк отключается. "
         "Затем приложение сверяет исходную и изменённую версии PDF. В конце теста вместо PDF "
         "выбирается файл без сигнатуры. Форма должна сообщить об ошибке и заблокировать кнопку проверки.", "step")

    if not args.test_result:
        para("<b>Что подтверждено.</b> В Docker завершились компиляция Solidity, генерация ABI, проверка типов и сборка Next.js. "
             "Запуск перечисленных тестов и ручная проверка кошелька пока не зафиксированы.", "note")
    else:
        para(escape(args.test_result), "note")
        para("На рисунках 2–4 показаны регистрация и две проверки в локальной сети. "
             "Для регистрации использован " + escape(args.wallet_method) + ".")
    new_page()

    heading("5. Результаты работы и пример использования")
    para("В обоих файлах report.pdf одна строка. В первом она заканчивается словами «version 1», "
         "во втором — «version 2». В реестре зарегистрирован только первый файл.")

    if not args.evidence_dir:
        actions = (
            "Выбрать исходный PDF и подтвердить транзакцию в кошельке. Ожидается номер блока регистрации.",
            "Выбрать копию с теми же байтами и указать адрес отправителя. Ожидается совпадение и тот же номер блока.",
            "Изменить строку в PDF и повторить запрос с тем же адресом. Ожидается сообщение об отсутствии записи.",
        )
        for index, ((_, caption, _), action) in enumerate(zip(FIGURES, actions, strict=True), 1):
            para(f"<b>{index}. {caption}.</b> {action}", "step")
        para("Три снимка интерфейса и ссылка на репозиторий добавляются после проверки и публикации проекта.", "note")
    else:
        if args.repo_url:
            repo = escape(args.repo_url, quote=True)
            para(f'Исходный код на GitHub<br/><link href="{repo}" color="black"><u>{repo}</u></link>', "flush")
        for index, (name, caption, outcome) in enumerate(FIGURES, 2):
            if index > 2:
                new_page()
            heading(f"5.{index - 1}. {caption}", level=1)
            file = str(args.evidence_dir / (name + ".png"))
            width, height = ImageReader(file).getSize()
            scale = min((158 * mm) / width, (149 * mm) / height)
            story.append(KeepTogether([
                Image(file, width * scale, height * scale, hAlign="CENTER"),
                Paragraph(f"Рисунок {index} — {caption}", styles["caption"]),
                Paragraph(outcome, styles["body"]),
            ]))
            if index == 2:
                para("На рисунке 2 видны два хеша. Верхний относится к содержимому PDF, нижний — "
                     "к транзакции регистрации. При проверке файла используется верхний хеш.")
            if index == 3:
                para("Для этого шага адрес отправителя скопировали из меню в верхней части страницы "
                     "и отключили кошелёк. Затем на вкладке «Проверка» указали этот адрес и выбрали копию report.pdf.")
                para("Для проверки достаточно PDF и адреса отправителя. Хеш транзакции вводить не нужно. "
                     "Чтение записи в контракте не требует оплаты комиссии.", "note")

    heading("6. Заключение")
    para("Преподаватель может проверить полученный отчёт по адресу кошелька студента, "
         "даже если у него нет исходной копии для сравнения. В примере проверка различила "
         "два одноимённых PDF, которые на вид отличались всего одной цифрой.")
    para("По хешу нельзя узнать, какая строка изменилась. Для поиска самой правки понадобятся обе версии документа.")

    letterhead = Paragraph(
        "Министерство образования и науки Российской Федерации<br/>"
        "Федеральное государственное автономное образовательное учреждение высшего образования «Уральский федеральный университет имени первого Президента России Б. Н. Ельцина» (УрФУ)<br/>"
        "Институт фундаментального образования<br/>Кафедра «Школа бакалавриата»",
        styles["letterhead"],
    )
    logo = ImageReader(grayscale_image(args.university_logo)) if args.university_logo else None

    def first_page(canvas, doc):
        width, height = A4
        top = height - 33 * mm
        x = doc.leftMargin
        if logo:
            logo_width = 37 * mm
            canvas.drawImage(logo, x - 3 * mm, top - 20 * mm, logo_width, 21 * mm,
                             preserveAspectRatio=True, anchor="w", mask="auto")
            x += logo_width + 4 * mm
        _, text_height = letterhead.wrap(width - doc.rightMargin - x, 60 * mm)
        letterhead.drawOn(canvas, x, top - text_height)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    Report(
        str(args.output), pagesize=A4, leftMargin=25 * mm, rightMargin=20 * mm,
        topMargin=22 * mm, bottomMargin=20 * mm, title=TITLE, author=author,
    ).multiBuild(story, onFirstPage=first_page, onLaterPages=numbered_page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--fonts-dir", type=Path, required=True)
    parser.add_argument("--student-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--university-logo", type=Path)
    parser.add_argument("--evidence-dir", type=Path)
    parser.add_argument("--repo-url")
    parser.add_argument("--test-result")
    parser.add_argument("--wallet-method", choices=("MetaMask", "Burner Wallet"))
    args = parser.parse_args()
    if not args.draft or args.repo_url:
        repo = urlparse(args.repo_url or "")
        if repo.scheme != "https" or repo.netloc != "github.com" or len(repo.path.strip("/").split("/")) != 2:
            parser.error("Укажите подтверждённый адрес GitHub.")
    if not args.draft or args.evidence_dir or args.test_result or args.wallet_method:
        if not args.test_result or not args.wallet_method or not args.evidence_dir or not all(
            (args.evidence_dir / (name + ".png")).is_file() for name, *_ in FIGURES
        ):
            parser.error("Для раздела с результатами нужны фактический итог тестов, использованный кошелёк и три снимка.")
    build(args)


if __name__ == "__main__":
    main()
