# prompt-regression-test

[![CI](https://github.com/NHTanvir/prompt-regression-test/actions/workflows/ci.yml/badge.svg)](https://github.com/NHTanvir/prompt-regression-test/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

`prompt-regression-test` is a Python CLI that runs the same cases on an old and a new prompt or model and flags what changed.

A better prompt for one question can break the answer to another. This tool runs all your cases on both versions and shows which ones got worse. It works with any LLM you can call from a command, and has no dependencies.

## Install

```bash
pip install git+https://github.com/NHTanvir/prompt-regression-test
```

## Try it

The example has stored answers, so it needs no API key:

```console
$ git clone https://github.com/NHTanvir/prompt-regression-test && cd prompt-regression-test
$ prompt-regression-test examples/support-bot.json
CASE           VERDICT    OLD  NEW  DETAIL
refund-window  regressed  1/1  0/1  regex: no match for 30 days
opening-hours  fixed      0/1  1/1  was json_field: the output is not valid JSON
greeting       changed    1/1  1/1  "{"reply": "Hello! How can I help you?..." -> "{"reply": "Hi! How can I help you?", ..."
cancel-order   same       1/1  1/1

4 case(s): 1 regressed, 1 fixed, 1 changed, 1 same
```

## Write a suite

```json
{
  "old": { "model": "model-a", "prompt": "Answer the customer: {{message}}" },
  "new": { "model": "model-a", "prompt_file": "new-prompt.txt" },
  "provider": { "type": "command", "argv": ["python3", "ask.py"], "timeout": 60 },
  "cases": [
    {
      "id": "refund-window",
      "variables": { "message": "How long can I return a jacket?" },
      "checks": [{ "type": "regex", "pattern": "30 days" }],
      "runs": 5,
      "min_passes": 4
    }
  ]
}
```

- `old` and `new` need a `model` and either `prompt` or `prompt_file`. To compare two models, use the same prompt twice.
- `{{message}}` is filled in from `variables`. A missing variable is an error.
- Models don't always give the same answer. `runs` asks several times, and a side passes when at least `min_passes` runs pass (default: all of them).
- File paths are relative to the suite file.

The whole suite is checked before the first model call. Unknown keys are errors, so a typo can't switch off a check.

### Providers

| Type | Keys | Where the answers come from |
|---|---|---|
| `command` | `argv`, `timeout` in seconds (default 120) | Your own program |
| `replay` | `file` | Outputs stored with `--save` |
| `fake` | `answers` | A table in the suite, for demos and tests |

`command` starts your program once per run, without a shell, in the folder of the suite. The prompt comes on stdin, the model name is in `PROMPT_REGRESSION_MODEL`, and the answer is read from stdout. A non-zero exit code or a timeout counts as an error. [examples/ask.py](examples/ask.py) shows the shape: replace its fake answer with a call to your model.

### Checks

| Type | Keys | Passes when |
|---|---|---|
| `exact` | `expected` | The text is the same, apart from spaces at the start and end |
| `regex` | `pattern` | The pattern is found anywhere in the text |
| `json_field` | `path`, `expected` | The text is JSON and the field, like `items.0.name`, has this value |
| `similarity` | `threshold` from 0 to 1, and `expected` or `"to": "old"` | The text is close enough to the expected text, or to the closest old output |

Similarity compares letters (Python's `difflib`), not meaning. A case without checks always passes, so it only shows if the text changed.

## Verdicts

| Verdict | Meaning |
|---|---|
| `regressed` | Old passed, new fails |
| `fixed` | Old failed, new passes |
| `still_failing` | Both fail |
| `changed` | Both pass, but the texts differ |
| `same` | Both pass with the same texts |
| `error` | The provider gave no answer. Never counted as a pass or a regression |

| Exit code | Meaning |
|---|---|
| 0 | No regression |
| 1 | At least one regression |
| 2 | Bad suite, at least one `error` verdict, or a file could not be written |

## Reports and saved outputs

```bash
prompt-regression-test suite.json --json report.json --markdown report.md
prompt-regression-test suite.json --save outputs.json     # store all answers
prompt-regression-test suite.json --replay outputs.json   # change checks, no new model calls
```

`--replay` finds outputs by case id and does not notice if you changed a prompt since. Run the real provider again after that.

## Limits

- It was tested with stored answers and small local commands on Linux, not with a real LLM API, and not on macOS or Windows.
- `still_failing` also covers a case that got worse but failed before. Look at the pass counts.
- With a few runs, a pass count can change by chance. This tool does no statistics.
- Calls run one after the other. If you stop a run halfway, nothing is saved.
- `json_field` can't reach keys that contain a dot, and JSON inside a code fence counts as not valid.
- Similarity gets slow on long texts: about a second for 6,000 characters. A badly written regex can hang.
- A suite with a `command` provider runs that program. Only use suites you trust.
- Reports and saved outputs contain full model answers. Check them before you share them.

## Contributing

```bash
pip install -e ".[dev]"
pytest && ruff check .
```

## License

MIT
