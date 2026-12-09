# Copyright (c) 2026, Framras AS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class NilveraCompanySettings(Document):
	def validate(self) -> None:
		if self.enabled and not self.get_password("api_key", raise_exception=False):
			frappe.throw(_("Etkinleştirmek için API anahtarı gerekli."))


@frappe.whitelist(methods=["POST"])
def test_connection(company: str) -> str:
	"""Ask Nilvera's web service for the company's details, with the stored credentials; sends no document."""
	from nilvera_erpnext.client import Client

	frappe.has_permission("Nilvera Company Settings", "write", doc=company, throw=True)
	return Client.for_company(company).test_connection(frappe.get_cached_value("Company", company, "tax_id") or "")
