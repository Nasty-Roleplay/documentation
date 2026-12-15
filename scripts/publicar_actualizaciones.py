#!/usr/bin/env python3
"""Publicar exclusivamente notas de despliegues confirmados; sin acceso al servidor."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "actualizaciones"
RECEIPTS = NOTES / ".discord"
HISTORY = ROOT / "CHANGELOG.md"
START = "<!-- NRP-DEPLOYMENTS:START -->"
END = "<!-- NRP-DEPLOYMENTS:END -->"
EMPTY = "Todavía no se han incorporado entradas históricas verificadas a este repositorio. Las actualizaciones del juego se añadirán cuando se disponga de los anuncios oficiales correspondientes, con su fecha y alcance confirmados."
HISTORY_URL = "https://github.com/Nasty-Roleplay/documentation/blob/main/CHANGELOG.md"
TAGS = {
    "incorporacion": "🟢 **[Incorporación]**",
    "correccion": "🔴 **[Corrección]**",
    "ajuste": "🟠 **[Ajuste]**",
    "optimizacion": "🔵 **[Optimización]**",
    "renovacion": "🟣 **[Renovación]**",
    "integracion": "🟡 **[Integración]**",
    "retirada": "⚪ **[Retirada]**",
}

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")

def fail(message):
    raise SystemExit(message)

def git(*args):
    subprocess.run(["git", *args], cwd=ROOT, check=True)

def commit(paths, message):
    git("add", "--", *(str(p.relative_to(ROOT)) for p in paths))
    git("commit", "-m", message)
    git("push", "origin", "HEAD:main")

def public_line(value, limit):
    return (isinstance(value, str) and 0 < len(value.strip()) <= limit
            and value == value.strip() and not any(ord(ch) < 32 or ord(ch) == 127 for ch in value)
            and START not in value and END not in value
            and not re.search(r"https?://(?:canary\.|ptb\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/", value, re.I))

def load_notes():
    out = []
    for path in sorted(NOTES.glob("*.json")):
        try:
            n = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(n, dict):
                raise ValueError()
            expected = {"id", "fecha", "titulo", "produccion_confirmada", "cambios"}
            if set(n) != expected or n["id"] != path.stem or not ID.fullmatch(n["id"]):
                raise ValueError()
            if n["produccion_confirmada"] is not True:
                raise ValueError()
            date = dt.date.fromisoformat(n["fecha"])
            if date.isoformat() != n["fecha"] or date > dt.datetime.now(dt.timezone.utc).date() + dt.timedelta(days=1):
                raise ValueError()
            if not public_line(n["titulo"], 120):
                raise ValueError()
            if not isinstance(n["cambios"], list) or not 1 <= len(n["cambios"]) <= 50:
                raise ValueError()
            for item in n["cambios"]:
                if (not isinstance(item, dict) or set(item) != {"tipo", "texto"}
                        or item["tipo"] not in TAGS or not public_line(item["texto"], 500)):
                    raise ValueError()
            if len(set((item["tipo"], item["texto"]) for item in n["cambios"])) != len(n["cambios"]):
                raise ValueError()
            # Validar límites del mensaje antes de modificar el historial.
            payload(n)
        except (ValueError, KeyError, TypeError):
            fail("Nota inválida: " + path.name + ". No se publica ninguna nota.")
        out.append(n)
    return sorted(out, key=lambda n: (n["fecha"], n["id"]), reverse=True)

def render_history(notes):
    blocks = []
    for n in notes:
        lines = ["### " + n["fecha"] + " — " + n["titulo"], "", "Referencia: " + n["id"]]
        lines += [""] + ["- " + line for line in change_lines(n)]
        blocks.append("\n".join(lines))
    return "\n\n---\n\n".join(blocks) or EMPTY

def update_history(notes, dry):
    original = HISTORY.read_text(encoding="utf-8")
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) > original.index(END):
        fail("No se encuentran los delimitadores de historial; no se sobrescribe.")
    before, remainder = original.split(START)
    _, after = remainder.split(END)
    updated = before + START + "\n\n" + render_history(notes) + "\n\n" + END + after
    if updated != original:
        if dry:
            print("Simulación: se actualizaría el historial.")
        else:
            HISTORY.write_text(updated, encoding="utf-8")
            commit([HISTORY], "Actualizar historial público de despliegues")
    else:
        print("Historial actualizado.")

def receipt(n):
    return RECEIPTS / (n["id"] + ".json")

def read_receipt(n):
    p = receipt(n)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if data.get("estado") not in {"enviando", "enviado"}:
            raise ValueError()
        if data["estado"] == "enviado" and not re.fullmatch(r"\d+", data.get("mensaje_id", "")):
            raise ValueError()
        return data
    except (ValueError, AttributeError, TypeError):
        fail("Recibo inválido: " + n["id"])

def save_receipt(n, state, message_id=None):
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    data = {"estado": state}
    if message_id:
        data["mensaje_id"] = message_id
    p = receipt(n)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    commit([p], "Registrar anuncio Discord: " + n["id"] + " (" + state + ")")

def change_lines(n):
    return [TAGS[item["tipo"]] + " " + item["texto"] for item in n["cambios"]]

def units(s):
    return len(s.encode("utf-16-le")) // 2

def payload(n):
    chunks = []
    current = ""
    for line in change_lines(n):
        candidate = current + "\n\n" + line if current else line
        if units(candidate) > 4000:
            chunks.append(current)
            current = line
        else:
            current = candidate
    if current:
        chunks.append(current)
    embeds = []
    for i, body in enumerate(chunks):
        embed = {
            "title": ("REGISTRO DE ACTUALIZACIONES — " + n["titulo"]) if i == 0 else "Continuación",
            "description": body,
            "color": 0xD4AF37,
        }
        if i == 0:
            embed["url"] = HISTORY_URL
        if i == len(chunks) - 1:
            embed["footer"] = {"text": "NASTY ROLEPLAY • " + n["fecha"] + " • " + n["id"]}
        embeds.append(embed)
    total = sum(units(e["title"]) + units(e["description"]) + units(e.get("footer", {}).get("text", "")) for e in embeds)
    if not embeds or len(embeds) > 10 or total > 5900:
        fail("Nota " + n["id"] + " demasiado extensa para un anuncio completo de Discord. Redactar más concisamente sin omitir cambios antes de publicar.")
    return {
        "username": "NASTY ROLEPLAY | Actualizaciones",
        "allowed_mentions": {"parse": []},
        "embeds": embeds
    }

def post_discord(data, webhook, reference):
    request = urllib.request.Request(
        webhook + "?wait=true",
        data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "NastyRoleplayUpdates/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.load(response)
        mid = result.get("id", "")
        if not isinstance(mid, str) or not re.fullmatch(r"\d+", mid):
            raise ValueError()
    except Exception:
        fail("Discord no confirmó la entrega de " + reference + ". Revisar el canal antes de reintentar.")
    return mid

def send(n, webhook):
    # Registrar el intento antes del envío para evitar duplicados ambiguos.
    save_receipt(n, "enviando")
    mid = post_discord(payload(n), webhook, n["id"])
    save_receipt(n, "enviado", mid)
    print("Anuncio confirmado: " + n["id"])

def webhook_url():
    webhook = os.environ.get("DISCORD_UPDATES_WEBHOOK", "").strip()
    if not re.fullmatch(r"https://discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[A-Za-z0-9._-]+", webhook):
        fail("Falta configurar un webhook de Discord válido en el secreto DISCORD_UPDATES_WEBHOOK.")
    return webhook

def test_discord():
    data = {
        "username": "NASTY ROLEPLAY | Actualizaciones",
        "allowed_mentions": {"parse": []},
        "embeds": [{
            "title": "PRUEBA TÉCNICA — No es una actualización",
            "description": "Comprobación de conexión del sistema de anuncios.\n\n" + "\n\n".join(TAGS.values()) + "\n\nNo se ha desplegado ningún cambio de juego.",
            "color": 0xD4AF37,
            "footer": {"text": "NASTY ROLEPLAY • Prueba de integración"}
        }]
    }
    post_discord(data, webhook_url(), "prueba técnica")
    print("Discord confirmó el mensaje de prueba. Historial intacto.")

def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--test-discord", action="store_true")
    args = parser.parse_args()
    if args.test_discord:
        test_discord()
        return
    notes = load_notes()
    update_history(notes, args.dry_run)
    pending = []
    for n in reversed(notes):
        state = read_receipt(n)
        if state is None:
            pending.append(n)
        elif state["estado"] == "enviando":
            fail("Entrega pendiente de conciliación: " + n["id"] + ". Revisar Discord antes de reintentar.")
    if not pending:
        print("No hay despliegues nuevos para anunciar.")
        return
    if args.dry_run:
        for n in pending:
            payload(n)
            print("Simulación de anuncio: " + n["id"])
        return
    webhook = webhook_url()
    for n in pending:
        send(n, webhook)

if __name__ == "__main__":
    main()
