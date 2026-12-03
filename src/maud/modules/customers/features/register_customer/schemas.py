"""Contrato do cadastro de cliente recebido da Glina pelo Gateway."""

from uuid import UUID

from ninja import Schema


class RegisterCustomerRequest(Schema):
    external_reference: str


class CustomerResponse(Schema):
    customer_id: UUID
    external_reference: str


class CustomerAlreadyRegisteredResponse(CustomerResponse):
    code: str = "customer_already_registered"
    message: str = "A referência externa já está cadastrada."


class RegisterCustomerResult(CustomerResponse):
    created: bool
