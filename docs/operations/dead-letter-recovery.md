# Dead-letter recovery

KMS has two independent dead-letter destinations:

- PostgreSQL `ingestion_outbox` rows with `status = 'dead_letter'`.
- Redis Streams named `<source_stream>_dead_letter`.

Do not treat these as one queue. Each has a different replay path and delivery identity.

## Redis Streams

The NLP service includes a guarded replay command. It validates the exact dead-letter entry, checks the source stream, requires a real company ID and record ID, and rejects mismatched nested tenant context.

Run from the `nlp/` directory.

First inspect one entry without publishing it:

```bash
uv run python -m ops.replay_dead_letter \
  --dead-letter-stream slack_jobs_dead_letter \
  --message-id 1720000000000-0
```

If the output identifies the expected target stream, company, and record, explicitly execute the replay:

```bash
uv run python -m ops.replay_dead_letter \
  --dead-letter-stream slack_jobs_dead_letter \
  --message-id 1720000000000-0 \
  --execute
```

The command uses a Redis Lua script to atomically append the original job data to its source stream and set a replay marker. Repeating the same command for the same dead-letter entry returns the original replayed stream ID instead of publishing a duplicate. The marker expires after 90 days. The original dead-letter entry is retained; it is the audit record.

Supported source streams are `slack_jobs`, `github_jobs`, `query_jobs`, `codebase_baseline_jobs`, and `codebase_analysis_jobs`. The command does not accept an arbitrary target stream.

A replay is still at-least-once processing. Inspect the new delivery and downstream state after replay. If it fails again, the consumer will create a new dead-letter record with the new source message ID.

## PostgreSQL outbox

Outbox dead-letter rows use a separate service-role-only RPC and CLI. Run from the `nlp/` directory with the server-side `SUPABASE_URL` and `SUPABASE_KEY` configured.

Inspect one row first:

```bash
uv run python -m ops.requeue_outbox \
  --outbox-id 123e4567-e89b-12d3-a456-426614174000
```

If the company and delivery identity are correct, explicitly requeue it:

```bash
uv run python -m ops.requeue_outbox \
  --outbox-id 123e4567-e89b-12d3-a456-426614174000 \
  --execute
```

The RPC locks the row and changes it only when its current status is `dead_letter`. It resets the retry budget, clears the prior lease/error state, and makes the row immediately eligible for the Go dispatcher. A repeated call returns a conflict/no-op instead of creating another outbox job. The RPC is executable only by `service_role`; never expose that credential to the frontend.

Do not manually edit outbox status or lease columns.

## Operational gaps

- There is no automated paging/alerting for either dead-letter destination.
- There is no dashboard summarizing pending, publishing, published, and dead-letter outbox states.
- Redis and PostgreSQL outbox replay commands are implemented; execute their dry-runs first.
- Replays must be performed by an operator with access to the appropriate service credentials. Never expose Redis or Supabase service credentials to browser clients.
