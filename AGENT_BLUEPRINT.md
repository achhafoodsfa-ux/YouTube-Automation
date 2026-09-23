# YouTube Automation Agent — System Blueprint

## 1. What we are building

A gated, autonomous, local-first YouTube production agent for one locked channel:
- Channel: AI & Future Technology
- Primary market: United States
- Secondary markets: UK, Canada, Australia
- Language: English
- Style: Faceless Documentary / Explainer
- Format: Long-form YouTube
- Target video length: 8–20 minutes
- Preferred visual pacing: 3–5 second shots

Final intended user experience: python youtube_agent.py

Stages: DISCOVERY → MARKET/NICHE CHECK → YOUTUBE ANALYSIS → STORY RESEARCH → WEB EVIDENCE → FACT VERIFICATION → FINAL SELECTION → SCRIPT → VOICE → SHOT PLAN → VISUAL ACQUISITION/GENERATION → EDIT → QC → PUBLISH PACKAGE

## 2. Core engineering rule

High audience demand must never bypass factual verification. The system separates demand, competition, story strength, verification, production feasibility, and originality/copyright safety.

Mandatory gates are real gates. A failed mandatory gate stops downstream production. Optional modules may fail, but the failure must be recorded.

## 3. Channel constitution

Allowed: AI tools, AI agents, AI automation, AI companies/startups, AI business/economics, generative AI, robotics, future technology, AI productivity/software, technology trends, AI jobs/careers, AI economy.

Blocked for this channel: unrelated celebrity/entertainment, sports, unrelated politics, random gaming, unrelated travel, general cooking, adult content, copyrighted reuploads.

Out-of-niche opportunities are logged as new-channel opportunities. The current channel is never switched automatically.

## 4. Research pipeline

Stage A: topic signals. Discovery data lives in research/topic_signals/topic_signal_candidates.json. Google News is a discovery signal, not factual proof.

Stage B: YouTube competition. Output is research/youtube_competition/youtube_competition_results_v2.json. Useful measurements include median views, highest views, recency, unique channels, demand, competition, content gap, and originality opportunity.

Stage C: source verification queue. Output is research/source_verification_v2/source_verification_queue.json. This defines central claims, entities, event types, search queries, source targets, and evidence requirements.

Stage D: web verification workspace. Output is research/web_fact_verification/web_fact_verification_database.json. Each story has primary sources, independent sources, verified facts, financial/date facts, contradictions, headline accuracy, source independence, final status, and production gate.

## 5. Final story gate

Production requires a configured approved verification status plus the configured minimum evidence conditions. The system must not select a story merely because it has many search results or high view velocity.

Minimum policy: one relevant primary source when the story type permits one; two genuinely independent credible sources; two unique independent domains; central claim verified; entity verified; date verified; headline accuracy checked; source independence checked; contradictions checked; no unresolved disqualifying contradiction.

If these conditions are not met: NO STORY IS SELECTED FOR PRODUCTION.

## 6. Gemini architecture

There must be one shared Gemini client. Old direct implementations using gemini-1.5-flash, legacy google.generativeai, or duplicated selector logic are not production paths.

The shared client reads GEMINI_API_KEY from the environment, uses API v1, prefers Interactions API when the installed SDK supports it, and falls back to generateContent for compatibility. Model IDs live in agent/system_config.json.

## 7. Editorial rules

Scripts must be original. Build the factual spine from verified evidence, separate reported fact from analysis, avoid invented numbers/quotes/dates/capabilities, use a strong hook, coherent narrative, natural transitions, and preserve uncertainty when evidence is uncertain.

## 8. Visual system

The system must operate at shot level, normally 3–5 seconds per shot. Visuals should support the exact narration beat. Use a mix of licensed stock video, historical/public-domain material, official assets where reuse rights permit, original motion graphics, and approved AI-generated visuals.

Every visual asset needs source URL, asset type, license status, attribution requirement if any, local filename, and shot assignment.

Competitor YouTube downloads/reuploads are prohibited. Keyword-matched filler is not acceptable when it does not support the narration.

## 9. Hardware reality

Current machine: Intel CPU, integrated graphics, 16 GB RAM, no dedicated NVIDIA GPU. Local editing/FFmpeg and Edge TTS are practical. Large local text-to-video generation is not a reliable core dependency. Heavy generation must remain replaceable.

## 10. Memory and learning

Editorial memory tracks published topics, rejected topics, repeated entities, previous angles, channel consistency, and new-channel opportunities.

Performance memory can later track impressions, CTR, average view duration, retention, watch time, likes, comments, shares, subscribers gained, and returning viewers. Performance data can influence future strategy but never rewrite historical facts.

## 11. Resume and failure behavior

Each stage writes machine-readable output and a human-readable report. A later run should be able to resume from completed stages and identify exactly which gate blocked completion.

Recommended states: DISCOVERED, RESEARCHED, EVIDENCE_COLLECTED, VERIFICATION_PENDING, VERIFIED, SELECTED, SCRIPT_READY, VOICE_READY, SHOT_PLAN_READY, VISUALS_READY, EDITED, QC_PASSED, PUBLISH_READY, PUBLISHED, REJECTED, BLOCKED.

## 12. Immediate engineering priorities

1. Foundation: central configuration, one Gemini client, one final story contract, real verification gate, no unsafe fallbacks.
2. Research reliability: remove tracking domains/wrappers from source identity, deduplicate by real publisher/domain, distinguish source count from independent evidence, preserve contradictions.
3. Production integration: script from verified evidence, voice, 3–5 second shot planning, source/license-aware visuals, deterministic FFmpeg rendering.
4. QC: factual, duration, missing-media, audio, caption, license, and publish-package checks.
5. Learning loop: performance database, title/thumbnail testing, topic repeat prevention, continuous improvement.

## 13. Non-negotiable rule

The agent should prefer saying 'not enough evidence' over confidently making a wrong video. This applies to topic selection, factual claims, visuals, licensing, and final publication.