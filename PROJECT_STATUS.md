# AI Media Studio (YouTube Automation) — Live Project Status

**Editorial Mission:** New developments in artificial intelligence — what is new, what does it do, and what can people actually use it for?  
**Target Platforms:** YouTube Long-Form, YouTube Shorts, Instagram Reels, TikTok, Facebook Reels

## Pipeline Status
- [x] Channel identity, editorial mission, and guardrails (`agent/channel_manager.py`, `agent/system_config.json`)
- [x] Topic intelligence / discovery aligned to practical AI developments & use cases (`agent/topic_signal_collector.py`)
- [x] Topic memory and duplicate protection (`agent/topic_memory_engine.py`, `agent/topic_memory_reserver.py`)
- [x] YouTube competition analysis (`agent/youtube_competition_engine.py`)
- [x] Source verification queue (`agent/source_verification_engine_v2.py`)
- [x] Verified-story research dossiers (`agent/verified_story_research_engine.py`)
- [ ] Web fact verification v4.2.0 — active gate (`agent/web_fact_verification_engine.py`)
- [ ] Final story selection — active gate (`agent/final_story_selection_engine.py`)
- [x] Long-form script, voiceover, shots, visuals, assembly, captions, QC, metadata (`production_pipeline.py`)
- [x] Independent short-form 9:16 pipeline (`short_pipeline.py`, `short_script_generator.py`, `short_video_assembler.py`, `short_quality_gate.py`, `short_metadata_generator.py`)
- [x] Draft-first multi-platform publishers (`publishers/`, `publish_dispatcher.py` — YouTube Long/Shorts, Instagram Reels, Facebook Reels, TikTok)
- [x] Daily automation workflow & observability (`.github/workflows/daily-studio.yml`, `studio_monitor.py`)
- [x] Cross-platform analytics & learning loop (`analytics_tracker.py` — SQLite `analytics/studio_metrics.db`)

## Safety & Production Gates
- Normal production (long-form and short-form) requires `production_ready: true` and `selection_mode: "VERIFIED"`.
- `PEXELS_API_KEY` is required by `production_pipeline.py`; generic procedural placeholders are disabled for production.
- Publishing defaults strictly to `--dry-run` and `private` / `SELF_ONLY` privacy; live posting requires explicit `--live`, valid OAuth secrets, verified story status, and passing QC reports.
- Visual similarity threshold (`near_duplicate_dhash_threshold: 10`, `near_duplicate_max_rate: 0.05`) and Veo cap (`max_shots_per_video: 3`) are synchronized between `agent/system_config.json`, `visual_quality_gate.py`, and CI.
- Analytics never modify or weaken factual verification gates.
