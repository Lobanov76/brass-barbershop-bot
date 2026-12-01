# Пересобирает все анимации экранов из фото в assets\src.
# Запуск: powershell -File render_all.ps1 -Python <путь к python с numpy, pillow, imageio-ffmpeg>
param([string]$Python = "python")
$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"
$a = $PSScriptRoot
$t = Join-Path $a "..\tools\animate.py"
$common = @("--static", "--seconds", "8")

$screens = @(
    @("welcome",  "welcome",  "Brass Barbershop · Ташкент", "Добро\nпожаловать",   "Запись за 30 секунд\nAI-администратор 24/7"),
    @("services", "services", "Brass · услуги",             "Услуги\nи цены",      "Мытьё и укладка\nуже включены"),
    @("masters",  "masters",  "Brass · мастера",            "Кто вас\nподстрижёт?", "Азиз · Тимур · Даниил"),
    @("time",     "time",     "Запись онлайн",              "Удобное\nвремя",      "Только свободные окна"),
    @("time",     "reminder", "Напоминание",                "Ждём\nвас скоро",     "Кофе будет готов"),
    @("booked",   "confirm",  "Почти готово",               "Проверим\nзапись?",   "Один клик — и место ваше"),
    @("booked",   "booked",   "Запись подтверждена",        "Вы\nзаписаны",        "Кресло и кофе ждут вас"),
    @("my",       "my",       "Личный кабинет",             "Мои\nзаписи",         "Отмена и перенос\nв один клик"),
    @("location", "location", "Мирабадский район",          "Как нас\nнайти",      "Шота Руставели, 12\nПарковка у входа"),
    @("ask",      "ask",      "AI-администратор",           "Спросите\nчто угодно", "Отвечаю сразу, 24/7\nRU · UZ · EN"),
    @("thanks",   "thanks",   "Спасибо за визит",           "Как вам\nрезультат?", "Одна оценка —\nи мы станем лучше")
)
foreach ($s in $screens) {
    & $Python $t "$a\src\$($s[0]).png" "$a\$($s[1]).mp4" @common --kicker $s[2] --title $s[3] --subtitle $s[4]
}
& $Python $t "$a\src\welcome.png" "$a\botfather\description.mp4" @common --width 640 --height 360 `
    --kicker "Ташкент · с 10:00 до 21:00" --title "Brass\nBarbershop" --subtitle "Запись за 30 секунд"
