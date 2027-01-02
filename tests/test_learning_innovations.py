"""
tests/test_learning_innovations.py — Automated contract, XSS, A11y & math checks
for VocabMaster Pro Phase 2 (4 Creative Learning Innovations).
"""
import os
import re
import unittest

from app.main import STATIC_DIR


class TestLearningInnovationsContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(STATIC_DIR, "index.html"), "r", encoding="utf-8") as f:
            cls.index_html = f.read()
        with open(os.path.join(STATIC_DIR, "app.js"), "r", encoding="utf-8") as f:
            cls.app_js = f.read()
        with open(os.path.join(STATIC_DIR, "js", "auth.js"), "r", encoding="utf-8") as f:
            cls.auth_js = f.read()
        with open(os.path.join(STATIC_DIR, "js", "learning-innovations.js"), "r", encoding="utf-8") as f:
            cls.innov_js = f.read()
        with open(os.path.join(STATIC_DIR, "css", "vertx-theme.css"), "r", encoding="utf-8") as f:
            cls.theme_css = f.read()

    def test_feature1_micro_sprint_dom_and_auth_isolation(self):
        for required_id in [
            'id="auth-micro-sprint"',
            'id="auth-gate-skeleton"',
            'id="welcome-micro-sprint"',
            'id="sprint-sync-banner"',
            'id="sprint-sync-confirm-btn"',
        ]:
            self.assertIn(required_id, self.index_html)

        self.assertIn('learning-innovations.js?v=20270102_p4" defer', self.index_html)
        self.assertIn("setAuthGateLoading", self.auth_js)
        self.assertIn("checkPendingSprintSync", self.app_js)
        self.assertIn("isAuthLocked()", self.innov_js)
        self.assertIn("aria-pressed=", self.innov_js)
        self.assertIn("IELTS Academic", self.innov_js)
        self.assertIn("Tech & AI", self.innov_js)
        self.assertIn("Business", self.innov_js)
        self.assertIn("vm.guestMicroSprint.v1", self.innov_js)
        self.assertIn("/api/words/batch", self.innov_js)

    def test_feature2_memory_decay_bento_and_rescue(self):
        for required_id in [
            'id="vertx-kpi-strip"',
            'id="memory-decay-list"',
            'id="btn-rescue-90s"',
            'id="bento-streak-grid"',
            'id="bento-cefr-bars"',
            'id="srs-rescue-banner"',
            'id="stat-due"',
            'id="stat-total"',
            'id="stat-learning"',
            'id="stat-mastered"',
        ]:
            self.assertIn(required_id, self.index_html)

        self.assertIn("Math.exp(-elapsedHours / stabilityHours)", self.innov_js)
        self.assertIn("scaleX(", self.innov_js)
        self.assertIn("consumeActiveRescueQueue", self.app_js)
        self.assertIn("grid-column: span 2", self.theme_css)

    def test_feature3_xray_hover_card_and_cloze(self):
        self.assertIn('id="xray-hover-card"', self.index_html)
        self.assertIn('role="dialog" aria-modal="false"', self.index_html)
        self.assertIn("Lưu thành thẻ Điền từ từ câu này", self.index_html)
        self.assertIn("min(68ch, 720px)", self.theme_css)
        self.assertIn("suppressNextFocus", self.innov_js)
        self.assertIn("max-height: 220px", self.theme_css)
        self.assertIn("140", self.innov_js)
        self.assertIn("closeXRayCard", self.app_js)

    def test_feature4_ghost_typing_and_nuance_spectrum(self):
        for required_id in [
            'id="btn-fc-recall-mode"',
            'id="fc-ghost-typing"',
            'id="fc-ghost-slots"',
            'id="fc-back-nuance"',
            'id="thesaurus-nuance-spectrum"',
        ]:
            self.assertIn(required_id, self.index_html)

        self.assertIn("e.isComposing", self.app_js)
        self.assertIn("e.isComposing", self.innov_js)
        self.assertIn("vm-micro-shake", self.theme_css)
        self.assertIn("prefers-reduced-motion: reduce", self.theme_css)
        self.assertIn('role="group" aria-label="Quang phổ sắc thái từ vựng"', self.innov_js)
        self.assertIn('aria-label="Nghe phát âm ${escapeHtml(it.word)}"', self.app_js)

    def test_xss_escaping_hygiene_in_learning_innovations(self):
        self.assertIn("window.escapeHtml", self.innov_js)
        # Ensure no raw inline onclick handlers with dynamic interpolation exist
        self.assertIsNone(re.search(r"onclick\s*=\s*['\"][^'\"]*\$\{", self.innov_js))
        # Verify key rendered fields are escaped
        for token in [
            "safeEscape(card.word)",
            "safeEscape(card.meaning_vi)",
            "safeEscape(card.example_sentence)",
            "safeEscape(word.word",
            "safeEscape(it.word)",
            "safeEscape(headword",
        ]:
            self.assertIn(token, self.innov_js)

    def test_compact_hud_and_bento_drawer_contract(self):
        for required_id in [
            'id="vm-compact-hud"',
            'id="btn-hud-rescue"',
            'id="hud-streak-chip"',
            'id="hud-vocab-chip"',
            'id="btn-toggle-bento-drawer"',
        ]:
            self.assertIn(required_id, self.index_html)

        self.assertIn('aria-expanded="false"', self.index_html)
        self.assertIn('aria-controls="vertx-kpi-strip"', self.index_html)
        self.assertIn('id="vertx-kpi-strip" class="vertx-kpi-grid hidden"', self.index_html)
        self.assertIn("vm.bentoDrawerOpen.v1", self.innov_js)
        self.assertIn("syncTabHudVisibility", self.app_js)
        self.assertIn("handleBentoDrawerKeydown", self.innov_js)

    def test_cache_bust_version_updated(self):
        self.assertIn("/static/css/tailwind.min.css?v=20270102_p4", self.index_html)
        self.assertIn("/static/css/vertx-theme.css?v=20270102_p6", self.index_html)
        self.assertIn("/static/js/auth.js?v=20270102_p4", self.index_html)
        self.assertIn("/static/app.js?v=20270102_p6", self.index_html)
