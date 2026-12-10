"""Contrato da consulta do saldo disponível de um produto."""

from ninja import Schema


class ProductBalanceResponse(Schema):
    product_code: str
    issued_quantity: str
    glina_quantity: str
    reserved_quantity: str
    available_quantity: str


class ProductBalanceErrorResponse(Schema):
    code: str
    message: str
