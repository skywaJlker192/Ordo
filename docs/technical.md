# Техническая документация Ordo

## Назначение

Ordo — приложение на Python для разбора архивов, сортировки файлов по правилам и автоматизации действий. Графический интерфейс использует PyQt5. Журнал хранится в SQLite. Для конвертации требуется локальный LibreOffice.

## Структура

- `ordo/` — ядро, конфигурация и консольные команды.
- `ordo/gui/` — интерфейс на PyQt5.
- `ordo/presets/` — исходный пресет правил JSON.
- `examples/` — демонстрационные данные.
- `tests/` — автоматические проверки pytest.
- `packaging/` — значок, точка входа и сборка Windows.
- `.github/workflows/` — проверки и сборка на GitHub Actions.

## Поток обработки архива

`plan_archive(source_root, destination_root)` читает исходный каталог рекурсивно и возвращает `ArchivePlan`. План содержит элементы `ArchiveItem` с исходным путём, типом, датой, размером, хешем, ссылкой на дубль и путём назначения. Свойства `copies` и `duplicates` разделяют элементы плана. После подтверждения `apply_archive_plan(plan)` копирует файлы и возвращает пути результата. Исходные файлы сохраняются.

```python
from pathlib import Path
from ordo.archive import plan_archive, apply_archive_plan

plan = plan_archive(Path("archive-demo"), Path("archive-result"))
print(len(plan.items), len(plan.duplicates))
for item in plan.copies:
    print(item.source, item.destination)
# После проверки и подтверждения плана:
# copied = apply_archive_plan(plan)
```

## Поток обычной сортировки

`scan(folder)` возвращает подходящие файлы непосредственно в папке. `plan_files` сопоставляет контекст файла с правилами и формирует операции. `apply_plan` выполняет операции и записывает их в журнал. `undo_batch` отменяет выбранный пакет или последний активный.

## Параметры конфигурации

В JSON раздел `watch` содержит `folder` (путь) и `settle_seconds` (время ожидания стабильного файла). Раздел `rules` содержит имя, список `conditions`, список `actions`, режим `match` (all/any), флаги `enabled` и `stop`. Действия `move` и `copy` используют `to`, `rename` использует `template`, `trash` помещает файл в корзину Ordo.

Поля условий: `name`, `stem`, `ext`, `real_ext`, `type`, `path`, `size`, `age_days`, `mismatch`. Строковые операции включают equals, contains, startswith, endswith, regex и отрицания. Числовые операции включают gt, gte, lt, lte. Шаблоны путей поддерживают `{name}`, `{stem}`, `{ext}`, `{real_ext}`, `{type}`, `{year}`, `{month}`, `{day}`, `{size_mb}`.

```json
{
  "name": "Документы",
  "match": "all",
  "enabled": true,
  "stop": true,
  "conditions": [{"field": "type", "op": "equals", "value": "document"}],
  "actions": [{"do": "move", "to": "Документы/{year}-{month}"}]
}
```

## Основные функции и параметры

| Функция | Параметры и результат |
|---|---|
| `plan_archive` | `source_root` — исходная папка, `destination_root` — отдельная папка результата. Возвращает план без записи. |
| `apply_archive_plan` | `plan` — проверенный план. Копирует файлы, возвращает пути копий. |
| `scan` | `folder` — папка для обычной сортировки. Возвращает список подходящих файлов без рекурсии. |
| `plan_files` | `files` — файлы, `rules` — правила, `base` — база относительных путей, `now` — время для расчёта возраста, `reserved` — занятые пути. Возвращает список PlannedOp. |
| `apply_plan` | `ops` — операции, `journal` — журнал, `source` — источник запуска. Возвращает ApplyResult с числом выполненных операций и ошибками. |
| `undo_batch` | `journal` — журнал, `batch_id` — номер пакета или None для последнего. Возвращает UndoResult или None. |
| `parse_config` | `data` — словарь JSON. Проверяет структуру и возвращает Config. При ошибке возбуждает ConfigError. |
| `load_raw` / `save_raw` | `path` — файл JSON, `data` — сохраняемый словарь. Сохранение проверяет конфигурацию и создаёт резервную копию. |
| `detect` | `path` — путь к файлу. Возвращает FileKind с категорией и расширением. |
| `run_actions` | `actions` — список действий, `env` — окружение выполнения, `now` — время. Возвращает RunResult. |
| `conversion_formats` | `path` — исходный файл. Возвращает доступные для его расширения форматы. |
| `Journal` | `db_path` — путь к SQLite. Методы begin_batch, record, history и close создают пакет, записывают операции, читают историю и закрывают соединение. |
| `Watcher` | `config` — конфигурация, `journal` — журнал, `log` — функция сообщений, `poll` — интервал проверки, `on_batch` — обработчик результата. run запускает наблюдение, stop останавливает его. |

## Модули и интерфейсы

Ниже приведены сигнатуры функций и методов. Параметры с `self` относятся к экземпляру класса, параметры с `cls` к классу. Имена с подчёркиванием обозначают внутренние методы.

### `examples/make_archive_demo.py`

Генерация набора из 30 файлов для демонстрации разбора.

```python
def build_demo(root: Path) -> int:
def main() -> int:
```

### `ordo/archive.py`

Планирование и копирование архива в отдельный каталог. Группировка по типу и месяцу изменения, поиск одинакового содержимого по SHA-256.

```python
class ArchiveItem:
class ArchivePlan:
def copies(self) -> Tuple[ArchiveItem, ...]:
def duplicates(self) -> Tuple[ArchiveItem, ...]:
def _digest(path: Path, chunk_size: int = 1024 * 1024) -> str:
def _inside(path: Path, root: Path) -> bool:
def _unique_path(path: Path, reserved: set[Path]) -> Path:
def plan_archive(source_root: Path, destination_root: Path) -> ArchivePlan:
def apply_archive_plan(plan: ArchivePlan) -> Tuple[Path, ...]:
```

### `ordo/autostart.py`

Чтение и изменение автозапуска Ordo на поддерживаемой платформе.

```python
def supported() -> bool:
def command() -> str:
def is_enabled() -> bool:
def set_enabled(on: bool) -> None:
```

### `ordo/cli.py`

Разбор аргументов командной строки и запуск команд приложения.

```python
def plural(n: int, one: str, few: str, many: str) -> str:
def human_size(n: float) -> str:
def _rel(p: Path, base: Path) -> str:
def _targets(cfg: Config, folder: Optional[str]) -> List[WatchSpec]:
def _print_plan(ops: List[PlannedOp], base: Path, total_files: int) -> None:
def _journal() -> Journal:
def cmd_archive_review(args) -> int:
def cmd_init(args) -> int:
def cmd_preview(args, cfg: Config) -> int:
def cmd_run(args, cfg: Config) -> int:
def cmd_watch(args, cfg: Config) -> int:
def cmd_undo(args) -> int:
def cmd_history(args) -> int:
def cmd_stats(args) -> int:
def cmd_empty_trash(args) -> int:
def cmd_gui(args) -> int:
def build_parser() -> argparse.ArgumentParser:
def main(argv: Optional[List[str]] = None) -> int:
```

### `ordo/conditions.py`

Контекст файла, разбор размеров и проверка условий правил.

```python
def parse_size(value: Any) -> int:
class FileContext:
def from_path(cls, path: Path, now: float) -> "FileContext":
def get(self, field: str) -> Any:
class Condition:
def from_dict(cls, raw: Any, where: str) -> "Condition":
def test(self, ctx: FileContext) -> bool:
```

### `ordo/config_io.py`

Загрузка, проверка и сохранение JSON-конфигурации.

```python
def default_config() -> Dict[str, Any]:
def load_raw(path: Path) -> Dict[str, Any]:
def save_raw(path: Path, data: Dict[str, Any]) -> None:
def ensure_config(path: Path) -> Dict[str, Any]:
def validate_scenario(raw: Dict[str, Any]) -> Optional[str]:
def validate_rule(raw: Dict[str, Any]) -> Optional[str]:
def missing_preset_rules(raw: Dict[str, Any]) -> list:
```

### `ordo/describe.py`

Преобразование правил и сценариев в понятные пользователю описания.

```python
def describe_trigger(t: Dict[str, Any]) -> str:
def describe_step(a: Dict[str, Any]) -> str:
def describe_scenario(sc: Dict[str, Any]) -> Tuple[str, str]:
def ops_for(field: str) -> List[str]:
def _quote_values(value: Any) -> str:
def describe_condition(c: Dict[str, Any]) -> str:
def describe_action(a: Dict[str, Any]) -> str:
def describe_rule(rule: Dict[str, Any]) -> Tuple[str, str]:
```

### `ordo/engine.py`

Построение и применение операций сортировки, журналирование и откат.

```python
class PlannedOp:
class ApplyResult:
class UndoResult:
def is_candidate_name(path: Path) -> bool:
def scan(folder: Path) -> List[Path]:
def _values(ctx: FileContext) -> Dict[str, object]:
def _same_file(a: Path, b: Path) -> bool:
def _unique(dst: Path, reserved: Set[Path], current: Path) -> Path:
def taken(p: Path) -> bool:
def _dest_dir(text: str, base: Path) -> Path:
def apply_plan(ops: List[PlannedOp], journal: Journal, source: str = "run") -> ApplyResult:
def _remove_empty_dirs(start: Path, stop_at: Path) -> None:
def undo_batch(journal: Journal, batch_id: Optional[int] = None) -> Optional[UndoResult]:
def empty_trash(older_than_days: int) -> int:
```

### `ordo/errors.py`

Тип исключения для ошибок конфигурации.

```python
class ConfigError(Exception):
```

### `ordo/filetypes.py`

Определение категории файла по расширению и содержимому.

```python
class FileKind:
def kind_from_ext(ext: str) -> str:
def same_ext(a: str, b: str) -> bool:
def _sniff(head: bytes, ext: str) -> Optional[Tuple[str, str]]:
def detect(path: Path) -> FileKind:
```

### `ordo/gui/app.py`

Запуск QApplication и главного окна.

```python
def _ping_running_instance() -> bool:
def _listen_for_pings(window: MainWindow) -> QLocalServer:
def on_connect() -> None:
def main(argv: Optional[List[str]] = None) -> int:
```

### `ordo/gui/archive_preview.py`

Просмотр плана архива и подтверждение копирования.

```python
class ArchivePreviewDialog(QDialog):
def __init__(self, plan: ArchivePlan, parent=None):
def _filter_rows(self, text: str) -> None:
def _apply(self) -> None:
```

### `ordo/gui/automation.py`

Связь сценариев с таймером, буфером обмена и клавишами.

```python
class AutomationEngine(QObject):
def __init__(self, state: AppState, parent: Optional[QObject] = None):
def start(self) -> None:
def stop(self) -> None:
def reload(self) -> None:
def _stop_listener(self) -> None:
def _key(index: int, sc: Scenario) -> str:
def run(self, scenario: Union[Scenario, dict], announce: bool = False) -> Optional[RunResult]:
def tick(self, now: Optional[datetime] = None) -> None:
def _on_hotkey(self, hid: int) -> None:
def _on_hotkey_failed(self, _hid: int, keys: str) -> None:
def _on_clipboard(self) -> None:
def _notify(self, text: str) -> None:
def _open(self, target: str) -> None:
def _sort(self, folder: str) -> None:
```

### `ordo/gui/blocks.py`

Редактируемые блоки сценариев и их сериализация.

```python
def _block_qss() -> str:
class HotkeyEdit(QLineEdit):
def __init__(self, keys: str = ""):
def keyPressEvent(self, e) -> None:
class Block(QWidget):
def __init__(self) -> None:
def word(self, text: str) -> QLabel:
def field(self, widget: QWidget, stretch: int = 0) -> QWidget:
def watch(self, signal) -> None:
def small_button(self, text: str, tip: str, on_click) -> QPushButton:
def finish(self) -> None:
def to_dict(self) -> Dict[str, Any]:
def _shape(self) -> QPainterPath:
def paintEvent(self, _e) -> None:
def mousePressEvent(self, e) -> None:
def mouseMoveEvent(self, e) -> None:
def mouseReleaseEvent(self, e) -> None:
def _drag(self, hotspot: QPoint) -> None:
class HotkeyBlock(Block):
def __init__(self, data: Optional[dict] = None):
def to_dict(self) -> Dict[str, Any]:
class ScheduleBlock(Block):
def __init__(self, data: Optional[dict] = None):
def _sync(self, *_a) -> None:
def to_dict(self) -> Dict[str, Any]:
class ClipboardBlock(Block):
def __init__(self, data: Optional[dict] = None):
def to_dict(self) -> Dict[str, Any]:
class StartupBlock(Block):
def __init__(self, data: Optional[dict] = None):
def to_dict(self) -> Dict[str, Any]:
class _TextActionBlock(Block):
def __init__(self, data: Optional[dict] = None):
def _extra(self) -> None:
class SortBlock(_TextActionBlock):
def _extra(self) -> None:
def _browse(self) -> None:
def to_dict(self) -> Dict[str, Any]:
class OpenBlock(_TextActionBlock):
def _extra(self) -> None:
def _browse(self) -> None:
def to_dict(self) -> Dict[str, Any]:
class NotifyBlock(_TextActionBlock):
def to_dict(self) -> Dict[str, Any]:
class CopyTextBlock(_TextActionBlock):
def to_dict(self) -> Dict[str, Any]:
class ClipTransformBlock(Block):
def __init__(self, data: Optional[dict] = None):
def to_dict(self) -> Dict[str, Any]:
def make_block(data: Dict[str, Any]) -> Optional[Block]:
class BlockStack(QWidget):
def __init__(self) -> None:
def _offset(self) -> int:
def set_hat(self, block: Block) -> None:
def add_block(self, block: Block, index: Optional[int] = None) -> None:
def remove_block(self, block: Block) -> None:
def move_block(self, block: Block, index: int) -> None:
def trigger(self) -> Dict[str, Any]:
def to_actions(self) -> List[Dict[str, Any]]:
def _payload(e) -> Optional[dict]:
def _index_at(self, y: int) -> int:
def _show_line(self, index: int) -> None:
def dragEnterEvent(self, e) -> None:
def dragMoveEvent(self, e) -> None:
def dragLeaveEvent(self, _e) -> None:
def dropEvent(self, e) -> None:
class PaletteItem(QFrame):
def __init__(self, kind: str, type_id: str, category: str, text: str):
def paintEvent(self, _e) -> None:
def enterEvent(self, _e) -> None:
def leaveEvent(self, _e) -> None:
def mousePressEvent(self, e) -> None:
def mouseMoveEvent(self, e) -> None:
def mouseReleaseEvent(self, e) -> None:
class Palette(QWidget):
def __init__(self) -> None:
```

### `ordo/gui/dashboard.py`

Главная страница со статистикой и действиями.

```python
def clear_layout(layout) -> None:
class DashboardPage(QWidget):
def _sync_watch(self, *_a) -> None:
def _icon(self, name: str):
def refresh(self) -> None:
def _row(self, r) -> QWidget:
```

### `ordo/gui/fmt.py`

Форматирование времени, чисел и путей.

```python
def ago(ts: float) -> str:
def number(n: int) -> str:
def tail(path, parts: int = 2) -> str:
```

### `ordo/gui/folders_page.py`

Настройка папок слежения.

```python
class FoldersPage(QWidget):
def rebuild(self) -> None:
def _card(self, i: int, spec: dict) -> QFrame:
def _save(self, folders) -> None:
def _set_wait(self, i: int, seconds: int) -> None:
def _add(self) -> None:
def _remove(self, i: int) -> None:
```

### `ordo/gui/history_page.py`

Просмотр и отмена пакетов операций.

```python
class HistoryPage(QWidget):
def __init__(self, state: AppState, parent: Optional[QWidget] = None):
def refresh(self) -> None:
def _load_children(self, item: QTreeWidgetItem) -> None:
def _current_batch(self) -> Optional[int]:
def _sync_buttons(self) -> None:
def _undo_selected(self) -> None:
def _undo_last(self) -> None:
```

### `ordo/gui/icons.py`

Отрисовка значков интерфейса.

```python
def _render(svg: str, px: int) -> QPixmap:
def pixmap(name: str, color: str = "#8A93A6", size: int = 18, stroke: float = 2.0) -> QPixmap:
def save_png(name: str, color: str, size: int, path: str, stroke: float = 2.4) -> None:
def logo_pixmap(size: int = 64, dot: Optional[str] = None) -> QPixmap:
def app_icon(dot: Optional[str] = None) -> QIcon:
```

### `ordo/gui/main_window.py`

Навигация по страницам, запуск поиска и разбора.

```python
class Toast(QLabel):
def __init__(self, parent: QWidget):
def show_message(self, text: str, kind: str = "info") -> None:
def reposition(self) -> None:
def _scroll_page(page: QWidget) -> QScrollArea:
class MainWindow(QMainWindow):
def __init__(self, state: AppState, tray_available: bool = False):
def _build_sidebar(self) -> QWidget:
def _sync_watch(self, on: bool) -> None:
def go(self, index: int) -> None:
def review_archive(self) -> None:
def run_now(self, folder: Optional[Path] = None) -> None:
def radial_items(self) -> List[dict]:
def show_radial(self) -> None:
def quick_search(self) -> None:
def run_radial(self, item_id: str) -> None:
def show_and_raise(self) -> None:
def quit_app(self) -> None:
def resizeEvent(self, e) -> None:
def closeEvent(self, e) -> None:
```

### `ordo/gui/preview.py`

Предпросмотр операций обычной сортировки.

```python
class PreviewDialog(QDialog):
def __init__(self, plans: List[Plan], parent: Optional[QWidget] = None):
```

### `ordo/gui/quick_search.py`

Поиск по имени в выбранной папке и конвертация через LibreOffice.

```python
def office_converter() -> Optional[str]:
def conversion_formats(path: Path) -> Tuple[str, ...]:
class _SearchWorker(QThread):
def __init__(self, query: str, root: Path, parent=None):
def run(self) -> None:
class _ConvertWorker(QThread):
def __init__(self, source: Path, target_format: str, executable: str, parent=None):
def run(self) -> None:
class _ConversionDialog(QDialog):
def __init__(self, source: Path, parent=None):
def _convert(self) -> None:
def _finished(self, ok: bool, message: str) -> None:
class QuickSearchDialog(QDialog):
def __init__(self, roots: List[Path], parent: Optional[QWidget] = None):
def showEvent(self, event) -> None:
def keyPressEvent(self, event) -> None:
def _add_root(self) -> None:
def _save_extra_roots(self) -> None:
def _schedule_search(self, *_args) -> None:
def _search(self) -> None:
def _show_results(self, query: str, paths_found: List[Path]) -> None:
def _selected_path(self) -> Optional[Path]:
def _open_selected(self) -> None:
def _convert_selected(self) -> None:
```

### `ordo/gui/radial_menu.py`

Отрисовка и обработка выбора пункта радиального меню.

```python
def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
def _mix(a: QColor, b: QColor, t: float) -> QColor:
class RadialMenu(QWidget):
def __init__(self, parent: Optional[QWidget] = None):
def set_items(self, items: List[Dict[str, str]]) -> None:
def center(self) -> QPointF:
def popup(self, at: Optional[QPoint] = None) -> None:
def dismiss(self) -> None:
def _run_anim(self, a: float, b: float, ms: int, curve) -> None:
def _on_open(self, v) -> None:
def _on_anim_done(self) -> None:
def _check_far(self) -> None:
def _step(self) -> None:
def _sync_hover(self, pos: QPoint) -> None:
def mouseMoveEvent(self, e) -> None:
def mousePressEvent(self, e) -> None:
def keyPressEvent(self, e) -> None:
def event(self, e) -> bool:
def leaveEvent(self, _e) -> None:
def _choose(self, index: int) -> None:
def _sector_path(self, i: int, n: int, r_in: float, r_out: float) -> QPainterPath:
def paintEvent(self, _e) -> None:
```

### `ordo/gui/radial_settings.py`

Настройка сочетания клавиш и состава радиального меню.

```python
class RadialCard(Card):
def __init__(self, state: AppState):
def rebuild(self) -> None:
def _selected(self) -> List[str]:
def _sync_hint(self) -> None:
def _save(self) -> None:
def _try(self) -> None:
```

### `ordo/gui/rule_editor.py`

Редактор условий и действий правила.

```python
class ParamEdit(QLineEdit):
def focusInEvent(self, e) -> None:
class ConditionRow(QFrame):
def __init__(self, cond: Optional[Dict[str, Any]] = None, parent: Optional[QWidget] = None):
def _fill_ops(self, field: str, keep: Optional[str] = None) -> None:
def _fill_choice(self, field: str) -> None:
def _sync_widgets(self) -> None:
def _load(self, cond: Dict[str, Any]) -> None:
def to_dict(self) -> Dict[str, Any]:
def _on_field(self, *_args) -> None:
def _on_op(self, *_args) -> None:
def _emit(self, *_args) -> None:
class ActionRow(QFrame):
def __init__(self, action: Optional[Dict[str, Any]] = None, parent: Optional[QWidget] = None):
def _sync(self) -> None:
def _on_kind(self, *_a) -> None:
def _on_param_focus(self, widget=None) -> None:
def _browse(self) -> None:
def _emit(self, *_a) -> None:
def to_dict(self) -> Dict[str, Any]:
class RuleEditor(QDialog):
def __init__(self, rule: Optional[Dict[str, Any]] = None, parent: Optional[QWidget] = None):
def _add_condition(self, cond: Optional[Dict[str, Any]]) -> None:
def _remove_condition(self, row: ConditionRow) -> None:
def _remember_param(self, widget=None) -> None:
def _add_action(self, act: Optional[Dict[str, Any]]) -> None:
def _remove_action(self, row: ActionRow) -> None:
def _insert_placeholder(self, name: str) -> None:
def _collect(self) -> Dict[str, Any]:
def _refresh(self, *_a) -> None:
def _show_error(self, text: Optional[str]) -> None:
def _save(self) -> None:
```

### `ordo/gui/rules_page.py`

Список правил, изменение порядка и обмен JSON.

```python
def confirm(parent: QWidget, title: str, text: str, ok: str = "Да", danger: bool = False) -> bool:
def warn(parent: QWidget, text: str) -> None:
def _tag(text: str) -> QLabel:
class RuleCard(Card):
def __init__(self, index: int, rule: Dict[str, Any], total: int, h: Dict[str, Callable]):
class RulesPage(QWidget):
def __init__(self, state: AppState, parent: Optional[QWidget] = None):
def rebuild(self) -> None:
def _apply(self, rules: List[Dict[str, Any]]) -> bool:
def _toggle(self, i: int, on: bool) -> None:
def _move(self, i: int, delta: int) -> None:
def _edit(self, i: int) -> None:
def _add(self) -> None:
def _copy(self, i: int) -> None:
def _delete(self, i: int) -> None:
def _export(self) -> None:
def _import(self) -> None:
```

### `ordo/gui/scenario_editor.py`

Редактор и проверка сценария.

```python
class ScenarioEditor(QDialog):
def _load(self) -> None:
def _from_palette(self, kind: str, type_id: str) -> None:
def build(self) -> Dict[str, Any]:
def _problem(self, sc: Dict[str, Any]) -> Optional[str]:
def _show_error(self, text: str) -> None:
def _clear_error(self) -> None:
def _test(self) -> None:
def _save(self) -> None:
```

### `ordo/gui/scenarios_page.py`

Список сценариев, запуск и импорт.

```python
def _tag(text: str) -> QLabel:
class ScenarioCard(Card):
def __init__(self, index: int, sc: Dict[str, Any], h: Dict[str, Callable]):
class ScenariosPage(QWidget):
def __init__(self, state: AppState, automation, parent: Optional[QWidget] = None):
def rebuild(self) -> None:
def _apply(self, items: List[Dict[str, Any]]) -> bool:
def _toggle(self, i: int, on: bool) -> None:
def _run(self, i: int) -> None:
def _edit(self, i: int) -> None:
def _add(self) -> None:
def _copy(self, i: int) -> None:
def _delete(self, i: int) -> None:
def _templates_menu(self) -> None:
def _add_template(self, tpl: Dict[str, Any]) -> None:
def _export(self) -> None:
def _import(self) -> None:
def import_file(self, path: Path) -> None:
```

### `ordo/gui/settings_page.py`

Настройки поведения приложения и локальных данных.

```python
class _Option(QWidget):
def __init__(self, title: str, hint: str, checked: bool, enabled: bool = True):
class SettingsPage(QWidget):
def __init__(self, state: AppState, parent: Optional[QWidget] = None):
def refresh_trash(self) -> None:
def _open(self, path) -> None:
def _empty(self) -> None:
def _add_missing(self) -> None:
def _reset(self) -> None:
def _set_autostart(self, on: bool) -> None:
```

### `ordo/gui/state.py`

Общее состояние GUI, конфигурация, журнал и фоновые задачи.

```python
class _Task(QThread):
def __init__(self, fn: Callable[[], Any], parent: Optional[QObject] = None):
def run(self) -> None:
class _WatchThread(QThread):
def __init__(self, config: Config, parent: Optional[QObject] = None):
def run(self) -> None:
def stop(self) -> None:
class AppState(QObject):
def __init__(self, config_path: Optional[Path] = None, parent: Optional[QObject] = None):
def flag(self, key: str, default: bool = True) -> bool:
def set_flag(self, key: str, value: bool) -> None:
def rules(self) -> List[Dict[str, Any]]:
def watch_folders(self) -> List[Dict[str, Any]]:
def scenarios(self) -> List[Dict[str, Any]]:
def parsed(self) -> Config:
def save(self, new_raw: Dict[str, Any]) -> Optional[str]:
def set_rules(self, rules: List[Dict[str, Any]]) -> Optional[str]:
def set_scenarios(self, scenarios: List[Dict[str, Any]]) -> Optional[str]:
def set_watch_folders(self, folders: List[Dict[str, Any]]) -> Optional[str]:
def add_missing_preset_rules(self) -> Tuple[int, Optional[str]]:
def reset_to_preset(self) -> Optional[str]:
def watching(self) -> bool:
def start_watch(self, silent: bool = False) -> bool:
def stop_watch(self, silent: bool = False) -> None:
def toggle_watch(self) -> None:
def _finished_handler(self, worker: "_WatchThread") -> Callable[[], None]:
def _on_watch_finished(self, worker: _WatchThread) -> None:
def _on_batch(self, _ops, result) -> None:
def _flush_notification(self) -> None:
def shutdown(self) -> None:
def plan(self, only: Optional[Path] = None) -> List[Plan]:
def apply(self, plans: List[Plan], source: str = "run") -> None:
def work() -> Tuple[int, List[str]]:
def _applied(self, result: Tuple[int, List[str]]) -> None:
def undo(self, batch_id: Optional[int] = None) -> None:
def trash_summary(self) -> Tuple[int, str]:
```

### `ordo/gui/theme.py`

Стили и ресурсы интерфейса.

```python
def install_assets() -> dict:
def asset(name: str) -> str:
def stylesheet() -> str:
def apply(app: QApplication) -> None:
def set_prop(widget: QWidget, name: str, value) -> None:
```

### `ordo/gui/tray.py`

Управление значком в системном трее.

```python
class TrayController(QObject):
def __init__(self, window: MainWindow, state: AppState):
def _sync(self, on: bool) -> None:
def _activated(self, reason) -> None:
def _run(self) -> None:
def _notify(self, count: int) -> None:
def _on_notice(self, text: str) -> None:
def _hint(self) -> None:
```

### `ordo/gui/widgets.py`

Общие виджеты интерфейса.

```python
def label(text: str = "", role: Optional[str] = None, wrap: bool = False) -> QLabel:
class ElidedLabel(QLabel):
def __init__(self, text: str = "", role: Optional[str] = None, mode=Qt.ElideMiddle):
def setText(self, text: str) -> None:
def minimumSizeHint(self) -> QSize:
def paintEvent(self, _e) -> None:
def pill(text: str, variant: str = "muted") -> QLabel:
def set_pill(lb: QLabel, text: str, variant: str) -> None:
def divider() -> QFrame:
class Card(QFrame):
def __init__(self, parent: Optional[QWidget] = None, padding: int = 18, spacing: int = 12):
class Toggle(QAbstractButton):
def __init__(self, checked: bool = False, parent: Optional[QWidget] = None):
def _on_anim(self, v) -> None:
def _animate(self, on: bool) -> None:
def set_checked_silent(self, on: bool) -> None:
def sizeHint(self) -> QSize:
def paintEvent(self, _event) -> None:
class StatCard(QFrame):
def __init__(self, title: str, icon_name: str, parent: Optional[QWidget] = None):
def set_value(self, text: str) -> None:
class ShareBar(QWidget):
def __init__(self, fraction: float = 0.0, parent: Optional[QWidget] = None):
def paintEvent(self, _e) -> None:
class BarChart(QWidget):
def __init__(self, parent: Optional[QWidget] = None):
def set_data(self, data: List[Tuple[str, int]]) -> None:
def _geometry(self):
def paintEvent(self, _e) -> None:
def mouseMoveEvent(self, e) -> None:
def leaveEvent(self, _e) -> None:
class PageHeader(QWidget):
def __init__(self, title: str, subtitle: str = "", parent: Optional[QWidget] = None):
def add_action(self, widget: QWidget) -> None:
class EmptyState(QWidget):
def __init__(self, icon_name: str, title: str, hint: str, parent: Optional[QWidget] = None):
```

### `ordo/hotkeys.py`

Разбор сочетаний клавиш и обработка глобальных сочетаний.

```python
def supported() -> bool:
def _parse(text: str) -> Tuple[int, str, int]:
def parse_hotkey(text: str) -> Tuple[int, int]:
def normalize(text: str) -> str:
class HotkeyListener(threading.Thread):
def run(self) -> None:
def stop(self) -> None:
def _api_setup(self) -> None:
def _api_register(self, hid: int, mods: int, vk: int) -> bool:
def _api_unregister(self, hid: int) -> None:
def _api_wait_message(self) -> Optional[Tuple[int, int]]:
def _api_post_quit(self) -> None:
```

### `ordo/journal.py`

Хранение пакетов операций в SQLite и получение статистики.

```python
class Journal:
def __init__(self, db_path: Path):
def close(self) -> None:
def begin_batch(self, source: str) -> int:
def record(self, batch_id: int, kind: str, src: Path, dst: Path, rule: str, size: int) -> None:
def last_active_batch(self) -> Optional[int]:
def batch_exists(self, batch_id: int) -> Optional[sqlite3.Row]:
def ops(self, batch_id: int) -> List[sqlite3.Row]:
def mark_undone(self, batch_id: int) -> None:
def history(self, limit: int = 10) -> List[sqlite3.Row]:
def recent_ops(self, limit: int = 8) -> List[sqlite3.Row]:
def daily_counts(self, days: int = 14) -> List[Tuple[date, int]]:
def stats(self) -> dict:
```

### `ordo/paths.py`

Пути к конфигурации, журналу, корзине и папке загрузок.

```python
def ordo_home() -> Path:
def config_path() -> Path:
def db_path() -> Path:
def trash_dir() -> Path:
def _windows_downloads() -> Optional[Path]:
class GUID(ctypes.Structure):
def downloads_dir() -> Path:
def expand(value: str) -> Path:
```

### `ordo/radial.py`

Описание состава радиального меню и расчёт его секторов.

```python
class Radial:
def default_radial() -> Dict[str, Any]:
def parse_radial(raw: Any) -> Radial:
def sector_at(dx: float, dy: float, count: int, inner: float, outer: float) -> Optional[int]:
def sector_center_angle(index: int, count: int) -> float:
```

### `ordo/rules.py`

Преобразование JSON в объекты правил, действий и наблюдаемых папок.

```python
class Action:
class Rule:
def matches(self, ctx: FileContext) -> bool:
class WatchSpec:
class Config:
def _parse_action(raw: Any, where: str) -> Action:
def _parse_rule(raw: Any, index: int) -> Rule:
def parse_config(data: Any) -> Config:
def load_config(path: Path) -> Config:
```

### `ordo/scenarios.py`

Проверка сценариев, запуск действий по событиям и расписанию.

```python
class Scenario:
def _time(value: Any, where: str) -> str:
def validate_trigger(t: Any, where: str) -> Dict[str, Any]:
def validate_action(a: Any, where: str) -> Dict[str, Any]:
def parse_scenario(raw: Any, index: int = 1) -> Scenario:
def is_due(trigger: Dict[str, Any], last_run: Optional[datetime], now: datetime) -> bool:
def match_clipboard(trigger: Dict[str, Any], text: str) -> bool:
def expand(text: str, get_clipboard: Callable[[], str], now: datetime) -> str:
def repl(m: "re.Match[str]") -> str:
def _strip_url(m: "re.Match[str]") -> str:
def transform_clipboard(mode: str, text: str) -> str:
def resolve_open_target(target: str) -> str:
class Env:
class RunResult:
def ok(self) -> bool:
def run_actions(actions: List[Dict[str, Any]], env: Env, now: Optional[datetime] = None) -> RunResult:
def _do(a: Dict[str, Any], env: Env, now: datetime) -> None:
def templates() -> List[Dict[str, Any]]:
```

### `ordo/templates.py`

Проверка и подстановка переменных в шаблоны имён и путей.

```python
def sanitize(value: object) -> str:
def validate(template: str, where: str) -> None:
def render(template: str, values: Mapping[str, object]) -> str:
```

### `ordo/watcher.py`

Наблюдение за папками и обработка файлов после стабилизации размера.

```python
class _Handler(FileSystemEventHandler):
def __init__(self, watcher: "Watcher"):
def on_created(self, event):
def on_modified(self, event):
def on_moved(self, event):
class Watcher:
def touch(self, raw_path: str) -> None:
def stop(self) -> None:
def run(self) -> None:
def _tick(self) -> None:
def _drop(self, path: Path) -> None:
def _process(self, path: Path, spec: WatchSpec) -> None:
```

## Запуск и сборка

Требуется Python 3.9 или новее. Из корня проекта:

```powershell
python -m pip install -e ".[gui]"
ordo gui
python -m pip install -e ".[dev]"
python -m pytest
.\packaging\build.bat
```

Сборка Windows создаёт `dist/Ordo/Ordo.exe`. Для сборки нужны зависимости, перечисленные в `packaging/build.bat`. Конфигурация и журнал находятся в каталоге Ordo, путь можно изменить переменной `ORDO_HOME`. Пресет находится в `ordo/presets/downloads.json`.

## Пример проверки архива

```powershell
python examples/make_archive_demo.py .\archive-demo
ordo archive-review .\archive-demo .\archive-result
```

После просмотра плана подтвердите копирование словом «да». Для демонстрационного набора ожидаются 30 входных файлов, один точный дубль и 29 копий. Одноимённые файлы с разным содержимым получают разные имена.
