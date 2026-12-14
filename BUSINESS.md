# Business note: should Kintric put this in front of learners?

## 1. Who is it for?

Learners at corporate customers: working managers who study in evenings and at weekends, often outside support hours. §6 says mentors reply within 2 working days, Monday to Friday, and live office hours are Thursday 17:00-18:00 India time. A learner stuck at 21:00 waits. The assistant removes that wait for FAQ-level questions about deadlines, certificates, quiz attempts and office hours. L&D admins and Kintric support also benefit, because the same questions stop reaching humans.

## 2. Is it good enough?

On the 28-case set, the local 3B model scored 19/28 (67.9%) with **zero false answers** and six false declines; the offline fallback scored 26/28 (92.9%) with zero false answers and zero false declines. All eight decline cases passed in both modes. Four of the six LLM misses were wrong citations that the number-grounding check rejected; two were covered questions the model wrongly declined. A 7B model answered correctly in spot checks but took 66-108 seconds per answer here, too slow for the full run.

The set is small and partly seen. With 28 cases and zero false answers, the rule of three puts the 95% upper bound on the true false-answer rate at about 11%. This is a smoke test, not a launch gate. Before real learners I would want a few hundred anonymised, paraphrased support questions (typos and Hinglish included), **zero confident wrong answers** on deadlines, extensions, certificates and pass marks, and a very low false-answer rate on out-of-scope questions. The mistake that matters most is a confident wrong answer: it is irreversible for the learner. A false decline only costs one human ticket.

## 3. What does it cost?

Assume about 750 input tokens (the guide is roughly 450 tokens, plus prompt and question) and about 120 output tokens per answer. At $0.15 per million input tokens and $0.60 per million output tokens, one answer is about **$0.00018**. A human answering takes about 3 minutes at roughly $8 per fully loaded hour, or about **$0.40** per answer. That is roughly three orders of magnitude cheaper, but the saving is not pure margin: monitoring, evaluation upkeep and handling wrong answers are real costs. A local model's marginal cost is about zero, hardware excluded. Cost also grows with guide size in full-context mode, which is when retrieval becomes worthwhile.

## 4. What happens when it is wrong?

Every answer shows its cited section and a path to a person (the Help button or the forum, §6). A thumbs up/down control on every answer would let learners report problems. Log the question, answer, citations, model and `guide_hash`, with PII redaction. Review down-voted and declined questions weekly, plus a 5% random audit. Keep a kill switch that routes everything to humans. If a wrong deadline or extension answer is found, proactively identify and contact affected learners; any goodwill extension is a Kintric policy decision, not the bot's.

## 5. What next (two weeks)?

First, build a 200-plus question evaluation from real anonymised tickets, including paraphrases, typos, Hindi/Hinglish, multi-turn follow-ups and injection attempts. Second, run in **shadow mode** (the assistant drafts, a human approves) to measure the real error rate with no customer exposure. Why first: it replaces guesses with real error rates, which is what the launch decision depends on. Then connect enrolment data, after a privacy review, so the deadline nudge no longer needs a manually supplied date.
