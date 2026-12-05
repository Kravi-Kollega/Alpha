def _validate_process_input(process: dict) -> tuple[list[dict], float, float]:
    """Проверяет базовые поля процесса и возвращает шаги, объём и ставку."""
    if not isinstance(process, dict):
        raise ValueError("process должен быть словарем")

    for key in ("process_id", "steps", "monthly_volume", "hourly_cost_rub"):
        if key not in process:
            raise ValueError(f"Отсутствует обязательное поле: {key}")

    steps = process["steps"]
    monthly_volume = process["monthly_volume"]
    hourly_cost_rub = process["hourly_cost_rub"]

    if not isinstance(steps, list) or not steps:
        raise ValueError("Поле 'steps' должно быть непустым списком")

    if monthly_volume < 0 or hourly_cost_rub < 0:
        raise ValueError("monthly_volume и hourly_cost_rub не могут быть отрицательными")

    return steps, monthly_volume, hourly_cost_rub


def _calc_labor_metrics(monthly_volume: float, active_minutes: float, hourly_cost_rub: float) -> tuple[float, float]:
    """Переводит активные минуты за месяц в часы и считает стоимость труда."""
    labor_hours = monthly_volume * active_minutes / 60
    return labor_hours, labor_hours * hourly_cost_rub


def _build_metrics_payload(process_id: str, active_minutes: float, waiting_minutes: float, labor_hours: float, labor_cost_rub: float, extra: dict | None = None) -> dict:
    """Собирает словарь метрик, чтобы не повторять ключи в двух функциях."""
    payload = {
        "process_id": process_id,
        "active_minutes": active_minutes,
        "waiting_minutes": waiting_minutes,
        "cycle_minutes": active_minutes + waiting_minutes,
        "monthly_labor_hours": labor_hours,
        "monthly_labor_cost_rub": labor_cost_rub,
    }
    if extra:
        payload.update(extra)
    return payload


def calculate_as_is(process: dict) -> dict:
    """Считает базовые метрики процесса «как есть» (до улучшений).

    Складывает обработку и ожидание по шагам, переводит активное время в часы
    за месяц и прикидывает стоимость труда. Входной словарь не меняем.
    """
    steps, monthly_volume, hourly_cost_rub = _validate_process_input(process)

    active_minutes = sum(step["processing_min"] for step in steps)
    waiting_minutes = sum(step["waiting_min"] for step in steps)
    labor_hours, labor_cost_rub = _calc_labor_metrics(monthly_volume, active_minutes, hourly_cost_rub)

    return _build_metrics_payload(process["process_id"], active_minutes, waiting_minutes, labor_hours, labor_cost_rub)


def calculate_to_be(process: dict, step_factors: dict | None = None) -> dict:
    """Прикидывает метрики процесса «как будет» по множителям шагов и считает экономию.

    Берёт As-Is за базу, умножает обработку и ожидание на заданные коэффициенты
    и возвращает новые метрики вместе с экономией за месяц. Входной словарь не трогаем.
    """
    as_is = calculate_as_is(process)
    factors_map = step_factors or {}

    if not isinstance(factors_map, dict):
        raise ValueError("step_factors должен быть словарем или None")

    new_active_minutes = 0.0
    new_waiting_minutes = 0.0

    for step in process["steps"]:
        step_id = step.get("step_id")
        step_cfg = factors_map.get(step_id, {}) if step_id else {}

        if not isinstance(step_cfg, dict):
            raise ValueError("Множители для шага должны быть словарем")

        proc_factor = step_cfg.get("processing_factor", 1.0)
        wait_factor = step_cfg.get("waiting_factor", 1.0)

        if proc_factor < 0 or wait_factor < 0:
            raise ValueError("Множители для шага не могут быть отрицательными")

        new_active_minutes += step["processing_min"] * proc_factor
        new_waiting_minutes += step["waiting_min"] * wait_factor

    new_cycle_minutes = new_active_minutes + new_waiting_minutes
    new_labor_hours, new_labor_cost_rub = _calc_labor_metrics(process["monthly_volume"], new_active_minutes, process["hourly_cost_rub"])

    return _build_metrics_payload(
        process["process_id"],
        new_active_minutes,
        new_waiting_minutes,
        new_labor_hours,
        new_labor_cost_rub,
        extra={
            "saved_cycle_minutes": as_is["cycle_minutes"] - new_cycle_minutes,
            "saved_monthly_labor_cost_rub": as_is["monthly_labor_cost_rub"] - new_labor_cost_rub,
        },
    )