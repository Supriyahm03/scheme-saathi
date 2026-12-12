# SchemeSaathi Testing Plan

1. **Automated Backend Suite**: `cd backend && pytest -v` covers all 30 seeded schemes, English/Kannada first-question prompts, voice extraction, read-back, automatic redirection payload, state isolation (Maharashtra vs Karnataka), natural greetings & context-aware Q&A, OTP hashing/deletion, expiry checking (`15/03/2026` -> Expired), Aadhaar masking, cross-citizen document isolation, and Admin verification workflow.
2. **Frontend Build & Interactive Verification**: `cd frontend && npm run build` verifies clean production bundle; interactive browser check tests landing CTAs, voice speech synthesis, profile confirmation auto-redirect, scheme detail checklist, and admin dashboard.
