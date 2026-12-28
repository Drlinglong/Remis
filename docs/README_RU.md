<div align="center">

  <img src="../website/public/assets/remis-logo.png" width="88" alt="Логотип Project Remis">

  <h1>Project Remis</h1>
  <p><strong>Перевод игровых модов с помощью ИИ</strong></p>
  <p><a href="README_ZH.md">简体中文</a> · <a href="../README.md">English</a> · Русский</p>

</div>

Понравился мод, но у него нет русского перевода? Импортируйте его в Remis и переведите все файлы локализации в одном проекте. Remis передаёт модели игровые термины из глоссария, проверяет переменные и теги, а при обновлении мода использует готовый перевод для строк, которые остались прежними.

<p align="center">
  <a href="https://github.com/Drlinglong/Remis/releases/latest"><strong>Скачать для Windows</strong></a> ·
  <a href="https://drlinglong.github.io/Remis/codex/?lang=ru"><strong>Использовать с ИИ-агентом</strong></a> ·
  <a href="https://drlinglong.github.io/Remis/?lang=ru#example"><strong>Посмотреть пример на сайте</strong></a>
</p>

## Поддерживаемые игры

<table align="center">
  <tr>
    <td align="center"><a href="https://store.steampowered.com/app/529340/"><img src="assets/games/victoria-3.jpg" width="48" height="48" alt="Victoria 3"></a><br><sub>Victoria 3</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/281990/"><img src="assets/games/stellaris.jpg" width="48" height="48" alt="Stellaris"></a><br><sub>Stellaris</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/236850/"><img src="assets/games/europa-universalis-iv.jpg" width="48" height="48" alt="Europa Universalis IV"></a><br><sub>Europa Universalis IV</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/394360/"><img src="assets/games/hearts-of-iron-iv.jpg" width="48" height="48" alt="Hearts of Iron IV"></a><br><sub>Hearts of Iron IV</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/1158310/"><img src="assets/games/crusader-kings-iii.jpg" width="48" height="48" alt="Crusader Kings III"></a><br><sub>Crusader Kings III</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="https://store.steampowered.com/app/3450310/"><img src="assets/games/europa-universalis-v.jpg" width="48" height="48" alt="Europa Universalis V"></a><br><sub>Europa Universalis V</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/3215050/"><img src="assets/games/surviving-mars-relaunched.jpg" width="48" height="48" alt="Surviving Mars: Relaunched"></a><br><sub>Surviving Mars: Relaunched</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/4348910/"><img src="assets/games/probably-stolen.jpg" width="48" height="48" alt="Probably Stolen"></a><br><sub>Probably Stolen</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/294100/"><img src="assets/games/rimworld.jpg" width="48" height="48" alt="RimWorld"></a><br><sub>RimWorld · Preview</sub></td>
    <td align="center"><a href="https://store.steampowered.com/app/108600/"><img src="assets/games/project-zomboid.jpg" width="48" height="48" alt="Project Zomboid"></a><br><sub>Project Zomboid · Preview</sub></td>
  </tr>
</table>

## Как выглядит перевод в Victoria 3

В демомоде «Последний римлянин» игра подставляет название страны во время события, а теги выделяют игровые термины. Ниже — адаптированный фрагмент пятого события из демо. Глоссарий задаёт написание имени 蕾姆丝 как Remis.

| | Текст |
| --- | --- |
| Китайский оригинал, адаптированный фрагмент | 在蕾姆丝的建议下，`[Root.GetCountry.GetName]`的军队已装备`#r 希腊火#!`。 |
| Английский перевод | At Remis’s suggestion, `[Root.GetCountry.GetName]` has armed its troops with `#r Greek Fire#!`. |
| Как может выглядеть строка в игре | At Remis’s suggestion, **Greece** has armed its troops with *Greek Fire*. |

В демо на сайте можно открыть полные записи двух событий и посмотреть, как в них подставляются примерные имена. На снимке видны оригинал, черновик ИИ и итоговый перевод другого события того же демомода. [Интерактивный пример](https://drlinglong.github.io/Remis/?lang=ru#example)

<p align="center">
  <img src="../website/public/assets/review-en.png" width="88%" alt="Вычитка события Victoria 3 в Remis: оригинал, черновик ИИ и итоговый перевод">
</p>

## Что помогает в работе с модом

### Переводите только изменения

При обновлении Remis сравнивает версии исходного текста и повторно использует подходящие переводы. Например, если из 1 000 записей 26 изменились, а 12 добавились, новые переводы нужны для 38 строк. Остальные 962 можно взять из предыдущей версии. [Инкрементальное обновление](https://drlinglong.github.io/Remis/features/?lang=ru#incremental)

### Сохраняйте игровые термины

В разделе **Качество и терминология → Управление глоссарием** можно отредактировать встроенный словарь, импортировать свои термины или завести отдельный словарь для мода. Для Victoria 3 и Stellaris есть словари сообщества. Справочные словари Surviving Mars и Probably Stolen составлены по официальным переводам. [Руководство по глоссариям (на китайском)](zh/user-guides/glossary.md)

### Вычитывайте перед установкой

Сравните оригинал, черновик ИИ и итоговый текст рядом. По результатам проверки можно найти потерянные переменные и повреждённые теги, исправить строки вручную и повторить проверку перед экспортом. [Подробнее о вычитке](https://drlinglong.github.io/Remis/features/?lang=ru#review)

[Все возможности](https://drlinglong.github.io/Remis/features/?lang=ru) · [Языковые слоты](en/user-guides/shell-languages.md) · [Архив проекта](en/user-guides/project-archive.md) · [Подготовка публикации в Steam Workshop](https://drlinglong.github.io/Remis/features/?lang=ru#workshop)

## Быстрый старт

1. Скачайте и запустите [установщик Remis для Windows](https://github.com/Drlinglong/Remis/releases/latest). Интерфейс доступен на русском.
2. Откройте **Настройки → Настройки API** и выберите сервис, например OpenAI, Gemini, DeepSeek или OpenRouter. Для облачных сервисов обычно нужен ключ API, а запросы могут быть платными. Можно подключить локальную модель через Ollama или совместимый с OpenAI сервер.
3. Создайте проект, импортируйте мод и выберите исходный и целевой языки. Для первого запуска можно взять встроенный демомод Victoria 3, Stellaris или Europa Universalis V.
4. Запустите перевод, проверьте предупреждения и вычитайте результат.
5. Экспортируйте перевод и подключите его по инструкции для своей игры. В лаунчере Paradox включите исходный мод и мод с переводом. Мод с переводом должен загружаться после исходного.

Если вы хотите сообщить о проблеме с переводом, откройте **Настройки → Обслуживание системы → Экспортировать диагностический архив**. Проверьте содержимое ZIP-архива перед отправкой.

[Руководство для начинающих](https://drlinglong.github.io/Remis/guide/?lang=ru) · [Частые вопросы (на английском)](en/user-guides/faq.md) · [Что делать с дублирующими файлами локализации (на китайском)](zh/user-guides/fake-localization.md)

## Поручите работу ИИ-агенту

Запустите Remis и передайте Codex или Claude Code запрос настройки со страницы для агента. Затем укажите папку мода и нужный язык. Агент может изучить проект и показать план. Вы подтверждаете платный перевод, исправления с вызовом модели, экспорт, установку и перезапись. Ключ API вводится в настройках Remis.

> Проверь, что изменилось в этом моде для Victoria 3. Покажи, какие русские переводы можно использовать повторно и что придётся перевести. Пока не запускай платные запросы.

[Настроить ИИ-агента](https://drlinglong.github.io/Remis/codex/?lang=ru) · [Другие примеры запросов](https://drlinglong.github.io/Remis/codex/?lang=ru#examples)

## Возможности и ограничения по играм

- **Surviving Mars: Relaunched.** Remis подготавливает проект из FPK и экспортирует многоязычный пакет перевода или отдельную копию мода. Публикация в Steam Workshop выполняется вручную через Mod Editor. Встроенный справочный глоссарий охватывает девять целевых языков, включая русский, немецкий и упрощённый китайский. [Руководство (на английском)](en/user-guides/surviving-mars.md)
- **Probably Stolen.** В установщик входит редактируемый глоссарий `probably_stolen` с 851 термином-кандидатом на восьми языках. Начиная с v3.7.0, агент может импортировать штатные CSV и поддерживаемые тексты из DLL, а также подготовить отдельный языковой пакет. Включайте этот пакет вместе с исходным модом. [Руководство по языковым пакетам (на китайском)](zh/user-guides/probably-stolen.md) · [Инструкция агента (на английском)](../.agents/skills/remis-agent/references/probably-stolen.md)
- **Victoria 3.** Начиная с v3.7.0, при вычитке можно читать перевод с примерами значений переменных. В разделе **Инструменты** можно просматривать поддерживаемые окна игры и модов. Итоговую вёрстку проверяйте в игре. [Руководство по предпросмотру (на китайском)](zh/user-guides/vic3-preview.md)
- **RimWorld и Project Zomboid.** Адаптеры в статусе Preview. Сгенерированные пакеты требуют проверки в самой игре. [Руководство по играм и форматам (на китайском)](zh/user-guides/multi-game-localization.md)

## Дополнительные задачи через Agent API

- **Облачный Batch через OpenAI или OpenRouter.** Посмотрите состав задания и версию глоссария перед отправкой. После того как провайдер примет задание и Remis сохранит его идентификатор, компьютер можно выключить. Получите результаты после перезапуска, проверьте их и отдельно подтвердите применение. [Руководство по Batch (на английском)](../.agents/skills/remis-native-batch/SKILL.md)
- **Преобразование вариантов китайского текста.** Укажите правила замены и защищённые термины, затем просмотрите результат перед применением. Remis запрашивает разрешение перед отправкой текста онлайн-сервису. [Руководство по преобразованию (на английском)](../.agents/skills/remis-chinese-conversion/SKILL.md)

Внешний агент обращается к локальному API Remis. Он проверяет запущенную версию через `/api/agent/preflight` и уточняет доступные действия через `/api/agent/capabilities`. Встроенный Remis Copilot отвечает на вопросы о приложении и помогает выполнять поддерживаемые действия с проектом. [Agent API Quickstart (на английском)](en/developer/agent-api-quickstart.md)

## Как устроен Remis

Проект, глоссарии, черновики, история перевода и контрольные точки хранятся на компьютере пользователя. Модель получает текст и сведения, нужные для перевода. Remis проверяет структуру результата, сохраняет результаты проверки и показывает, какие строки нужно исправить или вычитать.

Настольное приложение использует Tauri и React. Сервисы импорта, перевода, проверки и восстановления задач работают на FastAPI и хранят состояние в SQLite. [Инженерные схемы](https://drlinglong.github.io/Remis/engineering/?lang=ru) · [Оценка моделей Aventine](https://drlinglong.github.io/remis-aventine/) · [Документация проекта](documentation-center.md)

## Обратная связь и лицензия

Предложения, отчёты об ошибках и примеры модов можно оставить в [GitHub Issues](https://github.com/Drlinglong/Remis/issues). Если Remis помог вам выпустить перевод в Steam Workshop, упоминание проекта и ссылка на репозиторий приветствуются.

Исходный код распространяется по [AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html). Словари и документация распространяются по [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.ru).
