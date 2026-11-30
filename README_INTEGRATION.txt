This archive contains the profile/contact/photo backend + frontend patch previously prepared, plus the current live Supabase cutover status and a complete Cursor implementation brief.

Apply all archive paths into the root of the local `hr system 2` repository (merge/overwrite matching files). Do not replace `.env`, the local SQLite database, backups, or uploads.

The live Supabase database has already received the additive schema migrations described in docs/SUPABASE_CUTOVER_STATUS.md. The archive is NOT proof that every HR page has been migrated; follow CURSOR_SUPABASE_CUTOVER_PROMPT.md to complete and test all write paths.
