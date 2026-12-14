"""Contrato da consulta do que está em aberto num produto."""

from uuid import UUID

from ninja import Schema


class PendingOperations(Schema):
    count: int
    operation_ids: list[UUID]


class CustomerPositions(Schema):
    customers: int
    quantity: str
    reserved_quantity: str


class GlinaInventory(Schema):
    quantity: str


class ProductOpenItemsResponse(Schema):
    product_code: str
    has_open_items: bool
    pending_operations: PendingOperations
    customer_positions: CustomerPositions
    glina_inventory: GlinaInventory


class ProductOpenItemsErrorResponse(Schema):
    code: str
    message: str
