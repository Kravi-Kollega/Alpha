import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from engine import (
    calculate_as_is,
    calculate_to_be,
    find_bottlenecks,
    simulate_to_be,
)


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


ALLOWED_POLICIES = {"allow", "human_review", "manual_only"}

ACTION_TYPE_LABELS = {
    "data_entry": "Ввод данных",
    "data_lookup": "Выгрузка / поиск данных",
    "document_analysis": "Анализ документов",
    "rule_check": "Проверка по правилам",
    "reporting": "Подготовка отчётности",
    "expert_judgment": "Экспертная оценка",
    "approval": "Согласование",
    "notification": "Уведомление",
}

SAMPLE_DATA = {
    "process_id": "DEMO-01",
    "name": "Обработка заявки клиента",
    "description": "Демонстрационный процесс в актуальном формате JSON.",
    "monthly_volume": 500,
    "hourly_cost_rub": 850,
    "steps": [
        {
            "step_id": "s1",
            "name": "Приём заявки",
            "role": "Оператор",
            "action_type": "data_entry",
            "processing_min": 8,
            "waiting_min": 5,
            "error_rate": 0.03,
            "automation_policy": "allow",
            "next_steps": ["s2"],
            "description": "Регистрация обращения из стандартной формы",
        },
        {
            "step_id": "s2",
            "name": "Проверка данных",
            "role": "Специалист",
            "action_type": "document_analysis",
            "processing_min": 25,
            "waiting_min": 40,
            "error_rate": 0.07,
            "automation_policy": "human_review",
            "next_steps": ["s3"],
            "description": "Проверка комплектности и корректности данных",
        },
        {
            "step_id": "s3",
            "name": "Согласование",
            "role": "Руководитель",
            "action_type": "approval",
            "processing_min": 18,
            "waiting_min": 90,
            "error_rate": 0.01,
            "automation_policy": "manual_only",
            "next_steps": ["s4"],
            "description": "Утверждение решения ответственным лицом",
        },
        {
            "step_id": "s4",
            "name": "Отправка результата",
            "role": "Оператор",
            "action_type": "notification",
            "processing_min": 6,
            "waiting_min": 10,
            "error_rate": 0.01,
            "automation_policy": "allow",
            "next_steps": [],
            "description": "Отправка уведомления клиенту",
        },
    ],
}


def validate_process(data):
    errors = []
    if not isinstance(data, dict):
        return ["Корень JSON должен быть объектом."]

    required_root = (
        "process_id",
        "name",
        "monthly_volume",
        "hourly_cost_rub",
        "steps",
    )
    for field in required_root:
        if field not in data:
            errors.append(f"Отсутствует обязательное поле: {field}")

    if errors:
        return errors

    if not isinstance(data["process_id"], str) or not data["process_id"].strip():
        errors.append("Поле process_id должно быть непустой строкой.")
    if not isinstance(data["name"], str) or not data["name"].strip():
        errors.append("Поле name должно быть непустой строкой.")
    if "description" in data and data["description"] is not None and not isinstance(data["description"], str):
        errors.append("Поле description должно быть строкой.")

    if not isinstance(data["steps"], list) or not data["steps"]:
        errors.append("Поле steps должно содержать непустой список.")
        return errors

    required_step_fields = (
        "step_id",
        "name",
        "role",
        "action_type",
        "processing_min",
        "waiting_min",
        "error_rate",
        "automation_policy",
    )

    step_ids = []
    for index, step in enumerate(data["steps"], start=1):
        if not isinstance(step, dict):
            errors.append(f"Этап №{index} должен быть объектом.")
            continue

        for field in required_step_fields:
            if field not in step:
                errors.append(f"Этап №{index}: отсутствует поле {field}.")

        sid = step.get("step_id", f"#{index}")
        if "step_id" in step:
            if not isinstance(step["step_id"], str) or not step["step_id"].strip():
                errors.append(f"Этап №{index}: step_id должен быть непустой строкой.")
            else:
                step_ids.append(step["step_id"])

        for field in ("processing_min", "waiting_min"):
            try:
                val = float(step[field])
                if val < 0:
                    errors.append(f"Этап {sid}: {field} не может быть отрицательным.")
            except (KeyError, TypeError, ValueError):
                errors.append(f"Этап {sid}: {field} должен быть числом.")

        try:
            err_rate = float(step["error_rate"])
            if not (0.0 <= err_rate <= 1.0):
                errors.append(f"Этап {sid}: error_rate должен быть в диапазоне от 0 до 1.")
        except (KeyError, TypeError, ValueError):
            errors.append(f"Этап {sid}: error_rate должен быть числом.")

        policy = step.get("automation_policy")
        if policy not in ALLOWED_POLICIES:
            errors.append(
                f"Этап {sid}: недопустимое значение automation_policy ({policy}). "
                f"Ожидается одно из: {', '.join(sorted(ALLOWED_POLICIES))}."
            )

        if "next_steps" in step and step["next_steps"] is not None and not isinstance(step["next_steps"], list):
            errors.append(f"Этап {sid}: next_steps должен быть списком.")

    if len(step_ids) != len(set(step_ids)):
        errors.append("Найдены повторяющиеся step_id этапов.")

    known_ids = set(step_ids)
    for step in data["steps"]:
        for target in step.get("next_steps") or []:
            if target not in known_ids:
                errors.append(f"Этап {step.get('step_id')}: связь ведёт к неизвестному этапу {target}.")

    try:
        if float(data["monthly_volume"]) < 0:
            errors.append("Поле monthly_volume не может быть отрицательным.")
        if float(data["hourly_cost_rub"]) < 0:
            errors.append("Поле hourly_cost_rub не может быть отрицательным.")
    except (TypeError, ValueError):
        errors.append("Поля monthly_volume и hourly_cost_rub должны быть числами.")

    return errors


def calculate_error_rate_pct(data, scenario=None):
    """Суммарная вероятность хотя бы одной ошибки на этапах процесса (в %)."""
    no_error_prob = 1.0
    for step in data["steps"]:
        sid = step.get("step_id")
        settings = (scenario or {}).get(sid, {}) if sid else {}
        base_err = float(step.get("error_rate", 0.0))
        err_factor = float(settings.get("error_factor", 1.0))
        adjusted_err = max(0.0, min(1.0, base_err * err_factor))
        no_error_prob *= (1.0 - adjusted_err)
    return (1.0 - no_error_prob) * 100.0


def build_ui_metrics(data, scenario=None):
    """Единая точка получения метрик для UI на базе расчётного ядра engine."""
    if not scenario:
        core = calculate_as_is(data)
    else:
        core = calculate_to_be(data, step_factors=scenario)

    return {
        "active": float(core["active_minutes"]),
        "waiting": float(core["waiting_minutes"]),
        "cycle": float(core["cycle_minutes"]),
        "labor_hours": float(core["monthly_labor_hours"]),
        "labor_cost": float(core["monthly_labor_cost_rub"]),
        "saved_cycle": float(core.get("saved_cycle_minutes", 0.0)),
        "saved_labor_cost": float(core.get("saved_monthly_labor_cost_rub", 0.0)),
        "process_error_rate": calculate_error_rate_pct(data, scenario=scenario),
    }


def format_minutes(value):
    return f"{value:.1f} мин" if value < 10 else f"{value:.0f} мин"


class ProcessAnalyzer(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Process Analyzer — As-Is / To-Be")
        self.geometry("1380x860")
        self.minsize(1120, 740)

        self.data = json.loads(json.dumps(SAMPLE_DATA))
        self.scenario = {}
        self.current_file = "Демонстрационный пример"
        self.content = None
        self.nav_buttons = {}

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        self.workspace = ctk.CTkFrame(self, corner_radius=0, fg_color=("gray95", "#111827"))
        self.workspace.grid(row=0, column=1, sticky="nsew")
        self.workspace.grid_columnconfigure(0, weight=1)
        self.workspace.grid_rowconfigure(1, weight=1)

        self.build_sidebar()
        self.build_header()
        self.show_page("Главная")

    def build_sidebar(self):
        ctk.CTkLabel(
            self.sidebar,
            text="PROCESS\nANALYZER",
            font=ctk.CTkFont(size=22, weight="bold"),
            justify="left",
        ).pack(anchor="w", padx=22, pady=(28, 35))

        items = [
            ("Главная", "Обзор проекта"),
            ("As-Is", "Исходный процесс"),
            ("Анализ", "Проблемы и решения"),
            ("To-Be", "Новая модель"),
            ("Сравнение", "До / После"),
        ]
        for name, subtitle in items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=f"{name}\n{subtitle}",
                height=58,
                anchor="w",
                fg_color="transparent",
                hover_color=("#dbeafe", "#263449"),
                text_color=("#1f2937", "#e5e7eb"),
                command=lambda page=name: self.show_page(page),
            )
            btn.pack(fill="x", padx=12, pady=4)
            self.nav_buttons[name] = btn

        ctk.CTkLabel(
            self.sidebar,
            text="VERSION  •  0.2 (ENGINE + JSON)",
            text_color="gray55",
            font=ctk.CTkFont(size=10),
        ).pack(side="bottom", anchor="w", padx=20, pady=20)

    def build_header(self):
        self.header = ctk.CTkFrame(self.workspace, height=70, corner_radius=0, fg_color=("white", "#172033"))
        self.header.grid(row=0, column=0, sticky="ew")
        self.header.grid_columnconfigure(0, weight=1)
        self.page_title = ctk.CTkLabel(
            self.header,
            text="Обзор проекта",
            font=ctk.CTkFont(size=21, weight="bold"),
        )
        self.page_title.grid(row=0, column=0, sticky="w", padx=28, pady=18)
        self.file_label = ctk.CTkLabel(
            self.header,
            text=self.current_file,
            text_color="gray55",
            font=ctk.CTkFont(size=12),
        )
        self.file_label.grid(row=0, column=1, padx=24)

    def show_page(self, page):
        for name, btn in self.nav_buttons.items():
            btn.configure(fg_color=("#dbeafe", "#263449") if name == page else "transparent")

        if self.content:
            self.content.destroy()

        self.page_title.configure(
            text={
                "Главная": "Обзор проекта",
                "As-Is": "Исходный процесс • As-Is",
                "Анализ": "Проблемы и рекомендации",
                "To-Be": "Модель оптимизированного процесса • To-Be",
                "Сравнение": "Сравнение результатов",
            }[page]
        )

        self.content = ctk.CTkScrollableFrame(self.workspace, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew", padx=22, pady=18)

        if page == "Главная":
            self.page_home()
        elif page == "As-Is":
            self.page_as_is()
        elif page == "Анализ":
            self.page_analysis()
        elif page == "To-Be":
            self.page_to_be()
        elif page == "Сравнение":
            self.page_comparison()

    def card(self, parent, title, value, note=""):
        frame = ctk.CTkFrame(parent, corner_radius=14)
        ctk.CTkLabel(
            frame,
            text=title,
            text_color="gray65",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        ctk.CTkLabel(frame, text=value, font=ctk.CTkFont(size=23, weight="bold")).pack(anchor="w", padx=16)
        if note:
            ctk.CTkLabel(
                frame,
                text=note,
                text_color="gray60",
                font=ctk.CTkFont(size=11),
            ).pack(anchor="w", padx=16, pady=(2, 14))
        else:
            ctk.CTkLabel(frame, text=" ", height=8).pack()
        return frame

    def metric_row(self, parent):
        metrics = build_ui_metrics(self.data)
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=10)
        values = [
            ("Активное время", format_minutes(metrics["active"]), "Сумма обработки"),
            ("Ожидание", format_minutes(metrics["waiting"]), "Сумма ожидания"),
            ("Полный цикл", format_minutes(metrics["cycle"]), "Обработка + ожидание"),
            (
                "Трудозатраты",
                f"{metrics['labor_hours']:.1f} ч",
                f"{metrics['labor_cost']:,.0f} ₽/мес".replace(",", " "),
            ),
            ("Риск ошибки", f"{metrics['process_error_rate']:.1f}%", "Суммарно по этапам"),
        ]
        for i, item in enumerate(values):
            c = self.card(row, *item)
            c.grid(row=0, column=i, sticky="nsew", padx=5)
            row.grid_columnconfigure(i, weight=1)

    def page_home(self):
        ctk.CTkLabel(
            self.content,
            text="Анализируйте процессы. Находите узкие места. Проверяйте улучшения.",
            font=ctk.CTkFont(size=17, weight="bold"),
            wraplength=900,
        ).pack(anchor="w", pady=(8, 5))
        ctk.CTkLabel(
            self.content,
            text="Загрузите JSON-файл процесса (например, P001–P003 или новый файл) или откройте пример.",
            text_color="gray60",
        ).pack(anchor="w", pady=(0, 18))

        actions = ctk.CTkFrame(self.content, corner_radius=14)
        actions.pack(fill="x", pady=8)
        ctk.CTkLabel(
            actions,
            text="ИСТОЧНИК ДАННЫХ",
            text_color="#60a5fa",
            font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(anchor="w", padx=18, pady=(16, 5))
        ctk.CTkLabel(actions, text=self.current_file, font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=18)
        buttons = ctk.CTkFrame(actions, fg_color="transparent")
        buttons.pack(anchor="w", padx=12, pady=14)
        ctk.CTkButton(buttons, text="Загрузить JSON", command=self.load_json).pack(side="left", padx=6)
        ctk.CTkButton(
            buttons,
            text="Открыть пример",
            fg_color="#2563eb",
            command=self.load_sample,
        ).pack(side="left", padx=6)

        self.metric_row(self.content)

        info = ctk.CTkFrame(self.content, corner_radius=14)
        info.pack(fill="x", pady=12)
        ctk.CTkLabel(
            info,
            text="СОСТАВ ПРОЦЕССА",
            text_color="#60a5fa",
            font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(anchor="w", padx=18, pady=(15, 8))
        ctk.CTkLabel(
            info,
            text=f"[{self.data['process_id']}] «{self.data['name']}»",
            font=ctk.CTkFont(size=17, weight="bold"),
        ).pack(anchor="w", padx=18)

        if self.data.get("description"):
            ctk.CTkLabel(
                info,
                text=self.data["description"],
                text_color="gray70",
                wraplength=950,
                justify="left",
            ).pack(anchor="w", padx=18, pady=(4, 4))

        ctk.CTkLabel(
            info,
            text=(
                f"{len(self.data['steps'])} этапов  •  "
                f"{self.data['monthly_volume']} заявок в месяц  •  "
                f"{self.data['hourly_cost_rub']} ₽/час"
            ),
            text_color="gray60",
        ).pack(anchor="w", padx=18, pady=(4, 16))

        ctk.CTkLabel(self.content, text="Быстрый переход", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", pady=(12, 6)
        )
        quick = ctk.CTkFrame(self.content, fg_color="transparent")
        quick.pack(fill="x")
        for name in ("As-Is", "Анализ", "To-Be", "Сравнение"):
            ctk.CTkButton(quick, text=name, command=lambda p=name: self.show_page(p)).pack(side="left", padx=(0, 8))

    def load_sample(self):
        self.data = json.loads(json.dumps(SAMPLE_DATA))
        self.scenario = {}
        self.current_file = "Демонстрационный пример"
        self.file_label.configure(text=self.current_file)
        self.show_page("Главная")

    def load_json(self):
        path = filedialog.askopenfilename(
            title="Выберите JSON процесса",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as file:
                loaded = json.load(file)
            errors = validate_process(loaded)
            if errors:
                messagebox.showerror("Ошибки проверки JSON", "\n".join(errors[:15]))
                return
            # Проверяем расчёт через ядро engine сразу при загрузке
            calculate_as_is(loaded)
            self.data = loaded
            self.scenario = {}
            self.current_file = Path(path).name
            self.file_label.configure(text=self.current_file)
            self.show_page("Главная")
            messagebox.showinfo("Готово", f"Процесс {loaded['process_id']} успешно загружен.")
        except json.JSONDecodeError as exc:
            messagebox.showerror("Ошибка JSON", f"Не удалось прочитать JSON:\n{exc}")
        except ValueError as exc:
            messagebox.showerror("Ошибка данных процесса", str(exc))
        except Exception as exc:
            messagebox.showerror("Ошибка загрузки", str(exc))

    def draw_graph(self, parent, scenario=None):
        wrapper = ctk.CTkFrame(parent, corner_radius=14)
        wrapper.pack(fill="x", pady=8)
        ctk.CTkLabel(
            wrapper,
            text="СХЕМА ЭТАПОВ",
            text_color="#60a5fa",
            font=ctk.CTkFont(size=11, weight="bold"),
        ).pack(anchor="w", padx=16, pady=(14, 5))

        canvas = tk.Canvas(wrapper, height=205, bg="#111827", highlightthickness=0)
        canvas.pack(fill="x", padx=12, pady=(0, 12))
        steps = self.data["steps"]
        width = max(850, len(steps) * 225)
        canvas.configure(scrollregion=(0, 0, width, 195))

        policy_colors = {
            "allow": "#2563eb",
            "human_review": "#d97706",
            "manual_only": "#dc2626",
        }

        for i, step in enumerate(steps):
            x = 25 + i * 220
            y = 30
            sid = step["step_id"]
            color = policy_colors.get(step.get("automation_policy", "allow"), "#2563eb")
            if scenario and sid in scenario:
                settings = scenario[sid]
                if (
                    settings.get("processing_factor", 1.0) != 1.0
                    or settings.get("waiting_factor", 1.0) != 1.0
                    or settings.get("error_factor", 1.0) != 1.0
                ):
                    color = "#0f766e"

            canvas.create_rectangle(x, y, x + 175, y + 115, fill="#1f2937", outline=color, width=2)
            canvas.create_text(
                x + 87,
                y + 18,
                text=f"{sid.upper()} • {step['automation_policy']}",
                fill="#93c5fd",
                font=("Arial", 9, "bold"),
            )
            canvas.create_text(
                x + 87,
                y + 48,
                text=step["name"][:28],
                fill="white",
                font=("Arial", 10, "bold"),
                width=155,
            )
            proc = float(step["processing_min"])
            wait = float(step["waiting_min"])
            err = float(step.get("error_rate", 0.0))
            if scenario and sid in scenario:
                settings = scenario[sid]
                proc *= float(settings.get("processing_factor", 1.0))
                wait *= float(settings.get("waiting_factor", 1.0))
                err = max(0.0, min(1.0, err * float(settings.get("error_factor", 1.0))))

            canvas.create_text(
                x + 87,
                y + 80,
                text=f"Раб: {proc:g}м • Ожид: {wait:g}м",
                fill="#9ca3af",
                font=("Arial", 8),
            )
            canvas.create_text(
                x + 87,
                y + 98,
                text=f"Ошибки: {err * 100:g}% • {step['role']}",
                fill="#9ca3af",
                font=("Arial", 8),
            )

            if i < len(steps) - 1:
                canvas.create_line(x + 175, y + 57, x + 215, y + 57, fill="#64748b", width=2, arrow=tk.LAST)
        return wrapper

    def page_as_is(self):
        self.metric_row(self.content)
        self.draw_graph(self.content)
        ctk.CTkLabel(
            self.content,
            text="Детализация этапов процесса",
            font=ctk.CTkFont(size=17, weight="bold"),
        ).pack(anchor="w", pady=(15, 5))

        for step in self.data["steps"]:
            line = ctk.CTkFrame(self.content, corner_radius=10)
            line.pack(fill="x", pady=4)

            top = ctk.CTkFrame(line, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=(10, 2))
            action_label = ACTION_TYPE_LABELS.get(step["action_type"], step["action_type"])
            ctk.CTkLabel(
                top,
                text=f"{step['step_id'].upper()}  {step['name']}  ({action_label})",
                font=ctk.CTkFont(size=13, weight="bold"),
            ).pack(side="left")

            err_pct = float(step["error_rate"]) * 100
            ctk.CTkLabel(
                top,
                text=(
                    f"{step['role']}  •  {step['processing_min']} мин работы  •  "
                    f"{step['waiting_min']} мин ожидания  •  ошибки {err_pct:g}%  •  {step['automation_policy']}"
                ),
                text_color="gray60",
            ).pack(side="right")

            if step.get("description"):
                ctk.CTkLabel(
                    line,
                    text=step["description"],
                    text_color="gray65",
                    font=ctk.CTkFont(size=12),
                    wraplength=950,
                    justify="left",
                ).pack(anchor="w", padx=14, pady=(0, 10))

    def _build_step_recommendation(self, step):
        policy = step.get("automation_policy", "allow")
        action = step.get("action_type", "")
        proc = float(step["processing_min"])
        wait = float(step["waiting_min"])
        err = float(step["error_rate"])

        if proc + wait < 6.0 and err <= 0.01:
            return (
                "Этап уже работает быстро и с минимальной долей ошибок; дополнительная автоматизация не требуется.",
                "Изменения не требуются",
            )

        if policy == "manual_only":
            if wait > proc * 2:
                return (
                    "Автоматизация принятия решения запрещена политикой, но основная потеря времени — в ожидании. "
                    "Рекомендуется оптимизировать SLA, уведомления и маршрутизацию очереди.",
                    "Организационные меры / SLA / уведомления",
                )
            return (
                "Оставить ручное выполнение: автоматизация запрещена политикой (manual_only).",
                "Ручной этап",
            )

        if policy == "human_review":
            if action in ("document_analysis", "reporting"):
                return (
                    "Использовать автоматическое извлечение данных или генерацию черновика с обязательной проверкой человеком.",
                    "OCR / GenAI + human review",
                )
            return (
                "Автоматизировать предварительную проверку и подготовку данных с финальным подтверждением сотрудника.",
                "API / правила + human review",
            )

        if action in ("data_entry", "data_lookup", "notification"):
            return (
                "Полная автоматизация интеграции, заполнения форм и рассылки уведомлений без ручного ввода.",
                "API / интеграционная шина / RPA",
            )
        if action == "rule_check":
            return (
                "Перевести проверку на детерминированный движок бизнес-правил для ускорения и снижения ошибок.",
                "Движок правил (Rule Engine)",
            )
        return (
            "Этап разрешён к полной автоматизации повторяющихся операций.",
            "API / RPA / правила",
        )

    def page_analysis(self):
        metrics = build_ui_metrics(self.data)
        if metrics["cycle"] < 10 and metrics["process_error_rate"] < 2.0:
            banner = ctk.CTkFrame(self.content, corner_radius=12, fg_color=("#dcfce7", "#143529"))
            banner.pack(fill="x", pady=(4, 12))
            ctk.CTkLabel(
                banner,
                text=(
                    "Процесс уже высоко оптимизирован: цикл менее 10 минут, суммарный риск ошибок менее 2%. "
                    "Внедрение сложных ИИ-инструментов экономически нецелесообразно (сценарий «не менять»)."
                ),
                text_color=("#166534", "#6ee7b7"),
                font=ctk.CTkFont(size=13, weight="bold"),
                wraplength=950,
                justify="left",
            ).pack(anchor="w", padx=16, pady=12)

        bottlenecks = find_bottlenecks(self.data, top_n=min(4, len(self.data["steps"])))
        step_by_id = {s["step_id"]: s for s in self.data["steps"] if "step_id" in s}

        ctk.CTkLabel(
            self.content,
            text="Приоритетные узкие места (по суммарному времени этапа из ядра engine)",
            font=ctk.CTkFont(size=17, weight="bold"),
        ).pack(anchor="w", pady=(5, 10))

        for item in bottlenecks:
            step = step_by_id.get(item["step_id"], item)
            total = float(item["total_minutes"])
            err_pct = float(step.get("error_rate", 0.0)) * 100
            action_label = ACTION_TYPE_LABELS.get(step.get("action_type", ""), step.get("action_type", "—"))

            box = ctk.CTkFrame(self.content, corner_radius=12)
            box.pack(fill="x", pady=5)
            ctk.CTkLabel(
                box,
                text=f"{item['step_id'].upper()} • {item['name']}",
                font=ctk.CTkFont(size=15, weight="bold"),
            ).pack(anchor="w", padx=16, pady=(12, 3))
            ctk.CTkLabel(
                box,
                text=(
                    f"Общее время этапа: {total:g} мин (раб: {item['processing_min']}м, ожид: {item['waiting_min']}м)  |  "
                    f"Ошибки: {err_pct:g}%  |  Роль: {step.get('role', '—')}  |  Тип: {action_label}"
                ),
                text_color="gray60",
            ).pack(anchor="w", padx=16)

            recommendation, tech = self._build_step_recommendation(step)
            ctk.CTkLabel(
                box,
                text=f"Рекомендация: {recommendation}",
                wraplength=950,
                justify="left",
            ).pack(anchor="w", padx=16, pady=(8, 3))
            ctk.CTkLabel(
                box,
                text=f"Возможный подход: {tech}  •  Политика: {step.get('automation_policy', 'allow')}",
                text_color="#60a5fa",
            ).pack(anchor="w", padx=16, pady=(2, 12))

    def page_to_be(self):
        ctk.CTkLabel(
            self.content,
            text=(
                "Задайте коэффициенты для каждого этапа (0.8 = сокращение на 20%). "
                "Этапы с политикой manual_only ограничены в автоматизации."
            ),
            text_color="gray60",
            wraplength=950,
        ).pack(anchor="w", pady=(4, 12))

        editor = ctk.CTkFrame(self.content, corner_radius=14)
        editor.pack(fill="x", pady=5)
        header = ctk.CTkFrame(editor, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(12, 4))
        for text, width in [
            ("Этап", 250),
            ("Политика", 110),
            ("Обработка ×", 110),
            ("Ожидание ×", 110),
            ("Ошибки ×", 110),
            ("Технология", 210),
        ]:
            ctk.CTkLabel(header, text=text, width=width, anchor="w", text_color="gray60").pack(side="left", padx=4)

        self.editors = []
        for step in self.data["steps"]:
            sid = step["step_id"]
            policy = step["automation_policy"]
            settings = self.scenario.get(sid, {})

            row = ctk.CTkFrame(editor, fg_color=("gray92", "#202b3d"))
            row.pack(fill="x", padx=12, pady=4)
            ctk.CTkLabel(row, text=f"{sid.upper()} • {step['name']}", width=250, anchor="w").pack(
                side="left", padx=4, pady=9
            )
            ctk.CTkLabel(
                row,
                text=policy,
                width=110,
                anchor="w",
                text_color="#f87171" if policy == "manual_only" else "#60a5fa",
            ).pack(side="left", padx=4)

            p = ctk.CTkEntry(row, width=110)
            p.insert(0, str(settings.get("processing_factor", 1.0)))
            p.pack(side="left", padx=4)

            w = ctk.CTkEntry(row, width=110)
            w.insert(0, str(settings.get("waiting_factor", 1.0)))
            w.pack(side="left", padx=4)

            e = ctk.CTkEntry(row, width=110)
            e.insert(0, str(settings.get("error_factor", 1.0)))
            e.pack(side="left", padx=4)

            if policy == "manual_only":
                tech_options = ["Ручной этап", "SLA / Орг. меры"]
                default_tech = settings.get("technology", "Ручной этап")
            elif policy == "human_review":
                tech_options = ["Без изменений", "API + проверка", "OCR + проверка", "GenAI + проверка"]
                default_tech = settings.get("technology", "Без изменений")
            else:
                tech_options = ["Без изменений", "Правила", "API", "RPA", "GenAI"]
                default_tech = settings.get("technology", "Без изменений")

            tech = ctk.CTkComboBox(row, width=210, values=tech_options)
            tech.set(default_tech)
            tech.pack(side="left", padx=4)

            self.editors.append((sid, policy, p, w, e, tech))

        ctk.CTkButton(
            self.content,
            text="Применить изменения и пересчитать",
            height=42,
            command=self.apply_scenario,
        ).pack(anchor="w", pady=12)
        self.draw_graph(self.content, self.scenario)
        metrics = build_ui_metrics(self.data, self.scenario)
        self.metric_row_for_scenario(self.content, metrics)

    def metric_row_for_scenario(self, parent, metrics):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=8)
        values = [
            ("Активное время To-Be", format_minutes(metrics["active"])),
            ("Ожидание To-Be", format_minutes(metrics["waiting"])),
            ("Полный цикл To-Be", format_minutes(metrics["cycle"])),
            ("Стоимость труда", f"{metrics['labor_cost']:,.0f} ₽".replace(",", " ")),
            ("Риск ошибки To-Be", f"{metrics['process_error_rate']:.1f}%"),
        ]
        for i, (title, value) in enumerate(values):
            c = self.card(row, title, value)
            c.grid(row=0, column=i, sticky="nsew", padx=5)
            row.grid_columnconfigure(i, weight=1)

    def apply_scenario(self):
        new_scenario = {}
        try:
            for step_id, policy, p, w, e, tech in self.editors:
                pf = float(p.get())
                wf = float(w.get())
                ef = float(e.get())
                if pf < 0 or wf < 0 or ef < 0:
                    raise ValueError("Коэффициенты не могут быть отрицательными.")
                if policy == "manual_only" and pf < 1.0:
                    raise ValueError(
                        f"Этап {step_id}: политика manual_only запрещает сокращение времени ручной обработки (Обработка × < 1.0)."
                    )
                new_scenario[step_id] = {
                    "processing_factor": pf,
                    "waiting_factor": wf,
                    "error_factor": ef,
                    "technology": tech.get(),
                }
            # Валидируем расчёт через ядро engine до сохранения сценария
            calculate_to_be(self.data, step_factors=new_scenario)
        except ValueError as exc:
            messagebox.showerror("Некорректные параметры", str(exc))
            return
        self.scenario = new_scenario
        self.show_page("To-Be")

    def page_comparison(self):
        before = build_ui_metrics(self.data)
        after = build_ui_metrics(self.data, self.scenario)
        ctk.CTkLabel(
            self.content,
            text="Ключевые показатели",
            font=ctk.CTkFont(size=17, weight="bold"),
        ).pack(anchor="w", pady=(5, 10))

        table = ctk.CTkFrame(self.content, corner_radius=14)
        table.pack(fill="x", pady=5)
        headers = ["Показатель", "As-Is", "To-Be", "Изменение"]
        for i, h in enumerate(headers):
            ctk.CTkLabel(
                table,
                text=h,
                width=210,
                anchor="w",
                text_color="#60a5fa",
                font=ctk.CTkFont(weight="bold"),
            ).grid(row=0, column=i, padx=14, pady=12, sticky="w")
        rows = [
            ("Активное время, мин", before["active"], after["active"]),
            ("Ожидание, мин", before["waiting"], after["waiting"]),
            ("Полный цикл, мин", before["cycle"], after["cycle"]),
            ("Трудозатраты, ч/мес", before["labor_hours"], after["labor_hours"]),
            ("Стоимость труда, ₽/мес", before["labor_cost"], after["labor_cost"]),
            ("Суммарный риск ошибки, %", before["process_error_rate"], after["process_error_rate"]),
        ]
        for r, (name, old, new) in enumerate(rows, start=1):
            delta = new - old
            if "₽" in name:
                old_text = f"{old:,.0f} ₽".replace(",", " ")
                new_text = f"{new:,.0f} ₽".replace(",", " ")
                delta_text = f"{delta:+,.0f} ₽".replace(",", " ")
            elif "%" in name:
                old_text, new_text, delta_text = f"{old:.2f}%", f"{new:.2f}%", f"{delta:+.2f}%"
            else:
                old_text, new_text, delta_text = f"{old:.1f}", f"{new:.1f}", f"{delta:+.1f}"
            ctk.CTkLabel(table, text=name, width=210, anchor="w").grid(row=r, column=0, padx=14, pady=10, sticky="w")
            ctk.CTkLabel(table, text=old_text, width=210, anchor="w").grid(row=r, column=1, padx=14, pady=10, sticky="w")
            ctk.CTkLabel(table, text=new_text, width=210, anchor="w").grid(row=r, column=2, padx=14, pady=10, sticky="w")
            ctk.CTkLabel(
                table,
                text=delta_text,
                width=210,
                anchor="w",
                text_color="#34d399" if delta < 0 else ("gray70" if delta == 0 else "#fbbf24"),
            ).grid(row=r, column=3, padx=14, pady=10, sticky="w")

        saving = after["saved_labor_cost"]
        summary = ctk.CTkFrame(self.content, corner_radius=14)
        summary.pack(fill="x", pady=14)
        ctk.CTkLabel(summary, text="Экономия расчётной стоимости труда", text_color="gray60").pack(
            anchor="w", padx=18, pady=(14, 4)
        )
        ctk.CTkLabel(
            summary,
            text=f"{saving:,.0f} ₽ / месяц".replace(",", " "),
            font=ctk.CTkFont(size=27, weight="bold"),
            text_color="#34d399" if saving >= 0 else "#fbbf24",
        ).pack(anchor="w", padx=18, pady=(0, 5))
        ctk.CTkLabel(
            summary,
            text="Расчёт основан на введённых коэффициентах и является сценарием, а не подтверждённой экономией.",
            text_color="gray60",
            wraplength=900,
        ).pack(anchor="w", padx=18, pady=(0, 14))

        ctk.CTkButton(self.content, text="Сохранить результаты в JSON", command=self.export_results).pack(
            anchor="w", pady=8
        )

    def export_results(self):
        simulation = simulate_to_be(self.data, step_factors=self.scenario, top_n=min(4, len(self.data["steps"])))
        before_err = calculate_error_rate_pct(self.data)
        after_err = calculate_error_rate_pct(self.data, scenario=self.scenario)

        as_is_payload = dict(simulation["as_is"])
        as_is_payload["process_error_rate_pct"] = before_err

        to_be_payload = dict(simulation["to_be"])
        to_be_payload["process_error_rate_pct"] = after_err

        result = {
            "process_id": self.data["process_id"],
            "name": self.data["name"],
            "description": self.data.get("description", ""),
            "monthly_volume": self.data["monthly_volume"],
            "hourly_cost_rub": self.data["hourly_cost_rub"],
            "as_is": as_is_payload,
            "bottlenecks": simulation["bottlenecks"],
            "to_be": to_be_payload,
            "scenario": self.scenario,
            "note": "To-Be является расчётным сценарием на основе пользовательских коэффициентов.",
        }
        path = filedialog.asksaveasfilename(
            title="Сохранить результаты",
            initialfile=f"{self.data['process_id']}_result.json",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8") as file:
            json.dump(result, file, ensure_ascii=False, indent=4)
        messagebox.showinfo("Сохранено", f"Результаты сохранены:\n{path}")


if __name__ == "__main__":
    app = ProcessAnalyzer()
    app.mainloop()