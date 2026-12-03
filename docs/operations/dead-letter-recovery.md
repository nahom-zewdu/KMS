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

Outbox dead-letter rows do not use the Redis replay command. They remain durable in PostgreSQL and require a separate, privileged requeue operation. That operation is not implemented yet; do not manually edit outbox status or lease columns.

## Operational gaps

- There is no automated paging/alerting for either dead-letter destination.
- There is no dashboard summarizing pending, publishing, published, and dead-letter outbox states.
- Redis replay is implemented; PostgreSQL outbox replay remains outstanding.
- Replays must be performed by an operator with access to the appropriate service credentials. Never expose Redis or Supabase service credentials to browser clients.
