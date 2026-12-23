# Contributing

Run the standard-library tests before proposing a change:

```sh
python -m unittest discover -s tests -v
```

For bug reports, provide a minimal licensed or synthetic fixture, the CLI command, and expected versus actual output. Keep runtime dependencies optional, avoid modifying users' source assets, and add tests for new format support.
