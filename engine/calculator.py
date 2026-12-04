def calculate_as_is(process: dict, ) -> dict:

    if not isinstance(process, dict):
        raise ValueError("process должен быть словарем")

    required_keys = ("process_id", "steps", "monthly_volume", "hourly_cost_rub")
    for key in required_keys:
        if key not in process:
            raise ValueError(f"Отсутствует обязательное поле: {key}")
        

    steps = process["steps"]
    monthly_volume = process["monthly_volume"]
    hourly_cost_rub = process["hourly_cost_rub"]


    if not isinstance(steps, list) or len(steps) == 0:
        raise ValueError("Поле 'steps' должно быть непустым списком")

    if monthly_volume < 0 or hourly_cost_rub < 0:
        raise ValueError("monthly_volume и hourly_cost_rub не могут быть отрицательными")

    
    active_minutes = sum(step["processing_min"] for step in steps)
    waiting_minutes = sum(step["waiting_min"] for step in steps)
    cycle_minutes = active_minutes + waiting_minutes

    monthly_labor_hours = monthly_volume * active_minutes / 60
    monthly_labor_cost_rub = monthly_labor_hours * hourly_cost_rub


    return {
        "process_id": process["process_id"],
        "active_minutes": active_minutes,
        "waiting_minutes": waiting_minutes,
        "cycle_minutes": cycle_minutes,
        "monthly_labor_hours": monthly_labor_hours,
        "monthly_labor_cost_rub": monthly_labor_cost_rub,
    }


def calculate_to_be(process: dict, step_factors: dict | None=None) -> dict:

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
            raise ValueError(f"Множители для шага должны быть словарем")

        proc_factor = step_cfg.get("processing_factor", 1.0)
        wait_factor = step_cfg.get("waiting_factor", 1.0)

        if proc_factor < 0 or wait_factor < 0:
            raise ValueError("Множители для шага не могут быть отрицательными")

        new_active_minutes += step["processing_min"] * proc_factor
        new_waiting_minutes += step["waiting_min"] * wait_factor

    new_cycle_minutes = new_active_minutes + new_waiting_minutes
    monthly_volume = process["monthly_volume"]
    hourly_cost_rub = process["hourly_cost_rub"]

    new_labor_hours = monthly_volume * new_active_minutes / 60
    new_labor_cost_rub = new_labor_hours * hourly_cost_rub
    
    return {
        "process_id": process["process_id"],
        "active_minutes": new_active_minutes,
        "waiting_minutes": new_waiting_minutes,
        "cycle_minutes": new_cycle_minutes,
        "monthly_labor_hours": new_labor_hours,
        "monthly_labor_cost_rub": new_labor_cost_rub,
        "saved_cycle_minutes": as_is["cycle_minutes"] - new_cycle_minutes,
        "saved_monthly_labor_cost_rub": as_is["monthly_labor_cost_rub"] - new_labor_cost_rub,
    }