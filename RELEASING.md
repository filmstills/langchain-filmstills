# Releasing

A release is needed when the tools change, or when the API gets something worth giving to an agent. New filter values come with the `filmstills` client by themselves; the client is pinned below its next minor version, so raise the pin after each of its releases.

1. Run the tests, and LangChain's standard integration tests with a real key (they spend calls of its plan):
   ```bash
   pip install -e . --group dev
   pytest
   FILMSTILLS_API_KEY=fs_… pytest tests/integration_tests
   ```
2. Raise the version in `src/langchain_filmstills/_version.py` and describe the change in `CHANGELOG.md`.
3. Merge to `main`, then push the tag: `git tag v0.1.0 && git push origin v0.1.0`.

GitHub Actions runs the tests and publishes to PyPI. There is no token: PyPI trusts the workflow `publish.yml` with the environment `pypi` ([trusted publishing](https://docs.pypi.org/trusted-publishers/)).

## Before the first release

1. Create the public repository `filmstills/langchain-filmstills` on GitHub and push `main`.
2. In its Settings → Environments create the environment `pypi`.
3. On [PyPI → Publishing](https://pypi.org/manage/account/publishing/) add a pending publisher for GitHub: project `langchain-filmstills`, owner `filmstills`, repository `langchain-filmstills`, workflow `publish.yml`, environment `pypi`.
4. Push the tag `v0.1.0`.
5. When the package is on PyPI, file the LangChain listing: the text is in [docs/langchain-listing.md](docs/langchain-listing.md).
