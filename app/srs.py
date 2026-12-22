"""
VocabMaster Pro - Spaced Repetition System (SRS) Core Engine.
Combines classical SuperMemo-2 (SM-2) backward-compatible helpers with the
Free Spaced Repetition Scheduler (FSRS-4.5 / FSRS-5, open-spaced-repetition specification).

Formula references (open-spaced-repetition FSRS-4.5 / FSRS-5):
- Power forgetting curve: R(t, S) = (1 + FACTOR * t / S) ** DECAY,
  with DECAY = -0.5 and FACTOR = 19 / 81 (so R(S, S) = 0.90).
- Interval inverse: I(S, r) = (S / FACTOR) * (r ** (1 / DECAY) - 1).
- Difficulty update (FSRS-5): linear damping delta_d * (10 - D) / 9 with mean
  reversion toward D0(EASY).
- Short-term same-day stability (FSRS-5): S' = S * exp(w[17] * (G - 3 + w[18])).
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import IntEnum
import math
import random
from typing import Any, Dict, List, Optional, Tuple, Union

# Global SRS Constants
MAX_INTERVAL_DAYS: int = 365
MAX_STABILITY_DAYS: float = 36500.0
MIN_EASE_FACTOR: float = 1.3
MAX_EASE_FACTOR: float = 3.0
DEFAULT_EASE_FACTOR: float = 2.5
DEFAULT_TARGET_RETENTION: float = 0.90
LEECH_LAPSE_THRESHOLD: int = 8

# FSRS-4.5 / FSRS-5 Power Forgetting Curve Constants (open-spaced-repetition spec)
# R(t, S) = (1 + FSRS_FACTOR * t / S) ** FSRS_DECAY  =>  R(S, S) = (100/81)^(-0.5) = 0.9
FSRS_DECAY: float = -0.5
FSRS_FACTOR: float = 19.0 / 81.0

# FSRS v5 Standard 19 Parameters (w0..w16 retained + FSRS-5 w17..w18 short-term stability)
FSRS_DEFAULT_WEIGHTS: Tuple[float, ...] = (
    0.4072,  # w0: S0(Again)
    1.1827,  # w1: S0(Hard)
    3.1262,  # w2: S0(Good)
    15.4722, # w3: S0(Easy)
    7.4926,  # w4: D0 baseline
    0.5750,  # w5: D0 scale
    1.4641,  # w6: D delta step
    0.0402,  # w7: Mean reversion speed
    1.6298,  # w8: Recall stability growth factor (used ONLY in exp(w[8]))
    0.1444,  # w9: S power factor
    1.0146,  # w10: Retrievability bonus scale
    2.1126,  # w11: S forget base
    0.0844,  # w12: S forget D exponent
    0.3232,  # w13: S forget S exponent
    1.2618,  # w14: S forget R scale
    0.2144,  # w15: Hard penalty bonus (< 1)
    2.8487,  # w16: Easy bonus (> 1)
    0.51655, # w17: Same-day short-term stability scale (FSRS-5)
    0.6621   # w18: Same-day short-term stability offset (FSRS-5)
)


class SM2Quality(IntEnum):
    BLACKOUT = 0        # Hoàn toàn không nhớ
    WRONG_FAMILIAR = 1  # Sai, nhưng nhìn đáp án thấy quen
    WRONG_PARTIAL = 2   # Sai, nhưng nhớ mang máng
    HARD = 3            # Đúng nhưng rất khó khăn
    GOOD = 4            # Đúng sau chút do dự (chuẩn)
    EASY = 5            # Nhớ hoàn hảo, phản xạ ngay


class FSRSRating(IntEnum):
    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4


class CardState(IntEnum):
    NEW = 0
    LEARNING = 1
    REVIEW = 2
    RELEARNING = 3


def estimate_retrievability(
    stability: float,
    elapsed_days: float,
    decay: float = FSRS_DECAY,
    factor: float = FSRS_FACTOR,
) -> float:
    """
    Tính toán xác suất gợi nhớ R(t, S) theo FSRS-4.5 / FSRS-5 Power Forgetting Curve
    (open-spaced-repetition specification):
      R(t, S) = (1 + FACTOR * t / S) ** DECAY
    với DECAY = -0.5 và FACTOR = 19 / 81, đảm bảo R(S, S) = 0.90 và độc lập với w[8].
    """
    try:
        s_val = float(stability)
        t_val = float(elapsed_days)
        d_val = float(decay)
        f_val = float(factor)
    except (TypeError, ValueError):
        return 0.0

    if math.isnan(s_val) or math.isinf(s_val) or s_val <= 0.0:
        return 0.0
    if math.isnan(d_val) or math.isinf(d_val) or d_val >= 0.0:
        return 0.0
    if math.isnan(f_val) or math.isinf(f_val) or f_val <= 0.0:
        return 0.0
    if math.isnan(t_val) or t_val <= 0.0:
        return 1.0
    if math.isinf(t_val):
        return 0.0

    r = math.pow(1.0 + f_val * (t_val / s_val), d_val)
    return max(0.0, min(1.0, float(r)))


def calculate_fuzz(interval: int, fuzz_ratio: float = 0.05) -> int:
    """
    Áp dụng Fuzz factor ngẫu nhiên để phân tán đều lịch ôn tập, tránh nghẽn tải.
    """
    if interval < 3:
        return interval
    fuzz_range = max(1, round(interval * fuzz_ratio))
    min_ivl = max(2, interval - fuzz_range)
    max_ivl = min(MAX_INTERVAL_DAYS, interval + fuzz_range)
    return random.randint(min_ivl, max_ivl)


def detect_leech(lapses: int, threshold: int = LEECH_LAPSE_THRESHOLD) -> bool:
    """Kiểm tra xem thẻ có phải là Leech (từ khó mạn tính) hay không."""
    return lapses >= threshold


def prevent_ease_hell(
    ease_factor: float,
    quality: int,
    repetitions: int,
    consecutive_correct: int = 0
) -> Tuple[float, bool]:
    """
    Cơ chế chống bẫy khó Ease Hell:
    Khi thẻ bị giảm EF xuống sát ngưỡng tối thiểu (<= 1.45), nhưng người dùng
    đã liên tục trả lời đúng (quality >= 4 và repetitions >= 2), hệ thống cấp
    một lượng phục hồi nhẹ (+0.05) để giúp thẻ dần thoát khỏi Ease Hell.
    """
    ease_hell_prevented = False
    new_ef = ease_factor

    if quality >= 4 and ease_factor <= 1.45 and repetitions >= 2:
        new_ef = min(MAX_EASE_FACTOR, ease_factor + 0.05)
        ease_hell_prevented = True

    return new_ef, ease_hell_prevented


def calculate_sm2(
    quality: Union[int, float, str],
    repetitions: Union[int, float, str],
    ease_factor: Union[int, float, str],
    interval: Union[int, float, str],
    elapsed_days: Optional[float] = None,
    apply_fuzz: bool = False
) -> Dict[str, Any]:
    """
    Nâng cấp thuật toán SuperMemo-2 (SM-2) kết hợp hệ số ổn định trí nhớ FSRS.
    100% tương thích ngược với các bài kiểm thử và cơ sở dữ liệu hiện hữu.

    Tham số:
      quality: Đánh giá nhớ từ (0 - 5)
        0: Hoàn toàn không nhớ (Blackout)
        1: Sai, nhưng nhìn đáp án thấy quen
        2: Sai, nhưng nhớ mang máng
        3: Đúng nhưng rất khó khăn (Hard)
        4: Đúng sau chút do dự (Good)
        5: Nhớ hoàn hảo, phản xạ ngay (Easy)
      repetitions: Số lần liên tiếp trả lời đúng
      ease_factor: Hệ số dễ nhớ (mặc định 2.5, min 1.3, max 3.0)
      interval: Khoảng cách ngày của lần ôn trước
      elapsed_days: (Tùy chọn) Số ngày thực tế đã trôi qua kể từ lần ôn trước
      apply_fuzz: (Tùy chọn) Có áp dụng làm mờ ngày tránh dồn lịch hay không

    Trả về:
      dict chứa (interval, repetitions, ease_factor, due_date, stability, retrievability, difficulty, ease_hell_prevented)
    """
    # 1. Chuẩn hóa & bảo vệ kiểu dữ liệu đầu vào (Edge-case defensive parsing)
    try:
        q_val = float(quality)
        if math.isnan(q_val) or math.isinf(q_val):
            quality_int = 0
        else:
            quality_int = max(0, min(5, int(round(q_val))))
    except (ValueError, TypeError):
        quality_int = 0

    try:
        rep_val = float(repetitions or 0)
        repetitions_int = max(0, int(rep_val)) if not (math.isnan(rep_val) or math.isinf(rep_val)) else 0
    except (ValueError, TypeError):
        repetitions_int = 0

    try:
        ef_val = float(ease_factor if ease_factor is not None else DEFAULT_EASE_FACTOR)
        if math.isnan(ef_val) or math.isinf(ef_val) or ef_val <= 0:
            ef_float = DEFAULT_EASE_FACTOR
        else:
            ef_float = ef_val
    except (ValueError, TypeError):
        ef_float = DEFAULT_EASE_FACTOR

    try:
        ivl_val = float(interval if interval is not None else 1)
        interval_int = max(1, int(ivl_val)) if not (math.isnan(ivl_val) or math.isinf(ivl_val)) else 1
    except (ValueError, TypeError):
        interval_int = 1

    # 2. Tính toán Repetitions và Interval theo luật chuẩn SM-2
    if quality_int >= 3:
        if repetitions_int == 0:
            new_interval = 1
        elif repetitions_int == 1:
            new_interval = 6
        else:
            new_interval = max(1, int(round(interval_int * ef_float)))
        new_repetitions = repetitions_int + 1
    else:
        new_repetitions = 0
        new_interval = 1

    # Áp dụng Fuzz nếu được yêu cầu (và chỉ khi interval >= 3)
    if apply_fuzz and new_interval >= 3:
        new_interval = calculate_fuzz(new_interval)

    # Chặn trần tối đa cho khoảng cách ngày ôn tập
    new_interval = min(MAX_INTERVAL_DAYS, max(1, new_interval))

    # 3. Tính toán Ease Factor mới theo phương trình SM-2 (giới hạn mức giảm tối đa -0.2 khi trả lời sai)
    delta_ef = 0.1 - (5 - quality_int) * (0.08 + (5 - quality_int) * 0.02)
    if quality_int < 3:
        delta_ef = max(-0.2, delta_ef)
    raw_new_ef = ef_float + delta_ef

    # 4. Cơ chế chống bẫy khó Ease Hell
    recovered_ef, ease_hell_prevented = prevent_ease_hell(
        raw_new_ef, quality_int, repetitions_int
    )

    # Đóng khung giá trị trong ngưỡng chuẩn an toàn [1.3, 3.0]
    final_ease_factor = max(MIN_EASE_FACTOR, min(MAX_EASE_FACTOR, recovered_ef))

    # 5. Tích hợp các chỉ số FSRS DSR hiện đại
    # Ước lượng Stability (S) tương quan với interval và ease factor
    stability = float(new_interval) * (1.0 + (final_ease_factor - MIN_EASE_FACTOR) / 3.4)
    if quality_int < 3:
        stability = max(0.4, stability * 0.5)

    # Tính Retrievability hiện tại
    if elapsed_days is not None:
        try:
            e_val = float(elapsed_days)
            days_elapsed = 0.0 if (math.isnan(e_val) or math.isinf(e_val) or e_val < 0.0) else e_val
        except (ValueError, TypeError):
            days_elapsed = float(interval_int)
    else:
        days_elapsed = float(interval_int)
    current_retrievability = estimate_retrievability(stability, days_elapsed)

    # Quy đổi Difficulty theo thang [1.0, 10.0] từ Ease Factor (EF càng thấp -> D càng cao)
    normalized_difficulty = max(1.0, min(10.0, 11.0 - (final_ease_factor - 1.3) * (9.0 / 1.7)))

    # 6. Tính ngày đến hạn ôn tập: giữ nguyên mốc thời gian thực (now + interval ngày)
    now_utc = datetime.now(timezone.utc)
    due_date = now_utc + timedelta(days=new_interval)

    return {
        "interval": new_interval,
        "repetitions": new_repetitions,
        "ease_factor": round(final_ease_factor, 2),
        "due_date": due_date.isoformat(),
        # FSRS Extension Attributes
        "stability": round(stability, 2),
        "retrievability": round(current_retrievability, 4),
        "difficulty": round(normalized_difficulty, 2),
        "ease_hell_prevented": ease_hell_prevented
    }


# ============================================================================
# FSRS v5 Cognitive Engine Implementation
# ============================================================================

@dataclass
class FSRSReviewOutput:
    interval: int
    stability: float
    difficulty: float
    retrievability: float
    due_date: str
    state: CardState
    is_leech: bool
    lapses: int = 0


class FSRSEngine:
    """
    Động cơ tính toán độc lập chuẩn FSRS-4.5 / FSRS-5 DSR (Difficulty, Stability, Retrievability)
    theo đặc tả open-spaced-repetition.
    """

    DECAY: float = FSRS_DECAY
    FACTOR: float = FSRS_FACTOR

    def __init__(self, weights: Optional[Tuple[float, ...]] = None):
        if weights is None:
            self.w = FSRS_DEFAULT_WEIGHTS
        else:
            w_tuple = tuple(weights)
            if len(w_tuple) == 17:
                self.w = w_tuple + FSRS_DEFAULT_WEIGHTS[17:19]
            elif len(w_tuple) >= 19:
                self.w = w_tuple
            else:
                raise ValueError(f"Expected 17 or 19 FSRS weights, got {len(w_tuple)}")
        self.decay = self.DECAY
        self.factor = self.FACTOR

    @staticmethod
    def _safe_float(value: Any, default: float) -> float:
        try:
            val = float(value)
            if math.isnan(val) or math.isinf(val):
                return default
            return val
        except (TypeError, ValueError):
            return default

    def retrievability(self, stability: float, elapsed_days: float) -> float:
        """
        Xác suất nhớ tại thời điểm t ngày theo FSRS-4.5 / FSRS-5:
          R(t, S) = (1 + FACTOR * t / S) ** DECAY
        với DECAY = -0.5, FACTOR = 19/81 (độc lập với w[8]).
        """
        s_val = self._safe_float(stability, 0.0)
        t_val = self._safe_float(elapsed_days, 0.0)
        if s_val <= 0.0:
            return 0.0
        if t_val <= 0.0:
            return 1.0
        r = math.pow(1.0 + self.factor * (t_val / s_val), self.decay)
        return max(0.0, min(1.0, float(r)))

    def next_interval(self, stability: float, target_retention: float = DEFAULT_TARGET_RETENTION) -> int:
        """
        Tính chu kỳ ngày ôn kế tiếp bằng nghiệm đảo của R(I, S) = r (FSRS-4.5 / FSRS-5):
          I = (S / FACTOR) * (r ** (1 / DECAY) - 1)
        Tại r = 0.9, I = S (làm tròn và kẹp trong [1, MAX_INTERVAL_DAYS]).
        """
        s_val = self._safe_float(stability, 0.0)
        if s_val <= 0.0:
            return 1
        tr = max(0.50, min(0.99, self._safe_float(target_retention, DEFAULT_TARGET_RETENTION)))
        ivl = (s_val / self.factor) * (math.pow(tr, 1.0 / self.decay) - 1.0)
        return max(1, min(MAX_INTERVAL_DAYS, int(round(ivl))))

    def init_difficulty(self, rating: FSRSRating) -> float:
        """Khởi tạo độ khó D0(G) = w[4] - exp(w[5] * (G - 1)) + 1 (FSRS-5)."""
        d = self.w[4] - math.exp(self.w[5] * (float(rating.value) - 1.0)) + 1.0
        return max(1.0, min(10.0, d))

    def next_difficulty(self, current_d: float, rating: FSRSRating) -> float:
        """
        Cập nhật độ khó mới theo FSRS-5 (open-spaced-repetition):
        - Giảm chấn tuyến tính: delta_d = -w[6] * (G - 3), d_damped = D + delta_d * (10 - D) / 9
        - Hồi quy trung bình về D0(EASY): D' = w[7] * D0(4) + (1 - w[7]) * d_damped
        """
        safe_d = max(1.0, min(10.0, self._safe_float(current_d, 5.0)))
        delta_d = -self.w[6] * (float(rating.value) - 3.0)
        d_damped = safe_d + delta_d * (10.0 - safe_d) / 9.0
        d0_easy = self.init_difficulty(FSRSRating.EASY)
        d_next = self.w[7] * d0_easy + (1.0 - self.w[7]) * d_damped
        return max(1.0, min(10.0, d_next))

    def next_short_term_stability(self, s: float, rating: FSRSRating) -> float:
        """
        Cập nhật Stability ngắn hạn khi ôn lại trong cùng ngày (elapsed_days < 1) theo FSRS-5:
          S' = S * exp(w[17] * (G - 3 + w[18]))
        """
        safe_s = max(0.1, self._safe_float(s, 0.1))
        s_next = safe_s * math.exp(self.w[17] * (float(rating.value) - 3.0 + self.w[18]))
        return max(0.1, min(MAX_STABILITY_DAYS, s_next))

    def next_recall_stability(self, d: float, s: float, r: float, rating: FSRSRating) -> float:
        """Cập nhật Stability khi Recall thành công (FSRS-4.5 / FSRS-5; w[8] chỉ dùng tại exp(w[8]))."""
        safe_d = max(1.0, min(10.0, self._safe_float(d, 5.0)))
        safe_s = max(0.1, self._safe_float(s, 0.1))
        safe_r = max(0.0, min(1.0, self._safe_float(r, 0.9)))
        hard_penalty = self.w[15] if rating == FSRSRating.HARD else 1.0
        easy_bonus = self.w[16] if rating == FSRSRating.EASY else 1.0
        growth = 1.0 + math.exp(self.w[8]) * (11.0 - safe_d) * math.pow(safe_s, -self.w[9]) * \
                 (math.exp(self.w[10] * (1.0 - safe_r)) - 1.0) * hard_penalty * easy_bonus
        return max(0.1, min(MAX_STABILITY_DAYS, safe_s * growth))

    def next_forget_stability(self, d: float, s: float, r: float) -> float:
        """Cập nhật Stability khi bị quên (Lapse) theo FSRS-4.5 / FSRS-5."""
        safe_d = max(1.0, min(10.0, self._safe_float(d, 5.0)))
        safe_s = max(0.1, self._safe_float(s, 0.1))
        safe_r = max(0.0, min(1.0, self._safe_float(r, 0.0)))
        s_forget = self.w[11] * math.pow(safe_d, -self.w[12]) * \
                   (math.pow(safe_s + 1.0, self.w[13]) - 1.0) * math.exp(self.w[14] * (1.0 - safe_r))
        return max(0.1, min(s_forget, safe_s))

    def evaluate(
        self,
        rating: Union[int, FSRSRating],
        state: Union[int, CardState],
        stability: float,
        difficulty: float,
        elapsed_days: float,
        lapses: int = 0,
        target_retention: float = DEFAULT_TARGET_RETENTION,
        fuzz: bool = True,
        now: Optional[datetime] = None,
    ) -> FSRSReviewOutput:
        """Đánh giá và cập nhật trạng thái thẻ theo chuẩn FSRS-5."""
        r_enum = FSRSRating(max(1, min(4, int(rating))))
        s_enum = CardState(max(0, min(3, int(state))))
        safe_s = max(0.0, self._safe_float(stability, 0.0))
        safe_d = max(1.0, min(10.0, self._safe_float(difficulty, 5.0)))
        safe_elapsed = max(0.0, self._safe_float(elapsed_days, 0.0))
        new_lapses = max(0, int(lapses or 0))

        r_current = self.retrievability(safe_s, safe_elapsed)

        if s_enum == CardState.NEW or safe_s <= 0.0:
            new_d = self.init_difficulty(r_enum)
            new_s = self.w[r_enum.value - 1]
            if r_enum == FSRSRating.AGAIN:
                if s_enum != CardState.NEW:
                    new_lapses += 1
                next_state = CardState.RELEARNING if s_enum != CardState.NEW else CardState.LEARNING
                interval = 1
            elif r_enum == FSRSRating.EASY:
                next_state = CardState.REVIEW
                interval = self.next_interval(new_s, target_retention)
            else:
                next_state = CardState.LEARNING
                interval = 1
        elif safe_elapsed < 1.0:
            # Same-day review: FSRS-5 short-term stability update
            new_d = self.next_difficulty(safe_d, r_enum)
            new_s = self.next_short_term_stability(safe_s, r_enum)
            if r_enum == FSRSRating.AGAIN:
                new_lapses += 1
                next_state = CardState.RELEARNING
                interval = 1
            else:
                next_state = CardState.REVIEW
                interval = self.next_interval(new_s, target_retention)
        else:
            if r_enum == FSRSRating.AGAIN:
                new_lapses += 1
                next_state = CardState.RELEARNING
                new_d = self.next_difficulty(safe_d, r_enum)
                new_s = self.next_forget_stability(new_d, safe_s, r_current)
                interval = 1
            else:
                next_state = CardState.REVIEW
                new_d = self.next_difficulty(safe_d, r_enum)
                new_s = self.next_recall_stability(new_d, safe_s, r_current, r_enum)
                interval = self.next_interval(new_s, target_retention)

        is_leech = detect_leech(new_lapses)

        if fuzz and interval >= 3:
            interval = calculate_fuzz(interval)

        interval = min(MAX_INTERVAL_DAYS, max(1, interval))

        if now is None:
            now_utc = datetime.now(timezone.utc)
        else:
            now_utc = now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)
        due_dt = now_utc + timedelta(days=interval)

        return FSRSReviewOutput(
            interval=interval,
            stability=round(new_s, 4),
            difficulty=round(new_d, 4),
            retrievability=round(r_current, 4),
            due_date=due_dt.isoformat(),
            state=next_state,
            is_leech=is_leech,
            lapses=new_lapses
        )
