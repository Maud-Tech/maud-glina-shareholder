from django.apps import AppConfig
from django.db.models.signals import post_migrate


def ensure_glina_customer(**_kwargs: object) -> None:
    """Cria a única linha que representa a própria Glina, sem depender de rota."""
    from maud.modules.customers.domain.customer import CustomerType
    from maud.modules.customers.models import Customer

    Customer.objects.get_or_create(
        customer_type=CustomerType.GLINA.value,
        defaults={"external_reference": None},
    )


class CustomersConfig(AppConfig):
    name = "maud.modules.customers"
    label = "customers"
    verbose_name = "Clientes"

    def ready(self) -> None:
        post_migrate.connect(
            ensure_glina_customer,
            sender=self,
            dispatch_uid="maud.customers.ensure_glina_customer",
        )
