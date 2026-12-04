def calculate_as_is(process: dict) -> dict:
    steps = process["steps"]
    monthly_volume = process["monthly_volume"]
    hourly_cost_rub = process["hourly_cost_rub"]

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