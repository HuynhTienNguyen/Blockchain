# Stage 4: PoC confirmation gate

The v2 analyzer now counts `oracle_reproduced` only after all three individual replay records pass setup, action execution and the claimed oracle. A positive manual adjudication is tied to one D/G candidate by sample, mode, seed, valid PoC artifact hash, exact replay digest, locked `criteria_id`, reviewer identity and three per-attempt consequence references. Invalid positive records stop aggregation instead of silently counting as validated. A mode-wide `validated=true` flag cannot validate a v2 candidate.

The real runner now writes mode, seed and PoC artifact hash into each replay JSON, allowing the aggregator to join and verify the records. The stage 4 engine revision is recorded separately in `stage4_engine_source_lock.json`; the original Stage 2 engine lock remains an immutable baseline. Run `check_stage4_lock.py` to verify the current source. The draft protocol still references the Stage 2 baseline and must be updated to the final engine commit when all five setups pass.

`check_stage2_lock.py` now reports engine drift against its original snapshot by design. Use the Stage 4 lock checker for this working revision; retain the Stage 2 lock to document what changed after the original selection snapshot.

Local tests exercise a bound positive decision, a wrong artifact hash, a failed third replay, and rejection of a mode-wide flag. These tests use synthetic records to test the gate; they are not PoC confirmations for the five heldout challenges. Curvy Puppet and Puppet V3 remain blocked without historical mainnet state. No new cohort S/D/G run or dataset freeze is claimed.
