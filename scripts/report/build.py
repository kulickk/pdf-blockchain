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
    ("01-registered", "Регистрация документа", "Отправитель выбрал PDF и зарегистрировал его хеш. На экране появились номер блока и хеш транзакции."),
    ("02-matches", "Проверка точной копии", "Получатель проверил копию по адресу отправителя. Приложение подтвердило совпадение и показало номер блока регистрации."),
    ("03-not-found", "Проверка изменённого PDF", "В документе изменили номер версии и сохранили прежнее имя файла. Для того же адреса и нового хеша запись не найдена."),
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
    para("<b>Студент</b><br/>" + escape(author) + "<br/>Группа " + escape(group), "flush")
    para("Роль в индивидуальном проекте — разработчик смарт-контракта", "flush")
    para("<b>Руководитель</b> — Саиф М. А.", "flush")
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
    para("Когда преподаватель получает учебный отчёт в PDF, у него может быть несколько версий одного документа. "
         "Название файла и внешний вид страницы не помогают установить, совпадает ли полученная копия с версией, "
         "которую отправитель зарегистрировал ранее.")
    para("Цель работы — реализовать приложение, которое фиксирует хеш зарегистрированной версии и сверяет с ним "
         "хеш полученного PDF. Учёт ведётся для конкретного адреса отправителя, поэтому один и тот же документ "
         "можно зарегистрировать независимо с разных кошельков.")

    heading("2. Постановка задачи и обоснование выбора решения")
    para("В проекте два сценария. Отправитель выбирает файл, подключает кошелёк и подписывает регистрацию. "
         "Получатель выбирает свою копию, вводит ожидаемый адрес отправителя и запускает проверку. "
         "Для чтения записи подключать кошелёк не требуется.")
    para("Хеш SHA-256 вычисляется по байтам файла в браузере. Если содержимое меняется при редактировании "
         "или пересохранении, меняется и проверяемый хеш. Контракту достаточно адреса и хеша, чтобы найти запись "
         "и сообщить номер блока. Передавать в сеть имя или содержимое PDF не нужно.")
    para("Общий реестр нужен, чтобы получатель мог сам прочитать запись в сети и сверить номер блока. "
         "Контракт связывает хеш с адресом подписавшего транзакцию и запрещает повторную запись той же пары. "
         "При этом для проверки не нужен доступ к компьютеру отправителя.")
    para("Запись подтверждает совпадение файла с регистрацией указанного кошелька. "
         "Адрес для сверки получатель узнаёт у отправителя отдельно. Из одной записи нельзя установить личность владельца кошелька.", "note")
    new_page()

    heading("3. Проектирование и реализация DApp")
    heading("3.1. Архитектура и движение данных", level=1)
    para("Интерфейс собран на Next.js и Scaffold-ETH-2. Он использует Web Crypto для хеширования и wagmi с viem "
         "для обращения к контракту. Запись проходит через кошелёк, а запрос чтения отправляется напрямую к узлу Hardhat.")
    story.append(Spacer(1, 5))
    story.append(architecture())
    para("Рисунок 1 — Регистрация и проверка PDF в локальной сети", "caption")
    para("При записи контракт берёт адрес из подписанной транзакции. При проверке интерфейс передаёт адрес, "
         "который указал получатель. В обоих случаях контракт работает с хешем как с 32-байтовым значением.")
    para("Стенд запускает Hardhat и веб-приложение в Docker. После развёртывания Scaffold-ETH-2 создаёт "
         "описание ABI и адрес контракта для интерфейса. Записи в учебной сети доступны до остановки стенда.")
    para("Веб-интерфейс — localhost:3000.<br/>Локальный RPC — 127.0.0.1:8545, идентификатор сети — 31337.", "note")
    new_page()

    heading("3.2. Смарт-контракт PdfRegistry", level=1)
    para("Ключ записи состоит из адреса отправителя и хеша. Значение — номер блока регистрации. "
         "Функция <b>registerPdf</b> проверяет, что хеш ненулевой и этот кошелёк ещё не регистрировал такую версию. "
         "После записи контракт создаёт событие <b>PdfRegistered</b>.")
    contract = (ROOT / "packages/hardhat/contracts/PdfRegistry.sol").read_text(encoding="utf-8")
    story.append(CodeListing(contract))
    para("Листинг 1 — Контракт PdfRegistry из проекта", "caption")
    para("Функция <b>getRegistration</b> возвращает признак наличия записи и номер блока. "
         "При отсутствии записи возвращаются false и 0. Повторный вызов записи с той же парой отклоняется "
         "до изменения состояния, поэтому номер первой регистрации сохраняется.")
    new_page()

    heading("3.3. Интерфейс регистрации и проверки", level=1)
    para("<b>Подключение кошелька.</b> В локальной сети доступен учебный Burner Wallet. "
         "Чтобы выбрать MetaMask, нужно открыть меню адреса, отключить текущий кошелёк и нажать "
         "«Подключить кошелёк». Для оплаты газа в Hardhat кнопка «+1 тестовый ETH» пополняет баланс.")
    para("<b>Регистрация.</b> На странице «Регистрация» отправитель выбирает файл и видит его SHA-256. "
         "После подтверждения в кошельке форма ждёт квитанцию. Она сообщает об успехе, когда в квитанции "
         "есть событие от нужного контракта с тем же адресом и хешем.")
    para("<b>Проверка.</b> На странице «Проверка» получатель вводит адрес отправителя и выбирает PDF. "
         "При совпадении интерфейс показывает номер блока регистрации. Отсутствие записи отображается отдельно "
         "от ошибки соединения с узлом. Когда пользователь меняет файл или адрес, прежний результат сбрасывается.")
    para("Приложение принимает файлы до 20 МБ и проверяет сигнатуру PDF. Хеширование выполняется локально. "
         "Если PDF повреждён только внутри и по-прежнему содержит сигнатуру, приложение сверит его байты как обычно.")
    para("Если транзакция отправлена, но квитанция не получена вовремя, интерфейс предлагает сверить запись "
         "на странице проверки. Повторная регистрация с того же кошелька не перезаписывает существующий результат.", "note")
    new_page()

    heading("4. Тестирование смарт-контракта и интерфейса")
    para("Контракт проверяется в изолированной сети Hardhat. Для проверки интерфейса в Chromium "
         "используется отдельное развёртывание контракта, доступное через локальный узел.")
    for name, detail in (
        ("Запись и событие", "после регистрации читается тот же номер блока, а событие содержит адрес и хеш."),
        ("Ошибочные данные", "нулевой хеш и повтор записи для того же адреса отклоняются. Другой кошелёк может зарегистрировать тот же хеш отдельно."),
        ("Две записи в одном блоке", "для одинаковой пары проходит ровно одна из двух транзакций."),
        ("Браузер и интерфейс", "браузерный сценарий открывает обе страницы и проверяет регистрацию, совпадение, отсутствие записи и отказ для файла без сигнатуры PDF. Статические проверки покрывают локальное чтение PDF и сообщения формы."),
    ):
        para(f"<b>{name}.</b> {detail[0].upper() + detail[1:]}", "step")

    if not args.test_result:
        para("<b>Что подтверждено.</b> В Docker завершились компиляция Solidity, генерация ABI, проверка типов и сборка Next.js. "
             "Запуск перечисленных тестов и ручная проверка кошелька пока не зафиксированы.", "note")
    else:
        para(escape(args.test_result), "note")
        para("На рисунках 2–4 показаны регистрация и две проверки в локальной сети. "
             "Для регистрации использован " + escape(args.wallet_method) + ".")
    new_page()

    heading("5. Результаты работы и пример использования")
    para("В примере проверяются две версии файла report.pdf. На всех трёх шагах используется один адрес отправителя.")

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
            file = grayscale_image(args.evidence_dir / (name + ".png"))
            width, height = ImageReader(file).getSize()
            file.seek(0)
            scale = min((158 * mm) / width, (149 * mm) / height)
            story.append(KeepTogether([
                Image(file, width * scale, height * scale, hAlign="CENTER"),
                Paragraph(f"Рисунок {index} — {caption}", styles["caption"]),
                Paragraph(outcome, styles["body"]),
            ]))
            if index == 2:
                para("Хеш PDF вычисляется до отправки транзакции. Хеш самой транзакции показан под номером блока. "
                     "Для сверки получателю нужны файл и адрес отправителя.")
            if index == 3:
                para("Адрес скопирован через меню кошелька до его отключения. Получатель открыл страницу "
                     "«Проверка», вставил адрес и выбрал исходный файл. На снимке видна кнопка «Подключить "
                     "кошелёк» — запрос выполнен без подписи получателя.")
                para("Номер блока совпал с номером на рисунке 2. Запрос прочитал исходную запись, "
                     "новая транзакция при этом не создавалась.", "note")

    heading("6. Заключение")
    para("Приложение сверяет содержимое PDF с записью указанного отправителя. Регистрация опирается на "
         "подписанную транзакцию, а проверка выполняется по хешу и адресу. Это позволяет передавать файл обычным "
         "способом и отдельно проверять его по записи в локальной сети.")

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
