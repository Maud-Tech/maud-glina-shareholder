from maud.config.api import api


def test_product_open_items_route_is_documented() -> None:
    schema = api.get_openapi_schema()
    operation = schema["paths"]["/api/v1/products/{product_code}/open-items"]["get"]

    assert operation["summary"] == "Consultar o que está em aberto no produto"
    required = schema["components"]["schemas"]["ProductOpenItemsResponse"]["required"]
    assert {"pending_operations", "customer_positions", "glina_inventory"} <= set(required)
