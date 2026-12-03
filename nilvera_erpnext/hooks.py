app_name = "nilvera_erpnext"
app_title = "Nilvera ERPNext"
app_publisher = "Framras AS"
app_description = "Nilvera e-Fatura / e-Arşiv entegrasyonu, trebelge'nin ortak gönderimi üzerinden"
app_license = "mit"

required_apps = ["erpnext", "trebelge"]

# trebelge's integrator facade: chosen on TR GIB eBelge Company Settings → Entegratör. trebelge
# owns the sending (trebelge.sending); this app gives only Nilvera's web service.
trebelge_integrators = {"nilvera": "nilvera_erpnext.integrator.Nilvera"}
