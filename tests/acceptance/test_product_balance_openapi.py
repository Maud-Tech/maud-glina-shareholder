from maud.config.api import api


def test_product_balance_route_is_documented() -> None:
    schema = api.get_openapi_schema()
    operation = schema["paths"]["/api/v1/products/{product_code}/balance"]["get"]

    assert operation["summary"] == "Consultar saldo disponível do produto"
    assert {int(status) for status in operation["responses"]} == {200, 404, 422}
    assert (
        "available_quantity"
        in schema["components"]["schemas"]["ProductBalanceResponse"]["required"]
    )
