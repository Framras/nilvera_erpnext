# Copyright (c) 2026, Framras AS and contributors
# For license information, please see license.txt

import json
from unittest.mock import MagicMock, patch

import frappe
import requests
from lxml import etree
from trebelge import sending
from trebelge.tests import test_direct

from nilvera_erpnext import client, integrator

CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"


def _response(status_code: int, body=None):
	return MagicMock(status_code=status_code, content=json.dumps(body).encode() if body is not None else b"", json=lambda: body)


class FakeNilvera:
	"""Nilvera's REST API, called as requests.get / requests.post: keeps uploads by ETTN, refuses
	an ETTN it holds (409) and answers details and status by ETTN."""

	def __init__(self):
		self.calls: list[tuple[str, str, dict]] = []
		self.held: dict[str, str] = {}
		self.status: dict = {"InvoiceStatus": {"Code": "waiting"}, "EnvelopeInfo": {"GIBCode": 1200}}
		self.refuse: tuple[int, dict] | None = None
		self.lose_answer = False

	def post(self, url, timeout, headers, params=None, files=None, json=None):
		self.calls.append(("POST", url, {"params": params, "files": files, "json": json, "headers": headers}))
		if json is not None:
			return _response(200, [{"Email": a, "IsSuccess": True} for a in json["emailAddresses"]])
		if self.refuse:
			return _response(*self.refuse)
		ubl = etree.fromstring(files["file"][1])
		ettn, number = ubl.findtext(f"{{{CBC}}}UUID").lower(), ubl.findtext(f"{{{CBC}}}ID")
		if ettn in self.held:
			return _response(409, {"Message": "HATALI ISTEK", "Errors": [{"Code": 1001, "Description": "ETTN Numarası Sistemde Kayıtlıdır."}]})
		self.held[ettn] = number
		if self.lose_answer:
			raise requests.ReadTimeout("yanıt yok")
		return _response(200, {"UUID": ettn, "InvoiceNumber": number})

	def get(self, url, headers, timeout):
		self.calls.append(("GET", url, {"headers": headers}))
		ettn = url.split("/")[-2].lower()
		if ettn not in self.held:
			return _response(404, {"Message": "HATALI ISTEK", "Errors": [{"Code": 3003, "Description": "Belge Sistemde Bulunamadı."}]})
		if url.endswith("/Details"):
			return _response(200, {"UUID": ettn, "InvoiceNumber": self.held[ettn]})
		return _response(200, self.status)


class TestNilvera(test_direct.DirectCase):
	def setUp(self):
		super().setUp()
		self.settings = self._settings(direct_efatura=0, direct_earsiv=0, integrator="nilvera")
		if not frappe.db.exists(client.SETTINGS, self.company):
			frappe.get_doc({"doctype": client.SETTINGS, "company": self.company}).insert()
		nilvera = frappe.get_doc(client.SETTINGS, self.company)
		nilvera.update({"enabled": 1, "environment": "Test", "api_key": "deneme-anahtar"})
		nilvera.save()
		server = frappe.get_single("Nilvera Settings")
		server.test_url = "https://test.example.com"
		server.save()
		self.service = FakeNilvera()
		for name in ("get", "post"):
			p = patch(f"nilvera_erpnext.client.requests.{name}", getattr(self.service, name))
			p.start()
			self.addCleanup(p.stop)

	def _send(self, si):
		with patch("frappe.enqueue"):
			name = sending.send_sales_invoice(si.name)
		sending.process(name)
		return frappe.get_doc(sending.RECORD, name)

	def test_efatura_is_uploaded_with_its_final_number_to_the_receivers_mailbox(self):
		record = self._send(self._efatura())
		self.assertEqual(record.status, "Gönderildi", record.error)
		self.assertTrue(record.invoice_number.startswith("DGR") and len(record.invoice_number) == 16, record.invoice_number)
		[(method, url, call)] = self.service.calls
		self.assertEqual((method, url), ("POST", "https://test.example.com/einvoice/Send/Xml"))
		self.assertEqual(call["params"], {"Alias": test_direct.MAILBOX})
		self.assertEqual(call["headers"]["Authorization"], "Bearer deneme-anahtar")
		ubl = etree.fromstring(call["files"]["file"][1])
		self.assertEqual(ubl.findtext(f"{{{CBC}}}ID"), record.invoice_number)
		self.assertEqual(ubl.findtext(f"{{{CBC}}}UUID"), record.ettn)

	def test_refusal_details_are_shown(self):
		self.service.refuse = (422, {"Message": "HATALI ISTEK", "Errors": [{"Code": 2015, "Description": "Şema/Şematron Hatası.", "Detail": "ŞEMATRON"}]})
		record = self._send(self._efatura())
		self.assertEqual(record.status, "Hata")
		self.assertIn("2015", record.error)

	def test_status_follows_the_answer_and_gibs_zarf(self):
		record = self._send(self._efatura())
		for found, expected in (
			({"InvoiceStatus": {"Code": "waiting"}, "EnvelopeInfo": {"GIBCode": 1200}}, "Gönderildi"),
			({"InvoiceStatus": {"Code": "succeed"}, "EnvelopeInfo": {"GIBCode": 1300}}, "Tamamlandı"),
			({"InvoiceStatus": {"Code": "error"}, "EnvelopeInfo": {"GIBCode": 1160}}, "Hata"),
			({"Answer": {"AnswerCode": "rejected"}, "EnvelopeInfo": {"GIBCode": 1300}}, "Reddedildi"),
			({"Answer": {"AnswerCode": "approved"}, "EnvelopeInfo": {"GIBCode": 1300}}, "Kabul Edildi"),
		):
			self.service.status = found
			with self.subTest(found=found):
				self.assertEqual(sending.refresh(record.name), expected)

	def test_earchive_status(self):
		for found, expected in (
			({"StatusCode": "succeed", "ReportStatus": "Reported", "CancelStatus": False}, "Tamamlandı"),
			({"StatusCode": "waiting", "ReportStatus": "NotReported", "CancelStatus": False}, "Gönderildi"),
			({"StatusCode": "error", "ReportStatus": "NotReported", "CancelStatus": False}, "Hata"),
			({"StatusCode": "succeed", "ReportStatus": "Reported", "CancelStatus": True}, "İptal Edildi"),
		):
			with self.subTest(found=found):
				self.assertEqual(integrator.status("e-Arşiv", found), expected)

	def test_lost_answer_is_found_by_ettn_not_sent_twice(self):
		si = self._efatura()
		self.service.lose_answer = True
		first = self._send(si)
		self.assertEqual(first.status, "Hata")
		self.service.lose_answer = False
		record = self._send(si)
		self.assertEqual((record.status, record.invoice_number), ("Gönderildi", first.invoice_number), record.error)
		self.assertEqual([m for m, _u, _c in self.service.calls], ["POST", "GET"])

	def test_an_ettn_nilvera_already_holds_is_taken_with_its_number(self):
		outgoing = MagicMock(document_type="e-Fatura", ettn="ABC", number="DGR2026000000007", receiver_alias=None, xml=b"<x/>", emails=[])
		self.service.held["abc"] = "DGR2026000000007"
		self.service.refuse = (409, {"Message": "HATALI ISTEK", "Errors": [{"Code": 1001, "Description": "ETTN Numarası Sistemde Kayıtlıdır."}]})
		self.assertEqual(integrator.Nilvera(self.company).send_invoice(outgoing), "DGR2026000000007")

	def test_earchive_by_email_is_mailed_after_it_is_issued(self):
		outgoing = MagicMock(document_type="e-Arşiv", ettn="ABC", number="DGR2026000000008", receiver_alias=None, emails=["alici@deneme.com"])
		outgoing.xml = f'<Invoice xmlns:cbc="{CBC}"><cbc:ID>DGR2026000000008</cbc:ID><cbc:UUID>ABC</cbc:UUID></Invoice>'.encode()
		self.assertEqual(integrator.Nilvera(self.company).send_invoice(outgoing), "DGR2026000000008")
		self.assertEqual(
			[(m, u, c["json"]) for m, u, c in self.service.calls],
			[
				("POST", "https://test.example.com/earchive/Send/Xml", None),
				("POST", "https://test.example.com/earchive/Invoices/Email/Send", {"UUID": "ABC", "emailAddresses": ["alici@deneme.com"]}),
			],
		)

	def test_disabled_settings_send_nothing(self):
		frappe.db.set_value(client.SETTINGS, self.company, "enabled", 0)
		record = self._send(self._efatura())
		self.assertIn("kapalı", record.error or "")
		self.assertEqual(self.service.calls, [])
