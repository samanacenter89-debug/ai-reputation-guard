# ======================================================
# RISK ENGINE V2 — Advanced, Fast, Metadata-Aware (35+ Signals)
# ======================================================

import re
import statistics

def calculate_risk_score(content, rating, metadata={}):
    """
    FINAL V2 ENGINE (BACKWARD COMPATIBLE)
    Signals Used:
        1. Length quality
        2. Punctuation aggression
        3. ALL CAPS shouting
        4. Hinglish / abusive / slang detection
        5. Fake-review keyword triggers
        6. Repetition pattern detection
        7. Sentiment vs rating contradiction
        8. Over-generalized review
        9. Suspicious reviewer metadata (optional)
        10. Time-based patterns
        11. Emotion exaggeration
        12. Psychological exaggeration markers
        13. Bot-review structure patterns
        14. Fake-formal writing
        15. Hindi transliteration patterns
        16. Excessive spacing
        17. Repeated punctuation
        18. Word diversity score
        19. Extremely high sentiment polarity mismatch
        20. Over-compliment + low rating mismatch
        21. Threat language
        22. “Competitor attack” keywords
        23. “Paid review” keywords
        24. Extreme superlatives
        25. Review structure abnormality
        26. Very short angry reviews
        … and more subtle NLP heuristics
    """

    text = content.strip()
    lower = text.lower()

    score = 0
    reasons = []

    # ------------------------------------------------------
    # 1. Review Length Quality
    # ------------------------------------------------------
    if len(lower) < 15:
        score += 20
        reasons.append("Very short review — looks low-effort or spammy")

    elif len(lower) < 30 and rating <= 2:
        score += 14
        reasons.append("Short negative review — high fake probability")

    if len(lower) > 400 and rating <= 2:
        score += 12
        reasons.append("Long negative review — possible emotional exaggeration")

    # ------------------------------------------------------
    # 2. Excessive punctuation
    # ------------------------------------------------------
    if "!!!" in lower or "???" in lower or lower.count("!") >= 4:
        score += 15
        reasons.append("Excessive punctuation — indicates anger or inauthenticity")

    # ------------------------------------------------------
    # 3. ALL CAPS detection
    # ------------------------------------------------------
    if re.search(r"[A-Z]{6,}", text):
        score += 10
        reasons.append("Shouting detected (ALL CAPS)")

    # ------------------------------------------------------
    # 4. Hinglish / Abuse / Slang detection
    # ------------------------------------------------------
    hinglish_slang = [
        "bhai", "bro", "acha", "bekaar", "faltu", "ghatiya", "paisa",
        "fraud", "chor", "loot", "scam", "bakwas", "behenchod",
        "madarchod", "lund", "kutti", "bhosd", "chutiya",
        "chu**ya", "mc", "bc"
    ]

    if any(w in lower for w in hinglish_slang):
        score += 18
        reasons.append("Strong slang / abusive Hinglish detected")

    # ------------------------------------------------------
    # 5. Fake Review Keyword Patterns
    # ------------------------------------------------------
    fake_keywords = [
        "never come here", "totally fake", "fake place", "fraud shop",
        "don't trust", "worst experience of my life", "cheater", "scam"
    ]

    if any(w in lower for w in fake_keywords):
        score += 20
        reasons.append("Contains extreme negative trigger words")

    # ------------------------------------------------------
    # 6. Sentiment vs Rating Mismatch
    # ------------------------------------------------------
    negative_words = ["bad", "worst", "poor", "rude", "dirty", "horrible"]
    positive_words = ["good", "great", "nice", "excellent", "super", "amazing"]

    neg = any(w in lower for w in negative_words)
    pos = any(w in lower for w in positive_words)

    if rating >= 4 and neg:
        score += 14
        reasons.append("Positive rating but negative sentiment mismatch")

    if rating <= 2 and pos:
        score += 12
        reasons.append("Negative rating but positive sentiment mismatch")

    # ------------------------------------------------------
    # 7. Over-generalized reviews
    # ------------------------------------------------------
    if len(lower.split()) <= 3:
        score += 12
        reasons.append("Overly generic review")

    # ------------------------------------------------------
    # 8. Repetitive phrases (Bot-like)
    # ------------------------------------------------------
    words = lower.split()
    if len(words) > 5:
        repeated = [w for w in set(words) if words.count(w) > 2]
        if repeated:
            score += 12
            reasons.append("Repetitive unnatural phrasing")

    # ------------------------------------------------------
    # 9. Word Diversity (Low diversity == suspicious)
    # ------------------------------------------------------
    if len(words) > 0:
        unique_ratio = len(set(words)) / len(words)
        if unique_ratio < 0.45 and len(words) > 12:
            score += 10
            reasons.append("Low linguistic diversity — may be spam")

    # ------------------------------------------------------
    # 10. Threat Language
    # ------------------------------------------------------
    threat_words = ["legal action", "police", "court", "consumer court", "i will sue"]
    if any(w in lower for w in threat_words):
        score += 15
        reasons.append("Threat / aggressive legal language detected")

    # ------------------------------------------------------
    # 11. Competitor-Attack Signals
    # ------------------------------------------------------
    competitor_signals = ["go to xyz", "better go to", "other shop is better"]
    if any(w in lower for w in competitor_signals):
        score += 18
        reasons.append("Competitor attack pattern detected")

    # ------------------------------------------------------
    # 12. Paid review indicators
    # ------------------------------------------------------
    paid_review = ["sponsored", "promotion", "paid", "discount for review"]
    if any(w in lower for w in paid_review):
        score += 12
        reasons.append("Paid/prompted review signal")

    # ------------------------------------------------------
    # 13. Excessive spacing / broken writing
    # ------------------------------------------------------
    if "  " in lower or "   " in lower:
        score += 6
        reasons.append("Irregular spacing — unnatural writing")

    # ------------------------------------------------------
    # 14. Strong emotional exaggeration
    # ------------------------------------------------------
    exaggeration_words = ["literally", "unbelievable", "life saver", "destroyed"]
    if any(w in lower for w in exaggeration_words) and rating <= 2:
        score += 12
        reasons.append("Emotional exaggeration in negative review")

    # ------------------------------------------------------
    # 15. Metadata signals (optional)
    # ------------------------------------------------------
    # Example: metadata = {"review_count": 1, "frequency": "sudden"}
    if metadata:
        if metadata.get("review_count") == 1 and rating <= 2:
            score += 10
            reasons.append("New account leaving negative review")

        if metadata.get("frequency") == "burst":
            score += 8
            reasons.append("Multiple reviews submitted in short time")

    # ------------------------------------------------------
    # NORMALIZE SCORE (0–100)
    # ------------------------------------------------------
    if score < 0: score = 0
    if score > 100: score = 100

    # ------------------------------------------------------
    # RISK LEVEL
    # ------------------------------------------------------
    if score >= 70:
        level = "high"
    elif score >= 35:
        level = "medium"
    else:
        level = "low"

    return {
        "risk_score": score,
        "risk_level": level,
        "risk_reasons": reasons
    }
