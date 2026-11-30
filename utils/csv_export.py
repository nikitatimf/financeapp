import csv
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from core.models import Transaction


def export_transactions(transactions: list[Transaction], filepath: Path) -> None:
    """Экспорт списка операций в CSV. UTF-8 с BOM для корректного Excel."""
    with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([
            "Дата", "Тип", "Сумма", "Счёт", "Категория",
            "Контрагент", "Комментарий", "Создано",
        ])
        for tx in transactions:
            writer.writerow([
                tx.operation_date.strftime("%d.%m.%Y"),
                "Доход" if tx.operation_type == "income" else "Расход",
                f"{tx.amount:.2f}".replace(".", ","),
                tx.account.name,
                tx.category.name,
                tx.counterparty.name if tx.counterparty else "",
                tx.comment or "",
                tx.created_at.strftime("%d.%m.%Y %H:%M") if tx.created_at else "",
            ])


def export_report(rows: list[dict], filepath: Path, *,
                  date_from: date, date_to: date, operation_type: str) -> None:
    """Экспорт отчёта по категориям в CSV."""
    total = sum((r["total"] for r in rows), Decimal("0"))

    with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([f"Отчёт по категориям: {'доходы' if operation_type == 'income' else 'расходы'}"])
        writer.writerow([f"Период: {date_from.strftime('%d.%m.%Y')} — {date_to.strftime('%d.%m.%Y')}"])
        writer.writerow([])
        writer.writerow(["Категория", "Сумма", "Доля, %"])
        for row in rows:
            share = (row["total"] / total * 100) if total > 0 else Decimal("0")
            writer.writerow([
                row["category_name"],
                f"{row['total']:.2f}".replace(".", ","),
                f"{share:.1f}".replace(".", ","),
            ])
        writer.writerow([])
        writer.writerow(["Итого", f"{total:.2f}".replace(".", ","), "100,0"])


def default_transactions_filename() -> str:
    return f"transactions_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"


def default_report_filename(date_from: date, date_to: date, op_type: str) -> str:
    type_part = "income" if op_type == "income" else "expense"
    return f"report_{type_part}_{date_from.isoformat()}_{date_to.isoformat()}.csv"