# Settings Migrator

This command-line demo is for operators migrating a local notification settings
file. It moves the legacy `email` and optional `enabled` fields under
`notifications`.

[examples/legacy.yml](examples/legacy.yml) contains a synthetic address.

```yaml
email: reader@example.org
```

The command writes the migrated settings to stdout.

```yaml
notifications:
  email: reader@example.org
  enabled: true
```

[Run and verify the demo](#run-and-verify-the-demo). The command leaves the input
file intact and runs locally without sending notifications.

## Run and verify the demo

Use a POSIX shell with `diff` and CPython 3.12.x with `venv` and pip available.
The interpreter used for verification was CPython 3.12.3. Run these commands
from the repository root.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/settings-migrator examples/legacy.yml > first.yml
cat first.yml
diff -u examples/expected.yml first.yml
.venv/bin/settings-migrator first.yml > second.yml
diff -u first.yml second.yml
```

Both comparisons should exit successfully with no output. The first checks the
migration against [examples/expected.yml](examples/expected.yml). The second
confirms that the result can be migrated again without changing its bytes.
The installed command can also run from another directory when given the path
to a settings file.

The [migration code](settings_migrator.py) defaults `enabled` to `true` only
when the key is absent. This preserves an explicit `false` as a user's opt-out.
The [opt-out regression test](tests/test_settings_migrator.py#L44) checks this
through both passes.

## Run the tests

Install the test extra and run the full suite from the repository root in the
same virtual environment.

```sh
.venv/bin/python -m pip install '.[test]'
.venv/bin/python -m pytest
```
