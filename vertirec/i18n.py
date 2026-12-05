# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Siperal
"""Minimal UI translations.

Strings are written in English in the code and looked up with _(). Each
language is a dict from the English text to its translation; anything missing
falls back to English. Placeholders use str.format names, e.g. "{n}".
"""

from gi.repository import GLib

# (code, name shown in the language picker, in that language)
LANGUAGES = [
    ("en", "English"),
    ("tr", "Türkçe"),
]

TR = {
    # Control window
    "Vertical recorder for Reels": "Reels için dikey kaydedici",
    "●  Record": "●  Kayıt",
    "■  Stop": "■  Durdur",
    "Cancel": "İptal",
    "Saving…": "Dosya yazılıyor…",
    "Start / stop recording (Ctrl+R)": "Kaydı başlat / durdur (Ctrl+R)",
    "Time limit": "Süre sınırı",
    "Recording stops automatically at Instagram's Reels length limit.":
        "Kayıt, Instagram Reels süre sınırına ulaşınca otomatik olarak durur.",
    "Frame rate": "Kare hızı",
    "{fps} fps": "{fps} fps",
    "Frame height": "Çerçeve yüksekliği",
    "On-screen height of the frame in pixels. The video is always 1080×1920; "
    "a taller frame gives a sharper result.":
        "Çerçevenin ekrandaki yüksekliği (piksel). Video her zaman 1080×1920 olur; "
        "daha büyük bir çerçeve daha net sonuç verir.",
    "Countdown": "Geri sayım",
    "Off": "Kapalı",
    "{n} seconds": "{n} saniye",
    "Click effects": "Tıklama efektleri",
    "Show a ripple at every mouse click in the recording.":
        "Kayıtta her fare tıklamasında bir dalga efekti gösterir.",
    "Save recordings to": "Kayıtların kaydedileceği klasör",
    "Save to": "Kayıt yeri",
    "Play last recording": "Son kaydı oynat",
    "Open folder": "Klasörü aç",
    "Drag the frame's top bar to move it. Scroll on it or drag the bottom-right "
    "corner to resize. Only what is inside the frame is recorded, and you can "
    "drag it while recording.":
        "Taşımak için çerçevenin üst çubuğunu sürükleyin. Boyutlandırmak için "
        "üzerinde fare tekerleğini çevirin veya sağ alt köşeyi sürükleyin. Yalnızca "
        "çerçevenin içi kaydedilir; kayıt sırasında da çerçeveyi taşıyabilirsiniz.",
    "Language": "Dil",
    "by {brand}": "{brand} tarafından",

    # Time limits
    "90 seconds (classic Reel)": "90 saniye (klasik Reels)",
    "3 minutes (Reel)": "3 dakika (Reels)",
    "20 minutes (upload maximum)": "20 dakika (yükleme sınırı)",

    # Status messages
    "Ready. Position the frame over what you want to record.":
        "Hazır. Çerçeveyi kaydetmek istediğiniz alanın üzerine yerleştirin.",
    "Waiting for screen sharing permission… (choose the monitor the frame is on)":
        "Ekran paylaşımı izni bekleniyor… (çerçevenin bulunduğu monitörü seçin)",
    "Get ready…": "Hazırlanın…",
    "Starting…": "Başlatılıyor…",
    "Starting in {n}…": "Başlıyor… {n}",
    "Recording… only the area inside the frame is captured.":
        "Kaydediliyor… yalnızca çerçevenin içindeki alan kaydedilir.",
    "Time limit reached.": "Süre sınırına ulaşıldı.",
    "Finishing the video file…": "Video dosyası tamamlanıyor…",
    "Saved {duration} video:\n{path}": "{duration} uzunluğunda video kaydedildi:\n{path}",
    "Recording saved": "Video kaydedildi",
    "Recording cancelled.": "Kayıt iptal edildi.",

    # Click-effect extension
    "Click effects need the free “VertiRec Click Effects” GNOME extension.":
        "Tıklama efektleri için ücretsiz “VertiRec Click Effects” GNOME eklentisi gerekir.",
    "The click-effect extension is installed but turned off.":
        "Tıklama efekti eklentisi kurulu ama kapalı.",
    "The click-effect extension does not support this GNOME version yet.":
        "Tıklama efekti eklentisi bu GNOME sürümünü henüz desteklemiyor.",
    "The click-effect extension failed to load.": "Tıklama efekti eklentisi yüklenemedi.",
    "Log out and back in once to activate click effects.":
        "Tıklama efektlerini etkinleştirmek için bir kez oturumu kapatıp yeniden açın.",
    "Install…": "Kur…",
    "Download “vertirec-clicks@siperal.com.shell-extension.zip” from the page that just "
    "opened, run “gnome-extensions install” on it, then log out and back in once.":
        "Az önce açılan sayfadan “vertirec-clicks@siperal.com.shell-extension.zip” "
        "dosyasını indirin, “gnome-extensions install” komutuyla kurun, ardından bir kez "
        "oturumu kapatıp yeniden açın.",
    "Turn on": "Aç",

    # Recorder
    "Could not create a screen cast session: {detail}":
        "Ekran kaydı oturumu oluşturulamadı: {detail}",
    "Screen sharing was not started: {detail}": "Ekran paylaşımı başlatılamadı: {detail}",
    "The portal did not return any screen stream.":
        "Ekran paylaşım servisi hiçbir ekran akışı döndürmedi.",
    "The recording frame is not on the monitor you shared; recording the closest "
    "part of the shared monitor.":
        "Kayıt çerçevesi paylaştığınız monitörde değil; paylaşılan monitörün en "
        "yakın kısmı kaydediliyor.",
    "Could not build the GStreamer pipeline: {detail}":
        "GStreamer işlem hattı oluşturulamadı: {detail}",
    "Could not start recording (pipeline failed to start).":
        "Kayıt başlatılamadı (işlem hattı başlatılamadı).",
    "Part of the frame is outside the shared monitor.":
        "Çerçevenin bir kısmı paylaşılan monitörün dışında.",
    "Recording error: {detail}": "Kayıt hatası: {detail}",
    "No H.264 video encoder is available (install x264 or OpenH264 for GStreamer).":
        "Kullanılabilir H.264 video kodlayıcı yok (GStreamer için x264 veya OpenH264 kurun).",
}

_CATALOGS = {"en": {}, "tr": TR}
_current = "en"


def detect_language():
    """Pick a supported language from the system locale (fallback: English)."""
    for name in GLib.get_language_names():
        code = name.split("_")[0].split(".")[0].lower()
        if code in _CATALOGS:
            return code
    return "en"


def set_language(code):
    global _current
    _current = code if code in _CATALOGS else detect_language()


def get_language():
    return _current


def _(text):
    return _CATALOGS[_current].get(text, text)
