"""Ordens, precificações, saldos correntes e movimentos append-only."""

import uuid

from django.db import models
from django.db.models import F, Q

from maud.modules.operations.domain.operation import (
    OperationStatus,
    OperationType,
)
from maud.modules.operations.ports import PolicyPriceStatus
from maud.shared.db import append_only

QUANTITY_DIGITS, QUANTITY_PLACES = 20, 8
PRICE_DIGITS, PRICE_PLACES = 30, 12
AMOUNT_DIGITS, AMOUNT_PLACES = 20, 2
RESIDUAL_DIGITS, RESIDUAL_PLACES = 30, 12


class Operation(models.Model):
    """Ordem original; seus dados econômicos não mudam depois do cadastro."""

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

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operation_type = models.PositiveSmallIntegerField(choices=Type.choices)
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, related_name="operations"
    )
    policy = models.ForeignKey(
        "policies.Policy", on_delete=models.PROTECT, related_name="operations"
    )
    total_amount = models.DecimalField(max_digits=AMOUNT_DIGITS, decimal_places=AMOUNT_PLACES)
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RESERVED)
    reserved_until = models.DateTimeField(null=True, blank=True)
    trade_date = models.DateField()
    settlement_date = models.DateField(null=True, blank=True)
    paid_amount = models.DecimalField(
        max_digits=AMOUNT_DIGITS, decimal_places=AMOUNT_PLACES, null=True, blank=True
    )
    paid_currency = models.CharField(max_length=3, blank=True, default="")
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=255, unique=True, null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "operação"
        verbose_name_plural = "operações"
        indexes = [
            models.Index(fields=["policy", "trade_date"], name="ix_operation_policy_trade"),
            models.Index(fields=["customer", "trade_date"], name="ix_operation_customer_trade"),
            models.Index(fields=["status", "reserved_until"], name="ix_operation_expiration"),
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
                condition=Q(total_amount__gt=0), name="ck_operation_total_amount_positive"
            ),
            models.CheckConstraint(
                condition=Q(currency__regex=r"^[A-Z]{3}$"),
                name="ck_operation_currency_format",
            ),
            models.CheckConstraint(
                condition=Q(paid_currency="") | Q(paid_currency__regex=r"^[A-Z]{3}$"),
                name="ck_operation_paid_currency_format",
            ),
            models.CheckConstraint(
                condition=Q(settlement_date__isnull=True) | Q(settlement_date__gte=F("trade_date")),
                name="ck_operation_settlement_not_before_trade",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_operation_type_display()} {self.customer} {self.policy} ({self.status})"


@append_only
class OperationPricing(models.Model):
    """Versão imutável do preço e da quantidade calculada para uma operação."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operation = models.ForeignKey(Operation, on_delete=models.PROTECT, related_name="pricings")
    version = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=PRICE_DIGITS, decimal_places=PRICE_PLACES)
    price_reference_date = models.DateField()
    quantity = models.DecimalField(max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES)
    rounding_residual = models.DecimalField(
        max_digits=RESIDUAL_DIGITS, decimal_places=RESIDUAL_PLACES
    )
    price_status = models.CharField(
        max_length=20,
        choices=[(item.value, item.value) for item in PolicyPriceStatus],
        default=PolicyPriceStatus.PRELIMINARY.value,
    )
    is_default = models.BooleanField(default=True)
    reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["operation", "version"], name="uq_operation_pricing_version"
            ),
            models.CheckConstraint(
                condition=Q(version__gt=0), name="ck_operation_pricing_version_positive"
            ),
            models.CheckConstraint(
                condition=Q(unit_price__gt=0), name="ck_operation_pricing_price_positive"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0), name="ck_operation_pricing_quantity_positive"
            ),
            models.CheckConstraint(
                condition=Q(rounding_residual__gte=0),
                name="ck_operation_pricing_residual_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(price_status__in=[item.value for item in PolicyPriceStatus]),
                name="ck_operation_pricing_status_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.operation_id} v{self.version}"


class PolicyBalance(models.Model):
    """Saldo corrente agregado da apólice."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    policy = models.OneToOneField(
        "policies.Policy", on_delete=models.PROTECT, related_name="balance"
    )
    issued_quantity = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    glina_quantity = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    reserved_quantity = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    available_quantity = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    version = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(issued_quantity__gte=0), name="ck_policy_balance_issued_nonnegative"
            ),
            models.CheckConstraint(
                condition=Q(glina_quantity__gte=0), name="ck_policy_balance_glina_nonnegative"
            ),
            models.CheckConstraint(
                condition=Q(reserved_quantity__gte=0),
                name="ck_policy_balance_reserved_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(available_quantity__gte=0),
                name="ck_policy_balance_available_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(glina_quantity__lte=F("issued_quantity")),
                name="ck_policy_balance_glina_within_issued",
            ),
            models.CheckConstraint(
                condition=Q(reserved_quantity__lte=F("glina_quantity")),
                name="ck_policy_balance_reserved_within_glina",
            ),
            models.CheckConstraint(
                condition=Q(available_quantity=F("glina_quantity") - F("reserved_quantity")),
                name="ck_policy_balance_available_formula",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.policy}: {self.available_quantity}"


class PositionBalance(models.Model):
    """Quantidade corrente de um cliente em uma apólice."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, related_name="position_balances"
    )
    policy = models.ForeignKey(
        "policies.Policy", on_delete=models.PROTECT, related_name="position_balances"
    )
    quantity = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    reserved_quantity = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    available_quantity = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    version = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "policy"], name="uq_position_balance_customer_policy"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=0), name="ck_position_balance_quantity_nonnegative"
            ),
            models.CheckConstraint(
                condition=Q(reserved_quantity__gte=0),
                name="ck_position_balance_reserved_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(available_quantity__gte=0),
                name="ck_position_balance_available_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(reserved_quantity__lte=F("quantity")),
                name="ck_position_balance_reserved_within_quantity",
            ),
            models.CheckConstraint(
                condition=Q(available_quantity=F("quantity") - F("reserved_quantity")),
                name="ck_position_balance_available_formula",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.customer} · {self.policy}: {self.available_quantity}"


class MovementPhase(models.TextChoices):
    RESERVATION = "RESERVATION", "Reserva"
    SETTLEMENT = "SETTLEMENT", "Liquidação"
    RELEASE = "RELEASE", "Liberação"


@append_only
class PolicyMovement(models.Model):
    """Revisão imutável do efeito de uma operação no saldo da apólice."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operation = models.ForeignKey(
        Operation, on_delete=models.PROTECT, related_name="policy_movements"
    )
    pricing = models.ForeignKey(
        OperationPricing, on_delete=models.PROTECT, related_name="policy_movements"
    )
    policy = models.ForeignKey(
        "policies.Policy", on_delete=models.PROTECT, related_name="movements"
    )
    phase = models.CharField(max_length=12, choices=MovementPhase.choices)
    revision = models.PositiveIntegerField()
    issued_delta = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    glina_delta = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    reserved_delta = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    effective_at = models.DateTimeField()
    recorded_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["policy", "effective_at"], name="ix_policy_movement_effective")
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["operation", "phase", "revision"],
                name="uq_policy_movement_revision",
            ),
            models.CheckConstraint(
                condition=Q(revision__gt=0), name="ck_policy_movement_revision_positive"
            ),
            models.CheckConstraint(
                condition=~Q(issued_delta=0, glina_delta=0, reserved_delta=0),
                name="ck_policy_movement_has_effect",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.operation_id} {self.phase} r{self.revision}"


@append_only
class PositionMovement(models.Model):
    """Revisão imutável do efeito de uma operação na posição do cliente."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operation = models.ForeignKey(
        Operation, on_delete=models.PROTECT, related_name="position_movements"
    )
    pricing = models.ForeignKey(
        OperationPricing, on_delete=models.PROTECT, related_name="position_movements"
    )
    customer = models.ForeignKey(
        "customers.Customer", on_delete=models.PROTECT, related_name="position_movements"
    )
    policy = models.ForeignKey(
        "policies.Policy", on_delete=models.PROTECT, related_name="position_movements"
    )
    phase = models.CharField(max_length=12, choices=MovementPhase.choices)
    revision = models.PositiveIntegerField()
    quantity_delta = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    reserved_delta = models.DecimalField(
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, default=0
    )
    effective_at = models.DateTimeField()
    recorded_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["customer", "policy", "effective_at"],
                name="ix_position_movement_effective",
            )
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["operation", "phase", "revision"],
                name="uq_position_movement_revision",
            ),
            models.CheckConstraint(
                condition=Q(revision__gt=0), name="ck_position_movement_revision_positive"
            ),
            models.CheckConstraint(
                condition=~Q(quantity_delta=0, reserved_delta=0),
                name="ck_position_movement_has_effect",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.operation_id} {self.phase} r{self.revision}"
