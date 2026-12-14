## Summary

<!-- What changed and why? -->

## Validation

<!-- List the commands, tests, or manual checks you ran. -->

## Risk and rollback

<!-- Describe user-visible risk and the safest rollback path. -->

## Checklist

- [ ] The change is scoped and does not include unrelated work.
- [ ] Backend tests pass when Python code changed.
- [ ] Frontend lint, tests, and build pass when UI code changed.
- [ ] Rust formatting and checks pass when Tauri code changed.
- [ ] User-facing or developer documentation is updated when behavior changed.
- [ ] For new user workflows or release PRs, review the [three READMEs and Pages](docs/en/developer/build-release-script-guide.md#public-documentation-check). For a release, record the previous published tag and candidate revision, updates and verification, and why any of the four surfaces needed no update.
- [ ] No credentials, private datasets, generated builds, or local model artifacts are committed.
