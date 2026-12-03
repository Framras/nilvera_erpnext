# Copyright (c) 2026, Framras AS and contributors
# For license information, please see license.txt

"""Nilvera behind trebelge's integrator facade. trebelge builds, numbers, checks and records the
invoice (trebelge.sending); this class only talks to Nilvera, through the operations its
documentation describes:

- ``send_invoice``: ``POST /einvoice/Send/Xml?Alias=<receiver's mailbox>`` or
  ``POST /earchive/Send/Xml``, the UBL-TR as the multipart ``file``; the answer is ``{UUID,
  InvoiceNumber}``. The invoice carries its final number: trebelge numbers it when it is queued
  (``assigns_numbers = False``); Nilvera documents a full number as well as a series in that place
  (``InvoiceSerieOrNumber``) but not how an XML upload with only a prefix is numbered. The
  series (the number's first three letters) must exist and be active in Nilvera's portal (errors
  3009, 2064, 2032). e-Arşiv to be delivered by e-mail is then sent with
  ``POST /earchive/Invoices/Email/Send``.
- ``find_invoice``: ``GET /einvoice/Sale/{UUID}/Details`` or ``/earchive/Invoices/{UUID}/Details``
  (404: Nilvera does not hold it). A send refused with 409 (already in the system) is looked up
  the same way.
- ``invoice_status``: ``GET /einvoice/Sale/{UUID}/Status`` (``InvoiceStatus``, the receiver's
  ``Answer``, GİB's ``EnvelopeInfo.GIBCode``) or ``/earchive/Invoices/{UUID}/Status``
  (``StatusCode``, ``ReportStatus``, ``CancelStatus``).
- ``sender_aliases``: none. Nilvera's company endpoint lists aliases with numeric types it does
  not document, so the company's sender mailbox comes from GİB's list (trebelge.sender_aliases).
"""

from __future__ import annotations

from typing import Any

import frappe
from frappe import _
from trebelge.integrators import Integrator, Outgoing, Status

from nilvera_erpnext.client import SETTINGS, Client, NilveraError

EARCHIVE = "e-Arşiv"
SEND = {"e-Fatura": "/einvoice/Send/Xml", EARCHIVE: "/earchive/Send/Xml"}
DETAILS = {"e-Fatura": "/einvoice/Sale/{}/Details", EARCHIVE: "/earchive/Invoices/{}/Details"}
STATUS = {"e-Fatura": "/einvoice/Sale/{}/Status", EARCHIVE: "/earchive/Invoices/{}/Status"}
EMAIL = "/earchive/Invoices/Email/Send"
CONFLICT = 409


class Nilvera(Integrator):
	label = "Nilvera"
	assigns_numbers = False

	def client(self) -> Client:
		return Client.for_company(self.company)

	def send_invoice(self, outgoing: Outgoing) -> str:
		if not frappe.db.get_value(SETTINGS, self.company, "enabled"):
			frappe.throw(_("{0} için Nilvera gönderimi kapalı.").format(self.company), NilveraError, title=_("Nilvera"))
		client = self.client()
		params = {"Alias": outgoing.receiver_alias} if outgoing.document_type != EARCHIVE and outgoing.receiver_alias else None
		try:
			answer = client.post_file(SEND[outgoing.document_type], f"{outgoing.ettn}.xml", outgoing.xml, params)
		except NilveraError as e:
			held = self.find_invoice(outgoing) if e.status_code == CONFLICT else None
			if not held:
				raise
			return held
		number = ((answer or {}).get("InvoiceNumber") or "").strip() or outgoing.number
		if outgoing.document_type == EARCHIVE and outgoing.emails:
			self._email(client, outgoing)
		return number

	def find_invoice(self, outgoing: Outgoing) -> str | None:
		found = self._get(DETAILS[outgoing.document_type], outgoing.ettn)
		return ((found or {}).get("InvoiceNumber") or "").strip() or None

	def invoice_status(self, document_type: str, profile: str, ettn: str) -> Status:
		found = self._get(STATUS[document_type], ettn)
		if found is None:
			raise NilveraError(_("Nilvera {0} ETTN'li faturayı bulamadı.").format(ettn))
		if document_type == EARCHIVE:
			code = found.get("StatusCode")
			description = " ".join(filter(None, (found.get("ReportStatus"), found.get("StatusDetail"))))
		else:
			envelope = found.get("EnvelopeInfo") or {}
			invoice = found.get("InvoiceStatus") or {}
			answer = found.get("Answer") or {}
			code = envelope.get("GIBCode") or invoice.get("Code")
			description = " ".join(
				filter(None, (invoice.get("Description"), invoice.get("DetailDescription"), envelope.get("GIBDescription"), answer.get("Description")))
			)
		return Status(status(document_type, found), str(code) if code else None, description or None)

	def sender_aliases(self) -> dict[str, list[str]]:
		return {}

	def _get(self, path: str, ettn: str) -> dict[str, Any] | None:
		try:
			return self.client().get(path.format(ettn))
		except NilveraError as e:
			if e.status_code == 404:
				return None
			raise

	def _email(self, client: Client, outgoing: Outgoing) -> None:
		"""The invoice is issued; a failed e-mail is logged, not raised, so it is not sent again."""
		try:
			client.post_json(EMAIL, {"UUID": outgoing.ettn, "emailAddresses": outgoing.emails})
		except NilveraError:
			frappe.log_error(title=_("Nilvera e-Arşiv e-postası gönderilemedi: {0}").format(outgoing.ettn))


def status(document_type: str, found: dict[str, Any]) -> str:
	"""trebelge's record status for Nilvera's status answer. e-Fatura: the receiver's answer, an
	error, else GİB's zarf code (1300 delivered). e-Arşiv: cancelled, an error, done once reported
	to GİB."""
	from trebelge.direct import outcome

	if document_type == EARCHIVE:
		if found.get("CancelStatus"):
			return "İptal Edildi"
		if found.get("StatusCode") == "error":
			return "Hata"
		return "Tamamlandı" if found.get("ReportStatus") == "Reported" else "Gönderildi"
	answer = (found.get("Answer") or {}).get("AnswerCode")
	if answer == "approved":
		return "Kabul Edildi"
	if answer == "rejected":
		return "Reddedildi"
	if (found.get("InvoiceStatus") or {}).get("Code") == "error":
		return "Hata"
	code = (found.get("EnvelopeInfo") or {}).get("GIBCode")
	return outcome(code if isinstance(code, int) and code else None)
