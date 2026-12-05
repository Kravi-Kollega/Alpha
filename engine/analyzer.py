from engine.calculator import calculate_as_is, calculate_to_be


def _build_step_summary(step: dict, index: int) -> dict:
    """Собирает краткую сводку по шагу для поиска узких мест."""
    processing_min = step["processing_min"]
    waiting_min = step["waiting_min"]
    return {
        "step_id": step.get("step_id", f"step_{index + 1}"),
        "name": step.get("name") or step.get("title") or step.get("role") or "",
        "processing_min": processing_min,
        "waiting_min": waiting_min,
        "total_minutes": processing_min + waiting_min,
    }


def find_bottlenecks(process: dict, top_n: int = 3) -> list[dict]:
    """Ищет самые долгие шаги процесса по суммарному времени (работа + ожидание).

    Сначала прогоняем процесс через calculate_as_is, чтобы не упасть на кривых
    входных данных, сортируем шаги по убыванию total_minutes и берём топ-N.
    """
    calculate_as_is(process)

    if not isinstance(top_n, int) or isinstance(top_n, bool) or top_n <= 0:
        raise ValueError("top_n должен быть положительным целым числом")

    ranked = [_build_step_summary(step, idx) for idx, step in enumerate(process["steps"])]
    ranked.sort(key=lambda item: item["total_minutes"], reverse=True)
    return ranked[:top_n]


def simulate_to_be(process: dict, step_factors: dict | None = None, top_n: int = 3) -> dict:
    """Собирает полный прогон в одном словаре: As-Is, топ узких мест и To-Be.

    Удобно дёргать одной функцией, когда нужно сразу получить базовые метрики,
    главные тормоза процесса и результат пересчёта по коэффициентам.
    """
    return {
        "process_id": process["process_id"],
        "as_is": calculate_as_is(process),
        "bottlenecks": find_bottlenecks(process, top_n=top_n),
        "to_be": calculate_to_be(process, step_factors=step_factors),
    }