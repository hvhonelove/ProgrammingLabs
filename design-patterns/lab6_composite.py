"""
Лабораторная работа № 6. Вариант 4 — Паттерн «Компоновщик» (Composite).
Предметная область: Android-приложение «Исторический справочник автомобильного концерна Volkswagen».
"""

from abc import ABC, abstractmethod
from typing import List


class CatalogComponent(ABC):
    """Абстрактный компонент иерархии исторического справочника (Component)."""

    def __init__(self, name: str) -> None:
        self.name = name

    @abstractmethod
    def display(self, indent: int = 0) -> None:
        """Рекурсивно выводит элемент или ветвь каталога."""

    @abstractmethod
    def count_models(self) -> int:
        """Возвращает количество моделей в узле или поддереве."""

    @abstractmethod
    def total_production_thousands(self) -> int:
        """Возвращает суммарный тираж выпуска (тыс. шт.) по узлу или поддереву."""


class CarModelLeaf(CatalogComponent):
    """Листовой элемент иерархии: конкретная историческая модель Volkswagen (Leaf)."""

    def __init__(self, name: str, year: int, power_hp: int, production_k: int) -> None:
        super().__init__(name)
        self.year = year
        self.power_hp = power_hp
        self.production_k = production_k

    def display(self, indent: int = 0) -> None:
        pad = "  " * indent
        print(
            f"{pad}- {self.name} ({self.year} г.) | {self.power_hp} л.с. | "
            f"Тираж: {self.production_k} тыс. шт."
        )

    def count_models(self) -> int:
        return 1

    def total_production_thousands(self) -> int:
        return self.production_k


class CatalogGroup(CatalogComponent):
    """Составной узел: эпоха, семейство или раздел справочника (Composite)."""

    def __init__(self, name: str, period: str) -> None:
        super().__init__(name)
        self.period = period
        self._children: List[CatalogComponent] = []

    def add(self, component: CatalogComponent) -> None:
        self._children.append(component)

    def remove(self, component: CatalogComponent) -> None:
        self._children.remove(component)

    def display(self, indent: int = 0) -> None:
        pad = "  " * indent
        print(
            f"{pad}[Раздел] {self.name} ({self.period}) — "
            f"моделей: {self.count_models()}, тираж: {self.total_production_thousands()} тыс. шт."
        )
        for child in self._children:
            child.display(indent + 1)

    def count_models(self) -> int:
        return sum(child.count_models() for child in self._children)

    def total_production_thousands(self) -> int:
        return sum(child.total_production_thousands() for child in self._children)


def build_vw_catalog() -> tuple[CatalogGroup, List[CatalogGroup]]:
    root = CatalogGroup("Исторический справочник Volkswagen", "1937–2026")

    classic = CatalogGroup("Эпоха основания и классики", "1937–1972")
    classic.add(CarModelLeaf("VW Type 1 (Beetle)", 1938, 25, 21529))
    classic.add(CarModelLeaf("VW Transporter T1", 1950, 25, 1800))
    classic.add(CarModelLeaf("VW Karmann Ghia", 1955, 30, 445))

    modern_ice = CatalogGroup("Эпоха массовых семейств", "1973–2018")
    golf_family = CatalogGroup("Семейство VW Golf", "1974–2019")
    golf_family.add(CarModelLeaf("VW Golf Mk1", 1974, 50, 6990))
    golf_family.add(CarModelLeaf("VW Golf Mk4", 1997, 105, 4990))
    modern_ice.add(golf_family)
    modern_ice.add(CarModelLeaf("VW Passat B1", 1973, 55, 2500))
    modern_ice.add(CarModelLeaf("VW Polo Mk1", 1975, 40, 1700))

    electric = CatalogGroup("Современная электромобильная эра", "2019–2026")
    electric.add(CarModelLeaf("VW ID.3", 2019, 204, 520))
    electric.add(CarModelLeaf("VW ID.4", 2020, 204, 710))

    root.add(classic)
    root.add(modern_ice)
    root.add(electric)
    return root, [root, classic, modern_ice, electric]


def main() -> None:
    root, sections = build_vw_catalog()
    print("Исторический справочник автомобильного концерна Volkswagen")
    print("\nВыберите действие:")
    print("  1 – Показать всю иерархию моделей и эпох концерна")
    print("  2 – Показать выбранную эпоху (раздел) и её статистику")
    print("  3 – Добавить новую модель в электромобильную эру и пересчитать дерево")
    choice = input("Ваш выбор (1/2/3): ").strip()

    if choice == "1":
        print("\n--- Полная структура справочника ---")
        root.display()
    elif choice == "2":
        print("\nДоступные разделы:")
        print("  1 – Эпоха основания и классики")
        print("  2 – Эпоха массовых семейств")
        print("  3 – Современная электромобильная эра")
        sec = input("Номер раздела (1/2/3): ").strip()
        idx = int(sec) if sec in {"1", "2", "3"} else 2
        node = sections[idx]
        print(f"\n--- Раздел: {node.name} ---")
        node.display()
    elif choice == "3":
        name = input("Название новой модели: ").strip() or "VW ID.7"
        try:
            year = int(input("Год выпуска: ").strip())
            power = int(input("Мощность (л.с.): ").strip())
            prod = int(input("Тираж (тыс. шт.): ").strip())
        except ValueError:
            print("Некорректные числовые параметры, применены значения по умолчанию.")
            year, power, prod = 2024, 286, 120
        sections[3].add(CarModelLeaf(name, year, power, prod))
        print("\n--- Обновлённая структура справочника ---")
        root.display()
    else:
        print("Неверный выбор, отображена полная структура по умолчанию.")
        root.display()


if __name__ == "__main__":
    main()
