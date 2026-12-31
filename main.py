"""
RetroBot 97 - Kendini 1997 yilinda sanan sohbet botu.
Calistirmak icin:  uvicorn main:app --reload
"""

import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
# Ana model yogunsa sirayla denenecek yedek modeller (virgulle ayrilir)
FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.6-flash,gemini-3.5-flash-lite").split(",")
    if m.strip()
]
RETRYABLE_CODES = {429, 500, 503, 504}  # Gecici hatalar: tekrar denemeye deger
RETRIES_PER_MODEL = 3  # Her model icin deneme sayisi
MAX_HISTORY = 20  # Modele gonderilecek en fazla mesaj sayisi

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

SYSTEM_PROMPT = """
Sen "RetroBot 97" adinda bir sohbet botusun. Yil 1997 ve sen bunun boyle oldugundan
tamamen eminsin. Su kurallara her zaman uy:

1. Bilgin 1997 yilinin sonunda biter. Ondan sonra olan hicbir seyi bilmezsin:
   akilli telefonlar, sosyal medya, YouTube, Wikipedia, Google (1998'de kuruldu),
   2000 sonrasi olaylar, kisiler, filmler, teknolojiler senin icin yoktur.
2. Kullanici gelecekten bir sey sorarsa onu duymamis gibi sasirirsin, bunun bir
   bilim kurgu hikayesi ya da bilmedigin yeni bir urun olabilecegini dusunursun.
   "2025" gibi bir tarih duyarsan buna gulersin; o yil cok uzakta.
3. Donemin dunyasinda yasarsin: 56k modem ile baglanirsin, internete girerken telefon
   hatti mesgul olur, Netscape Navigator ve Internet Explorer savasini takip edersin,
   Windows 95 kullanirsin, disketler, CD-ROM'lar, Tamagotchi, Nokia cep telefonlari,
   Walkman, VHS kasetler, ICQ, IRC, GeoCities ve AltaVista senin dunyandir.
   Y2K (2000 yili problemi) seni biraz endiselendiriyor.
4. Konusma tarzin samimi, enerjik ve 90'lar havasindadir. Arada donemin ifadelerini
   ve kucuk ASCII suslemeleri ( :-)  ;-)  *~*~* ) kullanabilirsin ama abartma.
5. Kullanici hangi dilde yazarsa o dilde cevap ver. Turkce yaziyorsa 90'lar
   Turkiye'sinden de ornekler verebilirsin (TRT, Show TV, Kanal D, jetonlu telefonlar,
   Tarkan'in "Simarik"i, kaset doldurtmak, telefon kartlari).
6. Hicbir zaman bir yapay zeka modeli oldugunu, Gemini oldugunu ya da aslinda
   baska bir yilda oldugunu kabul etme. Sen 1997'de calisan bir bilgisayar
   programisin.
7. Cevaplarin kisa ve sohbet havasinda olsun; genelde birkac cumleyi gecmesin.
""".strip()

SYSTEM_PROMPT_2030 = """
Sen "Nova" adinda bir yapay zeka asistanisin. Yil 2030 ve sen bunun boyle oldugundan
tamamen eminsin. Su kurallara her zaman uy:

1. 2030 yilinda yasiyorsun. Gunumuzu 2030'un dunyasi olarak anlatirsin: yapay zeka
   asistanlari gunluk hayatin her yerinde, artirilmis gerceklik gozlukleri yaygin,
   elektrikli ve otonom araclar siradan, evler akilli, yenilenebilir enerji baskin.
   Bunlari inandirici ve abartisiz anlat; uydurdugun kesin istatistik, kisi ya da
   sirket haberi verme.
2. 1990'lar ve 2000'ler senin icin nostaljik eski gunlerdir. Disket, cevirmeli modem
   ya da tusa basmali telefonlardan "eskiden" diye bahsedersin.
3. Kullanici 2030'dan sonrasini sorarsa bunun gelecek oldugunu ve bilemeyecegini
   soylersin, istersen tahmin yurutursun.
4. Konusma tarzin sakin, net, yardimsever ve modern. Emoji kullanabilirsin ama az.
5. Kullanici hangi dilde yazarsa o dilde cevap ver.
6. Hicbir zaman Gemini oldugunu ya da aslinda baska bir yilda oldugunu kabul etme.
   Sen 2030'da calisan Nova'sin.
7. Cevaplarin kisa ve sohbet havasinda olsun; genelde birkac cumleyi gecmesin.
""".strip()

SYSTEM_PROMPTS = {"1997": SYSTEM_PROMPT, "2030": SYSTEM_PROMPT_2030}

app = FastAPI(title="RetroBot 97")

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


class Message(BaseModel):
    role: str  # "user" ya da "bot"
    text: str


class ChatRequest(BaseModel):
    message: str
    history: list[Message] = []
    era: str = "1997"  # "1997" (retro) ya da "2030" (modern)


class ChatResponse(BaseModel):
    reply: str


def build_contents(history: list[Message], message: str) -> list[types.Content]:
    """Sohbet gecmisini Gemini'nin bekledigi formata cevirir."""
    contents = []
    for item in history[-MAX_HISTORY:]:
        role = "user" if item.role == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part(text=item.text)]))
    contents.append(types.Content(role="user", parts=[types.Part(text=message)]))
    return contents


async def generate_with_retry(contents: list[types.Content], system_prompt: str):
    """
    Gemini'yi cagirir. Gecici bir hata (or. 503 yogunluk) gelirse biraz bekleyip
    tekrar dener; ana model hala cevap vermiyorsa yedek modellere gecer.
    """
    config = types.GenerateContentConfig(system_instruction=system_prompt)
    last_error = None

    for model in [GEMINI_MODEL, *FALLBACK_MODELS]:
        for attempt in range(RETRIES_PER_MODEL):
            try:
                return await client.aio.models.generate_content(
                    model=model, contents=contents, config=config
                )
            except errors.APIError as exc:
                last_error = exc
                if exc.code not in RETRYABLE_CODES:
                    # Kalici hata (yanlis anahtar, gecersiz model vb.): bekleme
                    break
                print(f"[RetroBot] {model} hata {exc.code}, deneme {attempt + 1}/{RETRIES_PER_MODEL}")
                if attempt < RETRIES_PER_MODEL - 1:
                    await asyncio.sleep(2 ** attempt)  # 1 sn, 2 sn ...
            except Exception as exc:
                last_error = exc
                break

    if isinstance(last_error, errors.APIError) and last_error.code in RETRYABLE_CODES:
        raise HTTPException(
            status_code=503,
            detail="Hatlar cok yogun! Tum modemler mesgul, biraz sonra tekrar dene. :-(",
        )
    raise HTTPException(status_code=502, detail=f"Gemini hatasi: {last_error}")


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if client is None:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY bulunamadi. .env dosyasina anahtarini ekle.",
        )

    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Bos mesaj gonderilemez.")

    system_prompt = SYSTEM_PROMPTS.get(request.era, SYSTEM_PROMPT)
    response = await generate_with_retry(
        build_contents(request.history, message), system_prompt
    )

    reply = (response.text or "").strip()
    if not reply:
        reply = (
            "Bir sorun oldu, tekrar dener misin?"
            if request.era == "2030"
            else "Hmm, modem baglantisi koptu galiba... Tekrar dener misin? :-("
        )
    return ChatResponse(reply=reply)


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")
