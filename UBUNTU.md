# WinterShield on Ubuntu

This bundle adds local setup scripts to the WinterShield design review project. The application code, dependencies, scenarios, solver and previous test results are unchanged.

## First launch

Use a regular Ubuntu account with sudo access and an internet connection. Ubuntu 24.04 LTS on amd64 or arm64 is the intended target. On a Mac with Apple Silicon, select arm64 if installing Ubuntu inside a virtual machine. Use the Ubuntu terminal inside that VM. Extract the ZIP to a local Linux filesystem before running the scripts. Avoid a shared folder that prevents symlinks or executable files.

    cd ~/Downloads
    sudo apt update
    sudo apt install -y unzip
    unzip WinterShield-Ubuntu.zip
    cd WinterShield-Ubuntu
    bash setup-ubuntu.sh
    bash start-ubuntu.sh

Use a fresh extraction directory. Run the scripts as yourself. Only system package installation asks for sudo. Keep the project in this location after installation because Python virtual environments use absolute paths.

The normal installer sets up Git, build tools, Python 3.12 in a virtual environment, the project requirements including OR-Tools, Boto3 and Moto, project-local Node.js 22 with npm, the locked frontend dependencies, Playwright Chromium and its Linux libraries. It runs the component tests, TypeScript checks, LIVE production build, browser launch check and default pytest suite. It does not deploy to AWS. Docker is only needed for the separate Lambda container smoke test.

When Python 3.12 is absent, a bootstrap virtual environment installs uv and fetches a managed Python 3.12 build. The Node binary is selected for the local CPU and checked against the release SHA-256 list. System Python, global Node and shell startup files are left alone. Downloads depend on access to Ubuntu package mirrors, PyPI, Node.js, npm and the Playwright distribution service. Managed Python may require access to GitHub releases.

If you only want the included compiled demo, you can skip frontend development tools and browser automation with these commands from the project directory.

    bash setup-ubuntu.sh --app-only
    bash start-ubuntu.sh

## Every later launch

    cd ~/Downloads/WinterShield-Ubuntu
    bash start-ubuntu.sh

Open the URLs printed in your terminal. The dashboard is at / and the design reference is at /design. The launcher binds only to 127.0.0.1. It tries 8000, then 8001, then an OS-assigned port. For a virtual machine, open the URLs in its Ubuntu browser. Press Ctrl+C to stop. The demo ledger resets on server restart. All data is simulated.

## Development

In a second Bash terminal, activate the local tools. Substitute the port printed by the running server if needed.

    cd ~/Downloads/WinterShield-Ubuntu
    source activate-ubuntu.sh
    python --version
    node --version
    npm --version
    python -m pytest -q
    cd frontend
    export UI_URL=http://127.0.0.1:8000
    npm test
    npm run audit:ui

The activation helper selects the installed Chromium for Playwright and Lighthouse and selects LIVE for the frontend build. To rebuild after edits, run npm run build from frontend with that environment active. To use the separate MOCK development server, run NEXT_PUBLIC_MODE=MOCK npm run dev. The AWS emulator tests are optional. Run python -m pytest -q --repository=dynamo from the project root to exercise them.

## Verification limits

The bundle was checked on macOS using existing dependencies. The Python tests, frontend component tests, type check, production build and local HTTP launcher were exercised. The installer has a macOS guard. A fresh Ubuntu installation, Linux-specific package downloads, Chromium, the emulator suite, Docker and AWS were not verified in this session.
