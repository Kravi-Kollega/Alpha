from engine.calculator import calculate_as_is
from engine.calculator import calculate_to_be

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


def simulate_to_be(process: dict, step_factors: dict | None=None, top_n: int=3) -> dict:
    
    as_is = calculate_as_is(process)
    bottlenecks = find_bottlenecks(process, top_n=top_n)
    to_be = calculate_to_be(process, step_factors=step_factors)

    return {
        "process_id": process["process_id"],
        "as_is": as_is,
        "bottlenecks": bottlenecks,
        "to_be": to_be,
    }