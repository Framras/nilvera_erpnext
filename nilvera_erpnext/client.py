# Copyright (c) 2026, Framras AS and contributors
# For license information, please see license.txt

"""Nilvera's REST API, from its public documentation (developer.nilvera.com) and OpenAPI files:
one API per service, ``/einvoice``, ``/earchive``, ``/general``, under
``https://api.nilvera.com`` (live) or ``https://apitest.nilvera.com`` (test).

Every request carries ``Authorization: Bearer <API key>``; the key is made in Nilvera's portal
(API Tanımları → Yeni Anahtar) with the scopes it may use. Refusals are JSON ``{Message,
Errors[{Code, Description, Detail}]}`` with HTTP 400 (invalid request), 403 (no scope),
404 (not found), 409 (already in the system) or 422 (a business rule; ``Code`` from Nilvera's
error table, e.g. 2015 schema/schematron).
"""

from __future__ import annotations

from typing import Any

import frappe
import requests
from frappe import _

from nilvera_erpnext.nilvera_erpnext.doctype.nilvera_settings.nilvera_settings import server_url

SETTINGS = "Nilvera Company Settings"
TIMEOUT = 120


class NilveraError(frappe.ValidationError):
	def __init__(self, message: str, status_code: int | None = None, codes: list[int] | None = None):
		super().__init__(message)
		self.status_code = status_code
		self.codes = codes or []


class Client:
	def __init__(self, url: str, api_key: str):
		self.url, self.api_key = url, api_key

	@classmethod
	def for_company(cls, company: str) -> Client:
		if not frappe.db.exists(SETTINGS, company):
			frappe.throw(_("{0} için Nilvera ayarı yok.").format(company), NilveraError, title=_("Nilvera"))
		settings = frappe.get_doc(SETTINGS, company)
		api_key = settings.get_password("api_key", raise_exception=False)
		if not api_key:
			frappe.throw(_("{0} için Nilvera API anahtarı yok.").format(company), NilveraError, title=_("Nilvera"))
		return cls(server_url(settings.environment), api_key)

	def get(self, path: str) -> Any:
		return self._answer(requests.get(self.url + path, headers=self._headers(), timeout=TIMEOUT))

	def post_file(self, path: str, name: str, content: bytes, params: dict[str, str] | None = None) -> Any:
		return self._answer(
			requests.post(
				self.url + path,
				params=params or None,
				files={"file": (name, content, "application/xml")},
				headers=self._headers(),
				timeout=TIMEOUT,
			)
		)

	def post_json(self, path: str, body: dict[str, Any]) -> Any:
		return self._answer(requests.post(self.url + path, json=body, headers=self._headers(), timeout=TIMEOUT))

	def test_connection(self, tax_id: str) -> str:
		company = self.get("/general/Company") or {}
		return f"{company.get('Name') or ''} ({company.get('TaxNumber') or tax_id})"

	def _headers(self) -> dict[str, str]:
		return {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}

	@staticmethod
	def _answer(response: requests.Response) -> Any:
		if response.status_code < 400:
			return response.json() if response.content else None
		try:
			body = response.json()
		except ValueError:
			body = None
		body = body if isinstance(body, dict) else {}
		errors = [e for e in body.get("Errors") or [] if isinstance(e, dict)]
		details = [" ".join(str(e[k]) for k in ("Code", "Description", "Detail") if e.get(k)) for e in errors]
		message = "; ".join(filter(None, [body.get("Message"), *details])) or _("HTTP {0}").format(response.status_code)
		codes = [e["Code"] for e in errors if isinstance(e.get("Code"), int)]
		raise NilveraError(_("Nilvera: {0}").format(message), response.status_code, codes)
