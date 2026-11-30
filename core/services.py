from datetime import date
from decimal import Decimal

from peewee import JOIN, fn

from core.database import db
from core.models import Account, Category, Counterparty, Item, ItemGroup, Transaction
import logging
from datetime import date, timedelta
logger = logging.getLogger(__name__)


# ---------- Справочники: счета ----------

def create_account(name: str, account_type: str) -> Account:
    if account_type not in ("cash", "bank"):
        raise ValueError(f"Недопустимый тип счёта: {account_type}")
    if not name.strip():
        raise ValueError("Название счёта не может быть пустым")
    return Account.create(name=name.strip(), type=account_type)


def list_accounts(only_active: bool = True) -> list[Account]:
    query = Account.select().order_by(Account.name)
    if only_active:
        query = query.where(Account.is_active == True)  # noqa: E712
    return list(query)


def update_account(account: Account, *, name: str | None = None,
                   account_type: str | None = None,
                   is_active: bool | None = None) -> Account:
    with db.atomic():
        if name is not None:
            if not name.strip():
                raise ValueError("Название счёта не может быть пустым")
            account.name = name.strip()
        if account_type is not None:
            if account_type not in ("cash", "bank"):
                raise ValueError(f"Недопустимый тип счёта: {account_type}")
            account.type = account_type
        if is_active is not None:
            account.is_active = is_active
        account.save()
    return account


# ---------- Справочники: категории ----------

def create_category(name: str, operation_type: str) -> Category:
    if operation_type not in ("income", "expense"):
        raise ValueError(f"Недопустимый тип операции: {operation_type}")
    if not name.strip():
        raise ValueError("Название категории не может быть пустым")
    return Category.create(name=name.strip(), operation_type=operation_type)

def update_category(category: Category, *, name: str | None = None,
                    operation_type: str | None = None,
                    is_active: bool | None = None) -> Category:
    with db.atomic():
        if name is not None:
            if not name.strip():
                raise ValueError("Название категории не может быть пустым")
            category.name = name.strip()
        if operation_type is not None:
            if operation_type not in ("income", "expense"):
                raise ValueError(f"Недопустимый тип операции: {operation_type}")
            # Менять тип у категории с операциями нельзя — иначе рассинхрон
            if category.operation_type != operation_type and category.transactions.exists():
                raise ValueError(
                    "Нельзя изменить тип категории: есть привязанные операции"
                )
            category.operation_type = operation_type
        if is_active is not None:
            category.is_active = is_active
        category.save()
    return category

def list_categories(operation_type: str | None = None,
                    only_active: bool = True) -> list[Category]:
    query = Category.select().order_by(Category.name)
    if only_active:
        query = query.where(Category.is_active == True)  # noqa: E712
    if operation_type is not None:
        if operation_type not in ("income", "expense"):
            raise ValueError(f"Недопустимый тип операции: {operation_type}")
        query = query.where(Category.operation_type == operation_type)
    return list(query)


# ---------- Справочники: контрагенты ----------

def create_counterparty(name: str, inn: str | None = None) -> Counterparty:
    if not name.strip():
        raise ValueError("Название контрагента не может быть пустым")
    return Counterparty.create(name=name.strip(), inn=inn)

def update_counterparty(counterparty: Counterparty, *, name: str | None = None,
                        inn: str | None = None,
                        is_active: bool | None = None) -> Counterparty:
    with db.atomic():
        if name is not None:
            if not name.strip():
                raise ValueError("Название контрагента не может быть пустым")
            counterparty.name = name.strip()
        if inn is not None:
            counterparty.inn = inn.strip() or None
        if is_active is not None:
            counterparty.is_active = is_active
        counterparty.save()
    return counterparty

def list_counterparties(only_active: bool = True) -> list[Counterparty]:
    query = Counterparty.select().order_by(Counterparty.name)
    if only_active:
        query = query.where(Counterparty.is_active == True)  # noqa: E712
    return list(query)


# ---------- Операции ----------

def create_transaction(
    *,
    operation_date: date,
    amount: Decimal | str | int | float,
    operation_type: str,
    account_id: int,
    category_id: int,
    counterparty_id: int | None = None,
    item_id: int | None = None,
    quantity=None,
    comment: str | None = None,
) -> Transaction:
    if operation_type not in ("income", "expense"):
        raise ValueError(f"Недопустимый тип операции: {operation_type}")

    try:
        amount_dec = Decimal(str(amount))
    except Exception as e:
        raise ValueError(f"Некорректная сумма: {amount!r}") from e
    if amount_dec <= 0:
        raise ValueError("Сумма операции должна быть больше нуля")

    try:
        account = Account.get_by_id(account_id)
    except Account.DoesNotExist as e:
        raise ValueError(f"Счёт с id={account_id} не найден") from e
    if not account.is_active:
        raise ValueError(f"Счёт «{account.name}» деактивирован")

    try:
        category = Category.get_by_id(category_id)
    except Category.DoesNotExist as e:
        raise ValueError(f"Категория с id={category_id} не найдена") from e
    if not category.is_active:
        raise ValueError(f"Категория «{category.name}» деактивирована")
    if category.operation_type != operation_type:
        raise ValueError(
            f"Категория «{category.name}» для типа «{category.operation_type}», "
            f"а не «{operation_type}»"
        )

    counterparty = None
    if counterparty_id is not None:
        try:
            counterparty = Counterparty.get_by_id(counterparty_id)
        except Counterparty.DoesNotExist as e:
            raise ValueError(f"Контрагент с id={counterparty_id} не найден") from e

    item, qty_dec = _resolve_item(item_id, quantity, operation_type)

    with db.atomic():
        tx = Transaction.create(
            operation_date=operation_date,
            amount=amount_dec,
            operation_type=operation_type,
            account=account,
            category=category,
            counterparty=counterparty,
            item=item,
            quantity=qty_dec,
            comment=(comment.strip() if comment else None),
        )
        if item is not None and item.kind == "product":
            _apply_stock_delta(item.id, qty_dec, operation_type == "income")
        return tx


def _resolve_item(item_id, quantity, operation_type):
    """Возвращает (item, quantity_decimal). Валидирует остаток для продажи."""
    if item_id is None:
        return None, None
    try:
        item = Item.get_by_id(item_id)
    except Item.DoesNotExist as e:
        raise ValueError(f"Товар/услуга с id={item_id} не найден") from e
    if not item.is_active:
        raise ValueError(f"«{item.name}» деактивирован")

    if quantity is None:
        raise ValueError("Укажите количество")
    try:
        qty_dec = Decimal(str(quantity))
    except Exception as e:
        raise ValueError(f"Некорректное количество: {quantity!r}") from e
    if qty_dec <= 0:
        raise ValueError("Количество должно быть больше нуля")

    if operation_type == "income" and item.kind == "product":
        if item.quantity < qty_dec:
            raise ValueError(
                f"Недостаточно «{item.name}» на складе: "
                f"есть {item.quantity}, нужно {qty_dec}"
            )
    return item, qty_dec


def _apply_stock_delta(item_id: int, qty: Decimal, is_sale: bool,
                        reverse: bool = False) -> None:
    """Продажа: -qty. Закупка: +qty. reverse=True — обратное действие."""
    item = Item.get_or_none(Item.id == item_id)
    if item is None or item.kind != "product":
        return
    delta = -qty if is_sale else qty
    if reverse:
        delta = -delta
    (Item.update(quantity=Item.quantity + delta)
         .where(Item.id == item_id)
         .execute())

def update_transaction(
    transaction: Transaction,
    *,
    operation_date: date,
    amount: Decimal | str | int | float,
    operation_type: str,
    account_id: int,
    category_id: int,
    counterparty_id: int | None = None,
    item_id: int | None = None,
    quantity=None,
    comment: str | None = None,
) -> Transaction:
    if operation_type not in ("income", "expense"):
        raise ValueError(f"Недопустимый тип операции: {operation_type}")

    try:
        amount_dec = Decimal(str(amount))
    except Exception as e:
        raise ValueError(f"Некорректная сумма: {amount!r}") from e
    if amount_dec <= 0:
        raise ValueError("Сумма операции должна быть больше нуля")

    try:
        account = Account.get_by_id(account_id)
    except Account.DoesNotExist as e:
        raise ValueError(f"Счёт с id={account_id} не найден") from e
    if not account.is_active:
        raise ValueError(f"Счёт «{account.name}» деактивирован")

    try:
        category = Category.get_by_id(category_id)
    except Category.DoesNotExist as e:
        raise ValueError(f"Категория с id={category_id} не найдена") from e
    if not category.is_active:
        raise ValueError(f"Категория «{category.name}» деактивирована")
    if category.operation_type != operation_type:
        raise ValueError(
            f"Категория «{category.name}» для типа «{category.operation_type}», "
            f"а не «{operation_type}»"
        )

    counterparty = None
    if counterparty_id is not None:
        try:
            counterparty = Counterparty.get_by_id(counterparty_id)
        except Counterparty.DoesNotExist as e:
            raise ValueError(f"Контрагент с id={counterparty_id} не найден") from e

    # Сначала откатываем старое изменение остатка
    old_item_id = transaction.item_id
    old_qty = transaction.quantity
    old_is_sale = transaction.operation_type == "income"

    # Резолвим новый товар/кол-во
    new_item, new_qty = _resolve_item(item_id, quantity, operation_type)

    with db.atomic():
        if old_item_id is not None and old_qty is not None:
            _apply_stock_delta(old_item_id, old_qty, old_is_sale, reverse=True)

        if new_item is not None and new_item.kind == "product":
            # Пересчитать остаток с учётом отката
            current = Item.get_by_id(new_item.id).quantity
            if operation_type == "income" and current < new_qty:
                raise ValueError(
                    f"Недостаточно «{new_item.name}»: есть {current}, нужно {new_qty}"
                )
            _apply_stock_delta(new_item.id, new_qty, operation_type == "income")

        transaction.operation_date = operation_date
        transaction.amount = amount_dec
        transaction.operation_type = operation_type
        transaction.account = account
        transaction.category = category
        transaction.counterparty = counterparty
        transaction.item = new_item
        transaction.quantity = new_qty
        transaction.comment = (comment.strip() if comment else None)
        transaction.save()
    return transaction

def delete_transaction(transaction: Transaction) -> None:
    with db.atomic():
        if transaction.item_id is not None and transaction.quantity is not None:
            _apply_stock_delta(
                transaction.item_id,
                transaction.quantity,
                transaction.operation_type == "income",
                reverse=True,
            )
        transaction.delete_instance()


# ---------- Отчёты ----------

def get_account_balance(account_id: int,
                        date_from: date | None = None,
                        date_to: date | None = None) -> Decimal:
    """Сальдо по счёту: приход - расход."""
    query = Transaction.select().where(Transaction.account_id == account_id)
    if date_from is not None:
        query = query.where(Transaction.operation_date >= date_from)
    if date_to is not None:
        query = query.where(Transaction.operation_date <= date_to)

    balance = Decimal("0")
    for tx in query:
        if tx.operation_type == "income":
            balance += tx.amount
        else:
            balance -= tx.amount
    return balance


def get_total_balance(date_from: date | None = None,
                      date_to: date | None = None) -> Decimal:
    """Общее сальдо по всем активным счетам."""
    total = Decimal("0")
    for account in list_accounts(only_active=True):
        total += get_account_balance(account.id, date_from, date_to)
    return total


def list_transactions(
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    account_id: int | None = None,
    category_id: int | None = None,
    counterparty_id: int | None = None,
    operation_type: str | None = None,
    comment_search: str | None = None,
    limit: int | None = None,
) -> list[Transaction]:
    query = Transaction.select().join(Account).switch(Transaction).join(Category)
    if date_from is not None:
        query = query.where(Transaction.operation_date >= date_from)
    if date_to is not None:
        query = query.where(Transaction.operation_date <= date_to)
    if account_id is not None:
        query = query.where(Transaction.account_id == account_id)
    if category_id is not None:
        query = query.where(Transaction.category_id == category_id)
    if counterparty_id is not None:
        query = query.where(Transaction.counterparty_id == counterparty_id)
    if operation_type is not None:
        if operation_type not in ("income", "expense"):
            raise ValueError(f"Недопустимый тип операции: {operation_type}")
        query = query.where(Transaction.operation_type == operation_type)
    if comment_search:
        # LIKE '%значение%' с экранированием спецсимволов (% _ \) — их делает сам Peewee
        query = query.where(Transaction.comment.contains(comment_search))

    query = query.order_by(Transaction.operation_date.desc(),
                           Transaction.id.desc())
    if limit is not None:
        query = query.limit(limit)
    return list(query)


def get_report_by_category(date_from: date, date_to: date,
                           operation_type: str) -> list[dict]:
    """Агрегированный отчёт по категориям за период."""
    if operation_type not in ("income", "expense"):
        raise ValueError(f"Недопустимый тип операции: {operation_type}")

    total_field = fn.SUM(Transaction.amount)

    query = (
        Transaction
        .select(
            Category.id.alias("category_id"),
            Category.name.alias("category_name"),
            total_field.alias("total"),
        )
        .join(Category)
        .where(
            (Transaction.operation_date >= date_from)
            & (Transaction.operation_date <= date_to)
            & (Transaction.operation_type == operation_type)
        )
        .group_by(Category.id, Category.name)
        .order_by(total_field.desc())
    )
    return [
        {"category_id": row.category_id,
         "category_name": row.category_name,
         "total": Decimal(str(row.total))}
        for row in query
    ]


def get_dashboard_summary(date_from: date, date_to: date) -> dict:
    """Сводка для главного экрана: доходы, расходы, сальдо за период."""
    income = (Transaction
              .select(fn.SUM(Transaction.amount))
              .where((Transaction.operation_type == "income")
                     & (Transaction.operation_date >= date_from)
                     & (Transaction.operation_date <= date_to))
              .scalar() or Decimal("0"))
    expense = (Transaction
               .select(fn.SUM(Transaction.amount))
               .where((Transaction.operation_type == "expense")
                      & (Transaction.operation_date >= date_from)
                      & (Transaction.operation_date <= date_to))
               .scalar() or Decimal("0"))
    return {
        "income": Decimal(str(income)),
        "expense": Decimal(str(expense)),
        "net": Decimal(str(income)) - Decimal(str(expense)),
        "total_balance": get_total_balance(),
    }

def get_monthly_totals(date_from: date, date_to: date) -> list[dict]:
    """Помесячные суммы доходов и расходов за период.

    Возвращает список словарей вида:
        {"month": "2025-01", "income": Decimal, "expense": Decimal}
    Месяцы без операций не пропускаются — возвращаются с нулями.
    """
    if date_from > date_to:
        raise ValueError("Дата «С» не может быть позже «Даты По»")

    # Собираем сырые агрегаты из SQL
    raw = (
        Transaction
        .select(
            fn.strftime("%Y-%m", Transaction.operation_date).alias("month"),
            Transaction.operation_type.alias("op_type"),
            fn.SUM(Transaction.amount).alias("total"),
        )
        .where(
            (Transaction.operation_date >= date_from)
            & (Transaction.operation_date <= date_to)
        )
        .group_by(
            fn.strftime("%Y-%m", Transaction.operation_date),
            Transaction.operation_type,
        )
    )

    # Складываем в словарь: {month: {"income": X, "expense": Y}}
    by_month: dict[str, dict[str, Decimal]] = {}
    for row in raw:
        bucket = by_month.setdefault(
            row.month, {"income": Decimal("0"), "expense": Decimal("0")},
        )
        bucket[row.op_type] = Decimal(str(row.total))

    # Досчитываем пропущенные месяцы — чтобы на графике не было разрывов
    result: list[dict] = []
    year, month = date_from.year, date_from.month
    while (year, month) <= (date_to.year, date_to.month):
        key = f"{year:04d}-{month:02d}"
        bucket = by_month.get(key, {"income": Decimal("0"), "expense": Decimal("0")})
        result.append({
            "month": key,
            "income": bucket["income"],
            "expense": bucket["expense"],
        })
        month += 1
        if month > 12:
            month = 1
            year += 1
    return result

# ---------- Главный экран: KPI и график ----------

_PERIOD_RANGES = {
    "day": ("today", None),
    "week": ("week", None),
    "month": ("month", None),
    "year": ("year", None),
}


def _period_range(period: str) -> tuple[date, date]:
    today = date.today()
    if period == "day":
        return today, today
    if period == "week":
        return today - timedelta(days=6), today
    if period == "month":
        return today - timedelta(days=29), today
    if period == "year":
        return today.replace(month=1, day=1), today
    raise ValueError(f"Неизвестный период: {period}")


def get_dashboard_kpi(period: str) -> dict:
    """KPI за период: выручка, себестоимость, прибыль, средний чек."""
    d_from, d_to = _period_range(period)

    income = (Transaction
              .select(fn.SUM(Transaction.amount))
              .where((Transaction.operation_type == "income")
                     & (Transaction.operation_date >= d_from)
                     & (Transaction.operation_date <= d_to))
              .scalar() or Decimal("0"))
    expense = (Transaction
               .select(fn.SUM(Transaction.amount))
               .where((Transaction.operation_type == "expense")
                      & (Transaction.operation_date >= d_from)
                      & (Transaction.operation_date <= d_to))
               .scalar() or Decimal("0"))
    income_count = (Transaction
                    .select(fn.COUNT(Transaction.id))
                    .where((Transaction.operation_type == "income")
                           & (Transaction.operation_date >= d_from)
                           & (Transaction.operation_date <= d_to))
                    .scalar() or 0)

    revenue = Decimal(str(income))
    cost = Decimal(str(expense))
    profit = revenue - cost
    avg_check = (revenue / income_count) if income_count > 0 else Decimal("0")

    return {
        "revenue": revenue,
        "cost": cost,
        "profit": profit,
        "avg_check": avg_check,
        "date_from": d_from,
        "date_to": d_to,
    }


def get_dashboard_chart(period: str) -> dict | None:
    """Данные для графика. Для периода «день» возвращает None — графика нет."""
    if period == "day":
        return None
    d_from, d_to = _period_range(period)
    if period == "year":
        return _chart_by_months(d_from, d_to)
    return _chart_by_days(d_from, d_to)


def _chart_by_days(d_from: date, d_to: date) -> dict:
    raw = (Transaction
           .select(
               Transaction.operation_date.alias("d"),
               Transaction.operation_type.alias("op_type"),
               fn.SUM(Transaction.amount).alias("total"),
           )
           .where((Transaction.operation_date >= d_from)
                  & (Transaction.operation_date <= d_to))
           .group_by(Transaction.operation_date, Transaction.operation_type))

    by_day: dict[date, dict[str, Decimal]] = {}
    for row in raw:
        bucket = by_day.setdefault(row.d, {"income": Decimal("0"), "expense": Decimal("0")})
        bucket[row.op_type] = Decimal(str(row.total))

    labels, incomes, expenses = [], [], []
    current = d_from
    while current <= d_to:
        labels.append(current.strftime("%d.%m"))
        bucket = by_day.get(current, {"income": Decimal("0"), "expense": Decimal("0")})
        incomes.append(float(bucket["income"]))
        expenses.append(float(bucket["expense"]))
        current += timedelta(days=1)

    return {"labels": labels, "income": incomes, "expense": expenses,
            "title": f"Динамика {d_from.strftime('%d.%m.%Y')} — {d_to.strftime('%d.%m.%Y')}"}


def _chart_by_months(d_from: date, d_to: date) -> dict:
    raw = (Transaction
           .select(
               fn.strftime("%Y-%m", Transaction.operation_date).alias("m"),
               Transaction.operation_type.alias("op_type"),
               fn.SUM(Transaction.amount).alias("total"),
           )
           .where((Transaction.operation_date >= d_from)
                  & (Transaction.operation_date <= d_to))
           .group_by(fn.strftime("%Y-%m", Transaction.operation_date),
                     Transaction.operation_type))

    by_month: dict[str, dict[str, Decimal]] = {}
    for row in raw:
        bucket = by_month.setdefault(row.m, {"income": Decimal("0"), "expense": Decimal("0")})
        bucket[row.op_type] = Decimal(str(row.total))

    labels, incomes, expenses = [], [], []
    year, month = d_from.year, d_from.month
    while (year, month) <= (d_to.year, d_to.month):
        key = f"{year:04d}-{month:02d}"
        labels.append(f"{month:02d}.{year}")
        bucket = by_month.get(key, {"income": Decimal("0"), "expense": Decimal("0")})
        incomes.append(float(bucket["income"]))
        expenses.append(float(bucket["expense"]))
        month += 1
        if month > 12:
            month = 1
            year += 1

    return {"labels": labels, "income": incomes, "expense": expenses,
            "title": "Динамика по месяцам"}

# ---------- Каталог: группы ----------

def create_item_group(name: str) -> ItemGroup:
    if not name.strip():
        raise ValueError("Название группы не может быть пустым")
    return ItemGroup.create(name=name.strip())


def update_item_group(group: ItemGroup, *, name: str | None = None,
                      is_active: bool | None = None) -> ItemGroup:
    with db.atomic():
        if name is not None:
            if not name.strip():
                raise ValueError("Название группы не может быть пустым")
            group.name = name.strip()
        if is_active is not None:
            group.is_active = is_active
        group.save()
    return group


def list_item_groups(only_active: bool = True) -> list[ItemGroup]:
    query = ItemGroup.select().order_by(ItemGroup.name)
    if only_active:
        query = query.where(ItemGroup.is_active == True)  # noqa: E712
    return list(query)


# ---------- Каталог: товары и услуги ----------
def create_item(name: str, group_id: int | None, kind: str,
                cost_price=0, retail_price=0, quantity=0) -> Item:
    if not name.strip():
        raise ValueError("Название не может быть пустым")
    if kind not in ("product", "service"):
        raise ValueError(f"Недопустимый тип: {kind}")

    group = None
    if group_id is not None:
        try:
            group = ItemGroup.get_by_id(group_id)
        except ItemGroup.DoesNotExist as e:
            raise ValueError(f"Группа с id={group_id} не найдена") from e
        if not group.is_active:
            raise ValueError(f"Группа «{group.name}» деактивирована")

    cost_dec = Decimal(str(cost_price))
    retail_dec = Decimal(str(retail_price))
    qty_dec = Decimal(str(quantity))
    if cost_dec < 0 or retail_dec < 0 or qty_dec < 0:
        raise ValueError("Цены и количество не могут быть отрицательными")

    return Item.create(
        name=name.strip(),
        group=group,
        kind=kind,
        cost_price=cost_dec,
        retail_price=retail_dec,
        quantity=qty_dec,
    )


_ITEM_UNSET = object()


def update_item(item: Item, *, name=_ITEM_UNSET, group_id=_ITEM_UNSET,
                kind=_ITEM_UNSET, cost_price=_ITEM_UNSET,
                retail_price=_ITEM_UNSET, quantity=_ITEM_UNSET,
                is_active=_ITEM_UNSET) -> Item:
    with db.atomic():
        if name is not _ITEM_UNSET:
            if not name.strip():
                raise ValueError("Название не может быть пустым")
            item.name = name.strip()
        if group_id is not _ITEM_UNSET:
            if group_id is None:
                item.group = None
            else:
                try:
                    group = ItemGroup.get_by_id(group_id)
                except ItemGroup.DoesNotExist as e:
                    raise ValueError(f"Группа с id={group_id} не найдена") from e
                item.group = group
        if kind is not _ITEM_UNSET:
            if kind not in ("product", "service"):
                raise ValueError(f"Недопустимый тип: {kind}")
            item.kind = kind
        if cost_price is not _ITEM_UNSET:
            v = Decimal(str(cost_price))
            if v < 0:
                raise ValueError("Цена закупки не может быть отрицательной")
            item.cost_price = v
        if retail_price is not _ITEM_UNSET:
            v = Decimal(str(retail_price))
            if v < 0:
                raise ValueError("Цена не может быть отрицательной")
            item.retail_price = v
        if quantity is not _ITEM_UNSET:
            v = Decimal(str(quantity))
            if v < 0:
                raise ValueError("Количество не может быть отрицательным")
            item.quantity = v
        if is_active is not _ITEM_UNSET:
            item.is_active = is_active
        item.save()
    return item


def list_items(*, group_id: int | None = None, kind: str | None = None,
               only_active: bool = True) -> list[Item]:
    # LEFT OUTER JOIN — чтобы товары без папки тоже попадали в список
    query = Item.select().join(ItemGroup, JOIN.LEFT_OUTER).switch(Item)
    if only_active:
        query = query.where(Item.is_active == True)  # noqa: E712
    if group_id is not None:
        query = query.where(Item.group_id == group_id)
    if kind is not None:
        if kind not in ("product", "service"):
            raise ValueError(f"Недопустимый тип: {kind}")
        query = query.where(Item.kind == kind)
    return list(query.order_by(Item.name))


def get_warehouse_summary() -> dict:
    """Сводка по складу — только товары (kind='product')."""
    products = list_items(kind="product", only_active=True)
    total_qty = Decimal("0")
    total_retail = Decimal("0")
    total_cost = Decimal("0")
    for p in products:
        total_qty += p.quantity
        total_retail += p.quantity * p.retail_price
        total_cost += p.quantity * p.cost_price
    return {
        "products_count": len(products),
        "total_qty": total_qty,
        "total_retail": total_retail,
        "total_cost": total_cost,
    }