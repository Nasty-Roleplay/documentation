import datetime
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("publicador", Path(__file__).resolve().parents[1] / "scripts" / "publicar_actualizaciones.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

def note():
    return {
        "id": "test-local", "fecha": "2026-12-15", "titulo": "Prueba ficticia", "version": "1.1.0",
        "produccion_confirmada": True,
        "cambios": [{"tipo": k, "texto": "Ejemplo de " + k} for k in p.TAGS],
    }

class PublicadorTests(unittest.TestCase):
    def test_format_and_order(self):
        n = note()
        n["cambios"].reverse()
        result = p.payload(n)
        embed = result["embeds"][0]
        expected = (
            "*Actualización | 15.12.2026 | V1.1.0*\n\n\n"
            "🟢 **INCORPORACIONES**\n› Ejemplo de incorporacion\n\n\n"
            "🔴 **CORRECCIONES**\n› Ejemplo de correccion\n\n\n"
            "🟡 **AJUSTES**\n› Ejemplo de ajuste\n\n\n"
            "🔵 **OPTIMIZACIONES**\n› Ejemplo de optimizacion"
        )
        self.assertEqual(embed["description"], expected)
        self.assertEqual(embed["title"], "NASTY ROLEPLAY — Registro de cambios")
        self.assertEqual(embed["color"], 0xF5E6A3)
        self.assertEqual(embed["footer"]["text"], "NASTY ROLEPLAY · Equipo de Desarrollo")
        self.assertEqual(result["allowed_mentions"], {"parse": []})
        self.assertNotIn("content", result)
        history = p.render_history([n])
        self.assertEqual(history, "### " + embed["title"] + "\n\n" + expected.replace("**\n›", "**  \n›") + "\n\n\n*" + embed["footer"]["text"] + "*")

    def test_empty_sections_omitted_and_order_preserved(self):
        n = note()
        n["cambios"] = [{"tipo": "ajuste", "texto": "Primero"}, {"tipo": "ajuste", "texto": "Segundo"}]
        body = p.payload(n)["embeds"][0]["description"]
        self.assertIn("🟡 **AJUSTES**\n› Primero\n› Segundo", body)
        self.assertNotIn("INCORPORACIONES", body)
        self.assertNotIn("CORRECCIONES", body)

    def test_large_note_no_truncation(self):
        n = note()
        n["cambios"] = [{"tipo": "ajuste", "texto": str(i) + " " + "x" * 450} for i in range(8)]
        self.assertEqual(p.payload(n)["embeds"][0]["description"].count("x" * 450), 8)
        n["cambios"] += [{"tipo": "ajuste", "texto": "extra " + "x" * 490}]
        with self.assertRaises(SystemExit):
            p.payload(n)

    def test_decimal_version_sequence(self):
        self.assertEqual(p.next_version("1.0.9"), "1.1.0")
        self.assertEqual(p.next_version("1.1.0"), "1.1.1")
        self.assertEqual(p.next_version("1.1.9"), "1.2.0")
        self.assertEqual(p.next_version("1.9.9"), "2.0.0")
        first = note()
        second = dict(first, id="test-second", version="1.1.1")
        self.assertEqual(p.validate_sequence([second, first]), [second, first])
        for bad in [dict(second, version="1.1.0"), dict(second, version="1.1.2"), dict(second, fecha="2026-12-14")]:
            with self.assertRaises(SystemExit):
                p.validate_sequence([first, bad])
        for invalid in ["V1.1.0", "1.0.10", "01.1.0", "1.1", None]:
            with self.assertRaises(ValueError):
                p.next_version(invalid)

    def test_validate_confirmed_only(self):
        with tempfile.TemporaryDirectory() as t, patch.object(p, "NOTES", Path(t)):
            n = note()
            path = Path(t) / "test-local.json"
            path.write_text(json.dumps(n), encoding="utf-8")
            self.assertEqual(p.load_notes(), [n])
            for bad in [{"produccion_confirmada": False}, {"version": "1.0.9"}, {"version": "1.1.2"}, {"cambios": [{"tipo": "otro", "texto": "texto"}]}, {"cambios": []}, {"id": "diferente"}]:
                path.write_text(json.dumps(dict(n, **bad)), encoding="utf-8")
                with self.assertRaises(SystemExit):
                    p.load_notes()

    def test_history_dry_run_and_preservation(self):
        with tempfile.TemporaryDirectory() as t, patch.object(p, "HISTORY", Path(t) / "CHANGELOG.md"), patch.object(p, "commit") as commit:
            old = "Cabecera\n" + p.START + "\n\n" + p.EMPTY + "\n\n" + p.END + "\nHistoria anterior\n"
            p.HISTORY.write_text(old, encoding="utf-8")
            p.update_history([note()], True)
            self.assertEqual(p.HISTORY.read_text(encoding="utf-8"), old)
            commit.assert_not_called()
            p.update_history([note()], False)
            self.assertIn("Historia anterior", p.HISTORY.read_text(encoding="utf-8"))
            self.assertIn("🟢 **INCORPORACIONES**", p.HISTORY.read_text(encoding="utf-8"))
            p.update_history([note()], False)
            commit.assert_called_once()

    def test_send_receipts_and_isolated_probe(self):
        with patch.object(p, "save_receipt") as save, patch.object(p, "post_discord", return_value="123") as post:
            n = note()
            p.send(n, "https://discord.com/api/webhooks/1/test")
            self.assertEqual(save.call_args_list[0].args, (n, "enviando"))
            self.assertEqual(save.call_args_list[1].args, (n, "enviado", "123"))
            save.reset_mock()
            post.side_effect = SystemExit("ambiguous")
            with self.assertRaises(SystemExit):
                p.send(n, "https://discord.com/api/webhooks/1/test")
            save.assert_called_once_with(n, "enviando")
            save.reset_mock()
            post.side_effect = None
            with patch.object(p, "webhook_url", return_value="mock"):
                p.test_discord()
            save.assert_not_called()
            self.assertIn("PRUEBA TÉCNICA (sin despliegue)", post.call_args.args[0]["embeds"][0]["description"])

if __name__ == "__main__":
    unittest.main()
