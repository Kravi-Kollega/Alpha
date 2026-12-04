def calculate_as_is(process: dict) -> dict:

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
