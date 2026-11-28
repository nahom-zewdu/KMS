-- Persist exact declaration identifier spans separately from full syntax-node spans.
-- SCIP definition occurrences generally cover the identifier token, not the
-- complete declaration. Existing rows remain nullable until their snapshots
-- are reindexed with the updated extractor.
BEGIN;

ALTER TABLE public.code_symbols
  ADD COLUMN IF NOT EXISTS name_start_line integer,
  ADD COLUMN IF NOT EXISTS name_end_line integer,
  ADD COLUMN IF NOT EXISTS name_start_byte integer,
  ADD COLUMN IF NOT EXISTS name_end_byte integer;

ALTER TABLE public.code_symbols
  DROP CONSTRAINT IF EXISTS code_symbols_name_span_check;

ALTER TABLE public.code_symbols
  ADD CONSTRAINT code_symbols_name_span_check CHECK (
    (
      name_start_line IS NULL
      AND name_end_line IS NULL
      AND name_start_byte IS NULL
      AND name_end_byte IS NULL
    )
    OR
    (
      name_start_line IS NOT NULL
      AND name_end_line IS NOT NULL
      AND name_start_byte IS NOT NULL
      AND name_end_byte IS NOT NULL
      AND name_start_line > 0
      AND name_end_line >= name_start_line
      AND name_start_line >= start_line
      AND name_end_line <= end_line
      AND name_start_byte >= start_byte
      AND name_end_byte > name_start_byte
      AND name_end_byte <= end_byte
    )
  );

CREATE INDEX IF NOT EXISTS idx_code_symbols_snapshot_name_span
  ON public.code_symbols(snapshot_id, file_path, name_start_byte, name_end_byte)
  WHERE name_start_byte IS NOT NULL;

COMMIT;
