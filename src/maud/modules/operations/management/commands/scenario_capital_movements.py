"""Aportes e resgates de um dia do roteiro de teste (`operations.run_scenario_capital_movements`).

    python manage.py scenario_capital_movements --file /dev/stdin --date 2026-11-03

O roteiro é o `local-test/scenario.json` da gestão. Só para o teste local: cria e liquida com o
relógio parado no dia pedido.
"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from maud.modules.operations.features.run_scenario_capital_movements.handler import (
    TYPES,
    ScenarioCapitalMovement,
    execute,
)
from maud.shared.errors import DomainError


class Command(BaseCommand):
    help = "Cria e liquida os aportes e resgates de um dia do roteiro de teste."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--file", required=True, help="Roteiro JSON (scenario.json da gestão).")
        parser.add_argument("--date", required=True, type=date.fromisoformat)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            data = json.loads(Path(options["file"]).read_text())
            movements = tuple(
                ScenarioCapitalMovement(
                    position=position,
                    on=date.fromisoformat(item["date"]),
                    type=item["type"],
                    amount=Decimal(item["amount"]),
                )
                for position, item in enumerate(data.get("capital_movements", []), start=1)
            )
            product_code, currency = data["product_code"], data["currency"]
        except (OSError, ValueError, KeyError, ArithmeticError) as error:
            raise CommandError(f"Roteiro inválido: {error}") from None
        unknown = sorted({item.type for item in movements} - set(TYPES))
        if unknown:
            raise CommandError(f"Roteiro inválido: tipo desconhecido {', '.join(unknown)}.")
        try:
            settled = execute(product_code, currency, movements, options["date"])
        except DomainError as error:
            raise CommandError(f"{options['date']}: {error.message} ({error.code})") from None
        for item in settled:
            self.stdout.write(
                f"{options['date']} {item.type} {item.amount} liquidado: {item.quantity} cotas a"
                f" {item.unit_price} (preço de {item.price_reference_date}"
                + (", padrão" if item.is_default_price else "")
                + ")"
            )
        if not settled:
            self.stdout.write(f"{options['date']}: nenhum aporte ou resgate no roteiro")
