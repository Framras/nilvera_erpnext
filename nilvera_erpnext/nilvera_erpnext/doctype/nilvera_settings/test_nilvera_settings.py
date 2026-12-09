# Copyright (c) 2026, Framras AS and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase

from nilvera_erpnext.nilvera_erpnext.doctype.nilvera_settings.nilvera_settings import server_url


class TestNilveraSettings(IntegrationTestCase):
	def test_is_one_record_for_every_company(self):
		self.assertTrue(frappe.get_meta("Nilvera Settings").issingle)
		self.assertFalse(frappe.get_meta("Nilvera Company Settings").issingle)

	def test_address_defaults_are_full_https_addresses(self):
		"""A default is only the field's first content: a full https address, without a trailing /."""
		for df in frappe.get_meta("Nilvera Settings").fields:
			if df.options == "URL" and df.default:
				with self.subTest(field=df.fieldname):
					self.assertTrue(df.default.startswith("https://") and not df.default.endswith("/"))

	def test_missing_address_is_reported(self):
		settings = frappe.get_single("Nilvera Settings")
		settings.test_url = None
		settings.save()
		with self.assertRaises(frappe.ValidationError):
			server_url("Test")

	def test_a_saved_address_is_used_for_its_server_only(self):
		settings = frappe.get_single("Nilvera Settings")
		settings.production_url = "https://canli.example.com/"
		settings.test_url = "https://test.example.com"
		settings.save()
		self.assertEqual(server_url("Canlı"), "https://canli.example.com")
		self.assertNotEqual(server_url("Test"), "https://canli.example.com")

	def test_plain_http_refused(self):
		settings = frappe.get_single("Nilvera Settings")
		settings.test_url = "http://test.example.com"
		with self.assertRaises(frappe.ValidationError):
			settings.save()
