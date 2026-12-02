"""Boletas e posição diária por cautela, no modelo do mcore. Só este módulo escreve nestas tabelas.

- Boleta (`Operation`): uma por operação. A Glina é dona das apólices: a compra de um cliente é
  uma venda da Glina mais uma compra do cliente, ligadas por `related_operation`.
- Posição (`Position`): foto diária por cautela, como a `closed_position` do mcore. Fechamento =
  foto anterior + boletas liquidadas no dia. Cada linha aponta a boleta que abriu a cautela.

Validar uma operação = última foto + boletas de hoje. O clique do cliente já cria a boleta
reservada, e a quantidade sai do disponível nesse momento.

Preço: vem do app de gestão (API de leitura), não fica tabela de preço no passivo. Boleta e posição
gravam o valor e a data do preço usado.
"""

import uuid

from django.db import models
from django.db.models import F, Q

from maud.modules.operations.domain.operation import LotMethod, OperationStatus, OperationType

# Mesmas casas da apólice: quantidade com 8 (como `Shares`), preço com 12 (como chega da gestão),
# valor financeiro com 8 (como o contrato com a Glina).
QUANTITY_DIGITS, QUANTITY_PLACES = 28, 8
PRICE_DIGITS, PRICE_PLACES = 30, 12
AMOUNT_DIGITS, AMOUNT_PLACES = 28, 8


class Operation(models.Model):
    """Boleta: aporte, resgate, compra ou venda de um cliente (ou da Glina) numa apólice."""

    class Type(models.IntegerChoices):
        CONTRIBUTION = OperationType.CONTRIBUTION.value, "Aporte"
        REDEMPTION = OperationType.REDEMPTION.value, "Resgate"
        BUY = OperationType.BUY.value, "Compra"
        SELL = OperationType.SELL.value, "Venda"

    class Status(models.TextChoices):
        RESERVED = OperationStatus.RESERVED.value, "Reservada"
        CANCELED = OperationStatus.CANCELED.value, "Cancelada"
        SETTLED = OperationStatus.SETTLED.value, "Liquidada"
        EXPIRED = OperationStatus.EXPIRED.value, "Expirada"

    class Lot(models.TextChoices):
        FIFO = LotMethod.FIFO.value, "FIFO"
        CHOSEN = LotMethod.CHOSEN.value, "Cautela escolhida"

    # É o `operation_id` que volta para a Glina.
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operation_type = models.PositiveSmallIntegerField(choices=Type.choices)
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, related_name="operations"
    )
    policy = models.ForeignKey(
        "policies.Policy", on_delete=models.PROTECT, related_name="operations"
    )
    # Preço usado, pego na gestão: o valor e a data a que ele se refere. Data, preço e quantidade
    # andam juntos: vazios só enquanto a gestão não tem preço para a apólice.
    price_date = models.DateField(null=True, blank=True)
    unit_price = models.DecimalField(
        max_digits=PRICE_DIGITS, decimal_places=PRICE_PLACES, null=True, blank=True
    )
    quantity = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, null=True, blank=True
    )
    # Valor financeiro que a Glina mandou (`amount`).
    total_amount = models.DecimalField(max_digits=AMOUNT_DIGITS, decimal_places=AMOUNT_PLACES)
    currency = models.CharField(max_length=3)
    # A outra ponta: venda da Glina ↔ compra do cliente (e o espelho na venda do cliente).
    related_operation = models.ForeignKey(
        "self", on_delete=models.PROTECT, related_name="+", null=True, blank=True
    )
    # Só na venda: como escolher a cautela (vazio nas outras). CHOSEN = a venda aponta a cautela.
    lot_method = models.CharField(max_length=10, choices=Lot.choices, blank=True, default="")
    # Cautela de onde a venda sai: a boleta de compra que abriu a cautela.
    opening_operation = models.ForeignKey(
        "self", on_delete=models.PROTECT, related_name="sales", null=True, blank=True
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RESERVED)
    reserved_until = models.DateTimeField(null=True, blank=True)
    trade_date = models.DateField()
    settlement_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "boleta"
        verbose_name_plural = "boletas"
        indexes = [
            models.Index(fields=["policy", "trade_date"], name="ix_operation_policy_trade"),
            models.Index(fields=["customer", "trade_date"], name="ix_operation_customer_trade"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(operation_type__in=[item.value for item in OperationType]),
                name="ck_operation_type_valid",
            ),
            models.CheckConstraint(
                condition=Q(status__in=[item.value for item in OperationStatus]),
                name="ck_operation_status_valid",
            ),
            models.CheckConstraint(
                condition=Q(lot_method="") | Q(lot_method__in=[item.value for item in LotMethod]),
                name="ck_operation_lot_method_valid",
            ),
            models.CheckConstraint(
                condition=Q(total_amount__gt=0), name="ck_operation_total_amount_positive"
            ),
            models.CheckConstraint(
                condition=Q(currency__regex=r"^[A-Z]{3}$"), name="ck_operation_currency_format"
            ),
            models.CheckConstraint(
                condition=Q(price_date__isnull=True, unit_price__isnull=True, quantity__isnull=True)
                | Q(
                    price_date__isnull=False,
                    unit_price__isnull=False,
                    unit_price__gt=0,
                    quantity__isnull=False,
                    quantity__gt=0,
                ),
                name="ck_operation_price_and_quantity_together",
            ),
            # Cautela apontada ⇔ método CHOSEN.
            models.CheckConstraint(
                condition=Q(opening_operation__isnull=True) | Q(lot_method=LotMethod.CHOSEN.value),
                name="ck_operation_opening_operation_needs_chosen_lot",
            ),
            models.CheckConstraint(
                condition=~Q(lot_method=LotMethod.CHOSEN.value)
                | Q(opening_operation__isnull=False),
                name="ck_operation_chosen_lot_needs_opening_operation",
            ),
            models.CheckConstraint(
                condition=Q(settlement_date__isnull=True) | Q(settlement_date__gte=F("trade_date")),
                name="ck_operation_settlement_not_before_trade",
            ),
            models.CheckConstraint(
                condition=Q(related_operation__isnull=True) | ~Q(related_operation=F("id")),
                name="ck_operation_not_related_to_itself",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_operation_type_display()} {self.customer} {self.policy} ({self.status})"


class Position(models.Model):
    """Foto de um dia de uma cautela: quanto o cliente tem, comprado quando e a que preço."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Data de referência da foto.
    position_date = models.DateField()
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, related_name="positions"
    )
    policy = models.ForeignKey(
        "policies.Policy", on_delete=models.PROTECT, related_name="positions"
    )
    # Boleta que abriu a cautela: o nome estável dela de um dia para o outro.
    opening_operation = models.ForeignKey(
        Operation, on_delete=models.PROTECT, related_name="positions"
    )
    open_date = models.DateField()
    open_price = models.DecimalField(max_digits=PRICE_DIGITS, decimal_places=PRICE_PLACES)
    quantity = models.DecimalField(max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES)
    # Preço do dia, pego na gestão, e a data a que ele se refere (o último até a data da foto).
    current_price = models.DecimalField(max_digits=PRICE_DIGITS, decimal_places=PRICE_PLACES)
    price_reference_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "posição"
        verbose_name_plural = "posições"
        indexes = [
            models.Index(fields=["policy", "position_date"], name="ix_position_policy_date"),
            models.Index(fields=["customer", "position_date"], name="ix_position_customer_date"),
        ]
        constraints = [
            # Uma linha por cautela por dia.
            models.UniqueConstraint(
                fields=["position_date", "opening_operation"], name="uq_position_date_lot"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name="ck_position_quantity_positive"
            ),
            models.CheckConstraint(
                condition=Q(open_price__gt=0) & Q(current_price__gt=0),
                name="ck_position_prices_positive",
            ),
            models.CheckConstraint(
                condition=Q(open_date__lte=F("position_date"))
                & Q(price_reference_date__lte=F("position_date")),
                name="ck_position_dates_not_after_position_date",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.position_date} {self.customer} {self.policy}: {self.quantity}"
