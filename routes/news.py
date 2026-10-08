import os
import re
import requests
import xml.etree.ElementTree as ET
from typing import Annotated

from fastapi import APIRouter, Depends
from dotenv import load_dotenv
from pydantic import BaseModel

from funcs.users import get_current_active_user
from models.users import User

load_dotenv()

News = APIRouter()

LIBRETRANSLATE_URL = os.getenv("LIBRETRANSLATE_URL", "http://market-libretranslate-c89d92-147-93-112-170.sslip.io")
CHUNK_SIZE = 40  # por si pones LT_BATCH_LIMIT en el servidor


class New(BaseModel):
    id: int
    ttl: str
    lnk: str
    publ: str
    updt: str
    summ: str
    catgy: list


def translate_batch(texts: list[str], source="en", target="es") -> list[str]:
    """Traduce una lista de textos con LibreTranslate. Si falla, devuelve los originales."""
    if not texts:
        return []

    result: list[str] = []
    for i in range(0, len(texts), CHUNK_SIZE):
        chunk = texts[i:i + CHUNK_SIZE]
        try:
            r = requests.post(
                f"{LIBRETRANSLATE_URL}/translate",
                json={"q": chunk, "source": source, "target": target, "format": "text"},
                timeout=60,
            )
            r.raise_for_status()
            result.extend(r.json()["translatedText"])
        except Exception as e:
            print(f"Error traduciendo: {e}")
            result.extend(chunk)  # fallback: dejar el texto en inglés
    return result


@News.get("/news", response_model=list[New])
def get_news(current_user: Annotated[User, Depends(get_current_active_user)]):
    response = requests.get("https://www.animenewsnetwork.com/news/atom.xml?ann-edition=w")
    root = ET.fromstring(response.text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}

    entries = []
    for entry in root.findall("atom:entry", ns)[:20]:
        id_ = entry.find("atom:id", ns).text
        id_clean = int(re.sub(r"https://www.animenewsnetwork.com/cms/.", "", id_))

        title = entry.find("atom:title", ns).text
        title_clean = re.sub(r"This Week in Anime - ", "", title)

        link = entry.find("atom:link", ns).attrib["href"]
        summary = entry.find("atom:summary", ns).text or ""
        published = entry.find("atom:published", ns).text
        updated = entry.find("atom:updated", ns).text
        category_terms = [c.attrib["term"] for c in entry.findall("atom:category", ns)]

        entries.append({
            "id": id_clean,
            "ttl": title_clean.replace('"', "").replace("'", ""),
            "lnk": link,
            "publ": published,
            "updt": updated,
            "summ": summary.replace('"', "").replace("'", ""),
            "catgy": category_terms,
        })

    # Aplanar todo en una sola lista: [ttl, summ, cat1, cat2, ...] por entrada
    flat: list[str] = []
    for e in entries:
        flat.append(e["ttl"])
        flat.append(e["summ"])
        flat.extend(e["catgy"])

    translated = translate_batch(flat)

    # Reconstruir en el mismo orden
    pos = 0
    for e in entries:
        e["ttl"] = translated[pos]
        e["summ"] = translated[pos + 1]
        n = len(e["catgy"])
        e["catgy"] = [c.strip().capitalize() for c in translated[pos + 2: pos + 2 + n]]
        pos += 2 + n

    return entries