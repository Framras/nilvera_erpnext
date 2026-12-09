// Copyright (c) 2026, Framras AS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Nilvera Company Settings", {
	refresh(frm) {
		if (frm.is_new()) {
			return;
		}
		frm.add_custom_button(__("Bağlantıyı Sına"), () =>
			frappe
				.xcall("nilvera_erpnext.nilvera_erpnext.doctype.nilvera_company_settings.nilvera_company_settings.test_connection", { company: frm.doc.name })
				.then((r) => frappe.msgprint(__("Bağlantı başarılı: {0}", [r])))
		);
	},
});
