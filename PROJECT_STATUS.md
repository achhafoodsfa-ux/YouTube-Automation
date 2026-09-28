# YouTube Automation - Live Project Status

## Pipeline
- [x] Channel identity and guardrails
- [x] Topic intelligence / research
- [x] Topic memory and duplicate protection
- [x] YouTube competition analysis
- [x] Source verification queue
- [x] Verified-story research dossiers
- [ ] Web fact verification - active gate
- [ ] Final story selection
- [ ] Script generation
- [ ] Voiceover
- [ ] Shot planning
- [ ] Visual generation/download
- [ ] Video assembly
- [ ] Captions
- [ ] Metadata / publish package
- [ ] Final QC

## Execution
GitHub Actions workflow: Agent Verification Runner

Research stages are checkpointed and are not intentionally repeated.

## Production V1
When a story passes verification, the workflow can continue into production in the same runner. Without a Pexels API key, procedural FFmpeg fallback visuals keep the pipeline testable.
