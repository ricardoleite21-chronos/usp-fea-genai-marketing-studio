import sqlite3
import struct
import tempfile
import unittest
import zlib
from dataclasses import replace
from pathlib import Path

from src.analytics import ab_test, aggregate, metrics, simulate, totals
from src.creative import render_card
from src.domain import Content, default_brief, evaluate
from src.generation import TemplateProvider, make_prompt, normalize_for_review
from src.repository import Repository


class DomainTests(unittest.TestCase):
    def setUp(self):
        self.brief = default_brief()
        self.content = TemplateProvider().generate(self.brief)

    def test_default_screen(self):
        self.assertEqual(
            evaluate(self.brief, self.content)["status"], "READY_FOR_REVIEW"
        )

    def test_invalid_channel(self):
        with self.assertRaises(ValueError):
            replace(self.brief, channel="Other")

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            replace(self.brief, budget_cents=-1)

    def test_empty_brief(self):
        with self.assertRaises(ValueError):
            replace(self.brief, product=" ")

    def test_pii_brief(self):
        with self.assertRaises(ValueError):
            replace(self.brief, audience="pessoa@example.com")

    def test_pii_content(self):
        c = replace(self.content, body=self.content.body + " 123.456.789-00")
        self.assertFalse(evaluate(self.brief, c)["rules"]["sem_dados_pessoais"])

    def test_claim_blocked(self):
        c = replace(self.content, body=self.content.body + " Emprego garantido.")
        self.assertEqual(evaluate(self.brief, c)["status"], "BLOCKED")

    def test_wrong_cta(self):
        c = replace(self.content, cta="Comprar agora")
        self.assertFalse(evaluate(self.brief, c)["rules"]["cta_coerente"])

    def test_normalization_preserves_raw(self):
        c = Content("Aprenda dados", "Pratique Python.", "Compre", "Imagem genérica.")
        repaired, changes = normalize_for_review(self.brief, c)
        self.assertEqual(len(changes), 3)
        self.assertEqual(repaired.cta, self.brief.cta)
        self.assertEqual(c.cta, "Compre")
        self.assertTrue(evaluate(self.brief, repaired)["rules"]["marca_presente"])

    def test_normalization_does_not_clear_claims(self):
        c = replace(self.content, body="Emprego garantido.", cta="Compre")
        repaired, _ = normalize_for_review(self.brief, c)
        self.assertEqual(evaluate(self.brief, repaired)["status"], "BLOCKED")

    def test_prompt_contains_brief(self):
        self.assertIn(self.brief.product, make_prompt(self.brief))


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Repository(Path(self.tmp.name) / "db.sqlite")
        self.b = default_brief()
        self.c = TemplateProvider().generate(self.b)

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, c=None):
        return self.repo.add(self.b, c or self.c, "template", "deterministic-v1")

    def test_persistence(self):
        i = self.add()
        self.assertEqual(self.repo.get(i)["content"]["headline"], self.c.headline)
        self.assertEqual(len(Repository(self.repo.path).list()), 1)

    def test_approval_audit(self):
        i = self.add()
        self.repo.review(i, "APPROVED", "Oferta e linguagem conferidas.")
        self.assertEqual(self.repo.get(i)["status"], "APPROVED")
        with sqlite3.connect(self.repo.path) as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0], 1
            )

    def test_block_cannot_approve(self):
        i = self.add(replace(self.c, body="Trilha Dados: emprego garantido."))
        with self.assertRaises(ValueError):
            self.repo.review(i, "APPROVED", "Tentativa.")

    def test_approval_after_rejection_forbidden(self):
        i = self.add()
        self.repo.review(i, "REJECTED", "Revisar.")
        with self.assertRaises(ValueError):
            self.repo.review(i, "APPROVED", "Tentativa.")

    def test_rationale_required(self):
        i = self.add()
        with self.assertRaises(ValueError):
            self.repo.review(i, "APPROVED", "")

    def test_png_gate(self):
        with self.assertRaises(ValueError):
            render_card(self.repo.get(self.add()))

    def test_png_approved(self):
        i = self.add()
        self.repo.review(i, "APPROVED", "Aprovação de teste.")
        image = render_card(self.repo.get(i))
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", image[16:24]), (1200, 675))
        # Verify PNG chunk integrity and decompression without Pillow.
        offset, compressed = 8, bytearray()
        while offset < len(image):
            size = struct.unpack(">I", image[offset : offset + 4])[0]
            kind = image[offset + 4 : offset + 8]
            chunk = image[offset + 8 : offset + 8 + size]
            crc = struct.unpack(">I", image[offset + 8 + size : offset + 12 + size])[0]
            self.assertEqual(zlib.crc32(kind + chunk), crc)
            if kind == b"IDAT":
                compressed.extend(chunk)
            offset += 12 + size
        self.assertGreater(len(zlib.decompress(compressed)), 1200 * 675)


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.rows = simulate()

    def test_reproducibility(self):
        self.assertEqual(self.rows, simulate())

    def test_count(self):
        self.assertEqual(len(self.rows), 180)

    def test_constraints(self):
        self.assertTrue(
            all(
                0 <= r["conversions"] <= r["leads"] <= r["clicks"] <= r["impressions"]
                for r in self.rows
            )
        )

    def test_mart_reconciliation(self):
        t = totals(self.rows)
        for mart in aggregate(self.rows).values():
            self.assertEqual(t, totals(mart))

    def test_sql_constraints(self):
        bad = self.rows[0] | {"conversions": 10_000}
        with self.assertRaises(sqlite3.IntegrityError):
            aggregate([bad])

    def test_zero_denominator(self):
        self.assertTrue(all(x is None for x in metrics(totals([])).values()))

    def test_ab_clear_effect(self):
        v = {r["variant"]: r for r in aggregate(self.rows)["variant_summary"]}
        a = ab_test(v["A"], v["B"])
        self.assertEqual(a["winner"], "B")
        self.assertLess(a["p_value"], 0.05)
        self.assertGreater(a["ci95_low"], 0)

    def test_ab_equal(self):
        a = ab_test(
            {"impressions": 1000, "conversions": 50},
            {"impressions": 1000, "conversions": 50},
        )
        self.assertEqual(a["p_value"], 1)
        self.assertIsNone(a["winner"])

    def test_ab_insufficient(self):
        self.assertEqual(
            ab_test(
                {"impressions": 0, "conversions": 0},
                {"impressions": 100, "conversions": 0},
            )["status"],
            "INSUFFICIENT_DATA",
        )

    def test_balanced_assignment(self):
        per = {}
        for r in self.rows:
            per.setdefault((r["day"], r["channel"]), {})[r["variant"]] = r[
                "impressions"
            ]
        self.assertTrue(all(x["A"] == x["B"] for x in per.values()))
