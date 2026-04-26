# Genie space — NCR Voyix Payments Analytics

Natural-language analytics layer over the `payments_demo` gold tables and metric
views. Daniel's "I want to ask the data a question without writing SQL" workflow.

## Files

```
sql/genie/
├── README.md                       # this file
├── sample_questions.md             # demo cheat sheet (questions grouped by persona)
└── _build/
    └── build_genie_space.py        # source of truth — config + idempotent deploy
```

The Python file holds **all** Genie content:
- Title, description, parent path, warehouse
- Curated table list (5 metric views + 3 supplementary gold tables)
- General instructions (business glossary, defaults, join hints)
- 15 sample questions
- 6 trusted `example_question_sqls` (certified canonical SQL answers)

There is no separate config file. Edit the Python, re-run.

## Deploy / update

```bash
python sql/genie/_build/build_genie_space.py
```

The script is **idempotent**:
- Lists existing spaces (paginated — workspace has hundreds).
- If a space with the same title exists → `PATCH` it in place (preserves space_id).
- Otherwise → `POST` to create.

It prints the space URL on success.

## Underlying API

- `POST /api/2.0/genie/spaces` — create
- `PATCH /api/2.0/genie/spaces/{space_id}` — update (full replacement of `serialized_space`)
- `GET /api/2.0/genie/spaces` — list (paginated via `next_page_token`)
- `GET /api/2.0/genie/spaces/{id}?include_serialized_space=true` — export
  (CLI: `databricks genie get-space <id> --include-serialized-space`)

The body field that matters is `serialized_space` — a JSON-string with this shape:

```jsonc
{
  "version": 2,
  "config":      { "sample_questions":      [{ "id": "<hex>", "question": ["..."] }] },
  "data_sources":{ "tables":                [{ "identifier": "catalog.schema.table" }] },
  "instructions":{
    "text_instructions":     [{ "id": "<hex>", "content": ["..."] }],
    "example_question_sqls": [{ "id": "<hex>", "question": ["..."], "sql": ["..."] }]
  }
}
```

**Server-side validation gotchas** (all enforced; deploy fails otherwise):
- `data_sources.tables` must be sorted by `identifier`.
- Every list of `{id, ...}` items must be sorted by `id`.
- IDs are 32-char hex (UUIDs without dashes).
- The whole `serialized_space` field is a **string** containing JSON, not a nested object.

## Iterating on prompts

The fastest debug loop:
1. Ask the live space a question via the UI.
2. If Genie picks the wrong table or hallucinates a column → edit
   `GENERAL_INSTRUCTIONS` (preferred-tables block) or add a certified answer to
   `EXAMPLE_QUESTION_SQLS`.
3. Re-run the script — it PATCHes the live space, no need to recreate.

Trusted `example_question_sqls` is the strongest steering signal — Genie
returns these verbatim when a user question matches. Use them for the
demo's headline questions where you cannot afford a wrong answer.

## Demo path

See `sample_questions.md`.
