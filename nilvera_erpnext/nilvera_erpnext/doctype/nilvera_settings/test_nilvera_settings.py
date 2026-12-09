# Copyright (c) 2026, Framras AS and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase

from nilvera_erpnext.nilvera_erpnext.doctype.nilvera_settings.nilvera_settings import server_url


class TestNilveraSettings(IntegrationTestCase):
	def test_is_one_record_for_every_company(self):
		self.assertTrue(frappe.get_meta("Nilvera Settings").issingle)
		self.assertFalse(frappe.get_meta("Nilvera Company Settings").issingle)

	def test_each_server_has_an_address(self):
		for environment in ("Test", "Canlı"):
			with self.subTest(environment=environment):
				url = server_url(environment)
				self.assertTrue(url.startswith("https://") and not url.endswith("/"))

	def test_a_saved_address_is_used_for_its_server_only(self):
		settings = frappe.get_single("Nilvera Settings")
		settings.production_url = "https://canli.example.com/"
		settings.save()
		self.assertEqual(server_url("Canlı"), "https://canli.example.com")
		self.assertNotEqual(server_url("Test"), "https://canli.example.com")

	def test_plain_http_refused(self):
		settings = frappe.get_single("Nilvera Settings")
		settings.test_url = "http://test.example.com"
		with self.assertRaises(frappe.ValidationError):
			settings.save()
