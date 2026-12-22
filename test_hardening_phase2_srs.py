"""
Phase 2 Hardening TDD Suite: FSRS v5 Core Math & Unified SRS Database Scheduler.
Verifies:
1. FSRS forgetting curve uses fixed DECAY=-0.5, FACTOR=19/81 decoupled from w[8].
2. next_interval(S, r) is the exact inverse of R(t, S), so next_interval(S, 0.9) ≈ S.
3. Same-day short-term stability updates via S' = S * exp(w[17] * (G - 3 + w[18])) and 17-weight padding.
4. next_difficulty uses linear damping (10 - D)/9 and mean reversion toward D0(EASY).
5. due_date preserves timestamp offset from now (no 00:00:00 UTC midnight truncation).
6. calculate_sm2 caps ease_factor decrease on wrong answers (quality < 3) to at most -0.2.
7. update_srs_review uses FSRS as the sole scheduler for persisted interval & due_date while preserving SM-2 compat fields.
"""

from datetime import datetime, timedelta, timezone
import math
import pytest

import app.database as database
from app.srs import (
    CardState,
    FSRS_DEFAULT_WEIGHTS,
    FSRSEngine,
    FSRSRating,
    MAX_INTERVAL_DAYS,
    calculate_sm2,
    estimate_retrievability,
)


# ============================================================================
# 1. FSRS Forgetting Curve & w[8] Decoupling
# ============================================================================

class TestFSRSForgettingCurve:
    @pytest.mark.parametrize("stability", [0.5, 1.0, 3.1262, 10.0, 45.0, 120.0])
    def test_retrievability_at_stability_equals_90_percent(self, stability):
        engine = FSRSEngine()
        assert engine.retrievability(stability, stability) == pytest.approx(0.9, abs=1e-9)
        assert estimate_retrievability(stability, stability) == pytest.approx(0.9, abs=1e-9)

    @pytest.mark.parametrize("stability,elapsed", [
        (10.0, 0.0),
        (10.0, 5.0),
        (10.0, 10.0),
        (10.0, 25.0),
        (3.1262, 7.5),
    ])
    def test_retrievability_matches_fsrs45_power_curve_constants(self, stability, elapsed):
        decay = -0.5
        factor = 19.0 / 81.0
        expected = 1.0 if elapsed <= 0.0 else (1.0 + factor * (elapsed / stability)) ** decay

        engine = FSRSEngine()
        assert engine.retrievability(stability, elapsed) == pytest.approx(expected, rel=1e-9)
        assert estimate_retrievability(stability, elapsed) == pytest.approx(expected, rel=1e-9)

    def test_retrievability_and_interval_independent_of_w8(self):
        w_low = list(FSRS_DEFAULT_WEIGHTS)
        w_high = list(FSRS_DEFAULT_WEIGHTS)
        w_low[8] = 0.5
        w_high[8] = 3.5

        eng_low = FSRSEngine(weights=tuple(w_low))
        eng_high = FSRSEngine(weights=tuple(w_high))

        for s, t in [(5.0, 3.0), (10.0, 10.0), (20.0, 40.0)]:
            assert eng_low.retrievability(s, t) == pytest.approx(eng_high.retrievability(s, t), abs=1e-12)
            assert eng_low.next_interval(s, 0.85) == eng_high.next_interval(s, 0.85)

        # w[8] MUST still drive next_recall_stability via exp(w[8])
        s_low = eng_low.next_recall_stability(5.0, 10.0, 0.85, FSRSRating.GOOD)
        s_high = eng_high.next_recall_stability(5.0, 10.0, 0.85, FSRSRating.GOOD)
        assert s_high > s_low


# ============================================================================
# 2. FSRS next_interval Exact Inverse
# ============================================================================

class TestFSRSNextInterval:
    @pytest.mark.parametrize("stability", [1, 3, 10, 30, 120, 365])
    def test_next_interval_at_0_9_equals_stability(self, stability):
        engine = FSRSEngine()
        assert engine.next_interval(float(stability), 0.9) == stability

    @pytest.mark.parametrize("stability", [3.1262, 15.4722, 42.6])
    def test_next_interval_at_0_9_approximates_float_stability(self, stability):
        engine = FSRSEngine()
        ivl = engine.next_interval(stability, 0.9)
        assert ivl == round(stability)
        assert abs(ivl - stability) <= 0.5

    def test_next_interval_matches_closed_form_for_other_retentions(self):
        engine = FSRSEngine()
        decay = -0.5
        factor = 19.0 / 81.0
        for r in (0.80, 0.85, 0.90, 0.95):
            expected = round((20.0 / factor) * (r ** (1.0 / decay) - 1.0))
            assert engine.next_interval(20.0, r) == expected
        assert engine.next_interval(20.0, 0.80) > engine.next_interval(20.0, 0.90) > engine.next_interval(20.0, 0.95)
        assert engine.next_interval(10000.0, 0.90) == MAX_INTERVAL_DAYS


# ============================================================================
# 3. Same-Day Short-Term Stability (w[17], w[18]) & 17-Weight Compatibility
# ============================================================================

class TestFSRSSameDayShortTermStability:
    def test_default_weights_have_19_parameters_and_accept_17_weight_padding(self):
        assert len(FSRS_DEFAULT_WEIGHTS) == 19
        w17 = FSRS_DEFAULT_WEIGHTS[:17]
        eng = FSRSEngine(weights=w17)
        assert len(eng.w) == 19
        assert eng.w[17] == FSRS_DEFAULT_WEIGHTS[17]
        assert eng.w[18] == FSRS_DEFAULT_WEIGHTS[18]

    def test_same_day_good_review_changes_stability(self):
        engine = FSRSEngine()
        initial_s = 5.0
        out = engine.evaluate(
            rating=FSRSRating.GOOD,
            state=CardState.REVIEW,
            stability=initial_s,
            difficulty=5.0,
            elapsed_days=0.2,
            fuzz=False,
        )
        expected_s = initial_s * math.exp(engine.w[17] * (FSRSRating.GOOD.value - 3.0 + engine.w[18]))
        assert out.stability != initial_s
        assert out.stability == pytest.approx(expected_s, abs=1e-3)

    def test_same_day_easy_and_again_follow_short_term_formula(self):
        engine = FSRSEngine()
        initial_s = 10.0

        out_easy = engine.evaluate(
            rating=FSRSRating.EASY,
            state=CardState.REVIEW,
            stability=initial_s,
            difficulty=5.0,
            elapsed_days=0.0,
            fuzz=False,
        )
        expected_easy = initial_s * math.exp(engine.w[17] * (FSRSRating.EASY.value - 3.0 + engine.w[18]))
        assert out_easy.stability == pytest.approx(expected_easy, abs=1e-3)
        assert out_easy.stability > initial_s

        out_again = engine.evaluate(
            rating=FSRSRating.AGAIN,
            state=CardState.REVIEW,
            stability=initial_s,
            difficulty=5.0,
            elapsed_days=0.0,
            lapses=0,
            fuzz=False,
        )
        expected_again = initial_s * math.exp(engine.w[17] * (FSRSRating.AGAIN.value - 3.0 + engine.w[18]))
        assert out_again.stability == pytest.approx(expected_again, abs=1e-3)
        assert out_again.stability < initial_s
        assert out_again.interval == 1
        assert out_again.lapses == 1
        assert out_again.state == CardState.RELEARNING


# ============================================================================
# 4. FSRS next_difficulty Linear Damping & Reversion Toward D0(EASY)
# ============================================================================

class TestFSRSNextDifficulty:
    def test_next_difficulty_reverts_toward_d0_easy_not_d0_good(self):
        engine = FSRSEngine()
        d0_easy = engine.init_difficulty(FSRSRating.EASY)
        d0_good = engine.init_difficulty(FSRSRating.GOOD)
        assert d0_easy < 5.0 < d0_good

        # On GOOD (grade=3), delta_d == 0 so d_damped == current_d.
        # Mean reversion toward D0(EASY) MUST pull d=5.0 downward (< 5.0), not upward toward D0(GOOD).
        d_next = engine.next_difficulty(5.0, FSRSRating.GOOD)
        expected = engine.w[7] * d0_easy + (1.0 - engine.w[7]) * 5.0
        assert d_next == pytest.approx(expected, abs=1e-9)
        assert d_next < 5.0

    @pytest.mark.parametrize("current_d,rating", [
        (3.0, FSRSRating.AGAIN),
        (8.5, FSRSRating.AGAIN),
        (10.0, FSRSRating.AGAIN),
        (6.0, FSRSRating.HARD),
        (6.0, FSRSRating.EASY),
        (1.0, FSRSRating.EASY),
    ])
    def test_next_difficulty_applies_linear_damping_and_clamping(self, current_d, rating):
        engine = FSRSEngine()
        d0_easy = engine.init_difficulty(FSRSRating.EASY)
        delta_d = -engine.w[6] * (float(rating.value) - 3.0)
        d_damped = current_d + delta_d * (10.0 - current_d) / 9.0
        expected = max(1.0, min(10.0, engine.w[7] * d0_easy + (1.0 - engine.w[7]) * d_damped))

        assert engine.next_difficulty(current_d, rating) == pytest.approx(expected, abs=1e-9)

    def test_linear_damping_shrinks_step_near_upper_bound(self):
        engine = FSRSEngine()
        inc_mid = engine.next_difficulty(4.0, FSRSRating.AGAIN) - 4.0
        inc_high = engine.next_difficulty(9.0, FSRSRating.AGAIN) - 9.0
        assert inc_high < inc_mid


# ============================================================================
# 5. Timestamp Preservation (No 00:00:00 UTC Truncation) & SM-2 EF Cap
# ============================================================================

class TestDueDateAndSM2Hardening:
    def test_fsrs_due_date_preserves_timestamp_offset_from_now(self):
        engine = FSRSEngine()
        before = datetime.now(timezone.utc)
        out = engine.evaluate(
            rating=FSRSRating.EASY,
            state=CardState.NEW,
            stability=0.0,
            difficulty=5.0,
            elapsed_days=0.0,
            fuzz=False,
        )
        after = datetime.now(timezone.utc)
        due_dt = datetime.fromisoformat(out.due_date)
        assert due_dt.tzinfo is not None
        expected_min = before + timedelta(days=out.interval)
        expected_max = after + timedelta(days=out.interval)
        assert expected_min <= due_dt <= expected_max

    def test_sm2_due_date_preserves_timestamp_offset_from_now(self):
        before = datetime.now(timezone.utc)
        res = calculate_sm2(quality=4, repetitions=0, ease_factor=2.5, interval=1)
        after = datetime.now(timezone.utc)
        due_dt = datetime.fromisoformat(res["due_date"])
        assert due_dt.tzinfo is not None
        expected_min = before + timedelta(days=res["interval"])
        expected_max = after + timedelta(days=res["interval"])
        assert expected_min <= due_dt <= expected_max

    @pytest.mark.parametrize("wrong_q", [0, 1, 2])
    def test_sm2_wrong_answer_caps_ease_factor_drop_at_0_2(self, wrong_q):
        res = calculate_sm2(quality=wrong_q, repetitions=3, ease_factor=2.5, interval=15)
        assert res["repetitions"] == 0
        assert res["interval"] == 1
        assert res["ease_factor"] == pytest.approx(2.3, abs=1e-9)

    def test_sm2_wrong_answer_still_floors_at_1_3(self):
        res = calculate_sm2(quality=0, repetitions=1, ease_factor=1.4, interval=1)
        assert res["ease_factor"] == 1.3


# ============================================================================
# 6. Unified FSRS Scheduling in app/database.py::update_srs_review
# ============================================================================

class TestUnifiedDatabaseSRSScheduling:
    def test_update_srs_review_persists_fsrs_interval_and_due_date_on_easy(self, tmp_path, monkeypatch):
        db_file = str(tmp_path / "srs_unified_easy.db")
        monkeypatch.setattr(database, "DB_PATH", db_file)
        database.init_db()

        saved = database.save_words(None, [{
            "word": "ephemeral",
            "pos": "adj",
            "meaning_vi": "phù du, ngắn ngủi",
        }])
        word_id = saved[0]["id"]

        # Quality 5 (EASY) on NEW card: SM-2 would produce interval=1, FSRS produces next_interval(S0(EASY))≈15.
        expected_fsrs_ivl = FSRSEngine().next_interval(FSRS_DEFAULT_WEIGHTS[3], 0.9)
        assert expected_fsrs_ivl > 1

        before = datetime.now(timezone.utc)
        updated = database.update_srs_review(word_id, quality=5, mode="flashcard")
        after = datetime.now(timezone.utc)

        assert updated["interval"] == expected_fsrs_ivl
        assert updated["fsrs_interval"] == expected_fsrs_ivl
        assert updated["repetitions"] == 1
        assert updated["ease_factor"] == 2.6
        assert updated["status"] == "learning"

        due_dt = datetime.fromisoformat(updated["due_date"])
        assert before + timedelta(days=expected_fsrs_ivl) <= due_dt <= after + timedelta(days=expected_fsrs_ivl)

        # Verify persisted directly in words table
        persisted = database.get_all_words()[0]
        assert persisted["interval"] == expected_fsrs_ivl
        assert persisted["due_date"] == updated["due_date"]

    def test_update_srs_review_second_same_day_good_uses_fsrs_not_sm2_6(self, tmp_path, monkeypatch):
        db_file = str(tmp_path / "srs_unified_sameday.db")
        monkeypatch.setattr(database, "DB_PATH", db_file)
        database.init_db()

        word_id = database.save_words(None, [{
            "word": "ubiquitous",
            "pos": "adj",
            "meaning_vi": "có mặt khắp nơi",
        }])[0]["id"]

        r1 = database.update_srs_review(word_id, quality=4, mode="flashcard")
        assert r1["interval"] == 1
        assert r1["repetitions"] == 1

        # Second review same day: SM-2 would set interval=6; FSRS uses short-term stability S'≈4.40 -> interval=4.
        r2 = database.update_srs_review(word_id, quality=4, mode="flashcard")
        eng = FSRSEngine()
        expected_s2 = r1["stability"] * math.exp(eng.w[17] * (FSRSRating.GOOD.value - 3.0 + eng.w[18]))
        expected_ivl2 = eng.next_interval(expected_s2, 0.9)

        assert r2["interval"] == expected_ivl2
        assert r2["interval"] == r2["fsrs_interval"]
        assert r2["repetitions"] == 2
        assert r2["stability"] == pytest.approx(expected_s2, abs=1e-3)

        # Master after 5 consecutive good/easy reviews, then relapse on quality=0
        database.update_srs_review(word_id, quality=4, mode="flashcard")
        database.update_srs_review(word_id, quality=4, mode="flashcard")
        r5 = database.update_srs_review(word_id, quality=5, mode="flashcard")
        assert r5["status"] == "mastered"
        assert r5["repetitions"] == 5

        ef_before_relapse = r5["ease_factor"]
        relapse = database.update_srs_review(word_id, quality=0, mode="flashcard")
        assert relapse["status"] == "learning"
        assert relapse["repetitions"] == 0
        assert relapse["interval"] == 1
        assert relapse["lapses"] == 1
        assert relapse["ease_factor"] == pytest.approx(max(1.3, round(ef_before_relapse - 0.2, 2)), abs=1e-9)
