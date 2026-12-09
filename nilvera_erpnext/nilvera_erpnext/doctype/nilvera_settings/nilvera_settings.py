# Copyright (c) 2026, Framras AS and contributors
# For license information, please see license.txt

"""Nilvera Ayarları: the addresses of Nilvera's test and live servers, shared by every company.

Each company chooses its server (Ortam) and keeps its credentials on Nilvera Company Settings; the client asks
``server_url`` for that server's address.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

SINGLE = "Nilvera Settings"
FIELDS = {"Test": "test_url", "Canlı": "production_url"}


class NilveraSettings(Document):
	def validate(self) -> None:
		for fieldname in FIELDS.values():
			url = (self.get(fieldname) or "").strip().rstrip("/")
			self.set(fieldname, url or None)
			if url and not url.startswith("https://"):
				frappe.throw(_("{0} https:// ile başlamalı.").format(_(self.meta.get_label(fieldname))))


def server_url(environment: str) -> str:
	"""The address of Nilvera's ``environment`` server ("Test" or "Canlı")."""
	fieldname = FIELDS.get(environment)
	if not fieldname:
		frappe.throw(_("Bilinmeyen Nilvera ortamı: {0}").format(environment))
	# the field's content only (its default is the published address); nothing is added in code
	value = (frappe.get_cached_doc(SINGLE).get(fieldname) or "").rstrip("/")
	if not value:
		frappe.throw(_("{0} ortamının adresi ayarlarda girilmemiş.").format(environment), title=_(SINGLE))
	return value
