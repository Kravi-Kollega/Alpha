"""Собираем главные функции движка в одном месте, чтобы не писать длинные пути импорта."""

from engine.analyzer import find_bottlenecks, simulate_to_be
from engine.calculator import calculate_as_is, calculate_to_be

__all__ = [
    "calculate_as_is",
    "calculate_to_be",
    "find_bottlenecks",
    "simulate_to_be",
]