# TruthLens
Examine news and images, explore model scores and keep your assessments together.
## Run on Windows

Install 64-bit Python 3.12 with the Python launcher, then double-click **Start TruthLens.cmd**. The first run installs dependencies, downloads verified model checkpoints and starts local PostgreSQL. Use the local URL shown in the terminal. Keep the terminal open during use.

## Deploy on Vercel

Import this repository as a FastAPI project using the repository root. Connect hosted PostgreSQL and set DATABASE_URL in the Vercel project environment. Add any custom domain names to TRUTHLENS_HOSTS as a comma-separated list. The Vercel runtime downloads two revision-pinned public checkpoints on demand and verifies their SHA-256 hashes. Cold model loads require outbound HTTPS and can take time. The web interface supports accounts, private analysis history, article text and URL checks, and image uploads.

## Administrator and examples

With the application started once to initialize its schema, run the following commands from a Python environment with the project dependencies. Use a trusted database connection. For hosted PostgreSQL, set DATABASE_URL privately in the shell.

    python scripts/provision_owner.py
    python scripts/seed_demo.py

The owner command provisions Raj07s with a password entered locally. Existing ordinary accounts require ownership verification before any role change. The admin panel displays account names, activity counts and the last analysis time. The JSON fixture contains six fictional news assessments and six fictional image assessments. The importer labels each entry as a demo and uses stable IDs so it can be rerun.

## Models

The model cards, tokenizer and configuration are under models/. The local launcher downloads the original weights from the pinned Hugging Face revisions. Scores are model estimates and require independent verification.
