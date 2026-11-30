from datetime import datetime

from peewee import (
    BooleanField,
    CharField,
    DateField,
    DateTimeField,
    DecimalField,
    ForeignKeyField,
    Model,
    TextField,
)

from core.database import db


class BaseModel(Model):
    class Meta:
        database = db


class Account(BaseModel):
    name = CharField(unique=True, max_length=100)
    type = CharField(
        choices=[("cash", "Наличные"), ("bank", "Безналичные")],
        max_length=10,
    )
    is_active = BooleanField(default=True)

    class Meta:
        table_name = "accounts"


class Counterparty(BaseModel):
    name = CharField(max_length=200)
    inn = CharField(null=True, max_length=12)
    is_active = BooleanField(default=True)

    class Meta:
        table_name = "counterparties"


class Category(BaseModel):
    name = CharField(max_length=100)
    operation_type = CharField(
        choices=[("income", "Доход"), ("expense", "Расход")],
        max_length=10,
    )
    is_active = BooleanField(default=True)

    class Meta:
        table_name = "categories"


class ItemGroup(BaseModel):
    name = CharField(max_length=100, unique=True)
    is_active = BooleanField(default=True)

    class Meta:
        table_name = "item_groups"


class Item(BaseModel):
    ITEM_KINDS = [("product", "Товар"), ("service", "Услуга")]

    name = CharField(max_length=200)
    group = ForeignKeyField(
        ItemGroup, backref="items", on_delete="RESTRICT", index=True,
        null=True,
    )
    kind = CharField(choices=ITEM_KINDS, max_length=10)
    cost_price = DecimalField(max_digits=15, decimal_places=2, auto_round=True, default=0)
    retail_price = DecimalField(max_digits=15, decimal_places=2, auto_round=True, default=0)
    quantity = DecimalField(max_digits=15, decimal_places=3, auto_round=True, default=0)
    is_active = BooleanField(default=True)

    class Meta:
        table_name = "items"
        indexes = (
            (("name",), False),
        )


class Transaction(BaseModel):
    operation_date = DateField(index=True)
    amount = DecimalField(max_digits=15, decimal_places=2, auto_round=True)
    operation_type = CharField(
        choices=[("income", "Доход"), ("expense", "Расход")],
        max_length=10,
    )
    account = ForeignKeyField(
        Account,
        backref="account_transactions",
        on_delete="RESTRICT",
        index=True,
    )
    category = ForeignKeyField(
        Category,
        backref="transactions",
        on_delete="RESTRICT",
        index=True,
    )
    counterparty = ForeignKeyField(
        Counterparty,
        backref="counterparty_transactions",
        null=True,
        on_delete="SET NULL",
    )
    item = ForeignKeyField(
        Item, backref="transactions", null=True,
        on_delete="SET NULL", index=True,
    )
    quantity = DecimalField(max_digits=15, decimal_places=3, auto_round=True, null=True)
    comment = TextField(null=True)
    created_at = DateTimeField(default=datetime.now)

    class Meta:
        table_name = "transactions"
        indexes = (
            (("account", "operation_date"), False),
            (("category", "operation_date"), False),
        )