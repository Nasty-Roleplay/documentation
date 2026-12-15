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
        "id": "test-local", "fecha": "2025-01-01", "titulo": "Prueba ficticia",
        "produccion_confirmada": True,
        "cambios": [{"tipo": k, "texto": "Ejemplo de " + k} for k in p.TAGS],
    }

class PublicadorTests(unittest.TestCase):
    def test_format_and_order(self):
        n = note()
        result = p.payload(n)
        body = result["embeds"][0]["description"]
        history = p.render_history([n])
        self.assertEqual(result["allowed_mentions"], {"parse": []})
        self.assertEqual(result["embeds"][0]["color"], 0xD4AF37)
        self.assertEqual(body.split("\n\n"), p.change_lines(n))
        for line in p.change_lines(n):
            self.assertIn("- " + line, history)
        self.assertEqual(len(result["embeds"]), 1)

    def test_large_note_no_truncation(self):
        n = note()
        n["cambios"] = [{"tipo": "ajuste", "texto": str(i) + " " + "x" * 450} for i in range(10)]
        payload = p.payload(n)
        self.assertEqual(len(payload["embeds"]), 2)
        self.assertEqual("\n\n".join(e["description"] for e in payload["embeds"]).split("\n\n"), p.change_lines(n))
        n["cambios"] *= 3
        with self.assertRaises(SystemExit):
            p.payload(n)

    def test_validate_confirmed_only(self):
        with tempfile.TemporaryDirectory() as t, patch.object(p, "NOTES", Path(t)):
            n = note()
            path = Path(t) / "test-local.json"
            path.write_text(json.dumps(n), encoding="utf-8")
            self.assertEqual(p.load_notes(), [n])
            for bad in [{"produccion_confirmada": False}, {"cambios": [{"tipo": "otro", "texto": "texto"}]}, {"cambios": []}, {"id": "diferente"}]:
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
            self.assertIn("🟢 **[Incorporación]**", p.HISTORY.read_text(encoding="utf-8"))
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
            self.assertIn("PRUEBA TÉCNICA", post.call_args.args[0]["embeds"][0]["title"])

if __name__ == "__main__":
    unittest.main()
