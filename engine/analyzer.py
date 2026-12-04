from engine.calculator import calculate_as_is

def find_bottlenecks(process: dict, top_n: int=3) -> list[dict]:
    calculate_as_is(process)

    if not isinstance(top_n, int) or top_n <= 0:
        raise ValueError("top_n должен быть положительным челым числом")


    ranked = []
    for index, step in enumerate(process["steps"]):
        processing_min = step["processing_min"]
        waiting_min = step["waiting_min"]
        total_minutes = processing_min + waiting_min

        ranked.append({
            "step_id": step.get("step_id", f"step_{index + 1}"),
            "name": step.get("name") or step.get("title") or step.get("role") or "",
            "processing_min": processing_min,
            "waiting_min": waiting_min,
            "total_minutes": total_minutes,
        })

    ranked.sort(key=lambda item: item["total_minutes"], reverse=True)

    return ranked[:top_n]