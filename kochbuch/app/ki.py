"""KI-Import aus Fotos, Handschrift und PDF (CLAUDE.md 2.2, 6, Stufe 3).

Eine gemeinsame Schnittstelle für alle KI-Dienste: Jeder Anbieter bekommt
dieselbe Vorgabe (Datenmodell + Regeln) und liefert JSON nach demselben
Schema. Das Ergebnis wird streng geprüft; bei Fehlern wird der Dienst mit
einer Fehlerbeschreibung erneut gefragt, danach ggf. der Ersatz-Dienst.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
from dataclasses import dataclass
from typing import Optional

import httpx

from . import fortschritt
from .dateien import PDF, pdf_seiten_als_bilder
from .einstellungen import Einstellungen
from .importer import EINHEIT_ALIAS
from .models import EINHEITEN, PLATZHALTER

log = logging.getLogger("kochbuch.ki")

ANBIETER = {
    "claude": {"name": "Claude (Anthropic)", "modell": "claude-opus-5-5", "key": True},
    "openai": {"name": "OpenAI", "modell": "gpt-6-sol", "key": True},
    "gemini": {"name": "Google Gemini", "modell": "gemini-3.8-flash", "key": True},
    "ollama": {"name": "Ollama (lokal)", "modell": "qwen3-vl:8b-instruct", "key": False, "url": "http://localhost:11434"},
    "openai_kompatibel": {"name": "OpenAI-kompatibler Server", "modell": "", "key": False, "url": "http://localhost:8000/v1"},
}

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["titel", "beschreibung", "grund_portionen", "portionen_einheit", "portionen_hinweis",
                 "zutaten", "schritte", "notizen", "unsicher"],
    "properties": {
        "titel": {"type": "string"},
        "beschreibung": {"type": "string", "description": "Ein kurzer Satz über das Gericht."},
        "grund_portionen": {"type": ["integer", "null"],
                            "description": "Für wie viele Personen/Stück die Mengen gelten; null, wenn nicht erkennbar."},
        "portionen_einheit": {"type": "string", "description": "Personen, Stück, Blech, Glas, Laib oder Portionen"},
        "portionen_hinweis": {"type": "string",
                              "description": "Wörtliche Fundstelle der Portionsangabe oder Erklärung, warum keine gefunden wurde; bei mehreren Mengenspalten (z. B. HelloFresh 2/4 Personen) hier nennen, welche übernommen wurde."},
        "zutaten": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "menge", "einheit", "name"],
            "properties": {
                "id": {"type": "string", "description": "4-stellig: 0001, 0002, …"},
                "menge": {"type": ["number", "null"]},
                "einheit": {"type": "string", "description": "g, kg, ml, l, TL, EL, Tasse, fl oz, oz, lb, Prise oder leer"},
                "name": {"type": "string"},
            }}},
        "schritte": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "titel", "text", "timer_sekunden"],
            "properties": {
                "id": {"type": "string", "description": "s1, s2, …"},
                "titel": {"type": "string", "description": "2–3 Wörter, z. B. „Teig kneten“"},
                "text": {"type": "string", "description": "Anleitung mit Platzhaltern {0001} für Zutatenmengen"},
                "timer_sekunden": {"type": ["integer", "null"]},
            }}},
        "notizen": {"type": "string"},
        "unsicher": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["stelle", "hinweis"],
            "properties": {"stelle": {"type": "string"}, "hinweis": {"type": "string"}}}},
    },
}

ANWEISUNG = """Du liest Rezepte aus Fotos, Scans, Screenshots und PDFs aus – auch handschriftliche Rezepte (z. B. Omas Rezeptkarten). Gib das Rezept als JSON nach dem vorgegebenen Schema zurück, auf Deutsch.

Regeln:
- Übernimm nur, was in der Vorlage steht. Erfinde keine Zutaten, Mengen oder Schritte. Ergänze höchstens Selbstverständliches (z. B. einen Schritttitel).
- Jede Zutat bekommt eine 4-stellige ID („0001“, „0002“ …). Im Schritttext wird die Zutat über den Platzhalter {0001} referenziert – der Platzhalter wird später als „Menge Einheit Name“ angezeigt, also nicht Menge oder Name zusätzlich daneben schreiben. Beispiel: „{0001} mit {0002} verkneten.“
- Zutaten, die in keinem Schritt vorkommen, sind erlaubt (z. B. Beilagen).
- Stückzutaten (Zwiebel, Ei, Knoblauchzehen, Paprika, Tomaten) haben keine Einheit; das Zählwort steckt im Namen („Knoblauchzehen, gepresst“).
- Zusatzinfos stehen im Namen nach einem Komma: „Zwiebel, fein gerieben“, „Pul Biber, optional“.
- Erlaubte Einheiten: g, kg, ml, l, TL, EL, Tasse, fl oz, oz, lb, Prise – sonst leer lassen. Rechne nicht um. Andere Maße (Dose, Becher, Päckchen, Bund) gehören in den Namen („1“ + „Dose Tomaten“).
- Brüche als Dezimalzahl: ½ → 0.5, 1½ → 1.5.
- „Etwas“, „nach Geschmack“: menge null, Name behalten, und in „unsicher“ vermerken.
- Schritte: kurze Titel (2–3 Wörter). timer_sekunden nur, wenn im Schritt gewartet, gegart, gebacken oder geruht wird (bei Spannen „15–20 Minuten“ den höheren Wert); sonst null.
- grund_portionen: Nur übernehmen, wenn in der Vorlage ausdrücklich steht, für wie viele Personen, Portionen, Stück oder Bleche das Rezept ist. Steht es nirgends → null. Nicht raten und nicht aus den Mengen schätzen.
- Enthält die Vorlage Mengen für mehrere Personenzahlen nebeneinander (z. B. HelloFresh: 2 und 4 Personen), übernimm genau eine Spalte (bevorzugt die kleinere, wenn nichts anderes gewünscht ist), setze grund_portionen auf diese Zahl und erkläre es in portionen_hinweis.
- Handschrift: Lies sorgfältig. Wo ein Wort oder eine Zahl nicht sicher lesbar ist, nimm die wahrscheinlichste Lesart und trage die Stelle in „unsicher“ ein (z. B. stelle „Zutat 0003 Menge“, hinweis „250 oder 350 g?“). Lieber markieren als raten.
- Notizen: Tipps, Beilagen, Herkunft (nur, wenn sie in der Vorlage steht), alles was nicht Zutat oder Schritt ist.
- Gibt es mehrere Bilder, gehören sie zu einem Rezept (z. B. Vorder- und Rückseite)."""


class KIFehler(Exception):
    pass


@dataclass
class Datei:
    daten: bytes
    mime: str


# ---------------------------------------------------------------- Anbieter

class Anbieter:
    def __init__(self, modell: str, api_key: str = "", basis_url: str = "",
                 transport: Optional[httpx.AsyncBaseTransport] = None):
        self.modell = modell
        self.api_key = api_key
        self.basis_url = basis_url.rstrip("/")
        self.transport = transport

    def _http(self, **kw) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=300, transport=self.transport, **kw)

    async def anfragen(self, dateien: list[Datei], nachrichten: list[str], system: str = ANWEISUNG, schema: dict = SCHEMA) -> str:
        raise NotImplementedError

    @staticmethod
    def _b64(d: bytes) -> str:
        return base64.standard_b64encode(d).decode()


class Claude(Anbieter):
    """Offizielles Anthropic-SDK, strukturierte Ausgabe per JSON-Schema."""

    async def anfragen(self, dateien, nachrichten, system=ANWEISUNG, schema=SCHEMA):
        import anthropic

        client = anthropic.AsyncAnthropic(api_key=self.api_key or None, **({"base_url": self.basis_url} if self.basis_url else {}))
        inhalt = []
        for d in dateien:
            if d.mime == PDF:
                inhalt.append({"type": "document", "source": {"type": "base64", "media_type": PDF, "data": self._b64(d.daten)}})
            else:
                inhalt.append({"type": "image", "source": {"type": "base64", "media_type": d.mime, "data": self._b64(d.daten)}})
        inhalt.append({"type": "text", "text": nachrichten[0]})
        messages = [{"role": "user", "content": inhalt}]
        for i, n in enumerate(nachrichten[1:]):
            messages.append({"role": "assistant", "content": n} if i % 2 == 0 else {"role": "user", "content": n})
        try:
            antwort = await client.beta.messages.create(
                model=self.modell,
                max_tokens=16000,
                system=system,
                messages=messages,
                output_config={"effort": "high", "format": {"type": "json_schema", "schema": schema}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as e:
            raise KIFehler("Claude: API-Key ungültig.") from e
        except anthropic.RateLimitError as e:
            raise KIFehler("Claude: Anfragelimit erreicht, bitte später erneut versuchen.") from e
        except anthropic.APIStatusError as e:
            raise KIFehler(f"Claude: Fehler {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise KIFehler("Claude: keine Verbindung.") from e
        if antwort.stop_reason == "refusal":
            raise KIFehler("Claude hat die Anfrage abgelehnt.")
        if antwort.stop_reason == "max_tokens":
            raise KIFehler("Claude: Antwort wurde abgeschnitten.")
        return next((b.text for b in antwort.content if b.type == "text"), "")


class OpenAI(Anbieter):
    """OpenAI und OpenAI-kompatible Server (Chat Completions + json_schema)."""

    async def anfragen(self, dateien, nachrichten, system=ANWEISUNG, schema=SCHEMA):
        basis = self.basis_url or "https://api.openai.com/v1"
        teile = []
        for i, d in enumerate(dateien):
            if d.mime == PDF:
                teile.append({"type": "file", "file": {"filename": f"rezept{i + 1}.pdf",
                                                       "file_data": f"data:{PDF};base64,{self._b64(d.daten)}"}})
            else:
                teile.append({"type": "image_url", "image_url": {"url": f"data:{d.mime};base64,{self._b64(d.daten)}", "detail": "high"}})
        teile.append({"type": "text", "text": nachrichten[0]})
        messages = [{"role": "system", "content": system}, {"role": "user", "content": teile}]
        for i, n in enumerate(nachrichten[1:]):
            messages.append({"role": "assistant" if i % 2 == 0 else "user", "content": n})
        body = {"model": self.modell, "messages": messages,
                "response_format": {"type": "json_schema", "json_schema": {"name": "antwort", "strict": True, "schema": schema}}}
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        try:
            async with self._http(headers=headers) as c:
                r = await c.post(f"{basis}/chat/completions", json=body)
        except httpx.HTTPError as e:
            raise KIFehler(f"OpenAI: keine Verbindung ({e}).") from e
        if r.status_code == 401:
            raise KIFehler("OpenAI: API-Key ungültig.")
        if r.status_code >= 400:
            raise KIFehler(f"OpenAI: Fehler {r.status_code}: {r.text[:300]}")
        wahl = r.json()["choices"][0]
        if wahl["message"].get("refusal"):
            raise KIFehler(f"OpenAI hat abgelehnt: {wahl['message']['refusal']}")
        return wahl["message"].get("content") or ""


class Gemini(Anbieter):
    async def anfragen(self, dateien, nachrichten, system=ANWEISUNG, schema=SCHEMA):
        basis = self.basis_url or "https://generativelanguage.googleapis.com/v1beta"
        teile = [{"inline_data": {"mime_type": d.mime, "data": self._b64(d.daten)}} for d in dateien]
        teile.append({"text": nachrichten[0]})
        contents = [{"role": "user", "parts": teile}]
        for i, n in enumerate(nachrichten[1:]):
            contents.append({"role": "model" if i % 2 == 0 else "user", "parts": [{"text": n}]})
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema}}
        try:
            async with self._http(headers={"x-goog-api-key": self.api_key}) as c:
                r = await c.post(f"{basis}/models/{self.modell}:generateContent", json=body)
        except httpx.HTTPError as e:
            raise KIFehler(f"Gemini: keine Verbindung ({e}).") from e
        if r.status_code in (400, 403) and "API key" in r.text:
            raise KIFehler("Gemini: API-Key ungültig.")
        if r.status_code >= 400:
            raise KIFehler(f"Gemini: Fehler {r.status_code}: {r.text[:300]}")
        d = r.json()
        kandidaten = d.get("candidates") or []
        if not kandidaten:
            raise KIFehler(f"Gemini hat nichts geliefert ({d.get('promptFeedback', {}).get('blockReason', 'unbekannt')}).")
        return "".join(p.get("text", "") for p in kandidaten[0].get("content", {}).get("parts", []))


# Ollama gibt einem Modell von sich aus oft nur 4096 Token Platz (unter 24 GB Grafikspeicher),
# für Frage und Antwort zusammen. Das reicht für kein Rezept: Die Antwort bricht mittendrin ab.
OLLAMA_ANTWORT_TOKEN = 8192
OLLAMA_TOKEN_JE_BILD = 4096  # Fotos haben höchstens 2000 px Kantenlänge
OLLAMA_KONTEXT_MAX = 32768
# Ohne Grenzen schreibt ein kleines Modell mitunter endlos: Ollama hört von sich aus nie auf und schiebt bei
# vollem Platz alten Text hinaus (bei Ralf fast eine halbe Stunde, 2.4.6). Die Grenzen je Feld erzwingt Ollama
# beim Schreiben, die Antwort bleibt dadurch gültig. Echte Rezepte liegen deutlich darunter.
OLLAMA_MAX_ZEICHEN = {"titel": 100, "beschreibung": 300, "portionen_einheit": 20, "portionen_hinweis": 250,
                      "einheit": 20, "name": 100, "text": 1000, "notizen": 800, "stelle": 80, "hinweis": 200}
OLLAMA_MAX_EINTRAEGE = {"zutaten": 50, "schritte": 25, "unsicher": 15}
# „qwen3-vl“ ohne „-instruct“ denkt minutenlang nach (auch mit think=false) und füllt damit den Platz
OLLAMA_OHNE_DENKEN = ANBIETER["ollama"]["modell"]
# Kleine Modelle (qwen3-vl) wiederholen manchmal endlos dasselbe, vor allem bei temperature 0. Ein neuer
# Versuch mit gleichen Einstellungen liefe in dieselbe Schleife, deshalb mit etwas Zufall.
OLLAMA_VERSUCHE = (
    {"temperature": 0},
    {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "repeat_penalty": 1.05},
)


class Festgefahren(Exception):
    """Das Modell wiederholt sich endlos oder schreibt, bis der Platz voll ist."""


class NurGedacht(Festgefahren):
    """Ein „denkendes“ Modell hat den Platz mit Nachdenken gefüllt, ohne zu antworten."""


def wiederholt_sich(text: str) -> bool:
    """Endet der Text mit mindestens 8 gleichen Stücken (zusammen ab 400 Zeichen)? Ziffern zählen als gleich,
    damit auch „0041 Salz, 0042 Salz …“ auffällt."""
    ende = re.sub(r"\d", "0", text[-3200:])
    for laenge in range(1, 401):
        mal = max(8, -(-400 // laenge))
        if len(ende) >= laenge * mal and ende.endswith(ende[-laenge:] * mal):
            return True
    return False


def begrenzt(schema: dict) -> dict:
    """Kopie des Schemas mit Höchstlängen für die bekannten Felder (Rezept-Schema und Verwandte)."""
    def feld(name: str, wert: dict) -> dict:
        neu = begrenzt(wert)
        if wert.get("type") == "string" and name in OLLAMA_MAX_ZEICHEN:
            neu.setdefault("maxLength", OLLAMA_MAX_ZEICHEN[name])
        elif wert.get("type") == "array" and name in OLLAMA_MAX_EINTRAEGE:
            neu.setdefault("maxItems", OLLAMA_MAX_EINTRAEGE[name])
        return neu

    neu = dict(schema)
    if "properties" in neu:
        neu["properties"] = {k: feld(k, v) for k, v in neu["properties"].items()}
    if isinstance(neu.get("items"), dict):
        neu["items"] = begrenzt(neu["items"])
    return neu


def ollama_kontext(nachrichten: list[dict]) -> int:
    """Platzbedarf in Token, großzügig geschätzt (3 Zeichen je Token) und nur so groß wie nötig,
    denn mehr Platz kostet Arbeitsspeicher. Grobe Stufen, damit Ollama das Modell selten neu lädt."""
    zeichen = sum(len(n["content"]) for n in nachrichten)
    bilder = sum(len(n.get("images", [])) for n in nachrichten)
    bedarf = zeichen // 3 + bilder * OLLAMA_TOKEN_JE_BILD + OLLAMA_ANTWORT_TOKEN
    return min(-(-bedarf // 4096) * 4096, OLLAMA_KONTEXT_MAX)


class Ollama(Anbieter):
    """Lokale Modelle. PDFs werden vorher in Bilder umgewandelt."""

    def _http(self, **kw) -> httpx.AsyncClient:
        # Lokal ohne Grafikkarte rechnet der Prozessor – das dauert mitunter viele Minuten.
        # Das Zeitlimit gilt nur für Stille: Die Antwort kommt als Datenstrom (2.4.2).
        return httpx.AsyncClient(timeout=httpx.Timeout(1200, connect=10), transport=self.transport, **kw)

    async def anfragen(self, dateien, nachrichten, system=ANWEISUNG, schema=SCHEMA):
        basis = self.basis_url or ANBIETER["ollama"]["url"]
        bilder: list[str] = []
        for d in dateien:
            if d.mime == PDF:
                fortschritt.melden("PDF-Seiten werden in Bilder umgewandelt")
                seiten = await asyncio.to_thread(pdf_seiten_als_bilder, d.daten)
                bilder += [self._b64(b) for b in seiten]
            else:
                bilder.append(self._b64(d.daten))
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": nachrichten[0], **({"images": bilder} if bilder else {})}]
        for i, n in enumerate(nachrichten[1:]):
            messages.append({"role": "assistant" if i % 2 == 0 else "user", "content": n})
        platz = {"num_ctx": ollama_kontext(messages)}
        grenze = {"num_predict": OLLAMA_ANTWORT_TOKEN}
        try:
            async with self._http() as c:
                for nr, stil in enumerate(OLLAMA_VERSUCHE):
                    if nr:
                        fortschritt.melden("KI hat sich verrannt – neuer Versuch mit anderen Einstellungen")
                    body = {"model": self.modell, "messages": messages, "format": begrenzt(schema), "stream": True,
                            "shift": False, "options": {**stil, **grenze, **platz}}
                    try:
                        try:
                            return await self._strom(c, f"{basis}/api/chat", body)
                        except KIFehler as e:
                            if "Fehler 404" in str(e) and self.modell == OLLAMA_OHNE_DENKEN:
                                # Bis 2.4.3 war „qwen3-vl“ die Vorgabe. Wer nur das geladen hat, behält es
                                self.modell = body["model"] = "qwen3-vl"
                                return await self._strom(c, f"{basis}/api/chat", body)
                            if not platz or "memory" not in str(e).lower():
                                raise
                            # Zu wenig Arbeitsspeicher für so viel Platz: mit Ollamas eigener Einstellung versuchen
                            log.warning("Speicher reicht nicht für num_ctx=%d: %s", platz.pop("num_ctx"), e)
                            body["options"] = {**stil, **grenze}
                            return await self._strom(c, f"{basis}/api/chat", body)
                    except NurGedacht as e:
                        # Noch ein Versuch würde wieder genauso lange nachdenken
                        log.warning("Ollama (%s): %s", self.modell, e)
                        tipp = (f" Bitte in den Einstellungen das Modell {OLLAMA_OHNE_DENKEN} eintragen und laden, das "
                                "ohne langes Nachdenken antwortet (für langsame PCs gibt es auch 4b-instruct und 2b-instruct)."
                                if self.modell.startswith("qwen3-vl") else " Bitte ein anderes Modell nehmen.")
                        raise KIFehler(f"Das Modell {self.modell} denkt erst lange nach und kam dabei nicht bis zum "
                                       f"Rezept.{tipp}") from e
                    except Festgefahren as e:
                        log.warning("Ollama (%s), Versuch %d: %s", self.modell, nr + 1, e)
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            raise KIFehler(f"Ollama antwortet nicht unter {basis}. Läuft Ollama?") from e
        except httpx.TimeoutException as e:
            raise KIFehler("Ollama hat 20 Minuten lang nichts geliefert. Der PC ist für dieses Modell wahrscheinlich "
                           "zu langsam. Bitte ein kleineres Modell nehmen.") from e
        except httpx.HTTPError as e:
            raise KIFehler("Ollama hat die Verbindung mittendrin abgebrochen, vielleicht reicht der Arbeitsspeicher "
                           f"nicht. Bitte Ollama neu starten und noch einmal versuchen ({type(e).__name__}).") from e
        if not platz:
            raise KIFehler("Ollama: Die Antwort wurde abgeschnitten, weil der Arbeitsspeicher nicht für das ganze "
                           "Rezept reicht. Bitte andere Programme schließen oder ein kleineres Modell nehmen.")
        if ":2b" in self.modell:
            raise KIFehler(f"Das Modell {self.modell} ist mit diesem Rezept überfordert und hat zweimal kein Ende gefunden. "
                           f"Bitte in den Einstellungen {self.modell.replace(':2b', ':4b')} eintragen und laden, das ist "
                           "genauer, braucht aber mehr Zeit und Arbeitsspeicher.")
        raise KIFehler(f"Das Modell {self.modell} hat zweimal kein Ende gefunden, meist wiederholt es sich dann. Bei einem Foto "
                       "mit gedrucktem Text hilft oft „Ohne KI lesen (Texterkennung)“, sonst bitte ein anderes "
                       "Modell nehmen.")

    @staticmethod
    async def _strom(c: httpx.AsyncClient, url: str, body: dict) -> str:
        """POST /api/chat als Datenstrom → Text. Festgefahren bei Endlosschleife oder vollem Platz."""
        text, gedanken, geprueft = "", "", 0
        async with c.stream("POST", url, json=body) as r:
            if r.status_code >= 400:
                raise KIFehler(f"Ollama: Fehler {r.status_code}: {(await r.aread())[:300].decode('utf-8', 'replace')}")
            async for zeile in r.aiter_lines():
                if not zeile.strip():
                    continue
                try:
                    d = json.loads(zeile)
                except ValueError as e:
                    raise KIFehler("Ollama hat eine unlesbare Antwort geschickt.") from e
                if "repeat limit" in str(d.get("error")):  # Ollama erkennt Schleifen inzwischen auch selbst
                    raise Festgefahren(f"{d['error']} nach {len(text)} Zeichen, Ende: {(text or gedanken)[-200:]!r}")
                if d.get("error"):
                    raise KIFehler(f"Ollama: {str(d['error'])[:300]}")
                nachricht = d.get("message") or {}
                teil = nachricht.get("content") or ""
                if teil:
                    fortschritt.melden("KI schreibt die Antwort")
                    text += teil
                    fortschritt.mitschreiben(teil)
                elif nachricht.get("thinking"):
                    fortschritt.melden("KI denkt nach")
                    gedanken += nachricht["thinking"]
                    fortschritt.mitschreiben(nachricht["thinking"])
                if d.get("done"):
                    if d.get("done_reason") == "length":
                        if gedanken and not text.strip():
                            raise NurGedacht(f"Platz voll nach {len(gedanken)} Zeichen Nachdenken")
                        raise Festgefahren(f"Platz voll nach {len(text)} Zeichen, Ende: {text[-200:]!r}")
                    return text
                if len(text) + len(gedanken) - geprueft >= 200:
                    geprueft = len(text) + len(gedanken)
                    aktuell = text or gedanken
                    if wiederholt_sich(aktuell):
                        raise Festgefahren(f"Wiederholung nach {geprueft} Zeichen, Ende: {aktuell[-200:]!r}")
        raise KIFehler("Ollama hat die Antwort mittendrin beendet. Bitte noch einmal versuchen.")


KLASSEN = {"claude": Claude, "openai": OpenAI, "openai_kompatibel": OpenAI, "gemini": Gemini, "ollama": Ollama}


def anbieter_erzeugen(name: str, modell: str, key: str, url: str, transport=None) -> Anbieter:
    if name not in KLASSEN:
        raise KIFehler("Kein KI-Dienst eingerichtet. Bitte in den Einstellungen auswählen.")
    info = ANBIETER[name]
    if info["key"] and not key:
        raise KIFehler(f"Für {info['name']} fehlt der API-Key (Einstellungen).")
    modell = modell or info["modell"]
    if not modell:
        raise KIFehler(f"Für {info['name']} bitte ein Modell angeben.")
    return KLASSEN[name](modell, key, url, transport)


# ---------------------------------------------------------------- Prüfung

def json_lesen(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start, ende = text.find("{"), text.rfind("}")
    if start < 0 or ende < 0:
        raise ValueError("Keine JSON-Antwort erhalten.")
    return json.loads(text[start:ende + 1])


def pruefen(roh: dict) -> tuple[dict, list[str]]:
    """Prüft und bereinigt das KI-Ergebnis. Gibt (Entwurf, Fehler) zurück.
    Fehler führen zu einer Nachfrage beim Dienst; kleine Mängel werden still
    korrigiert und als „unsicher“ markiert."""
    fehler: list[str] = []
    unsicher = [u for u in roh.get("unsicher") or [] if isinstance(u, dict)]
    titel = str(roh.get("titel") or "").strip()
    if not titel:
        fehler.append("Der Titel fehlt.")
    zutaten_roh = roh.get("zutaten") or []
    schritte_roh = roh.get("schritte") or []
    if not zutaten_roh:
        fehler.append("Es wurden keine Zutaten gefunden.")
    if not schritte_roh:
        fehler.append("Es wurden keine Schritte gefunden.")

    # IDs normalisieren: alles auf 0001… umnummerieren, Platzhalter mitziehen
    umbenennen: dict[str, str] = {}
    zutaten = []
    for i, z in enumerate(zutaten_roh, start=1):
        alt = str(z.get("id") or "")
        neu = f"{i:04d}"
        umbenennen[alt] = neu
        if alt.isdigit():
            umbenennen.setdefault(f"{int(alt):04d}", neu)
        menge = z.get("menge")
        if isinstance(menge, str):
            try:
                menge = float(menge.replace(",", "."))
            except ValueError:
                menge = None
        if menge is not None and menge <= 0:  # „etwas Öl“ kommt von kleinen Modellen als 0
            menge = None
        einheit = (z.get("einheit") or "").strip()
        name = str(z.get("name") or "").strip()
        if einheit and einheit not in EINHEITEN:
            kanon = EINHEIT_ALIAS.get(einheit.lower())
            if kanon:
                einheit = kanon
            else:
                name = f"{einheit} {name}".strip()
                einheit = ""
        if not name:
            fehler.append(f"Zutat {neu} hat keinen Namen.")
        if menge is None and einheit != "Prise":  # „Prise Salz“ sagt auch ohne Zahl etwas aus, „l Öl“ nicht
            einheit = ""
        zutaten.append({"id": neu, "menge": menge, "einheit": einheit or None, "name": name})

    ids = {z["id"] for z in zutaten}
    schritte = []
    for i, s in enumerate(schritte_roh, start=1):
        text = str(s.get("text") or "")

        def ersetzen(m):
            alt = m.group(1)
            return "{" + umbenennen.get(alt, alt) + "}"

        text = re.sub(r"\{(\d{1,4})\}", ersetzen, text)
        for pid in PLATZHALTER.findall(text):
            if pid not in ids:
                fehler.append(f"Schritt {i} verweist auf {{{pid}}}, diese Zutat gibt es nicht.")
        timer = s.get("timer_sekunden")
        timer = int(timer) if isinstance(timer, (int, float)) and timer > 0 else None
        schritte.append({"id": f"s{i}", "titel": str(s.get("titel") or f"Schritt {i}").strip(), "text": text.strip(),
                         "timer_sekunden": timer})

    gp = roh.get("grund_portionen")
    gp = int(gp) if isinstance(gp, (int, float)) and gp >= 1 else None
    entwurf = {
        "titel": titel,
        "beschreibung": str(roh.get("beschreibung") or "").strip(),
        "notizen": str(roh.get("notizen") or "").strip(),
        "grund_portionen": gp,
        "portionen_einheit": (roh.get("portionen_einheit") or "Personen").strip() or "Personen",
        "portionen_bestaetigt": False,
        "portionen_quelle": str(roh.get("portionen_hinweis") or ""),
        "zutaten": zutaten,
        "schritte": schritte,
        "tags": [],
        "unsicher": unsicher,
    }
    if entwurf["portionen_einheit"] not in ("Personen", "Portionen", "Stück", "Blech", "Glas", "Laib"):
        entwurf["portionen_einheit"] = "Personen"
    return entwurf, fehler


# ---------------------------------------------------------------- Ablauf

def _melden_ki(name: str, modell: str, versuch: int, nr: int, was: str) -> None:
    """Schritt für die Fortschrittsanzeige (2.2)."""
    dienst = f"{ANBIETER.get(name, {}).get('name', name)} · {modell}"
    if versuch:
        fortschritt.melden(f"Antwort unvollständig – die KI bessert nach (Versuch {versuch + 1} von 3)")
    elif nr:
        fortschritt.melden(f"Ersatz-Dienst {was} ({dienst})")
    else:
        lokal = " – lokal, das kann einige Minuten dauern" if name == "ollama" else ""
        fortschritt.melden(f"KI {was} ({dienst}){lokal}")


MISCHUNG_ZUSATZ = """

Sonderfall Gewürzmischung / Rub: Die Vorlage ist eine Gewürzmischung (Rezeptzettel, Etikett oder Zutatenliste einer Packung). Gib sie im selben Schema zurück: jede Gewürzzutat als Zutat (bevorzugt in TL oder g), ein Schritt „Mischen“ mit allen Platzhaltern („{0001}, {0002} … gründlich vermischen.“), grund_portionen = Anzahl der Portionen bzw. 1 und portionen_einheit „Glas“. Auf Etiketten stehen oft nur Anteile in Prozent oder gar keine Mengen: Schätze dann sinnvolle Mengen für etwa 10 EL Mischung und trage JEDE geschätzte Menge in „unsicher“ ein (z. B. stelle „Zutat 0003 Menge“, hinweis „geschätzt, auf der Packung steht nur ‚Paprika 30 %‘“)."""


async def auslesen(e: Einstellungen, dateien: list[Datei], wunsch: str = "", transport=None, mischung: bool = False) -> dict:
    if not dateien:
        raise KIFehler("Bitte mindestens ein Foto oder PDF hochladen.")
    system = ANWEISUNG + (MISCHUNG_ZUSATZ if mischung else "")
    dienste = [(e.ki_anbieter, e.ki_modell, e.ki_api_key, e.ki_basis_url)]
    if e.ki_ersatz_anbieter:
        dienste.append((e.ki_ersatz_anbieter, e.ki_ersatz_modell, e.ki_ersatz_api_key, e.ki_ersatz_basis_url))
    start = "Lies dieses Rezept aus und gib es als JSON nach dem Schema zurück."
    if wunsch:
        start += f"\nHinweis des Nutzers: {wunsch}"
    letzte_fehler: list[str] = []
    for nr, (name, modell, key, url) in enumerate(dienste):
        try:
            anbieter = anbieter_erzeugen(name, modell, key, url, transport)
        except KIFehler as fehler:
            letzte_fehler.append(str(fehler))
            continue
        nachrichten = [start]
        for versuch in range(3):
            _melden_ki(name, anbieter.modell, versuch, nr, "liest das Rezept")
            try:
                text = await anbieter.anfragen(dateien, nachrichten, system=system)
            except KIFehler as fehler:
                letzte_fehler.append(str(fehler))
                break  # zum Ersatz-Dienst
            try:
                roh = json_lesen(text)
            except (ValueError, json.JSONDecodeError) as fehler:
                probleme = [f"Die Antwort war kein gültiges JSON ({fehler})."]
            else:
                entwurf, probleme = pruefen(roh)
                if not probleme:
                    if mischung:
                        entwurf["art"] = "mischung"
                    entwurf["ki_dienst"] = f"{ANBIETER[name]['name']} · {anbieter.modell}"
                    entwurf["ki_versuche"] = versuch + 1
                    return entwurf
            log.info("KI-Antwort ungültig (%s, Versuch %d): %s", name, versuch + 1, probleme)
            letzte_fehler = probleme
            nachrichten += [text, "Bitte korrigiere diese Probleme und gib das vollständige JSON erneut zurück:\n- "
                            + "\n- ".join(probleme)]
    raise KIFehler("Das Rezept konnte nicht zuverlässig ausgelesen werden: " + " ".join(letzte_fehler[-3:]))


async def verbindung_testen(e: Einstellungen, transport=None) -> str:
    """Kleiner Test mit einem erzeugten Bild, damit Key, Modell und Bildeingang geprüft sind."""
    import io

    from PIL import Image, ImageDraw

    im = Image.new("RGB", (900, 320), "white")
    d = ImageDraw.Draw(im)
    d.text((20, 20), "Testrezept Pfannkuchen\nfuer 2 Personen\n200 g Mehl\n2 Eier\n300 ml Milch\n"
                     "1. Mehl, Eier und Milch verruehren. 10 Minuten ruhen lassen.\n2. In der Pfanne ausbacken.", fill="black", font_size=24)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    entwurf = await auslesen(e, [Datei(buf.getvalue(), "image/png")], transport=transport)
    return f"Verbindung klappt ({entwurf['ki_dienst']}): „{entwurf['titel']}“ mit {len(entwurf['zutaten'])} Zutaten erkannt."


# ---------------------------------------------------------------- Allgemeine Anfrage (Release 2.0)

def _dienste(e: Einstellungen) -> list[tuple]:
    d = [(e.ki_anbieter, e.ki_modell, e.ki_api_key, e.ki_basis_url)]
    if e.ki_ersatz_anbieter:
        d.append((e.ki_ersatz_anbieter, e.ki_ersatz_modell, e.ki_ersatz_api_key, e.ki_ersatz_basis_url))
    return d


def eingerichtet(e: Einstellungen) -> bool:
    return bool(e.ki_anbieter)


async def _dienst_pruefen(name: str, modell: str, key: str, url: str, transport=None) -> None:
    """Antwortet der Dienst, stimmt der Key, gibt es das Modell? Fragt nur die Modell-Liste ab,
    das kostet nichts. Ob beim Anbieter noch Guthaben da ist, sieht man so nicht. Fehler: KIFehler."""
    a = anbieter_erzeugen(name, modell, key, url, transport)
    kopf: dict[str, str] = {}
    if name == "claude":
        pfad, kopf = f"{a.basis_url or 'https://api.anthropic.com'}/v1/models/{a.modell}", {"x-api-key": key, "anthropic-version": "2023-06-01"}
    elif name == "gemini":
        pfad, kopf = f"{a.basis_url or 'https://generativelanguage.googleapis.com/v1beta'}/models/{a.modell}", {"x-goog-api-key": key}
    elif name == "ollama":
        pfad = f"{a.basis_url or ANBIETER['ollama']['url']}/api/tags"
    else:
        pfad = f"{a.basis_url or ('https://api.openai.com/v1' if name == 'openai' else ANBIETER[name]['url'])}/models"
        kopf = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        async with httpx.AsyncClient(timeout=8, transport=transport) as c:
            r = await c.get(pfad, headers=kopf)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as f:
        raise KIFehler("Ollama antwortet nicht. Läuft Ollama?" if name == "ollama"
                       else "Der Dienst ist gerade nicht erreichbar.") from f
    if r.status_code == 401 or (name == "gemini" and r.status_code in (400, 403) and "api key" in r.text.lower()):
        raise KIFehler("Der API-Key ist ungültig.")
    if r.status_code == 404 and name in ("claude", "gemini"):
        raise KIFehler(f"Das Modell {a.modell} gibt es bei diesem Dienst nicht.")
    if r.status_code >= 500 or (name == "ollama" and r.status_code >= 400):
        raise KIFehler(f"Der Dienst meldet gerade eine Störung (Fehler {r.status_code}).")
    if name == "ollama":
        try:
            da = {m.get("name") for m in r.json().get("models") or []}
        except (ValueError, AttributeError) as f:
            raise KIFehler("Unter dieser Adresse antwortet kein Ollama.") from f
        moeglich = {a.modell, f"{a.modell}:latest"}
        if a.modell == OLLAMA_OHNE_DENKEN:  # siehe Ollama.anfragen: das alte „qwen3-vl“ geht dann auch
            moeglich |= {"qwen3-vl", "qwen3-vl:latest"}
        if not da & moeglich:
            raise KIFehler(f"Das Modell {a.modell} ist in Ollama noch nicht geladen.")
    # Andere Antworten (403, 404 bei eigenen Servern, 429): Der Dienst ist da, erlaubt nur diese Abfrage nicht


async def status(e: Einstellungen, transport=None) -> dict:
    """Stand für die KI-Lampe: „aus“ (nichts eingerichtet), „ok“ oder „fehler“ mit verständlicher Meldung.
    Klappt nur der Ersatz-Dienst, ist die KI trotzdem verbunden."""
    if not eingerichtet(e):
        return {"status": "aus", "dienst": "", "meldung": ""}

    async def einer(d: tuple) -> str:
        try:
            await _dienst_pruefen(*d, transport=transport)
            return ""
        except KIFehler as f:
            return str(f)

    dienste = _dienste(e)
    meldungen = await asyncio.gather(*(einer(d) for d in dienste))
    for nr, (d, meldung) in enumerate(zip(dienste, meldungen)):
        if not meldung:
            return {"status": "ok", "dienst": ANBIETER[d[0]]["name"], "ersatz": nr > 0, "meldung": meldungen[0] if nr else ""}
    erster = dienste[0][0]
    return {"status": "fehler", "dienst": ANBIETER.get(erster, {}).get("name", erster), "meldung": meldungen[0]}


async def json_anfrage(e: Einstellungen, system: str, prompt: str, schema: dict, dateien: list[Datei] | None = None,
                       pruefer=None, transport=None) -> dict:
    """Eine Frage an den eingestellten KI-Dienst mit JSON-Antwort nach Schema.
    pruefer(roh) → Liste von Problemen; bei Problemen wird nachgefragt (3×),
    danach der Ersatz-Dienst versucht – wie beim Rezept-Import."""
    letzte: list[str] = []
    for nr, (name, modell, key, url) in enumerate(_dienste(e)):
        try:
            anbieter = anbieter_erzeugen(name, modell, key, url, transport)
        except KIFehler as f:
            letzte.append(str(f))
            continue
        nachrichten = [prompt]
        for versuch in range(3):
            _melden_ki(name, anbieter.modell, versuch, nr, "wertet aus")
            try:
                text = await anbieter.anfragen(dateien or [], nachrichten, system=system, schema=schema)
            except KIFehler as f:
                letzte.append(str(f))
                break
            try:
                roh = json_lesen(text)
                probleme = pruefer(roh) if pruefer else []
            except (ValueError, json.JSONDecodeError) as f:
                probleme = [f"Die Antwort war kein gültiges JSON ({f})."]
            if not probleme:
                roh["_dienst"] = f"{ANBIETER[name]['name']} · {anbieter.modell}"
                return roh
            letzte = probleme
            nachrichten += [text, "Bitte korrigiere diese Probleme und antworte erneut vollständig:\n- " + "\n- ".join(probleme)]
    raise KIFehler("Die KI hat keine brauchbare Antwort geliefert: " + " ".join(letzte[-3:]))
