## Nilvera ERPNext

Nilvera (GİB özel entegratörü) üzerinden e-Fatura ve e-Arşiv gönderimi, [trebelge](https://github.com/Framras/trebelge) için entegratör uygulaması. Yalnız Nilvera'nın herkese açık belgelerine ([developer.nilvera.com](https://developer.nilvera.com), OpenAPI dosyaları) dayanır.

Gönderimin kendisi trebelge'dedir (`trebelge.sending`): kuyruk, GİB şeması ve şematronuyla denetlenmiş UBL-TR, fatura numarası, **TR GIB Giden e-Belge** kaydı ve durum takibi. Bu uygulama yalnız Nilvera'nın web servisini verir (`nilvera_erpnext.integrator.Nilvera`):

- **Gönderim** (`POST /einvoice/Send/Xml?Alias=…`, `POST /earchive/Send/Xml`): UBL-TR dosya olarak. Faturanın numarasını trebelge, fatura kuyruğa alınırken kendi serisinden verir; fatura Nilvera'ya son numarasıyla gider. Nilvera'nın belgeleri bir XML yüklemesinin yalnız seri önekiyle nasıl numaralandığını anlatmadığı için önek gönderilmez.
- **e-Arşiv e-postası** (`POST /earchive/Invoices/Email/Send`): elektronik teslim edilecek e-Arşiv faturası, kesildikten sonra alıcının adresine.
- **Yanıtı alınamayan gönderim** (`GET …/{UUID}/Details`): Nilvera faturayı ETTN'siyle tanıyorsa numarası alınır, fatura ikinci kez gönderilmez; 409 (sistemde kayıtlı) yanıtı da böyle karşılanır.
- **Durum** (`GET /einvoice/Sale/{UUID}/Status`, `GET /earchive/Invoices/{UUID}/Status`): alıcının yanıtı (kabul / red), GİB zarf kodu (1300 teslim edildi); e-Arşiv'de iptal ve GİB'e raporlanma.
- **Gönderici etiketleri**: Nilvera bunları belgelenmiş bir biçimde vermediği için GİB'in gönderici listesinden alınır (trebelge, **Gönderici Etiketlerini Doldur**).

### Kurulum

1. `bench get-app` ile uygulamayı ekleyin, siteye kurun.
2. Nilvera portalında: **API Tanımları → Yeni Anahtar** ile e-Fatura, e-Arşiv ve genel API yetkili bir anahtar üretin. trebelge'deki her fatura serisinin 3 harfli önekini Nilvera'da e-Fatura ve e-Arşiv serisi olarak tanımlayıp etkinleştirin (tanımsız seri: hata 3009, etkin olmayan: 2064 / 2032).
3. **Nilvera Settings**: şirket, ortam (Test / Canlı), API anahtarı; **Bağlantıyı Sına** ile doğrulayın, **Etkin** işaretleyin.
4. **TR GIB eBelge Company Settings → Entegratör**: Nilvera. Onaylı satış faturasında **e-Belge → Entegratöre Gönder**.

Ortamlar: test ve canlı adresleri Nilvera'dan alınır ve Nilvera Ayarları'na girilir; alanlar yayımlanan adreslerle dolu gelir ve değiştirilebilir, uygulama yalnız alanlardaki adresi kullanır. Test ve canlı ortamın anahtarları ve firma bilgileri ayrıdır.

#### License

MIT
