from decimal import Decimal


def format_money(value: Decimal | int | float | str) -> str:
    """Форматирует число в денежную строку с пробелами-разделителями."""
    dec = Decimal(str(value))
    # Округляем до 2 знаков (на случай, если пришёл "сырой" float)
    dec = dec.quantize(Decimal("0.01"))
    # Форматируем: запятая как десятичный разделитель, пробел как разделитель тысяч
    formatted = f"{dec:,.2f}"
    formatted = formatted.replace(",", " ").replace(".", ",")
    return f"{formatted} ₽"

def format_quantity(value) -> str:
    """Форматирует количество: целое — без дробной части, дробное — до 3 знаков."""
    dec = Decimal(str(value))
    if dec == dec.to_integral_value():
        return f"{int(dec):,}".replace(",", " ") + " шт"
    formatted = f"{dec:,.3f}".replace(",", " ").replace(".", ",")
    formatted = formatted.rstrip("0").rstrip(",")
    return formatted + " шт"