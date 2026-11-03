import glob
import re
from datetime import date, datetime, timedelta

import pdfplumber


def menu_oku(dosya):
    """PDF'i okur, {tarih: [yemekler]} sözlüğü döndürür."""
    menu = {}

    with pdfplumber.open(dosya) as pdf:
        tablo = pdf.pages[0].extract_tables()[0]

    tarih_sutunlari = {}  # {sutun_no: tarih}

    for satir in tablo:
        # 1) Bu satırda tarih var mı?
        tarihler = {}
        for sutun, hucre in enumerate(satir):
            if hucre and re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", hucre):
                tarihler[sutun] = datetime.strptime(hucre, "%m/%d/%Y").date()

        if tarihler:  # evet: yeni hafta başladı
            tarih_sutunlari = tarihler
            for t in tarihler.values():
                menu[t] = []
            continue

        # 2) Boş satır: hafta bitti
        if not any(satir):
            tarih_sutunlari = {}
            continue

        # 3) Yemek satırı: her tarihin sütunundaki yemeği ekle
        for sutun, t in tarih_sutunlari.items():
            yemek = satir[sutun]
            if yemek:
                menu[t].append(yemek.replace("\n", ", ").replace("*", "").strip())

    return menu


def yemek_temizle(hucre, ayirac):
    parcalar = [re.sub(r"\s+", " ", p.replace("*", "")).strip() for p in hucre.split("\n")]
    return ayirac.join(p for p in parcalar if p)


def excel_oku(dosya):
    """Excel menüyü okur, {tarih: [yemekler]} sözlüğü döndürür."""
    import openpyxl

    sayfa = openpyxl.load_workbook(dosya, data_only=True).worksheets[0]
    menu = {}
    tarih_sutunlari = {}

    for satir in sayfa.iter_rows(values_only=True):
        # 1) Bu satırda tarih var mı? Varsa yeni hafta başladı
        tarihler = {s: h.date() for s, h in enumerate(satir) if isinstance(h, datetime)}
        if tarihler:
            tarih_sutunlari = tarihler
            for t in tarihler.values():
                menu.setdefault(t, [])
            continue

        # 2) Boş satır: hafta bitti
        if not any(h not in (None, "") for h in satir):
            tarih_sutunlari = {}
            continue

        # 3) Yemek satırı. Bir hücrede alt alta iki yemek varsa seçenektir: "A / B"
        for sutun, t in tarih_sutunlari.items():
            hucre = satir[sutun] if sutun < len(satir) else None
            if isinstance(hucre, str) and hucre.strip() not in ("", "Gramaj", "Enerji"):
                menu[t].append(yemek_temizle(hucre, " / "))

    return menu


def ogun_yukle(ad):
    """'kahvalti*.pdf' ve 'kahvalti*.xlsx' dosyalarının hepsini okuyup birleştirir."""
    menu = {}
    for dosya in sorted(glob.glob(ad + "*.pdf") + glob.glob(ad + "*.xlsx")):
        try:
            menu.update(excel_oku(dosya) if dosya.endswith(".xlsx") else menu_oku(dosya))
        except Exception as hata:
            print("MENU OKUNAMADI:", dosya, repr(hata))
    return menu


kahvalti = ogun_yukle("kahvalti")
aksam = ogun_yukle("aksam")

# Al götür menüleri sabit (KYK listesi), hangi gün hangisinin çıktığı algotur*.xlsx'te
ALGOTUR_MENULERI = {
    1: "Soğuk sandviç (kaşarlı ya da kaşarlı salamlı)",
    2: "Gözleme (peynirli, patatesli ya da ıspanaklı)",
    3: "2 simit/poğaça/açma + krem/labne peynir",
    4: "Tost (kaşarlı ya da karışık)",
}
ALGOTUR_ORTAK = "Hepsinde: süt, meyve suyu ya da ayran + meyve + kek + çay + su"


def algotur_yukle():
    gunler = {}
    for t, satirlar in ogun_yukle("algotur").items():
        numaralar = sorted({int(n) for s in satirlar for n in re.findall(r"MEN[ÜU]\s*-?\s*(\d)", s, re.I)})
        if numaralar:
            gunler[t] = numaralar
    return gunler


algotur = algotur_yukle()


def algotur_satirlari(gun):
    numaralar = algotur.get(gun)
    if not numaralar:
        return []
    satirlar = ["", "AL GÖTÜR (kahvaltı yerine, 10.30'a kadar):"]
    for n in numaralar:
        satirlar.append(f"- Menü {n}: {ALGOTUR_MENULERI.get(n, '')}")
    satirlar.append(ALGOTUR_ORTAK)
    return satirlar


def goster(gun):
    print()
    print(gun.strftime("%d.%m.%Y"))
    print("KAHVALTI:")
    for yemek in kahvalti.get(gun, ["Menü bulunamadı"]):
        print(" -", yemek)
    print("AKSAM:")
    for yemek in aksam.get(gun, ["Menü bulunamadı"]):
        print(" -", yemek)
    print()

def menu_metni(gun, ogun=None):
    satirlar = [gun.strftime("%d.%m.%Y")]
    if ogun == "algotur":
        satirlar += algotur_satirlari(gun) or ["", "Bu gün için al götür bilgisi yok."]
        return "\n".join(satirlar)
    if ogun is None or ogun == "kahvalti":
        satirlar.append("")
        satirlar.append("KAHVALTI:")
        for yemek in kahvalti.get(gun, ["Menü bulunamadı"]):
            satirlar.append("- " + yemek)
        satirlar += algotur_satirlari(gun)
    if ogun is None or ogun == "aksam":
        satirlar.append("")
        satirlar.append("AKŞAM:")
        for yemek in aksam.get(gun, ["Menü bulunamadı"]):
            satirlar.append("- " + yemek)
    return "\n".join(satirlar)

if __name__ == "__main__":
    while True:
        soru = input("bugün / yarın / çık: ").strip().lower()
        if soru in ("bugün", "bugun"):
            goster(date.today())
        elif soru in ("yarın", "yarin"):
            goster(date.today() + timedelta(days=1))
        elif soru in ("çık", "cik"):
            break
        else:
            print("Anlamadım.")